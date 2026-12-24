"""The coach upgrades' pictures and Bye Week's: solid shapes with a light edge, a shaded
edge, and a dark outline, drawn once at 4 times the size and shrunk, so the big shop
picture and the small owned-coach picture are both sharp. Coordinates are on a 72 x 72
square. (The head coaches' portraits are ``coach_art.py``.)"""

import math
from functools import lru_cache

import pygame

from src.ui.style import (
    UPGRADE_ART_BLADE,
    UPGRADE_ART_BLADE_SHADE,
    UPGRADE_ART_BLUE,
    UPGRADE_ART_BRICKS,
    UPGRADE_ART_CALENDAR_DAY,
    UPGRADE_ART_CHEST_DARK,
    UPGRADE_ART_CHEST_FRONT,
    UPGRADE_ART_CHEST_LINE,
    UPGRADE_ART_FRAME,
    UPGRADE_ART_GOLD,
    UPGRADE_ART_GREEN,
    UPGRADE_ART_GRIP,
    UPGRADE_ART_INK,
    UPGRADE_ART_IRON,
    UPGRADE_ART_LEATHER,
    UPGRADE_ART_LIME,
    UPGRADE_ART_LUNG,
    UPGRADE_ART_LUNG_LINE,
    UPGRADE_ART_MORTAR,
    UPGRADE_ART_ORANGE,
    UPGRADE_ART_PAPER,
    UPGRADE_ART_PLUM,
    UPGRADE_ART_RED,
    UPGRADE_ART_REEL_HOLE,
    UPGRADE_ART_RIVET,
    UPGRADE_ART_SHADE,
    UPGRADE_ART_SHINE,
    UPGRADE_ART_SIGN_EDGE,
    UPGRADE_ART_SKY,
    UPGRADE_ART_SPINE,
    UPGRADE_ART_STEEL,
    UPGRADE_ART_TEAL,
    UPGRADE_ART_WEDGE,
    UPGRADE_ART_WHITE,
    UPGRADE_ART_WOOD,
)

Q = 4
SIDE = 72 * Q


def mix(a, b, t):
    return tuple(int(p + (q - p) * t) for p, q in zip(a, b))


def rot(points, degrees, cx, cy):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [(cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c) for x, y in points]


def box(x, y, w, h, r=0):
    return ("box", x, y, w, h, r)


def oval(x, y, w, h):
    return ("oval", x, y, w, h)


def disc(cx, cy, r):
    return ("oval", cx - r, cy - r, 2 * r, 2 * r)


def poly(*points):
    return ("poly", points)


def line(width, *points):
    return ("line", width, points)


def cut(shape):
    return ("cut", shape)


def bezier(a, b, c, n=16):
    return [tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * r for p, q, r in zip(a, b, c))
            for t in (i / n for i in range(n + 1))]


def stamp(surface, shape, color):
    kind = shape[0]
    if kind == "cut":
        return stamp(surface, shape[1], (0, 0, 0, 0))
    if kind == "box":
        x, y, w, h, r = (round(v * Q) for v in shape[1:])
        pygame.draw.rect(surface, color, (x, y, w, h), border_radius=r)
    elif kind == "oval":
        pygame.draw.ellipse(surface, color, tuple(round(v * Q) for v in shape[1:]))
    elif kind == "poly":
        pygame.draw.polygon(surface, color, [(x * Q, y * Q) for x, y in shape[1]])
    else:
        r = shape[1] * Q / 2
        for (x0, y0), (x1, y1) in zip(shape[2], shape[2][1:]):
            n = max(1, int(math.dist((x0, y0), (x1, y1)) * Q / 2))
            for i in range(n + 1):
                pygame.draw.circle(surface, color, ((x0 + (x1 - x0) * i / n) * Q, (y0 + (y1 - y0) * i / n) * Q), r)


class Art:
    def __init__(self):
        self.s = pygame.Surface((SIDE, SIDE), pygame.SRCALPHA)

    def part(self, color, *shapes, edge=2, rim=2.2, inside=None):
        """A solid piece: outline, base color, light from the top left."""
        layer = pygame.Surface((SIDE, SIDE), pygame.SRCALPHA)
        for shape in shapes:
            stamp(layer, shape, (*color, 255))
        mask = pygame.mask.from_surface(layer)
        if inside is not None:
            mask = mask.overlap_mask(inside, (0, 0))
        if edge:
            ink = mask.to_surface(setcolor=UPGRADE_ART_INK, unsetcolor=(0, 0, 0, 0))
            r = edge * Q
            for i in range(20):
                a = i * math.pi / 10
                self.s.blit(ink, (round(r * math.cos(a)), round(r * math.sin(a))))
        self.s.blit(mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0)), (0, 0))
        if rim:
            k = round(rim * Q)
            for d, tone in ((-k, mix(color, UPGRADE_ART_SHADE, 0.34)), (k, mix(color, UPGRADE_ART_WHITE, 0.45))):
                band = mask.copy()
                band.erase(mask, (d, d))
                self.s.blit(band.to_surface(setcolor=tone, unsetcolor=(0, 0, 0, 0)), (0, 0))
        return mask

    def flat(self, color, *shapes, inside=None):
        return self.part(color, *shapes, edge=0, rim=0, inside=inside)


