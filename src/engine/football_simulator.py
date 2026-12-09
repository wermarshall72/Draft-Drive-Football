"""Caller-driven interactive football match resolution.

All randomness belongs to one ``FootballMatchSimulator`` instance for the
entire match. Yardage, clock, fatigue, and probability constants are prototype
values informed by available historical FBS summaries and arcade tuning.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from functools import lru_cache
from math import floor, isfinite
from numbers import Real
from types import MappingProxyType
from typing import Any, Mapping

from src.engine.football import (
    FootballBonusCardAction,
    DEFENSIVE_SCHEME_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballCardCopy,
    FootballCoach,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballDeckState,
    FootballFourthDownAction,
    FootballMatchEvent,
    FootballMatchResult,
    FootballMatchState,
    FootballMatchStatus,
    FootballPerkActivation,
    FootballPerkDecision,
    FootballPlayer,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballPlayResult,
    FootballRoster,
    FootballSpecialTeams,
    FootballAutomaticAction,
    FootballConversionAction,
    FootballCoinTossAction,
    FootballTeamSide,
    FootballTurnoverType,
    OFFENSIVE_PLAY_FAMILIES,
    OffensivePlayAction,
    PASS_FAMILIES,
    RUN_FAMILIES,
    OPENING_TOSS_CHOICES,
    OVERTIME_TOSS_CHOICES,
    TOSS_CALLS,
    match_state_from_save_data,
    match_state_to_save_data,
    matchup_for_scheme,
)
from src.engine.save_data import (
    required,
    optional,
    rng_from_data,
    rng_to_data,
)
from src.engine.football_coaches import (
    FootballCoachPerkKind,
    OFFENSIVE_POSITIONS,
    coaches_for_assignment,
)
from src.engine.football_player_catalog import coached_player_power, player_contribution_modifier
from src.engine.football_perk_context import (
    NO_PERK_INPUTS,
    FootballPerkEstimateInputs,
    estimate_perk_inputs,
    perk_history,
    scheme_keyed_defense,
    team_perks,
    used_bonus_copies,
)
from src.engine.football_fatigue import FULL_BARS, MIN_BARS, match_energy, power_kept
from src.engine.football_setups import NO_SETUP, setup_effect
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    starting_defensive_deck,
    starting_offensive_deck,
)

REGULATION_PERIOD_SECONDS = 720  # 12-minute halves (strategy step 6)
# College overtime (plan step 15) has no clock: every overtime period (one
# round, a drive for each team) holds this nominal value, which never runs.
OVERTIME_PERIOD_SECONDS = 240
# Every overtime drive starts 1st and 10 at the opponent's 25.
OVERTIME_START_YARDS = 75.0
# The coin toss's own stream (seeded from the match seed, saved), so the toss
# never moves the play RNG.
TOSS_RNG_SALT = 0xC014
FIRST_DOWN_YARDS = 10.0
GOAL_LINE_YARDS = 100.0
FIELD_GOAL_DISTANCE_BUFFER = 10.0

# Broad historical distance bands shape this provisional curve; it is not a
# verified 2022-2024 FBS distance-stratified aggregate.
FIELD_GOAL_POINTS = 3
TOUCHDOWN_POINTS = 6
SAFETY_POINTS = 2
INCOMPLETE_PASS_CLOCK_SECONDS = 5
PUNT_CLOCK_SECONDS = 10
FIELD_GOAL_CLOCK_SECONDS = 5
# Appended to a discard bonus card's event description when the opponent's
# defensive hand was already empty (the strip then says so).
NOTHING_TO_DISCARD = "Nothing to discard."
KICKOFF_CLOCK_SECONDS = 10
BONUS_CARD_CLOCK_SECONDS = 10
# The two-minute warning (plan step 14): in each regulation half the first
# clock-using action that starts above 2:00 and would end at or below it stops
# the clock at exactly 2:00 (``run_clock``).
TWO_MINUTE_WARNING_SECONDS = 120
KICKOFF_GROSS_YARDS = 65.0
PUNT_GROSS_MEAN_YARDS = 43.0
PUNT_GROSS_STANDARD_DEVIATION = 5.0
PUNT_RETURN_CHANCE = 0.48
PUNT_RETURN_MEAN_YARDS = 8.0
PUNT_RETURN_STANDARD_DEVIATION = 4.0
PUNT_BLOCK_CHANCE = 0.007
FIELD_GOAL_BLOCK_CHANCE = 0.005
BLOCKED_KICK_RECOVERY_CHANCE = 0.5
BLOCKED_KICK_OWN_RECOVERY_MEAN_YARDS = 4.0
BLOCKED_KICK_OWN_RECOVERY_STANDARD_DEVIATION = 3.0
BLOCKED_KICK_RETURN_MEAN_YARDS = 15.0
BLOCKED_KICK_RETURN_STANDARD_DEVIATION = 8.0
EXTRA_POINT_BLOCK_CHANCE = 0.003
KICKOFF_TOUCHBACK_CHANCE = 0.58
KICKOFF_RETURN_MEAN_YARDS = 25.0
KICKOFF_RETURN_STANDARD_DEVIATION = 6.0
KICKOFF_RETURN_TOUCHDOWN_CHANCE = 0.002
EXTRA_POINT_SUCCESS_CHANCE = 0.94
TWO_POINT_RETURN_TOUCHDOWN_CHANCE = 0.01
TOUCHBACK_START_YARDS = 25.0
MIN_PLAY_YARDAGE_SPREAD = 1.0
VOLATILITY_SPREAD_MULTIPLIER = 6.0
MAX_COACH_POWER_BONUS = 0.20
MAX_COACH_VOLATILITY_REDUCTION = 0.30
MAX_COACH_STAMINA_BONUS = 0.30
MAX_COACH_YARDAGE_DELTA = 0.50
MAX_COACH_RISK_REDUCTION = 0.75
MIN_COACH_CLOCK_MULTIPLIER = 0.75
MAX_COACH_CLOCK_MULTIPLIER = 1.25
MATCHED_SCHEME_DEFENSE_MULTIPLIER = 1.12
MATCHED_SCHEME_OFFENSE_MULTIPLIER = 0.96
MATCHED_SCHEME_YARDAGE_PENALTY = 0.5
PLAY_DEFENSE_BASELINE_YARDAGE_REDUCTION = 0.0
# The one global offense dial: yards added to every card's base yards.
OFFENSIVE_BASELINE_YARDAGE_BONUS = 0.0
POWER_YARDAGE_MULTIPLIER = 0.16
MATCHED_SCHEME_INCOMPLETE_BONUS = 0.04
MATCHUP_INCOMPLETE_SENSITIVITY = 0.16
MATCHUP_TURNOVER_SENSITIVITY = 0.04
MATCHED_SCHEME_TURNOVER_BONUS = 0.005
MIN_PLAY_YARDAGE = -5.0
MAX_PLAY_YARDAGE = 25.0
MAX_NONSCORING_RETURN_FIELD_POSITION = GOAL_LINE_YARDS - 1.0
MIN_INCOMPLETE_PROBABILITY = 0.08
MAX_INCOMPLETE_PROBABILITY = 0.65
MIN_INTERCEPTION_PROBABILITY = 0.005
MAX_INTERCEPTION_PROBABILITY = 0.12
MIN_FUMBLE_PROBABILITY = 0.003
MAX_FUMBLE_PROBABILITY = 0.10


@dataclass(frozen=True)
class FootballFamilyProfile:
    """One play family's risk and big-play model (docs/play-rebalance-proposal.md §1).

    ``spread`` adds to the players' volatility spread on the normal gain. Runs use
    ``fumble``; passes use ``incomplete`` and ``interception``. A clean run (no
    fumble) loses yards with ``loss_chance`` (1 to ``max_loss`` yards); a clean run
    or catch breaks away with ``breakaway_chance``, gaining a uniform roll in
    ``breakaway_yards``. When the defense call stops the family, the normal gain
    drops by ``stopped_yards``, turnovers rise by ``stopped_turnover``, losses by
    ``stopped_loss``, and the breakaway chance is multiplied by
    ``stopped_breakaway``; a stopped pass is sacked with ``stopped_sack`` before
    the throw (1 to ``max_sack`` yards). When the call does not stop the family
    the normal gain rises by ``open_yards`` (docs/strategy-proposal.md §4).
    """

    spread: float
    breakaway_chance: float
    breakaway_yards: tuple[float, float]
    incomplete: float = 0.0
    interception: float = 0.0
    fumble: float = 0.0
    loss_chance: float = 0.0
    max_loss: float = 0.0
    stopped_yards: float = 0.5
    stopped_incomplete: float = 0.04
    stopped_turnover: float = 0.005
    stopped_loss: float = 0.0
    stopped_breakaway: float = 0.5
    open_yards: float = 0.0
    stopped_sack: float = 0.0
    max_sack: float = 0.0

    def sack_probability(self, stopped: bool) -> float:
        return self.stopped_sack if stopped else 0.0

    def loss_probability(self, stopped: bool) -> float:
        return self.loss_chance + (self.stopped_loss if stopped else 0.0)

    def breakaway_probability(self, stopped: bool) -> float:
        return self.breakaway_chance * (self.stopped_breakaway if stopped else 1.0)


FAMILY_PROFILES = MappingProxyType({
    FootballCardFamily.TOSS_RUN: FootballFamilyProfile(
        spread=2.5, breakaway_chance=0.04, breakaway_yards=(15.0, 50.0),
        fumble=0.015, loss_chance=0.08, max_loss=5.0, open_yards=0.5,
        stopped_yards=2.0, stopped_turnover=0.015, stopped_loss=0.17, stopped_breakaway=0.4,
    ),
    FootballCardFamily.OPTION: FootballFamilyProfile(
        spread=3.0, breakaway_chance=0.04, breakaway_yards=(15.0, 55.0),
        fumble=0.02, loss_chance=0.08, max_loss=5.0, open_yards=0.5,
        stopped_yards=3.0, stopped_turnover=0.035, stopped_loss=0.24, stopped_breakaway=0.25,
    ),
    FootballCardFamily.INSIDE_RUN: FootballFamilyProfile(
        spread=1.5, breakaway_chance=0.025, breakaway_yards=(15.0, 45.0),
        fumble=0.012, loss_chance=0.06, max_loss=4.0, open_yards=0.25,
        stopped_yards=1.5, stopped_turnover=0.01, stopped_loss=0.12, stopped_breakaway=0.5,
    ),
    FootballCardFamily.SCREEN_PASS: FootballFamilyProfile(
        spread=3.0, breakaway_chance=0.035, breakaway_yards=(15.0, 50.0),
        incomplete=0.14, interception=0.012, open_yards=0.5,
        stopped_yards=2.0, stopped_incomplete=0.06, stopped_turnover=0.015,
        stopped_breakaway=0.4, stopped_sack=0.16, max_sack=5.0,
    ),
    FootballCardFamily.PA_PASS: FootballFamilyProfile(
        spread=3.0, breakaway_chance=0.05, breakaway_yards=(20.0, 55.0),
        incomplete=0.30, interception=0.025, open_yards=0.5,
        stopped_yards=1.5, stopped_incomplete=0.08, stopped_turnover=0.02,
        stopped_breakaway=0.4, stopped_sack=0.09, max_sack=7.0,
    ),
    FootballCardFamily.DEEP_PASS: FootballFamilyProfile(
        spread=5.0, breakaway_chance=0.09, breakaway_yards=(25.0, 75.0),
        incomplete=0.45, interception=0.045, open_yards=0.75,
        stopped_yards=2.0, stopped_incomplete=0.08, stopped_turnover=0.03,
        stopped_breakaway=0.3, stopped_sack=0.05, max_sack=8.0,
    ),
})


_OFFENSIVE_EXTRA_DRAW_ACTIONS = frozenset(
    (
        FootballBonusCardAction.OFFENSIVE_DRAW,
        FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
    )
)
_PASS_PLAYS = frozenset(
    definition.action
    for definition in OFFENSIVE_PLAY_CATALOG.values()
    if definition.family in PASS_FAMILIES
)
_BASE_YARDAGE = {
    definition.action: definition.base_yards
    for definition in OFFENSIVE_PLAY_CATALOG.values()
}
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


def coach_upgrade_magnitude(
    upgrades: tuple[FootballCoachUpgradeEffect, ...],
    kind: FootballCoachUpgradeKind,
    *,
    family: FootballCardFamily | None = None,
) -> float:
    if (
        not isinstance(upgrades, tuple)
        or any(not isinstance(upgrade, FootballCoachUpgradeEffect) for upgrade in upgrades)
        or not isinstance(kind, FootballCoachUpgradeKind)
    ):
        raise ValueError("Coach effect lookup requires typed immutable upgrades.")
    return sum(
        upgrade.magnitude
        for upgrade in upgrades
        if upgrade.kind is kind
        and (family is None or upgrade.family is family)
    )


def coach_power_multiplier(
    upgrades: tuple[FootballCoachUpgradeEffect, ...], *, offense: bool
) -> float:
    kind = (FootballCoachUpgradeKind.OFFENSE_POWER_BOOST if offense
            else FootballCoachUpgradeKind.DEFENSE_POWER_BOOST)
    return 1.0 + min(MAX_COACH_POWER_BONUS, coach_upgrade_magnitude(upgrades, kind))


def coach_volatility_multiplier(
    upgrades: tuple[FootballCoachUpgradeEffect, ...], *, offense: bool
) -> float:
    kind = (FootballCoachUpgradeKind.OFFENSE_VOLATILITY_REDUCTION if offense
            else FootballCoachUpgradeKind.DEFENSE_VOLATILITY_REDUCTION)
    return 1.0 - min(MAX_COACH_VOLATILITY_REDUCTION, coach_upgrade_magnitude(upgrades, kind))


def coach_stamina_bonus(
    upgrades: tuple[FootballCoachUpgradeEffect, ...], *, offense: bool
) -> float:
    kind = (FootballCoachUpgradeKind.OFFENSE_STAMINA_BOOST if offense
            else FootballCoachUpgradeKind.DEFENSE_STAMINA_BOOST)
    return min(MAX_COACH_STAMINA_BONUS, coach_upgrade_magnitude(upgrades, kind))


def effective_player_stamina(player: FootballPlayer, stamina_bonus: float) -> float:
    return min(1.0, player.stamina + min(stamina_bonus, MAX_COACH_STAMINA_BONUS))


def coached_player_baseline_stats(
    roster: FootballRoster,
    position: FootballPosition,
    upgrades: tuple[FootballCoachUpgradeEffect, ...],
) -> tuple[float, float, float]:
    """Power, volatility and stamina without play-specific effects or fatigue."""
    player = roster.players[position]
    offense = position in OFFENSIVE_POSITIONS
    coach = coaches_for_assignment(roster.coach_assignment)[0 if offense else 1]
    modifier = coach.position_modifiers[position] if coach is not None else 0.0
    power = coached_player_power(player, modifier) * coach_power_multiplier(upgrades, offense=offense)
    volatility = player.volatility * coach_volatility_multiplier(upgrades, offense=offense)
    stamina = effective_player_stamina(player, coach_stamina_bonus(upgrades, offense=offense))
    return power, volatility, stamina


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


def adjusted_offensive_play_clock_seconds(
    base_seconds: int,
    upgrades: tuple[FootballCoachUpgradeEffect, ...],
) -> int:
    if isinstance(base_seconds, bool) or not isinstance(base_seconds, int) or base_seconds < 1:
        raise ValueError("Offensive play clock duration must be a positive integer.")
    delta = coach_upgrade_magnitude(
        upgrades, FootballCoachUpgradeKind.OFFENSIVE_PLAY_CLOCK_DELTA
    )
    multiplier = _clamp(
        1.0 + delta,
        MIN_COACH_CLOCK_MULTIPLIER,
        MAX_COACH_CLOCK_MULTIPLIER,
    )
    return max(1, floor(base_seconds * multiplier + 0.5))


def run_clock(state: FootballMatchState, seconds: int) -> int:
    """The period clock after an action that uses ``seconds`` from ``state``.

    Every action that runs the clock goes through here. In a regulation half
    (periods 1-2) an action that starts above 2:00 and would end at or below it
    stops at exactly 2:00 (the two-minute warning); once the clock is at 2:00 or
    less no action can start above it, so it happens once per half. Overtime
    has no clock (nothing runs it), and untimed actions (0 seconds) are
    unchanged; the clock never goes below 0.
    """
    clock = state.game_clock_seconds
    if state.period >= 3:
        return clock
    after = max(0, clock - seconds)
    if (
        state.period <= 2
        and clock > TWO_MINUTE_WARNING_SECONDS >= after
        and seconds > 0
    ):
        return TWO_MINUTE_WARNING_SECONDS
    return after


def clock_used(state: FootballMatchState, seconds: int) -> int:
    """Seconds an action costing ``seconds`` actually takes off ``state``'s clock."""
    return state.game_clock_seconds - run_clock(state, seconds)


