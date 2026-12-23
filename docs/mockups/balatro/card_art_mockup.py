"""Helper for chalk_mockup.py: the variant symbols (``stamp``) and a rejected set of player scenes (reference only)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from shop_mockup import *  # noqa: F401,F403
from shop_mockup import BLUE, GOLD, GREEN, INK, MUTED, NAVY, ORANGE, PURPLE, R, RED, WELL, WHITE, Look

SKINS = [(150, 98, 66), (224, 172, 128), (98, 62, 42), (196, 140, 98)]
KEYS = dict(qb="quarterback", rb="running_back", wr="wide_receiver", ol="lineman", lb="linebacker", db="defensive_back")
W, H = 90, 60  # art pixels; shown doubled


def man(s, who, x, y, size, rival=False, flip=False, ghost=False, skin=0):
    """One player standing on (x, y), ``size`` art pixels tall."""
    a, b = ((118, 126, 134), (190, 196, 200)) if rival else (NAVY, (240, 190, 50))
    big = pygame.Surface((size * 4, size * 4), pygame.SRCALPHA)
    draw_draft_player(big, big.get_rect(), Look(KEYS[who], SKINS[skin], a, b))
    box = big.get_bounding_rect()
    pic = pygame.transform.scale(big.subsurface(box), (max(1, size * box.w // box.h), size))
    pic = pygame.transform.flip(pic, flip, False)
    if ghost:
        pic.fill((255, 255, 255, 95), special_flags=pygame.BLEND_RGBA_MULT)
    else:
        pygame.draw.ellipse(s, (0, 0, 0, 90), (x - size // 3, y - 2, size * 2 // 3, 4))
    s.blit(pic, pic.get_rect(midbottom=(x, y)))


def ball(s, x, y, big=1):
    pygame.draw.ellipse(s, INK, (x - 4 * big, y - 3 * big, 8 * big, 6 * big))
    pygame.draw.ellipse(s, (166, 92, 48), (x - 3 * big, y - 2 * big, 6 * big, 4 * big))
    s.fill(WHITE, (x - big, y - 1, 2 * big, 1))


def arc(s, points, color=WHITE):
    (x0, y0), (x1, y1), (x2, y2) = points
    for i in range(0, 13):
        t = i / 12
        x = (1 - t) ** 2 * x0 + 2 * t * (1 - t) * x1 + t * t * x2
        y = (1 - t) ** 2 * y0 + 2 * t * (1 - t) * y1 + t * t * y2
        if i % 2:
            s.fill(color, (int(x), int(y), 2, 2))


def streaks(s, x, y, w, rows=4):
    for i in range(rows):
        s.fill((255, 255, 255, 150), (x + (i % 2) * 5, y + i * 7, w - (i % 2) * 6, 1))


def ground(s, sky, low, turf_y=40, lights=False, lines=True):
    for y in range(turf_y):
        t = y / turf_y
        s.fill(tuple(int(a + (b - a) * (int(t * 6) / 6)) for a, b in zip(sky, low)), (0, y, W, 1))
    for x in range(0, W, 3):   # the crowd
        for y in range(turf_y - 9, turf_y - 1, 3):
            c = [(0, 0, 0, 60), (255, 255, 255, 50), (0, 0, 0, 30)][(x * 7 + y * 5) % 3]
            s.fill(c, (x, y, 2, 2))
    s.fill((46, 122, 62), (0, turf_y, W, H - turf_y)); s.fill((38, 104, 54), (0, turf_y, W, 2))
    if lines:
        for i in range(-2, 8):
            pygame.draw.line(s, (150, 200, 156), (45 + (i * 18 - 45) // 2, turf_y + 2), (i * 22 - 24, H), 1)
    if lights:
        for x in (10, 78):
            s.fill((60, 64, 74), (x, 8, 2, turf_y - 8)); s.fill((255, 250, 210), (x - 5, 4, 12, 5)); s.fill((255, 250, 210, 60), (x - 9, 1, 20, 12))


def scene(kind):
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    if kind == "toss":
        ground(s, (240, 120, 72), (250, 186, 96)); man(s, "qb", 14, 46, 28, flip=False, skin=1)
        arc(s, ((22, 26), (36, 10), (52, 26))); ball(s, 42, 18); streaks(s, 42, 34, 14); man(s, "rb", 68, 58, 44)
    elif kind == "option":
        ground(s, (190, 74, 88), (236, 138, 96)); man(s, "rb", 20, 56, 38, flip=True, skin=2); man(s, "qb", 66, 57, 42, skin=1)
        man(s, "lb", 44, 44, 24, rival=True); ball(s, 43, 48)
        text(s, "?", (44, 8), 18, WHITE, "center")
    elif kind == "inside":
        ground(s, (150, 50, 56), (214, 92, 70), 34); man(s, "rb", 45, 50, 36)
        man(s, "ol", 14, 59, 34, skin=1); man(s, "ol", 76, 59, 34, flip=True, skin=3)
    elif kind == "screen":
        ground(s, (70, 150, 214), (150, 206, 236)); man(s, "rb", 24, 57, 40, skin=2)
        man(s, "ol", 54, 54, 28); man(s, "ol", 76, 57, 30, skin=1); arc(s, ((88, 12), (60, 0), (34, 24))); ball(s, 52, 10)
    elif kind == "pa":
        ground(s, (54, 96, 176), (116, 160, 220)); man(s, "rb", 22, 57, 38, ghost=True, flip=True); man(s, "rb", 30, 57, 38, ghost=True, flip=True)
        man(s, "qb", 62, 58, 46, skin=1)
    elif kind == "deep":
        ground(s, (22, 30, 74), (52, 78, 150), lights=True); man(s, "qb", 10, 43, 18, skin=1)
        arc(s, ((16, 28), (38, -14), (66, 18))); ball(s, 60, 13, 2); man(s, "wr", 72, 59, 42, skin=2)
    elif kind == "d_toss":
        ground(s, (240, 120, 72), (250, 186, 96)); s.fill(WHITE, (80, 41, 3, 19)); man(s, "rb", 26, 50, 30, rival=True)
        man(s, "db", 66, 59, 44, flip=True, skin=2)
    elif kind == "d_option":
        ground(s, (190, 74, 88), (236, 138, 96)); man(s, "qb", 68, 46, 26, rival=True)
        for r in (17, 12):
            pygame.draw.circle(s, (255, 230, 120), (68, 32), r, 1)
        s.fill((255, 230, 120), (68, 12, 1, 8)); s.fill((255, 230, 120), (68, 45, 1, 8)); man(s, "lb", 26, 59, 46)
    elif kind == "d_inside":
        ground(s, (150, 50, 56), (214, 92, 70), 34); man(s, "rb", 45, 40, 22, rival=True)
        for x, k in ((14, 0), (45, 1), (76, 2)):
            man(s, "ol", x, 59, 32, flip=x > 50, skin=k)
    elif kind == "d_screen":
        ground(s, (70, 150, 214), (150, 206, 236)); man(s, "rb", 74, 48, 26, rival=True); arc(s, ((88, 6), (50, 0), (38, 22))); ball(s, 42, 16)
        man(s, "db", 26, 59, 46)
    elif kind == "d_pa":
        ground(s, (54, 96, 176), (116, 160, 220)); man(s, "qb", 72, 46, 26, rival=True); man(s, "rb", 50, 48, 24, rival=True, ghost=True)
        man(s, "lb", 22, 59, 46, skin=3); text(s, "!", (42, 14), 18, GOLD, "center")
    elif kind == "d_deep":
        ground(s, (22, 30, 74), (52, 78, 150), lights=True); arc(s, ((0, 10), (24, -8), (45, 14))); ball(s, 40, 10, 2)
        man(s, "db", 26, 58, 42, skin=2); man(s, "db", 66, 58, 42, flip=True)
    return s


STAMPS = [("LAST 2:00", "clock", (232, 236, 240)), ("3RD & 4TH DOWN", "marker", ORANGE), ("RED ZONE", "post", (222, 60, 60)),
          ("WHEN BEHIND", "comeback", (52, 132, 220)), ("1ST 3 SNAPS", "sunrise", (250, 214, 80)), ("GROWS", "sprout", (70, 176, 90)),
          ("REPEATS", "repeat", PURPLE), ("STAYS UP", "shield", (120, 136, 150)), ("1ST DOWNS", "flame", (240, 96, 40)),
          ("TIRES", "low", (60, 66, 74)), ("POWER UPGRADE", "arm", (232, 84, 76)), ("NO-TIRE UPGRADE", "full", (52, 168, 112))]


def stamp(kind, color, side):
    """A round sticker drawn on a 20 x 20 grid."""
    g = pygame.Surface((20, 20), pygame.SRCALPHA); w, k = WHITE, INK
    pygame.draw.circle(g, k, (10, 10), 10); pygame.draw.circle(g, w, (10, 10), 9); pygame.draw.circle(g, color, (10, 10), 8)
    P = pygame.draw.polygon
    if kind == "clock":
        g.fill(k, (9, 4, 2, 7)); g.fill(k, (9, 9, 5, 2)); [g.fill((222, 60, 60), p) for p in ((9, 3, 2, 1), (9, 16, 2, 1), (3, 9, 1, 2), (16, 9, 1, 2))]
    elif kind == "marker":
        g.fill(k, (9, 4, 2, 13)); g.fill(w, (5, 4, 10, 7)); text(g, "4", (11, 8), 17, k, "center")
    elif kind == "post":
        g.fill(GOLD, (5, 4, 2, 7)); g.fill(GOLD, (13, 4, 2, 7)); g.fill(GOLD, (5, 10, 10, 2)); g.fill(GOLD, (9, 11, 2, 5))
    elif kind == "comeback":
        P(g, w, [(10, 3), (16, 9), (4, 9)]); g.fill(w, (8, 9, 4, 7))
    elif kind == "sunrise":
        pygame.draw.circle(g, (236, 110, 40), (10, 12), 4); g.fill(color, (5, 13, 11, 4)); g.fill(k, (4, 13, 13, 1))   # a sunrise: early
        for q in ((9, 4, 2, 3), (4, 7, 2, 2), (14, 7, 2, 2), (3, 11, 2, 1), (15, 11, 2, 1)): g.fill((236, 110, 40), q)
    elif kind == "sprout":
        g.fill(w, (9, 8, 2, 8)); pygame.draw.ellipse(g, w, (3, 4, 7, 5)); pygame.draw.ellipse(g, w, (10, 6, 7, 5))
    elif kind == "repeat":
        pygame.draw.circle(g, w, (10, 10), 6, 2); g.fill(color, (12, 4, 5, 4)); P(g, w, [(10, 2), (15, 5), (10, 8)])
    elif kind == "shield":
        P(g, w, [(4, 4), (15, 4), (15, 10), (10, 16), (9, 16), (4, 10)]); P(g, (70, 84, 98), [(10, 6), (13, 6), (13, 9), (10, 13)])
    elif kind == "flame":
        P(g, GOLD, [(10, 2), (15, 9), (14, 15), (6, 15), (5, 9), (8, 9)]); P(g, w, [(10, 9), (12, 13), (11, 15), (9, 15), (8, 13)])
    elif kind in ("low", "full"):
        g.fill(w, (4, 6, 11, 8)); g.fill(w, (15, 8, 2, 4)); g.fill(k, (5, 7, 9, 6))
        g.fill((240, 70, 60), (6, 8, 2, 4)) if kind == "low" else [g.fill((110, 236, 130), (6 + i * 3, 8, 2, 4)) for i in range(3)]
    elif kind == "arm":
        text(g, "+3", (10, 10), 17, w, "center")
    return pygame.transform.scale(g, (side, side))


NAMES = [("toss", "TOSS RUN"), ("option", "READ OPTION"), ("inside", "INSIDE RUN"), ("screen", "SCREEN PASS"), ("pa", "PLAY-ACTION PASS"), ("deep", "DEEP PASS"),
         ("d_toss", "EDGE FORCE"), ("d_option", "QB SPY"), ("d_inside", "RUN FIT"), ("d_screen", "SCREEN READ"), ("d_pa", "PLAY-ACTION READ"), ("d_deep", "DEEP COVERAGE")]


def sheet():
    s = pygame.Surface((1280, 720)); s.fill((36, 42, 46))
    for i, (kind, name) in enumerate(NAMES):
        b = R(20 + i % 6 * 208, 14 + i // 6 * 178, 200, 168)
        rbox(s, b, WELL)
        color = RED if i % 6 < 3 else BLUE
        rbox(s, R(b.x + 6, b.y + 6, 188, 128), color, 4)
        s.blit(pygame.transform.scale(scene(kind), (180, 120)), (b.x + 10, b.y + 10))
        fit(s, name, R(b.x, b.bottom - 30, b.w, 24))
    text(s, "STAMPS: ONE FOR EACH SPECIAL EFFECT, PLUS THE TWO CARD UPGRADES", (24, 376), 18)
    for i, (name, kind, color) in enumerate(STAMPS):
        x = 20 + i * 104
        pic = stamp(kind, color, 60); s.blit(pic, pic.get_rect(midtop=(x + 48, 402)))
        for j, line in enumerate(name.replace(" UPGRADE", "|UPGRADE").replace("& 4TH", "&|4TH").split("|")):
            text(s, line, (x + 48, 466 + j * 15), 17, MUTED, "midtop")
    text(s, "IN YOUR HAND AT REAL SIZE", (24, 508), 18)
    demo = [("deep", "DEEP PASS", 0, (), "rare", BLUE), ("toss", "TOSS RUN", 5, (10,), "rare", RED), ("inside", "INSIDE RUN", None, (), "common", RED),
            ("screen", "SCREEN PASS", 3, (10, 11), "rare", BLUE), ("d_option", "QB SPY", 9, (), "very_rare", RED), ("d_deep", "DEEP COVERAGE", None, (), "common", BLUE)]
    for i, (kind, name, tag, ups, rarity, color) in enumerate(demo):
        b = R(24 + i * 128, 534, 114, 178)
        rbox(s, b, rar(rarity)); inner = b.inflate(-6, -6); rbox(s, inner, WELL, 6)
        rbox(s, R(inner.x + 3, inner.y + 3, 102, 72), color, 4); s.blit(scene(kind), (inner.x + 9, inner.y + 9))
        marks = ([tag] if tag is not None else []) + list(ups)
        for j, m in enumerate(marks):
            pic = stamp(STAMPS[m][1], STAMPS[m][2], 40 if j == 0 and tag is not None else 20)
            s.blit(pic, (inner.right - 38, inner.y + 46) if j == 0 and tag is not None else (inner.x + 5 + (j - 1) * 22, inner.y + 62))
        words = name.split(" ") if len(name) > 8 else [name]
        for j, line in enumerate(words):
            fit(s, line, R(inner.x + 2, inner.y + 88 + j * 17, inner.w - 4, 17))
        if tag is not None:
            text(s, STAMPS[tag][0], (inner.centerx, inner.y + 124), 17, GOLD, "midtop")
        text(s, "13 YDS  32S" if not kind.startswith("d_") else "S + DL", (inner.centerx, inner.bottom - 20), 17, MUTED, "midtop")
    return s