GLYPHS = {
    "4": [(6, 0), (0, 9), (0, 11), (10, 11)], "1": [(2, 3), (5, 0), (5, 14)],
    "W": [(0, 0), (2.5, 14), (5, 5), (7.5, 14), (10, 0)], "8": None,
}


def glyph(a, ch, x, y, h, color, width):
    k = h / 14
    if ch == "8":
        a.flat(color, disc(x + 5 * k, y + 3.6 * k, 4.4 * k), disc(x + 5 * k, y + 10 * k, 5 * k),
               cut(disc(x + 5 * k, y + 3.6 * k, 1.7 * k)), cut(disc(x + 5 * k, y + 10 * k, 2.1 * k)))
        return
    a.flat(color, line(width, *[(x + p * k, y + q * k) for p, q in GLYPHS[ch]]))
    if ch == "4":
        a.flat(color, line(width, (x + 7 * k, y + 5 * k), (x + 7 * k, y + 14 * k)))
    if ch == "1":
        a.flat(color, line(width, (x + 2 * k, y + 14 * k), (x + 8 * k, y + 14 * k)))


def football(a, cx, cy, w, h, angle=0):
    top = bezier((cx - w / 2, cy), (cx, cy - h), (cx + w / 2, cy))
    shape = rot(top + bezier((cx + w / 2, cy), (cx, cy + h), (cx - w / 2, cy)), angle, cx, cy)
    m = a.part(UPGRADE_ART_LEATHER, poly(*shape))
    for d in (-1, 1):
        a.flat(UPGRADE_ART_WHITE, line(w * 0.055, *rot([(cx + d * w * 0.31, cy - h), (cx + d * w * 0.31, cy + h)], angle, cx, cy)), inside=m)
    a.flat(UPGRADE_ART_WHITE, line(w * 0.05, *rot([(cx - w * 0.17, cy), (cx + w * 0.17, cy)], angle, cx, cy)))
    for i in range(-1, 2):
        a.flat(UPGRADE_ART_WHITE, line(w * 0.045, *rot([(cx + i * w * 0.12, cy - h * 0.13), (cx + i * w * 0.12, cy + h * 0.13)], angle, cx, cy)))


def arrow(a, color, x, top, bottom, w, shaft):
    a.part(color, poly((x, top), (x + w / 2, top + w * 0.6), (x + shaft / 2, top + w * 0.6), (x + shaft / 2, bottom),
                       (x - shaft / 2, bottom), (x - shaft / 2, top + w * 0.6), (x - w / 2, top + w * 0.6)))


def two_minute(a):
    a.part(UPGRADE_ART_STEEL, box(31, 4, 10, 10, 2))
    a.part(UPGRADE_ART_RED, box(28, 3, 16, 6, 2))
    a.part(UPGRADE_ART_STEEL, poly(*rot([(33, 8), (39, 8), (39, 14), (33, 14)], 42, 36, 40)))
    a.part(UPGRADE_ART_STEEL, disc(36, 40, 26), rim=3)
    a.part(UPGRADE_ART_PAPER, disc(36, 40, 20), edge=1.5, rim=0)
    a.flat(UPGRADE_ART_WEDGE, poly((36, 40), *[(36 + 18 * math.sin(t / 10), 40 - 18 * math.cos(t / 10)) for t in range(0, 17)]))
    for i in range(12):
        t = i * math.pi / 6
        r = 13.5 if i % 3 == 0 else 15.5
        a.flat(UPGRADE_ART_INK, line(2 if i % 3 == 0 else 1.2, (36 + r * math.sin(t), 40 - r * math.cos(t)), (36 + 17.5 * math.sin(t), 40 - 17.5 * math.cos(t))))
    a.flat(UPGRADE_ART_INK, line(3, (36, 40), (36, 26)))
    a.flat(UPGRADE_ART_RED, line(2.6, (36, 40), (47, 40)))
    a.flat(UPGRADE_ART_RED, disc(36, 40, 3.4))


def film(a):
    a.part(UPGRADE_ART_IRON, poly((34, 48), (68, 48), (68, 65), (30, 65)))
    for x in range(33, 68, 7):
        a.flat(UPGRADE_ART_WHITE, box(x, 50, 3.4, 2.6, .6), box(x, 60.4, 3.4, 2.6, .6))
    for x in (35, 46, 57):
        a.flat(UPGRADE_ART_FRAME, box(x, 54, 9, 5))
    a.part(UPGRADE_ART_STEEL, disc(28, 31, 25), rim=3)
    for i in range(5):
        t = i * math.tau / 5
        a.part(UPGRADE_ART_REEL_HOLE, disc(28 + 14.5 * math.sin(t), 31 - 14.5 * math.cos(t), 5.8), edge=0, rim=0)
    a.part(UPGRADE_ART_RED, disc(28, 31, 4.6), edge=1.2, rim=1)


def dumbbell(a):
    r = lambda x, y, w, h: poly(*rot([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], -28, 36, 36))
    a.part(UPGRADE_ART_STEEL, r(4, 32, 64, 8))
    for i in range(27, 46, 4):
        a.flat(UPGRADE_ART_IRON, r(i, 33.5, 1.4, 5))
    for x, w, h, c in ((8, 6, 24, UPGRADE_ART_IRON), (15, 8, 38, UPGRADE_ART_RED), (49, 8, 38, UPGRADE_ART_RED), (58, 6, 24, UPGRADE_ART_IRON)):
        a.part(c, r(x, 36 - h / 2, w, h))