def is_two_minute_warning(event: FootballMatchEvent) -> bool:
    """True when ``event`` is the action that stopped the clock at 2:00.

    Derived from the event alone (nothing is saved): a regulation event that
    used clock and ended at exactly 2:00 started above it. An action that
    happens to end at exactly 2:00 is the warning too: the clock stops there.
    """
    return (
        event.period <= 2
        and event.game_clock_seconds == TWO_MINUTE_WARNING_SECONDS
        and event.clock_seconds_used > 0
    )


def full_clock_seconds(state: FootballMatchState, event: FootballMatchEvent) -> int | None:
    """The clock ``event``'s snap or kick would have used with time to spare.

    Mirrors the clock step of ``resolve_offensive_play`` (incomplete passes 5 s;
    else the card's time with the offense's coach clock upgrades, Hurry-Up
    Captain's cap, then Four-Minute Drill and Keep It Inbounds) and the fixed
    punt, field-goal, and kickoff times; the two-minute stop and the end of a
    period can only take less. None for untimed actions (conversions, calls,
    bonus cards).
    """
    action = event.action
    if action is FootballFourthDownAction.PUNT:
        return PUNT_CLOCK_SECONDS
    if action is FootballFourthDownAction.FIELD_GOAL:
        return FIELD_GOAL_CLOCK_SECONDS
    if action is FootballAutomaticAction.KICKOFF:
        return KICKOFF_CLOCK_SECONDS
    result = event.play_result
    if not isinstance(action, OffensivePlayAction) or result is None or result.conversion_attempt:
        return None
    if result.incomplete:
        return INCOMPLETE_PASS_CLOCK_SECONDS
    offense = _event_offense(state, event)
    upgrades = (
        state.team_a_coach_upgrades
        if offense is FootballTeamSide.TEAM_A
        else state.team_b_coach_upgrades
    )
    seconds = adjusted_offensive_play_clock_seconds(
        OFFENSIVE_PLAY_CATALOG[result.offensive_play.value].clock_seconds, upgrades,
    )
    for activation in result.perk_activations:
        if activation.kind is FootballPlayerPerkKind.HURRY_UP_CAPTAIN:
            seconds = int(activation.value)
    for activation in result.perk_activations:
        if activation.kind in (
            FootballPlayerPerkKind.FOUR_MINUTE_DRILL,
            FootballPlayerPerkKind.KEEP_IT_INBOUNDS,
        ):
            seconds += int(activation.value)
    return max(1, seconds)


def _event_offense(state: FootballMatchState, event: FootballMatchEvent) -> FootballTeamSide:
    """The team that had the ball when ``event`` happened (from the event before it)."""
    index = event.sequence - 1  # sequences count from 1
    events = state.match_events
    if 1 <= index <= len(events):
        return events[index - 1].possession
    return event.possession


def playable_bonus_copy_ids(state: FootballMatchState, side: FootballTeamSide) -> tuple[str, ...]:
    """Bonus cards ``side`` could play right now, in hand order (plan step 13).

    Only at ``side``'s own offensive play decision with clock left: each card in
    its offensive hand that is not Challenge (played only from its prompt) and
    not already played this half. Two-point tries, fourth-down choices, and the
    defense never have one.
    """
    if (
        state.status is not FootballMatchStatus.IN_PROGRESS
        or state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
        or state.possession is not side
        or state.game_clock_seconds <= 0
    ):
        return ()
    deck = state.team_a_offense_deck if side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
    if deck is None:
        return ()
    used = used_bonus_copies(state, side)
    return tuple(
        card.copy_id
        for card in deck.hand
        if card.card_id in BONUS_CARD_CATALOG
        and BONUS_CARD_CATALOG[card.card_id].action is not FootballBonusCardAction.CHALLENGE
        and card.copy_id not in used
    )


def bonus_card_required(state: FootballMatchState, side: FootballTeamSide | None = None) -> bool:
    """True when ``side``'s offensive hand has no play card but a playable bonus card.

    Then the basic fallback run is not allowed: a bonus card must be played (it
    replaces itself, so it may draw a play). ``side`` defaults to the offense.
    """
    side = state.possession if side is None else side
    deck = state.team_a_offense_deck if side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
    if deck is None or any(card.card_id in OFFENSIVE_PLAY_CATALOG for card in deck.hand):
        return False
    return bool(playable_bonus_copy_ids(state, side))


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


def _opponent(side: FootballTeamSide) -> FootballTeamSide:
    return (
        FootballTeamSide.TEAM_B
        if side is FootballTeamSide.TEAM_A
        else FootballTeamSide.TEAM_A
    )


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def _drive_yards_remaining(position: float) -> float:
    return max(0.0, GOAL_LINE_YARDS - position)


def _scheme_matches_play(
    scheme: DefensiveSchemeAction | None, play: OffensivePlayAction
) -> bool:
    return scheme is not None and play in matchup_for_scheme(scheme)[1]


@dataclass(frozen=True)
class FootballMatchupPower:
    offense: float
    defense: float
    scheme_matches_play: bool


@dataclass(frozen=True)
class FootballPlayEstimate:
    """Expected play result from the same matchup and risk model as resolution."""

    matchup: FootballMatchupPower
    family: FootballCardFamily
    yards_on_success: float
    yardage_spread: float
    incomplete_probability: float
    turnover_probability: float
    interception_return_yards: float = 0.0
    active_perks: frozenset[FootballCoachPerkKind] = frozenset()
    # Player perks that shaped this estimate (power, counters, yards, odds).
    player_perks: tuple[FootballPerkActivation, ...] = ()
    keep_read: bool = False
    # A stopped pass is sacked before the throw with this chance (never on a 2-pt try).
    sack_probability: float = 0.0
    # Setups (docs/strategy-proposal.md §5) multiply the breakaway chance.
    breakaway_scale: float = 1.0

    def big_play_chances(self) -> tuple[float, float]:
        """(loss chance, breakaway chance) on a clean run or catch."""
        profile = FAMILY_PROFILES[self.family]
        stopped = self.matchup.scheme_matches_play
        loss = 0.0 if self.keep_read else profile.loss_probability(stopped)
        return loss, min(1.0 - loss, profile.breakaway_probability(stopped) * self.breakaway_scale)

    @property
    def clean_yards(self) -> float:
        """Expected yards of a clean run or catch, losses and breakaways included."""
        profile = FAMILY_PROFILES[self.family]
        loss, breakaway = self.big_play_chances()
        low, high = profile.breakaway_yards
        return (
            (1.0 - loss - breakaway) * self.yards_on_success
            - loss * (1.0 + profile.max_loss) / 2.0
            + breakaway * max(self.yards_on_success, (low + high) / 2.0)
        )

    @property
    def expected_yards(self) -> float:
        if self.family in PASS_FAMILIES:
            thrown = (
                self.clean_yards
                * (1.0 - self.incomplete_probability)
                * (1.0 - self.turnover_probability)
            )
            sack_yards = -(1.0 + FAMILY_PROFILES[self.family].max_sack) / 2.0
            return (1.0 - self.sack_probability) * thrown + self.sack_probability * sack_yards
        lower = self.yards_on_success - self.yardage_spread
        upper = self.yards_on_success + self.yardage_spread
        if upper <= 0:
            fumble_yards = self.yards_on_success
        elif lower >= 0:
            fumble_yards = 0.0
        else:
            fumble_yards = -(lower * lower) / (4.0 * self.yardage_spread)
        return (
            self.clean_yards * (1.0 - self.turnover_probability)
            + fumble_yards * self.turnover_probability
        )

    def first_down_probability(self, yards_to_go: float) -> float:
        if yards_to_go <= 0:
            raise ValueError("First-down distance must be positive.")
        if yards_to_go <= self.yards_on_success - self.yardage_spread:
            normal_probability = 1.0
        elif yards_to_go >= self.yards_on_success + self.yardage_spread:
            normal_probability = 0.0
        else:
            normal_probability = (
                self.yards_on_success + self.yardage_spread - yards_to_go
            ) / (2 * self.yardage_spread)
        loss, breakaway = self.big_play_chances()
        low, high = FAMILY_PROFILES[self.family].breakaway_yards
        breakaway_probability = (
            1.0 if yards_to_go <= low else _clamp((high - yards_to_go) / (high - low), 0.0, 1.0)
        )
        yardage_probability = (
            (1.0 - loss - breakaway) * normal_probability
            + breakaway * max(normal_probability, breakaway_probability)
        )
        return (1.0 - self.sack_probability) * yardage_probability * (
            1.0
            - self.incomplete_probability
            - (1.0 - self.incomplete_probability) * self.turnover_probability
        )


def _play_risk_probabilities(
    play: OffensivePlayAction,
    matchup: FootballMatchupPower,
    *,
    incomplete_bonus: float = 0.0,
    turnover_bonus: float = 0.0,
    interception_risk_reduction: float = 0.0,
    keep_read: bool = False,
) -> tuple[float, float]:
    """(incompletion, conditional turnover) chances from the family profile."""
    power_total = max(1.0, matchup.offense + matchup.defense)
    defensive_edge = (matchup.defense - matchup.offense) / power_total
    family = OFFENSIVE_PLAY_FAMILIES[play]
    profile = FAMILY_PROFILES[family]
    stopped = matchup.scheme_matches_play
    stopped_turnover = profile.stopped_turnover if stopped else 0.0
    if family in RUN_FAMILIES:
        if keep_read:
            return 0.0, 0.0  # Keep Read: the Toss Run cannot fumble.
        fumble = (
            profile.fumble
            + defensive_edge * MATCHUP_TURNOVER_SENSITIVITY
            + stopped_turnover
            + turnover_bonus
        )
        return 0.0, _clamp(fumble, MIN_FUMBLE_PROBABILITY, MAX_FUMBLE_PROBABILITY)
    incomplete = (
        profile.incomplete
        + defensive_edge * MATCHUP_INCOMPLETE_SENSITIVITY
        + (profile.stopped_incomplete if stopped else 0.0)
        + incomplete_bonus
    )
    interception = (
        profile.interception
        + defensive_edge * MATCHUP_TURNOVER_SENSITIVITY
        + stopped_turnover
        + turnover_bonus
    )
    incomplete = _clamp(incomplete, MIN_INCOMPLETE_PROBABILITY, MAX_INCOMPLETE_PROBABILITY)
    interception = _clamp(interception, MIN_INTERCEPTION_PROBABILITY, MAX_INTERCEPTION_PROBABILITY)
    interception = _clamp(
        interception
        * (1.0 - min(interception_risk_reduction, MAX_COACH_RISK_REDUCTION)),
        0.0,
        MAX_INTERCEPTION_PROBABILITY,
    )
    return incomplete, interception


def _active_play_perks(
    offense_roster: FootballRoster,
    defense_roster: FootballRoster,
    play: OffensivePlayAction,
    scheme: DefensiveSchemeAction,
    *,
    down: int,
    drive_events: tuple[FootballMatchEvent, ...],
    is_conversion: bool,
) -> tuple[float, float, float, float, frozenset[FootballCoachPerkKind]]:
    offense_coach, _ = coaches_for_assignment(offense_roster.coach_assignment)
    _, defense_coach = coaches_for_assignment(defense_roster.coach_assignment)
    offense_perk = offense_coach.perk if offense_coach is not None else None
    defense_perk = defense_coach.perk if defense_coach is not None else None
    family = OFFENSIVE_PLAY_CATALOG[play.value].family
    is_run = family in RUN_FAMILIES
    active: set[FootballCoachPerkKind] = set()
    yardage_bonus = 0.0
    incomplete_bonus = 0.0
    turnover_bonus = 0.0
    interception_return_yards = 0.0

    if (
        is_run
        and offense_perk is not None
        and offense_perk.kind is FootballCoachPerkKind.FIRST_RUN_YARDS
        and not any(
            isinstance(event.action, OffensivePlayAction)
            and OFFENSIVE_PLAY_CATALOG[event.action.value].family
            in RUN_FAMILIES
            for event in drive_events
        )
    ):
        active.add(offense_perk.kind)
        yardage_bonus += offense_perk.value
    if (
        not is_run
        and offense_perk is not None
        and offense_perk.kind is FootballCoachPerkKind.FIRST_COMPLETED_PASS_YARDS
        and not any(
            event.play_result is not None
            and isinstance(event.action, OffensivePlayAction)
            and OFFENSIVE_PLAY_CATALOG[event.action.value].family
            in PASS_FAMILIES
            and not event.play_result.incomplete
            and not event.play_result.turnover
            for event in drive_events
        )
    ):
        active.add(offense_perk.kind)
        yardage_bonus += offense_perk.value
    if (
        not is_run
        and not is_conversion
        and down == 1
        and offense_perk is not None
        and offense_perk.kind is FootballCoachPerkKind.FIRST_DOWN_PASS_YARDS
    ):
        active.add(offense_perk.kind)
        yardage_bonus += offense_perk.value
    if (
        is_run
        and play in matchup_for_scheme(scheme)[1]
        and defense_perk is not None
        and defense_perk.kind is FootballCoachPerkKind.MATCHED_RUN_YARDS_REDUCTION
    ):
        active.add(defense_perk.kind)
        yardage_bonus -= defense_perk.value
    if (
        not is_conversion
        and down == 4
        and offense_perk is not None
        and offense_perk.kind is FootballCoachPerkKind.FOURTH_DOWN_PLAY_YARDS
    ):
        active.add(offense_perk.kind)
        yardage_bonus += offense_perk.value
    if (
        not is_run
        and defense_perk is not None
        and play in matchup_for_scheme(scheme)[1]
        and defense_perk.kind
        is FootballCoachPerkKind.MATCHED_PASS_INCOMPLETE_BONUS
    ):
        active.add(defense_perk.kind)
        incomplete_bonus += defense_perk.value
    if (
        not is_run
        and defense_perk is not None
        and play in matchup_for_scheme(scheme)[1]
        and defense_perk.kind
        is FootballCoachPerkKind.MATCHED_PASS_INTERCEPTION_BONUS
    ):
        active.add(defense_perk.kind)
        turnover_bonus += defense_perk.value
    if (
        not is_run
        and defense_perk is not None
        and defense_perk.kind is FootballCoachPerkKind.INTERCEPTION_RETURN_YARDS
    ):
        active.add(defense_perk.kind)
        interception_return_yards = defense_perk.value

    return (
        yardage_bonus,
        incomplete_bonus,
        turnover_bonus,
        interception_return_yards,
        frozenset(active),
    )


