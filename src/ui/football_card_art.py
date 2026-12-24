"""The nine bonus cards' pictures and Remove One Card's (plan step 22J, ported from
docs/mockups/balatro/chalk_mockup.py).

Everything is drawn from coordinates as whole pixels and cached; the surfaces returned are
shared, so never draw onto one. A play's or defense call's picture is in
football_lead_scene.py.
"""

from __future__ import annotations

from functools import lru_cache

import pygame

from src.engine.football_enums import FootballBonusCardAction
from src.ui.style import INK, ORANGE, WHITE

# -- bonus cards ------------------------------------------------------------------------

BONUS_WIDTH, BONUS_HEIGHT = 46, 40
_GOLD = (240, 190, 50)
_STEEL, _STEEL_DARK, _STEEL_LIGHT = (150, 162, 172), (96, 108, 118), (190, 200, 208)
_CARD_BACK = (24, 44, 120)
_CARD_FRONT = (210, 70, 66)
_LEAF = (120, 236, 140)
_WATER, _WATER_LIGHT = (120, 200, 246), (232, 246, 255)
_FLAG = (226, 58, 54)
_CELL, _CELL_WELL = (110, 230, 130), (40, 48, 52)
_BOLT = (255, 226, 92)

_HELMET = ("...####...", "..######..", ".########.", ".########.", "#######ooo", "###o###o.o",
           ".######ooo", "..####....")


def _deck(grid: pygame.Surface, x: int, y: int, mark: str) -> None:
    """Four fanned cards, the front one's back showing a helmet or a shield."""
    for step in (3, 2, 1, 0):
        grid.fill(INK, (x + step * 2, y - step * 2, 18, 24))
        grid.fill(WHITE, (x + 1 + step * 2, y + 1 - step * 2, 16, 22))
    grid.fill(_CARD_BACK, (x + 2, y + 2, 14, 20))
    if mark == "helmet":
        for row, line in enumerate(_HELMET):
            for column, dot in enumerate(line):
                if dot != ".":
                    grid.set_at((x + 4 + column, y + 8 + row), _GOLD if dot == "#" else INK)
    else:
        pygame.draw.polygon(grid, _GOLD, [(x + 4, y + 6), (x + 13, y + 6), (x + 13, y + 13),
                                          (x + 9, y + 18), (x + 8, y + 18), (x + 4, y + 13)])


def _plus(grid: pygame.Surface, x: int, y: int) -> None:
    grid.fill(INK, (x - 1, y + 2, 11, 5))
    grid.fill(INK, (x + 2, y - 1, 5, 11))
    grid.fill(_LEAF, (x, y + 3, 9, 3))
    grid.fill(_LEAF, (x + 3, y, 3, 9))


def _can(grid: pygame.Surface, x: int, y: int) -> None:
    pygame.draw.polygon(grid, INK, [(x - 1, y + 7), (x + 19, y + 7), (x + 17, y + 29), (x + 1, y + 29)])
    pygame.draw.polygon(grid, _STEEL, [(x + 1, y + 8), (x + 17, y + 8), (x + 15, y + 27), (x + 3, y + 27)])
    for rib in (5, 9, 13):
        grid.fill(_STEEL_DARK, (x + rib - 1, y + 11, 2, 14))
    grid.fill(INK, (x - 3, y + 3, 24, 6))
    grid.fill(_STEEL_LIGHT, (x - 2, y + 4, 22, 3))
    grid.fill(INK, (x + 6, y, 6, 4))


def _tossed_card(grid: pygame.Surface, x: int, y: int) -> None:
    card = pygame.Surface((14, 18), pygame.SRCALPHA)
    card.fill(INK)
    card.fill(WHITE, (1, 1, 12, 16))
    card.fill(_CARD_FRONT, (3, 3, 8, 12))
    grid.blit(pygame.transform.rotate(card, 24), (x, y))


def _battery(grid: pygame.Surface, x: int, y: int, cells: int) -> None:
    grid.fill(INK, (x, y, 18, 30))
    grid.fill(INK, (x + 5, y - 3, 8, 4))
    grid.fill(WHITE, (x + 1, y + 1, 16, 28))
    grid.fill(_CELL_WELL, (x + 3, y + 3, 12, 24))
    for index in range(cells):
        grid.fill(_CELL, (x + 4, y + 21 - index * 6, 10, 5))


