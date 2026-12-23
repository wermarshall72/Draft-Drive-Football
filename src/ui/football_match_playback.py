"""Sequential replay of match events that arrive in one controller update."""

from __future__ import annotations

from dataclasses import dataclass

from src.engine.football import FootballMatchEvent, FootballMatchState
from src.ui.football_match_events import main_perk, shown_perks
from src.ui.football_match_replay import (
    is_quiet,
    is_real_play,
    pending_warning,
    rival_drive_end,
    rival_replay,
    RivalDriveEnd,
    two_minute_warnings,
)
from src.ui.style import BANNER_LANDED_MS, PLATE_FLIP_MS

EVENT_DURATION_MS = 1000  # how long a replayed play stays up ...
PERK_EVENT_DURATION_MS = 2000  # ... and one with a perk that did more than add power
LINE_DRAW_MS = 400
# When a play's result has opened: its plate, or a touchdown banner's last letter.
RESULT_SHOWN_MS = LINE_DRAW_MS + max(PLATE_FLIP_MS, BANNER_LANDED_MS)
SETTLED_MS = 10_000  # how old a play already seen (or skipped) is: nothing about it moves


def play_ms(event: FootballMatchEvent) -> int:
    """How long ``event`` lasts in a replay. A hidden perk adds nothing, or the time would
    give it away."""
    return PERK_EVENT_DURATION_MS if main_perk(shown_perks(event)) is not None else EVENT_DURATION_MS


