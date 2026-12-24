"""The game clock: play durations, the two-minute warning, and clock notes."""

from __future__ import annotations

from math import floor

from src.engine.football import FootballMatchEvent, FootballMatchState
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    FootballAutomaticAction,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballFourthDownAction,
    FootballPlayerPerkKind,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_rules import (
    FIELD_GOAL_CLOCK_SECONDS,
    INCOMPLETE_PASS_CLOCK_SECONDS,
    KICKOFF_CLOCK_SECONDS,
    MAX_COACH_CLOCK_MULTIPLIER,
    MIN_COACH_CLOCK_MULTIPLIER,
    PUNT_CLOCK_SECONDS,
    TWO_MINUTE_WARNING_SECONDS,
    _clamp,
    coach_upgrade_magnitude,
)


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


def _event_offense(state: FootballMatchState, event: FootballMatchEvent) -> FootballTeamSide:
    """The team that had the ball when ``event`` happened (from the event before it)."""
    index = event.sequence - 1  # sequences count from 1
    events = state.match_events
    if 1 <= index <= len(events):
        return events[index - 1].possession
    return event.possession


def card_clock_seconds(
    state: FootballMatchState,
    event: FootballMatchEvent,
    upgrades: tuple[FootballCoachUpgradeEffect, ...],
) -> int:
    """The card time ``event``'s snap ran on: the card's clock with the coach clock
    upgrades, halved (rounded up) for a two-minute play snapped in the last 2:00
    of a half (plan step 22D), read from the event before it."""
    from src.engine.football_card_effects import (
        FootballCardEffectReading,
        TWO_MINUTE_CLOCK_SCALE,
        scaled_play_clock,
        two_minute_clock_applies,
    )
    from src.engine.football_enums import FootballCardEffect

    play = event.play_result.offensive_play
    definition = OFFENSIVE_PLAY_CATALOG[play.value]
    seconds = adjusted_offensive_play_clock_seconds(definition.clock_seconds, upgrades)
    if definition.effect is not FootballCardEffect.TWO_MINUTE:
        return seconds
    index = event.sequence - 1  # sequences count from 1
    events = state.match_events
    before = events[index - 1] if 1 <= index <= len(events) else None
    if before is None or not two_minute_clock_applies(before.period, before.game_clock_seconds):
        return seconds
    return scaled_play_clock(seconds, FootballCardEffectReading(True, clock_scale=TWO_MINUTE_CLOCK_SCALE))


def full_clock_seconds(state: FootballMatchState, event: FootballMatchEvent) -> int | None:
    """The clock ``event``'s snap or kick would have used with time to spare.

    Mirrors the clock step of ``resolve_offensive_play`` (incomplete passes 5 s;
    else the card's time with the offense's coach clock upgrades, plus Clock
    Killer's seconds) and the fixed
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
    seconds = card_clock_seconds(state, event, upgrades)
    for activation in result.perk_activations:
        if activation.kind is FootballPlayerPerkKind.CLOCK_KILLER:
            seconds += int(activation.value)
    return max(1, seconds)
