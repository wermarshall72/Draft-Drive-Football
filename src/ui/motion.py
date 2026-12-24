"""Small movements shared by the screens (plan step 22L): a clock that stops under popups,
the flip of a screen's title, the lift and ripple of a row of cards, and the wave of a
gold card title.

Everything here is a fixed pattern of the time: no random numbers, and only pictures move
(click areas, focus, and hover boxes never do). Each movement asks ``frame_clock`` for
its next frame, only over the area it changes, and sleeps until the next one. Times and
sizes are in ``style.py``. The shop's ball and opening are ``football_shop_sign.py`` and
``football_shop_opening.py``.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Hashable

import pygame

from src.ui import frame_clock
from src.ui.style import (
    CARD_LIFT_MS,
    MOTION_FRAME_MS,
    RIPPLE_ACROSS,
    RIPPLE_CARD_MS,
    RIPPLE_DOWN,
    RIPPLE_EVERY_MS,
    RIPPLE_FIRST_MS,
    TITLE_FLIP_MS,
    TITLE_LETTER_MS,
    TITLE_WAVE_EVERY_MS,
    TITLE_WAVE_HEIGHT,
    TITLE_WAVE_LETTER_MS,
    TITLE_WAVE_STEP_MS,
)


def share(value: float, start: float, end: float) -> float:
    """How far ``value`` is from ``start`` to ``end``, from 0 to 1."""
    return min(1.0, max(0.0, (value - start) / (end - start)))


def ease(amount: float) -> float:
    """``amount`` (0 to 1) starting and stopping softly."""
    return amount * amount * (3 - 2 * amount)


def next_frame(since: int) -> int:
    """The next frame of a movement that began ``since`` ms ago, on its own even grid, so
    the loop's rounding never slows it down."""
    return (since // MOTION_FRAME_MS + 1) * MOTION_FRAME_MS


def blit_flipped(surface: pygame.Surface, image: pygame.Surface, topleft: tuple[int, int],
                 scale: float) -> None:
    """``image`` part way through a scoreboard flip: squashed onto its middle line."""
    width, height = image.get_size()
    if scale < 1:
        tall = max(2, round(height * scale))
        image = pygame.transform.scale(image, (width, tall))
        topleft = topleft[0], topleft[1] + (height - tall) // 2
    surface.blit(image, topleft)


class MotionClock:
    """The time movement follows. It stands still while anything holds it (an open popup, a
    screen that isn't showing) and goes on from there afterwards."""

    def __init__(self, clock: Callable[[], int] = frame_clock.now) -> None:
        self._clock = clock
        self._holds: set[str] = set()
        self._held_at = 0  # the time it shows while held
        self._lost = 0  # how long it has stood still
        self._floor: int | None = None  # the time it shows until a wait is over

    def __call__(self) -> int:
        if self._holds:
            return self._held_at
        now = self._clock() - self._lost
        if self._floor is not None:
            if now < self._floor:
                return self._floor
            self._floor = None
        return now

    @property
    def held(self) -> bool:
        return bool(self._holds)

    def hold(self, reason: str, on: bool) -> None:
        """Stand still for ``reason``, or stop doing so."""
        if on:
            if not self._holds:
                self._held_at = self()
            self._holds.add(reason)
        elif reason in self._holds:
            self._holds.discard(reason)
            if not self._holds:
                self._lost = self._clock() - self._held_at

    def wait(self, ms: int) -> None:
        """Stand still for the next ``ms`` (the curtain between two screens)."""
        self._floor = self()
        self._lost += ms

    def wake_at(self, at: int, area: pygame.Rect) -> None:
        """Ask for a frame of ``area`` at this clock's ``at``; none while it stands still or
        nobody can see it."""
        if not self._holds and frame_clock.visible():
            frame_clock.wake_at(frame_clock.now() + max(0, math.ceil(at - self())), settle=False, area=area)


class TitleFlip:
    """A screen's title flips in once per visit, letter by letter."""

    def __init__(self, clock: MotionClock) -> None:
        self.clock = clock
        self._visit: Hashable = None
        self._start: int | None = None

    def visit(self, key: Hashable) -> None:
        """The screen being drawn: another one than last time starts its title's flip."""
        if key != self._visit:
            self._visit = key
            self._start = None

    def restart(self) -> None:
        """The screen opens (again): its title flips in on the next frame."""
        self._visit = self._start = None

    def scales(self, first: int, count: int, letters: int) -> list[float] | None:
        """The heights (0 to 1) of ``count`` letters from the ``first`` of ``letters``; None
        once they have all landed."""
        now = self.clock()
        if self._start is None or now < self._start:
            self._start = now
        elapsed = now - self._start
        if elapsed >= TITLE_FLIP_MS:
            return None
        step = (TITLE_FLIP_MS - TITLE_LETTER_MS) / max(1, letters - 1)
        return [math.sin(share(elapsed, index * step, index * step + TITLE_LETTER_MS) * math.pi / 2)
                for index in range(first, first + count)]

    def ask(self, area: pygame.Rect) -> None:
        """Another frame at once: the flip is short."""
        self.clock.wake_at(self.clock(), area.inflate(4, 4))


# What a card may draw outside its place, besides its rise: the yellow frame and focus ring
# around it, the arrow or ribbon above it, and its shadow below.
_CARD_SIDE, _CARD_ABOVE, _CARD_BELOW = 10, 24, 12


class CardMotion:
    """How far up each card of a row is drawn: the selected one is raised, easing up and
    down, and a wave runs across the rest now and then.

    Each frame: ``begin``, ``add`` every card (the top left one first), ``rise`` for the
    ones drawn, then ``end``, which asks for the next frame."""

    def __init__(self, clock: MotionClock, height: int, raised: int) -> None:
        self.clock = clock
        self.height = height  # the wave's
        self.raised = raised  # the selected card's
        self.rises: dict[Hashable, int] = {}  # this frame's
        self._now = 0
        self._start: int | None = None  # when the cards came to rest
        self._cards: dict[Hashable, tuple[pygame.Rect, float]] = {}  # place, its delay
        self._lifts: dict[Hashable, tuple[float, float, int]] = {}  # from, to, since

    def rest(self) -> None:
        """New cards: the first wave comes ``RIPPLE_FIRST_MS`` from the next frame."""
        self._start = None
        self._lifts = {}

    def begin(self, *, waves: bool = True) -> None:
        """Start a frame. Without ``waves`` the cards lie still (they still lift)."""
        self._now = self.clock()
        if not waves:
            self._start = None
        elif self._start is None or self._start > self._now:
            self._start = self._now
        self._cards = {}
        self.rises = {}

    def add(self, key: Hashable, place: pygame.Rect) -> None:
        """A card, where it sits unraised."""
        first = next(iter(self._cards.values()))[0] if self._cards else place
        delay = (place.left - first.left) * RIPPLE_ACROSS + (place.top - first.top) * RIPPLE_DOWN
        self._cards[key] = pygame.Rect(place), max(0.0, delay)

    def rise(self, key: Hashable, lifted: bool) -> int:
        """How far up to draw an added card; ``lifted`` when it is the selected one."""
        target = 1.0 if lifted else 0.0
        known = self._lifts.get(key)
        if known is None or known[2] > self._now:
            self._lifts[key] = target, target, self._now - CARD_LIFT_MS  # already there
        elif known[1] != target:
            self._lifts[key] = self._lift(key), target, self._now
        lift = self._lift(key)
        self.rises[key] = round(self._wave(key, self._now) * (1 - lift) + self.raised * lift)
        return self.rises[key]

    def row(self, places: list[pygame.Rect], active: int | None) -> None:
        """A whole frame for a row of pick cards, keyed by their index."""
        self.begin()
        for index, place in enumerate(places):
            self.add(index, place)
        for index in range(len(places)):
            self.rise(index, index == active)
        self.end()

    def shift(self, key: Hashable, lifted: bool) -> int:
        """How far this frame's picture is below where the card rests now."""
        rest = self.raised if lifted else 0
        return rest - self.rises.get(key, rest)

    def end(self) -> None:
        """Ask for the next frame, over the cards that move by then."""
        self._lifts = {key: lift for key, lift in self._lifts.items() if key in self._cards}
        lifting = [key for key, (_from, _to, since) in self._lifts.items()
                   if self._now - since < CARD_LIFT_MS]
        if lifting:
            self.clock.wake_at(self._now, self._area(lifting))
        if self._start is None:
            return
        waiting = [delay for key, (_place, delay) in self._cards.items() if self._lift(key) < 1]
        if not waiting:
            return
        first = self._start + RIPPLE_FIRST_MS
        begun = first + max(0, (self._now - first) // RIPPLE_EVERY_MS) * RIPPLE_EVERY_MS  # the latest wave
        at = begun + next_frame(max(0, self._now - begun))
        if not self._moving(at):  # sleep until this wave, or the next, reaches a card
            at = begun + next_frame(int(min(waiting)))
            if at <= self._now:
                at += RIPPLE_EVERY_MS
        self.clock.wake_at(at, self._area(self._moving(at)))

    def moving_area(self, at: int) -> pygame.Rect | None:
        """Where the cards added this frame are off their places now or at ``at``, so that
        another movement's frame redraws them whole too."""
        lifting = [key for key, (_from, _to, since) in self._lifts.items()
                   if key in self._cards and self._now - since < CARD_LIFT_MS]
        moving = list(dict.fromkeys((*self._moving(at), *lifting)))
        return self._area(moving) if moving else None

    def _lift(self, key: Hashable) -> float:
        begin, target, since = self._lifts.get(key, (0.0, 0.0, 0))
        return begin + (target - begin) * ease(share(self._now - since, 0, CARD_LIFT_MS))

    def _wave(self, key: Hashable, at: int) -> float:
        if self._start is None or key not in self._cards:
            return 0.0
        since = at - self._start - RIPPLE_FIRST_MS
        if since < 0:
            return 0.0
        turn = since % RIPPLE_EVERY_MS - self._cards[key][1]
        return self.height * math.sin(turn / RIPPLE_CARD_MS * math.pi) if 0 < turn < RIPPLE_CARD_MS else 0.0

    def _moving(self, at: int) -> list[Hashable]:
        """The cards a wave has off their place now or at ``at``."""
        return [key for key in self._cards
                if self._lift(key) < 1 and (self._wave(key, self._now) or self._wave(key, at))]

    def _area(self, keys: list[Hashable]) -> pygame.Rect:
        places = [self._cards[key][0] for key in keys]
        area = places[0].unionall(places[1:])
        above = self.raised + _CARD_ABOVE
        return pygame.Rect(area.left - _CARD_SIDE, area.top - above, area.width + 2 * _CARD_SIDE,
                           area.height + above + _CARD_BELOW)


class TitleWaves:
    """The letters of gold card titles rise and fall one after another: when the human's
    turn begins, when a title turns gold, and then every ``TITLE_WAVE_EVERY_MS``.

    Each frame: ``begin``, ``lifts`` and then ``place`` for every gold card that can be
    played, then ``end``, which asks for the next frame over the titles only."""

    def __init__(self, clock: MotionClock) -> None:
        self.clock = clock
        self._now = 0
        self._turn: Hashable = None
        self._starts: dict[Hashable, int] = {}  # when each title turned gold
        self._letters: dict[Hashable, int] = {}  # this frame's gold titles ...
        self._places: dict[Hashable, pygame.Rect] = {}  # ... and where they are

    def begin(self, turn: Hashable) -> None:
        """Start a frame. ``turn`` names the choice the human is making (None: none)."""
        self._now = self.clock()
        if turn != self._turn or any(start > self._now for start in self._starts.values()):
            self._turn = turn
            self._starts = {}
        self._letters, self._places = {}, {}

    def lifts(self, key: Hashable, letters: int) -> tuple[int, ...]:
        """How far up each letter of a gold title is; empty while it lies still."""
        if self._turn is None:
            return ()
        since = self._now - self._starts.setdefault(key, self._now)
        self._letters[key] = letters
        turn = since % TITLE_WAVE_EVERY_MS
        if turn >= self._length(letters):
            return ()
        return tuple(
            round(TITLE_WAVE_HEIGHT * math.sin(math.pi * share(
                turn - index * TITLE_WAVE_STEP_MS, 0, TITLE_WAVE_LETTER_MS)))
            for index in range(letters))

    def place(self, key: Hashable, title: pygame.Rect) -> None:
        """Where ``key``'s title was drawn: all that its wave changes."""
        if key in self._letters:
            self._places[key] = title.inflate(2, 2)

    def end(self, cards: CardMotion | None = None) -> None:
        """Forget the titles that are no longer gold and ask for each one's next frame, with
        any of ``cards`` on the move by then."""
        self._starts = {key: start for key, start in self._starts.items() if key in self._letters}
        for key, place in self._places.items():
            since = self._now - self._starts[key]
            begun = self._starts[key] + since // TITLE_WAVE_EVERY_MS * TITLE_WAVE_EVERY_MS
            at = begun + next_frame(self._now - begun)
            # The last frame of a wave lays the letters down; then it sleeps until the next.
            if self._now - begun >= self._length(self._letters[key]):
                at = begun + TITLE_WAVE_EVERY_MS
            moving = cards.moving_area(at) if cards is not None else None
            self.clock.wake_at(at, place if moving is None else place.union(moving))

    @staticmethod
    def _length(letters: int) -> int:
        return (letters - 1) * TITLE_WAVE_STEP_MS + TITLE_WAVE_LETTER_MS


__all__ = ["CardMotion", "MotionClock", "TitleFlip", "TitleWaves", "blit_flipped", "ease", "next_frame", "share"]
