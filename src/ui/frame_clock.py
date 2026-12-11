"""The desktop's frame clock: when the run loop has to draw another frame.

The loop (``DesktopApplication.run``) draws after any input or when the last
frame asked for another one, plus one "settle" frame (a draw may itself fix focus
or buttons, which only the next one shows). Any later frame would draw the same
pixels, so it is skipped (no draw, no present).
Drawing code reads the time with ``now`` and asks for frames:

* ``keep_drawing()``: something moves, so draw the next frame too (a replay, a
  flash, the coin spin, a count-up);
* ``wake_at(ms)`` / ``wake_in(ms)``: one change at a known time (a tooltip's
  hover delay, a ribbon that disappears, a caret blink, the next strip callout);
* ``ticks()``: read the time and keep drawing, the simple choice for code that
  animates whenever it reads the clock.

Anything that changes what a screen shows without input must ask here, or the
screen keeps its old picture. Tests and tools that inject their own clocks are
unaffected; only the run loop reads the requests (``begin_frame`` / ``due``).
"""

from __future__ import annotations

import pygame

_continuous = False
_wake: int | None = None


def now() -> int:
    """The time in ms, without asking for another frame."""
    return pygame.time.get_ticks()


def ticks() -> int:
    """The time in ms; the next frame is drawn too."""
    keep_drawing()
    return now()


def keep_drawing() -> None:
    global _continuous
    _continuous = True


def wake_at(ms: int) -> None:
    """Draw again no later than ``ms`` (pygame ticks)."""
    global _wake
    _wake = ms if _wake is None else min(_wake, ms)


def wake_in(ms: int) -> None:
    wake_at(now() + max(0, ms))


def begin_frame() -> None:
    """The loop starts drawing a frame: forget the last frame's requests."""
    global _continuous, _wake
    _continuous = False
    _wake = None


def due(at: int) -> bool:
    """Whether the last drawn frame asked for a frame by ``at``."""
    return _continuous or (_wake is not None and at >= _wake)
