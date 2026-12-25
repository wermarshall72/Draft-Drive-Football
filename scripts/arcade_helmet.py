"""The one helmet every Transfer, rival defender, and player without a roster wears
(``process_perk_heads.py``): the safety's own, redrawn as clean shapes in the places it had on his
uniform (so all of them are in his cells), and put where a bare head would be. A Transfer's stripe
and star go on the shell."""

from __future__ import annotations

import math
from functools import lru_cache

import pygame

from arcade_heads import DOT, GRID, MARGIN, SIZE
from arcade_paint import OUTLINE, SCALE, Art, plain, split

SHELL = ((40.0, 24.6), (41.4, 20.4), (44.9, 17.2), (49.8, 16.0), (54.8, 17.0), (58.4, 20.2), (59.8, 24.4),
         (59.6, 26.6), (58.2, 31.2), (55.0, 33.4), (50.4, 33.0), (46.2, 32.2), (42.6, 30.2), (40.6, 27.4), (40.0, 24.6))
OPENING = ((45.6, 24.2), (59.9, 24.2), (59.8, 28.0), (58.4, 31.4), (55.0, 33.5), (50.4, 33.2), (47.0, 32.2), (45.4, 28.6))
FOOT = (54.0, 34.0)  # under the chin bar, in cells: goes where a bare head's chin is
CHIN = (585, 905)  # ... which is here on a head's picture
GROWTH = 1.15  # a helmet goes round a head

SILVER, SILVER_DARK = (232, 238, 246), (176, 188, 204)
GOLD, GOLD_DARK = (255, 204, 58), (214, 150, 30)
EDGE = (20, 15, 28)
TRIM, TRIM_LIGHT = (176, 131, 183), (222, 198, 226)
TIERS = {"plain": None, "rare": (SILVER, SILVER_DARK), "very_rare": (GOLD, GOLD_DARK)}
# The stripe's middle from the crown to the brim, and its width there, in cells.
STRIPE = ((49.4, 15.8, 2.2), (52.0, 16.9, 2.7), (54.1, 18.9, 3.1), (55.4, 21.4, 3.3), (55.8, 24.4, 3.3))
STAR = (45.4, 21.5, 3.4)  # its middle and size


def _on_art(column: float, row: float) -> tuple[float, float]:
    return column * SCALE, row * SCALE


def _curve(points, steps: int = 16):
    """A smooth line through ``points`` (Catmull-Rom)."""
    for index in range(len(points) - 1):
        a, b, c, d = (points[max(0, min(len(points) - 1, index + shift))] for shift in (-1, 0, 1, 2))
        for step in range(steps):
            t = step / steps
            yield tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3)
                        for p, q, r, s in zip(a, b, c, d))
    yield points[-1]


