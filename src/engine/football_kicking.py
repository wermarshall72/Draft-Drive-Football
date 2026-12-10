"""Kicks: field-goal odds, blocks, and the simulator's kickoffs, punts, field goals, and blocked-
kick returns."""

from __future__ import annotations

from dataclasses import replace
from math import isfinite
from numbers import Real

from src.engine.football import FootballMatchState, FootballPerkActivation
from src.engine.football_clock import clock_used, run_clock
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAutomaticAction,
    FootballAwaitedAction,
    FootballCoachUpgradeKind,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballPlayerPerkKind,
    FootballTeamSide,
)
from src.engine.football_match_flow import (
    _add_score,
    _advance_period_if_expired,
    _after_possession_change,
    _complete_match,
    _overtime_after_drive,
    _record_event,
    _redeals_hands,
)
from src.engine.football_perk_context import team_perks
from src.engine.football_rules import (
    BLOCKED_KICK_OWN_RECOVERY_MEAN_YARDS,
    BLOCKED_KICK_OWN_RECOVERY_STANDARD_DEVIATION,
    BLOCKED_KICK_RECOVERY_CHANCE,
    BLOCKED_KICK_RETURN_MEAN_YARDS,
    BLOCKED_KICK_RETURN_STANDARD_DEVIATION,
    FIELD_GOAL_BLOCK_CHANCE,
    FIELD_GOAL_CLOCK_SECONDS,
    FIELD_GOAL_DISTANCE_BUFFER,
    FIELD_GOAL_POINTS,
    GOAL_LINE_YARDS,
    KICKOFF_CLOCK_SECONDS,
    KICKOFF_GROSS_YARDS,
    KICKOFF_RETURN_MEAN_YARDS,
    KICKOFF_RETURN_STANDARD_DEVIATION,
    KICKOFF_RETURN_TOUCHDOWN_CHANCE,
    KICKOFF_TOUCHBACK_CHANCE,
    MAX_COACH_RISK_REDUCTION,
    MAX_NONSCORING_RETURN_FIELD_POSITION,
    PUNT_BLOCK_CHANCE,
    PUNT_CLOCK_SECONDS,
    PUNT_GROSS_MEAN_YARDS,
    PUNT_GROSS_STANDARD_DEVIATION,
    PUNT_RETURN_CHANCE,
    PUNT_RETURN_MEAN_YARDS,
    PUNT_RETURN_STANDARD_DEVIATION,
    TOUCHBACK_START_YARDS,
    TOUCHDOWN_POINTS,
    _clamp,
    _opponent,
    coach_upgrade_magnitude,
)

_FIELD_GOAL_DISTANCE_RATES = (
    (17.0, 0.950),
    (22.0, 0.936),
    (27.0, 0.880),
    (32.0, 0.813),
    (37.0, 0.744),
    (42.0, 0.652),
    (47.0, 0.588),
    (52.0, 0.486),
    (57.0, 0.387),
    (62.0, 0.385),
    (67.0, 0.10),
)
# Past the last table point the make chance falls linearly to 0% here and stays 0.
FIELD_GOAL_MAX_DISTANCE = 77.0


def field_goal_distance_for_position(field_position: float) -> float:
    if (
        isinstance(field_position, bool)
        or not isinstance(field_position, Real)
        or not isfinite(field_position)
    ):
        raise ValueError("Field position must be a finite number from 0 to 100.")
    if not 0 <= field_position <= GOAL_LINE_YARDS:
        raise ValueError("Field position must be between 0 and 100.")
    return (GOAL_LINE_YARDS - field_position) + FIELD_GOAL_DISTANCE_BUFFER


