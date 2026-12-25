"""The nine uniforms without their helmets, in cells (``process_perk_heads.py``).

Each body in ``src/ui/assets/draft_players/`` loses its helmet and gets shoulders and, where one
reaches the head, an arm or a ball that goes in front of it. The two line poses get a flat back
from the hips to the shoulders, so the head can sit low between them.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pygame

from arcade_paint import OUTLINE, Cells, Color, Paint, is_dark, plain, seen, shade

FOLDER = Path(__file__).resolve().parents[1] / "src/ui/assets/draft_players"
LAYERS = ("base", "primary", "secondary", "skin")
CELL = 7.68  # an original picture's pixels in one cell, whose grid starts at ...
GRID = (-145, -110)
ARM_LIGHT = 202  # the uniforms' lit skin shade: it becomes exactly the face's color

Points = tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class Body:
    """What one uniform needed, in cells of the 100x100 grid all of them share."""

    helmet: tuple[tuple[int, int, int, int], ...]  # boxes to clear: columns, then rows (ends excluded)
    shoulders: Points  # the jersey's top edge behind the neck, from left to right
    arm: tuple[tuple[int, int, int], ...] = ()  # what goes in front of the head: row, columns
    specks: tuple[tuple[int, int], ...] = ()  # what the helmet left behind on nothing ...
    cloth_specks: tuple[tuple[int, int], ...] = ()  # ... and on the jersey
    stray: tuple[tuple[int, int], ...] = ()  # more marks to clean off
    gaps: tuple[tuple[int, int], ...] = ()  # holes in the outline


BODIES = {
    "quarterback": Body(((38, 62, 0, 32), (47, 61, 32, 34), (46, 60, 34, 39)),
                        ((46, 32), (50, 31), (57, 31), (61, 33)),
                        arm=tuple((row, 0, 37) for row in range(42)), cloth_specks=((46, 33),),
                         stray=((44, 40),)),
    "running_back": Body(((39, 62, 0, 29), (43, 62, 29, 32), (45, 61, 32, 34), (46, 60, 34, 39)),
                         ((43, 30), (47, 31), (57, 31), (61, 33)),
                         arm=tuple((row, 26, 48) for row in range(41, 54)),
                          stray=((45, 38), (44, 39))),
    "wide_receiver": Body(((39, 61, 0, 24), (39, 60, 24, 31), (44, 58, 31, 32), (44, 57, 32, 33),
                           (46, 53, 33, 34), (48, 51, 34, 35)),
                          ((44, 32), (49, 31), (57, 31)),
                          arm=((31, 58, 90), (32, 57, 90), (33, 53, 90), (34, 51, 90), (35, 48, 90),
                               *((row, 45, 90) for row in range(36, 42)), *((row, 60, 90) for row in range(31))),
                          specks=((43, 31),)),
    "lineman": Body(((51, 74, 0, 30), (52, 74, 30, 34), (54, 74, 34, 37), (55, 73, 37, 41), (57, 66, 41, 45)),
                    ((51, 31), (54, 33), (57, 36), (62, 39), (66, 40), (72, 41))),
    "defensive_line": Body(((25, 46, 0, 26), (25, 45, 26, 36), (25, 46, 36, 41), (39, 46, 33, 45)),
                           ((29, 41), (38, 38), (42, 34), (45, 31)), specks=((29, 41),),
                            stray=((43, 39), (43, 40), (44, 40), (45, 41), (34, 56), (34, 57), (35, 57), (34, 58))),
    "linebacker": Body(((35, 57, 0, 29), (35, 54, 29, 31), (35, 52, 31, 33), (38, 51, 33, 35), (42, 52, 33, 39)),
                       ((37, 33), (41, 32), (48, 31), (53, 30))),
    "cornerback": Body(((0, 35, 0, 35), (30, 53, 0, 30), (30, 49, 30, 32), (30, 47, 32, 34), (36, 47, 34, 40)),
                       ((35, 34), (40, 32), (45, 31), (49, 31)), specks=((33, 34),),
                        stray=((48, 39), (49, 40)), gaps=((34, 35),)),
    "defensive_back": Body(((39, 62, 0, 31), (47, 60, 31, 34), (46, 58, 34, 40)),
                           ((46, 31), (50, 30), (57, 31), (61, 33)),
                           specks=((60, 31), (61, 31)), cloth_specks=((46, 33), (45, 32), (46, 32), (44, 32)),
                            stray=((44, 39), (44, 40), (43, 41))),
    "heisman": Body(((39, 62, 0, 31), (45, 61, 31, 33), (46, 60, 33, 39)),
                    ((44, 31), (50, 31), (57, 31), (61, 32)),
                    arm=tuple((row, 26, 46) for row in range(41, 53)), specks=((61, 31),)),
}


@dataclass(frozen=True)
class Line:
    """The rebuilt top of a line pose. A pad is an ellipse: its middle, then its radii."""

    near: tuple[float, float, float, float]
    far: tuple[float, float, float, float]
    between: Points  # the jersey from pad to pad
    back: Points  # its top edge, from the front shoulder to the hips
    cloth: tuple[int, int]  # a cell with the jersey's color


LINES = {
    "defensive_line": Line((50, 33, 8.3, 9), (35.5, 42.5, 6.3, 5.8), ((43, 31), (53, 30), (53, 42), (33, 42), (34, 38)),
                           ((30, 40), (33, 37.4), (37, 35), (41, 33), (46, 31.2), (52, 30), (58, 29.4), (64, 29.4),
                            (68, 30)), cloth=(45, 42)),
    "lineman": Line((47.5, 38.5, 8.3, 8.8), (66.5, 43.5, 6.3, 5.8), ((46, 34), (54, 34), (68, 39), (69, 44), (48, 44)),
                    ((31, 41.5), (34, 38.6), (38, 36), (43, 34.4), (49, 34), (55, 34.6), (61, 36), (66, 37.6),
                     (70, 39.6)), cloth=(52, 42)),
}


def inside(x: float, y: float, shape: Points) -> bool:
    found = False
    for (x0, y0), (x1, y1) in zip(shape, (*shape[1:], shape[0])):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            found = not found
    return found


def edge_at(points: Points, x: float) -> int | None:
    """The row of a line through ``points`` at a column."""
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= x <= x1:
            return round(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
    return None


def read_cells(key: str, folder: Path = FOLDER) -> tuple[Cells, float]:
    """An original uniform, helmet and all, and the jersey's commonest shade."""
    layers = [pygame.image.load(folder / f"{key}_{layer}.png") for layer in LAYERS]
    shades = [0] * 256
    for y in range(200, 280, 3):
        for x in range(0, 500, 3):
            level, _g, _b, alpha = layers[1].get_at((x, y))
            shades[level] += alpha > 200
    cells: Cells = {}
    room = layers[0].get_rect()
    for row in range(100):
        for column in range(100):
            left, top = round(column * CELL) + GRID[0], round(row * CELL) + GRID[1]
            right, bottom = round((column + 1) * CELL) + GRID[0], round((row + 1) * CELL) + GRID[1]
            middle = pygame.Rect(left, top, right - left, bottom - top).center
            if not room.collidepoint(middle):
                continue
            for index, layer in enumerate(layers):
                color = layer.get_at(middle)
                if color[3] < 128:
                    continue
                if index == 0:
                    cells[column, row] = plain(color)
                else:
                    level = min(1.0, color[0] / (ARM_LIGHT if index == 3 else 255))
                    cells[column, row] = (0.0, 0.0, 0.0, *(level * (part == index) for part in (1, 2, 3)))
    return cells, max(range(256), key=lambda level: shades[level]) / 255


