"""Card pictures (plan step 22J, ported from docs/mockups/balatro/chalk_mockup.py):
the twelve X's and O's play diagrams, the nine bonus card objects, and the shop
services' pictures.

Everything is drawn from coordinates as whole pixels and cached; the surfaces
returned are shared, so never draw onto one. A diagram is a 48 x 38 grid drawn with a
2-pixel brush and enlarged by a whole number. A narrower card squeezes it and leaves
out marks; a taller title squeezes the defense's half.
"""

from __future__ import annotations

from functools import lru_cache

import pygame

from src.engine.football_enums import FootballBonusCardAction, FootballCardFamily
from src.ui.style import (
    DIAGRAM_FAINT,
    DIAGRAM_LINE,
    DIAGRAM_O,
    DIAGRAM_X,
    INK,
    ORANGE,
    WHITE,
)

GRID_WIDTH, GRID_HEIGHT = 48, 38
LINE_Y = 20  # the line of scrimmage
FULL_WIDTH = 44  # this wide or more: every mark
NARROW_WIDTH = 28  # this wide or more: three linemen; less: no linemen and two X's
# Too short for the whole grid without the X's meeting the line: a play folds its
# backfield up and drops the linemen, a defense call leaves the backfield out.
SHORT_PLAY_ROWS, SHORT_CALL_ROWS = 28, 27
FOLDED_HEIGHT, CROPPED_HEIGHT = 31, 28
FOLD = 0.5
MIN_PLAY_ROWS, MIN_CALL_ROWS = 21, 20  # fewer rows than this: no diagram

PLAY_KINDS = {
    FootballCardFamily.TOSS_RUN: "toss",
    FootballCardFamily.OPTION: "option",
    FootballCardFamily.INSIDE_RUN: "inside",
    FootballCardFamily.SCREEN_PASS: "screen",
    FootballCardFamily.PA_PASS: "pa",
    FootballCardFamily.DEEP_PASS: "deep",
}
DIAGRAMS = tuple(PLAY_KINDS.values()) + tuple(f"d_{kind}" for kind in PLAY_KINDS.values())
_MIRRORED = frozenset({"toss", "pa", "deep", "d_toss", "d_pa"})

# Each diagram's X's (the defense): on a full card, a narrow one, and a tiny one.
_ROW = ((14, 14), (24, 14), (34, 14))
_TWO = ((15, 14), (33, 14))
X_MARKS = {
    "toss": (_ROW, _TWO, _TWO),
    "option": (_ROW, _TWO, _TWO),
    "inside": (((14, 14), (34, 14)), ((13, 14), (35, 14)), ((13, 14), (35, 14))),
    "screen": (_ROW, _TWO, _TWO),
    "pa": (_ROW, _TWO, _TWO),
    "deep": (_ROW, _TWO, _TWO),
    "d_toss": (((45, 5), (30, 13), (16, 13)), ((45, 5), (30, 13), (16, 13)), ((45, 5), (16, 13))),
    "d_option": (((24, 5), (8, 13), (40, 13)),) * 3,
    "d_inside": (((9, 6), (19, 6), (29, 6), (39, 6)), ((10, 6), (24, 6), (38, 6)), ((10, 6), (38, 6))),
    "d_screen": (((17, 5), (30, 13), (42, 9)), ((17, 5), (34, 13)), ((17, 5), (36, 13))),
    "d_pa": (((7, 14), (21, 14), (35, 14)),) * 2 + (((7, 14), (35, 14)),),
    "d_deep": (((10, 15), (38, 15), (24, 11)),) * 2 + (((10, 15), (38, 15)),),
}


def play_kind(family: FootballCardFamily, *, defense: bool = False) -> str:
    """The diagram of a play's family, or of the defense call that stops it."""
    return ("d_" if defense else "") + PLAY_KINDS[family]


def _mix(first, second, amount: float) -> tuple[int, int, int]:
    return tuple(int(a + (b - a) * amount) for a, b in zip(first[:3], second[:3]))


