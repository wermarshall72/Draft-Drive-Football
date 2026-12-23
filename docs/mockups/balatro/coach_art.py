"""Step 22K's coach pictures: solid shapes with a light edge, a shaded edge, and a dark
outline, drawn once at 4 times the size and shrunk, so the 72 px shop picture and the
48 px owned-coach picture are both sharp. Coordinates are on a 72 x 72 square."""
import math
from functools import lru_cache

import pygame

INK = (18, 20, 28)
WHITE, PAPER = (250, 250, 246), (240, 236, 222)
STEEL, IRON = (176, 190, 204), (96, 108, 124)
GOLD, ORANGE, RED, BLUE = (250, 192, 58), (242, 142, 40), (226, 66, 60), (48, 122, 214)
GREEN, LIME, SKY = (46, 160, 104), (92, 208, 120), (104, 186, 240)
WOOD, LEATHER, TAN = (140, 84, 46), (150, 78, 40), (208, 158, 98)
PLUM, TEAL = (88, 66, 140), (34, 112, 124)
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
            ink = mask.to_surface(setcolor=INK, unsetcolor=(0, 0, 0, 0))
            r = edge * Q
            for i in range(20):
                a = i * math.pi / 10
                self.s.blit(ink, (round(r * math.cos(a)), round(r * math.sin(a))))
        self.s.blit(mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0)), (0, 0))
        if rim:
            k = round(rim * Q)
            for d, tone in ((-k, mix(color, (20, 16, 50), 0.34)), (k, mix(color, WHITE, 0.45))):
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
    m = a.part(LEATHER, poly(*shape))
    for d in (-1, 1):
        a.flat(WHITE, line(w * 0.055, *rot([(cx + d * w * 0.31, cy - h), (cx + d * w * 0.31, cy + h)], angle, cx, cy)), inside=m)
    a.flat(WHITE, line(w * 0.05, *rot([(cx - w * 0.17, cy), (cx + w * 0.17, cy)], angle, cx, cy)))
    for i in range(-1, 2):
        a.flat(WHITE, line(w * 0.045, *rot([(cx + i * w * 0.12, cy - h * 0.13), (cx + i * w * 0.12, cy + h * 0.13)], angle, cx, cy)))


def arrow(a, color, x, top, bottom, w, shaft):
    a.part(color, poly((x, top), (x + w / 2, top + w * 0.6), (x + shaft / 2, top + w * 0.6), (x + shaft / 2, bottom),
                       (x - shaft / 2, bottom), (x - shaft / 2, top + w * 0.6), (x - w / 2, top + w * 0.6)))


def two_minute(a):
    a.part(STEEL, box(31, 4, 10, 10, 2)); a.part(RED, box(28, 3, 16, 6, 2))
    a.part(STEEL, poly(*rot([(33, 8), (39, 8), (39, 14), (33, 14)], 42, 36, 40)))
    a.part(STEEL, disc(36, 40, 26), rim=3); a.part(PAPER, disc(36, 40, 20), edge=1.5, rim=0)
    a.flat((250, 178, 170), poly((36, 40), *[(36 + 18 * math.sin(t / 10), 40 - 18 * math.cos(t / 10)) for t in range(0, 17)]))
    for i in range(12):
        t = i * math.pi / 6; r = 13.5 if i % 3 == 0 else 15.5
        a.flat(INK, line(2 if i % 3 == 0 else 1.2, (36 + r * math.sin(t), 40 - r * math.cos(t)), (36 + 17.5 * math.sin(t), 40 - 17.5 * math.cos(t))))
    a.flat(INK, line(3, (36, 40), (36, 26))); a.flat(RED, line(2.6, (36, 40), (47, 40))); a.flat(RED, disc(36, 40, 3.4))


def film(a):
    a.part(IRON, poly((34, 48), (68, 48), (68, 65), (30, 65)))
    for x in range(33, 68, 7):
        a.flat(WHITE, box(x, 50, 3.4, 2.6, .6), box(x, 60.4, 3.4, 2.6, .6))
    for x in (35, 46, 57):
        a.flat((206, 222, 236), box(x, 54, 9, 5))
    a.part(STEEL, disc(28, 31, 25), rim=3)
    for i in range(5):
        t = i * math.tau / 5
        a.part((44, 50, 62), disc(28 + 14.5 * math.sin(t), 31 - 14.5 * math.cos(t), 5.8), edge=0, rim=0)
    a.part(RED, disc(28, 31, 4.6), edge=1.2, rim=1)


def dumbbell(a):
    r = lambda x, y, w, h: poly(*rot([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], -28, 36, 36))
    a.part(STEEL, r(4, 32, 64, 8))
    for i in range(27, 46, 4):
        a.flat(IRON, r(i, 33.5, 1.4, 5))
    for x, w, h, c in ((8, 6, 24, IRON), (15, 8, 38, RED), (49, 8, 38, RED), (58, 6, 24, IRON)):
        a.part(c, r(x, 36 - h / 2, w, h))