def calculate_play_estimate(
    offense_roster: FootballRoster,
    defense_roster: FootballRoster,
    play: OffensivePlayAction,
    scheme: DefensiveSchemeAction,
    *,
    offense_energy: Mapping[FootballPosition, float] | None = None,
    defense_energy: Mapping[FootballPosition, float] | None = None,
    down: int = 1,
    drive_events: tuple[FootballMatchEvent, ...] = (),
    is_conversion: bool = False,
    yardage_bonus: float = 0.0,
    completion_bonus: float = 0.0,
    offense_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = (),
    defense_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = (),
    perk_inputs: FootballPerkEstimateInputs = NO_PERK_INPUTS,
) -> FootballPlayEstimate:
    if not isinstance(perk_inputs, FootballPerkEstimateInputs):
        raise ValueError("Player-perk inputs must be FootballPerkEstimateInputs.")
    if not isfinite(yardage_bonus) or not isfinite(completion_bonus):
        raise ValueError("Play bonuses must be finite numbers.")
    if any(
        not isinstance(upgrades, tuple)
        or any(
            not isinstance(upgrade, FootballCoachUpgradeEffect)
            for upgrade in upgrades
        )
        for upgrades in (offense_coach_upgrades, defense_coach_upgrades)
    ):
        raise ValueError("Play estimates require typed immutable coach upgrades.")
    matchup = calculate_matchup_power(
        offense_roster,
        defense_roster,
        play,
        scheme,
        offense_energy=offense_energy,
        defense_energy=defense_energy,
        offense_coach_upgrades=offense_coach_upgrades,
        defense_coach_upgrades=defense_coach_upgrades,
        perk_inputs=perk_inputs,
    )
    (
        contextual_yardage_bonus,
        incomplete_bonus,
        turnover_bonus,
        interception_return_yards,
        active_perks,
    ) = _active_play_perks(
        offense_roster,
        defense_roster,
        play,
        scheme,
        down=down,
        drive_events=drive_events,
        is_conversion=is_conversion,
    )
    offense_players = tuple(
        offense_roster.players[position]
        for position in OFFENSIVE_PLAY_CATALOG[play.value].contributors
    )
    defense_players = tuple(
        defense_roster.players[position]
        for position in DEFENSIVE_SCHEME_CATALOG[scheme.value].contributors
    )
    offense_volatility_multiplier = coach_volatility_multiplier(offense_coach_upgrades, offense=True)
    defense_volatility_multiplier = coach_volatility_multiplier(defense_coach_upgrades, offense=False)
    spread = max(
        MIN_PLAY_YARDAGE_SPREAD,
        (
            sum(player.volatility for player in offense_players)
            * offense_volatility_multiplier
            / len(offense_players)
            + sum(player.volatility for player in defense_players)
            * defense_volatility_multiplier
            / len(defense_players)
        )
        * VOLATILITY_SPREAD_MULTIPLIER,
    ) + FAMILY_PROFILES[OFFENSIVE_PLAY_CATALOG[play.value].family].spread
    offensive_family = OFFENSIVE_PLAY_CATALOG[play.value].family
    defensive_family = DEFENSIVE_SCHEME_FAMILIES[scheme]
    # Setups and repeats from this drive's previous snap (§5); never on a 2-pt try.
    setup = NO_SETUP if is_conversion else setup_effect(drive_events, play)
    family_yardage_delta = coach_upgrade_magnitude(
        offense_coach_upgrades,
        FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
        family=offensive_family,
    )
    if defensive_family is offensive_family:
        family_yardage_delta -= coach_upgrade_magnitude(
            defense_coach_upgrades,
            FootballCoachUpgradeKind.DEFENSIVE_FAMILY_YARDAGE_REDUCTION,
            family=offensive_family,
        )
    yards = (
        _BASE_YARDAGE[play]
        - PLAY_DEFENSE_BASELINE_YARDAGE_REDUCTION
        + OFFENSIVE_BASELINE_YARDAGE_BONUS
        + (matchup.offense - matchup.defense) * POWER_YARDAGE_MULTIPLIER
        - (
            FAMILY_PROFILES[offensive_family].stopped_yards
            if matchup.scheme_matches_play
            else -FAMILY_PROFILES[offensive_family].open_yards
        )
        + yardage_bonus
        + completion_bonus
        + contextual_yardage_bonus
        + perk_inputs.yards
        + setup.yards
    )
    family_yardage_multiplier = _clamp(
        1.0 + (
            family_yardage_delta
            if yards >= 0.0
            else -family_yardage_delta
        ),
        1.0 - MAX_COACH_YARDAGE_DELTA,
        1.0 + MAX_COACH_YARDAGE_DELTA,
    )
    yards *= family_yardage_multiplier
    yards = _clamp(yards, MIN_PLAY_YARDAGE, MAX_PLAY_YARDAGE)
    interception_risk_reduction = coach_upgrade_magnitude(
        offense_coach_upgrades,
        FootballCoachUpgradeKind.INTERCEPTION_RISK_REDUCTION,
    )
    incomplete, conditional_turnover = _play_risk_probabilities(
        play,
        matchup,
        incomplete_bonus=incomplete_bonus + perk_inputs.incomplete + setup.incomplete,
        turnover_bonus=turnover_bonus + perk_inputs.interception,
        interception_risk_reduction=interception_risk_reduction,
        keep_read=perk_inputs.keep_read,
    )
    return FootballPlayEstimate(
        matchup,
        OFFENSIVE_PLAY_CATALOG[play.value].family,
        yards,
        spread,
        incomplete,
        conditional_turnover,
        interception_return_yards,
        active_perks,
        perk_inputs.activations,
        perk_inputs.keep_read,
        sack_probability=(
            0.0 if is_conversion
            else FAMILY_PROFILES[offensive_family].sack_probability(matchup.scheme_matches_play)
        ),
        breakaway_scale=setup.breakaway,
    )


@lru_cache(maxsize=None)
def calculate_standardized_play_estimate(
    play: OffensivePlayAction,
) -> FootballPlayEstimate:
    """Estimate a card against equal, rested, uncoached players and a non-counter."""
    if not isinstance(play, OffensivePlayAction):
        raise ValueError("Standardized play estimate requires an OffensivePlayAction.")

    def neutral_roster(name: str) -> FootballRoster:
        players = {
            position: FootballPlayer(
                name=f"{name} {position.value}",
                position=position,
                power=10.0,
                volatility=0.0,
                stamina=1.0,
            )
            for position in FootballPosition
        }
        return FootballRoster(
            team_name=name,
            players=players,
            coach=FootballCoach(f"{name} Coach"),
            special_teams=FootballSpecialTeams(f"{name} Special Teams"),
        )

    family = OFFENSIVE_PLAY_FAMILIES[play]
    scheme = next(
        scheme
        for scheme, scheme_family in DEFENSIVE_SCHEME_FAMILIES.items()
        if scheme_family is not family
    )
    return calculate_play_estimate(
        neutral_roster("Neutral Offense"),
        neutral_roster("Neutral Defense"),
        play,
        scheme,
        down=1,
    )


def _drive_events_for_state(
    state: FootballMatchState,
    possession: FootballTeamSide,
) -> tuple[FootballMatchEvent, ...]:
    if state.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
        return ()  # the next drive has not started yet
    for index in range(len(state.match_events) - 1, -1, -1):
        event = state.match_events[index]
        if (
            isinstance(event.action, DefensiveSchemeAction)
            and event.possession is possession
        ):
            return state.match_events[index + 1 :]
    return ()


def current_drive_events(
    state: FootballMatchState, side: FootballTeamSide,
) -> tuple[FootballMatchEvent, ...]:
    """The events of ``side``'s drive in progress since its defense call (none
    while a new drive's call is awaited)."""
    return _drive_events_for_state(state, side)


def calculate_match_play_estimate(
    state: FootballMatchState,
    play: OffensivePlayAction,
    *,
    scheme: DefensiveSchemeAction | None = None,
    offense_side: FootballTeamSide | None = None,
    is_conversion: bool = False,
    rested_defense: bool = False,
) -> FootballPlayEstimate:
    """The estimate for ``play`` against ``scheme`` (default: the call in force),
    with every player's real energy; ``rested_defense`` treats the defenders as
    fresh (the blind estimate: their energy would reveal past calls)."""
    if not isinstance(state, FootballMatchState):
        raise ValueError("Play estimate requires a FootballMatchState.")
    if not isinstance(play, OffensivePlayAction):
        raise ValueError("Play estimate requires an offensive play.")
    side = offense_side or state.possession
    active_scheme = scheme or state.current_drive_defensive_scheme
    if active_scheme is None:
        raise ValueError("Play estimate requires a defensive scheme.")
    offense = state.team_a if side is FootballTeamSide.TEAM_A else state.team_b
    defense = state.team_b if side is FootballTeamSide.TEAM_A else state.team_a
    energy = match_energy(state)
    defending = _opponent(side)
    return calculate_play_estimate(
        offense,
        defense,
        play,
        active_scheme,
        offense_energy={
            position: value for (owner, position), value in energy.items() if owner is side
        },
        defense_energy=None if rested_defense else {
            position: value for (owner, position), value in energy.items() if owner is defending
        },
        down=state.down,
        drive_events=_drive_events_for_state(state, side),
        is_conversion=is_conversion,
        perk_inputs=estimate_perk_inputs(
            state, side, play, active_scheme, is_conversion=is_conversion,
        ),
        offense_coach_upgrades=(
            state.team_a_coach_upgrades
            if side is FootballTeamSide.TEAM_A
            else state.team_b_coach_upgrades
        ),
        defense_coach_upgrades=(
            state.team_b_coach_upgrades
            if side is FootballTeamSide.TEAM_A
            else state.team_a_coach_upgrades
        ),
    )


@dataclass(frozen=True)
class FootballBlindPlayEstimate:
    """The offense's expected result when it cannot see the defense's call.

    ``components`` pairs each defense-call family the defending team owns with its
    share of that team's whole owned defensive deck and the ordinary estimate
    against that family. Every figure is the weighted average of those estimates.
    ``player_perks`` keeps only perks whose firing does not depend on the call.
    """

    family: FootballCardFamily
    components: tuple[tuple[float, FootballPlayEstimate], ...]
    player_perks: tuple[FootballPerkActivation, ...] = ()
    keep_read: bool = False

    def _average(self, value) -> float:
        return sum(weight * value(estimate) for weight, estimate in self.components)

    @property
    def expected_yards(self) -> float:
        return self._average(lambda estimate: estimate.expected_yards)

    @property
    def yards_on_success(self) -> float:
        return self._average(lambda estimate: estimate.yards_on_success)

    @property
    def incomplete_probability(self) -> float:
        return self._average(lambda estimate: estimate.incomplete_probability)

    @property
    def turnover_probability(self) -> float:
        return self._average(lambda estimate: estimate.turnover_probability)

    @property
    def sack_probability(self) -> float:
        return self._average(lambda estimate: estimate.sack_probability)

    def first_down_probability(self, yards_to_go: float) -> float:
        return self._average(lambda estimate: estimate.first_down_probability(yards_to_go))


def defense_call_weights(
    state: FootballMatchState, defense_side: FootballTeamSide
) -> tuple[tuple[DefensiveSchemeAction, float], ...]:
    """One representative call per family the defense owns, weighted by its copies.

    Counts every owned scheme copy in the defending team's deck (never its hand or
    its active call). Without a deck, each family counts once.
    """
    deck = getattr(state, f"{defense_side.value}_defense_deck")
    counts: dict[FootballCardFamily, int] = {}
    representative: dict[FootballCardFamily, DefensiveSchemeAction] = {}
    if isinstance(deck, FootballDeckState):
        for card in deck.owned:
            definition = DEFENSIVE_SCHEME_CATALOG.get(card.card_id)
            if definition is None:
                continue
            family = DEFENSIVE_SCHEME_FAMILIES[definition.action]
            counts[family] = counts.get(family, 0) + 1
            representative.setdefault(family, definition.action)
    if not counts:
        for scheme, family in DEFENSIVE_SCHEME_FAMILIES.items():
            if family not in counts:
                counts[family] = 1
                representative[family] = scheme
    total = sum(counts.values())
    return tuple(
        (representative[family], counts[family] / total)
        for family in FootballCardFamily
        if family in counts
    )


def calculate_blind_play_estimate(
    state: FootballMatchState,
    play: OffensivePlayAction,
    *,
    offense_side: FootballTeamSide | None = None,
    is_conversion: bool = False,
) -> FootballBlindPlayEstimate:
    """The offense's estimate without knowing the defense's real call.

    Averages ``calculate_match_play_estimate`` over the defending team's possible
    calls, weighted by its whole owned defensive deck. It never reads the active
    call (``current_drive_defensive_scheme``), so changing that call leaves the
    result unchanged. The offense's own players use their real energy; the
    defenders count as fully rested, because their real energy depends on their
    past calls. Previews and AI offense use this; resolution uses the real call
    and everyone's real energy.
    """
    if not isinstance(state, FootballMatchState):
        raise ValueError("Play estimate requires a FootballMatchState.")
    if not isinstance(play, OffensivePlayAction):
        raise ValueError("Play estimate requires an offensive play.")
    side = offense_side or state.possession
    components = tuple(
        (
            weight,
            calculate_match_play_estimate(
                state, play, scheme=scheme, offense_side=side, is_conversion=is_conversion,
                rested_defense=True,  # their defenders' energy would reveal past calls
            ),
        )
        for scheme, weight in defense_call_weights(state, _opponent(side))
    )
    first = components[0][1]
    return FootballBlindPlayEstimate(
        family=first.family,
        components=components,
        player_perks=tuple(
            activation for activation in first.player_perks
            if scheme_keyed_defense(activation) is None
        ),
        keep_read=first.keep_read,
    )


# Coach-perk effect lines that fire only when the defense's call stops the play;
# the offense must not see them while the defense's call is secret.
SCHEME_KEYED_COACH_EFFECT_PREFIXES = ("Coverage:", "Pressure / Blitz:", "Run Stop:")


def _play_perk_effect_messages(
    estimate: FootballPlayEstimate,
    play: OffensivePlayAction,
    *,
    incomplete: bool,
    turnover: bool,
) -> tuple[str, ...]:
    active = estimate.active_perks
    effects: list[str] = []
    if FootballCoachPerkKind.MATCHED_PASS_INCOMPLETE_BONUS in active:
        effects.append("Coverage: +5 percentage points to incompletion chance")
    if FootballCoachPerkKind.MATCHED_PASS_INTERCEPTION_BONUS in active:
        effects.append("Pressure / Blitz: +5 percentage points to interception chance")
    if FootballCoachPerkKind.FIRST_RUN_YARDS in active:
        effects.append(
            "Ground and Pound: first run attempt used; turnover prevented the bonus"
            if turnover
            else "Ground and Pound: +3 yards on the first run"
        )
    if not incomplete and not turnover:
        if FootballCoachPerkKind.FIRST_COMPLETED_PASS_YARDS in active:
            effects.append("Air Raid: +3 yards on the first completed pass")
        if FootballCoachPerkKind.FIRST_DOWN_PASS_YARDS in active:
            effects.append("Pro Style: +2 yards on a first-down pass")
        if (
            estimate.family in RUN_FAMILIES
            and FootballCoachPerkKind.MATCHED_RUN_YARDS_REDUCTION in active
        ):
            effects.append("Run Stop: -2 yards on a stopped run")
        if FootballCoachPerkKind.FOURTH_DOWN_PLAY_YARDS in active:
            effects.append("Option / Spread: +1 yard on a fourth-down play")
    return tuple(effects)


def _swapped_scheme(event: FootballMatchEvent) -> DefensiveSchemeAction | None:
    """The call an event put in force mid-drive: Green Dog's swap or a Hard reset."""
    if event.defense_reset is not None:
        return DEFENSIVE_SCHEME_CATALOG[event.defense_reset[0]].action
    if event.action is FootballPerkDecision.GREEN_DOG_SWAP and event.card_id:
        return DEFENSIVE_SCHEME_CATALOG[event.card_id].action
    return None


def active_scheme_copy_id(state: FootballMatchState) -> str | None:
    """The card copy of the call in force: its drive's call, a Green Dog swap, or a
    Hard rival's reset, whichever came last."""
    for event in reversed(state.match_events):
        if event.defense_reset is not None:
            return event.defense_reset[1]
        if event.action is FootballPerkDecision.GREEN_DOG_SWAP:
            return event.card_copy_id
        if isinstance(event.action, DefensiveSchemeAction):
            return event.card_copy_id
    return None


def defense_reset_allowed(state: FootballMatchState) -> bool:
    """Can the defense change its call now (docs/strategy-proposal.md §2.3)?

    Only right after an offensive snap of this drive that left the offense on a
    new first down (no score, turnover, or period change), while it chooses its
    next play with clock left; once per drive; and only when the call in force is
    a card sitting in the defense's discard pile, so the swap leaves every count
    unchanged. Who may use it (Hard AI rivals only) is the AI's rule.
    """
    events = state.match_events
    if (
        state.status is not FootballMatchStatus.IN_PROGRESS
        or state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
        or state.game_clock_seconds <= 0
        or state.down != 1
        or state.current_drive_defensive_scheme is None
        or not events
    ):
        return False
    last = events[-1]
    result = last.play_result
    if (
        not isinstance(last.action, OffensivePlayAction)
        or result is None
        or result.conversion_attempt
        or result.turnover
        or result.points_scored
        or last.possession is not state.possession
        or last.period != state.period
        or last.defense_reset is not None
    ):
        return False
    for event in reversed(events):
        if event.defense_reset is not None:
            return False  # already used this drive
        if isinstance(event.action, DefensiveSchemeAction):
            break
    defense = state.team_b_defense_deck if state.possession is FootballTeamSide.TEAM_A else state.team_a_defense_deck
    if not isinstance(defense, FootballDeckState) or not defense.hand:
        return False
    active = active_scheme_copy_id(state)
    return any(card.copy_id == active for card in defense.discard_pile)


def _adjusted_player_power(
    player: FootballPlayer,
    bars: float = FULL_BARS,
    *,
    stamina_bonus: float = 0.0,
    power_delta: float = 0.0,
) -> float:
    """Base power plus flat perk power (floor 0), then the player's energy: each
    lost bar costs 0.5 x (1 - effective stamina) (``football_fatigue.power_kept``)."""
    return max(0.0, player.power + power_delta) * power_kept(
        bars, effective_player_stamina(player, stamina_bonus),
    )


def _energy_map(energy: Mapping[FootballPosition, float] | None, what: str) -> Mapping:
    if energy is None:
        return {}
    if not isinstance(energy, Mapping) or any(
        not isinstance(position, FootballPosition)
        or isinstance(value, bool) or not isinstance(value, (int, float))
        or not MIN_BARS <= value <= FULL_BARS
        for position, value in energy.items()
    ):
        raise ValueError(f"{what} energy must map positions to 1-4 bars.")
    return energy