def field_goal_success_probability(
    distance: float, bonus_percentage_points: float = 0.0
) -> float:
    if (
        isinstance(distance, bool)
        or not isinstance(distance, Real)
        or not isfinite(distance)
        or distance < 0
    ):
        raise ValueError("Field-goal distance must be a non-negative number.")
    if (
        isinstance(bonus_percentage_points, bool)
        or not isinstance(bonus_percentage_points, Real)
        or not isfinite(bonus_percentage_points)
        or bonus_percentage_points < 0
    ):
        raise ValueError("Field-goal bonus must be a finite non-negative probability.")
    if distance <= _FIELD_GOAL_DISTANCE_RATES[0][0]:
        return _clamp(0.97 + bonus_percentage_points, 0.0, 1.0)
    for (lower_distance, lower_rate), (upper_distance, upper_rate) in zip(
        _FIELD_GOAL_DISTANCE_RATES,
        _FIELD_GOAL_DISTANCE_RATES[1:],
    ):
        if distance <= upper_distance:
            fraction = (distance - lower_distance) / (
                upper_distance - lower_distance
            )
            return _clamp(
                lower_rate + fraction * (upper_rate - lower_rate)
                + bonus_percentage_points,
                0.0,
                1.0,
            )
    if distance > FIELD_GOAL_MAX_DISTANCE:
        return 0.0  # out of range: no bonus makes it possible
    last_distance, last_rate = _FIELD_GOAL_DISTANCE_RATES[-1]
    fraction = (distance - last_distance) / (FIELD_GOAL_MAX_DISTANCE - last_distance)
    return _clamp(
        last_rate * (1.0 - fraction) + bonus_percentage_points,
        0.0,
        1.0,
    )


def field_goal_success_probability_for_team(
    state: FootballMatchState,
    team: FootballTeamSide,
    distance: float,
) -> float:
    if not isinstance(state, FootballMatchState) or not isinstance(team, FootballTeamSide):
        raise ValueError("Field-goal estimate requires a match and team side.")
    upgrades = (
        state.team_a_coach_upgrades
        if team is FootballTeamSide.TEAM_A
        else state.team_b_coach_upgrades
    )
    bonus = coach_upgrade_magnitude(
        upgrades, FootballCoachUpgradeKind.FIELD_GOAL_ACCURACY_BONUS
    )
    return field_goal_success_probability(distance + range_denial_yards(state, team), bonus)


def range_denial_yards(state: FootballMatchState, kicking_team: FootballTeamSide) -> float:
    """Range Denial (S6): the rival kicks as if the field goal were longer."""
    entry = team_perks(state, _opponent(kicking_team)).get(FootballPlayerPerkKind.RANGE_DENIAL)
    return entry[1].value("yards") if entry is not None else 0.0


def blocked_kick_probability(
    state: FootballMatchState,
    kicking_team: FootballTeamSide,
    base_probability: float,
) -> float:
    if (
        not isinstance(state, FootballMatchState)
        or not isinstance(kicking_team, FootballTeamSide)
        or isinstance(base_probability, bool)
        or not isinstance(base_probability, Real)
        or not isfinite(base_probability)
        or not 0.0 <= base_probability <= 1.0
    ):
        raise ValueError("Blocked-kick estimate requires a valid match, team, and chance.")
    upgrades = (
        state.team_a_coach_upgrades
        if kicking_team is FootballTeamSide.TEAM_A
        else state.team_b_coach_upgrades
    )
    reduction = min(
        MAX_COACH_RISK_REDUCTION,
        coach_upgrade_magnitude(
            upgrades, FootballCoachUpgradeKind.BLOCKED_KICK_RISK_REDUCTION
        ),
    )
    return _clamp(base_probability * (1.0 - reduction), 0.0, 1.0)


def kick_rush_bonus(state: FootballMatchState, kicking_team: FootballTeamSide) -> float:
    """Kick Rush (D5): extra block chance from the receiving team's D-line."""
    entry = team_perks(state, _opponent(kicking_team)).get(FootballPlayerPerkKind.KICK_RUSH)
    return entry[1].value("block") if entry is not None else 0.0


