"""The four plays' symbols: a hammer (Inside Run), a lightning bolt (Outside Run), a target
(Short Pass), and a rocket (Deep Pass), the same everywhere (plan step 31A).

A play shows its symbol alone (``play_symbol``); the defense that beats it shows the same
symbol in a white shield (``shield_symbol``). ``flat_symbol`` is for a colored box
(``draw_matchup_boxes``, a defense card's green and red ones). Each is drawn large and
shrunk once, with fewer and thicker parts when it is small. Finished pictures are cached and
shared: never draw onto one, and draw it with ``blit_shrunk``.
"""

from __future__ import annotations

from functools import lru_cache

import pygame

from src.engine.football_enums import FootballCardFamily, FootballStopResult, family_stop_result
from src.ui import pixel
from src.ui.style import (
    CARD_PASS_ART,
    CARD_PASS_DARK,
    CARD_RUN_ART,
    CARD_RUN_DARK,
    INK,
    MATCHUP_BEATS,
    MATCHUP_LOSES,
    RADIUS_4,
    ROCKET_FLAME,
    WHITE,
)
from src.ui.surfaces import blit_shrunk, shrink

GRID = 32  # the drawings' own units
FINE = 6  # pixels to a unit while drawing: a symbol is at least three times its largest size
SMALL = 17  # symbols up to this size have fewer, thicker parts
EDGE = 1.5  # the dark edge around a play's symbol and a shield, in finished pixels
SHIELD_SHAPE = 0.9  # a shield's width for its height


def family_color(family: FootballCardFamily) -> pygame.Color:
    """Red for a run, blue for a pass."""
    return CARD_RUN_ART if family.is_run else CARD_PASS_ART


def dark_color(family: FootballCardFamily) -> pygame.Color:
    """The darker shade behind a card's player."""
    return CARD_RUN_DARK if family.is_run else CARD_PASS_DARK


# -- the drawings --------------------------------------------------------------------------


def _polygon(art: pygame.Surface, color, *points) -> None:
    pygame.draw.polygon(art, color, [(x * FINE, y * FINE) for x, y in points])


def _box(art: pygame.Surface, color, x, y, wide, tall, radius=0.0) -> None:
    pygame.draw.rect(art, color, (x * FINE, y * FINE, wide * FINE, tall * FINE), border_radius=round(radius * FINE))


def _hammer(art: pygame.Surface, color, detail, small: bool) -> float:
    if small:
        _box(art, color, 13, 12, 7, 20, 1)
        _box(art, color, 4, 1, 25, 13, 2)
    else:
        _box(art, color, 13.7, 12, 5.2, 20.5, 1.4)
        _box(art, color, 4, 1.5, 24.5, 12, 1.8)
        for x in (8.4, 22.6):  # the bands on its head
            _box(art, detail, x, 1.5, 1.5, 12)
    return -40


def _bolt(art: pygame.Surface, color, detail, small: bool) -> float:
    if small:
        _polygon(art, color, (14, 0), (28, 0), (20.5, 11), (29, 11), (8, 32), (13, 18.5), (3, 18.5))
    else:
        _polygon(art, color, (14.5, 0), (26.5, 0), (18.8, 11.5), (27.5, 11.5), (8.5, 32), (13.4, 18), (4.5, 18))
    return 0