def calculate_matchup_power(
    offense_roster: FootballRoster,
    defense_roster: FootballRoster,
    play: OffensivePlayAction,
    scheme: DefensiveSchemeAction,
    *,
    offense_energy: Mapping[FootballPosition, float] | None = None,
    defense_energy: Mapping[FootballPosition, float] | None = None,
    offense_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = (),
    defense_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = (),
    perk_inputs: FootballPerkEstimateInputs = NO_PERK_INPUTS,
) -> FootballMatchupPower:
    """Both sides' power for a play into a call. ``offense_energy`` and
    ``defense_energy`` give players' bars by position (missing means fresh)."""
    if not isinstance(offense_roster, FootballRoster) or not isinstance(
        defense_roster, FootballRoster
    ):
        raise ValueError("Matchup power requires two football rosters.")
    if not isinstance(play, OffensivePlayAction):
        raise ValueError("Matchup power requires an offensive play.")
    if not isinstance(scheme, DefensiveSchemeAction):
        raise ValueError("Matchup power requires a defensive scheme.")
    offense_energy = _energy_map(offense_energy, "Offense")
    defense_energy = _energy_map(defense_energy, "Defense")

    offense_positions = OFFENSIVE_PLAY_CATALOG[play.value].contributors
    defense_positions = DEFENSIVE_SCHEME_CATALOG[scheme.value].contributors
    offense_players = tuple(
        offense_roster.players[position] for position in offense_positions
    )
    defense_players = tuple(
        defense_roster.players[position] for position in defense_positions
    )
    offense_coach, _ = coaches_for_assignment(offense_roster.coach_assignment)
    _, defense_coach = coaches_for_assignment(defense_roster.coach_assignment)
    offense_stamina_bonus = coach_stamina_bonus(offense_coach_upgrades, offense=True)
    defense_stamina_bonus = coach_stamina_bonus(defense_coach_upgrades, offense=False)
    offense_power = sum(
        _adjusted_player_power(
            player,
            offense_energy.get(player.position, FULL_BARS),
            stamina_bonus=offense_stamina_bonus,
            power_delta=perk_inputs.power_delta("offense", player.position),
        )
        * player_contribution_modifier(
            player,
            offense_players,
            offense_coach.position_modifiers[player.position]
            if offense_coach is not None
            else 0.0,
        )
        for player in offense_players
    )
    defense_power = sum(
        _adjusted_player_power(
            player,
            defense_energy.get(player.position, FULL_BARS),
            stamina_bonus=defense_stamina_bonus,
            power_delta=perk_inputs.power_delta("defense", player.position),
        )
        * player_contribution_modifier(
            player,
            defense_players,
            defense_coach.position_modifiers[player.position]
            if defense_coach is not None
            else 0.0,
        )
        for player in defense_players
    )
    matches = (
        _scheme_matches_play(scheme, play)
        if perk_inputs.counter is None
        else perk_inputs.counter
    )
    if matches:
        defense_power *= MATCHED_SCHEME_DEFENSE_MULTIPLIER
        offense_power *= MATCHED_SCHEME_OFFENSE_MULTIPLIER
    offense_power *= coach_power_multiplier(offense_coach_upgrades, offense=True)
    defense_power *= coach_power_multiplier(defense_coach_upgrades, offense=False)
    return FootballMatchupPower(offense_power, defense_power, matches)


def _complete_match(state: FootballMatchState) -> FootballMatchState:
    if state.team_a_score == state.team_b_score:
        raise ValueError("A completed match cannot end in a tie.")
    winner = (
        FootballTeamSide.TEAM_A
        if state.team_a_score > state.team_b_score
        else FootballTeamSide.TEAM_B
    )
    return replace(
        state,
        status=FootballMatchStatus.COMPLETED,
        awaited_action=None,
        current_drive_defensive_scheme=None,
        conversion_team=None,
        final_result=FootballMatchResult(
            team_a_score=state.team_a_score,
            team_b_score=state.team_b_score,
            winner=winner,
            completed=True,
        ),
    )


def _advance_period_if_expired(
    state: FootballMatchState, rng: random.Random
) -> FootballMatchState:
    if (
        state.status is FootballMatchStatus.COMPLETED
        or state.game_clock_seconds > 0
        or state.awaited_action is FootballAwaitedAction.CONVERSION
    ):
        return state
    if state.period == 1:
        # Halftime ends the drive. The team that received the opening kickoff
        # kicks to start period 2 (``_reset_for_period_boundary`` resolves the
        # kickoff); until then the receiving team holds a placeholder spot.
        assert state.opening_possession is not None
        return replace(
            state,
            period=2,
            game_clock_seconds=REGULATION_PERIOD_SECONDS,
            possession=_opponent(state.opening_possession),
            down=1,
            yards_to_go=FIRST_DOWN_YARDS,
            offense_field_position=TOUCHBACK_START_YARDS,
            awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
            current_drive_defensive_scheme=None,
            conversion_team=None,
        )
    if state.period == 2 and state.team_a_score != state.team_b_score:
        return _complete_match(state)
    if state.period == 2:
        # Tied after regulation: college overtime opens with its own coin toss
        # (Team A calls it); the toss winner's choice sets round 1's order.
        return replace(
            state,
            period=3,
            game_clock_seconds=OVERTIME_PERIOD_SECONDS,
            down=1,
            yards_to_go=FIRST_DOWN_YARDS,
            offense_field_position=OVERTIME_START_YARDS,
            possession=FootballTeamSide.TEAM_A,
            awaited_action=FootballAwaitedAction.COIN_TOSS,
            current_drive_defensive_scheme=None,
            conversion_team=None,
        )
    return state  # overtime periods never expire (no clock)


def _redeals_hands(previous_period: int, period: int) -> bool:
    """Halftime and every overtime round's start reshuffle and redeal every hand."""
    return period == previous_period + 1


def toss_winner(state: FootballMatchState) -> FootballTeamSide | None:
    """Who won the coin toss now being decided (awaiting its choice), else None."""
    if state.awaited_action is not FootballAwaitedAction.TOSS_CHOICE or not state.match_events:
        return None
    return state.match_events[-1].toss_winner


def overtime_first_offense(state: FootballMatchState) -> FootballTeamSide | None:
    """The team on offense first in overtime round 1 (from the toss), else None."""
    if state.period < 3:
        return None
    for event in reversed(state.match_events):
        if event.action is FootballCoinTossAction.OFFENSE_FIRST:
            return event.toss_winner
        if event.action is FootballCoinTossAction.DEFENSE_FIRST:
            return _opponent(event.toss_winner)
        if event.period < 3:
            break
    return None


def overtime_round(period: int) -> int:
    """1 for the first overtime round (period 3), 2 for the next, ...; 0 in regulation."""
    return max(0, period - 2)


def overtime_round_offense(
    state: FootballMatchState, period: int | None = None
) -> FootballTeamSide | None:
    """Who is on offense first in an overtime round: the toss order in odd
    rounds, reversed in even ones. None before the overtime toss."""
    first = overtime_first_offense(state)
    period = state.period if period is None else period
    if first is None or period < 3:
        return None
    return first if (period - 3) % 2 == 0 else _opponent(first)


def overtime_possession_number(state: FootballMatchState) -> int | None:
    """1 or 2: which of the round's two drives is under way; None outside a round."""
    first = overtime_round_offense(state)
    if first is None or state.awaited_action in (
        FootballAwaitedAction.COIN_TOSS, FootballAwaitedAction.TOSS_CHOICE,
    ) or state.status is FootballMatchStatus.COMPLETED:
        return None
    return 1 if state.possession is first else 2


def _overtime_drive_start(state: FootballMatchState, offense: FootballTeamSide) -> FootballMatchState:
    return replace(
        state,
        possession=offense,
        down=1,
        yards_to_go=FIRST_DOWN_YARDS,
        offense_field_position=OVERTIME_START_YARDS,
        awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        current_drive_defensive_scheme=None,
        conversion_team=None,
    )


def _overtime_after_drive(state: FootballMatchState, drive_team: FootballTeamSide) -> FootballMatchState:
    """An overtime drive just ended (its points already counted).

    After the round's first drive the other team drives from the 25. After the
    second, the leader wins; still tied, the next round starts (period + 1, the
    order reversed). A drive ends on a touchdown's try, a field goal attempt, a
    turnover, a failed fourth down, or a punt.
    """
    first = overtime_round_offense(state)
    if first is None:
        raise RuntimeError("An overtime drive ended before the overtime toss.")
    if drive_team is first:
        return _overtime_drive_start(state, _opponent(drive_team))
    if state.team_a_score != state.team_b_score:
        return _complete_match(state)
    next_period = state.period + 1
    following = overtime_round_offense(state, next_period)
    assert following is not None
    return _overtime_drive_start(replace(state, period=next_period), following)


def _overtime_second_team_leads(state: FootballMatchState, offense: FootballTeamSide) -> bool:
    """The round's second team just took the lead: the game ends at once."""
    first = overtime_round_offense(state)
    if first is None or offense is first:
        return False
    own, other = (
        (state.team_a_score, state.team_b_score)
        if offense is FootballTeamSide.TEAM_A
        else (state.team_b_score, state.team_a_score)
    )
    return own > other


def kick_rush_bonus(state: FootballMatchState, kicking_team: FootballTeamSide) -> float:
    """Kick Rush (D5): extra block chance from the receiving team's D-line."""
    entry = team_perks(state, _opponent(kicking_team)).get(FootballPlayerPerkKind.KICK_RUSH)
    return entry[1].value("block") if entry is not None else 0.0


def _after_possession_change(
    state: FootballMatchState,
    *,
    possession: FootballTeamSide,
    field_position: float,
    clock_cost: int,
) -> FootballMatchState:
    field_position = _clamp(field_position, 0.0, GOAL_LINE_YARDS)
    if field_position == GOAL_LINE_YARDS:
        # A non-scoring drive cannot start on the goal line with positive yards to go.
        field_position = MAX_NONSCORING_RETURN_FIELD_POSITION
    return replace(
        state,
        possession=possession,
        down=1,
        yards_to_go=min(FIRST_DOWN_YARDS, _drive_yards_remaining(field_position)),
        offense_field_position=field_position,
        game_clock_seconds=run_clock(state, clock_cost),
        awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        current_drive_defensive_scheme=None,
    )


def _record_event(
    state: FootballMatchState,
    *,
    action: (
        OffensivePlayAction
        | FootballBonusCardAction
        | DefensiveSchemeAction
        | FootballFourthDownAction
        | FootballConversionAction
        | FootballAutomaticAction
        | FootballPerkDecision
        | FootballCoinTossAction
    ),
    play_result: FootballPlayResult | None = None,
    points_scored: int = 0,
    scoring_team: FootballTeamSide | None = None,
    field_goal_distance: float | None = None,
    clock_seconds_used: int = 0,
    perk_effects: tuple[str, ...] = (),
    description: str | None = None,
    gross_yards: float | None = None,
    return_yards: float | None = None,
    blocked: bool = False,
    card_id: str | None = None,
    card_copy_id: str | None = None,
    reverses_event_sequences: tuple[int, ...] = (),
    perk_activations: tuple[FootballPerkActivation, ...] = (),
    kick_down: int | None = None,
    toss_result: str | None = None,
    toss_winner: FootballTeamSide | None = None,
) -> FootballMatchState:
    event = FootballMatchEvent(
        sequence=len(state.match_events) + 1,
        action=action,
        team_a_score=state.team_a_score,
        team_b_score=state.team_b_score,
        possession=state.possession,
        offense_field_position=state.offense_field_position,
        down=state.down,
        yards_to_go=state.yards_to_go,
        game_clock_seconds=state.game_clock_seconds,
        period=state.period,
        status=state.status,
        clock_seconds_used=clock_seconds_used,
        play_result=play_result,
        points_scored=points_scored,
        scoring_team=scoring_team,
        field_goal_distance=field_goal_distance,
        perk_effects=perk_effects,
        description=description,
        gross_yards=gross_yards,
        return_yards=return_yards,
        blocked=blocked,
        card_id=card_id,
        card_copy_id=card_copy_id,
        reverses_event_sequences=reverses_event_sequences,
        perk_activations=perk_activations,
        kick_down=kick_down,
        toss_result=toss_result,
        toss_winner=toss_winner,
    )
    events = state.match_events + (event,)
    first = events[0]
    score_a = first.team_a_score - (
        first.points_scored if first.scoring_team is FootballTeamSide.TEAM_A else 0
    )
    score_b = first.team_b_score - (
        first.points_scored if first.scoring_team is FootballTeamSide.TEAM_B else 0
    )
    reversed_sequences: set[int] = set()
    for recorded_event in events:
        for sequence in recorded_event.reverses_event_sequences:
            if sequence in reversed_sequences:
                continue
            reversed_event = events[sequence - 1]
            if reversed_event.scoring_team is FootballTeamSide.TEAM_A:
                score_a -= reversed_event.points_scored
            elif reversed_event.scoring_team is FootballTeamSide.TEAM_B:
                score_b -= reversed_event.points_scored
            reversed_sequences.add(sequence)
        if recorded_event.sequence not in reversed_sequences:
            if recorded_event.scoring_team is FootballTeamSide.TEAM_A:
                score_a += recorded_event.points_scored
            elif recorded_event.scoring_team is FootballTeamSide.TEAM_B:
                score_b += recorded_event.points_scored
        if (recorded_event.team_a_score, recorded_event.team_b_score) != (
            score_a,
            score_b,
        ):
            raise ValueError("Match event scores do not reconcile with scoring events.")
    if (state.team_a_score, state.team_b_score) != (score_a, score_b):
        raise ValueError("Match state scores do not match the recorded event history.")
    return replace(state, match_events=events)


def _add_score(
    state: FootballMatchState, team: FootballTeamSide, points: int
) -> FootballMatchState:
    return replace(
        state,
        team_a_score=state.team_a_score + (points if team is FootballTeamSide.TEAM_A else 0),
        team_b_score=state.team_b_score + (points if team is FootballTeamSide.TEAM_B else 0),
    )


