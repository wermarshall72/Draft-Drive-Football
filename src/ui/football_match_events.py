"""Read-only interpretation of match events for the match screen.

Everything here is pure: it turns recorded ``FootballMatchEvent`` snapshots into
field play lines, outcome-strip text, and display snapshots. Field positions in
this module are *absolute*: 0 is Team A's goal line (left end zone) and 100 is
Team B's goal line (right end zone).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import Enum

from src.engine.football import (
    OFFENSIVE_PLAY_FAMILIES,
    DefensiveSchemeAction,
    FootballAutomaticAction,
    FootballBonusCardAction,
    FootballCardFamily,
    FootballCoinTossAction,
    RUN_FAMILIES,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballAwaitedAction,
    FootballMatchEvent,
    FootballMatchState,
    FootballMatchStatus,
    FootballPerkDecision,
    FootballPlayerPerkKind,
    FootballTeamSide,
    FootballTurnoverType,
    OVERTIME_TOSS_CHOICES,
    TOSS_CALLS,
    OffensivePlayAction,
)
from src.engine.football_fatigue import bonus_card_owners, is_tired, team_energy
from src.engine.football_perk_context import scheme_keyed_defense
from src.engine.football_simulator import (
    BONUS_CARD_CLOCK_SECONDS,
    NOTHING_TO_DISCARD,
    SCHEME_KEYED_COACH_EFFECT_PREFIXES,
    adjusted_offensive_play_clock_seconds,
    full_clock_seconds,
    is_two_minute_warning,
)
from src.ui.football_player_perks import POSITION_SHORT, activation_callout, activation_log_text
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    ENERGY_BONUS_ACTIONS,
    bonus_offense_bars,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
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


class OutcomeEmphasis(Enum):
    NORMAL = "normal"
    SCORE = "score"
    TURNOVER = "turnover"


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


@dataclass(frozen=True)
class Outcome:
    headline: str
    detail: str
    kind: PlayLineKind
    emphasis: OutcomeEmphasis = OutcomeEmphasis.NORMAL
    callouts: tuple[str, ...] = ()  # player perks that fired, e.g. "PYLON REACH · Boundary Route · TD"
    # One short reason the snap went as it did (docs/strategy-proposal.md §3), or "".
    why: str = ""
    # The end of ``detail`` the strip keeps readable when it must shorten the rest:
    # the clock reason and the period end (" · CLOCK RAN OUT · HALFTIME"), or "".
    tail: str = ""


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


def team_name(side: FootballTeamSide | None, team_a: str, team_b: str) -> str:
    return team_a if side is FootballTeamSide.TEAM_A else team_b


def whole_yards(yards: float) -> int:
    """Yards as a whole number for the match screen: half up for gains, half away
    from zero for losses (6.5 -> 7, -0.5 -> -1), never banker's rounding."""
    magnitude = math.floor(abs(yards) + 0.5)
    return magnitude if yards >= 0 else -magnitude


def format_yards(yards: float, *, to_go: float | None = None, reached: bool = False) -> str:
    """'+7 YARDS', '+1 YARD', or 'NO GAIN', always a whole number.

    With ``to_go`` (the distance the snap needed), a gain short of the line rounds
    toward zero (9.6 on 3rd & 10 is '+9 YARDS') and a gain that reaches it
    (``yards >= to_go`` or ``reached``, a first down) never shows less than the
    distance rounded up (0.3 on 4th & inches is '+1 YARD').
    """
    value = whole_yards(yards)
    if to_go is not None and yards > 0:
        if reached or yards >= to_go:
            value = max(value, math.ceil(to_go - 1e-9))
        else:
            value = math.floor(yards)
    if value == 0:
        return "NO GAIN"
    unit = "YARD" if abs(value) == 1 else "YARDS"
    return f"{value:+d} {unit}"


def offense_side(
    event: FootballMatchEvent, previous: FootballMatchEvent | None
) -> FootballTeamSide:
    """The team that snapped the ball for an offensive-play event."""
    if previous is not None:
        return previous.possession
    result = event.play_result
    if result is not None and result.points_scored and not result.turnover and event.scoring_team:
        # A touchdown keeps the scorer on offense for the conversion; a safety does not.
        if result.points_scored == SAFETY_POINTS:
            return opponent(event.scoring_team)
        return event.scoring_team
    if result is not None and result.possession_changed:
        return opponent(event.possession)
    return event.possession


def _play_name(action: OffensivePlayAction) -> str:
    return OFFENSIVE_PLAY_CATALOG[action.value].name.upper()


def outcome(
    event: FootballMatchEvent,
    previous: FootballMatchEvent | None,
    team_a: str,
    team_b: str,
    why: str = "",
    clock: str = "",
    owner: FootballTeamSide | None = None,
) -> Outcome:
    """Outcome-strip headline, detail, perk callouts, and WHY line for one event.

    ``clock`` is ``clock_note``'s short reason, joined after the detail and before
    any period end ("· HALFTIME"). ``owner`` is a bonus card's team, its copy's
    owner (``bonus_owner``); without it the event's possession is used, which is
    the wrong team when the card ran out the half.
    """
    base = _base_outcome(event, previous, team_a, team_b, owner)
    if why:
        base = replace(base, why=why)
    ended = _clock_end_label(event, previous)
    # Why the snap or kick took less time than its card ("5 S · INCOMPLETE"), then
    # the period end: the half (or regulation) ran out on this snap, so a turnover
    # followed by the second-half kickoff reads as halftime, not a wrong spot.
    tail = " · ".join(part for part in (clock, ended) if part)
    if tail:
        base = replace(
            base, detail=f"{base.detail} · {tail}" if base.detail else tail,
            tail=tail if base.detail else "",
        )
    callouts = perk_callouts(event)
    return replace(base, callouts=callouts) if callouts else base