def _target(art: pygame.Surface, color, detail, small: bool) -> float:
    rings = ((16, color), (10.4, detail), (5.6, color)) if small else (
        (16, color), (12.2, detail), (8.8, color), (5.2, detail), (2.6, color))
    for radius, paint in rings:
        pygame.draw.circle(art, paint, (GRID * FINE // 2, GRID * FINE // 2), round(radius * FINE))
    return 0


def _rocket(art: pygame.Surface, color, detail, small: bool) -> float:
    wide = 1.4 if small else 0  # a stouter body and fins
    _polygon(art, ROCKET_FLAME, (11.5 - wide, 22), (20.5 + wide, 22), (16, 33))
    for side in (-1, 1):
        _polygon(art, color, (16 + side * 5, 11), (16 + side * (12.5 + wide), 19.5),
                 (16 + side * (12.5 + wide), 27), (16 + side * 5, 21.5))
    _polygon(art, color, (16, -1), (19.4 + wide, 2.4), (21.4 + wide, 6.6), (22 + wide, 11), (22 + wide, 22),
             (10 - wide, 22), (10 - wide, 11), (10.6 - wide, 6.6), (12.6 - wide, 2.4))
    if not small:
        pygame.draw.circle(art, detail, (16 * FINE, 11 * FINE), round(3.1 * FINE))
    return -42


_DRAWINGS = {
    FootballCardFamily.INSIDE_RUN: _hammer, FootballCardFamily.OUTSIDE_RUN: _bolt,
    FootballCardFamily.SHORT_PASS: _target, FootballCardFamily.DEEP_PASS: _rocket,
}


@lru_cache(maxsize=64)
def _large(family: FootballCardFamily, color: tuple[int, int, int], detail: tuple[int, int, int],
           small: bool) -> pygame.Surface:
    """The symbol, turned and trimmed, on a square just big enough for it."""
    room = pygame.Surface((GRID * FINE * 2,) * 2, pygame.SRCALPHA)
    art = room.subsurface((GRID * FINE // 2, GRID * FINE // 2, GRID * FINE, GRID * FINE + 2 * FINE))
    turn = _DRAWINGS[family](art, color, detail, small)
    turned = pygame.transform.rotate(room, turn) if turn else room
    trimmed = turned.subsurface(turned.get_bounding_rect(16))
    square = pygame.Surface((max(trimmed.get_size()),) * 2, pygame.SRCALPHA)
    square.blit(trimmed, trimmed.get_rect(center=square.get_rect().center))
    return square


def _rgb(color) -> tuple[int, int, int]:
    return tuple(color)[:3]


def _edged(picture: pygame.Surface, edge: int) -> pygame.Surface:
    """``picture`` with an ``edge``-pixel dark line around it, on a surface that much bigger."""
    whole = pygame.Surface((picture.get_width() + 2 * edge, picture.get_height() + 2 * edge), pygame.SRCALPHA)
    dark = pygame.mask.from_surface(picture, 127).to_surface(setcolor=(*_rgb(INK), 255), unsetcolor=(0, 0, 0, 0))
    for step in range(12):
        away = pygame.Vector2(edge, 0).rotate(step * 30)
        whole.blit(dark, (edge + round(away.x), edge + round(away.y)))
    whole.blit(picture, (edge, edge))
    return whole


@lru_cache(maxsize=128)
def _flat(family: FootballCardFamily, side: int, color, detail) -> pygame.Surface:
    return shrink(_large(family, color, detail, side <= SMALL), (side, side))


def flat_symbol(family: FootballCardFamily, side: int, color, detail) -> pygame.Surface:
    """The symbol alone, ``side`` pixels square, in ``color`` with ``detail`` for its inner lines."""
    return _flat(family, side, _rgb(color), _rgb(detail))


@lru_cache(maxsize=64)
def play_symbol(family: FootballCardFamily, side: int) -> pygame.Surface:
    """A play's symbol: white, with a dark edge that keeps it clear of any background."""
    art = _large(family, _rgb(WHITE), _rgb(family_color(family)), side <= SMALL)
    edge = round(EDGE * art.get_width() / (side - 2 * EDGE))
    return shrink(_edged(art, edge), (side, side))


@lru_cache(maxsize=64)
def shield_symbol(family: FootballCardFamily, side: int) -> pygame.Surface:
    """The defense that beats a play: its symbol, in the play's color, in a white shield
    ``side`` pixels tall."""
    tall = 36 * FINE
    wide = round(tall * SHIELD_SHAPE)
    edge = round(EDGE * tall / (side - 2 * EDGE))
    shield = pygame.Surface((wide, tall), pygame.SRCALPHA)
    curve = [(1.0, 0.09), (1.0, 0.48), (0.96, 0.62), (0.87, 0.75), (0.72, 0.88), (0.5, 1.0)]
    left = [(1 - x, y) for x, y in reversed(curve[:-1])]
    top = [(0.0, 0.09), (0.28, 0.07), (0.5, 0.0), (0.72, 0.07)]
    pygame.draw.polygon(shield, WHITE, [(x * wide, y * tall) for x, y in (*top, *curve, *left)])
    inner = round(tall * (0.62 if side > 2 * SMALL else 0.68))
    symbol = _large(family, _rgb(family_color(family)), _rgb(WHITE), side * inner / tall <= SMALL)
    symbol = pygame.transform.smoothscale(symbol, (inner, inner))
    shield.blit(symbol, symbol.get_rect(center=(wide // 2, round(tall * 0.45))))
    whole = _edged(shield, edge)
    return shrink(whole, (round(side * whole.get_width() / whole.get_height()), side))


def card_symbol(family: FootballCardFamily, defense: bool, side: int) -> pygame.Surface:
    """What a card shows: a play's symbol, or a defense's shield."""
    return shield_symbol(family, side) if defense else play_symbol(family, side)


TILE_GAP = 5  # between a play's tile and the defense's shield


def versus_width(side: int) -> int:
    return side + TILE_GAP + shield_symbol(FootballCardFamily.INSIDE_RUN, side).get_width()


def draw_versus(surface: pygame.Surface, play: FootballCardFamily, defense: FootballCardFamily,
                midleft: tuple[int, int], side: int) -> pygame.Rect:
    """A play beside a defense, ``side`` pixels tall: the play's symbol on its red or blue
    tile, then the shield. The same symbol is a stop, the same color a slow."""
    tile = pygame.Rect(0, 0, side, side)
    tile.midleft = midleft
    pixel.rect(surface, INK, tile, border_radius=RADIUS_4)
    pixel.rect(surface, family_color(play), tile.inflate(-2, -2), border_radius=RADIUS_4)
    symbol = flat_symbol(play, side - 8, WHITE, family_color(play))
    blit_shrunk(surface, symbol, symbol.get_rect(center=tile.center))
    shield = shield_symbol(defense, side)
    return tile.union(blit_shrunk(surface, shield, shield.get_rect(midleft=(tile.right + TILE_GAP, midleft[1]))))


# -- what a defense beats and loses to -------------------------------------------------------


@lru_cache(maxsize=None)
def matchup(family: FootballCardFamily) -> tuple[tuple[FootballCardFamily, ...], tuple[FootballCardFamily, ...]]:
    """(the plays the defense against ``family`` stops, the plays it leaves open), by the
    engine's own rule. The play it only slows is in neither."""
    def plays(result: FootballStopResult) -> tuple[FootballCardFamily, ...]:
        return tuple(play for play in FootballCardFamily if family_stop_result(family, play) is result)

    return plays(FootballStopResult.BIG_STOP), plays(FootballStopResult.OPEN)


BOX_GAP = 2  # between the two boxes
FLAT_BOXES = 30  # lower boxes have the mark beside the symbols, not above them


def _mark(surface: pygame.Surface, good: bool, center: tuple[int, int], reach: int) -> None:
    """A check mark or an X."""
    x, y = center
    if good:
        lines = [((x - reach, y), (x - reach // 3, y + reach * 2 // 3)),
                 ((x - reach // 3, y + reach * 2 // 3), (x + reach, y - reach * 2 // 3))]
    else:
        arm = reach * 3 // 4
        lines = [((x - arm, y - arm), (x + arm, y + arm)), ((x - arm, y + arm), (x + arm, y - arm))]
    for start, end in lines:
        pygame.draw.line(surface, WHITE, start, end, 3 if reach >= 5 else 2)


def matchup_boxes(area: pygame.Rect) -> tuple[pygame.Rect, pygame.Rect]:
    """The green and the red box in ``area``: the red one holds two symbols."""
    beats = pygame.Rect(area.left, area.top, round((area.width - BOX_GAP) * 0.38), area.height)
    return beats, pygame.Rect(beats.right + BOX_GAP, area.top, area.right - beats.right - BOX_GAP, area.height)


def draw_matchup_boxes(surface: pygame.Surface, area: pygame.Rect, family: FootballCardFamily) -> None:
    """The foot of a defense card: green with a check mark and the play it beats, red with an
    X and the two plays that beat it."""
    for box, plays, good in zip(matchup_boxes(area), matchup(family), (True, False)):
        color = MATCHUP_BEATS if good else MATCHUP_LOSES
        pixel.rect(surface, color, box, border_radius=RADIUS_4)
        if box.height < FLAT_BOXES:
            reach = 4
            side = min(box.height - 4, (box.width - 2 * reach - 6 - 2 * len(plays)) // len(plays))
            row = 2 * reach + 3 + len(plays) * side + 2 * (len(plays) - 1)
            left = box.centerx - row // 2
            _mark(surface, good, (left + reach, box.centery), reach)
            left, middle = left + 2 * reach + 3, box.centery
            step = side + 2
        else:
            head = max(12, box.height * 3 // 10)
            reach = 5 if box.height < 60 else 7
            _mark(surface, good, (box.centerx, box.top + head // 2 + 1), reach)
            side = min(box.height - head - 7, (box.width - 3 * (len(plays) + 1)) // len(plays), 40)
            gap = min(8, (box.width - len(plays) * side) // (len(plays) + 1))
            step = side + gap
            left, middle = box.centerx - (len(plays) * side + (len(plays) - 1) * gap) // 2, (
                box.top + head + (box.height - head - 2) // 2)
        for index, play in enumerate(plays):
            symbol = flat_symbol(play, side, WHITE, color)
            blit_shrunk(surface, symbol, symbol.get_rect(midleft=(left + index * step, middle)))


__all__ = [
    "card_symbol", "dark_color", "draw_matchup_boxes", "draw_versus", "family_color", "flat_symbol", "matchup", "matchup_boxes",
    "play_symbol", "shield_symbol", "versus_width",
]
