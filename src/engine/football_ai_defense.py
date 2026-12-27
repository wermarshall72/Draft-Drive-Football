"""AI defense: the drive-start call and Hard's silent mid-drive change."""

from __future__ import annotations

from src.engine.football import FootballCardCopy, FootballMatchState
from src.engine.football_ai_settings import (
    CARD_CALL_LEAN,
    COACH_CALL_LEAN,
    HABIT_LEANS,
    FootballAIDifficulty,
)
from src.engine.football_coach_effects import coach_upgrades
from src.engine.football_coaches import FootballCoachKind
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballCardEffect,
    FootballCardFamily,
    FootballCoachUpgradeKind,
)
from src.engine.football_habits import call_weights, recent_families
from src.engine.football_head_coaches import head_coaches, repeats_last_call
from src.engine.football_match_flow import defense_reset_allowed
from src.engine.football_perk_context import perk_history


class AIDefenseMixin:
    """Defense-call choices for ``FootballAI``: a random call from the hand, leaning
    toward the rival's recent plays by ``HABIT_LEANS``. No difficulty ever just takes
    its best guess, which would punish repeating a play."""

    def _hand_schemes(self, state: FootballMatchState) -> tuple[DefensiveSchemeAction, ...]:
        deck = self._deck_for_state(state, offensive=False)
        return tuple(DEFENSIVE_SCHEME_CATALOG[card.card_id].action for card in deck.hand)

    def call_likes(self, state: FootballMatchState) -> dict[FootballCardFamily, float]:
        """How much this AI likes stopping each play next: its lean toward the rival's
        last 6 snaps."""
        plays = recent_families(state.match_events, self._opponent(self.team_side))
        return call_weights(plays, HABIT_LEANS[self.difficulty])

    def _coach_likes(self, state: FootballMatchState) -> dict[FootballCardFamily, float]:
        """The habit lean, with the calls its own Same Defense or New Defense head coach, Film
        Loop, or Disguise would strengthen ``COACH_CALL_LEAN`` times as likely. Every call keeps a real chance."""
        likes = self.call_likes(state)
        past = perk_history(state).past_calls(self.team_side)
        if not past:
            return likes
        coach = head_coaches(state, self.team_side)[1]
        kinds = {effect.kind for effect in coach_upgrades(state, self.team_side)}
        wanted: set[FootballCardFamily] = set()
        if coach is not None and coach.secret:
            same = coach.kind is FootballCoachKind.SAME_CALL
            wanted.update(family for family in likes if (family is past[-1]) is same)
        if FootballCoachUpgradeKind.SAME_CALL_STREAK_YARDS in kinds:  # Film Loop
            wanted.add(past[-1])
        if FootballCoachUpgradeKind.CALL_VARIETY_YARDS in kinds:  # Disguise
            wanted.update(family for family in likes if family is not past[-1])
        return {
            family: weight * (COACH_CALL_LEAN if family in wanted else 1.0)
            for family, weight in likes.items()
        }

    def _call_weight(
        self, state: FootballMatchState, likes: dict[FootballCardFamily, float], scheme: DefensiveSchemeAction,
    ) -> float:
        """A call's weight: how much its play is worth stopping, ``CARD_CALL_LEAN`` times
        that for a Same Defense or New Defense card that would work this drive."""
        definition = DEFENSIVE_SCHEME_CATALOG[scheme.value]
        repeats = repeats_last_call(state, self.team_side, scheme)
        works = repeats is not None and (
            definition.effect is FootballCardEffect.SAME_CALL and repeats
            or definition.effect is FootballCardEffect.NEW_CALL and not repeats
        )
        return likes[definition.family] * (CARD_CALL_LEAN if works else 1.0)

    def _choose_defensive_scheme(
        self,
        state: FootballMatchState,
        schemes: tuple[DefensiveSchemeAction, ...],
    ) -> DefensiveSchemeAction:
        """The drive's call, one weighted draw on this AI's own stream."""
        likes = self._coach_likes(state)
        return self._rng.choices(
            schemes, weights=[self._call_weight(state, likes, scheme) for scheme in schemes],
        )[0]

    def choose_defense_reset(self, state: FootballMatchState) -> str | None:
        """Hard only: the one silent change of call per drive, after a rival first down.

        One weighted draw, with the drive-start lean, among the call in force and the
        hand. Returns the hand copy to switch to (``reset_defense``), or None when the
        call in force came up. Easy and Standard never change their call mid-drive.
        """
        if (
            self.difficulty is not FootballAIDifficulty.HARD
            or state.possession is self.team_side
            or not defense_reset_allowed(state)
        ):
            return None
        likes = self._coach_likes(state)
        hand = self._deck_for_state(state, offensive=False).hand
        options: tuple[FootballCardCopy | None, ...] = (None, *hand)
        weights = [self._call_weight(state, likes, state.current_drive_defensive_scheme)] + [
            self._call_weight(state, likes, DEFENSIVE_SCHEME_CATALOG[card.card_id].action) for card in hand
        ]
        chosen = self._rng.choices(options, weights=weights)[0]
        return chosen.copy_id if chosen is not None else None
