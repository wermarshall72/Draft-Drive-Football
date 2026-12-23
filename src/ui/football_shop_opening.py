"""The opening of a new week's shop, played once in the header (plan step 22L): the last
result blinks and its dot gets its color, the marker slides to the new week while the
week's name flips over, then the next opponent's helmet slides in and the name appears.

It only delays what the finished header shows. ``ShopOpening`` keeps the time;
``football_shop_header.py`` draws each ``OpeningStep``.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from src.ui.motion import MotionClock, ease, next_frame, share
from src.ui.style import (
    OPENING_BLINK_MS,
    OPENING_DOT_MS,
    OPENING_HELMET_MS,
    OPENING_MS,
    OPENING_NAME_MS,
    OPENING_SLIDE_MS,
)


@dataclass(frozen=True)
class OpeningStep:
    """What the header shows part way through the opening."""

    result: bool = True  # the last result's words (they blink)
    dot: bool = False  # the last stop's dot has its color
    slide: float = 0.0  # the marker, from the last stop (0) to this one (1), and the week's flip
    helmet: float = 0.0  # the helmet, from outside its box (0) to its place (1)
    name: float = 0.0  # the opponent's name, from hidden (0) to shown (1)


def opening_step(elapsed: int) -> OpeningStep:
    blinks = elapsed < OPENING_SLIDE_MS[0]
    return OpeningStep(
        result=elapsed <= 0 or not blinks or elapsed // OPENING_BLINK_MS % 2 == 1,
        dot=elapsed >= OPENING_DOT_MS,
        slide=ease(share(elapsed, *OPENING_SLIDE_MS)),
        helmet=ease(share(elapsed, *OPENING_HELMET_MS)),
        name=share(elapsed, *OPENING_NAME_MS),
    )


class ShopOpening:
    """Whether the opening is waiting (a popup comes first), playing, or over."""

    def __init__(self, clock: MotionClock) -> None:
        self.clock = clock
        self.pending = False  # it hasn't finished yet
        self._start: int | None = None

    @property
    def playing(self) -> bool:
        """It is on screen now, so a click or key finishes it."""
        return self._start is not None and not self.clock.held

    def begin(self) -> None:
        """A new week's shop opens: play from the next frame no popup covers."""
        self.pending, self._start = True, None

    def finish(self) -> None:
        self.pending, self._start = False, None

    def step(self, area: pygame.Rect) -> OpeningStep | None:
        """This frame's picture, or None once it is over; asks for the next frame of
        ``area``."""
        if not self.pending:
            return None
        now = self.clock()
        if self._start is None or now < self._start:
            if self.clock.held:
                return OpeningStep()
            self._start = now
        elapsed = now - self._start
        if elapsed >= OPENING_MS:
            self.finish()
            return None
        self.clock.wake_at(self._start + min(OPENING_MS, next_frame(elapsed)), area)
        return opening_step(elapsed)


__all__ = ["OpeningStep", "ShopOpening", "opening_step"]