def lungs(a):
    left = bezier((31, 20), (8, 16), (6, 50)) + bezier((6, 50), (7, 68), (22, 60)) + bezier((22, 60), (33, 56), (32, 44))
    a.part(UPGRADE_ART_LUNG, poly(*left), rim=3)
    a.part(UPGRADE_ART_LUNG, poly(*[(72 - x, y) for x, y in left]), rim=3)
    for flip in (0, 1):
        f = (lambda p: [(72 - x, y) for x, y in p]) if flip else (lambda p: p)
        for p in ([(27, 32), (18, 40), (15, 52)], [(20, 38), (12, 42)], [(17, 45), (24, 53)]):
            a.flat(UPGRADE_ART_LUNG_LINE, line(2.2, *f(p)))
        for q in ((13, 27), (24, 57)):
            a.part(UPGRADE_ART_STEEL, disc(*f([q])[0], 2.2), edge=.8, rim=.7)
    a.part(UPGRADE_ART_STEEL, line(7, (36, 6), (36, 24)), line(6, (36, 23), (27, 32)), line(6, (36, 23), (45, 32)))
    for y in (8, 13, 18):
        a.flat(UPGRADE_ART_IRON, line(1.4, (33.4, y), (38.6, y)))


def fourth(a):
    a.part(UPGRADE_ART_STEEL, box(33, 48, 6, 21, 1))
    a.part(UPGRADE_ART_IRON, box(25, 65, 22, 5, 2))
    a.part(UPGRADE_ART_ORANGE, box(12, 4, 48, 46, 6), rim=3)
    a.flat(UPGRADE_ART_SIGN_EDGE, box(16, 8, 40, 38, 3), cut(box(17.6, 9.6, 36.8, 34.8, 2)))
    glyph(a, "4", 24, 12, 29, UPGRADE_ART_INK, 6)


def special(a):
    football(a, 29, 29, 44, 27, -68)
    a.part(UPGRADE_ART_ORANGE, poly((20, 50), (40, 50), (36, 58), (45, 66), (13, 66), (23, 58)))
    for y, x, w in ((16, 47, 20), (30, 50, 16), (44, 46, 12)):
        a.part(UPGRADE_ART_GOLD, box(x, y, w, 4.6, 2.3), edge=1.4, rim=1)


def board(a):
    a.part(UPGRADE_ART_WOOD, box(9, 10, 54, 57, 5), rim=3)
    a.part(UPGRADE_ART_PAPER, box(14, 17, 44, 45, 1), edge=0, rim=1.2)
    a.part(UPGRADE_ART_STEEL, box(24, 5, 24, 11, 3))
    a.flat(UPGRADE_ART_IRON, disc(36, 10, 2))
    for x, y in ((22, 27), (38, 27)):
        a.flat(UPGRADE_ART_RED, line(3, (x - 4, y - 4), (x + 4, y + 4)), line(3, (x + 4, y - 4), (x - 4, y + 4)))
    a.flat(UPGRADE_ART_BLUE, disc(22, 51, 5.6), cut(disc(22, 51, 2.8)))
    a.flat(UPGRADE_ART_INK, line(2.6, (30, 51), *bezier((38, 51), (50, 51), (50, 40)), (50, 27)))
    a.flat(UPGRADE_ART_INK, poly((50, 19.5), (55.5, 28), (44.5, 28)))


def tempo(a):
    for x in (6, 34):
        a.part(UPGRADE_ART_LIME, poly((x, 14), (x + 32, 36), (x, 58), (x, 14)), rim=3.4)
    for y, w in ((24, 9), (36, 14), (48, 9)):
        a.flat(UPGRADE_ART_WHITE, line(2, (9, y), (9 + w, y)))


def vertical(a):
    arrow(a, UPGRADE_ART_SKY, 51, 5, 66, 30, 12)
    for i, (x, y) in enumerate(((9, 62), (15, 66), (5, 54))):
        a.flat(UPGRADE_ART_WHITE, line(2.2, (x, y), (x + 6, y - 9)))
    football(a, 26, 36, 42, 25, -52)


def lock(a):
    a.part(UPGRADE_ART_STEEL, disc(36, 24, 18), box(18, 24, 36, 14), cut(disc(36, 24, 10.5)), cut(box(25.5, 24, 21, 20)))
    a.part(UPGRADE_ART_GOLD, box(8, 31, 56, 36, 6), rim=3)
    for x, y in ((14, 37), (58, 37), (14, 61), (58, 61)):
        a.flat(UPGRADE_ART_RIVET, disc(x, y, 1.8))
    football(a, 36, 49, 36, 21)


