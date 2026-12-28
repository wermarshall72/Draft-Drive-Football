"""Replay helpers: which events replay, period labels and banners, the 2:00 warning, field
snapshots, and the rival drive result box."""

from __future__ import annotations

from dataclasses import dataclass, replace

from src.engine.football import FootballMatchEvent, FootballMatchState
from src.engine.football_clock import is_two_minute_warning
from src.engine.football_enums import (
    FALLBACK_CALL,
    OVERTIME_TOSS_CHOICES,
    TOSS_CALLS,
    DefensiveSchemeAction,
    FootballAutomaticAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCoinTossAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballTeamSide,
    FootballTurnoverType,
    OffensivePlayAction,
)
from src.ui.football_match_events import _clock_end_label, offense_side, period_end_label
from src.ui.football_match_lines import (
    CONVERSION_SPOT,
    HUMAN_SIDE,
    KICKOFF_SPOT,
    RIVAL_SIDE,
    SAFETY_POINTS,
    PlayLine,
    kicking_side,
    PlayLineKind,
    opponent,
    play_kind,
    play_line,
)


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
    if isinstance(action, DefensiveSchemeAction):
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


def is_quiet(event: FootballMatchEvent) -> bool:
    """Coin-toss events and defense calls: shown at once, never replayed."""
    return isinstance(event.action, (FootballCoinTossAction, DefensiveSchemeAction))


def is_real_play(event: FootballMatchEvent) -> bool:
    """Snaps and kicks; not scheme calls, Go For It, or bonus cards."""
    return isinstance(
        event.action, (OffensivePlayAction, FootballConversionAction, FootballAutomaticAction)
    ) or event.action in (FootballFourthDownAction.PUNT, FootballFourthDownAction.FIELD_GOAL)


def drive_play_number(events: tuple[FootballMatchEvent, ...], index: int) -> int | None:
    """Which play of the rival's drive ``events[index]`` is: its snaps, punts, and field
    goals, from the drive's start. None for anything else (a kickoff, a try, a defense
    call, the human's own plays), which gets no number."""
    if not 0 <= index < len(events) or not _rival_snap(events, index):
        return None
    overturned = overturned_sequences(events)
    return sum(
        _rival_snap(events, at) and events[at].sequence not in overturned
        for at in range(rival_drive_start(events, index), index + 1)
    )


def replay_label(events: tuple[FootballMatchEvent, ...], shown: int) -> str:
    """The box's label while a replay shows ``events[shown - 1]``. It never says how many
    plays are still to come: that would give the drive's length away."""
    number = drive_play_number(events, shown - 1)
    return f"REPLAYING · PLAY {number} · [S] SKIP" if number else "REPLAYING · [S] SKIP"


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
    return kicking_side(following, events[shown_events - 1])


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
        scheme = FALLBACK_CALL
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


KICKOFF_BUTTON = "KICKOFF"  # the human kicks off next
RETURN_BUTTON = "RETURN"  # the rival kicks off or punts to the human next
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


def _next_kick_button(events: tuple[FootballMatchEvent, ...], start: int) -> str:
    """KICKOFF or RETURN, by who kicks in the first kickoff from ``events[start]`` on."""
    for index in range(max(1, start), len(events)):
        if events[index].action is FootballAutomaticAction.KICKOFF:
            human_kicks = kicking_side(events[index], events[index - 1]) is HUMAN_SIDE
            return KICKOFF_BUTTON if human_kicks else RETURN_BUTTON
    return CONTINUE_BUTTON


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
                button = (_next_kick_button(events, last + 1) if events[last].period == 2
                          else CONTINUE_BUTTON)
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
            return ends(kickoff_after(index + 1), "SAFETY", "", RETURN_BUTTON)
        if isinstance(action, OffensivePlayAction):
            result = event.play_result
            assert result is not None
            if rival_scored:
                following = index + 1
                detail = ""
                if following < total and isinstance(events[following].action, FootballConversionAction):
                    detail = _conversion_detail(events[following])
                    following += 1
                return ends(kickoff_after(following), f"{rival} TOUCHDOWN", detail, RETURN_BUTTON)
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
            return ends(index, f"{rival} PUNT", "BLOCKED" if event.blocked else "",
                        TAKE_BALL_BUTTON if event.blocked else RETURN_BUTTON)
        elif action is FootballFourthDownAction.FIELD_GOAL:
            if rival_scored:
                return ends(kickoff_after(index + 1), f"{rival} FIELD GOAL", "", RETURN_BUTTON)
            return ends(index, f"{rival} MISSED FIELD GOAL",
                        "BLOCKED" if event.blocked else "", TAKE_BALL_BUTTON)
        clock = period_end_label(event, previous)
        if clock is not None:
            button = _next_kick_button(events, index + 1) if clock == "HALFTIME" else CONTINUE_BUTTON
            return ends(index + 1, clock, "", button)
    return None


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
        if line is None or not line.drawn:
            continue
        lines.append(line)
    return tuple(lines)