def lungs(a):
    left = bezier((31, 20), (8, 16), (6, 50)) + bezier((6, 50), (7, 68), (22, 60)) + bezier((22, 60), (33, 56), (32, 44))
    a.part((108, 172, 224), poly(*left), rim=3); a.part((108, 172, 224), poly(*[(72 - x, y) for x, y in left]), rim=3)
    for flip in (0, 1):
        f = (lambda p: [(72 - x, y) for x, y in p]) if flip else (lambda p: p)
        for p in ([(27, 32), (18, 40), (15, 52)], [(20, 38), (12, 42)], [(17, 45), (24, 53)]):
            a.flat((52, 100, 156), line(2.2, *f(p)))
        for q in ((13, 27), (24, 57)):
            a.part(STEEL, disc(*f([q])[0], 2.2), edge=.8, rim=.7)
    a.part(STEEL, line(7, (36, 6), (36, 24)), line(6, (36, 23), (27, 32)), line(6, (36, 23), (45, 32)))
    for y in (8, 13, 18):
        a.flat(IRON, line(1.4, (33.4, y), (38.6, y)))


def fourth(a):
    a.part(STEEL, box(33, 48, 6, 21, 1)); a.part(IRON, box(25, 65, 22, 5, 2))
    a.part(ORANGE, box(12, 4, 48, 46, 6), rim=3); a.flat((255, 214, 150), box(16, 8, 40, 38, 3), cut(box(17.6, 9.6, 36.8, 34.8, 2)))
    glyph(a, "4", 24, 12, 29, INK, 6)


def special(a):
    football(a, 29, 29, 44, 27, -68)
    a.part(ORANGE, poly((20, 50), (40, 50), (36, 58), (45, 66), (13, 66), (23, 58)))
    for y, x, w in ((16, 47, 20), (30, 50, 16), (44, 46, 12)):
        a.part(GOLD, box(x, y, w, 4.6, 2.3), edge=1.4, rim=1)


def board(a):
    a.part(WOOD, box(9, 10, 54, 57, 5), rim=3); a.part(PAPER, box(14, 17, 44, 45, 1), edge=0, rim=1.2)
    a.part(STEEL, box(24, 5, 24, 11, 3)); a.flat(IRON, disc(36, 10, 2))
    for x, y in ((22, 27), (38, 27)):
        a.flat(RED, line(3, (x - 4, y - 4), (x + 4, y + 4)), line(3, (x + 4, y - 4), (x - 4, y + 4)))
    a.flat(BLUE, disc(22, 51, 5.6), cut(disc(22, 51, 2.8)))
    a.flat(INK, line(2.6, (30, 51), *bezier((38, 51), (50, 51), (50, 40)), (50, 27)))
    a.flat(INK, poly((50, 19.5), (55.5, 28), (44.5, 28)))


def tempo(a):
    for x in (6, 34):
        a.part(LIME, poly((x, 14), (x + 32, 36), (x, 58), (x, 14)), rim=3.4)
    for y, w in ((24, 9), (36, 14), (48, 9)):
        a.flat(WHITE, line(2, (9, y), (9 + w, y)))


def vertical(a):
    arrow(a, SKY, 51, 5, 66, 30, 12)
    for i, (x, y) in enumerate(((9, 62), (15, 66), (5, 54))):
        a.flat(WHITE, line(2.2, (x, y), (x + 6, y - 9)))
    football(a, 26, 36, 42, 25, -52)


def lock(a):
    a.part(STEEL, disc(36, 24, 18), box(18, 24, 36, 14), cut(disc(36, 24, 10.5)), cut(box(25.5, 24, 21, 20)))
    a.part(GOLD, box(8, 31, 56, 36, 6), rim=3)
    for x, y in ((14, 37), (58, 37), (14, 61), (58, 61)):
        a.flat((160, 106, 20), disc(x, y, 1.8))
    football(a, 36, 49, 36, 21)


def scale(a):
    a.part(STEEL, box(33, 12, 6, 50, 1)); a.part(IRON, box(20, 61, 32, 6, 3))
    a.part(GOLD, line(5, (12, 17), (60, 17))); a.part(GOLD, disc(36, 11, 5.4))
    for x, c in ((14, RED), (58, BLUE)):
        a.flat(PAPER, line(1.4, (x, 18), (x - 10, 41)), line(1.4, (x, 18), (x + 10, 41)))
        a.part(c, ("poly", [(x - 13, 41), (x + 13, 41)] + bezier((x + 13, 41), (x, 60), (x - 13, 41))))