def scale(a):
    a.part(UPGRADE_ART_STEEL, box(33, 12, 6, 50, 1))
    a.part(UPGRADE_ART_IRON, box(20, 61, 32, 6, 3))
    a.part(UPGRADE_ART_GOLD, line(5, (12, 17), (60, 17)))
    a.part(UPGRADE_ART_GOLD, disc(36, 11, 5.4))
    for x, c in ((14, UPGRADE_ART_RED), (58, UPGRADE_ART_BLUE)):
        a.flat(UPGRADE_ART_PAPER, line(1.4, (x, 18), (x - 10, 41)), line(1.4, (x, 18), (x + 10, 41)))
        a.part(c, ("poly", [(x - 13, 41), (x + 13, 41)] + bezier((x + 13, 41), (x, 60), (x - 13, 41))))


def chains(a):
    pts = bezier((13, 30), (36, 66), (59, 30), 6)
    for i, ((x0, y0), (x1, y1)) in enumerate(zip(pts, pts[1:])):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
        n = math.dist((x0, y0), (x1, y1)) / 2 + 2.6
        loop = [(cx + n * math.cos(t / 12 * math.tau), cy + 4.6 * math.sin(t / 12 * math.tau)) for t in range(13)]
        a.part(UPGRADE_ART_STEEL, line(3.4, *rot(loop, ang, cx, cy)), edge=1.3, rim=1)
    for x in (11, 61):
        a.part(UPGRADE_ART_ORANGE, box(x - 4, 12, 8, 56, 2))
        a.part(UPGRADE_ART_ORANGE, disc(x, 11, 7.6), rim=2)
        a.flat(UPGRADE_ART_WHITE, box(x - 4, 38, 8, 5), box(x - 4, 52, 8, 5))


def small_book(a):
    a.part(UPGRADE_ART_PAPER, box(17, 12, 42, 54, 3))
    for y in (62, 64):
        a.flat(UPGRADE_ART_STEEL, line(.8, (19, y), (57, y)))
    a.part(UPGRADE_ART_BLUE, box(13, 6, 44, 53, 4), rim=3)
    a.flat(UPGRADE_ART_SPINE, box(13, 6, 9, 53, 3))
    a.part(UPGRADE_ART_PAPER, box(27, 13, 25, 29, 2), edge=1.2, rim=0)
    glyph(a, "8", 33, 17.5, 20, UPGRADE_ART_INK, 3)
    a.flat(UPGRADE_ART_GOLD, box(27, 47, 25, 3, 1))
    a.part(UPGRADE_ART_RED, poly((44, 58), (51, 58), (51, 70), (47.5, 66), (44, 70)), edge=1.2, rim=0)


def next_man(a):
    m = a.part(UPGRADE_ART_BLUE, poly((16, 12), (22, 9), (34, 9), (40, 12), (54, 22), (47, 35), (42, 31), (42, 65), (14, 65), (14, 31), (9, 35), (2, 22)), rim=3)
    a.flat(UPGRADE_ART_INK, *[("oval", 21, 5, 14, 10)], inside=m)
    a.flat(UPGRADE_ART_WHITE, box(0, 56, 60, 4), line(3, (3, 26), (10, 36)), line(3, (53, 26), (46, 36)), inside=m)
    glyph(a, "1", 22.5, 24, 24, UPGRADE_ART_WHITE, 5)
    arrow(a, UPGRADE_ART_LIME, 58, 27, 67, 22, 9)


def rotation(a):
    for turn in (0, 180):
        arc = [(36 + 22 * math.sin(math.radians(d)), 36 - 22 * math.cos(math.radians(d))) for d in range(20, 141, 6)]
        head = rot([(36, 3), (36, 25), (19, 14)], 0, 36, 36)
        a.part(UPGRADE_ART_LIME, line(9.5, *rot(arc, turn, 36, 36)), poly(*rot(head, turn, 36, 36)), poly(*rot([(35, 9), (46, 12), (44, 21), (35, 19)], turn, 36, 36)), rim=2.6)


def looks(a):
    for i, c in enumerate((UPGRADE_ART_RED, UPGRADE_ART_GOLD, UPGRADE_ART_LIME, UPGRADE_ART_BLUE)):
        ang = -24 + i * 16
        piv = (36, 84)
        r = lambda x, y, w, h: poly(*rot([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], ang, *piv))
        a.part(UPGRADE_ART_PAPER, r(25, 18, 22, 40), rim=0)
        a.part(c, r(28, 21, 16, 34), edge=0, rim=1.8)
        if i == 3:
            a.flat(UPGRADE_ART_WHITE, line(3, *rot([(36, 48), (36, 32)], ang, *piv)), poly(*rot([(36, 25), (41.5, 33), (30.5, 33)], ang, *piv)))


def sword(a):
    r = lambda *p: poly(*rot(p, 45, 36, 36))
    a.part(UPGRADE_ART_BLADE, r((30, 42), (30, -2), (36, -11), (42, -2), (42, 42)), rim=0)
    a.flat(UPGRADE_ART_BLADE_SHADE, r((36, 42), (36, -10), (42, -2), (42, 42)))
    a.flat(UPGRADE_ART_WHITE, r((31, 40), (31, -1), (33, -4), (33, 40)))
    a.part(UPGRADE_ART_WOOD, r((32, 47), (40, 47), (40, 66), (32, 66)))
    for y in (52, 57, 62):
        a.flat(UPGRADE_ART_GRIP, line(1.6, *rot([(32, y - 1), (40, y + 1)], 45, 36, 36)))
    a.part(UPGRADE_ART_GOLD, r((19, 41), (53, 41), (53, 48), (19, 48)))
    a.part(UPGRADE_ART_GOLD, disc(*rot([(36, 69)], 45, 36, 36)[0], 5))
    a.part(UPGRADE_ART_RED, disc(*rot([(36, 44.5)], 45, 36, 36)[0], 2.8), edge=1, rim=.8)