def bonus_owner(match: FootballMatchState, index: int) -> FootballTeamSide | None:
    """The team that played the bonus card at ``match_events[index]`` (its copy's
    owner, ``bonus_card_owners``), or None for any other event or an unknown copy."""
    events = match.match_events
    if not 0 <= index < len(events) or not isinstance(events[index].action, FootballBonusCardAction):
        return None
    return bonus_card_owners(match).get(events[index].card_copy_id)


# (id of the events tuple, index) -> (that tuple, text); keeping the tuple stops id reuse.
_WHY_CACHE: dict[tuple[int, int], tuple[tuple, str]] = {}


def why_line(match: FootballMatchState, index: int) -> str:
    events = match.match_events
    key = (id(events), index)
    cached = _WHY_CACHE.get(key)
    if cached is not None and cached[0] is events:
        return cached[1]
    text = _why_line(match, index)
    if len(_WHY_CACHE) > 2000:
        _WHY_CACHE.clear()
    _WHY_CACHE[key] = (events, text)
    return text


def _why_line(match: FootballMatchState, index: int) -> str:
    """One short reason for an offensive snap, or "" (docs/strategy-proposal.md §3).

    The game never judges matchups for you, and whether the rival's call stopped
    your play stays secret, so your snaps get no reason. On the rival's snaps you
    know your own call, so a stop is named first ("RAN INTO YOUR CALL"); else a
    rival contributor who was TIRED at the snap ("THEIR RB TIRED"). Two-point
    tries get no reason.
    """
    events = match.match_events
    if not 0 <= index < len(events):
        return ""
    event = events[index]
    result = event.play_result
    if (
        not isinstance(event.action, OffensivePlayAction)
        or result is None
        or result.conversion_attempt
    ):
        return ""
    previous = events[index - 1] if index else None
    if offense_side(event, previous) is not RIVAL_SIDE:
        return ""
    kinds = {activation.kind for activation in event.perk_activations}
    stopped = (
        result.defensive_scheme is not None
        and result.offensive_play in DEFENSIVE_SCHEME_CATALOG[result.defensive_scheme.value].counters
        and FootballPlayerPerkKind.SILENT_COUNT not in kinds
    ) or FootballPlayerPerkKind.FILM_STUDY in kinds
    if stopped:
        return "RAN INTO YOUR CALL"
    # A tired rival ball carrier or receiver (their offense only: a defender's
    # energy would reveal their past calls). Energy as it was at the snap.
    energy = team_energy(replace(match, match_events=events[:index]), RIVAL_SIDE)
    contributors = OFFENSIVE_PLAY_CATALOG[result.offensive_play.value].contributors
    position = min(contributors, key=lambda item: (energy[item], contributors.index(item)))
    if is_tired(energy[position]):
        return f"THEIR {POSITION_SHORT[position]} TIRED"
    return ""


# -- why a snap took little time, and the two-minute warning (plan step 14) ------

CLOCK_STOPPED_NOTE = "CLOCK STOPPED AT 2:00"
CLOCK_RAN_OUT_NOTE = "CLOCK RAN OUT"


def _bonus_seconds(event: FootballMatchEvent) -> str:
    """'10s' for a bonus card, or the seconds it really took when the clock cut it
    short; '' in overtime (no clock)."""
    if event.period >= 3 and not event.clock_seconds_used:
        return ""
    used = event.clock_seconds_used
    return f"{used}s" if 0 < used < BONUS_CARD_CLOCK_SECONDS else f"{BONUS_CARD_CLOCK_SECONDS}s"


def _bonus_tail(bars: str, event: FootballMatchEvent) -> str:
    """' · +1 STA · 10s' after a bonus line's effect (no seconds in overtime)."""
    tail = f"{bars}{_bonus_seconds(event)}".rstrip(" ·")
    return f" · {tail}" if tail else ""


def clock_note(match: FootballMatchState, index: int) -> str:
    """A short reason when a snap, kick, or bonus card used less clock than usual.

    "CLOCK STOPPED AT 2:00" (the two-minute warning cut it short), "CLOCK RAN
    OUT" (the period ended mid-play), "5 S · INCOMPLETE", or "8 S · HURRY-UP"
    (Hurry-Up Captain); else "". Both teams' snaps; none of these depend on (or
    reveal) a defense call. Two-point tries are untimed and get none.
    """
    events = match.match_events
    if not 0 <= index < len(events):
        return ""
    event = events[index]
    previous = events[index - 1] if index else None
    if (previous.period if previous is not None else event.period) >= 3:
        return ""  # overtime has no clock
    used = event.clock_seconds_used
    action = event.action
    if isinstance(action, FootballBonusCardAction):
        full = 0 if action is FootballBonusCardAction.CHALLENGE else BONUS_CARD_CLOCK_SECONDS
    else:
        full = full_clock_seconds(match, event) or 0
    if not full:
        return ""
    if used < full:
        if is_two_minute_warning(event):
            return CLOCK_STOPPED_NOTE
        if event.game_clock_seconds == 0 or _clock_end_label(event, previous) is not None:
            return CLOCK_RAN_OUT_NOTE
        return ""
    result = event.play_result
    if not isinstance(action, OffensivePlayAction) or result is None:
        return ""
    side = offense_side(event, previous)
    upgrades = match.team_a_coach_upgrades if side is HUMAN_SIDE else match.team_b_coach_upgrades
    card = adjusted_offensive_play_clock_seconds(
        OFFENSIVE_PLAY_CATALOG[result.offensive_play.value].clock_seconds, upgrades,
    )
    if used >= card:
        return ""
    if result.incomplete:
        return f"{used} S · INCOMPLETE"
    if any(a.kind is FootballPlayerPerkKind.HURRY_UP_CAPTAIN for a in result.perk_activations):
        return f"{used} S · HURRY-UP"
    return ""