def chains(a):
    pts = bezier((13, 30), (36, 66), (59, 30), 6)
    for i, ((x0, y0), (x1, y1)) in enumerate(zip(pts, pts[1:])):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; ang = math.degrees(math.atan2(y1 - y0, x1 - x0)); n = math.dist((x0, y0), (x1, y1)) / 2 + 2.6
        loop = [(cx + n * math.cos(t / 12 * math.tau), cy + 4.6 * math.sin(t / 12 * math.tau)) for t in range(13)]
        a.part(STEEL, line(3.4, *rot(loop, ang, cx, cy)), edge=1.3, rim=1)
    for x in (11, 61):
        a.part(ORANGE, box(x - 4, 12, 8, 56, 2)); a.part(ORANGE, disc(x, 11, 7.6), rim=2)
        a.flat(WHITE, box(x - 4, 38, 8, 5), box(x - 4, 52, 8, 5))


def small_book(a):
    a.part(PAPER, box(17, 12, 42, 54, 3)); 
    for y in (62, 64):
        a.flat(STEEL, line(.8, (19, y), (57, y)))
    a.part(BLUE, box(13, 6, 44, 53, 4), rim=3); a.flat((28, 78, 150), box(13, 6, 9, 53, 3))
    a.part(PAPER, box(27, 13, 25, 29, 2), edge=1.2, rim=0); glyph(a, "8", 33, 17.5, 20, INK, 3)
    a.flat(GOLD, box(27, 47, 25, 3, 1)); a.part(RED, poly((44, 58), (51, 58), (51, 70), (47.5, 66), (44, 70)), edge=1.2, rim=0)


def next_man(a):
    m = a.part(BLUE, poly((16, 12), (22, 9), (34, 9), (40, 12), (54, 22), (47, 35), (42, 31), (42, 65), (14, 65), (14, 31), (9, 35), (2, 22)), rim=3)
    a.flat(INK, *[("oval", 21, 5, 14, 10)], inside=m)
    a.flat(WHITE, box(0, 56, 60, 4), line(3, (3, 26), (10, 36)), line(3, (53, 26), (46, 36)), inside=m)
    glyph(a, "1", 22.5, 24, 24, WHITE, 5)
    arrow(a, LIME, 58, 27, 67, 22, 9)


def rotation(a):
    for turn in (0, 180):
        arc = [(36 + 22 * math.sin(math.radians(d)), 36 - 22 * math.cos(math.radians(d))) for d in range(20, 141, 6)]
        head = rot([(36, 3), (36, 25), (19, 14)], 0, 36, 36)
        a.part(LIME, line(9.5, *rot(arc, turn, 36, 36)), poly(*rot(head, turn, 36, 36)), poly(*rot([(35, 9), (46, 12), (44, 21), (35, 19)], turn, 36, 36)), rim=2.6)


def looks(a):
    for i, c in enumerate((RED, GOLD, LIME, BLUE)):
        ang = -24 + i * 16; piv = (36, 84)
        r = lambda x, y, w, h: poly(*rot([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], ang, *piv))
        a.part(PAPER, r(25, 18, 22, 40), rim=0); a.part(c, r(28, 21, 16, 34), edge=0, rim=1.8)
        if i == 3:
            a.flat(WHITE, line(3, *rot([(36, 48), (36, 32)], ang, *piv)), poly(*rot([(36, 25), (41.5, 33), (30.5, 33)], ang, *piv)))


def sword(a):
    r = lambda *p: poly(*rot(p, 45, 36, 36))
    a.part((206, 218, 228), r((30, 42), (30, -2), (36, -11), (42, -2), (42, 42)), rim=0)
    a.flat((150, 166, 184), r((36, 42), (36, -10), (42, -2), (42, 42))); a.flat(WHITE, r((31, 40), (31, -1), (33, -4), (33, 40)))
    a.part(WOOD, r((32, 47), (40, 47), (40, 66), (32, 66)))
    for y in (52, 57, 62):
        a.flat((84, 46, 24), line(1.6, *rot([(32, y - 1), (40, y + 1)], 45, 36, 36)))
    a.part(GOLD, r((19, 41), (53, 41), (53, 48), (19, 48))); a.part(GOLD, disc(*rot([(36, 69)], 45, 36, 36)[0], 5))
    a.part(RED, disc(*rot([(36, 44.5)], 45, 36, 36)[0], 2.8), edge=1, rim=.8)


def wall(a):
    a.part((206, 196, 184), box(6, 9, 60, 56, 2), rim=0)
    clip = pygame.mask.Mask((SIDE, SIDE)); clip.draw(pygame.mask.Mask((58 * Q, 54 * Q), fill=True), (7 * Q, 10 * Q))
    for row in range(5):
        for col in range(-1, 4):
            c = [(204, 84, 62), (188, 70, 52), (218, 102, 74)][(row * 2 + col) % 3]
            a.part(c, box(7 + col * 20 + (row % 2) * 10, 10 + row * 11, 18.4, 9.4, 1), edge=0, rim=1.3, inside=clip)