def _discarded(grid: pygame.Surface) -> None:
    _can(grid, 14, 10)
    _tossed_card(grid, 14, -2)
    grid.fill(_STEEL, (13, 18, 20, 3))


def _challenge(grid: pygame.Surface, trim: int = 0) -> None:
    """The red flag, its cloth ``trim`` shorter on a narrow card."""
    pygame.draw.lines(grid, INK, False, [(14, 36), (22, 6)], 4)
    pygame.draw.polygon(grid, INK, [(20, 2), (42 - trim, 8), (34 - trim, 16), (39 - trim, 26), (16, 20)])
    pygame.draw.polygon(grid, _FLAG, [(22, 4), (39 - trim, 9), (32 - trim, 16), (36 - trim, 23), (18, 18)])
    grid.fill(INK, (9, 32, 9, 7))
    grid.fill(ORANGE, (10, 33, 7, 5))


def _bottle(grid: pygame.Surface, narrow: bool = False) -> None:
    grid.fill(INK, (16, 10, 16, 28))
    grid.fill(_WATER, (17, 11, 14, 26))
    grid.fill(_WATER_LIGHT, (17, 18, 14, 9))
    grid.fill(INK, (18, 4, 12, 7))
    grid.fill(ORANGE, (19, 5, 10, 5))
    grid.fill(INK, (22, 0, 4, 5))
    grid.fill(WHITE, (19, 12, 2, 24))
    for x, y in ((12, 14), (36, 10), (35, 26)) if narrow else ((8, 14), (38, 10), (37, 26)):
        pygame.draw.polygon(grid, _WATER, [(x, y - 3), (x + 2, y + 1), (x, y + 3), (x - 2, y + 1)])


def _second_wind(grid: pygame.Surface) -> None:
    _battery(grid, 14, 6, 4)
    pygame.draw.polygon(grid, INK, [(26, 6), (14, 22), (21, 22), (17, 36), (32, 17), (24, 17), (30, 6)])
    pygame.draw.polygon(grid, _BOLT, [(26, 8), (17, 20), (23, 20), (20, 31), (29, 18), (22, 18), (28, 8)])


def _draw_cards(mark: str, narrow: bool):
    def paint(grid: pygame.Surface) -> None:
        _deck(grid, 10, 11, mark)
        _plus(grid, 26 if narrow else 33, 26)
    return paint


def _draw_and_discard(mark: str, narrow: bool):
    def paint(grid: pygame.Surface) -> None:
        _deck(grid, 1, 12, mark)
        _can(grid, 12 if narrow else 26, 10)
    return paint


def _bonus_painter(action: FootballBonusCardAction, narrow: bool):
    actions = FootballBonusCardAction
    return {
        actions.OFFENSIVE_DRAW: _draw_cards("helmet", narrow),
        actions.DEFENSIVE_DRAW: _draw_cards("shield", narrow),
        actions.OPPONENT_DISCARD: _discarded,
        actions.OFFENSIVE_DRAW_DISCARD: _draw_and_discard("helmet", narrow),
        actions.DEFENSIVE_DRAW_DISCARD: _draw_and_discard("shield", narrow),
        actions.CHALLENGE: lambda grid: _challenge(grid, 4 if narrow else 0),
        actions.BREATHER: lambda grid: _battery(grid, 14, 6, 2),
        actions.WATER_BREAK: lambda grid: _bottle(grid, narrow),
        actions.SECOND_WIND: _second_wind,
    }[action]


@lru_cache(maxsize=64)
def bonus_picture(action: FootballBonusCardAction | None, width: int, height: int) -> pygame.Surface:
    """A bonus card's object, cropped to its pixels, at the biggest whole-number size (up
    to 2) that fits; a narrow card moves its parts together first. ``None`` is Remove One
    Card's: a card going into the trash (shared: never draw onto it)."""
    for scale, narrow in ((2, False), (2, True), (1, False)):
        grid = pygame.Surface((BONUS_WIDTH, BONUS_HEIGHT), pygame.SRCALPHA)
        (_discarded if action is None else _bonus_painter(action, narrow))(grid)
        picture = grid.subsurface(grid.get_bounding_rect())
        if picture.get_width() * scale <= width and picture.get_height() * scale <= height:
            break
    return pygame.transform.scale_by(picture, scale)