def two_minute_warnings(
    events: tuple[FootballMatchEvent, ...], start: int, end: int
) -> tuple[int, ...]:
    """Indices in ``events[start:end]`` of actions that stopped the clock at 2:00."""
    return tuple(
        index for index in range(max(start, 0), min(end, len(events)))
        if is_two_minute_warning(events[index])
    )


def warning_subline(event: FootballMatchEvent) -> str:
    """'2:00 LEFT IN THE 1ST HALF' for the popup."""
    return f"2:00 LEFT IN THE {'1ST' if event.period == 1 else '2ND'} HALF"


def human_decided(events: tuple[FootballMatchEvent, ...], index: int) -> bool:
    """True when ``events[index]`` records a choice the human made."""
    event = events[index]
    action = event.action
    if isinstance(action, FootballCoinTossAction):
        # The human calls every toss; a choice is the toss winner's.
        return action in TOSS_CALLS or event.toss_winner is HUMAN_SIDE
    if isinstance(action, (DefensiveSchemeAction, FootballPerkDecision)):
        return opponent(event.possession) is HUMAN_SIDE
    if isinstance(action, (
        OffensivePlayAction, FootballBonusCardAction, FootballFourthDownAction,
        FootballConversionAction,
    )):
        previous = events[index - 1] if index else None
        return offense_side(event, previous) is HUMAN_SIDE
    return False


def pending_warning(events: tuple[FootballMatchEvent, ...]) -> int | None:
    """The 2:00 warning a resumed run still owes the human, or None.

    Saves happen after each human decision, so a warning with no human choice
    recorded after it was still open (or not yet shown) when the run was saved.
    """
    for index in range(len(events) - 1, -1, -1):
        if is_two_minute_warning(events[index]):
            return index
        if human_decided(events, index):
            return None
    return None


def shown_activations(event: FootballMatchEvent) -> tuple:
    """The event's perk activations the human may see.

    Perks whose firing depends on the rival's secret defense call (its own
    defensive perks keyed to its call, and the human's Silent Count or Screen
    Wall's standing effect against it) still work but are never shown. Hot Route
    stays: its callout names no call.
    """
    return tuple(
        activation for activation in event.perk_activations
        if activation.kind is FootballPlayerPerkKind.HOT_ROUTE
        or scheme_keyed_defense(activation) is not RIVAL_SIDE
    )


def shown_perk_effects(
    event: FootballMatchEvent, previous: FootballMatchEvent | None
) -> tuple[str, ...]:
    """Coach-perk effect lines, without those that reveal a stop by the rival's defense."""
    if not event.perk_effects:
        return ()
    defense = opponent(offense_side(event, previous))
    if defense is not RIVAL_SIDE:
        return tuple(event.perk_effects)
    return tuple(
        effect for effect in event.perk_effects
        if not effect.startswith(SCHEME_KEYED_COACH_EFFECT_PREFIXES)
    )


def perk_callouts(event: FootballMatchEvent) -> tuple[str, ...]:
    """Triggered perks first, then standing effects that applied (both teams)."""
    ordered = sorted(shown_activations(event), key=lambda activation: activation.applied)
    return tuple(activation_callout(activation) for activation in ordered)


def perk_log_text(event: FootballMatchEvent) -> str:
    """'Perks: Pylon Reach (td), Last Line (stopped at the 1)' or ''."""
    shown = shown_activations(event)
    if not shown:
        return ""
    return "Perks: " + ", ".join(activation_log_text(activation) for activation in shown)