@dataclass
class MatchPlayback:
    """Track which recorded events the screen has shown and when each began.

    One new event animates in place without blocking input. Two or more new
    events (an AI drive, a scoring sequence) replay one at a time for
    ``play_ms`` each (``step_ms`` for the one on screen), and input stays blocked until the final event
    has finished or the player skips.

    When the new events end a rival drive, the replay stops before the possession
    change (``drive.hold``) and the drive result box opens; ``release`` (its
    button) then plays the held events as one play animation. The box is
    presentation only: nothing here changes the match.

    A two-minute warning (plan step 14) pauses the replay right after the event
    that stopped the clock at 2:00 (``warning_open``); ``close_warning`` (its OK)
    continues. SKIP stops at the warning first, then at the result box. A new
    match key (a resumed run) shows the warning it was saved with
    (``pending_warning``); an uninterrupted run shows each one once.
    """

    match_key: tuple[int, str, str] | None = None
    shown: int = 0
    target: int = 0
    step_started: int = 0
    step_ms: int = EVENT_DURATION_MS  # how long the play on screen lasts
    replaying: bool = False
    origin: int = 0  # events already settled when the current replay began
    drive: RivalDriveEnd | None = None  # the rival drive these events end, if any
    released: bool = False  # the drive result box was closed
    rival: bool = False  # the current replay is (part of) a rival drive
    step_first: int | None = None  # first event animated by the current step, if several
    # Indices of 2:00 warning events still to show, in order (the first pauses).
    warnings: tuple[int, ...] = ()
    events: tuple = ()  # the match's, as of the last ``sync``

    def reset(self) -> None:
        self.match_key = None
        self.shown = 0
        self.target = 0
        self.step_started = 0
        self.step_ms = EVENT_DURATION_MS
        self.replaying = False
        self.origin = 0
        self.events = ()
        self.warnings = ()
        self._clear_drive()

    def _clear_drive(self) -> None:
        self.drive = None
        self.released = False
        self.rival = False
        self.step_first = None

    @staticmethod
    def _key(match: FootballMatchState) -> tuple[int, str, str]:
        return (match.random_seed, match.team_a.team_name, match.team_b.team_name)

    def sync(self, match: FootballMatchState, now: int, *, force_replay: bool = False) -> None:
        """Pick up new events and advance the replay clock to ``now``.

        ``force_replay`` replays even a single new event; the screen uses it for
        a match's final events so they show before the results screen.
        """
        self.events = match.match_events
        total = len(match.match_events)
        key = self._key(match)
        if key != self.match_key or total < self.target:
            # A new match (or a history that shrank) starts fully shown.
            self.match_key = key
            self.shown = self.target = total
            self.step_started = now - SETTLED_MS
            self.step_ms = EVENT_DURATION_MS
            self.replaying = False
            self._clear_drive()
            owed = pending_warning(match.match_events)
            self.warnings = (owed,) if owed is not None else ()
            return
        if total > self.target:
            pending_from = self.shown if self.replaying else self.target
            self.warnings += two_minute_warnings(match.match_events, self.target, total)
            self.target = total
            if not self.replaying:
                self._clear_drive()
                events = match.match_events
                self.drive = rival_drive_end(events, pending_from, match.team_b.team_name)
                self.rival = rival_replay(events, pending_from, total)
            quiet = not self.replaying and all(
                is_quiet(event) for event in match.match_events[pending_from:total]
            )
            if not quiet and (
                total - pending_from >= 2 or self.replaying or force_replay
                or self.drive is not None
            ):
                if not self.replaying:
                    self.origin = pending_from
                    self._start_step(min(pending_from + 1, self._stop()), now)
                    # A possession change that is the first new event opens the box at once.
                    self.replaying = self._stop() > pending_from
            else:
                self.shown = total
                self.step_started = now
                self.step_ms = EVENT_DURATION_MS  # it holds nothing up
        self._advance(now)

    def _start_step(self, shown: int, now: int) -> None:
        """Replay the event that makes ``shown`` of them, from ``now``."""
        self.shown = shown
        self.step_started = now
        # Nothing may be left to play (a drive that ended the match holds no possession change).
        self.step_ms = play_ms(self.events[shown - 1]) if 0 < shown <= len(self.events) else EVENT_DURATION_MS

    def _stop(self) -> int:
        """Where the current replay ends: a 2:00 warning, the held possession change,
        else the target."""
        stop = self.target
        if self.drive is not None and not self.released:
            stop = min(self.drive.hold, stop)
        if self.warnings:
            stop = min(self.warnings[0] + 1, stop)
        return stop

    @property
    def warning_reached(self) -> bool:
        """The first pending 2:00 warning's event is on screen (input stays blocked)."""
        return bool(self.warnings) and self.shown > self.warnings[0]

    def warning_open(self, now: int) -> bool:
        """The 2:00 WARNING popup shows: its event is shown, and its result stands open."""
        return (
            self.warning_reached and not self.replaying
            and now - self.step_started >= RESULT_SHOWN_MS
        )

    @property
    def warning_index(self) -> int | None:
        return self.warnings[0] if self.warnings else None

    def close_warning(self, now: int) -> None:
        """OK on the popup: forget this warning and continue any paused replay."""
        if not self.warning_reached:
            return
        self.warnings = self.warnings[1:]
        stop = self._stop()
        if self.shown < stop:
            self._start_step(self.shown + 1, now)
            self.replaying = True

    def _advance(self, now: int) -> None:
        if not self.replaying:
            return
        while now - self.step_started >= self.step_ms:
            if self.shown >= self._stop():
                self.replaying = False
                self.step_first = None
                return
            self._start_step(self.shown + 1, self.step_started + self.step_ms)

    def blocking(self) -> bool:
        return self.replaying or self.box_open or self.warning_reached

    @property
    def box_open(self) -> bool:
        """The drive result box is up: the replay reached the held possession change."""
        return (
            self.drive is not None and not self.released and not self.replaying
            and not self.warning_reached
        )

    @property
    def rival_drive_replay(self) -> bool:
        """A rival drive is replaying (SKIP jumps to the end of the drive)."""
        return self.replaying and self.rival and not self.released

    @property
    def chart_visible(self) -> bool:
        # Never behind a 2:00 warning inside the drive: it would show how the drive goes on.
        return self.drive is not None and (
            self.released or not self.replaying and not self.warning_reached
        )

    def chart_range(self) -> tuple[int, int]:
        """Events drawn as the drive chart: the drive, then any released events shown."""
        assert self.drive is not None
        end = self.shown if self.released else self.drive.hold
        return self.drive.start, max(end, self.drive.hold)

    def skip(self) -> None:
        """Jump to the end of the replay; its line appears fully drawn.

        A rival drive stops at its result box, never past it.
        """
        self.shown = max(self.shown, self._stop())
        self.step_started -= SETTLED_MS
        self.replaying = False
        self.step_first = None

    def release(self, now: int, events: tuple) -> None:
        """Close the result box and play the held possession change.

        A single held snap or kick (with any scheme call after it) animates as one
        play; more than one replays as usual.
        """
        if not self.box_open:
            return
        assert self.drive is not None
        self.released = True
        hold = self.drive.hold
        plays = sum(1 for index in range(hold, self.target) if is_real_play(events[index]))
        self.origin = hold
        self.events = events
        self._start_step(hold + 1, now)
        if plays <= 1:
            self.shown = self.target
            self.step_first = hold
            self.replaying = plays == 1
        else:
            self.step_first = None
            self.replaying = True

    def finish(self) -> None:
        """Show everything at once, with no result box (leaving the match, resuming).

        A 2:00 warning not yet closed stays owed: it shows on return.
        """
        self.skip()
        self.shown = self.target
        self.warnings = self.warnings[:1]
        self._clear_drive()

    def current_step_start(self) -> int:
        """The first event the current animation step covers."""
        return self.step_first if self.step_first is not None else self.shown - 1

    def line_progress(self, now: int) -> float:
        return max(0.0, min(1.0, (now - self.step_started) / LINE_DRAW_MS))

    @property
    def replay_position(self) -> tuple[int, int]:
        """(current play number, plays in this replay), both 1-based."""
        return self.shown - self.origin, self.target - self.origin

    def debug_show(self, index: int, started: int) -> None:
        """Freeze on event ``index`` (0-based) as if mid-replay; used by tools."""
        self.shown = index + 1
        self.origin = index
        self.step_started = started
        self.replaying = True