def bare_body(key: str, folder: Path = FOLDER) -> tuple[Cells, Cells]:
    """The uniform with no helmet, and what goes in front of a head."""
    body = BODIES[key]
    cells, light = read_cells(key, folder)
    jersey: Paint = (0.0, 0.0, 0.0, light, 0.0, 0.0)
    cleared = {(column, row) for c0, c1, r0, r1 in body.helmet for column in range(c0, c1) for row in range(r0, r1)}
    arm = {(column, row) for row, c0, c1 in body.arm for column in range(c0, c1)} - cleared
    front = {spot: cells[spot] for spot in arm if spot in cells and not cells[spot][3] and not cells[spot][4]}
    for (column, row), paint in list(front.items()):
        if paint[5]:
            for beside in ((column - 1, row), (column, row - 1)):
                if beside in cleared:
                    front[beside] = plain(OUTLINE)
    for spot in (*cleared, *body.specks):
        cells.pop(spot, None)
    for spot in body.cloth_specks:
        cells[spot] = jersey
    for column, row in cleared:
        edge = edge_at(body.shoulders, column)
        if edge is not None and row >= edge:
            cells[column, row] = plain(OUTLINE) if row == edge else jersey
    for spot in body.gaps:
        cells[spot] = plain(OUTLINE)
    if key in LINES:
        _rebuild_line(cells, LINES[key])
    _drop_marks(cells, body.stray)
    return cells, front