def _base_outcome(
    event: FootballMatchEvent,
    previous: FootballMatchEvent | None,
    team_a: str,
    team_b: str,
    owner: FootballTeamSide | None = None,
) -> Outcome:
    action = event.action
    if isinstance(action, FootballCoinTossAction):
        return toss_outcome(event, team_a, team_b)
    if isinstance(action, FootballPerkDecision):
        defense_side = opponent(event.possession)
        defense = team_name(defense_side, team_a, team_b).upper()
        if defense_side is RIVAL_SIDE:
            # The rival's call stays secret: say only whether it changed.
            if action is FootballPerkDecision.GREEN_DOG_SWAP:
                return Outcome("GREEN DOG · DEFENSE CHANGED",
                               f"{defense} CHANGED THEIR DEFENSE", PlayLineKind.OTHER)
            return Outcome("GREEN DOG · DEFENSE KEPT",
                           f"{defense} KEPT THEIR DEFENSE", PlayLineKind.OTHER)
        if action is FootballPerkDecision.GREEN_DOG_SWAP and event.card_id in DEFENSIVE_SCHEME_CATALOG:
            scheme = DEFENSIVE_SCHEME_CATALOG[event.card_id]
            return Outcome(
                f"GREEN DOG · {scheme.name.upper()}",
                f"{defense} · NOW STOPS {scheme.family.label.upper()}",
                PlayLineKind.OTHER,
            )
        return Outcome("GREEN DOG · SCHEME KEPT", f"{defense} · NO SWAP", PlayLineKind.OTHER)
    if isinstance(action, OffensivePlayAction):
        return _offensive_outcome(event, previous, team_a, team_b)
    if isinstance(action, DefensiveSchemeAction):
        scheme = DEFENSIVE_SCHEME_CATALOG[action.value]
        defense_side = opponent(event.possession)
        defense = team_name(defense_side, team_a, team_b)
        if defense_side is RIVAL_SIDE:
            return Outcome(
                f"{defense.upper()} SET THEIR DEFENSE",
                "THEIR SCHEME IS HIDDEN",
                PlayLineKind.OTHER,
            )
        return Outcome(
            f"DEFENSE SET · {scheme.name.upper()}",
            f"{defense.upper()} · STOPS {scheme.family.label.upper()}",
            PlayLineKind.OTHER,
        )
    if isinstance(action, FootballBonusCardAction):
        bonus = BONUS_CARD_CATALOG[action.value]
        if action is FootballBonusCardAction.CHALLENGE:
            # Challenge is human-only.
            return Outcome(
                "CHALLENGE · PLAY OVERTURNED",
                f"{team_a.upper()} · BALL RESTORED TO THE PREVIOUS SPOT · {bars_gained_text(action)}",
                PlayLineKind.OTHER,
                OutcomeEmphasis.TURNOVER,
            )
        # The team that played it is its copy's owner: a card that runs out the
        # half is recorded after the half switched, so the possession may not be.
        side = owner if owner is not None else event.possession
        player = team_name(side, team_a, team_b).upper()
        # The human's lines add their team's nominal stamina; a rival's never
        # mention it (a rival's energy is never shown).
        bars = f"{bars_gained_text(action)} · " if side is not RIVAL_SIDE else ""
        if action in DISCARD_ACTIONS:
            # Only that a defense call was discarded, never which one.
            victim = team_name(opponent(side), team_a, team_b).upper()
            drew = {
                FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD: "+1 PLAY · ",
                FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD: "+1 SCHEME · ",
            }.get(action, "")
            if NOTHING_TO_DISCARD in (event.description or ""):
                return Outcome(bonus.name.upper(),
                               f"{drew}{victim} HAD NO DEFENSE CALL TO DISCARD{_bonus_tail(bars, event)}",
                               PlayLineKind.OTHER)
            return Outcome(bonus.name.upper(), f"{drew}{victim} DISCARDED A DEFENSE CALL{_bonus_tail(bars, event)}",
                           PlayLineKind.OTHER)
        if action in ENERGY_BONUS_ACTIONS and bars:
            return Outcome(bonus.name.upper(), f"{player}{_bonus_tail(bars, event)}", PlayLineKind.OTHER)
        return Outcome(
            bonus.name.upper(),
            # The team that played it: the human, or a rival that bought it.
            f"{player} · {bonus_effect(action)}{_bonus_tail(bars, event)}",
            PlayLineKind.OTHER,
        )
    kicking = previous.possession if previous is not None else event.possession
    kicking_name = team_name(kicking, team_a, team_b).upper()
    if action is FootballFourthDownAction.GO_FOR_IT:
        return Outcome("GOING FOR IT", f"{kicking_name} · 4TH DOWN", PlayLineKind.OTHER)
    early = early_kick_tag(event)
    if action is FootballFourthDownAction.PUNT:
        punt = f"PUNT ON {early}" if early else "PUNT"
        if event.blocked:
            return _blocked_outcome(event, punt, kicking_name, team_a, team_b)
        gross = whole_yards(event.gross_yards or 0.0)
        returned = whole_yards(event.return_yards or 0.0)
        description = (event.description or "").lower()
        if "touchback" in description:
            detail = "TOUCHBACK"
        elif returned:
            detail = f"RETURNED {returned}"
        else:
            detail = "NO RETURN"
        return Outcome(f"{punt} · {gross} YARDS", f"{detail} · {kicking_name}", PlayLineKind.OTHER)
    if action is FootballFourthDownAction.FIELD_GOAL:
        if event.blocked:
            kick = f"FIELD GOAL ON {early}" if early else "FIELD GOAL"
            return _blocked_outcome(event, kick, kicking_name, team_a, team_b)
        distance = whole_yards(event.field_goal_distance or 0.0)
        on_down = f" · ON {early}" if early else ""
        if event.points_scored:
            return Outcome(
                f"FIELD GOAL GOOD · {distance} YDS",
                f"+3{on_down} · {kicking_name}",
                PlayLineKind.OTHER,
                OutcomeEmphasis.SCORE,
            )
        return Outcome(
            f"FIELD GOAL MISSED · {distance} YDS",
            f"NO GOOD{on_down} · {kicking_name}",
            PlayLineKind.OTHER,
        )
    if action is FootballAutomaticAction.KICKOFF:
        receiving = team_name(event.possession, team_a, team_b).upper()
        kicker = team_name(opponent(event.possession), team_a, team_b).upper()
        if event.points_scored:
            return Outcome(
                "KICKOFF RETURN TOUCHDOWN!", f"+6 · {receiving}",
                PlayLineKind.OTHER, OutcomeEmphasis.SCORE,
            )
        returned = whole_yards(event.return_yards or 0.0)
        if not returned:
            return Outcome("KICKOFF · TOUCHBACK", f"{kicker} KICKS · {receiving} BALL", PlayLineKind.OTHER)
        return Outcome(
            f"KICKOFF · RETURNED {returned}",
            f"{kicker} KICKS · {receiving} BALL",
            PlayLineKind.OTHER,
        )
    if isinstance(action, FootballConversionAction):
        return _conversion_outcome(event, kicking, team_a, team_b)
    return Outcome(action.value.replace("_", " ").upper(), "", PlayLineKind.OTHER)


def toss_outcome(event: FootballMatchEvent, team_a: str, team_b: str) -> Outcome:
    """Strip and Play Log wording for a coin-toss call or the winner's choice."""
    action = event.action
    winner_side = event.toss_winner
    winner = team_name(winner_side, team_a, team_b).upper()
    other = team_name(opponent(winner_side), team_a, team_b).upper()
    if action in TOSS_CALLS:
        called = "HEADS" if action is FootballCoinTossAction.CALL_HEADS else "TAILS"
        coin = (event.toss_result or "").upper()
        return Outcome(
            f"COIN TOSS · {coin}",
            f"{team_a.upper()} CALLED {called} · {winner} WON THE TOSS",
            PlayLineKind.OTHER,
        )
    if action is FootballCoinTossAction.RECEIVE:
        return Outcome(f"{winner} WILL RECEIVE",
                       f"{other} RECEIVES TO START THE 2ND HALF", PlayLineKind.OTHER)
    if action is FootballCoinTossAction.KICK:
        return Outcome(f"{winner} WILL KICK OFF",
                       f"{winner} RECEIVES TO START THE 2ND HALF", PlayLineKind.OTHER)
    first = winner if action is FootballCoinTossAction.OFFENSE_FIRST else other
    side = "OFFENSE" if action is FootballCoinTossAction.OFFENSE_FIRST else "DEFENSE"
    return Outcome(f"{winner} TAKES {side} FIRST",
                   f"OVERTIME · ROUND 1 · {first} BALL AT THE 25", PlayLineKind.OTHER)


