"""The 20 perk heads, each cut from its picture into a smooth head and a neck
(``process_perk_heads.py``). Everything measured here is in the picture's own pixels, 1024 a side."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import pygame

from arcade_bodies import Points, inside
from arcade_paint import SCALE, Art, Color, Paint, plain, seen, shade, soft_edge, split, with_alpha

SOURCES = Path(__file__).resolve().parents[1] / "docs/art-sources/perk-heads"
PICTURE = 1024
DOT = 15  # a head picture's pixels in one of its own art pixels, "dots"
DOTS = 69  # dots across a picture
MARGIN = 4  # empty dots around a finished head
GRID = 86  # dots across a finished head
SIZE = 0.318 * 0.95 / 7.68 * SCALE  # a picture's pixel on a finished player
EYES = (600, 605)  # between the eyes, on the template

Dots = dict[tuple[int, int], Paint]


@dataclass(frozen=True)
class Head:
    """What one picture needed."""

    skin: Color  # the face's tone: his neck and arms get it too
    jaw: Points  # the jaw line, ear to chin: skin below it is neck
    nape: tuple[int, int]  # where the back of the head turns into the neck
    ear: int = 710  # how far down the head reaches, left of the jaw line
    chin: int = 895
    start: tuple[int, int] = (332, 690)  # where a curved neck leaves the skull
    eyes: tuple[int, int] = EYES
    scale: float = 1.0
    front: tuple[Points, ...] = ()  # hair, beards, and chains below the jaw
    bare: tuple[Color, Color] | None = None  # skin colors inside ``front`` that are neck
    hair: Callable[[int, int, Color], bool] = field(default=lambda x, y, color: False)  # more that isn't neck
    cloth: tuple[int, int, int, int] | None = None  # where magenta is cloth in the team's color
    chain: tuple[Color, Color] | None = None  # beads drawn on the jersey instead of the picture's chain
    stray: Callable[[int, int, Color], bool] = field(default=lambda x, y, color: False)  # in the picture, not on him
    beard_end: Callable[[int, int], float] | None = None  # a ragged lower edge, by x and dot column
    square_back: tuple[int, int, int, int] | None = None  # a corner to round off: x, y, to x, y


HEADS = {
    "bulldozer": Head(
        (162, 90, 54), ((345, 860), (400, 935), (465, 965), (540, 976), (840, 976)), (292, 720), ear=770, chin=885,
        start=(305, 690), eyes=(600, 577),
        front=(((330, 690), (330, 870), (375, 905), (405, 935), (465, 962), (540, 976), (660, 976), (735, 962),
                (780, 935), (830, 905), (830, 690)),),
        beard_end=lambda x, dot: 968 - ((x - 590) / 215) ** 2 * 75 - (dot * 7) % 4 * 9, square_back=(256, 470, 352, 765)),
    "sky_high": Head(
        (234, 150, 102), ((385, 790), (430, 835), (500, 875), (560, 892), (700, 892)), (312, 715), start=(330, 690)),
    "broken_record": Head(
        (210, 126, 78), ((395, 790), (440, 850), (510, 885), (560, 892), (700, 892)), (325, 800), ear=765),
    "wild_card": Head(
        (238, 222, 206), ((405, 780), (470, 850), (540, 892), (600, 908), (700, 908)), (362, 800), ear=720, chin=905,
        start=(385, 700), eyes=(600, 590), hair=lambda x, y, c: c[2] > c[0] + 15),
    "spark_plug": Head(
        (246, 198, 138), ((390, 790), (430, 830), (500, 870), (560, 903), (700, 903)), (348, 745), ear=720,
        hair=lambda x, y, c: 700 < y < 875 and x < 395 and c[0] > 200 and c[2] < 110),
    "moneybags": Head(
        (234, 174, 114), ((400, 790), (440, 835), (500, 870), (570, 890), (700, 890)), (328, 700),
        front=(((260, 780), (330, 780), (335, 850), (360, 880), (442, 976), (260, 976)),
               ((640, 895), (655, 976), (705, 976), (690, 895))),
        chain=((255, 216, 92), (186, 116, 22))),
    "clock_killer": Head(
        (162, 90, 54), ((380, 780), (400, 830), (450, 870), (520, 905), (600, 915), (720, 915)), (312, 715), ear=715,
        front=(((380, 700), (755, 700), (740, 920), (560, 920), (380, 800)),)),
    "clutch": Head(
        (234, 150, 78), ((395, 780), (430, 840), (490, 885), (560, 897), (700, 897)), (335, 800),
        front=(((140, 690), (345, 690), (345, 840), (378, 870), (378, 925), (345, 935), (345, 976), (140, 976)),
               ((648, 690), (790, 690), (790, 976), (648, 976))),
        bare=((140, 60, 20), (255, 200, 140)), cloth=(10, 390, 745, 760)),
    "iron_man": Head(
        (198, 114, 66), ((390, 790), (430, 840), (480, 880), (560, 895), (740, 895)), (322, 740),
        front=(((230, 740), (335, 740), (350, 850), (400, 905), (440, 960), (440, 976), (230, 976)),
               ((645, 890), (715, 890), (715, 976), (645, 976))),
        chain=((214, 220, 230), (104, 110, 128))),
    "home_run": Head(
        (174, 90, 54), ((395, 790), (430, 830), (500, 880), (570, 903), (650, 913), (700, 913)), (320, 740), ear=720,
        hair=lambda x, y, c: x < 330 and c[0] > 150 and c[1] < 70),
    "brick_wall": Head(
        (240, 150, 128), ((365, 850), (430, 895), (500, 928), (740, 928)), (290, 700), chin=920, start=(322, 650),
        front=(((370, 700), (755, 700), (755, 935), (480, 935), (370, 830)),), square_back=(272, 520, 350, 735)),
    "no_fly": Head(
        (126, 66, 42), ((405, 730), (440, 780), (520, 822), (600, 838), (700, 838)), (330, 700), ear=700, chin=838,
        start=(350, 640), eyes=(620, 505), scale=0.95,
        front=(((80, 0), (345, 690), (350, 800), (385, 860), (408, 930), (395, 976), (80, 976)),
               ((648, 690), (800, 690), (800, 976), (648, 976))),
        bare=((80, 35, 15), (150, 100, 70))),
    "stubborn": Head(
        (222, 138, 78), ((380, 820), (420, 870), (480, 900), (560, 908), (700, 908)), (312, 690), start=(332, 640)),
    "shapeshifter": Head(
        (246, 162, 114), ((400, 790), (430, 830), (490, 870), (540, 890), (700, 890)), (320, 850),
        front=(((200, 600), (395, 600), (395, 890), (200, 890)), ((690, 600), (835, 600), (835, 890), (690, 890)))),
    "pickpocket": Head(
        (246, 222, 186), ((405, 750), (440, 810), (500, 850), (560, 890), (620, 920), (690, 945)), (345, 800), chin=905,
        front=(((585, 800), (692, 800), (692, 950), (603, 950)),), cloth=(255, 235, 760, 640),
        hair=lambda x, y, c: sum(c) < 230 and y < 830 and x < 370),
    "bounty_hunter": Head(
        (224, 134, 92), ((395, 780), (430, 830), (500, 880), (560, 897), (700, 897)), (320, 860),
        front=(((200, 690), (370, 690), (370, 880), (392, 900), (392, 935), (200, 935)),
               ((650, 690), (785, 690), (785, 960), (650, 960)))),
    "closer": Head(
        (150, 78, 42), ((395, 790), (430, 830), (500, 880), (560, 903), (700, 903)), (318, 690), start=(332, 640),
        front=(((515, 700), (710, 700), (710, 905), (515, 905)),)),
    "last_stand": Head(
        (210, 138, 102), ((395, 770), (430, 840), (490, 885), (505, 976), (840, 976)), (270, 810), ear=740, chin=850,
        start=(300, 690), eyes=(645, 487), scale=0.87,
        front=(((390, 600), (395, 800), (460, 870), (505, 950), (505, 976), (840, 976), (840, 600)),
               ((90, 0), (345, 700), (345, 810), (90, 810))),
        bare=((130, 60, 40), (255, 190, 150)),  # and the neck under his beard and behind his hair:
        stray=lambda x, y, c: c[0] > c[2] + 25 and (y > 910 or (y > 790 and x < 425) or (y > 740 and x < 300))),
    "bruiser": Head(
        (234, 162, 102), ((385, 790), (430, 845), (500, 885), (560, 897), (700, 897)), (318, 690), start=(332, 640)),
    "ball_hawk": Head(
        (222, 150, 78), ((400, 770), (430, 830), (500, 870), (560, 903), (700, 903)), (340, 800), eyes=(600, 592),
        front=(((90, 0), (365, 690), (350, 850), (340, 890), (322, 935), (90, 935)),),
        hair=lambda x, y, c: sum(c) < 240 and y < 930 and x < 390),
}


def _jaw_at(head: Head, x: int) -> float | None:
    for (x0, y0), (x1, y1) in zip(head.jaw, head.jaw[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return head.jaw[-1][1] if x > head.jaw[-1][0] else None


def _middle(dot: int) -> int:
    return min(PICTURE - 1, dot * DOT + 7)


def _past_corner(head: Head, x: int, y: int) -> bool:
    if head.square_back is None:
        return False
    x0, y0, x1, y1 = head.square_back
    if not y0 < y <= y1 + 20:
        return False
    along = min(1.0, (y - y0) / (y1 - y0))
    return x < x0 + (x1 - x0) * (1 - math.sqrt(1 - along * along)) ** 0.8


def split_head(name: str, folder: Path = SOURCES) -> tuple[Dots, Dots]:
    """The head's dots, and the neck's under it."""
    head = HEADS[name]
    source = pygame.image.load(folder / f"{name}.png")
    if source.get_size() != (PICTURE, PICTURE):
        source = pygame.transform.smoothscale(source, (PICTURE, PICTURE))
    lean = (head.eyes[0] - EYES[0]) * 0.5
    bottom = head.chin + 60

    def back(y: int) -> float:
        """The back of the neck: it tucks in under the skull."""
        if y <= head.nape[1]:
            return -99
        along = min(1.0, (y - head.nape[1]) / (bottom - head.nape[1]))
        return head.nape[0] + (392 + lean - head.nape[0]) * math.sin(along * math.pi / 2)

    def hangs(x: int, y: int) -> bool:
        return any(inside(x, y, shape) for shape in head.front)

    face: Dots = {}
    neck: dict[tuple[int, int], Paint | None] = {}
    for row in range(DOTS):
        for column in range(DOTS):
            x, y = _middle(column), _middle(row)
            color = tuple(source.get_at((x, y)))[:3]
            r, g, b = color
            if g > 150 and r < 110 and b < 110:
                continue  # the green around the picture
            if head.stray(x, y, color):
                continue
            color = (r, min(g, max(r, b)), b)  # and what of it got into the edges
            paint = plain(color)
            box = head.cloth
            if (box and box[0] <= x < box[2] and box[1] <= y < box[3]
                    and min(r, b) > 1.35 * g + 12 and b > 0.6 * r):
                paint = (0.0, 0.0, 0.0, max(r, b) / 255, 0.0, 0.0)
                color = seen(paint)
            skin = head.bare is not None and all(low <= c <= high for low, c, high in zip(head.bare[0], color, head.bare[1]))
            hair = (hangs(x, y) and head.chain is None and not skin) or head.hair(x, y, color)
            jaw = _jaw_at(head, x)
            if hair or y <= (head.ear if jaw is None else jaw):
                if _past_corner(head, x, y) or (head.beard_end and y > 850 and y > head.beard_end(x, column)):
                    continue
                face[column, row] = paint
            else:
                neck[column, row] = None if head.chain and hangs(x, y) else paint

    # The neck goes on under the jaw, where a chain was, and further down.
    for row in range(40, GRID - MARGIN):
        found = [(column, neck[column, row]) for column in range(DOTS) if neck.get((column, row))]
        if row * DOT + 7 > 965 or not found:
            if row * DOT + 7 > 900:
                for column in range(DOTS):
                    if (column, row - 1) in neck:
                        neck[column, row] = neck[column, row - 1]
            continue
        first = found[0][0]
        for column in range(int(back(row * DOT + 7) // DOT) if row * DOT + 7 > head.nape[1] else first, 46):
            if not neck.get((column, row)):
                paint = min(found, key=lambda near: abs(near[0] - column))[1]
                neck[column, row] = paint if column < first else shade(paint, 0.8)
    throat = 645 + (head.eyes[0] - EYES[0]) * 0.7
    neck = {(column, row): paint for (column, row), paint in neck.items()
            if paint and back(row * DOT + 7) <= column * DOT + 7 < throat}
    for column, row in list(neck):  # no old outlines left in the middle of the neck
        if sum(seen(neck[column, row])) < 110:
            beside = neck.get((column + 1, row)) or neck.get((column - 1, row))
            if beside and sum(seen(beside)) > 110:
                neck[column, row] = beside
    for part in (neck, face):  # a dark line down the back
        for column, row in [spot for spot in part if (spot[0] - 1, spot[1]) not in part]:
            if (row * DOT + 7 > head.nape[1] and sum(seen(part[column, row])) > 150
                    and (part is neck or (not hangs(column * DOT + 7, row * DOT + 7) and (column - 1, row) not in neck))):
                part[column, row] = shade(part[column, row], 0.4)
    if head.square_back:
        for column, row in [spot for spot in face if (spot[0] - 1, spot[1]) not in face and 520 < spot[1] * DOT < 760]:
            face[column, row] = plain((30, 14, 16))
    _drop_scraps(face)
    return face, neck


def _drop_scraps(dots: Dots, smallest: int = 14) -> None:
    left = set(dots)
    while left:
        piece = [left.pop()]
        for x, y in piece:
            for spot in ((x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                if spot in left:
                    left.remove(spot)
                    piece.append(spot)
        if len(piece) < smallest:
            for spot in piece:
                del dots[spot]


def _twice(size: int, dots: Dots) -> tuple[int, Dots]:
    """Scale2x, which rounds steps into slopes, also joining colors that are only alike."""
    looks = {paint: seen(paint) for paint in set(dots.values())}

    def alike(one: Paint, other: Paint) -> bool:
        return sum(abs(a - b) for a, b in zip(looks[one], looks[other])) < 54

    bigger: Dots = {}
    for (x, y), own in dots.items():
        if not (0 <= x < size and 0 <= y < size):
            continue
        up, right = dots.get((x, y - 1), own), dots.get((x + 1, y), own)
        left, down = dots.get((x - 1, y), own), dots.get((x, y + 1), own)
        up_right, up_left = alike(up, right), alike(up, left)
        down_right, down_left = alike(down, right), alike(down, left)
        bigger[2 * x, 2 * y] = up if up_left and not down_left and not up_right else own
        bigger[2 * x + 1, 2 * y] = right if up_right and not up_left and not down_right else own
        bigger[2 * x, 2 * y + 1] = left if down_left and not down_right and not up_left else own
        bigger[2 * x + 1, 2 * y + 1] = down if down_right and not up_right and not down_left else own
    return 2 * size, bigger


def smooth_dots(dots: Dots, scale: float, roundness: float) -> Art:
    """The dots at their finished size, with smooth steps and a rounded, soft outline."""
    full = dict(dots)
    for _ring in range(3):  # colors past the outline, so it doesn't darken
        for (x, y), paint in list(full.items()):
            for beside in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                full.setdefault(beside, shade(paint, 0.85))
    size, big = _twice(GRID, {(x + MARGIN, y + MARGIN): paint for (x, y), paint in full.items()})
    size, big = _twice(size, big)
    art = Art(pygame.Surface((size, size)), pygame.Surface((size, size)))
    for spot, paint in big.items():
        for half, color in zip(art.halves(), split(paint)):
            half.set_at(spot, color)
    side = round(GRID * DOT * scale)
    mask = pygame.Surface((GRID, GRID))
    for x, y in dots:
        mask.set_at((x + MARGIN, y + MARGIN), (255, 255, 255))
    alpha = soft_edge(pygame.transform.smoothscale(mask, (side, side)), max(1, round(DOT * scale * roundness)))
    return art.each(lambda half: with_alpha(
        pygame.transform.smoothscale(pygame.transform.gaussian_blur(half, 1), (side, side)), alpha))


@lru_cache(maxsize=None)
def head_and_neck(name: str) -> tuple[Art, Art, float]:
    """The finished head, his own neck (for upright poses), and their scale."""
    scale = SIZE * HEADS[name].scale
    face, neck = split_head(name)
    return smooth_dots(face, scale, 0.62), smooth_dots(neck, scale, 0.8), scale
