"""AI defense: the drive-start call, the habit guess, Green Dog, and Hard's mid-drive change."""

from __future__ import annotations

from src.engine.football import FootballDeckState, FootballMatchState
from src.engine.football_ai_settings import (
    EASY_GUESS_FLOOR,
    HABIT_WEIGHTS,
    HARD_CHAIN_GUESS,
    FootballAIDifficulty,
)
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballPlayerPerkKind,
    OffensivePlayAction,
    matchup_for_scheme,
)
from src.engine.football_estimates import calculate_match_play_estimate, current_drive_events
from src.engine.football_habits import blend_guess, habit_shares, recent_families
from src.engine.football_match_flow import defense_reset_allowed
from src.engine.football_perk_context import team_perks
from src.engine.football_roster import FootballRoster
from src.engine.football_setups import set_up_families


class AIDefenseMixin:
    """Defense-call choices for ``FootballAI``."""

    def choose_green_dog(self, state: FootballMatchState) -> str | None:
        """Green Dog (L6): swap to the best hand scheme when it outscores the active one.

        Every difficulty uses the same estimate-based rule; the answer is a
        scheme card copy id from this AI's defensive hand, or None to decline.
        """
        if (
            state.awaited_action is not FootballAwaitedAction.GREEN_DOG_DECISION
            or state.possession is self.team_side
        ):
            raise ValueError("AI can answer Green Dog only for its own defense.")
        active = state.current_drive_defensive_scheme
        deck = self._deck_for_state(state, offensive=False)
        if active is None or not deck.hand:
            return None
        offense = self._roster_for_side(state, self._opponent(self.team_side))
        defense = self._roster_for_side(state, self.team_side)

        def score(scheme: DefensiveSchemeAction) -> float:
            return self._hard_defensive_scheme_score(state, scheme, offense, defense)

        best = max(
            deck.hand,
            key=lambda card: (score(DEFENSIVE_SCHEME_CATALOG[card.card_id].action), -deck.hand.index(card)),
        )
        if score(DEFENSIVE_SCHEME_CATALOG[best.card_id].action) > score(active) + 1e-9:
            return best.copy_id
        return None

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

    def offense_guess(self, state: FootballMatchState) -> dict[FootballCardFamily, float]:
        """How likely the rival offense is to call each family next (§2.2).

        Blends the down-and-distance guess (``_likely_offensive_play_score``) with
        the rival's last 6 snaps, by this difficulty's ``HABIT_WEIGHTS``. With Read
        Keys only the families in the rival's revealed hand count.
        """
        situation = {
            family: self._situation_score(state, family) for family in FootballCardFamily
        }
        rival = self._opponent(self.team_side)
        habits = habit_shares(recent_families(state.match_events, rival))
        revealed = self.revealed_rival_plays(state)
        allowed = (
            frozenset(OFFENSIVE_PLAY_CATALOG[play.value].family for play in revealed)
            if revealed else None
        )
        bonus = None
        if self.difficulty is FootballAIDifficulty.HARD:
            chained = set_up_families(current_drive_events(state, rival))
            if chained:
                bonus = {family: HARD_CHAIN_GUESS / len(chained) for family in chained}
        return blend_guess(situation, habits, HABIT_WEIGHTS[self.difficulty], allowed, bonus)

    def _call_value(
        self,
        state: FootballMatchState,
        guess: dict[FootballCardFamily, float],
        scheme: DefensiveSchemeAction,
    ) -> float:
        """How good ``scheme`` is for the rival's next snap.

        Easy and Standard: the guess for the family it stops. Hard keeps its
        matchup scoring (``_hard_defensive_scheme_score``) with the down-and-
        distance term replaced by the habit-blended guess, scaled to the same size
        (with no habit weight it is exactly the old Hard score).
        """
        family = DEFENSIVE_SCHEME_FAMILIES[scheme]
        if self.difficulty is not FootballAIDifficulty.HARD:
            return guess[family]
        scale = sum(self._situation_score(state, item) for item in FootballCardFamily)
        offense = self._roster_for_side(state, self._opponent(self.team_side))
        defense = self._roster_for_side(state, self.team_side)
        return self._hard_defensive_scheme_score(
            state, scheme, offense, defense, likely=scale * guess[family],
        )

    def _choose_defensive_scheme(
        self,
        state: FootballMatchState,
        schemes: tuple[DefensiveSchemeAction, ...],
    ) -> DefensiveSchemeAction:
        """The drive's call: the hand call that stops the most likely family.

        Easy picks at random, weighted by its guess (plus a floor); Standard takes
        the highest guess; Hard its matchup score with the habit-blended guess
        (``_call_value``). Ties keep the earlier hand card.
        """
        guess = self.offense_guess(state)
        if self.difficulty is FootballAIDifficulty.EASY:
            weights = [
                guess[DEFENSIVE_SCHEME_FAMILIES[scheme]] + EASY_GUESS_FLOOR for scheme in schemes
            ]
            return self._rng.choices(schemes, weights=weights)[0]
        values = [self._call_value(state, guess, scheme) for scheme in schemes]
        return schemes[values.index(max(values))]

    def choose_defense_reset(self, state: FootballMatchState) -> str | None:
        """Hard only: the one silent change of call per drive, after a rival first down.

        Returns the hand card's copy id to switch to (``reset_defense``) when it
        beats the call in force for the rival's next snap, else None. No random
        draws. Easy and Standard never change their call mid-drive.
        """
        if (
            self.difficulty is not FootballAIDifficulty.HARD
            or state.possession is self.team_side
            or not defense_reset_allowed(state)
        ):
            return None
        active = state.current_drive_defensive_scheme
        deck = self._deck_for_state(state, offensive=False)
        guess = self.offense_guess(state)
        current = self._call_value(state, guess, active)
        values = [
            self._call_value(state, guess, DEFENSIVE_SCHEME_CATALOG[card.card_id].action)
            for card in deck.hand
        ]
        best = max(values)
        if best <= current + 1e-9:
            return None
        return deck.hand[values.index(best)].copy_id

    def _likely_offensive_play_score(
        self, state: FootballMatchState, scheme: DefensiveSchemeAction
    ) -> float:
        return self._situation_score(state, DEFENSIVE_SCHEME_FAMILIES[scheme])

    @staticmethod
    def _situation_score(state: FootballMatchState, family: FootballCardFamily) -> float:
        """Down-and-distance odds that the offense calls ``family`` (unscaled)."""
        F = FootballCardFamily
        short_yardage = (F.INSIDE_RUN, F.OPTION)
        long_yardage = (F.PA_PASS, F.DEEP_PASS)
        score = 1.0
        if state.yards_to_go <= 2:
            score += 1.8 if family in short_yardage else 0.0
        elif state.yards_to_go >= 8:
            score += 1.5 if family in long_yardage else 0.0
        if state.down >= 3 and state.yards_to_go >= 6:
            score += 1.2 if family in long_yardage else 0.0
        if 100.0 - state.offense_field_position <= 10:
            score += 1.0 if family in short_yardage else 0.0
        return score

    def _hard_defensive_scheme_score(
        self,
        state: FootballMatchState,
        scheme: DefensiveSchemeAction,
        offense: FootballRoster,
        defense: FootballRoster,
        *,
        likely: float | None = None,
    ) -> float:
        """Hard's matchup score for a call; ``likely`` replaces the down-and-distance
        term (``_likely_offensive_play_score``) when given. Green Dog uses the
        plain form."""
        if likely is None:
            likely = self._likely_offensive_play_score(state, scheme)
        _, counters = matchup_for_scheme(scheme)
        revealed = (
            self.revealed_rival_plays(state)
            if self.difficulty is FootballAIDifficulty.HARD
            else None
        )
        if revealed:
            # Read Keys: assume the rival calls its best revealed card into this scheme.
            def rival_value(play: OffensivePlayAction) -> float:
                estimate = calculate_match_play_estimate(
                    state, play, scheme=scheme, offense_side=self._opponent(self.team_side),
                )
                return (
                    1.2 * estimate.expected_yards
                    + 8.0 * estimate.first_down_probability(state.yards_to_go)
                    - 12.0 * estimate.turnover_probability
                )

            return likely - max(rival_value(play) for play in revealed)
        if not counters:
            return likely
        play = max(
            counters,
            key=lambda action: (
                self._situational_play_score(state, action),
                action.value,
            ),
        )
        estimate = calculate_match_play_estimate(
            state,
            play,
            scheme=scheme,
            offense_side=self._opponent(self.team_side),
        )
        return (
            likely
            - 1.2 * estimate.expected_yards
            - 8.0 * estimate.first_down_probability(state.yards_to_go)
            + 12.0 * estimate.turnover_probability
        )