def early_kick_tag(event: FootballMatchEvent) -> str | None:
    """'2ND DOWN' for a punt or field goal kicked early from the KICK menu."""
    if event.kick_down is None:
        return None
    suffix = {1: "ST", 2: "ND", 3: "RD"}[event.kick_down]
    return f"{event.kick_down}{suffix} DOWN"


def _blocked_outcome(
    event: FootballMatchEvent, kick: str, kicking_name: str, team_a: str, team_b: str
) -> Outcome:
    if event.points_scored:
        scorer = team_name(event.scoring_team, team_a, team_b).upper()
        return Outcome(
            "BLOCKED KICK · RETURNED FOR TD!", f"+6 · {scorer}",
            PlayLineKind.OTHER, OutcomeEmphasis.SCORE,
        )
    return Outcome(
        "BLOCKED KICK", f"{kick} · {kicking_name} · TURNOVER", PlayLineKind.OTHER,
        OutcomeEmphasis.TURNOVER,
    )


def _offensive_outcome(
    event: FootballMatchEvent,
    previous: FootballMatchEvent | None,
    team_a: str,
    team_b: str,
) -> Outcome:
    result = event.play_result
    assert result is not None
    side = offense_side(event, previous)
    kind = play_kind(result.offensive_play)
    offense = team_name(side, team_a, team_b).upper()
    detail = f"{_play_name(result.offensive_play)} · {offense}"
    defense = opponent(side)
    if result.turnover:
        if result.turnover_type is not None:
            interception = result.turnover_type is FootballTurnoverType.INTERCEPTION
        else:
            interception = kind is PlayLineKind.PASS
        name = "INTERCEPTION" if interception else "FUMBLE"
        if event.points_scored == SAFETY_POINTS:
            return Outcome(f"{name} · SAFETY", detail, kind, OutcomeEmphasis.TURNOVER)
        if event.points_scored and event.scoring_team is defense:
            return Outcome(f"{name} · RETURNED FOR TD!", detail, kind, OutcomeEmphasis.TURNOVER)
        line = play_line(event, previous) if previous is not None else None
        returned = 0
        if line is not None and len(line.segments) and line.turnover_at is not None:
            last = line.segments[-1]
            if last.kind is PlayLineKind.OTHER and last.start == line.turnover_at:
                returned = whole_yards(abs(last.end - last.start))
        headline = f"{name} · RETURNED {returned}" if returned else name
        return Outcome(headline, detail, kind, OutcomeEmphasis.TURNOVER)
    if event.points_scored and event.scoring_team is side:
        headline = "BREAKAWAY TOUCHDOWN!" if result.breakaway else "TOUCHDOWN!"
        # A touchdown reached the goal line: at least the distance it needed.
        to_go = previous.yards_to_go if previous is not None else None
        scored = format_yards(result.yards_gained, to_go=to_go, reached=True)
        return Outcome(headline, f"{detail} · {scored}", kind, OutcomeEmphasis.SCORE)
    if event.points_scored:
        return Outcome("SAFETY", f"{detail} · {format_yards(result.yards_gained)}", kind, OutcomeEmphasis.TURNOVER)
    if result.incomplete:
        if result.turnover_on_downs:
            return Outcome("INCOMPLETE · TURNOVER ON DOWNS", detail, kind, OutcomeEmphasis.TURNOVER)
        return Outcome("INCOMPLETE", detail, kind)
    first_down = (
        previous is not None
        and event.possession is side
        and event.down == 1
        and event.period == previous.period
    )
    # A gain short of the line rounds toward zero (9.6 on 3rd & 10 is +9); one that
    # reaches it never shows less than the distance.
    to_go = previous.yards_to_go if previous is not None else None
    yards = format_yards(result.yards_gained, to_go=to_go, reached=first_down)
    if result.breakaway:
        yards = f"BREAKAWAY! {yards}"
    if result.turnover_on_downs:
        return Outcome(f"{yards} · TURNOVER ON DOWNS", detail, kind, OutcomeEmphasis.TURNOVER)
    return Outcome(f"{yards} · FIRST DOWN" if first_down else yards, detail, kind)


