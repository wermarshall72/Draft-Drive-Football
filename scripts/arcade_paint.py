"""Smooth pictures from art pixels, with the team's colors kept apart (``process_perk_heads.py``).

The uniforms and heads are drawn in big square art pixels, "cells". ``smooth_cells`` redraws a
grid of them with rounded outlines and round shading. A cell's paint is six numbers: its own red,
green, and blue, then how much of the team's main color, second color, and the skin tone is in
it (1 is all of it). Every step mixes all six alike, so the game can add any colors later and
get what drawing with those colors would have given (``Art``).
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

SCALE = 5  # finished pixels in a uniform's cell: the most any screen shows is 3.5
TOP = 14  # empty rows above a uniform, for tall hair
COLUMNS, ROWS = 100, 100 + TOP
SIZE = (COLUMNS * SCALE, ROWS * SCALE)

# Where parts end is decided with one set of colors, whoever plays: the approved purple's.
TEAM, PANTS, SKIN = (85, 20, 200), (200, 200, 200), (222, 144, 94)
OUTLINE = (34, 24, 43)
HALF = 127.5  # a tint picture's 255 is 2: shading can be brighter than the plain color

Paint = tuple[float, float, float, float, float, float]
Cells = dict[tuple[int, int], Paint]
Color = tuple[int, int, int]


def plain(color) -> Paint:
    """Paint that is the same on every team."""
    return (*color[:3], 0.0, 0.0, 0.0)


def seen(paint: Paint) -> Color:
    """The paint in the approved purple."""
    r, g, b, team, second, skin = paint
    return tuple(min(255, int(own + team * t + second * p + skin * s + 1e-6))
                 for own, t, p, s in zip((r, g, b), TEAM, PANTS, SKIN))


def shade(paint: Paint, light: float) -> Paint:
    return tuple(part * light for part in paint)


def _byte(value: float) -> int:
    return 0 if value < 0 else 255 if value > 255 else int(value)


@dataclass
class Art:
    """A picture in two halves with the same alpha: ``base`` is its own colors, and ``tint``
    holds the main color, second color, and skin tone in its red, green, and blue."""

    base: pygame.Surface
    tint: pygame.Surface

    @classmethod
    def empty(cls, size) -> Art:
        return cls(pygame.Surface(size, pygame.SRCALPHA), pygame.Surface(size, pygame.SRCALPHA))

    def halves(self) -> tuple[pygame.Surface, pygame.Surface]:
        return self.base, self.tint

    def each(self, change) -> Art:
        return Art(*(change(half) for half in self.halves()))

    def blit(self, other: Art, at=(0, 0)) -> None:
        for half, theirs in zip(self.halves(), other.halves()):
            half.blit(theirs, at)

    def clear(self, spots) -> None:
        for spot in spots:
            for half in self.halves():
                half.set_at(spot, (0, 0, 0, 0))


def split(paint: Paint) -> tuple[Color, Color]:
    """The two halves' colors for one paint."""
    return tuple(_byte(part) for part in paint[:3]), tuple(_byte(part * HALF) for part in paint[3:])


def levels(picture: pygame.Surface) -> bytes:
    """A gray picture's brightness, pixel by pixel."""
    return pygame.image.tobytes(picture, "RGB")[::3]


def soft_edge(mask: pygame.Surface, radius: int, low: float = 0.38, high: float = 0.62) -> bytes:
    """A rounded, soft outline from a white shape: its alpha, pixel by pixel."""
    table = bytes(_byte(255 * ((level / 255 - low) / (high - low))) for level in range(256))
    return levels(pygame.transform.gaussian_blur(mask, radius)).translate(table)


def with_alpha(picture: pygame.Surface, alpha: bytes) -> pygame.Surface:
    data = bytearray(pygame.image.tobytes(picture, "RGBA"))
    data[3::4] = alpha
    for at in range(0, len(data), 4):
        if not data[at + 3]:
            data[at:at + 4] = b"\0\0\0\0"
    usual = pygame.Surface(picture.get_size(), pygame.SRCALPHA)  # one pixel format for every picture
    usual.blit(pygame.image.frombuffer(bytes(data), picture.get_size(), "RGBA"), (0, 0))
    return usual