def wall(a):
    a.part(UPGRADE_ART_MORTAR, box(6, 9, 60, 56, 2), rim=0)
    clip = pygame.mask.Mask((SIDE, SIDE))
    clip.draw(pygame.mask.Mask((58 * Q, 54 * Q), fill=True), (7 * Q, 10 * Q))
    for row in range(5):
        for col in range(-1, 4):
            c = UPGRADE_ART_BRICKS[(row * 2 + col) % 3]
            a.part(c, box(7 + col * 20 + (row % 2) * 10, 10 + row * 11, 18.4, 9.4, 1), edge=0, rim=1.3, inside=clip)


def chest(a):
    a.part(UPGRADE_ART_WOOD, box(8, 8, 56, 26, 11), rim=3)
    a.flat(UPGRADE_ART_CHEST_DARK, box(9, 27, 54, 11))
    for x, y in ((15, 32), (23, 29), (31, 32), (40, 29), (48, 31), (56, 32), (27, 34), (44, 34)):
        a.part(UPGRADE_ART_GOLD, disc(x, y, 5), edge=1, rim=1.3)
    a.part(UPGRADE_ART_CHEST_FRONT, box(6, 36, 60, 30, 3), rim=3)
    a.flat(UPGRADE_ART_CHEST_LINE, line(1.4, (9, 51), (63, 51)))
    for x in (12, 53):
        a.part(UPGRADE_ART_STEEL, box(x, 36, 7, 30), edge=1.2, rim=1.4)
        a.part(UPGRADE_ART_STEEL, box(x, 9, 7, 17), edge=1.2, rim=1.4)
        a.flat(UPGRADE_ART_IRON, disc(x + 3.5, 41, 1.3), disc(x + 3.5, 61, 1.3))
    a.part(UPGRADE_ART_GOLD, box(29, 34, 14, 16, 3))
    a.flat(UPGRADE_ART_INK, disc(36, 40, 2.6), poly((36, 39), (38.4, 47), (33.6, 47)))


def streak(a):
    for i, (x, top) in enumerate(((5, 44), (26, 29), (47, 14))):
        c = mix(UPGRADE_ART_GREEN, UPGRADE_ART_LIME, i * .35)
        a.part(c, box(x, top, 20, 68 - top, 2), rim=2.6)
        glyph(a, "W", x + 5, top + 6, 13, UPGRADE_ART_WHITE, 2.8)
    a.part(UPGRADE_ART_GOLD, poly(*[(57 + (9 if i % 2 == 0 else 4) * math.sin(i * math.pi / 5), 8 - (9 if i % 2 == 0 else 4) * math.cos(i * math.pi / 5)) for i in range(10)]), edge=1.6, rim=1)


def trophy(a):
    for x in (17, 55):
        a.part(UPGRADE_ART_GOLD, disc(x, 21, 11), cut(disc(x, 21, 6)), rim=1.6)
    a.part(UPGRADE_ART_GOLD, box(32, 40, 8, 14))
    a.part(UPGRADE_ART_GOLD, box(25, 50, 22, 6, 2))
    a.part(UPGRADE_ART_GOLD, ("poly", [(17, 7), (55, 7)] + bezier((55, 7), (55, 42), (36, 44)) + bezier((36, 44), (17, 42), (17, 7))), rim=3.6)
    a.part(UPGRADE_ART_GOLD, box(14, 4, 44, 6, 3), rim=1.6)
    a.flat(UPGRADE_ART_SHINE, box(23, 14, 4, 16, 2))
    a.part(UPGRADE_ART_WHITE, poly(*[(37 + (8.5 if i % 2 == 0 else 3.7) * math.sin(i * math.pi / 5), 23 - (8.5 if i % 2 == 0 else 3.7) * math.cos(i * math.pi / 5)) for i in range(10)]), edge=1, rim=0)
    a.part(UPGRADE_ART_WOOD, box(17, 55, 38, 13, 3), rim=2.4)
    a.part(UPGRADE_ART_GOLD, box(26, 59, 20, 5, 1), edge=1, rim=1)


def bye(a):
    a.part(UPGRADE_ART_PAPER, box(8, 11, 56, 56, 5), rim=2.4)
    a.part(UPGRADE_ART_RED, box(8, 11, 56, 15, 5), rim=2.4)
    for x in (22, 50):
        a.part(UPGRADE_ART_STEEL, box(x - 3, 4, 6, 14, 3), edge=1.6, rim=1.4)
    for r in range(3):
        for c in range(5):
            a.flat(UPGRADE_ART_CALENDAR_DAY, box(14 + c * 9.4, 32 + r * 11, 6.6, 7.4, 1))
    a.part(UPGRADE_ART_RED, line(6.5, (22, 34), (50, 60)), line(6.5, (50, 34), (22, 60)), edge=1.8, rim=1.8)