def _rebuild_line(cells: Cells, line: Line) -> None:
    """Shoulder pads and one flat back, with no hump behind the head."""
    jersey, new = cells[line.cloth], {}

    def loose(spot) -> bool:  # cloth, an outline, or nothing: never an arm or the trim
        return spot not in cells or is_dark_or_cloth(cells[spot])

    def reach(pad, x: int, y: int) -> float:
        return ((x + 0.5 - pad[0]) / pad[2]) ** 2 + ((y + 0.5 - pad[1]) / pad[3]) ** 2

    for y in range(20, 56):
        for x in range(25, 80):
            if not loose((x, y)):
                continue
            if y <= line.near[1] + 1 and reach(line.near, x, y) < 1:
                new[x, y] = jersey
            elif y <= line.far[1] + 1 and reach(line.far, x, y) < 1:
                new[x, y] = shade(jersey, 0.88)
            elif inside(x + 0.5, y + 0.5, line.between):
                new[x, y] = jersey
    for x, y in new:  # a soft fold where the near pad ends
        if y > line.near[1] - 4 and 1 <= reach(line.near, x, y) < 1.32:
            new[x, y] = shade(jersey, 0.72)
    for x in range(int(line.back[0][0]), int(line.back[-1][0]) + 1):
        top = edge_at(line.back, x)
        for y in range(18, top):
            if loose((x, y)):
                cells.pop((x, y), None)
            new.pop((x, y), None)
        for y in range(top, 52):
            if y >= top + 2 and (x, y) in cells:
                break
            if loose((x, y)):
                new.setdefault((x, y), jersey)
    cells.update(new)
    for x, y in new:
        for beside in ((x + 1, y), (x - 1, y), (x, y - 1), (x, y + 1)):
            cells.setdefault(beside, plain(OUTLINE))


def _drop_marks(cells: Cells, stray: tuple[tuple[int, int], ...]) -> None:
    """Single darker cells on the jersey and arms: once smooth, they look like dots of dirt."""
    clean = {}
    for (x, y), paint in cells.items():
        around = [cells.get((x + dx, y + dy)) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
        if None in around:
            continue
        usual = max(around, key=around.count)
        like = sum(sum(abs(a - b) for a, b in zip(seen(other), seen(usual))) < 26 for other in around)
        if (like >= (6 if is_dark(paint) else 7) or (x, y) in stray) and (usual[3] or usual[5]) \
                and not is_dark(usual) and sum(seen(paint)) < sum(seen(usual)) - 26:
            clean[x, y] = usual
    cells.update(clean)


def is_dark_or_cloth(paint: Paint) -> bool:
    color = seen(paint)
    return sum(color) < 135 or color[2] > color[0] * 1.6


__all__ = ["BODIES", "LINES", "Cells", "Color", "bare_body", "inside", "is_dark", "read_cells"]
