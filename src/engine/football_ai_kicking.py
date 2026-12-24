"""AI kicking: fourth-down choices, overtime rules, and last-chance field goals."""

from __future__ import annotations

from src.engine.football import FootballMatchState
from src.engine.football_ai_settings import (
    AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY,
    AI_OVERTIME_FIELD_GOAL_CHANCE,
    AI_OVERTIME_GO_FOR_IT_YARDS,
    AI_REAL_FIELD_GOAL_CHANCE,
    COACH_GO_FOR_IT_FROM,
    COACH_GO_FOR_IT_YARDS,
    GO_FOR_IT_YARDS,
)
from src.engine.football_card_effects import play_clock_seconds, snap_situation
from src.engine.football_clock import run_clock
from src.engine.football_enums import (
    FootballAwaitedAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballPlayerPerkKind,
    FootballTeamSide,
    FALLBACK_PLAY,
)
from src.engine.football_head_coaches import kicking_coach
from src.engine.football_kicking import (
    field_goal_distance_for_position,
    field_goal_success_probability_for_team,
)
from src.engine.football_match_flow import overtime_possession_number
from src.engine.football_perk_context import offense_perk_effects


class AIKickingMixin:
    """Fourth-down and field-goal choices for ``FootballAI``."""

    def wants_early_field_goal(self, state: FootballMatchState) -> bool:
        """The only early kicks (downs 1-3) the AI makes, at every difficulty
        with no random draws (plan step 16); it never punts early:

        * the last-chance field goal at the end of a regulation half
          (``_last_chance_field_goal``), on any of downs 1-3;
        * overtime, as the round's second team, tied, on 3rd down, when the
          kick is reliable (a make wins the game).
        """
        if (
            state.status is not FootballMatchStatus.IN_PROGRESS
            or state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
            or state.possession is not self.team_side
            or not 1 <= state.down <= 3
        ):
            return False
        if state.period >= 3:
            return (
                state.down == 3
                and overtime_possession_number(state) == 2
                and self._score_margin(state) == 0
                and self._field_goal_chance(state) >= AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY
            )
        return self._last_chance_field_goal(state)

    def _situational_fourth_down(
        self, state: FootballMatchState
    ) -> FootballFourthDownAction | None:
        """The 4th-down choice the end-of-half and overtime rules make at every
        difficulty (plan step 16), or None to use the difficulty's normal choice.

        Overtime, first team in the round: in reliable range, go for it on 4th
        and ``AI_OVERTIME_GO_FOR_IT_YARDS`` or less, else kick; out of reliable
        range, go for it. Second team: tied or down 1-3, kick at
        ``AI_OVERTIME_FIELD_GOAL_CHANCE`` or better, else go for it; down 4 or
        more, go for it. It never punts in overtime. In regulation: the
        last-chance field goal (``_last_chance_field_goal``).
        """
        go, kick = FootballFourthDownAction.GO_FOR_IT, FootballFourthDownAction.FIELD_GOAL
        if state.period >= 3:
            chance = self._field_goal_chance(state)
            if overtime_possession_number(state) == 2:
                if self._score_margin(state) >= -3 and chance >= AI_OVERTIME_FIELD_GOAL_CHANCE:
                    return kick
                return go
            if chance >= AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY:
                return go if state.yards_to_go <= AI_OVERTIME_GO_FOR_IT_YARDS else kick
            return go
        return kick if self._last_chance_field_goal(state) else None

    def _last_chance_field_goal(self, state: FootballMatchState) -> bool:
        """True when this snap is the last chance to kick in a regulation half
        and the kick is worth it.

        Last chance: the AI's next snap could end the half, so the clock left is
        no more than the longest clock a play card in its offensive hand would
        use (``_longest_snap_clock``), counting the two-minute stop (a snap that
        starts above 2:00 stops there and never ends the half). Worth it: in
        the 2nd half, tied or down 1-3, at a real chance
        (``AI_REAL_FIELD_GOAL_CHANCE``); leading, only when reliable; down more
        than 3, never (it plays on). In the 1st half, when reliable, at any score.
        """
        if state.period not in (1, 2) or state.game_clock_seconds <= 0:
            return False
        if run_clock(state, self._longest_snap_clock(state)) > 0:
            return False
        chance = self._field_goal_chance(state)
        margin = self._score_margin(state)
        if state.period == 2 and -3 <= margin <= 0:
            return chance >= AI_REAL_FIELD_GOAL_CHANCE
        if state.period == 2 and margin < -3:
            return False
        return chance >= AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY

    def _longest_snap_clock(self, state: FootballMatchState) -> int:
        """The most clock any play card in this AI's offensive hand would use
        (the basic run's for an empty or bonus-only hand): the engine's clock
        step, card time with its coach clock upgrades, plus Clock
        Killer's seconds. Reads only its own cards."""
        upgrades = (
            state.team_a_coach_upgrades
            if self.team_side is FootballTeamSide.TEAM_A
            else state.team_b_coach_upgrades
        )
        plays = self._hand_plays(state) or (FALLBACK_PLAY,)
        situation = snap_situation(state, self.team_side)
        longest = 0
        for play in plays:
            seconds = play_clock_seconds(play, upgrades, situation)  # two-minute plays: half
            seconds += sum(
                int(effect.value) for effect in offense_perk_effects(state, self.team_side, play)
                if effect.kind is FootballPlayerPerkKind.CLOCK_KILLER
            )
            longest = max(longest, seconds)
        return longest

    def _field_goal_chance(self, state: FootballMatchState) -> float:
        """This AI's make chance from the live spot, with every bonus."""
        return field_goal_success_probability_for_team(
            state, self.team_side,
            field_goal_distance_for_position(state.offense_field_position),
        )

    def _go_for_it_yards(self, state: FootballMatchState) -> float:
        """The most yards to go this AI goes for it with: more with a 4th Down coach."""
        if kicking_coach(state, self.team_side) and state.offense_field_position >= COACH_GO_FOR_IT_FROM:
            return COACH_GO_FOR_IT_YARDS
        return GO_FOR_IT_YARDS

    def _choose_fourth_down(
        self, state: FootballMatchState
    ) -> FootballFourthDownAction:
        field_goal_distance = field_goal_distance_for_position(
            state.offense_field_position
        )
        field_goal_is_reliable = (
            field_goal_success_probability_for_team(
                state, self.team_side, field_goal_distance
            )
            >= AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY
        )
        score_margin = self._score_margin(state)
        late = self._is_late_game(state)

        if late and score_margin < 0:
            if score_margin >= -3 and field_goal_is_reliable:
                return FootballFourthDownAction.FIELD_GOAL
            return FootballFourthDownAction.GO_FOR_IT
        if state.yards_to_go <= self._go_for_it_yards(state):
            return FootballFourthDownAction.GO_FOR_IT
        if (
            field_goal_is_reliable
            and state.yards_to_go >= 3
            and score_margin <= 3
        ):
            return FootballFourthDownAction.FIELD_GOAL
        if state.offense_field_position < 55.0 and state.period <= 2:
            return FootballFourthDownAction.PUNT  # never in overtime (it scores nothing)
        return FootballFourthDownAction.GO_FOR_IT