# -- plan step 29's strategy coaches ----------------------------------------------------


def star_points(cx, cy, outer, inner, tips=5):
    return [(cx + (outer if i % 2 == 0 else inner) * math.sin(i * math.pi / tips),
             cy - (outer if i % 2 == 0 else inner) * math.cos(i * math.pi / tips)) for i in range(2 * tips)]


def cleat(a):
    a.part(UPGRADE_ART_WOOD, box(3, 60, 66, 9, 3), rim=2)
    for x in (12, 22, 32, 47, 57):
        a.part(UPGRADE_ART_STEEL, poly((x, 52), (x + 7, 52), (x + 5, 61), (x + 2, 61)), edge=1.4, rim=1)
    shoe = [(9, 12), (30, 12), (32, 25), (46, 33), (60, 37), (66, 46), (66, 52), (9, 52)]
    m = a.part(UPGRADE_ART_RED, poly(*shoe), rim=3)
    a.flat(UPGRADE_ART_WHITE, box(4, 46, 66, 7), poly((13, 44), (24, 26), (31, 28), (20, 46)), inside=m)
    a.part(UPGRADE_ART_PAPER, box(7, 7, 25, 9, 4), rim=1.6)
    for x, y in ((33, 24), (39, 28), (45, 31)):
        a.flat(UPGRADE_ART_WHITE, line(2.6, (x, y), (x - 5, y + 7)))


def cloud(a):
    a.part(UPGRADE_ART_WHITE, disc(19, 50, 13), disc(34, 42, 16), disc(52, 49, 14), box(18, 48, 36, 15, 6), rim=3)
    for i, (x, y) in enumerate(((8, 34), (15, 25), (24, 17))):
        a.flat(UPGRADE_ART_SKY, disc(x, y, 2.6 + i * .7))
    football(a, 47, 19, 38, 23, -26)


def open_grass(a):
    m = a.part(UPGRADE_ART_GREEN, poly((22, 8), (50, 8), (69, 66), (3, 66)), rim=3)
    for y, w in ((18, 2), (31, 2.6), (47, 3.4)):
        a.flat(UPGRADE_ART_WHITE, line(w, (0, y), (72, y)), inside=m)
    a.part(UPGRADE_ART_GOLD, line(7, (24, 60), (43, 45), (30, 32), (38, 22)),
           poly((42, 7), (48, 24), (28, 20)), edge=1.8, rim=1.6)


def bomb(a):
    a.part(UPGRADE_ART_WOOD, line(4, *bezier((43, 22), (50, 8), (60, 15))), edge=1.6, rim=1)
    a.part(UPGRADE_ART_IRON, poly(*rot([(27, 11), (43, 11), (43, 21), (27, 21)], 28, 35, 38)))
    a.part(UPGRADE_ART_REEL_HOLE, disc(31, 44, 24), rim=4)
    a.flat(UPGRADE_ART_WHITE, disc(21, 33, 4.4))
    a.flat(UPGRADE_ART_WHITE, line(2.6, (24, 50), (42, 44)))
    for x, y in ((28, 48.7), (33, 47), (38, 45.3)):
        a.flat(UPGRADE_ART_WHITE, line(2.2, (x - 1.4, y - 4), (x + 1.4, y + 4)))
    a.part(UPGRADE_ART_ORANGE, poly(*star_points(60, 14, 11, 5, 7)), edge=1.4, rim=0)
    a.flat(UPGRADE_ART_SHINE, disc(60, 14, 4))


def rewind(a):
    a.part(UPGRADE_ART_STEEL, box(61, 28, 8, 18, 2))
    a.part(UPGRADE_ART_STEEL, box(4, 15, 59, 44, 6), rim=3)
    m = a.part(UPGRADE_ART_REEL_HOLE, box(10, 21, 47, 32, 3), edge=0, rim=0)
    a.flat(UPGRADE_ART_LIME, box(10, 21, 47, 32), inside=m)
    for x in (12, 32):
        a.part(UPGRADE_ART_WHITE, poly((x, 37), (x + 20, 24), (x + 20, 50)), edge=1.8, rim=0)


def big_star(a):
    a.part(UPGRADE_ART_BLUE, poly((17, 40), (32, 46), (25, 70), (18, 62), (8, 65)))
    a.part(UPGRADE_ART_BLUE, poly((55, 40), (40, 46), (47, 70), (54, 62), (64, 65)))
    a.part(UPGRADE_ART_GOLD, poly(*star_points(36, 32, 31, 14)), rim=4)
    a.flat(UPGRADE_ART_SHINE, poly(*star_points(36, 32, 14, 6.4)))


def abacus(a):
    a.part(UPGRADE_ART_WOOD, box(6, 7, 60, 59, 4), cut(box(13, 14, 46, 45)), rim=2.6)
    a.flat(UPGRADE_ART_PAPER, box(13, 14, 46, 45))
    for y, left, color in ((22, 4, UPGRADE_ART_RED), (36.5, 2, UPGRADE_ART_BLUE), (51, 3, UPGRADE_ART_GREEN)):
        a.flat(UPGRADE_ART_IRON, box(13, y - 1, 46, 2))
        for i in range(5):
            x = 17 + i * 7.4 if i < left else 55 - (4 - i) * 7.4
            a.part(color, oval(x - 3.6, y - 5.6, 7.2, 11.2), edge=1.1, rim=1.2)


