"""Deterministic local opponent generation and action selection."""

from __future__ import annotations

import random
from typing import Any

from src.engine.save_data import build, enum_value, required, rng_from_data, rng_to_data
from src.engine.football import FootballMatchState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCoinTossAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_roster import FootballRoster
from src.engine.football_kicking import (
    field_goal_distance_for_position,
    field_goal_success_probability_for_team,
)
from src.engine.football_ai_defense import AIDefenseMixin
from src.engine.football_ai_draft import draft_roster, with_power_bonus
from src.engine.football_ai_kicking import AIKickingMixin
from src.engine.football_ai_offense import AIOffenseMixin
from src.engine.football_ai_settings import (
    AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY,
    DIFFICULTY_POWER_ADJUSTMENTS,
    FootballAIDifficulty,
    LATE_GAME_SECONDS,
)


class FootballAI(AIOffenseMixin, AIDefenseMixin, AIKickingMixin):
    """One local AI identity with a persistent, explicitly seeded random stream.

    Generate a roster once per AI instance before asking for Easy choices if
    identical action sequences across instances are required. The stream is
    never shared with or re-seeded from a match simulator.
    """

    def __init__(
        self,
        team_side: FootballTeamSide,
        difficulty: FootballAIDifficulty,
        seed: int,
        team_name: str = "Local AI",
    ) -> None:
        if not isinstance(team_side, FootballTeamSide):
            raise ValueError("AI team side must be a FootballTeamSide.")
        if not isinstance(difficulty, FootballAIDifficulty):
            raise ValueError("AI difficulty must be a FootballAIDifficulty.")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("AI seed must be an integer.")
        if not isinstance(team_name, str) or not team_name.strip():
            raise ValueError("AI team name must be a non-empty string.")

        self.team_side = team_side
        self.difficulty = difficulty
        self.seed = seed
        self.team_name = team_name
        self._rng = random.Random(seed)

    def to_save_data(self) -> dict[str, Any]:
        """Identity plus the exact state of the AI's persistent random stream."""
        return {
            "team_side": self.team_side.value,
            "difficulty": self.difficulty.value,
            "seed": self.seed,
            "team_name": self.team_name,
            "rng": rng_to_data(self._rng),
        }

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballAI":
        what = "AI"
        ai = build("AI", lambda: cls(
            enum_value(FootballTeamSide, required(data, "team_side", str, what), "team"),
            enum_value(
                FootballAIDifficulty, required(data, "difficulty", str, what), "difficulty"
            ),
            required(data, "seed", int, what),
            required(data, "team_name", str, what),
        ))
        ai._rng = rng_from_data(required(data, "rng", list, what), "AI RNG")
        return ai

    def generate_opponent_roster(
        self, *, team_name: str | None = None, power_bonus: float = 0.0,
    ) -> FootballRoster:
        """A drafted roster on this AI's own stream, plus the difficulty offset.

        Matches build their rivals with ``football_ai_shop.build_rival`` (a draft
        on the team's own stream and a simulated shopping history); this AI-vs-AI
        form remains for measurement and tests. ``power_bonus`` is added to every
        player's power on top of the difficulty offset.
        """
        name = team_name if team_name is not None else self.team_name
        roster = draft_roster(self._rng, name)
        return with_power_bonus(
            roster, DIFFICULTY_POWER_ADJUSTMENTS[self.difficulty] + power_bonus
        )

    def choose_action(
        self, state: FootballMatchState
    ) -> (
        DefensiveSchemeAction
        | OffensivePlayAction
        | FootballFourthDownAction
        | FootballConversionAction
        | FootballCoinTossAction
    ):
        """Select an action for this AI without changing the supplied match state."""
        if not isinstance(state, FootballMatchState):
            raise ValueError("AI action selection requires a FootballMatchState.")
        if (
            state.status is not FootballMatchStatus.IN_PROGRESS
            or (
                state.game_clock_seconds == 0
                and state.awaited_action is not FootballAwaitedAction.CONVERSION
            )
        ):
            raise ValueError("AI cannot act after the match or period clock has ended.")

        awaited_action = state.awaited_action
        if awaited_action is FootballAwaitedAction.COIN_TOSS:
            # Team A calls the toss (only an AI playing Team A, as in the
            # balance script, is asked).
            return self._rng.choice(
                (FootballCoinTossAction.CALL_HEADS, FootballCoinTossAction.CALL_TAILS)
            )
        if awaited_action is FootballAwaitedAction.TOSS_CHOICE:
            return self.choose_toss_choice(state)
        if awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
            if state.possession is self.team_side:
                raise ValueError("AI cannot choose a defensive scheme while on offense.")
            schemes = self._hand_schemes(state)
            if not schemes:
                return DefensiveSchemeAction.RB_RUN
            return self._choose_defensive_scheme(state, schemes)

        if awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY:
            if state.possession is not self.team_side:
                raise ValueError("AI cannot choose an offensive play while on defense.")
            if self.wants_early_field_goal(state):
                return FootballFourthDownAction.FIELD_GOAL
            plays = self._hand_plays(state)
            if not plays:
                return OffensivePlayAction.RB_RUN
            if self.difficulty is FootballAIDifficulty.EASY:
                return self._rng.choice(plays)
            return self._choose_offensive_play(state, plays)

        if awaited_action is FootballAwaitedAction.FOURTH_DOWN_DECISION:
            if state.possession is not self.team_side:
                raise ValueError("AI cannot make a fourth-down decision while on defense.")
            if state.down != 4:
                raise ValueError("A fourth-down decision must be awaited on fourth down.")
            situational = self._situational_fourth_down(state)
            if situational is not None:
                return situational
            if self.difficulty is FootballAIDifficulty.EASY:
                actions = [FootballFourthDownAction.GO_FOR_IT, FootballFourthDownAction.PUNT]
                distance = field_goal_distance_for_position(
                    state.offense_field_position
                )
                if (
                    field_goal_success_probability_for_team(
                        state, self.team_side, distance
                    )
                    >= AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY
                ):
                    actions.append(FootballFourthDownAction.FIELD_GOAL)
                return self._rng.choice(actions)
            return self._choose_fourth_down(state)

        if awaited_action is FootballAwaitedAction.CONVERSION:
            if state.possession is not self.team_side:
                raise ValueError("AI cannot choose a conversion for the other team.")
            margin = self._score_margin(state)
            if state.period >= 2 and margin in (-2, -1):
                return FootballConversionAction.TWO_POINT
            if self._keep_read_play(state) is not None:
                # Keep Read makes a Play-Action try nearly certain: two beats one.
                return FootballConversionAction.TWO_POINT
            return FootballConversionAction.EXTRA_POINT

        raise ValueError(f"AI cannot act while awaiting {awaited_action!r}.")

    def choose_toss_choice(self, state: FootballMatchState) -> FootballCoinTossAction:
        """The toss winner's choice: receive or kick 50/50 on this AI's own
        decision stream (never the match RNG) before the opening kickoff;
        always DEFENSE_FIRST before overtime round 1."""
        if state.awaited_action is not FootballAwaitedAction.TOSS_CHOICE:
            raise ValueError("AI can choose only after winning a coin toss.")
        if state.period >= 3:
            return FootballCoinTossAction.DEFENSE_FIRST
        return self._rng.choice((FootballCoinTossAction.RECEIVE, FootballCoinTossAction.KICK))

    @staticmethod
    def _roster_for_side(
        state: FootballMatchState, side: FootballTeamSide
    ) -> FootballRoster:
        return state.team_a if side is FootballTeamSide.TEAM_A else state.team_b

    @staticmethod
    def _opponent(side: FootballTeamSide) -> FootballTeamSide:
        return (
            FootballTeamSide.TEAM_B
            if side is FootballTeamSide.TEAM_A
            else FootballTeamSide.TEAM_A
        )

    def _score_margin(self, state: FootballMatchState) -> int:
        if self.team_side is FootballTeamSide.TEAM_A:
            return state.team_a_score - state.team_b_score
        return state.team_b_score - state.team_a_score

    @staticmethod
    def _is_late_game(state: FootballMatchState) -> bool:
        return state.period >= 3 or (
            state.period == 2 and state.game_clock_seconds <= LATE_GAME_SECONDS
        )