def _conversion_outcome(
    event: FootballMatchEvent, side: FootballTeamSide, team_a: str, team_b: str
) -> Outcome:
    name = team_name(side, team_a, team_b).upper()
    description = (event.description or "").lower()
    if event.action is FootballConversionAction.EXTRA_POINT:
        if event.points_scored and event.scoring_team is side:
            return Outcome("EXTRA POINT GOOD", f"+1 · {name}", PlayLineKind.OTHER, OutcomeEmphasis.SCORE)
        if event.points_scored:
            scorer = team_name(event.scoring_team, team_a, team_b).upper()
            return Outcome("BLOCKED XP · RETURNED FOR 2", f"+2 · {scorer}", PlayLineKind.OTHER, OutcomeEmphasis.TURNOVER)
        if event.blocked:
            return Outcome("EXTRA POINT BLOCKED", name, PlayLineKind.OTHER, OutcomeEmphasis.TURNOVER)
        return Outcome("EXTRA POINT MISSED", name, PlayLineKind.OTHER)
    play = (
        OffensivePlayAction(event.card_id)
        if event.card_id in OFFENSIVE_PLAY_CATALOG
        else OffensivePlayAction.RB_RUN
    )
    kind = play_kind(play)
    detail = f"{_play_name(play)} · {name}"
    if event.points_scored and event.scoring_team is side:
        return Outcome("2-PT GOOD", f"+2 · {detail}", kind, OutcomeEmphasis.SCORE)
    if event.points_scored:
        scorer = team_name(event.scoring_team, team_a, team_b).upper()
        return Outcome("2-PT RETURNED FOR 2", f"+2 · {scorer}", kind, OutcomeEmphasis.TURNOVER)
    if "incomplete" in description:
        return Outcome("2-PT FAILED · INCOMPLETE", detail, kind)
    if "intercepted" in description or "fumbled" in description:
        return Outcome("2-PT FAILED · TURNOVER", detail, kind, OutcomeEmphasis.TURNOVER)
    # A failed try fell short of the goal line: its gain rounds toward zero.
    gained = event.gross_yards or 0.0
    return Outcome("2-PT FAILED", f"{detail} · {format_yards(gained, to_go=math.inf)}", kind)


DISCARD_ACTIONS = frozenset((
    FootballBonusCardAction.OPPONENT_DISCARD,
    FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
    FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
))


def bonus_effect(action: FootballBonusCardAction) -> str:
    return {
        FootballBonusCardAction.OFFENSIVE_DRAW: "+1 EXTRA PLAY",
        FootballBonusCardAction.DEFENSIVE_DRAW: "+1 EXTRA SCHEME",
        FootballBonusCardAction.OPPONENT_DISCARD: "RIVAL -1 CALL TILL HALF",
        FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD: "+1 PLAY · RIVAL -1 CALL TILL HALF",
        FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD: "+1 SCHEME · RIVAL -1 CALL TILL HALF",
        FootballBonusCardAction.CHALLENGE: "UNDO YOUR LAST PLAY",
        # No bars: a rival's energy is never shown.
        FootballBonusCardAction.BREATHER: "CATCHING THEIR BREATH",
        FootballBonusCardAction.WATER_BREAK: "CATCHING THEIR BREATH",
        FootballBonusCardAction.SECOND_WIND: "CATCHING THEIR BREATH",
    }[action]


def bars_gained_text(action: FootballBonusCardAction) -> str:
    """The nominal stamina (bars) a bonus card gives the team that played it
    ('+1 STA', '+3 STA'), even when some were capped. Only for the human's own
    lines and the card box."""
    return f"+{bonus_offense_bars(action)} STA"


def is_quiet(event: FootballMatchEvent) -> bool:
    """Coin-toss events and defense calls: shown at once, never replayed."""
    return isinstance(event.action, (FootballCoinTossAction, DefensiveSchemeAction))


def is_real_play(event: FootballMatchEvent) -> bool:
    """Snaps and kicks; not scheme calls, Go For It, or bonus cards."""
    return isinstance(
        event.action, (OffensivePlayAction, FootballConversionAction, FootballAutomaticAction)
    ) or event.action in (FootballFourthDownAction.PUNT, FootballFourthDownAction.FIELD_GOAL)


def replay_label(
    events: tuple[FootballMatchEvent, ...], origin: int, shown: int, target: int
) -> str:
    """Strip label for a replay of ``events[origin:target]`` showing ``shown`` events."""
    plays = [index for index in range(origin, target) if is_real_play(events[index])]
    current = shown - 1
    if current in plays:
        return f"REPLAYING · PLAY {plays.index(current) + 1} OF {len(plays)} · [S] SKIP"
    if plays:
        noun = "PLAY" if len(plays) == 1 else "PLAYS"
        return f"REPLAYING · {len(plays)} {noun} · [S] SKIP"
    return "REPLAYING · [S] SKIP"


def period_label(period: int) -> str:
    """'1ST HALF', '2ND HALF', then each overtime round: 'OT1', 'OT2', ..."""
    if period == 1:
        return "1ST HALF"
    if period == 2:
        return "2ND HALF"
    return f"OT{period - 2}"


def log_period_label(period: int) -> str:
    """The Play Log's section header: the half, or 'OVERTIME · ROUND 2'."""
    return period_label(period) if period <= 2 else f"OVERTIME · ROUND {period - 2}"


def round_banner(round_number: int, first_offense: FootballTeamSide) -> str:
    """'OVERTIME · ROUND 2 · YOU'RE ON OFFENSE FIRST'."""
    side = "OFFENSE" if first_offense is HUMAN_SIDE else "DEFENSE"
    return f"OVERTIME · ROUND {round_number} · YOU'RE ON {side} FIRST"


def period_banner(
    event: FootballMatchEvent, previous: FootballMatchEvent | None
) -> str | None:
    """A field banner for the moment a half, overtime, a round, or the match ends.

    Overtime opens with "OVERTIME" (its coin toss follows); round 1 is announced
    by the toss winner's choice and every later round when it starts, each
    naming whether the human is on offense or defense first.
    """
    if event.status.value == "completed":
        return "FINAL"
    if event.action in OVERTIME_TOSS_CHOICES:
        return round_banner(1, event.possession)
    if previous is None or event.period == previous.period:
        return None
    if event.period == 2:
        return "HALFTIME"
    if event.period == 3:
        return "OVERTIME"
    return round_banner(event.period - 2, event.possession)