class FootballMatchSimulator:
    """Resolve caller-provided match actions against a persistent seeded RNG."""

    def __init__(self, match_state: FootballMatchState):
        if not isinstance(match_state, FootballMatchState):
            raise ValueError("Match state must be a FootballMatchState.")
        if (
            match_state.status is FootballMatchStatus.IN_PROGRESS
            and match_state.game_clock_seconds == 0
        ):
            raise ValueError("An in-progress match cannot start with an expired period clock.")
        self.state = match_state
        self.rng = random.Random(match_state.random_seed)
        self._toss_rng = random.Random(match_state.random_seed ^ TOSS_RNG_SALT)
        self._deck_rngs = {
            "team_a_offense": random.Random(match_state.random_seed ^ 0xA110),
            "team_a_defense": random.Random(match_state.random_seed ^ 0xA120),
            "team_b_offense": random.Random(match_state.random_seed ^ 0xB110),
            "team_b_defense": random.Random(match_state.random_seed ^ 0xB120),
        }
        self._challenge_snapshot: FootballMatchState | None = None
        self._challenge_play_copy_id: str | None = None
        self._initialize_decks()

    # -- save data -------------------------------------------------------------
    # Every attribute set in ``__init__`` is saved: the match state, the play
    # RNG, the coin-toss RNG, all four deck RNGs (exact states, so shuffles continue identically),
    # and the pending Challenge rollback snapshot and its played card copy.

    _DECK_RNG_KEYS = ("team_a_offense", "team_a_defense", "team_b_offense", "team_b_defense")

    def to_save_data(self) -> dict[str, Any]:
        return {
            "state": match_state_to_save_data(self.state),
            "rng": rng_to_data(self.rng),
            "toss_rng": rng_to_data(self._toss_rng),
            "deck_rngs": {key: rng_to_data(self._deck_rngs[key]) for key in self._DECK_RNG_KEYS},
            "challenge_snapshot": (
                match_state_to_save_data(
                    self._challenge_snapshot, events_prefix_of=self.state
                )
                if self._challenge_snapshot is not None else None
            ),
            "challenge_play_copy_id": self._challenge_play_copy_id,
        }

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballMatchSimulator":
        """Restore a simulator mid-match without re-dealing or re-seeding anything."""
        what = "Match simulator"
        state = match_state_from_save_data(required(data, "state", dict, what))
        deck_rngs = required(data, "deck_rngs", dict, what)
        snapshot = optional(data, "challenge_snapshot", dict, what)
        simulator = cls.__new__(cls)
        simulator.state = state
        simulator.rng = rng_from_data(required(data, "rng", list, what), "match RNG")
        simulator._toss_rng = rng_from_data(
            required(data, "toss_rng", list, what), "coin-toss RNG"
        )
        simulator._deck_rngs = {
            key: rng_from_data(required(deck_rngs, key, list, what), f"{key} deck RNG")
            for key in cls._DECK_RNG_KEYS
        }
        simulator._challenge_snapshot = (
            match_state_from_save_data(snapshot, events_prefix_of=state)
            if snapshot is not None else None
        )
        simulator._challenge_play_copy_id = optional(
            data, "challenge_play_copy_id", str, what
        )
        return simulator

    def _initialize_decks(self) -> None:
        changes: dict[str, FootballDeckState] = {}
        for side in FootballTeamSide:
            for offensive in (True, False):
                group = "offense" if offensive else "defense"
                field_name = f"{side.value}_{group}_deck"
                deck = getattr(self.state, field_name)
                if deck is None:
                    owned = (
                        starting_offensive_deck(side.value)
                        if offensive
                        else starting_defensive_deck(side.value)
                    )
                    deck = FootballDeckState(owned)
                catalog_ids = (
                    set(OFFENSIVE_PLAY_CATALOG)
                    | (
                        set(BONUS_CARD_CATALOG)
                        if side is FootballTeamSide.TEAM_A
                        # A rival may own bonus cards it bought, but never
                        # Challenge (a human-only card).
                        else set(BONUS_CARD_CATALOG) - {
                            card_id for card_id, definition in BONUS_CARD_CATALOG.items()
                            if definition.action is FootballBonusCardAction.CHALLENGE
                        }
                    )
                    if offensive
                    else set(DEFENSIVE_SCHEME_CATALOG)
                )
                if any(card.card_id not in catalog_ids for card in deck.owned):
                    raise ValueError(f"{group.title()} deck contains an unknown card.")
                if not (deck.draw_pile or deck.hand or deck.discard_pile):
                    deck = self._deal_deck(
                        deck.owned,
                        self._deck_rngs[f"{side.value}_{group}"],
                        3 if offensive else 2,
                    )
                changes[field_name] = deck
        if any(getattr(self.state, field) != deck for field, deck in changes.items()):
            self.state = replace(self.state, **changes)

    @staticmethod
    def _deck_field(side: FootballTeamSide, *, offensive: bool) -> str:
        return f"{side.value}_{'offense' if offensive else 'defense'}_deck"

    def _deck_for(
        self, side: FootballTeamSide, *, offensive: bool
    ) -> FootballDeckState:
        deck = getattr(self.state, self._deck_field(side, offensive=offensive))
        if not isinstance(deck, FootballDeckState):
            raise RuntimeError("The match deck was not initialized.")
        return deck

    def _set_deck(
        self,
        side: FootballTeamSide,
        *,
        offensive: bool,
        deck: FootballDeckState,
    ) -> None:
        self.state = replace(
            self.state,
            **{self._deck_field(side, offensive=offensive): deck},
        )

    @staticmethod
    def _deal_deck(
        owned: tuple[FootballCardCopy, ...],
        rng: random.Random,
        hand_size: int,
    ) -> FootballDeckState:
        cards = list(owned)
        rng.shuffle(cards)
        hand = tuple(cards[:hand_size])
        return FootballDeckState(
            owned=owned,
            draw_pile=tuple(cards[hand_size:]),
            hand=hand,
        )

    def _select_offensive_card(
        self, selection: OffensivePlayAction | str | None
    ) -> tuple[OffensivePlayAction, FootballCardCopy | None]:
        deck = self._deck_for(self.state.possession, offensive=True)
        selected: FootballCardCopy | None = None
        action: OffensivePlayAction | None = None
        if isinstance(selection, OffensivePlayAction):
            action = selection
            selected = next(
                (
                    card
                    for card in deck.hand
                    if card.card_id in OFFENSIVE_PLAY_CATALOG
                    and OFFENSIVE_PLAY_CATALOG[card.card_id].action is action
                ),
                None,
            )
            if selected is None and any(
                card.card_id in OFFENSIVE_PLAY_CATALOG for card in deck.hand
            ):
                raise ValueError("Offensive play is not available in the current hand.")
        elif isinstance(selection, str):
            selected = next(
                (card for card in deck.hand if card.copy_id == selection),
                None,
            )
            if selected is None:
                raise ValueError("Offensive card is not in the current hand.")
            definition = OFFENSIVE_PLAY_CATALOG.get(selected.card_id)
            if definition is None:
                raise ValueError("A bonus action cannot be used as a football play.")
            action = definition.action
        elif selection is not None:
            raise ValueError("Offensive selection must be a card id, play, or None.")

        if selected is None:
            if any(card.card_id in OFFENSIVE_PLAY_CATALOG for card in deck.hand):
                raise ValueError("The fallback is available only when the hand is empty.")
            if bonus_card_required(self.state):
                raise ValueError(
                    "The fallback is not available while a playable bonus card is in "
                    "hand: play a bonus card to draw a play."
                )
            if action not in (None, OffensivePlayAction.RB_RUN):
                raise ValueError("The empty-hand fallback is the basic inside run.")
            return OffensivePlayAction.RB_RUN, None
        return action, selected

    def _select_scheme_card(
        self, selection: DefensiveSchemeAction | str | None
    ) -> tuple[DefensiveSchemeAction, FootballCardCopy | None]:
        side = _opponent(self.state.possession)
        deck = self._deck_for(side, offensive=False)
        selected: FootballCardCopy | None = None
        action: DefensiveSchemeAction | None = None
        if isinstance(selection, DefensiveSchemeAction):
            action = selection
            selected = next(
                (
                    card
                    for card in deck.hand
                    if DEFENSIVE_SCHEME_CATALOG[card.card_id].action is action
                ),
                None,
            )
            if selected is None and deck.hand:
                raise ValueError("Defensive scheme is not available in the current hand.")
        elif isinstance(selection, str):
            selected = next(
                (card for card in deck.hand if card.copy_id == selection),
                None,
            )
            if selected is None:
                raise ValueError("Defensive card is not in the current hand.")
            action = DEFENSIVE_SCHEME_CATALOG[selected.card_id].action
        elif selection is not None:
            raise ValueError("Defensive selection must be a card id, scheme, or None.")

        if selected is None:
            if deck.hand:
                raise ValueError("The fallback is available only when the hand is empty.")
            if action not in (None, DefensiveSchemeAction.RB_RUN):
                raise ValueError("The empty-hand fallback is the basic run-fit scheme.")
            return DefensiveSchemeAction.RB_RUN, None
        return action, selected

    def _cycle_played_card(
        self,
        side: FootballTeamSide,
        *,
        offensive: bool,
        card: FootballCardCopy | None,
        draw_replacement: bool = True,
    ) -> None:
        deck = self._deck_for(side, offensive=offensive)
        if card is not None:
            hand = list(deck.hand)
            hand.remove(card)
            self._set_deck(side, offensive=offensive, deck=replace(
                deck,
                hand=tuple(hand),
                discard_pile=deck.discard_pile + (card,),
            ))
        if draw_replacement:
            self._draw_one_into_hand(side, offensive=offensive)

    def used_bonus_copy_ids(self, side: FootballTeamSide) -> frozenset[str]:
        """Copy ids of the bonus cards ``side`` already played this half.

        Each copy is once per half: a played copy stays in the discard pile and
        is left out of every draw and reshuffle until the halftime or overtime
        redeal. Other discarded cards (bonus copies trimmed unplayed included)
        reshuffle as usual.
        """
        return used_bonus_copies(self.state, side)

    def _draw_one_into_hand(
        self,
        side: FootballTeamSide,
        *,
        offensive: bool,
        excluded_copy_ids: frozenset[str] = frozenset(),
    ) -> bool:
        """Draw one card, reshuffling the discard pile when the draw pile is empty.

        ``excluded_copy_ids`` (and, for offense, every bonus copy the team
        already played this half) are kept out of the draw and stay in the
        discard pile. With nothing drawable this is a no-op.
        """
        if offensive:
            excluded_copy_ids = excluded_copy_ids | self.used_bonus_copy_ids(side)
        deck = self._deck_for(side, offensive=offensive)
        draw_pile = [
            card
            for card in deck.draw_pile
            if card.copy_id not in excluded_copy_ids
        ]
        discard = list(deck.discard_pile) + [
            card
            for card in deck.draw_pile
            if card.copy_id in excluded_copy_ids
        ]
        if not draw_pile and discard:
            rng = self._deck_rngs[
                f"{side.value}_{'offense' if offensive else 'defense'}"
            ]
            eligible_discard = [
                card
                for card in discard
                if card.copy_id not in excluded_copy_ids
            ]
            protected_discard = [
                card
                for card in discard
                if card.copy_id in excluded_copy_ids
            ]
            rng.shuffle(eligible_discard)
            draw_pile, discard = eligible_discard, protected_discard
        if not draw_pile:
            return False
        hand = list(deck.hand)
        hand.append(draw_pile.pop(0))
        self._set_deck(
            side,
            offensive=offensive,
            deck=FootballDeckState(
                owned=deck.owned,
                draw_pile=tuple(draw_pile),
                hand=tuple(hand),
                discard_pile=tuple(discard),
            ),
        )
        return True

    def _has_drawable_card(
        self,
        side: FootballTeamSide,
        *,
        offensive: bool,
        excluded_copy_ids: frozenset[str] = frozenset(),
    ) -> bool:
        if offensive:
            excluded_copy_ids = excluded_copy_ids | self.used_bonus_copy_ids(side)
        deck = self._deck_for(side, offensive=offensive)
        return any(
            card.copy_id not in excluded_copy_ids
            for card in deck.draw_pile + deck.discard_pile
        )

    # -- card perks and the end-of-drive trim ------------------------------------
    # These work for either team; every draw goes through the existing
    # draw/reshuffle helpers and every random pick uses the deck's own RNG,
    # except perks whose "random card" is the rival's (match RNG, like Opponent
    # Discard).

    def _with_current_decks(self, state: FootballMatchState) -> FootballMatchState:
        return replace(
            state,
            team_a_offense_deck=self.state.team_a_offense_deck,
            team_a_defense_deck=self.state.team_a_defense_deck,
            team_b_offense_deck=self.state.team_b_offense_deck,
            team_b_defense_deck=self.state.team_b_defense_deck,
        )

    def _draw_cards(self, side: FootballTeamSide, *, offensive: bool, count: int) -> int:
        drawn = 0
        for _ in range(count):
            if not self._draw_one_into_hand(side, offensive=offensive):
                break
            drawn += 1
        return drawn

    def _pull_family_card(self, side: FootballTeamSide, family: FootballCardFamily) -> bool:
        """Mesh Read: the first ``family`` card in the draw pile, else the discard, joins the hand."""
        deck = self._deck_for(side, offensive=True)

        def matches(card: FootballCardCopy) -> bool:
            definition = OFFENSIVE_PLAY_CATALOG.get(card.card_id)
            return definition is not None and definition.family is family

        for zone in ("draw_pile", "discard_pile"):
            cards = getattr(deck, zone)
            card = next((card for card in cards if matches(card)), None)
            if card is not None:
                self._set_deck(side, offensive=True, deck=replace(
                    deck,
                    hand=deck.hand + (card,),
                    **{zone: tuple(other for other in cards if other != card)},
                ))
                return True
        return False

    def _churn_random_card(
        self, side: FootballTeamSide, *, offensive: bool, replace_card: bool = True
    ) -> bool:
        """The rival discards a random hand card (match RNG) and, usually, draws a replacement."""
        deck = self._deck_for(side, offensive=offensive)
        if not deck.hand:
            return False
        discarded = self.rng.choice(deck.hand)
        self._set_deck(side, offensive=offensive, deck=replace(
            deck,
            hand=tuple(card for card in deck.hand if card != discarded),
            discard_pile=deck.discard_pile + (discarded,),
        ))
        if replace_card:
            self._draw_one_into_hand(
                side, offensive=offensive, excluded_copy_ids=frozenset((discarded.copy_id,))
            )
        return True

    def _normalize_hand(
        self, side: FootballTeamSide, *, offensive: bool, keep_challenge: bool = False
    ) -> None:
        """Trim a hand above its deal size at random (deck RNG). A short hand is
        never topped up: a discarded card stays gone until the halftime or
        overtime redeal (played cards still replace themselves).

        ``keep_challenge`` keeps one Challenge card out of the trim, so a drive
        the human just lost to a challengeable play still offers the Challenge.
        """
        size = 3 if offensive else 2
        deck = self._deck_for(side, offensive=offensive)
        if len(deck.hand) > size:
            rng = self._deck_rngs[f"{side.value}_{'offense' if offensive else 'defense'}"]
            kept = next(
                (card for card in deck.hand
                 if card.card_id == FootballBonusCardAction.CHALLENGE.value),
                None,
            ) if keep_challenge else None
            candidates = [card for card in deck.hand if card != kept]
            extras = rng.sample(candidates, len(deck.hand) - size)
            self._set_deck(side, offensive=offensive, deck=replace(
                deck,
                hand=tuple(card for card in deck.hand if card not in extras),
                discard_pile=deck.discard_pile + tuple(extras),
            ))

    def _end_drive(
        self,
        offensive_side: FootballTeamSide,
        scheme: DefensiveSchemeAction | None,
        *,
        touchdown_scored: bool,
        redeal: bool,
        challengeable: bool = False,
    ) -> list[FootballPerkActivation]:
        """End-of-drive card work: Hold the Front, then both hands trimmed to 3 and 2.

        Halftime and overtime redeal every hand instead, so they skip it. When
        the human's own drive ended on a play it may Challenge (a turnover, a
        turnover on downs, a missed or blocked kick), the trim keeps a Challenge
        card so the prompt can follow.
        """
        if redeal:
            return []
        activations: list[FootballPerkActivation] = []
        defensive_side = _opponent(offensive_side)
        entry = team_perks(self.state, defensive_side).get(FootballPlayerPerkKind.HOLD_THE_FRONT)
        if (
            entry is not None
            and not touchdown_scored
            and scheme is not None
            and DEFENSIVE_SCHEME_FAMILIES[scheme] is FootballCardFamily.INSIDE_RUN
        ):
            copy_id = self._active_scheme_copy_id()
            deck = self._deck_for(defensive_side, offensive=False)
            card = next((card for card in deck.discard_pile if card.copy_id == copy_id), None)
            if card is not None:
                self._set_deck(defensive_side, offensive=False, deck=replace(
                    deck,
                    hand=deck.hand + (card,),
                    discard_pile=tuple(other for other in deck.discard_pile if other != card),
                ))
                activations.append(FootballPerkActivation(
                    FootballPlayerPerkKind.HOLD_THE_FRONT, defensive_side,
                ))
        self._normalize_hand(
            offensive_side,
            offensive=True,
            keep_challenge=challengeable and offensive_side is FootballTeamSide.TEAM_A,
        )
        self._normalize_hand(defensive_side, offensive=False)
        return activations

    def _active_scheme_copy_id(self) -> str | None:
        return active_scheme_copy_id(self.state)

    def reset_defense(self, copy_id: str) -> FootballMatchState:
        """A Hard AI's one silent change of call per drive (docs/strategy-proposal.md §2.3).

        Allowed right after an offensive snap that left the offense on a new first
        down, before its next choice. The chosen card leaves the defense's hand and
        the call in force goes back into the hand in its place, so hand, draw and
        discard counts never change and nothing draws. The change is recorded on
        that snap's event (``defense_reset``), never as an event of its own, so
        the human's strip, Play Log, and replays show nothing.
        """
        self._require_action(FootballAwaitedAction.OFFENSIVE_PLAY)
        if not defense_reset_allowed(self.state):
            raise ValueError("A defense reset needs a fresh first down and one unused per drive.")
        defensive_side = _opponent(self.state.possession)
        deck = self._deck_for(defensive_side, offensive=False)
        card = next((card for card in deck.hand if card.copy_id == copy_id), None)
        if card is None:
            raise ValueError("A defense reset can only use a call from the defense's hand.")
        old_id = active_scheme_copy_id(self.state)
        old = next((item for item in deck.discard_pile if item.copy_id == old_id), None)
        if old is None:
            raise ValueError("The call in force must be in the discard pile to swap back.")
        self._set_deck(defensive_side, offensive=False, deck=replace(
            deck,
            hand=tuple(old if item is card else item for item in deck.hand),
            discard_pile=tuple(card if item is old else item for item in deck.discard_pile),
        ))
        events = self.state.match_events
        self.state = replace(
            self.state,
            current_drive_defensive_scheme=DEFENSIVE_SCHEME_CATALOG[card.card_id].action,
            match_events=events[:-1] + (
                replace(events[-1], defense_reset=(card.card_id, card.copy_id)),
            ),
        )
        return self.state

    def _offer_green_dog(
        self,
        pre: FootballMatchState,
        defensive_side: FootballTeamSide,
        *,
        converted: bool,
        previous_period: int,
    ) -> None:
        """Green Dog (L6): after a rival 3rd/4th-down conversion, offer a scheme swap."""
        state = self.state
        if (
            not converted
            or state.status is not FootballMatchStatus.IN_PROGRESS
            or state.period != previous_period
            or state.game_clock_seconds <= 0
            or state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
            or state.possession is not pre.possession
            or FootballPlayerPerkKind.GREEN_DOG not in team_perks(state, defensive_side)
            or perk_history(state).used(FootballPlayerPerkKind.GREEN_DOG, defensive_side, "game")
            or not self._deck_for(defensive_side, offensive=False).hand
        ):
            return
        self.state = replace(state, awaited_action=FootballAwaitedAction.GREEN_DOG_DECISION)

    def resolve_green_dog(self, selection: str | DefensiveSchemeAction | None) -> FootballMatchState:
        """Answer a Green Dog offer: a scheme card (copy id or action) to swap in, or None."""
        self._require_action(FootballAwaitedAction.GREEN_DOG_DECISION)
        defensive_side = _opponent(self.state.possession)
        deck = self._deck_for(defensive_side, offensive=False)
        resumed = replace(self.state, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY)
        if selection is None:
            self.state = _record_event(resumed, action=FootballPerkDecision.GREEN_DOG_DECLINE)
            return self.state
        if isinstance(selection, DefensiveSchemeAction):
            card = next(
                (card for card in deck.hand
                 if DEFENSIVE_SCHEME_CATALOG[card.card_id].action is selection),
                None,
            )
        elif isinstance(selection, str):
            card = next((card for card in deck.hand if card.copy_id == selection), None)
        else:
            raise ValueError("Green Dog selection must be a scheme card, scheme, or None.")
        if card is None:
            raise ValueError("Green Dog can only swap in a scheme from the defense's hand.")
        new_scheme = DEFENSIVE_SCHEME_CATALOG[card.card_id].action
        self.state = _record_event(
            replace(resumed, current_drive_defensive_scheme=new_scheme),
            action=FootballPerkDecision.GREEN_DOG_SWAP,
            card_id=card.card_id,
            card_copy_id=card.copy_id,
            perk_activations=(
                FootballPerkActivation(FootballPlayerPerkKind.GREEN_DOG, defensive_side),
            ),
        )
        self._cycle_played_card(defensive_side, offensive=False, card=card)
        return self.state

    @property
    def available_challenge_copy_id(self) -> str | None:
        if (
            self._challenge_snapshot is None
            or self.state.status is FootballMatchStatus.COMPLETED
            or self.state.game_clock_seconds <= 0
            or self._challenge_snapshot.period != self.state.period
        ):
            return None
        deck = self._deck_for(FootballTeamSide.TEAM_A, offensive=True)
        card = next(
            (
                card.copy_id
                for card in deck.hand
                if card.card_id == FootballBonusCardAction.CHALLENGE.value
            ),
            None,
        )
        excluded = frozenset(
            copy_id
            for copy_id in (card, self._challenge_play_copy_id)
            if copy_id is not None
        )
        return (
            card
            if card is not None
            and self._has_drawable_card(
                FootballTeamSide.TEAM_A,
                offensive=True,
                excluded_copy_ids=excluded,
            )
            else None
        )

    def resolve_bonus_card(self, copy_id: str) -> FootballMatchState:
        if not isinstance(copy_id, str) or not copy_id.strip():
            raise ValueError("Bonus-card selection must be a card copy id.")
        # Team A (the human) plays any bonus card; Team B (the AI) plays its
        # non-Challenge cards at its own offensive decisions.
        side = FootballTeamSide.TEAM_A
        rival_deck = self._deck_for(FootballTeamSide.TEAM_B, offensive=True)
        if any(card.copy_id == copy_id for card in rival_deck.hand):
            side = FootballTeamSide.TEAM_B
        other = _opponent(side)
        deck = self._deck_for(side, offensive=True)
        selected = next((card for card in deck.hand if card.copy_id == copy_id), None)
        if selected is None or selected.card_id not in BONUS_CARD_CATALOG:
            raise ValueError("Bonus card is not in the current offensive hand.")
        definition = BONUS_CARD_CATALOG[selected.card_id]
        action = definition.action
        if selected.copy_id in self.used_bonus_copy_ids(side):
            raise ValueError(
                f"This {definition.name} card was already played this half (once per half)."
            )
        if (
            self.state.status is FootballMatchStatus.COMPLETED
            and action is not FootballBonusCardAction.CHALLENGE
        ):
            raise ValueError("A completed match cannot accept a bonus card.")
        is_defensive_draw = action in (
            FootballBonusCardAction.DEFENSIVE_DRAW,
            FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
        )
        if action is FootballBonusCardAction.CHALLENGE:
            if side is not FootballTeamSide.TEAM_A:
                raise ValueError("Challenge is a human-only bonus card.")
            if copy_id != self.available_challenge_copy_id:
                raise ValueError(
                    "Challenge is not available for the current human offensive decision."
                )
            excluded = frozenset(
                copy_id
                for copy_id in (selected.copy_id, self._challenge_play_copy_id)
                if copy_id is not None
            )
            if not self._has_drawable_card(
                FootballTeamSide.TEAM_A,
                offensive=True,
                excluded_copy_ids=excluded,
            ):
                raise ValueError("The offensive deck has no card to replace Challenge.")
        elif self.state.possession is not side or (
            self.state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
        ):
            raise ValueError(
                "Bonus cards can only be played at a human offensive decision."
                if side is FootballTeamSide.TEAM_A
                else "Bonus cards can only be played at the owner's offensive decision."
            )

        before = self.state
        discard_note = ""
        clock_cost = 0 if action is FootballBonusCardAction.CHALLENGE else BONUS_CARD_CLOCK_SECONDS
        self._cycle_played_card(
            side,
            offensive=True,
            card=selected,
            draw_replacement=False,
        )
        if action is FootballBonusCardAction.CHALLENGE:
            if not self._draw_one_into_hand(
                FootballTeamSide.TEAM_A,
                offensive=True,
                excluded_copy_ids=excluded,
            ):
                raise RuntimeError("The offensive deck replacement became unavailable.")
        else:
            # Every other bonus card replaces itself, then a Draw card adds one
            # extra card on top. Neither draw may return the bonus card itself;
            # an empty draw (every other card already in hand) is a no-op.
            own_copy = frozenset((selected.copy_id,))
            self._draw_one_into_hand(
                side,
                offensive=True,
                excluded_copy_ids=own_copy,
            )
            if action in _OFFENSIVE_EXTRA_DRAW_ACTIONS:
                self._draw_one_into_hand(
                    side,
                    offensive=True,
                    excluded_copy_ids=own_copy,
                )
            elif is_defensive_draw:
                self._draw_one_into_hand(
                    side,
                    offensive=False,
                )
        if action in (
            FootballBonusCardAction.OPPONENT_DISCARD,
            FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
            FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
        ):
            opponent_deck = self._deck_for(other, offensive=False)
            if not opponent_deck.hand:
                discard_note = f" {NOTHING_TO_DISCARD}"
            if opponent_deck.hand:
                discarded = self.rng.choice(opponent_deck.hand)
                self._set_deck(
                    other,
                    offensive=False,
                    deck=FootballDeckState(
                        owned=opponent_deck.owned,
                        draw_pile=opponent_deck.draw_pile,
                        hand=tuple(
                            card for card in opponent_deck.hand if card != discarded
                        ),
                        discard_pile=opponent_deck.discard_pile + (discarded,),
                    ),
                )

        updated = replace(
            self.state,
            game_clock_seconds=run_clock(self.state, clock_cost),
        )
        if action is FootballBonusCardAction.CHALLENGE:
            snapshot = self._challenge_snapshot
            if snapshot is None:
                raise RuntimeError("The challenge snapshot is unavailable.")
            if updated.game_clock_seconds == 0:
                raise ValueError("Challenge cannot restore an expired match clock.")
            reversed_sequences = tuple(
                range(len(snapshot.match_events) + 1, len(self.state.match_events) + 1)
            )
            # Card moves stay after a Challenge, and a Green Dog swap is one: the
            # swapped-in scheme stays active for the restored drive.
            # A Hard rival's silent change of call is a card move too.
            swapped_scheme = next(
                (
                    scheme
                    for event in reversed(self.state.match_events[len(snapshot.match_events):])
                    if (scheme := _swapped_scheme(event)) is not None
                ),
                None,
            )
            if swapped_scheme is not None and snapshot.current_drive_defensive_scheme is not None:
                snapshot = replace(snapshot, current_drive_defensive_scheme=swapped_scheme)
            updated = replace(
                snapshot,
                game_clock_seconds=updated.game_clock_seconds,
                team_a_offense_deck=updated.team_a_offense_deck,
                team_a_defense_deck=updated.team_a_defense_deck,
                team_b_offense_deck=updated.team_b_offense_deck,
                team_b_defense_deck=updated.team_b_defense_deck,
                match_events=self.state.match_events,
            )
            description = "Challenge accepted; restored the situation before the last human play."
            self._challenge_snapshot = None
            self._challenge_play_copy_id = None
            self.state = _record_event(
                updated,
                action=action,
                card_id=selected.card_id,
                card_copy_id=selected.copy_id,
                clock_seconds_used=clock_used(before, clock_cost),
                description=description,
                reverses_event_sequences=reversed_sequences,
            )
            return self.state
        # The bonus card's own event comes first, then any period-boundary reset
        # (the halftime or overtime redeal, the 2nd-half kickoff), as for a snap:
        # a card whose 10 s run out the half is a use of that half, and its copy
        # goes back in the deck at the redeal like every other card.
        self.state = _record_event(
            self._finish_action(updated),
            action=action,
            card_id=selected.card_id,
            card_copy_id=selected.copy_id,
            clock_seconds_used=clock_used(before, clock_cost),
            description=definition.description + discard_note,
        )
        self._reset_for_period_boundary(before.period, before.possession)
        if (
            self._challenge_snapshot is not None
            and (
                self.state.status is FootballMatchStatus.COMPLETED
                or self.state.period != self._challenge_snapshot.period
            )
        ):
            self._challenge_snapshot = None
            self._challenge_play_copy_id = None
        return self.state

    def decline_challenge(self) -> None:
        if self._challenge_snapshot is None:
            raise ValueError("There is no human offensive play available to challenge.")
        self._challenge_snapshot = None
        self._challenge_play_copy_id = None

    def _finish_play_action(
        self,
        state: FootballMatchState,
        offensive_side: FootballTeamSide,
        card: FootballCardCopy | None,
        *,
        previous_period: int,
        challengeable: bool = False,
    ) -> FootballMatchState:
        self.state = state
        self._reset_for_period_boundary(previous_period, offensive_side)
        has_next_human_offensive_decision = (
            self._challenge_snapshot is not None
            and offensive_side is FootballTeamSide.TEAM_A
            and self.state.status is FootballMatchStatus.IN_PROGRESS
            and self.state.period == self._challenge_snapshot.period
            and self.state.possession is FootballTeamSide.TEAM_A
            and self.state.awaited_action
            in (
                FootballAwaitedAction.OFFENSIVE_PLAY,
                FootballAwaitedAction.FOURTH_DOWN_DECISION,
                FootballAwaitedAction.CONVERSION,
                FootballAwaitedAction.GREEN_DOG_DECISION,
            )
        )
        has_immediate_challenge_prompt = (
            challengeable
            and offensive_side is FootballTeamSide.TEAM_A
            and self._challenge_snapshot is not None
            and self.state.status is FootballMatchStatus.IN_PROGRESS
            and self.state.period == self._challenge_snapshot.period
        )
        if not has_immediate_challenge_prompt and not has_next_human_offensive_decision:
            self._challenge_snapshot = None
            self._challenge_play_copy_id = None
        return self.state

    def _reset_for_period_boundary(
        self, previous_period: int, previous_possession: FootballTeamSide | None = None
    ) -> None:
        """After a period ends: redeal (halftime, every overtime round) and kick
        off period 2."""
        if self.state.period == previous_period:
            return
        if _redeals_hands(previous_period, self.state.period):
            self._reset_all_decks()
            if previous_period == 1 and self.state.status is FootballMatchStatus.IN_PROGRESS:
                assert self.state.opening_possession is not None
                self.state = self._resolve_kickoff(self.state, self.state.opening_possession)

    def _reset_all_decks(self) -> None:
        changes: dict[str, FootballDeckState] = {}
        for side in FootballTeamSide:
            for offensive in (True, False):
                group = "offense" if offensive else "defense"
                field_name = self._deck_field(side, offensive=offensive)
                current = getattr(self.state, field_name)
                if not isinstance(current, FootballDeckState):
                    raise RuntimeError("The match deck was not initialized.")
                changes[field_name] = self._deal_deck(
                    current.owned,
                    self._deck_rngs[f"{side.value}_{group}"],
                    3 if offensive else 2,
                )
        self.state = replace(self.state, **changes)

    def _require_action(self, expected: FootballAwaitedAction) -> None:
        if self.state.status is FootballMatchStatus.COMPLETED:
            raise ValueError("A completed match cannot accept new actions.")
        if self.state.awaited_action is not expected:
            raise ValueError(f"Action is not legal while awaiting {self.state.awaited_action!r}.")
        if (
            self.state.game_clock_seconds == 0
            and expected is not FootballAwaitedAction.CONVERSION
        ):
            raise ValueError("No action is legal after the period clock has expired.")

    def resolve_coin_toss(self, call: FootballCoinTossAction) -> FootballMatchState:
        """Team A calls the toss; the coin comes from the saved toss stream now.

        Records the call with the coin and the winner, then awaits the winner's
        choice (``resolve_toss_choice``). Reveals nothing about defense calls.
        """
        if call not in TOSS_CALLS:
            raise ValueError("A coin-toss call must be heads or tails.")
        self._require_action(FootballAwaitedAction.COIN_TOSS)
        coin = "heads" if self._toss_rng.random() < 0.5 else "tails"
        called = "heads" if call is FootballCoinTossAction.CALL_HEADS else "tails"
        winner = FootballTeamSide.TEAM_A if coin == called else FootballTeamSide.TEAM_B
        self.state = _record_event(
            replace(self.state, awaited_action=FootballAwaitedAction.TOSS_CHOICE),
            action=call,
            toss_result=coin,
            toss_winner=winner,
        )
        return self.state

    def resolve_toss_choice(self, choice: FootballCoinTossAction) -> FootballMatchState:
        """The toss winner's choice: RECEIVE or KICK before the opening kickoff
        (sets ``opening_possession``, so the second-half kickoff follows it), or
        OFFENSE_FIRST or DEFENSE_FIRST before overtime round 1."""
        self._require_action(FootballAwaitedAction.TOSS_CHOICE)
        winner = toss_winner(self.state)
        if winner is None:
            raise RuntimeError("The coin toss has no winner.")
        state = self.state
        if state.period >= 3:
            if choice not in OVERTIME_TOSS_CHOICES:
                raise ValueError("The overtime toss winner picks offense or defense first.")
            offense = winner if choice is FootballCoinTossAction.OFFENSE_FIRST else _opponent(winner)
            updated = _overtime_drive_start(state, offense)
        else:
            if choice not in OPENING_TOSS_CHOICES:
                raise ValueError("The opening toss winner picks receive or kick off.")
            receiver = winner if choice is FootballCoinTossAction.RECEIVE else _opponent(winner)
            updated = replace(
                state,
                possession=receiver,
                opening_possession=receiver,
                down=1,
                yards_to_go=FIRST_DOWN_YARDS,
                offense_field_position=TOUCHBACK_START_YARDS,
                awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
                current_drive_defensive_scheme=None,
            )
        self.state = _record_event(updated, action=choice, toss_winner=winner)
        return self.state

    def select_defensive_scheme(
        self, scheme: DefensiveSchemeAction | str | None
    ) -> FootballMatchState:
        if self.state.current_drive_defensive_scheme is not None:
            raise ValueError("A defensive scheme cannot be replaced mid-drive.")
        self._require_action(FootballAwaitedAction.DEFENSIVE_SCHEME)
        selected_scheme, selected_card = self._select_scheme_card(scheme)
        offense = self.state.possession
        defense = _opponent(offense)
        activations = self._drive_start_perks(offense, selected_scheme)
        updated = replace(
            self.state,
            current_drive_defensive_scheme=selected_scheme,
            awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
        )
        self.state = _record_event(
            updated,
            action=selected_scheme,
            card_id=selected_scheme.value,
            card_copy_id=(
                selected_card.copy_id if selected_card is not None else None
            ),
            perk_activations=tuple(activations),
        )
        self._cycle_played_card(defense, offensive=False, card=selected_card)
        if FootballPlayerPerkKind.HOT_ROUTE in team_perks(self.state, offense):
            swapped = self._hot_route(offense, selected_scheme)
            if swapped:
                event = self.state.match_events[-1]
                events = self.state.match_events[:-1] + (replace(
                    event,
                    perk_activations=event.perk_activations + (
                        FootballPerkActivation(FootballPlayerPerkKind.HOT_ROUTE, offense),
                    ),
                ),)
                self.state = replace(self.state, match_events=events)
        return self.state

    def _drive_start_perks(
        self, offense: FootballTeamSide, scheme: DefensiveSchemeAction
    ) -> list[FootballPerkActivation]:
        """Short Field (L5), Breathing Room (O6), and Read Keys (L4) as a drive starts."""
        state = self.state
        defense = _opponent(offense)
        offense_perks = team_perks(state, offense)
        activations: list[FootballPerkActivation] = []
        start = state.offense_field_position
        position = start
        entry = offense_perks.get(FootballPlayerPerkKind.SHORT_FIELD)
        if entry is not None and state.period <= 2 and self._previous_drive_punted_or_downs(offense):
            position += entry[1].value("yards")
            activations.append(FootballPerkActivation(
                FootballPlayerPerkKind.SHORT_FIELD, offense, entry[1].value("yards"),
            ))
        entry = offense_perks.get(FootballPlayerPerkKind.BREATHING_ROOM)
        if entry is not None and state.period <= 2 and start <= entry[1].value("threshold"):
            position += entry[1].value("yards")
            activations.append(FootballPerkActivation(
                FootballPlayerPerkKind.BREATHING_ROOM, offense, entry[1].value("yards"),
            ))
        if position != start:
            position = min(position, MAX_NONSCORING_RETURN_FIELD_POSITION)
            self.state = replace(
                state,
                offense_field_position=position,
                yards_to_go=min(FIRST_DOWN_YARDS, _drive_yards_remaining(position)),
            )
        if FootballPlayerPerkKind.READ_KEYS in team_perks(state, defense):
            activations.append(FootballPerkActivation(FootballPlayerPerkKind.READ_KEYS, defense))
        return activations

    def _previous_drive_punted_or_downs(self, offense: FootballTeamSide) -> bool:
        """Did the rival's drive just end in a punt or on downs (with no kickoff since)?"""
        for event in reversed(self.state.match_events):
            if event.action is FootballAutomaticAction.KICKOFF or isinstance(
                event.action, FootballConversionAction
            ):
                return False
            if event.action is FootballFourthDownAction.PUNT:
                return event.possession is offense
            if event.play_result is not None and event.play_result.turnover_on_downs:
                return event.possession is offense
            if isinstance(event.action, DefensiveSchemeAction):
                return False
        return False

    def _hot_route(self, offense: FootballTeamSide, scheme: DefensiveSchemeAction) -> bool:
        """Hot Route (W1): discard the countered hand card with the lowest expected yards."""
        deck = self._deck_for(offense, offensive=True)
        force_fold = (
            FootballPlayerPerkKind.FORCE_AND_FOLD in team_perks(self.state, _opponent(offense))
            and DEFENSIVE_SCHEME_FAMILIES[scheme] is FootballCardFamily.SCREEN_PASS
        )
        countered = []
        for index, card in enumerate(deck.hand):
            definition = OFFENSIVE_PLAY_CATALOG.get(card.card_id)
            if definition is None:
                continue
            if definition.family is DEFENSIVE_SCHEME_FAMILIES[scheme] or (
                force_fold and definition.family is FootballCardFamily.TOSS_RUN
            ):
                expected = calculate_match_play_estimate(
                    self.state, definition.action, scheme=scheme
                ).expected_yards
                countered.append((expected, index, card))
        if not countered:
            return False
        _, _, card = min(countered, key=lambda item: (item[0], item[1]))
        self._cycle_played_card(offense, offensive=True, card=card)
        return True

    def resolve_offensive_play(
        self, play: OffensivePlayAction | str | None
    ) -> FootballMatchState:
        if isinstance(play, str):
            offense_deck = self._deck_for(self.state.possession, offensive=True)
            selected_bonus = next(
                (card for card in offense_deck.hand if card.copy_id == play),
                None,
            )
            if selected_bonus is not None and selected_bonus.card_id in BONUS_CARD_CATALOG:
                return self.resolve_bonus_card(play)
        self._require_action(FootballAwaitedAction.OFFENSIVE_PLAY)
        scheme = self.state.current_drive_defensive_scheme
        if scheme is None:
            raise ValueError("A defensive scheme must be chosen before the snap.")
        previous_period = self.state.period
        offensive_side = self.state.possession
        defensive_side = _opponent(offensive_side)
        play, selected_card = self._select_offensive_card(play)
        if offensive_side is FootballTeamSide.TEAM_A:
            self._challenge_snapshot = self.state
            self._challenge_play_copy_id = (
                selected_card.copy_id if selected_card is not None else None
            )

        pre = self.state
        history = perk_history(pre)
        offense_perks = team_perks(pre, offensive_side)
        defense_perks = team_perks(pre, defensive_side)
        K = FootballPlayerPerkKind

        def perk_of(perks, kind):
            entry = perks.get(kind)
            return entry[1] if entry is not None else None

        play_definition = OFFENSIVE_PLAY_CATALOG[play.value]
        family = play_definition.family
        defense_family = DEFENSIVE_SCHEME_FAMILIES[scheme]
        offense_slots = play_definition.contributors
        defense_slots = DEFENSIVE_SCHEME_CATALOG[scheme.value].contributors
        estimate = calculate_match_play_estimate(pre, play, scheme=scheme)
        activations: list[FootballPerkActivation] = list(estimate.player_perks)

        def fire(kind, team, value=0.0) -> None:
            activations.append(FootballPerkActivation(kind, team, float(value)))

        def unused(perks, kind, team, scope):
            perk = perk_of(perks, kind)
            if perk is None or history.used(kind, team, scope):
                return None
            return perk

        offense_power = estimate.matchup.offense
        defense_power = estimate.matchup.defense
        remaining = _drive_yards_remaining(pre.offense_field_position)
        line_to_gain = max(0.1, min(pre.yards_to_go, remaining))
        goal_to_go = pre.yards_to_go >= remaining
        qb_play = FootballPosition.QB in offense_slots
        no_gain = False  # Short Memory erased a fumble: a no-gain run
        grab = False  # Spectacular Grab caught an incompletion
        wrecking = False  # Wrecking Ball forced a tackle for loss
        # Steps 1-2: the estimate already holds every input perk; roll with the match RNG.
        yards = estimate.yards_on_success + self.rng.uniform(
            -estimate.yardage_spread,
            estimate.yardage_spread,
        )
        turnover = False
        incomplete = False
        sack = False
        turnover_type: FootballTurnoverType | None = None
        if family in PASS_FAMILIES:
            interception_threshold = (
                estimate.incomplete_probability
                + (1.0 - estimate.incomplete_probability)
                * estimate.turnover_probability
            )

            def roll_catch() -> str:
                roll = self.rng.random()
                if roll < estimate.incomplete_probability:
                    return "incomplete"
                if roll < interception_threshold:
                    return "interception"
                return "catch"

            # Step 2b: a stopped pass may be sacked before the throw (no catch roll,
            # no completion reroll or swaps; docs/strategy-proposal.md §4).
            if estimate.sack_probability and self.rng.random() < estimate.sack_probability:
                catch = "stop_sack"
            else:
                catch = roll_catch()
            # Step 3: completion reroll.
            if (
                catch not in ("catch", "stop_sack")
                and family is FootballCardFamily.DEEP_PASS
                and unused(offense_perks, K.CONTESTED_CATCH, offensive_side, "game")
            ):
                catch = roll_catch()
                fire(K.CONTESTED_CATCH, offensive_side, 1.0 if catch == "catch" else 0.0)
            # Step 4: result swaps, offense first, then the defense; at most one swap.
            swapped = False
            if (
                catch == "interception"
                and unused(offense_perks, K.PASS_PRO, offensive_side, "game")
            ):
                catch, swapped = "incomplete", True
                fire(K.PASS_PRO, offensive_side)
            if (
                not swapped and catch == "interception" and qb_play
                and unused(offense_perks, K.SHORT_MEMORY, offensive_side, "game")
            ):
                catch, swapped = "incomplete", True
                fire(K.SHORT_MEMORY, offensive_side)
            if (
                not swapped and catch == "incomplete" and pre.down >= 3 and not goal_to_go
                and FootballPosition.WR in offense_slots
                and unused(offense_perks, K.SPECTACULAR_GRAB, offensive_side, "game")
            ):
                catch, swapped, grab = "catch", True, True
                fire(K.SPECTACULAR_GRAB, offensive_side)
            if (
                not swapped
                and catch == "incomplete"
                and pre.down >= 3
                and FootballPosition.SAFETIES in defense_slots
                and unused(defense_perks, K.TIP_DRILL, defensive_side, "game")
            ):
                catch, swapped = "interception", True
                fire(K.TIP_DRILL, defensive_side)
            stunt = unused(defense_perks, K.STUNT_SACK, defensive_side, "drive")
            if (
                not swapped
                and catch == "incomplete"
                and stunt is not None
                and FootballPosition.D_LINE in defense_slots
            ):
                catch, swapped = "sack", True
                fire(K.STUNT_SACK, defensive_side, stunt.value("yards"))
            if catch == "incomplete":
                incomplete = True
                yards = 0.0
            elif catch == "interception":
                turnover = True
                turnover_type = FootballTurnoverType.INTERCEPTION
                yards = 0.0
            elif catch == "sack":
                sack = True
                yards = -stunt.value("yards")
            elif catch == "stop_sack":
                sack = True
                yards = -self.rng.uniform(1.0, FAMILY_PROFILES[family].max_sack)
        elif self.rng.random() < estimate.turnover_probability:
            if qb_play and unused(offense_perks, K.SHORT_MEMORY, offensive_side, "game"):
                # Step 4 (offense swap): the lost fumble becomes a no-gain run.
                no_gain = True
                yards = 0.0
                fire(K.SHORT_MEMORY, offensive_side)
            else:
                turnover = True
                turnover_type = FootballTurnoverType.FUMBLE
                yards = min(yards, 0.0)

        completed = (
            family in PASS_FAMILIES
            and not incomplete and not turnover and not sack
        )
        clean_run = family in RUN_FAMILIES and not turnover and not no_gain
        # Step 4b: the big-play roll on a clean run or catch (one match-RNG draw):
        # a tackle for loss (runs), else a breakaway, else the normal gain stands.
        breakaway = False
        if completed or clean_run:
            profile = FAMILY_PROFILES[family]
            loss_chance, breakaway_chance = estimate.big_play_chances()
            big_play_roll = self.rng.random()
            if big_play_roll < loss_chance:
                yards = min(yards, -self.rng.uniform(1.0, profile.max_loss))
            elif big_play_roll < loss_chance + breakaway_chance:
                yards = max(yards, self.rng.uniform(*profile.breakaway_yards))
                breakaway = True
        # Step 4c: Wrecking Ball (defense) wins over Second Gear (offense) on one play;
        # Keep Read's no-loss Toss Run is protected and keeps Wrecking Ball unspent.
        if (
            clean_run and pre.down >= 3 and not estimate.keep_read
            and unused(defense_perks, K.WRECKING_BALL, defensive_side, "game")
        ):
            before = yards
            yards = min(yards, -self.rng.uniform(1.0, FAMILY_PROFILES[family].max_loss))
            breakaway, wrecking = False, True
            fire(K.WRECKING_BALL, defensive_side, before - yards)
        perk = unused(offense_perks, K.SECOND_GEAR, offensive_side, "game")
        if (
            clean_run and not wrecking and not breakaway and perk is not None
            and family in (FootballCardFamily.TOSS_RUN, FootballCardFamily.INSIDE_RUN)
            and yards >= perk.value("yards")
        ):
            before = yards
            yards = max(yards, self.rng.uniform(*FAMILY_PROFILES[family].breakaway_yards))
            breakaway = True
            fire(K.SECOND_GEAR, offensive_side, min(yards, remaining) - before)
        if turnover or incomplete or sack or no_gain:
            # Additive-yard perks only pay on a gain.
            activations = [
                activation for activation in activations
                if activation.kind not in (K.CHECKDOWN, K.DOWNHILL)
            ]
        # Step 5: yards. Big gain, then the run floor, then defensive caps (which win).
        perk = unused(offense_perks, K.ORBIT_BREAKAWAY, offensive_side, "half")
        if (
            completed and family is FootballCardFamily.SCREEN_PASS and perk is not None
            and not breakaway
        ):
            if self.rng.random() < perk.value("chance"):
                yards += perk.value("yards")
                fire(K.ORBIT_BREAKAWAY, offensive_side, perk.value("yards"))
        perk = unused(offense_perks, K.FALL_FORWARD, offensive_side, "drive")
        if (
            clean_run and family is FootballCardFamily.INSIDE_RUN and perk is not None
            and not wrecking and yards < perk.value("yards")
        ):
            yards = perk.value("yards")
            fire(K.FALL_FORWARD, offensive_side, yards)
        perk = perk_of(defense_perks, K.CONTAIN)
        if (
            completed and family is FootballCardFamily.SCREEN_PASS and perk is not None
            and FootballPosition.D_LINE in defense_slots and yards > perk.value("cap")
        ):
            yards = perk.value("cap")
            breakaway = False  # a capped breakaway reads as an ordinary play
            fire(K.CONTAIN, defensive_side, yards)
        perk = perk_of(defense_perks, K.DEEP_LOCK)
        if (
            completed and defense_family is FootballCardFamily.DEEP_PASS and perk is not None
            and FootballPosition.CORNERBACKS in defense_slots and yards > perk.value("cap")
        ):
            yards = perk.value("cap")
            breakaway = False
            fire(K.DEEP_LOCK, defensive_side, yards)
        # Angle Tackle: the last cap; a surviving breakaway is caught after N yards
        # (at the 1 when the goal line is that close).
        perk = unused(defense_perks, K.ANGLE_TACKLE, defensive_side, "half")
        if breakaway and perk is not None and yards > perk.value("yards"):
            before = min(yards, remaining)
            cap = perk.value("yards")
            yards = cap if remaining > cap else max(0.0, remaining - 1.0)
            breakaway = False
            fire(K.ANGLE_TACKLE, defensive_side, before - yards)

        # Step 6: spot. Offense first (one change at most), then the defense has the
        # last word.
        offense_spotted = False
        if grab:
            # Spectacular Grab's catch gains at least the line to gain.
            yards = max(yards, line_to_gain)
            offense_spotted = True
        elif completed:
            perk = unused(offense_perks, K.MOVE_THE_STICKS, offensive_side, "half")
            pylon = unused(offense_perks, K.PYLON_REACH, offensive_side, "game")
            if (
                perk is not None and family is FootballCardFamily.SCREEN_PASS
                and not goal_to_go and yards < line_to_gain
                and line_to_gain - yards <= perk.value("yards")
            ):
                yards = line_to_gain
                offense_spotted = True
                fire(K.MOVE_THE_STICKS, offensive_side)
            elif (
                pylon is not None and FootballPosition.WR in offense_slots
                and yards < remaining
                and pre.offense_field_position + yards >= GOAL_LINE_YARDS - pylon.value("yards")
            ):
                yards = remaining
                offense_spotted = True
                fire(K.PYLON_REACH, offensive_side)
        perk = unused(offense_perks, K.PUSH_THE_PILE, offensive_side, "half")
        if (
            not offense_spotted and perk is not None and not wrecking
            and pre.down >= 3 and pre.yards_to_go <= perk.value("distance")
            and (
                (clean_run and family in (FootballCardFamily.OPTION, FootballCardFamily.INSIDE_RUN))
                or (completed and family is FootballCardFamily.PA_PASS)
            )
            and yards < line_to_gain
        ):
            fire(K.PUSH_THE_PILE, offensive_side, line_to_gain - yards)
            yards = line_to_gain
        if not turnover and not incomplete:
            perk = unused(defense_perks, K.HOLD_THE_LINE, defensive_side, "half")
            last_line = unused(defense_perks, K.LAST_LINE, defensive_side, "game")
            if (
                perk is not None and pre.down >= 3
                and line_to_gain <= yards < remaining
                and yards - line_to_gain < perk.value("margin")
            ):
                yards = line_to_gain - perk.value("short")
                fire(K.HOLD_THE_LINE, defensive_side)
            elif (
                last_line is not None and yards >= remaining
                and remaining >= last_line.value("distance")
            ):
                yards = remaining - 1.0
                fire(K.LAST_LINE, defensive_side)

        perk_effects = list(_play_perk_effect_messages(
            estimate,
            play,
            incomplete=incomplete,
            turnover=turnover,
        ))

        # Step 7: clock. Card time x coach multiplier, Hurry-Up cap, added seconds.
        offense_upgrades = (
            pre.team_a_coach_upgrades
            if offensive_side is FootballTeamSide.TEAM_A
            else pre.team_b_coach_upgrades
        )
        if incomplete:
            clock_cost = INCOMPLETE_PASS_CLOCK_SECONDS
        else:
            clock_cost = adjusted_offensive_play_clock_seconds(
                play_definition.clock_seconds, offense_upgrades,
            )
            offense_score, defense_score = (
                (pre.team_a_score, pre.team_b_score)
                if offensive_side is FootballTeamSide.TEAM_A
                else (pre.team_b_score, pre.team_a_score)
            )
            perk = perk_of(offense_perks, K.HURRY_UP_CAPTAIN)
            if (
                perk is not None and completed
                and pre.period <= 2 and pre.game_clock_seconds <= perk.value("window_seconds")
                and clock_cost > perk.value("seconds")
            ):
                clock_cost = int(perk.value("seconds"))
                fire(K.HURRY_UP_CAPTAIN, offensive_side, clock_cost)
            perk = perk_of(offense_perks, K.FOUR_MINUTE_DRILL)
            if (
                perk is not None and clean_run and family is FootballCardFamily.INSIDE_RUN
                and pre.period == 2 and offense_score > defense_score
            ):
                clock_cost += int(perk.value("seconds"))
                fire(K.FOUR_MINUTE_DRILL, offensive_side, perk.value("seconds"))
            perk = perk_of(defense_perks, K.KEEP_IT_INBOUNDS)
            if perk is not None and completed and pre.period == 2 and defense_score > offense_score:
                clock_cost += int(perk.value("seconds"))
                fire(K.KEEP_IT_INBOUNDS, defensive_side, perk.value("seconds"))
            clock_cost = max(1, clock_cost)

        positive_gain = yards > 0
        if positive_gain:
            yards = min(yards, remaining)
        new_position = pre.offense_field_position + yards
        touchdown = False
        first_down = False
        turnover_on_downs = False
        points_scored = 0
        scoring_team: FootballTeamSide | None = None
        drive_ended = True
        after_safety_kickoff = False
        if new_position <= 0 and yards < 0:
            scoring_team = defensive_side
            points_scored = SAFETY_POINTS
            scored = _add_score(pre, scoring_team, SAFETY_POINTS)
            next_state = _after_possession_change(
                scored,
                possession=scoring_team,
                field_position=TOUCHBACK_START_YARDS,
                clock_cost=clock_cost,
            )
            next_state = self._finish_action(next_state, points=SAFETY_POINTS)
            after_safety_kickoff = True
        elif new_position >= GOAL_LINE_YARDS and positive_gain:
            touchdown = True
            drive_ended = False  # the conversion still belongs to this drive
            scoring_team = offensive_side
            points_scored = TOUCHDOWN_POINTS
            scored = _add_score(pre, scoring_team, TOUCHDOWN_POINTS)
            next_state = self._conversion_state(
                replace(
                    scored,
                    game_clock_seconds=run_clock(pre, clock_cost),
                ),
                scoring_team,
                scheme,
            )
        elif turnover:
            return_yards = (
                estimate.interception_return_yards
                if play in _PASS_PLAYS
                else 0.0
            )
            if return_yards:
                perk_effects.append("Ball-Hawk: +10 interception return yards")
            if (
                turnover_type is FootballTurnoverType.INTERCEPTION
                and unused(defense_perks, K.HOUSE_CALL, defensive_side, "game")
            ):
                # House Call: the first interception of the game is returned all the way.
                fire(K.HOUSE_CALL, defensive_side, GOAL_LINE_YARDS - (100.0 - new_position))
                return_yards = GOAL_LINE_YARDS
            return_field_position = 100.0 - new_position + return_yards
            if return_yards and return_field_position >= GOAL_LINE_YARDS:
                scoring_team = defensive_side
                points_scored = TOUCHDOWN_POINTS
                scored = _add_score(pre, scoring_team, points_scored)
                next_state = self._conversion_state(
                    replace(
                        scored,
                        game_clock_seconds=run_clock(pre, clock_cost),
                    ),
                    scoring_team,
                    scheme,
                )
            else:
                next_state = _after_possession_change(
                    pre,
                    possession=defensive_side,
                    field_position=return_field_position,
                    clock_cost=clock_cost,
                )
        else:
            first_down = yards >= line_to_gain
            remaining_goal_distance = _drive_yards_remaining(new_position)
            if first_down:
                next_yards_to_go = min(FIRST_DOWN_YARDS, remaining_goal_distance)
                if next_yards_to_go <= 0:
                    next_yards_to_go = FIRST_DOWN_YARDS
                next_state = replace(
                    pre,
                    down=1,
                    yards_to_go=next_yards_to_go,
                    offense_field_position=new_position,
                    game_clock_seconds=run_clock(pre, clock_cost),
                    awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
                )
                drive_ended = False
            elif pre.down == 4:
                turnover_on_downs = True
                next_state = _after_possession_change(
                    pre,
                    possession=defensive_side,
                    field_position=100.0 - new_position,
                    clock_cost=clock_cost,
                )
            else:
                next_down = min(pre.down + 1, 4)
                next_state = replace(
                    pre,
                    down=next_down,
                    yards_to_go=max(0.1, line_to_gain - yards),
                    offense_field_position=new_position,
                    game_clock_seconds=run_clock(pre, clock_cost),
                    awaited_action=(
                        FootballAwaitedAction.FOURTH_DOWN_DECISION
                        if next_down == 4
                        else FootballAwaitedAction.OFFENSIVE_PLAY
                    ),
                )
                drive_ended = False
        if pre.period >= 3 and next_state.status is FootballMatchStatus.IN_PROGRESS:
            # College overtime: a defensive score ends the game at once; so does
            # the round's second team taking the lead (no try after its
            # touchdown); any other drive end hands over or ends the round.
            if points_scored and scoring_team is defensive_side:
                next_state = _complete_match(next_state)
            elif touchdown:
                if _overtime_second_team_leads(next_state, offensive_side):
                    next_state = _complete_match(next_state)
            elif drive_ended:
                next_state = _overtime_after_drive(next_state, offensive_side)
        if not points_scored:
            next_state = self._finish_action(next_state)

        # Step 8: cards. The played card cycles (Outlet Repeat keeps it), then
        # offensive card perks, then defensive ones, then the end-of-drive trim.
        takeaway = turnover or turnover_on_downs
        perk = unused(offense_perks, K.OUTLET_REPEAT, offensive_side, "drive")
        if (
            perk is not None and selected_card is not None
            and family is FootballCardFamily.SCREEN_PASS and (first_down or touchdown)
        ):
            fire(K.OUTLET_REPEAT, offensive_side)
        else:
            self._cycle_played_card(offensive_side, offensive=True, card=selected_card)
        perk = unused(offense_perks, K.MESH_READ, offensive_side, "drive")
        if (
            perk is not None and clean_run and family is FootballCardFamily.TOSS_RUN
            and yards >= perk.value("yards")
        ):
            if self._pull_family_card(offensive_side, FootballCardFamily.PA_PASS):
                fire(K.MESH_READ, offensive_side, 1)
        perk = unused(offense_perks, K.OPTION_LEDGER, offensive_side, "game")
        if perk is not None:
            families = {snap.family for snap in history.drive_snaps(offensive_side)}
            if len(families) < perk.value("families") <= len(families | {family}):
                drawn = self._draw_cards(offensive_side, offensive=True, count=int(perk.value("cards")))
                if drawn:
                    fire(K.OPTION_LEDGER, offensive_side, drawn)
        perk = unused(offense_perks, K.RELEASE_READ, offensive_side, "drive")
        if (
            perk is not None and completed and family is FootballCardFamily.PA_PASS
            and yards >= perk.value("yards")
        ):
            if self._churn_random_card(defensive_side, offensive=False):
                fire(K.RELEASE_READ, offensive_side)
        perk = unused(offense_perks, K.TEMPO_READ, offensive_side, "drive")
        if perk is not None and first_down and family is FootballCardFamily.OPTION:
            drawn = self._draw_cards(offensive_side, offensive=True, count=int(perk.value("cards")))
            if drawn:
                fire(K.TEMPO_READ, offensive_side, drawn)
        if completed and family is FootballCardFamily.PA_PASS and unused(
            offense_perks, K.SCREEN_WALL, offensive_side, "drive"
        ):
            fire(K.SCREEN_WALL, offensive_side)
        if (
            pre.down == 3 and not first_down and not touchdown and not takeaway
            and not points_scored
            and unused(defense_perks, K.COLLAPSE, defensive_side, "drive")
        ):
            if self._churn_random_card(offensive_side, offensive=True):
                fire(K.COLLAPSE, defensive_side)
        if (
            incomplete and family is FootballCardFamily.SCREEN_PASS
            and FootballPosition.CORNERBACKS in defense_slots
            and unused(defense_perks, K.BRACKET, defensive_side, "game")
        ):
            if self._churn_random_card(offensive_side, offensive=True, replace_card=False):
                fire(K.BRACKET, defensive_side)
        perk = unused(defense_perks, K.FIT_AND_SHED, defensive_side, "drive")
        if (
            perk is not None and not turnover and not touchdown
            and (incomplete or yards <= perk.value("yards"))
            and FootballPosition.LINEBACKERS in defense_slots
        ):
            drawn = self._draw_cards(defensive_side, offensive=False, count=int(perk.value("cards")))
            if drawn:
                fire(K.FIT_AND_SHED, defensive_side, drawn)
        if (
            first_down and family in RUN_FAMILIES
            and unused(defense_perks, K.CAPTAINS_ADJUSTMENT, defensive_side, "drive")
        ):
            fire(K.CAPTAINS_ADJUSTMENT, defensive_side)
        perk = perk_of(defense_perks, K.SUDDEN_CHANGE)
        if perk is not None and takeaway:
            drawn = self._draw_cards(defensive_side, offensive=True, count=int(perk.value("cards")))
            if drawn:
                fire(K.SUDDEN_CHANGE, defensive_side, drawn)
        if drive_ended:
            activations.extend(self._end_drive(
                offensive_side, scheme, touchdown_scored=False,
                redeal=_redeals_hands(previous_period, next_state.period),
                challengeable=turnover or turnover_on_downs,
            ))

        result = FootballPlayResult(
            offensive_play=play,
            yards_gained=yards,
            clock_seconds_used=clock_used(pre, clock_cost),
            points_scored=points_scored,
            turnover=turnover,
            possession_changed=turnover or turnover_on_downs or bool(points_scored),
            defensive_scheme=scheme,
            incomplete=incomplete,
            offense_power=offense_power,
            defense_power=defense_power,
            perk_effects=tuple(perk_effects),
            turnover_on_downs=turnover_on_downs,
            turnover_type=turnover_type,
            perk_activations=tuple(activations),
            breakaway=breakaway and not turnover and yards > 0,
        )
        self.state = _record_event(
            self._with_current_decks(next_state),
            action=play,
            play_result=result,
            points_scored=points_scored,
            scoring_team=scoring_team,
            clock_seconds_used=result.clock_seconds_used,
            perk_effects=result.perk_effects,
            perk_activations=result.perk_activations,
            card_id=play.value,
            card_copy_id=(
                selected_card.copy_id if selected_card is not None else None
            ),
        )
        if after_safety_kickoff and self.state.period == previous_period:
            self.state = self._resolve_kickoff(self.state, offensive_side)
        self._offer_green_dog(
            pre, defensive_side, converted=pre.down >= 3 and first_down,
            previous_period=previous_period,
        )
        return self._finish_play_action(
            self.state,
            offensive_side,
            selected_card,
            previous_period=previous_period,
            challengeable=result.turnover or result.turnover_on_downs,
        )

    def _finish_action(
        self,
        state: FootballMatchState,
        *,
        points: int = 0,
    ) -> FootballMatchState:
        if (
            points
            and state.period >= 3
            and state.awaited_action is not FootballAwaitedAction.CONVERSION
        ):
            return _complete_match(state)
        return _advance_period_if_expired(state, self.rng)

    @staticmethod
    def _conversion_state(
        state: FootballMatchState,
        team: FootballTeamSide,
        defensive_scheme: DefensiveSchemeAction,
    ) -> FootballMatchState:
        return replace(
            state,
            possession=team,
            down=1,
            yards_to_go=2.0,
            offense_field_position=98.0,
            awaited_action=FootballAwaitedAction.CONVERSION,
            current_drive_defensive_scheme=defensive_scheme,
            conversion_team=team,
        )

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

    def _finish_scoring_sequence(
        self,
        state: FootballMatchState,
        *,
        kickoff_team: FootballTeamSide,
        previous_period: int,
    ) -> FootballMatchState:
        self.state = state
        if (
            state.status is FootballMatchStatus.IN_PROGRESS
            and state.period < 3
            and state.period == previous_period
        ):
            state = self._resolve_kickoff(state, kickoff_team)
            self.state = state
        self._reset_for_period_boundary(previous_period)
        return self.state

    def resolve_conversion(
        self,
        action: FootballConversionAction,
        play: OffensivePlayAction | str | None = None,
    ) -> FootballMatchState:
        if not isinstance(action, FootballConversionAction):
            raise ValueError("Conversion choice must be a FootballConversionAction.")
        if action is FootballConversionAction.EXTRA_POINT and play is not None:
            raise ValueError("An extra-point attempt cannot select an offensive card.")
        self._require_action(FootballAwaitedAction.CONVERSION)
        team = self.state.conversion_team
        scheme = self.state.current_drive_defensive_scheme
        if team is None or scheme is None:
            raise RuntimeError("The conversion state is missing its team or defense.")
        previous_period = self.state.period
        scoring_team: FootballTeamSide | None = None
        points = 0
        blocked = False
        gross_yards: float | None = None
        perk_effects: tuple[str, ...] = ()
        description: str
        selected_play: OffensivePlayAction | None = None
        selected_card: FootballCardCopy | None = None

        activations: list[FootballPerkActivation] = []
        if action is FootballConversionAction.EXTRA_POINT:
            rush = kick_rush_bonus(self.state, team)
            blocked = self.rng.random() < EXTRA_POINT_BLOCK_CHANCE + rush
            if blocked and rush:
                activations.append(FootballPerkActivation(
                    FootballPlayerPerkKind.KICK_RUSH, _opponent(team),
                ))
            if blocked:
                description = "Extra point blocked"
                if self.rng.random() < TWO_POINT_RETURN_TOUCHDOWN_CHANCE:
                    scoring_team = _opponent(team)
                    points = 2
                    description = "Blocked extra point returned for two"
            elif self.rng.random() < EXTRA_POINT_SUCCESS_CHANCE:
                scoring_team = team
                points = 1
                description = "Extra point good"
            else:
                description = "Extra point missed"
        else:
            play, selected_card = self._select_offensive_card(play)
            selected_play = play
            estimate = calculate_match_play_estimate(
                self.state,
                play,
                scheme=scheme,
                is_conversion=True,
            )
            activations.extend(estimate.player_perks)
            gross_yards = max(
                0.0,
                estimate.yards_on_success
                + self.rng.uniform(
                    -estimate.yardage_spread,
                    estimate.yardage_spread,
                ),
            )
            incomplete = False
            turnover = False
            if play in _PASS_PLAYS and not estimate.keep_read:
                roll = self.rng.random()
                incomplete = roll < estimate.incomplete_probability
                turnover = (
                    not incomplete
                    and roll
                    < estimate.incomplete_probability
                    + (1.0 - estimate.incomplete_probability)
                    * estimate.turnover_probability
                )
            else:
                turnover = self.rng.random() < estimate.turnover_probability
            pass_turnover = play in _PASS_PLAYS and not estimate.keep_read
            if turnover and self.rng.random() < TWO_POINT_RETURN_TOUCHDOWN_CHANCE:
                scoring_team = _opponent(team)
                points = 2
                description = "Two-point attempt returned for two"
            elif not incomplete and not turnover and gross_yards >= 2.0:
                scoring_team = team
                points = 2
                description = f"Two-point {play.value.replace('_', ' ')} successful"
            else:
                result = (
                    "intercepted"
                    if turnover and pass_turnover
                    else "fumbled"
                    if turnover
                    else "incomplete"
                    if incomplete
                    else f"stopped at {gross_yards:.1f} yards"
                )
                description = (
                    f"Two-point {play.value.replace('_', ' ')} {result}"
                )
            perk_effects = _play_perk_effect_messages(
                estimate,
                play,
                incomplete=incomplete,
                turnover=turnover,
            )
            if selected_card is not None:
                self._cycle_played_card(team, offensive=True, card=selected_card)

        state = self.state
        if points:
            if scoring_team is None:
                raise RuntimeError("A successful conversion must identify its scorer.")
            state = _add_score(state, scoring_team, points)
        state = replace(
            state,
            down=1,
            yards_to_go=FIRST_DOWN_YARDS,
            offense_field_position=TOUCHBACK_START_YARDS,
            awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
            current_drive_defensive_scheme=None,
            conversion_team=None,
        )
        if state.period >= 3:
            state = _overtime_after_drive(state, team)  # the try ends the drive
        else:
            state = _advance_period_if_expired(state, self.rng)
        if state.status is FootballMatchStatus.IN_PROGRESS:
            # The two-point try (or PAT) ends the scoring drive.
            activations.extend(self._end_drive(
                team, scheme, touchdown_scored=True,
                redeal=_redeals_hands(previous_period, state.period),
            ))
            state = self._with_current_decks(state)
        self.state = _record_event(
            state,
            action=action,
            points_scored=points,
            scoring_team=scoring_team,
            description=description,
            gross_yards=gross_yards,
            blocked=blocked,
            clock_seconds_used=0,
            perk_effects=perk_effects,
            perk_activations=tuple(activations),
            card_id=selected_play.value if selected_play is not None else None,
            card_copy_id=(
                selected_card.copy_id if selected_card is not None else None
            ),
        )
        self._challenge_snapshot = None
        self._challenge_play_copy_id = None
        if self.state.status is FootballMatchStatus.COMPLETED:
            return self.state
        return self._finish_scoring_sequence(
            self.state,
            kickoff_team=team,
            previous_period=previous_period,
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
        self._reset_for_period_boundary(previous_period, kicking_team)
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