class _Chalk:
    """The diagram being drawn: marks in grid coordinates, squeezed to its size."""

    def __init__(self, background, width: int, rows: int, height: int, mirror: bool,
                 fold: float = 1) -> None:
        self.width, self.height, self.mirror, self.fold = width, height, mirror, fold
        self.squeeze = (width - 6) / 42
        self.cut = max(0, height - rows)
        self.surface = pygame.Surface((width, height), pygame.SRCALPHA)
        self.faint = _mix(background, DIAGRAM_O, DIAGRAM_FAINT)
        self.x_boxes: list[pygame.Rect] = []
        for left in range(0, width, 6):
            self.surface.fill(_mix(background, WHITE, DIAGRAM_LINE), (left, LINE_Y, 3, 1))

    def _x(self, value: float) -> int:
        return round(3 + ((GRID_WIDTH - value if self.mirror else value) - 3) * self.squeeze)

    def _y(self, value: float) -> int:
        if value >= LINE_Y:
            return min(round(LINE_Y + (value - LINE_Y) * self.fold), self.height - 3)
        return round(LINE_Y - (LINE_Y - value) * (LINE_Y - self.cut) / LINE_Y)

    def player(self, x: float, y: float, color=DIAGRAM_O, ball: bool = False) -> None:
        """An O; the one with the ball is filled."""
        left, top = self._x(x) - 3, self._y(y) - 3
        self.surface.fill(color, (left + 1, top, 4, 6))
        self.surface.fill(color, (left, top + 1, 6, 4))
        if not ball:
            self.surface.fill((0, 0, 0, 0), (left + 2, top + 2, 2, 2))

    def cross(self, x: float, y: float) -> None:
        left, top = self._x(x) - 3, self._y(y) - 3
        for step in range(5):
            self.surface.fill(DIAGRAM_X, (left + step, top + step, 2, 2))
            self.surface.fill(DIAGRAM_X, (left + 4 - step, top + step, 2, 2))
        self.x_boxes.append(pygame.Rect(left, top, 6, 6))

    def path(self, points, color=DIAGRAM_O, *, dash: bool = False, head: bool = True) -> None:
        spots = [(self._x(x) - 1, self._y(y) - 1) for x, y in points]
        fill = self.surface.fill
        count = 0
        for (x0, y0), (x1, y1) in zip(spots, spots[1:]):
            steps = max(abs(x1 - x0), abs(y1 - y0), 1)
            for step in range(steps + 1):
                count += 1
                if not dash or count % 6 < 3:
                    fill(color, (round(x0 + (x1 - x0) * step / steps),
                                 round(y0 + (y1 - y0) * step / steps), 2, 2))
        if not head:
            return
        (x0, y0), (x1, y1) = spots[-2:]
        dx, dy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
        if abs(x1 - x0) > 2 * abs(y1 - y0):
            dy = 0
        if abs(y1 - y0) > 2 * abs(x1 - x0):
            dx = 0
        for step in range(4):
            if dx and dy:
                fill(color, (x1 - dx * step, y1, 2, 2))
                fill(color, (x1, y1 - dy * step, 2, 2))
            elif dx:
                fill(color, (x1 - dx * step, y1 - step, 2, 2 + 2 * step))
            else:
                fill(color, (x1 - step, y1 - dy * step, 2 + 2 * step, 2))

    def curve(self, start, bend, end) -> None:
        """A dashed throw."""
        points = []
        for index in range(11):
            t = index / 10
            points.append(tuple(round((1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * r)
                                for p, q, r in zip(start, bend, end)))
        self.path(points, dash=True, head=False)

    def linemen(self, color=DIAGRAM_O) -> None:
        if self.width < NARROW_WIDTH or self.fold < 1:
            return
        for x in ((10, 17, 24, 31, 38) if self.width >= FULL_WIDTH else (14, 24, 34)):
            self.player(x, 24, color)


def _draw(kind: str, background, width: int, rows: int) -> _Chalk:
    defense = kind.startswith("d_")
    cropped = defense and rows < SHORT_CALL_ROWS
    folded = not defense and rows < SHORT_PLAY_ROWS
    chalk = _Chalk(background, width, rows,
                   CROPPED_HEIGHT if cropped else FOLDED_HEIGHT if folded else GRID_HEIGHT,
                   kind in _MIRRORED, FOLD if folded else 1)
    tier = 0 if width >= FULL_WIDTH else 1 if width >= NARROW_WIDTH else 2
    crosses = X_MARKS[kind][tier]
    faint, path, player = chalk.faint, chalk.path, chalk.player
    if folded:
        tier = 2
        crosses = X_MARKS[kind][tier]
    backfield = tier < 2 and not cropped  # room for the other team's faded backfield
    if not defense:
        if kind == "pa" and tier < 2:  # the fake handoff, faded, goes under the line
            path([(16, 34), (16, 8)], faint)
            player(16, 34, faint, ball=True)
        for spot in crosses:
            chalk.cross(*spot)
        chalk.linemen()
    if kind == "toss":
        path([(22, 35), (40, 35), (45, 30), (45, 4)])
        player(20, 34, ball=True)
    elif kind == "option":
        path([(24, 32), (40, 32), (45, 27), (45, 4)])
        path([(24, 32), (8, 32), (3, 27), (3, 4)])
        player(24, 32, ball=True)
    elif kind == "inside":
        path([(21, 34), (21, 3)])
        player(21, 34, ball=True)
    elif kind == "screen":
        path([(26, 33), (10, 33)], dash=True)
        path([(3, 31), (3, 4)])
        player(3, 33, ball=True)
        player(28, 33)
    elif kind == "pa":
        path([(45, 22), (45, 5), (30, 5)])
        player(45, 24, ball=True)
        player(27, 33)
        path([(28, 29), (28, 9)], dash=True, head=False)
    elif kind == "deep":
        path([(45, 22), (45, 2)])
        player(45, 24, ball=True)
        player(24, 33)
        chalk.curve((24, 28), (24, 6), (38, 5))
    if not defense:
        return chalk
    chalk.linemen(faint)
    if kind == "d_toss":
        if backfield:
            path([(20, 34), (45, 34), (45, 28)], faint)
            player(20, 34, faint, ball=True)
        path([(45, 9), (45, 21)])
    elif kind == "d_option":
        if not cropped:
            player(24, 33, ball=True)
        path([(24, 9), (24, 24 if cropped else 28)])
    elif kind == "d_inside":
        for x, _y in crosses:
            path([(x, 10), (x, 19)])
        if backfield:
            player(24, 34, faint)
    elif kind == "d_screen":
        if backfield:
            path([(26, 33), (10, 33)], faint, dash=True)
            player(28, 33, faint)
        path([(14, 8), (3, 19), (3, 24 if cropped else 28)])
        if not cropped:
            player(3, 34, ball=True)
    elif kind == "d_pa":
        if tier < 2:
            path([(45, 22), (45, 5), (34, 5)], faint)
            player(45, 24, faint)
        if backfield:
            player(14, 34, faint, ball=True)
            player(26, 33, faint)
        path([(10, 13), (18, 5), (28, 5)])
    elif kind == "d_deep":
        path([(10, 12), (10, 3)])
        path([(38, 12), (38, 3)])
    for spot in crosses:
        chalk.cross(*spot)
    return chalk


@lru_cache(maxsize=512)
def _diagram(kind: str, rgb: tuple[int, int, int], width: int, rows: int,
             scale: int) -> tuple[pygame.Surface, tuple[pygame.Rect, ...]]:
    chalk = _draw(kind, rgb, width, rows)
    picture = chalk.surface.subsurface((0, chalk.cut, width, chalk.height - chalk.cut))
    boxes = tuple(box.move(0, -chalk.cut) for box in chalk.x_boxes)
    return pygame.transform.scale_by(picture, scale), boxes


def min_rows(kind: str) -> int:
    """The fewest grid rows a diagram can be drawn in."""
    return MIN_CALL_ROWS if kind.startswith("d_") else MIN_PLAY_ROWS


def diagram(kind: str, background, width: int = GRID_WIDTH, rows: int = GRID_HEIGHT,
            scale: int = 2) -> pygame.Surface:
    """The play diagram on ``background``, ``width`` by up to ``rows`` grid cells, each
    ``scale`` pixels (cached and shared)."""
    width = min(GRID_WIDTH, width)
    rows = max(min_rows(kind), min(GRID_HEIGHT, rows))
    return _diagram(kind, tuple(background[:3]), width, rows, scale)[0]


def diagram_x_boxes(kind: str, width: int = GRID_WIDTH, rows: int = GRID_HEIGHT) -> tuple[pygame.Rect, ...]:
    """Where a diagram's X's are, in grid cells (for tests)."""
    return _diagram(kind, (0, 0, 0), min(GRID_WIDTH, width), max(min_rows(kind), min(GRID_HEIGHT, rows)), 1)[1]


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