def active_scheme(
    events: tuple[FootballMatchEvent, ...],
) -> DefensiveSchemeAction | None:
    """The scheme set for the drive in progress after ``events``."""
    scheme: DefensiveSchemeAction | None = None
    for index, event in enumerate(events):
        if isinstance(event.action, DefensiveSchemeAction):
            scheme = event.action
            continue
        if event.action is FootballPerkDecision.GREEN_DOG_SWAP and event.card_id:
            scheme = DefensiveSchemeAction(event.card_id)
            continue
        previous = events[index - 1] if index else None
        if event.defense_reset is not None:
            # Only a rival defense resets; the human never sees its call anyway.
            scheme = DefensiveSchemeAction(event.defense_reset[0])
        if (
            previous is not None
            and event.possession is not previous.possession
        ) or isinstance(
            event.action,
            (FootballConversionAction, FootballAutomaticAction),
        ) or event.action in (
            FootballFourthDownAction.PUNT,
            FootballFourthDownAction.FIELD_GOAL,
        ) or (previous is not None and event.period != previous.period and event.period >= 3):
            scheme = None
    return scheme


def kickoff_pending(match: FootballMatchState, shown_events: int) -> FootballTeamSide | None:
    """The kicking team when the event shown next is an automatic kickoff.

    After a PAT, 2-point try, field goal, or safety the simulator records a
    placeholder receiving-team state before the kickoff event; that placeholder
    is not a real drive and should not be displayed as one.
    """
    events = match.match_events
    if not 0 < shown_events < len(events):
        return None
    following = events[shown_events]
    if following.action is not FootballAutomaticAction.KICKOFF:
        return None
    return opponent(following.possession)


def snapshot_state(
    match: FootballMatchState, shown_events: int
) -> FootballMatchState:
    """``match`` as it looked right after its first ``shown_events`` events."""
    if shown_events >= len(match.match_events):
        return match
    if shown_events <= 0:
        raise ValueError("A display snapshot needs at least one recorded event.")
    events = match.match_events[:shown_events]
    event = events[-1]
    completed = event.status is FootballMatchStatus.COMPLETED
    awaiting_conversion = (
        not completed
        and event.down == 1
        and event.yards_to_go == 2.0
        and event.offense_field_position == CONVERSION_SPOT
    )
    scheme = None if completed else active_scheme(events)
    if awaiting_conversion and scheme is None:
        scheme = DefensiveSchemeAction.GOAL_LINE_FRONT
    kicking = None if awaiting_conversion else kickoff_pending(match, shown_events)
    possession, position = event.possession, event.offense_field_position
    down, yards_to_go = event.down, event.yards_to_go
    if kicking is not None:
        # Show the ball on the kicking team's tee instead of a drive that has not started.
        possession, position, down, yards_to_go, scheme = kicking, KICKOFF_SPOT, 1, 10.0, None
    return replace(
        match,
        team_a_score=event.team_a_score,
        team_b_score=event.team_b_score,
        possession=possession,
        offense_field_position=position,
        down=down,
        yards_to_go=yards_to_go,
        game_clock_seconds=event.game_clock_seconds,
        period=event.period,
        status=event.status,
        awaited_action=FootballAwaitedAction.CONVERSION if awaiting_conversion else None,
        conversion_team=event.possession if awaiting_conversion else None,
        current_drive_defensive_scheme=scheme,
        final_result=match.final_result if completed else None,
        match_events=events,
    )


def overturned_sequences(events: tuple[FootballMatchEvent, ...]) -> frozenset[int]:
    return frozenset(
        sequence for event in events for sequence in event.reverses_event_sequences
    )


# -- the end of a rival drive: drive chart and result box ---------------------------

KICKOFF_BUTTON = "KICKOFF"
TAKE_BALL_BUTTON = "TAKE THE BALL"
CONTINUE_BUTTON = "CONTINUE"


@dataclass(frozen=True)
class RivalDriveEnd:
    """Where a rival drive ends inside a run of recorded events, and how to announce it.

    ``start`` is the drive's first event (it may come from an earlier update, before
    a Green Dog decision). ``hold`` is the possession change: the event that hands
    the ball to the human, held back until the result box is closed. It equals
    ``end`` (no event held) when the drive ends without one (halftime, the end of the
    game, or a defensive touchdown). ``end`` is the number of events considered.
    """

    start: int
    hold: int
    end: int
    headline: str
    detail: str
    button: str


def _rival_snap(events: tuple[FootballMatchEvent, ...], index: int) -> bool:
    """True when ``events[index]`` is a snap or kick by the rival's offense."""
    if index <= 0:
        return False
    event = events[index]
    if events[index - 1].possession is not RIVAL_SIDE:
        return False
    return isinstance(event.action, OffensivePlayAction) or event.action in (
        FootballFourthDownAction.PUNT, FootballFourthDownAction.FIELD_GOAL,
    )


def rival_drive_start(events: tuple[FootballMatchEvent, ...], index: int) -> int:
    """The first event of the rival drive that ``events[index]`` belongs to."""
    start = index
    while start - 1 >= 1:
        candidate = events[start - 1]
        before = events[start - 2]
        if (
            before.possession is not RIVAL_SIDE
            or candidate.action is FootballAutomaticAction.KICKOFF
            or candidate.period != before.period
        ):
            break
        start -= 1
    return start


def period_end_label(
    event: FootballMatchEvent, previous: FootballMatchEvent | None
) -> str | None:
    """'HALFTIME', 'END OF REGULATION', 'END OF OT1' (a tied overtime round), or 'END OF GAME' when
    ``event`` (recorded after the period advanced) ends a period or the match."""
    if event.status is FootballMatchStatus.COMPLETED:
        if previous is not None and previous.status is FootballMatchStatus.COMPLETED:
            return None
        return "END OF GAME"
    if previous is None or event.period == previous.period:
        return None
    if event.period == 2:
        return "HALFTIME"
    return "END OF REGULATION" if previous.period == 2 else f"END OF OT{previous.period - 2}"