def chest(a):
    a.part(WOOD, box(8, 8, 56, 26, 11), rim=3)
    a.flat((62, 34, 22), box(9, 27, 54, 11))
    for x, y in ((15, 32), (23, 29), (31, 32), (40, 29), (48, 31), (56, 32), (27, 34), (44, 34)):
        a.part(GOLD, disc(x, y, 5), edge=1, rim=1.3)
    a.part((172, 106, 58), box(6, 36, 60, 30, 3), rim=3); a.flat((130, 74, 38), line(1.4, (9, 51), (63, 51)))
    for x in (12, 53):
        a.part(STEEL, box(x, 36, 7, 30), edge=1.2, rim=1.4); a.part(STEEL, box(x, 9, 7, 17), edge=1.2, rim=1.4)
        a.flat(IRON, disc(x + 3.5, 41, 1.3), disc(x + 3.5, 61, 1.3))
    a.part(GOLD, box(29, 34, 14, 16, 3)); a.flat(INK, disc(36, 40, 2.6), poly((36, 39), (38.4, 47), (33.6, 47)))


def streak(a):
    for i, (x, top) in enumerate(((5, 44), (26, 29), (47, 14))):
        c = mix(GREEN, LIME, i * .35)
        a.part(c, box(x, top, 20, 68 - top, 2), rim=2.6); glyph(a, "W", x + 5, top + 6, 13, WHITE, 2.8)
    a.part(GOLD, poly(*[(57 + (9 if i % 2 == 0 else 4) * math.sin(i * math.pi / 5), 8 - (9 if i % 2 == 0 else 4) * math.cos(i * math.pi / 5)) for i in range(10)]), edge=1.6, rim=1)


def trophy(a):
    for x in (17, 55):
        a.part(GOLD, disc(x, 21, 11), cut(disc(x, 21, 6)), rim=1.6)
    a.part(GOLD, box(32, 40, 8, 14)); a.part(GOLD, box(25, 50, 22, 6, 2))
    a.part(GOLD, ("poly", [(17, 7), (55, 7)] + bezier((55, 7), (55, 42), (36, 44)) + bezier((36, 44), (17, 42), (17, 7))), rim=3.6)
    a.part(GOLD, box(14, 4, 44, 6, 3), rim=1.6); a.flat((255, 244, 200), box(23, 14, 4, 16, 2))
    a.part(WHITE, poly(*[(37 + (8.5 if i % 2 == 0 else 3.7) * math.sin(i * math.pi / 5), 23 - (8.5 if i % 2 == 0 else 3.7) * math.cos(i * math.pi / 5)) for i in range(10)]), edge=1, rim=0)
    a.part(WOOD, box(17, 55, 38, 13, 3), rim=2.4); a.part(GOLD, box(26, 59, 20, 5, 1), edge=1, rim=1)


def bye(a):
    a.part(PAPER, box(8, 11, 56, 56, 5), rim=2.4); a.part(RED, box(8, 11, 56, 15, 5), rim=2.4)
    for x in (22, 50):
        a.part(STEEL, box(x - 3, 4, 6, 14, 3), edge=1.6, rim=1.4)
    for r in range(3):
        for c in range(5):
            a.flat((204, 200, 188), box(14 + c * 9.4, 32 + r * 11, 6.6, 7.4, 1))
    a.part(RED, line(6.5, (22, 34), (50, 60)), line(6.5, (50, 34), (22, 60)), edge=1.8, rim=1.8)


KINDS = {n: globals()[n] for n in ("two_minute film dumbbell lungs fourth special board tempo vertical lock scale chains "
         "small_book next_man rotation looks sword wall chest streak trophy bye").split()}


@lru_cache(maxsize=64)
def tile(kind, side):
    """The picture on its square, lit from the top left."""
    back = TEAL if kind == "bye" else PLUM
    out = pygame.Surface((side, side), pygame.SRCALPHA)
    for y in range(side):
        out.fill(mix(mix(back, WHITE, 0.10), mix(back, INK, 0.22), y / side), (0, y, side, 1))
    a = Art(); KINDS[kind](a)
    inner = round(side * 0.92)
    pic = pygame.transform.smoothscale(a.s, (inner, inner))
    shadow = pygame.mask.from_surface(pic, 120).to_surface(setcolor=(*INK, 80), unsetcolor=(0, 0, 0, 0))
    m = (side - inner) // 2
    out.blit(shadow, (m + max(1, side // 28), m + max(1, side // 24))); out.blit(pic, (m, m))
    return out
