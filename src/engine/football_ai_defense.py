"""AI defense: the drive-start call and Hard's silent mid-drive change."""

from __future__ import annotations

from src.engine.football import FootballCardCopy, FootballMatchState
from src.engine.football_ai_settings import COACH_CALL_LEAN, HABIT_LEANS, FootballAIDifficulty
from src.engine.football_coaches import FootballCoachKind
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    DefensiveSchemeAction,
    FootballCardFamily,
)
from src.engine.football_habits import call_weights, recent_families
from src.engine.football_head_coaches import head_coaches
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
        """The habit lean, with the calls its own Same Call or Many Calls coach would
        strengthen ``COACH_CALL_LEAN`` times as likely. Every call keeps a real chance."""
        likes = self.call_likes(state)
        coach = head_coaches(state, self.team_side)[1]
        last = perk_history(state).last_call(self.team_side)
        if coach is None or not coach.secret or last is None:
            return likes
        wants_same = coach.kind is FootballCoachKind.SAME_CALL
        return {
            family: weight * (COACH_CALL_LEAN if (family is last) is wants_same else 1.0)
            for family, weight in likes.items()
        }

    def _choose_defensive_scheme(
        self,
        state: FootballMatchState,
        schemes: tuple[DefensiveSchemeAction, ...],
    ) -> DefensiveSchemeAction:
        """The drive's call, one weighted draw on this AI's own stream."""
        likes = self._coach_likes(state)
        return self._rng.choices(
            schemes, weights=[likes[DEFENSIVE_SCHEME_FAMILIES[scheme]] for scheme in schemes],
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
        weights = [likes[DEFENSIVE_SCHEME_FAMILIES[state.current_drive_defensive_scheme]]] + [
            likes[DEFENSIVE_SCHEME_CATALOG[card.card_id].family] for card in hand
        ]
        chosen = self._rng.choices(options, weights=weights)[0]
        return chosen.copy_id if chosen is not None else None