def _conversion_detail(event: FootballMatchEvent) -> str:
    kicked = event.action is FootballConversionAction.EXTRA_POINT
    name = "EXTRA POINT" if kicked else "2-PT TRY"
    if event.points_scored and event.scoring_team is RIVAL_SIDE:
        return f"{name} GOOD"
    returned = " · RETURNED FOR 2" if event.points_scored else ""
    if kicked:
        return f"EXTRA POINT {'BLOCKED' if event.blocked else 'MISSED'}{returned}"
    return f"2-PT TRY FAILED{returned}"


def rival_drive_end(
    events: tuple[FootballMatchEvent, ...], origin: int, rival_name: str
) -> RivalDriveEnd | None:
    """The rival drive that ends in ``events[origin:]``, or ``None``.

    Never reads or reveals the rival's defense call: only the rival's own offense.
    """
    rival = rival_name.upper()
    total = len(events)
    for index in range(max(origin, 1), total):
        if not _rival_snap(events, index):
            continue
        event, previous = events[index], events[index - 1]
        action = event.action
        human_scored = bool(event.points_scored) and event.scoring_team is HUMAN_SIDE
        rival_scored = bool(event.points_scored) and event.scoring_team is RIVAL_SIDE

        def ends(hold: int, headline: str, detail: str, button: str) -> RivalDriveEnd:
            hold = min(hold, total)
            # A drive ending on the snap (or conversion) that also ends a period:
            # keep the outcome, name the period end, and say what happens next
            # (the second-half kickoff, or overtime's untimed start).
            last = _last_drive_event(events, index, hold)
            ended = _clock_end_label(events[last], previous)
            if ended is not None and ended != headline:
                detail = f"{detail} · {ended}" if detail else ended
                button = KICKOFF_BUTTON if events[last].period == 2 else CONTINUE_BUTTON
            if (
                hold >= total or events[-1].status is FootballMatchStatus.COMPLETED
                or previous.period >= 3
            ):
                button = CONTINUE_BUTTON  # overtime has no kickoffs
            return RivalDriveEnd(
                rival_drive_start(events, index), hold, total, headline, detail, button
            )

        def kickoff_after(position: int) -> int:
            """The kickoff following a score, else the end of these events."""
            for later in range(position, total):
                if events[later].action is FootballAutomaticAction.KICKOFF:
                    return later
            return total

        if human_scored and event.points_scored != SAFETY_POINTS:
            return ends(index + 1, "DEFENSIVE TOUCHDOWN", "", CONTINUE_BUTTON)
        if human_scored:
            return ends(kickoff_after(index + 1), "SAFETY", "", KICKOFF_BUTTON)
        if isinstance(action, OffensivePlayAction):
            result = event.play_result
            assert result is not None
            if rival_scored:
                following = index + 1
                detail = ""
                if following < total and isinstance(events[following].action, FootballConversionAction):
                    detail = _conversion_detail(events[following])
                    following += 1
                return ends(kickoff_after(following), f"{rival} TOUCHDOWN", detail, KICKOFF_BUTTON)
            if result.turnover:
                if result.turnover_type is not None:
                    interception = result.turnover_type is FootballTurnoverType.INTERCEPTION
                else:
                    interception = play_kind(result.offensive_play) is PlayLineKind.PASS
                detail = "INTERCEPTION" if interception else "FUMBLE"
                return ends(index, f"{rival} TURNOVER", detail, TAKE_BALL_BUTTON)
            if result.turnover_on_downs:
                return ends(index, f"{rival} TURNOVER ON DOWNS", "", TAKE_BALL_BUTTON)
        elif action is FootballFourthDownAction.PUNT:
            return ends(index, f"{rival} PUNT", "BLOCKED" if event.blocked else "", TAKE_BALL_BUTTON)
        elif action is FootballFourthDownAction.FIELD_GOAL:
            if rival_scored:
                return ends(kickoff_after(index + 1), f"{rival} FIELD GOAL", "", KICKOFF_BUTTON)
            return ends(index, f"{rival} MISSED FIELD GOAL",
                        "BLOCKED" if event.blocked else "", TAKE_BALL_BUTTON)
        clock = period_end_label(event, previous)
        if clock is not None:
            button = KICKOFF_BUTTON if clock == "HALFTIME" else CONTINUE_BUTTON
            return ends(index + 1, clock, "", button)
    return None


def _clock_end_label(
    event: FootballMatchEvent, previous: FootballMatchEvent | None
) -> str | None:
    """``period_end_label`` for a period the clock ended (not an overtime walk-off score)."""
    if event.status is FootballMatchStatus.COMPLETED and event.game_clock_seconds > 0:
        return None
    return period_end_label(event, previous)


def _last_drive_event(events: tuple[FootballMatchEvent, ...], index: int, hold: int) -> int:
    """The snap at ``index``, or its touchdown conversion when that follows it."""
    following = index + 1
    if (
        following < len(events)
        and following < max(hold, index + 2)
        and isinstance(events[following].action, FootballConversionAction)
    ):
        return following
    return index


def rival_replay(events: tuple[FootballMatchEvent, ...], origin: int, target: int) -> bool:
    """True when ``events[origin:target]`` include a snap or kick by the rival's offense."""
    return any(_rival_snap(events, index) for index in range(max(origin, 1), target))


def drive_chart_lines(
    events: tuple[FootballMatchEvent, ...], start: int, end: int
) -> tuple[PlayLine, ...]:
    """One play line per drawable snap or kick in ``events[start:end]``, in order.

    Plays a Challenge overturned are left out.
    """
    overturned = overturned_sequences(events)
    lines: list[PlayLine] = []
    for index in range(max(start, 0), min(end, len(events))):
        event = events[index]
        if event.sequence in overturned:
            continue
        line = play_line(event, events[index - 1] if index else None)
        if line is None or line == CLEAR_LINE:
            continue
        lines.append(line)
    return tuple(lines)
