"""The shop's SHOP sign: scoreboard bulbs on a dark board, and the football that flies
across it now and then (plan step 22L).

The ball flies once when the shop appears, then every ``BALL_EVERY_MS``: a tight spiral in
a shallow arc, from the window's edge to behind the season box, so it is never cut off on
the turf. Bulbs flash as it passes and fade back behind it. Between flights the sign is
still.
"""

from __future__ import annotations

import math
from functools import lru_cache

import pygame

from src.ui import pixel
from src.ui.football_ui_kit import mix
from src.ui.motion import MotionClock, next_frame, share
from src.ui.pixel_font import glyph_rows
from src.ui.style import (
    BALL_ARC,
    BALL_EVERY_MS,
    BALL_FLIGHT_MS,
    BALL_GLOW,
    BALL_LEATHER,
    BALL_LENGTH,
    BALL_LIGHT,
    BALL_LOW,
    BALL_SHADE,
    BALL_SPIN_MS,
    BALL_WIDTH,
    MATCH_INK,
    MATCH_PANEL_DEEP,
    MATCH_TEXT,
    MOTION_FRAME_MS,
    RADIUS_12,
    SIGN_BULB_HOT,
    SIGN_BULB_OFF,
    SIGN_BULB_ON,
    SIGN_BULB_WARM,
)

SIGN_RECT = pygame.Rect(20, 12, 164, 58)
_BULB = 6  # from one bulb's center to the next
_REACH = BALL_LENGTH + 2 * pixel.DOT  # half the ball with its outline
# The ball's center on its way, from the sign's left edge: hidden past the window's edge,
# then behind the season box (its left edge is 180 from the sign's).
_FROM = -SIGN_RECT.left - _REACH
_TO = 180 + _REACH
# Everything a flight changes: the sign and the turf beside it, down to the week's line.
BALL_AREA = pygame.Rect(0, SIGN_RECT.top - 4, 200, SIGN_RECT.height + 10)
SPIN_STEPS = 12
_TILT_STEP = 4  # degrees between two of the ball's pictures


@lru_cache(maxsize=1)
def _bulbs() -> tuple[tuple[int, int, bool], ...]:
    """Every bulb's center on the sign, and whether it is lit."""
    return tuple(
        (13 + (index * 6 + column) * _BULB, 11 + row * _BULB, dot == "#")
        for index, letter in enumerate("SHOP")
        for row, dots in enumerate(glyph_rows(letter))
        for column, dot in enumerate(dots)
        if 11 + row * _BULB <= SIGN_RECT.height - 5
    )


def _draw_bulb(surface: pygame.Surface, center: tuple[int, int], lit: bool, color) -> None:
    pygame.draw.circle(surface, color, center, 3 if lit else 2)


@lru_cache(maxsize=1)
def still_sign() -> pygame.Surface:
    """SHOP in scoreboard bulbs on its dark board (shared: never draw onto it)."""
    board = pygame.Surface((SIGN_RECT.width, SIGN_RECT.height + 4), pygame.SRCALPHA)
    face = pygame.Rect((0, 0), SIGN_RECT.size)
    pixel.rect(board, MATCH_INK, face.move(0, 4), border_radius=RADIUS_12)
    pixel.rect(board, MATCH_PANEL_DEEP, face, border_radius=RADIUS_12)
    for x, y, lit in _bulbs():
        _draw_bulb(board, (x, y), lit, SIGN_BULB_ON if lit else SIGN_BULB_OFF)
    return board