def _draw_gear(big: Art, at, shell, tier: str) -> None:
    """The stripe over the top, with a dark edge, and a Very Rare's star, cut to the shell."""
    bright, dark = TIERS[tier]
    size = big.base.get_size()
    gear, inside = pygame.Surface(size, pygame.SRCALPHA), pygame.Surface(size, pygame.SRCALPHA)
    line = list(_curve(STRIPE))
    sides = []
    for index, (x, y, wide) in enumerate(line):
        (x0, y0, _), (x1, y1, _) = line[max(0, index - 1)], line[min(len(line) - 1, index + 1)]
        long = math.hypot(x1 - x0, y1 - y0)
        sides.append((x, y, -(y1 - y0) / long * wide / 2, (x1 - x0) / long * wide / 2))
    for color, start, end in ((EDGE, -1.55, 1.55), (bright, -1, 1), (dark, 0.45, 1)):
        edges = [[at((x + dx * share, y + dy * share)) for x, y, dx, dy in sides] for share in (start, end)]
        pygame.draw.polygon(gear, color, edges[0] + edges[1][::-1])
    if tier == "very_rare":
        x, y, reach = STAR
        for color, grow in ((EDGE, 1.42), (dark, 1.0), (bright, 0.82)):
            corners = []
            for corner in range(10):
                angle, far = math.radians(36 * corner - 90), reach * grow * (0.47 if corner % 2 else 1)
                corners.append(at((x + far * math.cos(angle), y + far * math.sin(angle))))
            pygame.draw.polygon(gear, color, corners)
    pygame.draw.polygon(inside, (255, 255, 255), [at(point) for point in shell])
    gear.blit(inside, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    blank = gear.copy()
    blank.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
    big.blit(Art(gear, blank))


def _cloth(light: float):
    return (0.0, 0.0, 0.0, light, 0.0, 0.0)


def _skin(light: float):
    return (0.0, 0.0, 0.0, 0.0, 0.0, light)


FACE = ((47.6, 24.6), (58.6, 24.6), (59.0, 27.4), (58.7, 30.6), (57.0, 33.0), (51.4, 33.2), (48.6, 31.2))
CHEEK = ((47.6, 24.6), (50.2, 24.6), (50.0, 28.4), (51.4, 31.2), (54.0, 33.2), (51.4, 33.2), (48.6, 31.2))
NOSE = ((55.0, 26.6), (56.4, 29.0), (54.4, 29.3))
EYES = ((52.2, 27.2, 1.15), (57.1, 27.2, 0.95))  # the middle, and half the width
BROWS = (((50.6, 25.7), (52.4, 25.9), (53.8, 26.5)), ((55.8, 26.5), (57.2, 25.9), (58.7, 25.7)))
RIM = ((44.6, 26.6), (45.2, 24.9), (47.4, 24.1), (53.0, 23.8), (59.8, 24.1))  # round the ear and over the eyes
EAR = (46.0, 27.3, 1.15, 1.5)
MASK = (  # the bars, from the strap at the ear
    ((45.0, 29.4), (47.4, 29.7), (54.0, 30.2), (60.4, 29.5)),
    ((47.4, 29.7), (49.2, 32.6), (54.6, 33.7), (59.4, 32.7), (60.4, 29.5)),
    ((54.6, 30.2), (54.8, 33.7)),
)


def _draw(tier: str) -> Art:
    """The shell, the gear, the face, the opening's rim, and the mask."""
    detail = 4
    big = Art.empty((GRID * SCALE * detail, GRID * SCALE * detail))

    def at(point) -> tuple[float, float]:
        x, y = _on_art(*point[:2])
        return x * detail, y * detail

    def shape(points, paint) -> None:
        for half, color in zip(big.halves(), split(paint)):
            pygame.draw.polygon(half, color, [at(point) for point in points])

    def oval(x, y, across, down, paint) -> None:
        shape([(x + across * math.cos(math.radians(turn)), y + down * math.sin(math.radians(turn)))
               for turn in range(0, 360, 10)], paint)

    def line(points, thick, paint) -> None:
        for half, color in zip(big.halves(), split(paint)):
            for point in _curve(points, 40):
                pygame.draw.circle(half, color, at(point), thick * SCALE * detail / 2)

    dark = plain(OUTLINE)
    shell = list(_curve(SHELL))
    line(SHELL, 1.9, dark)
    shape(shell, _cloth(0.62))
    middle = (49.0, 22.6)  # rounder and lighter towards the top
    for step in range(1, 41):
        share = step / 40
        shape([(x + (middle[0] - x) * 0.9 * share, y + (middle[1] - y) * 0.9 * share) for x, y in shell],
              _cloth(0.62 + 0.46 * math.sin(share * math.pi / 2)))
    if TIERS[tier] is not None:
        _draw_gear(big, at, shell, tier)
    shape(OPENING, dark)
    shape(FACE, _skin(1.0))
    shape(CHEEK, _skin(0.74))
    shape(NOSE, _skin(0.72))
    line(((52.6, 31.9), (55.0, 32.1), (57.2, 31.8)), 0.5, _skin(0.4))
    for x, y, wide in EYES:
        oval(x, y, wide, 0.78, plain((248, 246, 250)))
        oval(x + 0.3 * wide, y, 0.48, 0.62, plain((38, 24, 30)))
    for brow in BROWS:
        line(brow, 0.8, plain((44, 26, 24)))
    line(((47.8, 24.9), (53.0, 24.7), (59.0, 24.9)), 0.8, _skin(0.42))  # the shell's shadow
    oval(*EAR[:2], EAR[2] + 0.75, EAR[3] + 0.75, plain(TRIM))
    oval(*EAR, dark)
    line(RIM, 1.5, dark)
    line(RIM, 0.85, plain(TRIM))
    for bar in MASK:
        line(bar, 1.65, dark)
    for bar in MASK:
        line(bar, 0.95, plain(TRIM_LIGHT))
    size = round(big.base.get_width() / detail * GROWTH)
    return big.each(lambda half: pygame.transform.smoothscale(half, (size, size)))


@lru_cache(maxsize=None)
def helmet(tier: str) -> Art:
    """The helmet on the canvas ``arcade_heads.smooth_dots`` gives a bare head."""
    side = round(GRID * DOT * SIZE)
    result = Art.empty((side, side))
    chin = [(part + MARGIN * DOT) * SIZE for part in CHIN]
    foot = [part * GROWTH for part in _on_art(*FOOT)]
    result.blit(_draw(tier), (round(chin[0] - foot[0]), round(chin[1] - foot[1])))
    return result
