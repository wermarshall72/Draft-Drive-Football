"""A team's color as the screens draw it, and the uniforms the user's players wear.

A profile color can be anything from black to yellow. ``team_colors`` derives three
shades that always work on the gray boxes: ``dark`` to fill a scoreboard team box
(white text reads on it), ``base`` for its outline and for bars, and ``light`` for text.
Frames, buttons, popups, and menus never use them (plan step 22J).

``use_team_color`` sets the user's uniform; the desktop calls it whenever it applies a
profile's theme, so every player the user owns wears the current team colors, whatever
colors were saved with them.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pygame

from src.ui.pixel_font import luminance
from src.ui.style import WHITE, YELLOW

# Relative luminance each shade is held inside. PANEL is about 0.04, white 0.95.
FRAME_LUMINANCE = (0.012, 0.07)
BASE_LUMINANCE = (0.15, 0.60)
LIGHT_LUMINANCE = (0.40, 0.75)


@dataclass(frozen=True)
class TeamColors:
    dark: pygame.Color
    base: pygame.Color
    light: pygame.Color


def _blend(first, second, amount: float) -> pygame.Color:
    return pygame.Color(*(round(a + (b - a) * amount) for a, b in zip(first[:3], second[:3])))


def at_luminance(color, low: float, high: float) -> pygame.Color:
    """``color`` darkened toward black or lifted toward white until its relative
    luminance is inside ``low``-``high``. A dark color brightens at its own hue
    first, so navy turns blue rather than grey."""
    color = pygame.Color(*color[:3])
    value = luminance(color)
    if low <= value <= high:
        return color
    if value > high:
        near, far, goal = color, pygame.Color(0, 0, 0), high
    else:
        peak = max(color[:3])
        bright = pygame.Color(*(round(c * 255 / peak) for c in color[:3])) if peak else color
        near, far = (color, bright) if luminance(bright) >= low else (bright, pygame.Color(WHITE))
        goal = low
    start, end = 0.0, 1.0
    for _ in range(12):
        middle = (start + end) / 2
        reached = luminance(_blend(near, far, middle))
        if (reached > goal) if value > high else (reached < goal):
            start = middle
        else:
            end = middle
    return _blend(near, far, end)


@lru_cache(maxsize=64)
def _derive(rgb: tuple[int, int, int]) -> TeamColors:
    base = at_luminance(rgb, *BASE_LUMINANCE)
    light = at_luminance(rgb, *LIGHT_LUMINANCE)
    if sum(abs(a - b) for a, b in zip(light[:3], YELLOW[:3])) < 150:
        light = _blend(light, WHITE, 0.6)  # a gold team's text is not the yellow of titles
    return TeamColors(at_luminance(rgb, *FRAME_LUMINANCE), base, light)


def team_colors(color) -> TeamColors:
    return _derive(tuple(pygame.Color(color))[:3])


# -- the user's own team -----------------------------------------------------------

# The jersey's luminance range on a portrait's gray backdrop, and how far apart its two
# colors must be (a contrast ratio) for the numbers, stripes, and pants to show.
UNIFORM_LUMINANCE = (0.022, 0.80)
UNIFORM_CONTRAST = 2.2

_uniform: tuple[tuple[int, int, int], tuple[int, int, int]] | None = None


def _contrast(first, second) -> float:
    low, high = sorted((luminance(pygame.Color(*first)), luminance(pygame.Color(*second))))
    return (high + 0.05) / (low + 0.05)


@lru_cache(maxsize=64)
def uniform_colors(primary: tuple[int, int, int], secondary: tuple[int, int, int],
                   ) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    """The two jersey colors for a team: its own, a very dark primary lifted so the
    player's folds show, and a secondary too close to it pushed lighter or darker."""
    first = tuple(at_luminance(primary, *UNIFORM_LUMINANCE))[:3]
    second = tuple(at_luminance(secondary, *UNIFORM_LUMINANCE))[:3]
    if _contrast(first, second) < UNIFORM_CONTRAST:
        value = luminance(pygame.Color(*first)) + 0.05
        lighter = value * UNIFORM_CONTRAST - 0.05
        if lighter <= 0.9:
            second = tuple(at_luminance(second, lighter, 1.0))[:3]
        else:
            second = tuple(at_luminance(second, 0.0, value / UNIFORM_CONTRAST - 0.05))[:3]
    return first, second


def use_team_color(primary, secondary=None) -> None:
    """The profile's colors, worn by the user's players from now on (None: each player
    keeps the colors saved with them). The desktop calls it when it applies a theme."""
    global _uniform
    _uniform = None if primary is None or secondary is None else uniform_colors(
        tuple(pygame.Color(primary))[:3], tuple(pygame.Color(secondary))[:3])


def uniform() -> tuple[tuple[int, int, int], tuple[int, int, int]] | None:
    """The user's team's jersey colors, once a profile's theme is applied."""
    return _uniform