def barricade(a):
    for x in (13, 51):
        a.part(UPGRADE_ART_IRON, box(x, 16, 8, 50, 1))
        a.part(UPGRADE_ART_IRON, box(x - 7, 62, 22, 6, 2))
    for y in (18, 40):
        m = a.part(UPGRADE_ART_WHITE, box(3, y, 66, 16, 2), rim=0)
        for x in range(-4, 72, 20):
            a.flat(UPGRADE_ART_RED, poly((x + 9, y), (x + 19, y), (x + 10, y + 16), (x, y + 16)), inside=m)
    for x in (17, 55):
        a.part(UPGRADE_ART_GOLD, disc(x, 11, 7), rim=2)
        a.flat(UPGRADE_ART_SHINE, disc(x - 2, 9, 2.2))


def blanket(a):
    football(a, 36, 23, 58, 34, 0)
    top = [(5, 33), (13, 25), (24, 28), (36, 23), (48, 28), (59, 25), (67, 33)]
    m = a.part(UPGRADE_ART_BLUE, poly(*top, (69, 63), (58, 67), (47, 63), (36, 67), (25, 63), (14, 67), (3, 63)), rim=3)
    for x in (17, 36, 55):
        a.flat(UPGRADE_ART_SKY, box(x - 3, 20, 6, 50), inside=m)
    for y in (38, 52):
        a.flat(UPGRADE_ART_GOLD, box(0, y, 72, 4.4), inside=m)


def bolt(a):
    a.part(UPGRADE_ART_IRON, disc(20, 22, 13), disc(37, 17, 14), disc(54, 23, 12), box(18, 21, 38, 14, 6), rim=3)
    a.part(UPGRADE_ART_GOLD, poly((40, 23), (19, 48), (32, 48), (24, 70), (54, 39), (40, 39), (50, 23)), rim=2.8)


def sack(a):
    body = bezier((25, 25), (2, 50), (14, 66)) + bezier((14, 66), (36, 71), (58, 66)) + bezier((58, 66), (70, 50), (47, 25))
    a.part(UPGRADE_ART_CHEST_FRONT, poly(*body), rim=4)
    a.part(UPGRADE_ART_CHEST_FRONT, poly((26, 23), (18, 6), (28, 10), (36, 4), (44, 10), (54, 6), (46, 23)), rim=2.4)
    a.part(UPGRADE_ART_RED, box(22, 20, 28, 7, 3), edge=1.6, rim=1.4)
    a.flat(UPGRADE_ART_WHITE, disc(36, 47, 13.5))
    a.flat(UPGRADE_ART_RED, line(4.4, (30, 41), (42, 53)), line(4.4, (42, 41), (30, 53)))


def film_ring(a):
    ring = lambda r: oval(36 - r, 36 - r, 2 * r, 2 * r)
    a.part(UPGRADE_ART_REEL_HOLE, ring(32), cut(ring(16)), rim=2)
    for i in range(16):
        t = i * math.tau / 16
        for r in (28.6, 19.4):
            a.flat(UPGRADE_ART_WHITE, disc(36 + r * math.sin(t), 36 - r * math.cos(t), 1.7))
    for i in range(8):
        t0, t1 = i * 45 + 4, i * 45 + 41
        arc = lambda r, lo, hi: [(36 + r * math.sin(math.radians(d)), 36 - r * math.cos(math.radians(d)))
                                 for d in range(lo, hi, 6)]
        a.flat(UPGRADE_ART_SKY, poly(*arc(26, t0, t1), *reversed(arc(22, t0, t1))))
    a.part(UPGRADE_ART_GOLD, poly((30, 26), (30, 46), (47, 36)), edge=1.8, rim=2)


def disguise(a):
    a.part(UPGRADE_ART_SIGN_EDGE, ("poly", bezier((31, 28), (24, 52), (36, 53)) + bezier((36, 53), (48, 52), (41, 28))), rim=2.6)
    a.part(UPGRADE_ART_GRIP, ("poly", bezier((36, 50), (20, 46), (10, 62)) + bezier((10, 62), (24, 68), (36, 58))
                             + bezier((36, 58), (48, 68), (62, 62)) + bezier((62, 62), (52, 46), (36, 50))), rim=2)
    for x in (19, 53):
        a.part(UPGRADE_ART_REEL_HOLE, disc(x, 28, 15), cut(disc(x, 28, 10.5)), edge=1, rim=1)
        a.flat(UPGRADE_ART_FRAME, disc(x, 28, 10.5))
        a.flat(UPGRADE_ART_WHITE, line(2.6, (x - 5, 31), (x + 2, 23)))
        a.part(UPGRADE_ART_GRIP, poly((x - 13, 11), (x + 13, 8 if x < 36 else 11), (x + 12, 14), (x - 12, 15)), edge=1.4, rim=0)
    a.part(UPGRADE_ART_REEL_HOLE, box(31, 24, 10, 5, 2), edge=.8, rim=0)