def is_dark(paint: Paint) -> bool:
    """An outline or a deep shadow."""
    color = seen(paint)
    return sum(color) < 135 or (color[0] < 70 and color[1] < 70 and color[2] < 60)


def _regions(cells: Cells) -> list[tuple[pygame.Surface, Paint | None]]:
    """The cells of each color as a white shape, with their average paint; then the empty rest."""
    groups: dict[tuple, list] = {}
    for spot, paint in cells.items():
        kind = (0,) if is_dark(paint) else tuple(part // 26 for part in seen(paint))
        groups.setdefault(kind, []).append((spot, paint))
    empty = pygame.Surface((COLUMNS, ROWS))
    empty.fill((255, 255, 255))
    regions: list[tuple[pygame.Surface, Paint | None]] = []
    for members in groups.values():
        shape = pygame.Surface((COLUMNS, ROWS))
        for (x, y), _paint in members:
            shape.set_at((x, y + TOP), (255, 255, 255))
            empty.set_at((x, y + TOP), (0, 0, 0))
        regions.append((shape, tuple(sum(parts) / len(members) for parts in zip(*(paint for _spot, paint in members)))))
    return [*regions, (empty, None)]


def smooth_cells(cells: Cells) -> Art:
    """The cells with rounded borders between colors, round shading, and a soft outline.
    Row 0 is ``TOP`` rows down the picture."""
    width, height = SIZE
    count = width * height
    best, owner = [0.0] * count, [None] * count
    for shape, paint in _regions(cells):
        weight = 1.06 if paint is not None and sum(seen(paint)) < 135 else 1.0  # thin outlines survive
        for at, level in enumerate(levels(pygame.transform.gaussian_blur(pygame.transform.scale(shape, SIZE), 3))):
            if level and level * weight > best[at]:
                best[at], owner[at] = level * weight, paint

    # Flat colors, and a height map of every part between the dark lines.
    halves = {paint: split(paint) for paint in set(owner) if paint is not None}
    looks = {paint: seen(paint) for paint in halves}
    lit = {paint for paint, color in looks.items() if sum(color) > 150}
    shape, rise = bytearray(3 * count), bytearray(3 * count)
    flat = [bytearray(bytes(OUTLINE) * count), bytearray(3 * count)]
    for at, paint in enumerate(owner):
        if paint is not None:
            shape[3 * at:3 * at + 3] = b"\xff\xff\xff"
            if paint in lit:
                rise[3 * at:3 * at + 3] = b"\xff\xff\xff"
            for data, color in zip(flat, halves[paint]):
                data[3 * at:3 * at + 3] = bytes(color)

    def picture(data) -> pygame.Surface:
        return pygame.image.frombuffer(bytes(data), SIZE, "RGB")

    hill = levels(pygame.transform.gaussian_blur(picture(rise), 9))
    softer = [pygame.image.tobytes(pygame.transform.gaussian_blur(picture(data), 3), "RGB") for data in flat]
    grass = {paint for paint, (r, g, b) in looks.items() if g > r * 1.15 and g > b * 1.15}
    for y in range(2, height - 2):
        for x in range(2, width - 2):
            at = y * width + x
            paint = owner[at]
            if paint is None or sum(looks[paint]) < 150 or (paint in grass and y > (TOP + 84) * SCALE):
                continue
            across, down = hill[at + 2] - hill[at - 2], hill[at + 2 * width] - hill[at - 2 * width]
            light = 1 + max(-0.30, min(0.20, (across * 0.55 + down) * 0.0070)) + (hill[at] - 190) * 0.0006
            spot = 3 * at
            for data, soft in zip(flat, softer):
                for part in range(spot, spot + 3):
                    data[part] = _byte((data[part] * 0.55 + soft[part] * 0.45) * light)
    alpha = soft_edge(picture(shape), 2, 0.15, 0.85)
    return Art(*(with_alpha(pygame.transform.gaussian_blur(picture(data), 1), alpha) for data in flat))


def soft_dots(size, dots, detail: int = 4) -> pygame.Surface:
    """Round dots, (color, middle, radius) in finished pixels, with smooth edges."""
    big = pygame.Surface((size[0] * detail, size[1] * detail), pygame.SRCALPHA)
    for color, (x, y), radius in dots:
        pygame.draw.circle(big, color, (x * detail, y * detail), radius * detail)
    return pygame.transform.smoothscale(big, size)
