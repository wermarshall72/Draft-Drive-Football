"""The player's team color as the retro kit draws it: frames, title strips, accents.

A profile color can be anything from black to yellow. ``team_colors`` derives three
shades that always work on the indigo panels: ``dark`` for frames and title strips
(cream text reads on it, and it is never bright enough to pass for the yellow of a
selected card), ``base`` for swatches and rails, and ``light`` for text.

``use_team_color`` sets the team whose frames the shared kit draws; the desktop calls
it whenever it applies a profile's theme.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pygame

from src.ui.pixel_font import luminance
from src.ui.style import WHITE, YELLOW

# Relative luminance each shade is held inside. PANEL is about 0.02, cream 0.86.
FRAME_LUMINANCE = (0.055, 0.08)
BASE_LUMINANCE = (0.12, 0.60)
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


_current = team_colors((140, 72, 236))


def use_team_color(color) -> None:
    """The team whose frames the shared kit draws from now on."""
    global _current
    _current = team_colors(color)


def team() -> TeamColors:
    """The current team's shades."""
    return _current
