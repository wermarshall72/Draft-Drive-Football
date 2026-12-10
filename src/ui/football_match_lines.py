"""Field geometry for the match screen: absolute spots, goal directions, and the play line drawn
for each event."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from src.engine.football import FootballMatchEvent
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    OFFENSIVE_PLAY_FAMILIES,
    RUN_FAMILIES,
    DefensiveSchemeAction,
    FootballAutomaticAction,
    FootballBonusCardAction,
    FootballCardFamily,
    FootballCoinTossAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballPerkDecision,
    FootballTeamSide,
    OffensivePlayAction,
)

# The human always plays Team A; the rival's defense call is secret from them.
HUMAN_SIDE = FootballTeamSide.TEAM_A
RIVAL_SIDE = FootballTeamSide.TEAM_B
KICKOFF_SPOT = 35.0
CONVERSION_SPOT = 98.0
SAFETY_POINTS = 2


class PlayLineKind(Enum):
    RUN = "run"
    PASS = "pass"
    OTHER = "other"


@dataclass(frozen=True)
class PlaySegment:
    kind: PlayLineKind
    start: float
    end: float


@dataclass(frozen=True)
class PlayLine:
    """The drawable result of one snap or kick, in absolute field yards."""

    segments: tuple[PlaySegment, ...] = ()
    incomplete_at: float | None = None
    turnover_at: float | None = None
    blocked_at: float | None = None
    flash_end_zone: float | None = None  # 0.0 = left end zone, 100.0 = right


CLEAR_LINE = PlayLine()


def opponent(side: FootballTeamSide) -> FootballTeamSide:
    return FootballTeamSide.TEAM_B if side is FootballTeamSide.TEAM_A else FootballTeamSide.TEAM_A


def absolute_spot(side: FootballTeamSide, offense_position: float) -> float:
    return offense_position if side is FootballTeamSide.TEAM_A else 100.0 - offense_position


def direction(side: FootballTeamSide) -> int:
    return 1 if side is FootballTeamSide.TEAM_A else -1


def attacking_goal(side: FootballTeamSide) -> float:
    return 100.0 if side is FootballTeamSide.TEAM_A else 0.0


def own_goal(side: FootballTeamSide) -> float:
    return 0.0 if side is FootballTeamSide.TEAM_A else 100.0


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


def play_family_kind(family: FootballCardFamily) -> PlayLineKind:
    return PlayLineKind.RUN if family in RUN_FAMILIES else PlayLineKind.PASS


def play_kind(action: OffensivePlayAction) -> PlayLineKind:
    return play_family_kind(OFFENSIVE_PLAY_FAMILIES[action])


def _event_spot(event: FootballMatchEvent) -> float:
    return absolute_spot(event.possession, event.offense_field_position)


def _same_period(previous: FootballMatchEvent, event: FootballMatchEvent) -> bool:
    # Overtime repositions the ball after every drive (and the start of overtime
    # does too); a snapshot taken after that reset no longer describes where the
    # play itself ended.
    return previous.period < 3 and (event.period == previous.period or event.period < 3)


def _segment(kind: PlayLineKind, start: float, end: float) -> tuple[PlaySegment, ...]:
    start, end = _clamp(start), _clamp(end)
    if abs(end - start) < 0.05:
        return ()
    return (PlaySegment(kind, start, end),)


def play_line(
    event: FootballMatchEvent, previous: FootballMatchEvent | None
) -> PlayLine | None:
    """Return the line for a snap or kick, ``CLEAR_LINE`` to clear, or ``None`` to keep.

    ``previous`` is the event before ``event``; its snapshot is the pre-snap spot.
    """
    action = event.action
    if isinstance(action, FootballBonusCardAction):
        return CLEAR_LINE if event.reverses_event_sequences else None
    if isinstance(action, FootballCoinTossAction):
        return CLEAR_LINE  # a fresh start: the opening, or overtime
    if (
        isinstance(action, (DefensiveSchemeAction, FootballPerkDecision))
        or action is FootballFourthDownAction.GO_FOR_IT
    ):
        return None
    if action is FootballAutomaticAction.KICKOFF:
        return _kickoff_line(event)
    if previous is None:
        return None
    side = previous.possession
    start = _event_spot(previous)
    forward = direction(side)
    if isinstance(action, OffensivePlayAction):
        return _offensive_line(event, previous, side, start, forward)
    if action is FootballFourthDownAction.PUNT:
        return _punt_line(event, previous, side, start, forward)
    if action is FootballFourthDownAction.FIELD_GOAL:
        if event.blocked:
            return _blocked_line(event, previous, side, start)
        segments = _segment(PlayLineKind.OTHER, start, attacking_goal(side))
        return PlayLine(
            segments=segments,
            flash_end_zone=attacking_goal(side) if event.points_scored else None,
        )
    if isinstance(action, FootballConversionAction):
        return _conversion_line(event, side)
    return None


def _offensive_line(
    event: FootballMatchEvent,
    previous: FootballMatchEvent,
    side: FootballTeamSide,
    start: float,
    forward: int,
) -> PlayLine:
    result = event.play_result
    assert result is not None
    kind = play_kind(result.offensive_play)
    if result.incomplete:
        return PlayLine(incomplete_at=start)
    if result.turnover:
        spot = _clamp(start + forward * result.yards_gained)
        segments = _segment(kind, start, spot)
        defense = opponent(side)
        flash = None
        if event.points_scored == SAFETY_POINTS:
            # A fumble behind the offense's own goal line is a safety, not a return.
            segments = _segment(kind, start, own_goal(side))
            return PlayLine(
                segments=segments, turnover_at=own_goal(side), flash_end_zone=own_goal(side)
            )
        if event.points_scored and event.scoring_team is defense:
            end = attacking_goal(defense)
            flash = end
        elif _same_period(previous, event) and event.possession is defense:
            end = _event_spot(event)
        else:
            end = spot
        segments += _segment(PlayLineKind.OTHER, spot, end)
        return PlayLine(segments=segments, turnover_at=spot, flash_end_zone=flash)
    end = _clamp(start + forward * result.yards_gained)
    flash = None
    if event.points_scored and event.scoring_team is side:
        end = attacking_goal(side)
        flash = end
    elif event.points_scored:
        end = own_goal(side)
        flash = end
    return PlayLine(segments=_segment(kind, start, end), flash_end_zone=flash)


def _punt_line(
    event: FootballMatchEvent,
    previous: FootballMatchEvent,
    side: FootballTeamSide,
    start: float,
    forward: int,
) -> PlayLine:
    if event.blocked:
        return _blocked_line(event, previous, side, start)
    gross = event.gross_yards or 0.0
    landing = _clamp(start + forward * gross)
    segments = _segment(PlayLineKind.OTHER, start, landing)
    returned = event.return_yards or 0.0
    if returned:
        segments += _segment(PlayLineKind.OTHER, landing, landing - forward * returned)
    return PlayLine(segments=segments)


def _blocked_line(
    event: FootballMatchEvent,
    previous: FootballMatchEvent,
    side: FootballTeamSide,
    start: float,
) -> PlayLine:
    if event.points_scored:
        end = own_goal(side)
        return PlayLine(
            segments=_segment(PlayLineKind.OTHER, start, end),
            blocked_at=start,
            flash_end_zone=end,
        )
    end = _event_spot(event) if _same_period(previous, event) else start
    return PlayLine(segments=_segment(PlayLineKind.OTHER, start, end), blocked_at=start)


def _kickoff_line(event: FootballMatchEvent) -> PlayLine:
    receiving = event.possession
    kicking = opponent(receiving)
    kick_spot = absolute_spot(kicking, KICKOFF_SPOT)
    landing = absolute_spot(kicking, min(100.0, KICKOFF_SPOT + (event.gross_yards or 0.0)))
    segments = _segment(PlayLineKind.OTHER, kick_spot, landing)
    returned = event.return_yards or 0.0
    flash = None
    if event.points_scored:
        end = attacking_goal(receiving)
        flash = end
    else:
        end = absolute_spot(receiving, returned) if returned else landing
    segments += _segment(PlayLineKind.OTHER, landing, end)
    return PlayLine(segments=segments, flash_end_zone=flash)


def _conversion_line(event: FootballMatchEvent, side: FootballTeamSide) -> PlayLine:
    start = absolute_spot(side, CONVERSION_SPOT)
    goal = attacking_goal(side)
    if event.action is FootballConversionAction.EXTRA_POINT:
        if event.blocked:
            return PlayLine(blocked_at=start)
        return PlayLine(segments=_segment(PlayLineKind.OTHER, start, goal))
    kind = (
        play_kind(OffensivePlayAction(event.card_id))
        if event.card_id in OFFENSIVE_PLAY_CATALOG
        else PlayLineKind.RUN
    )
    description = (event.description or "").lower()
    if "incomplete" in description:
        return PlayLine(incomplete_at=start)
    if event.points_scored and event.scoring_team is side:
        return PlayLine(segments=_segment(kind, start, goal))
    if "intercepted" in description or "fumbled" in description or event.points_scored:
        return PlayLine(turnover_at=start)
    gross = event.gross_yards or 0.0
    return PlayLine(segments=_segment(kind, start, start + direction(side) * gross))


def latest_play_line(events: tuple[FootballMatchEvent, ...]) -> tuple[int, PlayLine] | None:
    """The newest drawable line and the index of the event that produced it."""
    for index in range(len(events) - 1, -1, -1):
        line = play_line(events[index], events[index - 1] if index else None)
        if line is not None:
            if line == CLEAR_LINE:
                return None
            return index, line
    return None
