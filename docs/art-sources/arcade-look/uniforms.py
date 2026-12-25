"""A frozen copy of scripts/process_perk_heads.py as it was when the look was approved (2026-12-25).
look.py needs it; the game does not. It reads the uniforms from bodies/ here."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import pygame

ROOT = Path(__file__).resolve().parents[3]
SOURCES = ROOT / "docs/art-sources/perk-heads"
HEAD_OUTPUT = ROOT / "src/ui/assets/perk_heads"
BODY_FOLDER = Path(__file__).resolve().parent / "bodies"
LAYERS = ("base", "primary", "secondary", "skin")

CELL = 7.68  # one art pixel of the uniforms
HEAD_CELLS = (42, 43)  # a finished head, in those
HEAD_SIZE = (round(42 * CELL), round(43 * CELL))
SCALE = 0.318  # a template pixel on a finished head: the face is as wide as the helmet was
WINDOW = (5, 40)  # the template pixel in a finished head's top left corner
PICTURE = 1024
CLEAR = (0, 0, 0, 0)

Color = tuple[int, int, int]
Points = tuple[tuple[int, int], ...]


# -- the heads ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Head:
    """What one picture needed, in its own pixels."""

    eyes: tuple[int, int] = (600, 605)  # between the eyes; the template's own place
    scale: float = 1.0  # onto the template's face size
    front: tuple[Points, ...] = ()  # what hangs over the jersey
    bare: tuple[Color, Color] | None = None  # skin colors inside ``front`` that don't
    cloth: tuple[int, int, int, int] | None = None  # where magenta is cloth
    skin: Color | None = None  # when the beard is the commonest warm color


EYES = (600, 605)
HEADS = {
    "bulldozer": Head(eyes=(600, 577), front=(
        ((330, 690), (330, 870), (375, 905), (405, 935), (465, 962), (540, 976), (660, 976), (735, 962),
         (780, 935), (830, 905), (830, 690)),)),
    "sky_high": Head(),
    "broken_record": Head(),
    "wild_card": Head(eyes=(600, 590), skin=(238, 222, 206)),
    "spark_plug": Head(),
    "moneybags": Head(front=(
        ((260, 780), (330, 780), (335, 850), (360, 880), (442, 976), (260, 976)),
        ((640, 895), (655, 976), (705, 976), (690, 895)))),
    "clock_killer": Head(front=(((380, 700), (755, 700), (740, 920), (560, 920), (380, 800)),)),
    "clutch": Head(front=(
        ((140, 690), (345, 690), (345, 840), (378, 870), (378, 925), (345, 935), (345, 976), (140, 976)),
        ((648, 690), (790, 690), (790, 976), (648, 976))),
        bare=((140, 60, 20), (255, 200, 140)), cloth=(10, 390, 745, 760)),
    "iron_man": Head(front=(
        ((230, 740), (335, 740), (350, 850), (400, 905), (440, 960), (440, 976), (230, 976)),
        ((645, 890), (715, 890), (715, 976), (645, 976)))),
    "home_run": Head(),
    "brick_wall": Head(front=(((370, 700), (755, 700), (755, 935), (480, 935), (370, 830)),), skin=(240, 150, 128)),
    "no_fly": Head(eyes=(620, 505), scale=0.95, front=(
        ((80, 0), (345, 690), (350, 800), (385, 860), (408, 930), (395, 976), (80, 976)),
        ((648, 690), (800, 690), (800, 976), (648, 976))),
        bare=((80, 35, 15), (150, 100, 70))),
    "stubborn": Head(),
    "shapeshifter": Head(front=(((200, 600), (395, 600), (395, 890), (200, 890)),
                                ((690, 600), (835, 600), (835, 890), (690, 890)))),
    "pickpocket": Head(front=(((585, 800), (692, 800), (692, 950), (603, 950)),),
                       cloth=(255, 235, 760, 640)),
    "bounty_hunter": Head(front=(
        ((200, 690), (370, 690), (370, 880), (392, 900), (392, 935), (200, 935)),
        ((650, 690), (785, 690), (785, 960), (650, 960))), skin=(224, 134, 92)),
    "closer": Head(front=(((515, 700), (710, 700), (710, 905), (515, 905)),)),
    "last_stand": Head(eyes=(645, 487), scale=0.87, front=(
        ((390, 600), (395, 800), (460, 870), (505, 950), (505, 976), (840, 976), (840, 600)),
        ((90, 0), (345, 700), (345, 810), (90, 810))),
        bare=((130, 60, 40), (255, 190, 150))),
    "bruiser": Head(),
    "ball_hawk": Head(eyes=(600, 592), front=(
        ((90, 0), (365, 690), (350, 850), (340, 890), (322, 935), (90, 935)),)),
}


def _byte(value: float) -> int:
    return max(0, min(255, round(value)))


def inside(x: float, y: float, shape: Points) -> bool:
    found = False
    for (x0, y0), (x1, y1) in zip(shape, (*shape[1:], shape[0])):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            found = not found
    return found


def collar_reach(x: float, y: float) -> float:
    """Below 1 inside the collar's opening, on a head's own uniform-sized art pixels."""
    return ((x - 20.0) / 7.2) ** 2 + ((y - 35.0) / 3.6) ** 2


COLLAR_TOP = 35  # the row where the collar starts


def in_collar(x: float, y: float) -> bool:
    """Whether a neck shows at this place of a finished head (in its pixels)."""
    column, row = int(x / CELL) + 0.5, int(y / CELL) + 0.5
    if row < COLLAR_TOP - 3:
        return True
    if row < COLLAR_TOP:
        return column > 12.8  # the shoulders; to the right is the chin
    return collar_reach(column, row) < 1


def split_pixel(r: int, g: int, b: int, cloth: bool):
    """A source pixel's own color and its cloth shade, each with its alpha. ``green`` is how
    much of the background is mixed in; the rest is worked back to the color it was."""
    green = max(0, g - max(r, b)) / 250
    if green > 0.93:
        return CLEAR, CLEAR
    part = 1 - green
    if part < 1:
        r, b = _byte(r / part), _byte(b / part)
        g = _byte((g - 252 * green) / part)
        g = min(g, max(r, b))
    alpha = round(255 * part)
    if cloth and min(r, b) - g > 45 and min(r, b) > 1.6 * g:
        shade = _byte(max(r, b))
        return CLEAR, (shade, shade, shade, alpha)
    return (r, g, b, alpha), CLEAR


def process_head(name: str, folder: Path = SOURCES) -> tuple[pygame.Surface, pygame.Surface | None]:
    """The finished head and its cloth layer (only two heads have one)."""
    head = HEADS[name]
    source = pygame.image.load(folder / f"{name}.png")
    if source.get_size() != (PICTURE, PICTURE):
        source = pygame.transform.smoothscale(source, (PICTURE, PICTURE))
    data = pygame.image.tobytes(source, "RGB")
    # The source rectangle that becomes the finished head.
    step = 1 / (SCALE * head.scale)
    left = head.eyes[0] - (EYES[0] - WINDOW[0]) / head.scale
    top = head.eyes[1] - (EYES[1] - WINDOW[1]) / head.scale
    size = round(HEAD_SIZE[0] * step), round(HEAD_SIZE[1] * step)
    base = bytearray(4 * size[0] * size[1])
    cloth = bytearray(4 * size[0] * size[1]) if head.cloth else None
    shift_x, shift_y = round(left), round(top)
    neck_from = (COLLAR_TOP - 3) * CELL * step + shift_y
    for y in range(max(0, shift_y), min(PICTURE, shift_y + size[1])):
        for x in range(max(0, shift_x), min(PICTURE, shift_x + size[0])):
            at = 3 * (y * PICTURE + x)
            r, g, b = data[at], data[at + 1], data[at + 2]
            if g > 200 and r < 40 and b < 40:
                continue
            if y >= neck_from and not in_collar((x - shift_x) / step, (y - shift_y) / step):
                if not any(inside(x, y, shape) for shape in head.front):
                    continue
                if head.bare and all(low <= c <= high for low, c, high in zip(head.bare[0], (r, g, b), head.bare[1])):
                    continue
            box = head.cloth
            own, worn = split_pixel(r, g, b, box is not None and box[0] <= x < box[2] and box[1] <= y < box[3])
            at = 4 * ((y - shift_y) * size[0] + x - shift_x)
            base[at:at + 4] = bytes(own)
            if cloth is not None:
                cloth[at:at + 4] = bytes(worn)

    def finish(pixels: bytearray) -> pygame.Surface:
        layer = pygame.image.frombuffer(bytes(pixels), size, "RGBA").premul_alpha()
        return _straight(pygame.transform.smoothscale(layer, HEAD_SIZE))

    return finish(base), finish(cloth) if cloth is not None else None


def _straight(picture: pygame.Surface) -> pygame.Surface:
    """A premultiplied picture with ordinary alpha again."""
    result = pygame.Surface(picture.get_size(), pygame.SRCALPHA)
    for y in range(picture.get_height()):
        for x in range(picture.get_width()):
            r, g, b, a = picture.get_at((x, y))
            if a > 3:
                result.set_at((x, y), (*(min(255, round(c * 255 / a)) for c in (r, g, b)), a))
    return result


def skin_tone(name: str, head: pygame.Surface) -> Color:
    """The face's most common skin color: what the arms are matched to."""
    if HEADS[name].skin is not None:
        return HEADS[name].skin
    counts: dict[Color, int] = {}
    for y in range(110, 250):
        for x in range(125, 235):
            r, g, b, a = head.get_at((x, y))
            if a > 250 and r > 70 and r >= g >= b and r - b > 14:
                key = (r // 12, g // 12, b // 12)
                counts[key] = counts.get(key, 0) + 1
    r, g, b = max(counts, key=lambda key: counts[key])
    return r * 12 + 6, g * 12 + 6, b * 12 + 6


# -- the bodies --------------------------------------------------------------------------

OUTLINE = (34, 24, 43)
TRIM, TRIM_LIGHT = (176, 131, 183), (216, 190, 220)


@dataclass(frozen=True)
class Body:
    """What one uniform needed, in art pixels of the 100x100 grid all sprites share."""

    head: tuple[int, int]  # the finished head's top left corner
    helmet: tuple[tuple[int, int, int, int], ...]  # boxes to clear: columns, then rows (ends excluded)
    shoulders: Points  # the jersey's top edge behind the neck, from left to right
    left: bool = False  # drawn facing left
    arm: tuple[tuple[int, int, int], ...] = ()  # what goes in front of the head: row, columns
    specks: Points = ()  # what the helmet left behind on nothing ...
    cloth_specks: Points = ()  # ... and on the jersey


BODIES = {
    "quarterback": Body((30, 2), ((38, 62, 0, 32), (47, 61, 32, 34), (46, 60, 34, 39)),
                        ((46, 32), (50, 31), (57, 31), (61, 33)),
                        arm=tuple((row, 0, 37) for row in range(42)), cloth_specks=((46, 33),)),
    "running_back": Body((29, 2), ((39, 62, 0, 29), (43, 62, 29, 32), (45, 61, 32, 34), (46, 60, 34, 39)),
                         ((43, 30), (47, 31), (57, 31), (61, 33)),
                         arm=tuple((row, 26, 48) for row in range(41, 54))),
    "wide_receiver": Body((27, 0), ((39, 61, 0, 24), (39, 60, 24, 31), (44, 58, 31, 32), (44, 57, 32, 33),
                                    (46, 53, 33, 34), (48, 51, 34, 35)),
                          ((44, 32), (49, 31), (57, 31)),
                          arm=((31, 58, 90), (32, 57, 90), (33, 53, 90), (34, 51, 90), (35, 48, 90),
                               *((row, 45, 90) for row in range(36, 42)), *((row, 60, 90) for row in range(31))),
                          specks=((43, 31),)),
    "lineman": Body((41, 8), ((51, 74, 0, 30), (52, 74, 30, 34), (54, 74, 34, 37), (55, 73, 37, 41), (57, 66, 41, 45)),
                    ((51, 31), (54, 33), (57, 36), (62, 39), (66, 40), (72, 41))),
    "defensive_line": Body((16, 6), ((25, 46, 0, 26), (25, 45, 26, 36), (25, 46, 36, 41), (39, 46, 33, 45)),
                           ((29, 41), (38, 38), (42, 34), (45, 31)), left=True, specks=((29, 41),)),
    "linebacker": Body((26, 2), ((35, 57, 0, 29), (35, 54, 29, 31), (35, 52, 31, 33), (38, 51, 33, 35), (42, 52, 33, 39)),
                       ((37, 33), (41, 32), (48, 31), (53, 30)), left=True),
    "cornerback": Body((22, 2), ((30, 53, 0, 30), (30, 49, 30, 32), (30, 47, 32, 34), (36, 47, 34, 40)),
                       ((35, 34), (40, 32), (45, 31), (49, 31)), left=True, specks=((33, 34),)),
    "defensive_back": Body((30, 2), ((39, 62, 0, 31), (47, 60, 31, 34), (46, 58, 34, 40)),
                           ((46, 31), (50, 30), (57, 31), (61, 33)),
                           specks=((60, 31), (61, 31)), cloth_specks=((46, 33), (45, 32), (46, 32), (44, 32))),
    "heisman": Body((29, 2), ((39, 62, 0, 31), (45, 61, 31, 33), (46, 60, 33, 39)),
                    ((44, 31), (50, 31), (57, 31), (61, 32)),
                    arm=tuple((row, 26, 46) for row in range(41, 53)), specks=((61, 31),)),
}


def head_corner(cells: tuple[int, int]) -> tuple[int, int]:
    """Where a finished head's corner goes on the 500x540 sprite."""
    return round(cells[0] * CELL - 145), round(cells[1] * CELL - 110)


def cell_rect(column: int, row: int) -> pygame.Rect:
    left, top = head_corner((column, row))
    right, bottom = head_corner((column + 1, row + 1))
    return pygame.Rect(left, top, right - left, bottom - top)


def _edge_row(shoulders: Points, column: int) -> int | None:
    for (c0, r0), (c1, r1) in zip(shoulders, shoulders[1:]):
        if c0 <= column <= c1:
            return round(r0 + (r1 - r0) * (column - c0) / (c1 - c0))
    return None


def _alpha(layer: pygame.Surface, rect: pygame.Rect) -> int:
    return layer.get_at(rect.center)[3] if layer.get_rect().collidepoint(rect.center) else 0


def _cloth_shade(primary: pygame.Surface) -> int:
    """The jersey's commonest shade."""
    shades = [0] * 256
    for y in range(200, 280, 3):
        for x in range(0, 500, 3):
            r, _g, _b, a = primary.get_at((x, y))
            shades[r] += a > 200
    return max(range(256), key=lambda shade: shades[shade])


ARM_LIGHT = 202  # the uniforms' lit skin shade


def _full_light(skin: pygame.Surface) -> pygame.Surface:
    """Arms whose lit shade is white, so tinting them gives exactly the face's color."""
    bright = skin.copy()
    for y in range(skin.get_height()):
        for x in range(skin.get_width()):
            r, _g, _b, a = skin.get_at((x, y))
            if a:
                bright.set_at((x, y), (_byte(r * 255 / ARM_LIGHT),) * 3 + (a,))
    return bright


def process_body(key: str, folder: Path = BODY_FOLDER) -> tuple[list[pygame.Surface], list[pygame.Surface] | None]:
    """The bare-headed body's four layers, and those of an arm in front of the head."""
    body = BODIES[key]
    layers = [pygame.image.load(folder / f"{key}_{layer}.png") for layer in LAYERS]
    base, primary, _secondary, skin = layers
    cloth = _cloth_shade(primary)
    cleared = {(column, row) for c0, c1, r0, r1 in body.helmet for column in range(c0, c1) for row in range(r0, r1)}

    front = None
    if body.arm:
        front = [pygame.Surface(base.get_size(), pygame.SRCALPHA) for _ in layers]
        shown = set()
        for cell in {(column, row) for row, c0, c1 in body.arm for column in range(c0, c1)} - cleared:
            rect = cell_rect(*cell)
            if _alpha(primary, rect) < 128 and (_alpha(base, rect) > 127 or _alpha(skin, rect) > 127):
                shown.add(cell)
                for source, target in zip(layers, front):
                    target.blit(source, rect, rect)
        for column, row in shown:
            if _alpha(skin, cell_rect(column, row)) > 127:
                for beside in ((column - 1, row), (column, row - 1)):
                    if beside in cleared:
                        front[0].fill((*OUTLINE, 255), cell_rect(*beside))

    for cell in (*cleared, *body.specks, *body.cloth_specks):
        for layer in layers:
            layer.fill(CLEAR, cell_rect(*cell))
    for cell in body.cloth_specks:
        primary.fill((cloth,) * 3 + (255,), cell_rect(*cell))
    for column, row in cleared:
        edge = _edge_row(body.shoulders, column)
        if edge is not None and row == edge:
            base.fill((*OUTLINE, 255), cell_rect(column, row))
        elif edge is not None and row > edge:
            primary.fill((cloth,) * 3 + (255,), cell_rect(column, row))

    def paint(column: int, row: int, color: Color | None) -> None:
        """A cell of the collar, given on the head: a color, or None for shaded cloth."""
        across = HEAD_CELLS[0] - 1 - column if body.left else column
        rect = cell_rect(across + body.head[0], row + body.head[1])
        if color is None and not _alpha(primary, rect):
            return
        for layer in layers:
            layer.fill(CLEAR, rect)
        if color is None:
            primary.fill((round(cloth * 0.72),) * 3 + (255,), rect)
        else:
            base.fill((*color, 255), rect)

    opening = {(column, row) for column in range(HEAD_CELLS[0]) for row in range(COLLAR_TOP - 1, HEAD_CELLS[1])
               if collar_reach(column + 0.5, row + 0.5) < 1}
    ring = {(column + dx, row + dy) for column, row in opening for dx, dy in ((-1, 0), (1, 0), (0, 1))} - opening
    shade = {(column + dx, row + dy) for column, row in ring for dx, dy in ((-1, 0), (1, 0), (0, 1))} - ring - opening
    for cell in shade:
        paint(*cell, None)
    for column, row in opening:
        paint(column, row, OUTLINE)
    for column, row in ring:
        paint(column, row, TRIM if column < 18 else TRIM_LIGHT)
    for group in (layers, front):
        if group is not None:
            group[3] = _full_light(group[3])
    return layers, front


# -- the helmets --------------------------------------------------------------------------

# Each helmet's middle, in art pixels, and whether its sprite faces left.
HELMETS = {
    "quarterback": (50.8, 23.7), "running_back": (50.1, 23.7), "wide_receiver": (49.7, 23.4),
    "lineman": (62.1, 29.7), "defensive_line": (35.4, 28.1), "linebacker": (46.5, 23.7),
    "cornerback": (41.5, 23.7), "defensive_back": (50.5, 23.7), "heisman": (50.4, 23.7),
}
SILVER, SILVER_DARK = (232, 238, 246), (176, 188, 204)
GOLD, GOLD_DARK = (255, 204, 58), (214, 150, 30)
GEAR_EDGE = (20, 15, 28)
STAR = ("...#...", "...#...", "#######", ".#####.", "..###..", ".##.##.", ".#...#.")
STAR_PLACE = (-5, -3)  # its middle from the helmet's, on a sprite facing right


def process_helmet(key: str, folder: Path = BODY_FOLDER) -> dict[str, pygame.Surface]:
    """``shell`` (tinted in the team's color) covers the drawn stripe for a plain helmet;
    ``rare`` and ``very_rare`` go over that: a stripe with a dark edge, and the star."""
    base, primary, secondary, _skin = (pygame.image.load(folder / f"{key}_{layer}.png") for layer in LAYERS)
    middle, left = HELMETS[key], BODIES[key].left
    columns = range(round(middle[0]) - 10, round(middle[0]) + 11)

    def trim(column: int, row: int) -> bool:
        rect = cell_rect(column, row)
        r, g, b, a = base.get_at(rect.center) if base.get_rect().collidepoint(rect.center) else CLEAR
        return a > 127 and r > 140 and b > 140

    top = next(row for row in range(14, 30) if any(_alpha(primary, cell_rect(c, row)) > 127 for c in columns))
    brim = next(row for row in range(top + 3, 40) if sum(trim(column, row) for column in columns) >= 8)
    painted = {(column, row) for row in range(top, brim) for column in columns
               if trim(column, row) or _alpha(secondary, cell_rect(column, row)) > 127}
    gear = {name: pygame.Surface(base.get_size(), pygame.SRCALPHA) for name in ("shell", "rare", "very_rare")}
    cloth = _cloth_shade(primary)
    for row in range(top, brim):
        across = [column for column, painted_row in painted if painted_row == row]
        if across:  # a little more than the stripe, whose edges are soft
            rect = cell_rect(min(across), row).union(cell_rect(max(across), row)).inflate(6, 4)
            rect.top = max(rect.top, cell_rect(0, top).top)
            gear["shell"].fill((cloth,) * 3 + (255,), rect)
    stripe, edge = {}, set()
    for row in range(top, brim):
        found = [c for c in columns if _alpha(secondary, cell_rect(c, row)) > 127]
        if not found:
            continue
        start = max(found) - 2 if not left else min(found)
        for column in range(start, start + 3):
            stripe[column, row] = column == (start if not left else start + 2)
        edge |= {(start - 1, row), (start + 3, row)}
    mx, my = round(middle[0]) + (-STAR_PLACE[0] if left else STAR_PLACE[0]), round(middle[1]) + STAR_PLACE[1]
    star = {(mx - 3 + x, my - 3 + y) for y, line in enumerate(STAR) for x, dot in enumerate(line) if dot == "#"}
    around = {(x + dx, y + dy) for x, y in star for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))} - star
    for name, bright, dark in (("rare", SILVER, SILVER_DARK), ("very_rare", GOLD, GOLD_DARK)):
        for cell in edge - set(stripe):
            gear[name].fill(GEAR_EDGE, cell_rect(*cell))
        for cell, shaded in stripe.items():
            gear[name].fill(dark if shaded else bright, cell_rect(*cell))
    for cell in around:
        gear["very_rare"].fill(GEAR_EDGE, cell_rect(*cell))
    for cell in star:
        gear["very_rare"].fill(GOLD, cell_rect(*cell))
    return gear