@lru_cache(maxsize=256)
def spiral_ball(spin: int, tilt: int) -> pygame.Surface:
    """The ball at ``spin`` (of ``SPIN_STEPS`` in a turn of its laces) with its nose
    ``tilt`` steps down (shared: never draw onto it)."""
    dot = pixel.DOT
    dots = math.ceil((BALL_LENGTH + dot) / dot)
    picture = pygame.Surface(((2 * dots + 1) * dot,) * 2, pygame.SRCALPHA)
    angle = math.radians(tilt * _TILT_STEP)
    turn = spin / SPIN_STEPS * 2 * math.pi
    cosine, sine = math.cos(angle), math.sin(angle)
    laces, laces_show = math.sin(turn) * 0.62 * BALL_WIDTH, math.cos(turn) > -0.2

    def color(along: float, across: float):
        """The dot this far along and across the ball; None outside its outline."""
        def inside(length: float, width: float) -> bool:
            return abs(along) <= length and abs(across) <= width * (1 - (along / length) ** 2)

        if not inside(BALL_LENGTH, BALL_WIDTH):
            return MATCH_INK if inside(BALL_LENGTH + 1.1 * dot, BALL_WIDTH + 1.1 * dot) else None
        if abs(abs(along) - BALL_LENGTH * 0.62) < dot * 0.55:
            return MATCH_TEXT  # the two stripes
        if laces_show and abs(along) < BALL_LENGTH * 0.36:
            off = abs(across - laces)
            if off < dot * 0.55 or (off < dot * 1.6 and round(along / dot) % 2 == 0):
                return MATCH_TEXT
        if across < -0.35 * BALL_WIDTH:
            return BALL_LIGHT
        return BALL_SHADE if across > 0.4 * BALL_WIDTH else BALL_LEATHER

    for column in range(-dots, dots + 1):
        for row in range(-dots, dots + 1):
            x, y = column * dot, row * dot
            ink = color(x * cosine + y * sine, y * cosine - x * sine)
            if ink is not None:
                picture.fill(ink, ((column + dots) * dot, (row + dots) * dot, dot, dot))
    return picture


def ball_center(elapsed: float) -> tuple[float, float]:
    """The ball's center on the sign, ``elapsed`` ms into its flight."""
    way = elapsed / BALL_FLIGHT_MS
    return _FROM + way * (_TO - _FROM), BALL_LOW - BALL_ARC * math.sin(share(way, 0, 1) * math.pi)


# A flight's length: until the last bulb's glow is gone.
FLIGHT_MS = math.ceil((max(x for x, _y, _lit in _bulbs()) + BALL_GLOW - _FROM) / (_TO - _FROM) * BALL_FLIGHT_MS)


class BallFlight:
    """When the ball flies, on the shop's clock."""

    def __init__(self, clock: MotionClock) -> None:
        self.clock = clock
        self._start: int | None = None

    def rest(self) -> None:
        """No ball yet: the first one flies on the next frame that asks for it."""
        self._start = None

    def elapsed(self) -> int | None:
        """How far into a flight it is, or None between flights; asks for the next frame."""
        now = self.clock()
        if self._start is None or now < self._start:
            self._start = now
        since = (now - self._start) % BALL_EVERY_MS
        flying = since < FLIGHT_MS
        after = next_frame(since) if flying else BALL_EVERY_MS + MOTION_FRAME_MS
        self.clock.wake_at(now - since + after, BALL_AREA)
        return since if flying else None


def draw_sign(surface: pygame.Surface, elapsed: int | None = None) -> None:
    """The sign; ``elapsed`` ms into a flight, with its bulbs' glow and the ball."""
    surface.blit(still_sign(), SIGN_RECT.topleft)
    if elapsed is None:
        return
    left, top = SIGN_RECT.topleft
    x, y = ball_center(elapsed)
    for bulb_x, bulb_y, lit in _bulbs():
        behind = x - bulb_x
        if -4 < behind < BALL_GLOW:
            glow = min(1.0, 1 - behind / BALL_GLOW)
            color = (mix(pygame.Color(SIGN_BULB_ON), pygame.Color(SIGN_BULB_HOT), glow) if lit
                     else mix(pygame.Color(SIGN_BULB_OFF), pygame.Color(SIGN_BULB_WARM), glow * 0.8))
            _draw_bulb(surface, (left + bulb_x, top + bulb_y), lit, color)
    if elapsed < BALL_FLIGHT_MS:
        before, after = ball_center(elapsed - 20), ball_center(elapsed + 20)
        slope = math.degrees(math.atan2(after[1] - before[1], after[0] - before[0]))
        ball = spiral_ball(elapsed * SPIN_STEPS // BALL_SPIN_MS % SPIN_STEPS, round(slope / _TILT_STEP))
        surface.blit(ball, ball.get_rect(center=(left + round(x), top + round(y))))


__all__ = ["BALL_AREA", "FLIGHT_MS", "SIGN_RECT", "BallFlight", "ball_center", "draw_sign", "spiral_ball",
           "still_sign"]