class KickingMixin:
    """Kickoffs, punts, field goals, and blocked kicks for ``FootballMatchSimulator``."""

    def _resolve_kickoff(
        self,
        state: FootballMatchState,
        kicking_team: FootballTeamSide,
        *,
        clock_seconds_used: int = KICKOFF_CLOCK_SECONDS,
    ) -> FootballMatchState:
        if state.status is FootballMatchStatus.COMPLETED or state.period >= 3:
            return state
        clock_cost = clock_seconds_used
        clock_seconds_used = clock_used(state, clock_cost)
        receiving_team = _opponent(kicking_team)
        if self.rng.random() < KICKOFF_TOUCHBACK_CHANCE:
            return_yards = 0.0
            field_position = TOUCHBACK_START_YARDS
            description = "Kickoff touchback"
            return_touchdown = False
        else:
            receiving_upgrades = (
                state.team_a_coach_upgrades
                if receiving_team is FootballTeamSide.TEAM_A
                else state.team_b_coach_upgrades
            )
            return_bonus = coach_upgrade_magnitude(
                receiving_upgrades,
                FootballCoachUpgradeKind.KICKOFF_RETURN_YARDS_BONUS,
            )
            return_yards = _clamp(
                self.rng.gauss(
                    KICKOFF_RETURN_MEAN_YARDS,
                    KICKOFF_RETURN_STANDARD_DEVIATION,
                ) + return_bonus,
                0.0,
                100.0,
            )
            return_touchdown = (
                self.rng.random() < KICKOFF_RETURN_TOUCHDOWN_CHANCE
            )
            if not return_touchdown:
                return_yards = min(
                    return_yards,
                    MAX_NONSCORING_RETURN_FIELD_POSITION,
                )
            field_position = 100.0 if return_touchdown else return_yards
            description = (
                "Kickoff return touchdown"
                if return_touchdown
                else f"Kickoff returned {return_yards:.1f} yards"
            )
        if return_touchdown:
            state = _add_score(state, receiving_team, TOUCHDOWN_POINTS)
            state = self._conversion_state(
                state,
                receiving_team,
                DefensiveSchemeAction.GOAL_LINE_FRONT,
            )
            state = replace(
                state,
                game_clock_seconds=run_clock(state, clock_cost),
            )
        else:
            state = _after_possession_change(
                state,
                possession=receiving_team,
                field_position=field_position,
                clock_cost=clock_cost,
            )
            state = replace(state, conversion_team=None)
        state = _advance_period_if_expired(state, self.rng)
        return _record_event(
            state,
            action=FootballAutomaticAction.KICKOFF,
            points_scored=TOUCHDOWN_POINTS if return_touchdown else 0,
            scoring_team=receiving_team if return_touchdown else None,
            clock_seconds_used=clock_seconds_used,
            description=description,
            gross_yards=KICKOFF_GROSS_YARDS,
            return_yards=return_yards,
        )

    def _resolve_blocked_kick(
        self, state: FootballMatchState, *, clock_cost: int
    ) -> tuple[
        FootballMatchState,
        float,
        int,
        FootballTeamSide | None,
        str,
    ]:
        kicking_team = state.possession
        return_team = _opponent(kicking_team)
        if self.rng.random() >= BLOCKED_KICK_RECOVERY_CHANCE:
            setback = max(
                0.0,
                self.rng.gauss(
                    BLOCKED_KICK_OWN_RECOVERY_MEAN_YARDS,
                    BLOCKED_KICK_OWN_RECOVERY_STANDARD_DEVIATION,
                ),
            )
            recovery_position = max(1.0, state.offense_field_position - setback)
            state = _after_possession_change(
                state,
                possession=return_team,
                field_position=100.0 - recovery_position,
                clock_cost=clock_cost,
            )
            return (
                state,
                0.0,
                0,
                None,
                "Blocked kick recovered by kicking team; turnover on downs",
            )

        starting_position = 100.0 - state.offense_field_position
        return_yards = _clamp(
            self.rng.gauss(
                BLOCKED_KICK_RETURN_MEAN_YARDS,
                BLOCKED_KICK_RETURN_STANDARD_DEVIATION,
            ),
            0.0,
            100.0 - starting_position,
        )
        return_position = starting_position + return_yards
        if return_position >= GOAL_LINE_YARDS:
            state = _add_score(state, return_team, TOUCHDOWN_POINTS)
            state = self._conversion_state(
                state,
                return_team,
                DefensiveSchemeAction.GOAL_LINE_FRONT,
            )
            state = replace(
                state,
                game_clock_seconds=run_clock(state, clock_cost),
            )
            return (
                state,
                return_yards,
                TOUCHDOWN_POINTS,
                return_team,
                "Blocked kick returned for a touchdown",
            )
        state = _after_possession_change(
            state,
            possession=return_team,
            field_position=return_position,
            clock_cost=clock_cost,
        )
        return (
            state,
            return_yards,
            0,
            None,
            f"Blocked kick recovered and returned {return_yards:.1f} yards",
        )

    def resolve_fourth_down(
        self, decision: FootballFourthDownAction
    ) -> FootballMatchState:
        if not isinstance(decision, FootballFourthDownAction):
            raise ValueError("Fourth-down decision must be a FootballFourthDownAction.")
        self._require_action(FootballAwaitedAction.FOURTH_DOWN_DECISION)
        if self.state.down != 4:
            raise ValueError("Fourth-down decisions are only legal on fourth down.")
        if decision is FootballFourthDownAction.GO_FOR_IT:
            self.state = _record_event(
                replace(self.state, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY),
                action=decision,
            )
            return self.state
        return self._resolve_kick(decision)

    def resolve_early_kick(
        self, decision: FootballFourthDownAction
    ) -> FootballMatchState:
        """Punt or kick a field goal on downs 1-3 instead of choosing a play.

        The kick follows the fourth-down kick rules exactly (odds, blocks,
        returns, clock, scoring, the kickoff after a made field goal, and a
        blocked kick the kicking team recovers going over at the mirrored spot);
        the event records the down it was kicked on. No card is played.
        """
        if decision not in (FootballFourthDownAction.PUNT, FootballFourthDownAction.FIELD_GOAL):
            raise ValueError("An early kick must be a punt or a field goal.")
        self._require_action(FootballAwaitedAction.OFFENSIVE_PLAY)
        if not 1 <= self.state.down <= 3:
            raise ValueError("Early kicks are only legal on downs 1-3.")
        return self._resolve_kick(decision, kick_down=self.state.down)

    def _resolve_kick(
        self, decision: FootballFourthDownAction, *, kick_down: int | None = None
    ) -> FootballMatchState:
        previous_period = self.state.period
        state = self.state
        before_kick = self.state
        points = 0
        scoring_team: FootballTeamSide | None = None
        distance: float | None = None
        clock_cost = 0
        gross_yards: float | None = None
        return_yards: float | None = None
        description: str | None = None
        blocked = False
        kicking_team = state.possession
        activations: list[FootballPerkActivation] = []
        rush = kick_rush_bonus(state, kicking_team)
        if decision is FootballFourthDownAction.PUNT:
            clock_cost = PUNT_CLOCK_SECONDS
            blocked = self.rng.random() < blocked_kick_probability(
                state, state.possession, PUNT_BLOCK_CHANCE + rush
            )
            if blocked and rush:
                activations.append(FootballPerkActivation(
                    FootballPlayerPerkKind.KICK_RUSH, _opponent(kicking_team),
                ))
            if blocked:
                gross_yards = 0.0
                (
                    state,
                    return_yards,
                    points,
                    scoring_team,
                    description,
                ) = self._resolve_blocked_kick(state, clock_cost=clock_cost)
            else:
                gross_yards = _clamp(
                    self.rng.gauss(
                        PUNT_GROSS_MEAN_YARDS,
                        PUNT_GROSS_STANDARD_DEVIATION,
                    ),
                    15.0,
                    70.0,
                )
                return_yards = (
                    _clamp(
                        self.rng.gauss(
                            PUNT_RETURN_MEAN_YARDS,
                            PUNT_RETURN_STANDARD_DEVIATION,
                        )
                        + coach_upgrade_magnitude(
                            (
                                state.team_a_coach_upgrades
                                if _opponent(state.possession)
                                is FootballTeamSide.TEAM_A
                                else state.team_b_coach_upgrades
                            ),
                            FootballCoachUpgradeKind.PUNT_RETURN_YARDS_BONUS,
                        ),
                        0.0,
                        40.0,
                    )
                    if self.rng.random() < PUNT_RETURN_CHANCE
                    else 0.0
                )
                max_non_scoring_return = max(
                    0.0,
                    state.offense_field_position
                    + gross_yards
                    - (GOAL_LINE_YARDS - MAX_NONSCORING_RETURN_FIELD_POSITION),
                )
                return_yards = min(return_yards, max_non_scoring_return)
                punt_end_position = (
                    state.offense_field_position + gross_yards - return_yards
                )
                touchback = punt_end_position >= GOAL_LINE_YARDS
                receiving_position = (
                    TOUCHBACK_START_YARDS
                    if touchback
                    else 100.0 - punt_end_position
                )
                description = (
                    "Punt touchback"
                    if touchback
                    else f"Punt {gross_yards:.1f} yards, returned {return_yards:.1f}"
                )
                state = _after_possession_change(
                    state,
                    possession=_opponent(state.possession),
                    field_position=_clamp(receiving_position, 0.0, GOAL_LINE_YARDS),
                    clock_cost=clock_cost,
                )
        elif decision is FootballFourthDownAction.FIELD_GOAL:
            clock_cost = FIELD_GOAL_CLOCK_SECONDS
            distance = field_goal_distance_for_position(state.offense_field_position)
            longer = range_denial_yards(state, kicking_team)
            if longer:
                activations.append(FootballPerkActivation(
                    FootballPlayerPerkKind.RANGE_DENIAL, _opponent(kicking_team), longer,
                ))
            blocked = self.rng.random() < blocked_kick_probability(
                state, state.possession, FIELD_GOAL_BLOCK_CHANCE + rush
            )
            if blocked and rush:
                activations.append(FootballPerkActivation(
                    FootballPlayerPerkKind.KICK_RUSH, _opponent(kicking_team),
                ))
            made = (
                not blocked
                and self.rng.random()
                < field_goal_success_probability_for_team(
                    state, state.possession, distance
                )
            )
            if blocked:
                (
                    state,
                    return_yards,
                    points,
                    scoring_team,
                    description,
                ) = self._resolve_blocked_kick(state, clock_cost=clock_cost)
            elif made:
                description = f"Field goal good from {distance:.0f} yards"
                scoring_team = state.possession
                points = FIELD_GOAL_POINTS
                state = _add_score(state, scoring_team, points)
                state = _after_possession_change(
                    state,
                    possession=_opponent(scoring_team),
                    field_position=TOUCHBACK_START_YARDS,
                    clock_cost=clock_cost,
                )
            else:
                description = f"Field goal missed from {distance:.0f} yards"
                state = _after_possession_change(
                    state,
                    possession=_opponent(state.possession),
                    field_position=100.0 - state.offense_field_position,
                    clock_cost=clock_cost,
                )

        if previous_period >= 3:
            # Overtime: a blocked kick returned for a touchdown ends the game (the
            # defense wins); any other kick ends the drive.
            if points and scoring_team is not kicking_team:
                state = _complete_match(state)
            else:
                state = _overtime_after_drive(state, kicking_team)
        else:
            state = _advance_period_if_expired(state, self.rng)
        if state.status is FootballMatchStatus.IN_PROGRESS:
            activations.extend(self._end_drive(
                kicking_team, self.state.current_drive_defensive_scheme,
                touchdown_scored=False,
                redeal=_redeals_hands(previous_period, state.period),
                challengeable=blocked or (
                    decision is FootballFourthDownAction.FIELD_GOAL
                    and scoring_team is not kicking_team
                ),
            ))
            state = self._with_current_decks(state)
        self.state = _record_event(
            state,
            action=decision,
            points_scored=points,
            scoring_team=scoring_team,
            field_goal_distance=distance,
            clock_seconds_used=clock_used(self.state, clock_cost),
            description=description,
            gross_yards=gross_yards,
            return_yards=return_yards,
            blocked=blocked,
            perk_activations=tuple(activations),
            kick_down=kick_down,
        )
        if (
            decision is FootballFourthDownAction.FIELD_GOAL
            and points == FIELD_GOAL_POINTS
            and self.state.status is FootballMatchStatus.IN_PROGRESS
            and self.state.period == previous_period
        ):
            self.state = self._resolve_kickoff(self.state, scoring_team)
        self._reset_for_period_boundary(previous_period)
        # The human may Challenge their own failed kick: a missed or blocked
        # field goal, or a blocked punt (a blocked kick returned for a touchdown
        # too). Made field goals and normal punts stay final. No card was
        # played, so nothing is excluded from Challenge's replacement draw.
        challengeable = (
            kicking_team is FootballTeamSide.TEAM_A
            and (
                blocked
                or (decision is FootballFourthDownAction.FIELD_GOAL and scoring_team is not kicking_team)
            )
            and self.state.status is FootballMatchStatus.IN_PROGRESS
            and self.state.period == previous_period
        )
        self._challenge_snapshot = before_kick if challengeable else None
        self._challenge_play_copy_id = None
        return self.state

    @property
    def kick_challenge_pending(self) -> bool:
        """True right after a human kick that a Challenge card in hand could overturn."""
        events = self.state.match_events
        return (
            bool(events)
            and events[-1].action in (FootballFourthDownAction.PUNT, FootballFourthDownAction.FIELD_GOAL)
            and self.available_challenge_copy_id is not None
        )