CANVAS, ORIGIN = (560, 650), (30, 110)  # the game's picture, and the uniform's corner on it


def process_shape(key: str, folder: Path = BODY_FOLDER, heads: Path = HEAD_OUTPUT) -> pygame.Surface:
    """Everything a player in this pose may cover, whatever his head or helmet: only its
    alpha counts. The game lays its cards out around it."""
    body, names = BODIES[key], tuple(HEADS)
    defense = body.left or key == "defensive_back"
    alphas = [(pygame.image.load(folder / f"{key}_{part}{layer}.png"), ORIGIN)
              for part in ("", "bare_") for layer in LAYERS]
    place = tuple(a + b for a, b in zip(ORIGIN, head_corner(body.head)))
    for name in names[10:] if defense else names[:10]:
        for path in heads.glob(f"{name}*.png"):
            head = pygame.image.load(path)
            alphas.append((pygame.transform.flip(head, True, False) if body.left else head, place))
    shape = pygame.Surface(CANVAS, pygame.SRCALPHA)
    for picture, corner in alphas:
        shape.blit(picture, corner)
    shape.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    return shape


def save_layers(layers: list[pygame.Surface], name: str, output: Path) -> None:
    for layer, kind in zip(layers, LAYERS):
        pygame.image.save(layer, output / f"{name}_{kind}.png")


def build_head(name: str, output: Path = HEAD_OUTPUT) -> Color:
    """Writes one head's files and returns the skin tone for ``perk_heads.py``."""
    output.mkdir(parents=True, exist_ok=True)
    head, cloth = process_head(name)
    pygame.image.save(head, output / f"{name}.png")
    if cloth is not None:
        pygame.image.save(cloth, output / f"{name}_cloth.png")
    return skin_tone(name, head)


def build_body(key: str, output: Path = BODY_FOLDER) -> None:
    layers, front = process_body(key)
    save_layers(layers, f"{key}_bare", output)
    if front is not None:
        save_layers(front, f"{key}_front", output)
    for name, layer in process_helmet(key).items():
        pygame.image.save(layer, output / f"{key}_{name}.png")


def build_shape(key: str, output: Path = BODY_FOLDER) -> None:
    pygame.image.save(process_shape(key), output / f"{key}_shape.png")