def burst(a):
    a.part(UPGRADE_ART_RED, poly(*star_points(36, 36, 34, 20, 11)), rim=0)
    a.flat(UPGRADE_ART_GOLD, poly(*star_points(36, 36, 27, 17, 11)))
    a.flat(UPGRADE_ART_SHINE, disc(36, 36, 15))
    football(a, 36, 36, 42, 25, -35)


def open_hand(a):
    skin = UPGRADE_ART_SIGN_EDGE
    a.part(skin, line(9, (22, 40), (16, 17)), line(9, (31, 36), (29, 9)), line(9, (41, 36), (43, 9)),
           line(9, (50, 40), (56, 18)), line(10, (22, 50), (8, 38)), box(17, 33, 38, 29, 11), rim=2.6)
    a.flat(UPGRADE_ART_CHEST_FRONT, line(2, *bezier((24, 47), (36, 40), (50, 44))),
           line(2, *bezier((26, 57), (33, 47), (24, 43))))
    a.part(UPGRADE_ART_BLUE, box(22, 59, 29, 11, 2))


def ball_and_chain(a):
    for i, (x, y) in enumerate(((44, 27), (37, 33), (32, 40))):
        shape = rot([(x + 6 * math.cos(t / 12 * math.tau), y + 3.6 * math.sin(t / 12 * math.tau)) for t in range(13)],
                    -45 if i % 2 else -52, x, y)
        a.part(UPGRADE_ART_STEEL, line(3, *shape), edge=1.3, rim=1)
    a.part(UPGRADE_ART_IRON, disc(24, 51, 18), rim=4)
    a.flat(UPGRADE_ART_FRAME, disc(17, 43, 3.6))
    a.part(UPGRADE_ART_STEEL, disc(54, 17, 14), cut(disc(54, 17, 8)), rim=2.2)
    a.part(UPGRADE_ART_GOLD, box(46, 26, 12, 8, 2), edge=1.4, rim=1.2)


def bow(a):
    limb = bezier((22, 4), (76, 36), (22, 68), 24)
    a.flat(UPGRADE_ART_INK, line(4, (22, 5), (10, 36), (22, 67)))
    a.flat(UPGRADE_ART_PAPER, line(1.8, (22, 5), (10, 36), (22, 67)))
    a.part(UPGRADE_ART_WOOD, line(7, *limb), rim=2)
    a.part(UPGRADE_ART_RED, line(9, *limb[10:15]), edge=1.4, rim=1.4)
    a.part(UPGRADE_ART_STEEL, line(3.4, (10, 36), (60, 36)), edge=1.4, rim=.8)
    a.part(UPGRADE_ART_STEEL, poly((69, 36), (57, 28.5), (57, 43.5)), edge=1.6, rim=1.4)
    a.part(UPGRADE_ART_LIME, poly((3, 28), (13, 28), (20, 36), (13, 44), (3, 44), (9, 36)), edge=1.4, rim=1)


# Each card's picture, by its stable shop card id.
PICTURES = {
    "two_minute_drill": two_minute,
    "front_seven_film": film,
    "fourth_quarter_conditioning": dumbbell,
    "iron_lungs": lungs,
    "go_for_it_coach": fourth,
    "special_teams_coach": special,
    "halftime_adjustments": board,
    "tempo_install": tempo,
    "vertical_threat": vertical,
    "ball_security_clinic": lock,
    "balanced_attack": scale,
    "keep_the_chains": chains,
    "small_playbook": small_book,
    "next_man_up": next_man,
    "deep_rotation": rotation,
    "multiple_looks": looks,
    "identity_offense": sword,
    "identity_defense": wall,
    "war_chest": chest,
    "win_streak": streak,
    "coach_of_the_year": trophy,
    "ground_game": cleat,
    "air_show": cloud,
    "open_field": open_grass,
    "bombs_away": bomb,
    "run_it_back": rewind,
    "star_treatment": big_star,
    "card_counter": abacus,
    "run_stuffers": barricade,
    "pass_blanket": blanket,
    "run_blitz": bolt,
    "pass_rush": sack,
    "film_loop": film_ring,
    "disguise": disguise,
    "takeaway_spark": burst,
    "empty_hands": open_hand,
    "heavy_legs": ball_and_chain,
    "bend_dont_break": bow,
    "bye_week": bye,
}


@lru_cache(maxsize=160)
def upgrade_picture(card_id, side):
    """A coach's (or Bye Week's) picture on its square, lit from the top left. Cached:
    callers never draw on it."""
    back = UPGRADE_ART_TEAL if card_id == "bye_week" else UPGRADE_ART_PLUM
    out = pygame.Surface((side, side), pygame.SRCALPHA)
    for y in range(side):
        out.fill(mix(mix(back, UPGRADE_ART_WHITE, 0.10), mix(back, UPGRADE_ART_INK, 0.22), y / side), (0, y, side, 1))
    a = Art()
    PICTURES[card_id](a)
    inner = round(side * 0.92)
    pic = pygame.transform.smoothscale(a.s, (inner, inner))
    shadow = pygame.mask.from_surface(pic, 120).to_surface(setcolor=(*UPGRADE_ART_INK, 80), unsetcolor=(0, 0, 0, 0))
    m = (side - inner) // 2
    out.blit(shadow, (m + max(1, side // 28), m + max(1, side // 24)))
    out.blit(pic, (m, m))
    return out
