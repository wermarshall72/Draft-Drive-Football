"""AI defense: the drive-start call and Hard's silent mid-drive change."""

from __future__ import annotations

from src.engine.football import FootballCardCopy, FootballDeckState, FootballMatchState
from src.engine.football_ai_settings import HABIT_LEANS, FootballAIDifficulty
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    DefensiveSchemeAction,
    FootballCardFamily,
    FootballPlayerPerkKind,
    OffensivePlayAction,
)
from src.engine.football_habits import call_weights, recent_families
from src.engine.football_match_flow import defense_reset_allowed
from src.engine.football_perk_context import team_perks


class AIDefenseMixin:
    """Defense-call choices for ``FootballAI``: a random call from the hand, leaning
    toward the rival's recent plays by ``HABIT_LEANS``. No difficulty ever just takes
    its best guess, which would punish repeating a play."""

    def revealed_rival_plays(
        self, state: FootballMatchState
    ) -> tuple[OffensivePlayAction, ...] | None:
        """Read Keys (L4): the rival's offensive hand while this AI picks a scheme."""
        if FootballPlayerPerkKind.READ_KEYS not in team_perks(state, self.team_side):
            return None
        rival = self._opponent(self.team_side)
        deck = getattr(state, f"{rival.value}_offense_deck")
        if not isinstance(deck, FootballDeckState):
            return None
        return tuple(
            OFFENSIVE_PLAY_CATALOG[card.card_id].action
            for card in deck.hand
            if card.card_id in OFFENSIVE_PLAY_CATALOG
        )

    def _hand_schemes(self, state: FootballMatchState) -> tuple[DefensiveSchemeAction, ...]:
        deck = self._deck_for_state(state, offensive=False)
        return tuple(DEFENSIVE_SCHEME_CATALOG[card.card_id].action for card in deck.hand)

    def call_likes(self, state: FootballMatchState) -> dict[FootballCardFamily, float]:
        """How much this AI likes stopping each play next: its lean toward the rival's
        last 6 snaps (or, with Read Keys, the plays in the rival's revealed hand)."""
        revealed = self.revealed_rival_plays(state)
        plays = (
            tuple(OFFENSIVE_PLAY_CATALOG[play.value].family for play in revealed) if revealed
            else recent_families(state.match_events, self._opponent(self.team_side))
        )
        return call_weights(plays, HABIT_LEANS[self.difficulty])

    def _choose_defensive_scheme(
        self,
        state: FootballMatchState,
        schemes: tuple[DefensiveSchemeAction, ...],
    ) -> DefensiveSchemeAction:
        """The drive's call, one weighted draw on this AI's own stream."""
        likes = self.call_likes(state)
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
        likes = self.call_likes(state)
        hand = self._deck_for_state(state, offensive=False).hand
        options: tuple[FootballCardCopy | None, ...] = (None, *hand)
        weights = [likes[DEFENSIVE_SCHEME_FAMILIES[state.current_drive_defensive_scheme]]] + [
            likes[DEFENSIVE_SCHEME_CATALOG[card.card_id].family] for card in hand
        ]
        chosen = self._rng.choices(options, weights=weights)[0]
        return chosen.copy_id if chosen is not None else None
