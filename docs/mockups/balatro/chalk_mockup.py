"""Draws plan step 22J's X's and O's card art, stamps, and bonus card art (reference only).

Run from the project folder: SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/chalk_mockup.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from card_art_mockup import STAMPS, stamp
from shop_mockup import *  # noqa: F401,F403
from shop_mockup import BLUE, GOLD, INK, MUTED, NAVY, ORANGE, R, RED, SLOT, WELL, WHITE

HERE = Path(__file__).parent
YEL = (255, 226, 92)
BOARD = (38, 66, 56)


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


XS, OS = (12, 12, 16), (66, 70, 80)   # X's black; O's and arrows dark gray


class Chalk:
    """A play diagram on a 48 x 38 grid, drawn with a 2-pixel brush. Narrower cards squeeze
    it and drop two linemen; a two-line title squeezes the defense's half."""

    def __init__(self, bg, wide=48, rows=38, mirror=False):
        self.w, self.k, self.cut, self.mirror = wide, (wide - 6) / 42, 38 - rows, mirror
        self.g = pygame.Surface((wide, 38), pygame.SRCALPHA)
        self.faint = mixc(bg, OS, .38)
        for x in range(0, wide, 6):
            self.g.fill(mixc(bg, WHITE, .35), (x, 20, 3, 1))   # line of scrimmage

    def x(self, v):
        return round(3 + ((48 - v if self.mirror else v) - 3) * self.k)

    def y(self, v):
        return v if v >= 20 else round(20 - (20 - v) * (20 - self.cut) / 20)

    def o(self, x, y, c=OS, fill=False):
        x, y = self.x(x) - 3, min(self.y(y), 35) - 3
        self.g.fill(c, (x + 1, y, 4, 6)); self.g.fill(c, (x, y + 1, 6, 4))
        if not fill:
            self.g.fill((0, 0, 0, 0), (x + 2, y + 2, 2, 2))

    def ex(self, x, y, c=XS):
        x, y = self.x(x) - 3, self.y(y) - 3
        for i in range(5):
            self.g.fill(c, (x + i, y + i, 2, 2)); self.g.fill(c, (x + 4 - i, y + i, 2, 2))

    def path(self, pts, c=OS, dash=False, head=True):
        pts = [(self.x(a) - 1, min(self.y(b), 35) - 1) for a, b in pts]
        n = 0
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            steps = max(abs(x1 - x0), abs(y1 - y0), 1)
            for i in range(steps + 1):
                n += 1
                if not dash or n % 6 < 3:
                    self.g.fill(c, (round(x0 + (x1 - x0) * i / steps), round(y0 + (y1 - y0) * i / steps), 2, 2))
        if head:
            (x0, y0), (x1, y1) = pts[-2:]
            dx, dy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
            if abs(x1 - x0) > 2 * abs(y1 - y0): dy = 0
            if abs(y1 - y0) > 2 * abs(x1 - x0): dx = 0
            for i in range(4):
                if dx and dy:
                    self.g.fill(c, (x1 - dx * i, y1, 2, 2)); self.g.fill(c, (x1, y1 - dy * i, 2, 2))
                elif dx:
                    self.g.fill(c, (x1 - dx * i, y1 - i, 2, 2 + 2 * i))
                else:
                    self.g.fill(c, (x1 - i, y1 - dy * i, 2 + 2 * i, 2))

    def curve(self, a, b, c, color=None, dash=True, head=True):
        pts = []
        for i in range(11):
            t = i / 10
            pts.append(tuple(round((1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * r) for p, q, r in zip(a, b, c)))
        self.path(pts, color, dash, head)

    def line(self, c=OS):
        for x in ((10, 17, 24, 31, 38) if self.w >= 44 else (14, 24, 34)):
            self.o(x, 24, c)


def mixc(a, b, t):
    return tuple(int(p + (q - p) * t) for p, q in zip(a, b))


def diagram(kind, bg, wide=48, rows=38):
    d = Chalk(bg, wide, rows, kind in ("toss", "pa", "deep", "d_toss", "d_pa")); f = d.faint
    if kind[:2] != "d_":
        if kind == "pa":      # the fake handoff, faded, goes under the line
            d.path([(16, 34), (16, 8)], f); d.o(16, 34, f, True)
        for x in ((14, 24, 34) if wide >= 44 else (13, 24, 35) if kind == "inside" else (15, 33)):
            if not (kind == "inside" and x == 24):
                d.ex(x, 14)
        d.line()
    if kind == "toss":
        d.path([(22, 35), (40, 35), (45, 30), (45, 4)]); d.o(20, 34, OS, True)
    elif kind == "option":
        d.path([(24, 32), (40, 32), (45, 27), (45, 4)]); d.path([(24, 32), (8, 32), (3, 27), (3, 4)]); d.o(24, 32, OS, True)
    elif kind == "inside":
        d.path([(21, 34), (21, 3)]); d.o(21, 34, OS, True)
    elif kind == "screen":
        d.path([(26, 33), (10, 33)], OS, True); d.path([(3, 31), (3, 4)]); d.o(3, 33, OS, True); d.o(28, 33)
    elif kind == "pa":
        d.path([(45, 22), (45, 5), (30, 5)]); d.o(45, 24, OS, True); d.o(27, 33)
        d.path([(28, 29), (28, 9)], OS, True, False)
    elif kind == "deep":
        d.path([(45, 22), (45, 2)]); d.o(45, 24, OS, True); d.o(24, 33); d.curve((24, 28), (24, 6), (38, 5), OS, True, False)
    else:
        d.line(f)
        if kind == "d_toss":
            d.path([(20, 34), (45, 34), (45, 28)], f); d.o(20, 34, f, True); d.path([(45, 9), (45, 21)]); d.ex(45, 5); d.ex(30, 13); d.ex(16, 13)
        elif kind == "d_option":
            d.o(24, 33, OS, True); d.path([(24, 9), (24, 28)]); d.ex(24, 5); d.ex(8, 13); d.ex(40, 13)
        elif kind == "d_inside":
            for x in (9, 19, 29, 39) if wide >= 44 else (10, 24, 38):
                d.path([(x, 10), (x, 19)]); d.ex(x, 6)
            d.o(24, 34, f)
        elif kind == "d_screen":
            d.path([(26, 33), (10, 33)], f, True); d.o(28, 33, f); d.path([(14, 8), (3, 19), (3, 28)]); d.o(3, 34, OS, True); d.ex(17, 5); d.ex(30, 13); d.ex(42, 9)
        elif kind == "d_pa":
            d.path([(45, 22), (45, 5), (34, 5)], f); d.o(45, 24, f); d.o(14, 34, f, True); d.o(26, 33, f); d.path([(10, 13), (18, 5), (28, 5)]); d.ex(7, 14); d.ex(21, 14); d.ex(35, 14)
        elif kind == "d_deep":
            d.path([(10, 12), (10, 3)]); d.path([(38, 12), (38, 3)]); d.ex(10, 15); d.ex(38, 15); d.ex(24, 11)
    return d.g


PLAYS = [("toss", "TOSS RUN", "TOSS RUN"), ("option", "READ OPTION", "OPTION"), ("inside", "INSIDE RUN", "INSIDE RUN"), ("screen", "SCREEN PASS", "SCREEN PASS"),
         ("pa", "PLAY-ACTION PASS", "PLAY-ACTION PASS"), ("deep", "DEEP PASS", "DEEP PASS")]
CALLS = ["EDGE FORCE", "QB SPY", "RUN FIT", "SCREEN READ", "PLAY-ACTION READ", "DEEP COVERAGE"]


def lines_for(name, width, size):
    if kit_font(size).size(name)[0] <= width:
        return [name]
    a, b = name.split(" ", 1) if " " in name else (name, "")
    if kit_font(17).size(a)[0] > width and "-" in a:
        p, q = a.split("-"); return [p + "-", q, b]
    return [a, b]


def art(s, box, kind, name, color, chalk=False, wide=None, scale=2):
    """The picture: title on top, diagram under it."""
    box = R(box)
    bg = BOARD if chalk else color
    if chalk:
        rbox(s, box, color, 4); rbox(s, box.inflate(-6, -6), BOARD, 4)
    else:
        rbox(s, box, color, 4)
        s.fill(shade(color, .82), (box.x, box.bottom - 6, box.w, 4))
    size = 18 if kit_font(18).size(name)[0] <= box.w - 6 else 17
    names = lines_for(name, box.w - 6, size)
    if len(names) > 1 and all(kit_font(18).size(n)[0] <= box.w - 6 for n in names): size = 18
    y = box.y + 5
    for n in names:
        text(s, n, (box.centerx, y), size, WHITE, "midtop"); y += 16
    rows = min(38, (box.bottom - 6 - y - 2) // scale)
    pic = diagram(kind, bg, wide or min(48, (box.w - 6) // 2), rows)
    pic = pygame.transform.scale(pic, (pic.get_width() * scale, pic.get_height() * scale))
    s.blit(pic, pic.get_rect(midbottom=(box.centerx, box.bottom - 6)))


def tokens(s, x, y, tag, ups, side=24, step=26, lit=False):
    """The card's variants in a row from (x, y): quiet at rest, full color when ``lit``."""
    marks_ = ([tag] if tag else []) + [(u,) for u in ups]
    for i, m in enumerate(marks_):
        name, kind, color = STAMPS[m[0]]
        pic = stamp(kind, color, side)
        if not lit:
            gray = pygame.transform.grayscale(pic); gray.set_alpha(150); pic.blit(gray, (0, 0)); pic.fill((205, 205, 205, 255), special_flags=pygame.BLEND_RGBA_MULT)
        r = pic.get_rect(topleft=(x + i * step, y)); s.blit(pic, r)
        if len(m) > 2:
            pygame.draw.circle(s, GOLD, r.center, side // 2 + 1, 2)
        if len(m) > 1 and m[1]:
            n = R(0, 0, 20, 13); n.midtop = (r.centerx, r.bottom - 7); rbox(s, n, INK, 3); text(s, f"+{m[1]}", n.center, 17, GOLD, "center")


def pips(s, x, y, n, w=7):
    for i in range(4):
        s.fill(SLOT if i >= n else (92, 214, 120), (x + i * (w + 2), y, w, 8))


def hand(s, x, y, kind, name, color, rarity="common", tag=None, ups=(), pos=("QB", "RB"), foot="22S", on=False, w=114, bars=(4, 4)):
    b = R(x, y - (8 if on else 0), w, 196)
    rbox(s, b.move(0, 4), INK); rbox(s, b, GOLD if on else rar(rarity)); inner = b.inflate(-6, -6); rbox(s, inner, WELL, 6)
    call = kind.startswith("d_")
    narrow = w <= 90
    a = R(inner.x + 3, inner.y + 3, inner.w - 6, (84 if narrow else 112) if call else 118)
    art(s, a, kind, name, color)
    y = a.bottom + 3
    if call and not narrow:   # both positions on one row, so STOPS keeps two lines
        for i, q in enumerate(pos):
            x = inner.x + 5 + i * 51
            text(s, q, (x, y), 17, MUTED); pips(s, x + 19, y + 4, bars[i], 5)
        y += 17
    else:
        for i, q in enumerate(pos):
            text(s, q, (inner.x + 6, y + i * 16), 17, MUTED); pips(s, inner.right - (25 if narrow else 41), y + 4 + i * 16, bars[i], 3 if narrow else 7)
        y += 33
    marks_ = (1 if tag else 0) + len(ups)
    if call:
        for i, n in enumerate(("STOPS", foot.replace("PLAY-ACTION PASS", "PLAY-ACTION"))):
            fit(s, n, R(inner.x, y - 1 + i * 14, inner.w, 16), (17,), WHITE if i else MUTED)
    else:
        text(s, foot, (inner.right - 4, inner.bottom - 24), 17, WHITE, "topright")
    side = 20 if narrow else 24
    room = inner.w - 8 - (0 if call else 29) - side
    tokens(s, inner.x + 4, inner.bottom - side - 5, tag, ups, side, min(side + 1, room // max(1, marks_ - 1)), on)


# -- bonus cards ------------------------------------------------------------------

def bonus(kind, side=46):
    """One object per bonus card on a 46 x 40 grid."""
    g = pygame.Surface((46, 40), pygame.SRCALPHA); P, k = pygame.draw.polygon, INK

    def deck(x, y, mark="h", c=NAVY):
        for i in (3, 2, 1, 0):
            g.fill(k, (x + i * 2, y - i * 2, 18, 24)); g.fill(WHITE, (x + 1 + i * 2, y + 1 - i * 2, 16, 22))
        g.fill(c, (x + 2, y + 2, 14, 20))
        if mark == "h":
            h = helmet_sprite((240, 190, 50), 24); h = pygame.transform.scale(h, (12, 12 * h.get_height() // h.get_width())); g.blit(h, h.get_rect(center=(x + 9, y + 12)))
        else:
            P(g, (240, 190, 50), [(x + 4, y + 6), (x + 13, y + 6), (x + 13, y + 13), (x + 9, y + 18), (x + 8, y + 18), (x + 4, y + 13)])

    def plus(x, y):
        g.fill(k, (x - 1, y + 2, 11, 5)); g.fill(k, (x + 2, y - 1, 5, 11)); g.fill((120, 236, 140), (x, y + 3, 9, 3)); g.fill((120, 236, 140), (x + 3, y, 3, 9))

    def can(x, y):
        P(g, k, [(x - 1, y + 7), (x + 19, y + 7), (x + 17, y + 29), (x + 1, y + 29)]); P(g, (150, 162, 172), [(x + 1, y + 8), (x + 17, y + 8), (x + 15, y + 27), (x + 3, y + 27)])
        for i in (5, 9, 13): g.fill((96, 108, 118), (x + i - 1, y + 11, 2, 14))
        g.fill(k, (x - 3, y + 3, 24, 6)); g.fill((190, 200, 208), (x - 2, y + 4, 22, 3)); g.fill(k, (x + 6, y, 6, 4))

    def crumpled(x, y):
        pic = pygame.Surface((14, 18), pygame.SRCALPHA); pic.fill(k); pic.fill(WHITE, (1, 1, 12, 16)); pic.fill((210, 70, 66), (3, 3, 8, 12)); pic = pygame.transform.rotate(pic, 24); g.blit(pic, (x, y))

    def battery(x, y, n, c=(110, 230, 130)):
        g.fill(k, (x, y, 18, 30)); g.fill(k, (x + 5, y - 3, 8, 4)); g.fill(WHITE, (x + 1, y + 1, 16, 28)); g.fill((40, 48, 52), (x + 3, y + 3, 12, 24))
        for i in range(n): g.fill(c, (x + 4, y + 21 - i * 6, 10, 5))
    if kind == "offensive_draw": deck(10, 11); plus(33, 26)
    elif kind == "defensive_draw": deck(10, 11, "s"); plus(33, 26)
    elif kind == "opponent_discard": can(14, 10); crumpled(14, -2); g.fill((150, 162, 172), (13, 18, 20, 3))
    elif kind == "offensive_draw_discard": deck(1, 12); can(26, 10)
    elif kind == "defensive_draw_discard": deck(1, 12, "s"); can(26, 10)
    elif kind == "challenge":
        pygame.draw.lines(g, k, False, [(14, 36), (22, 6)], 4); P(g, k, [(20, 2), (42, 8), (34, 16), (39, 26), (16, 20)]); P(g, (226, 58, 54), [(22, 4), (39, 9), (32, 16), (36, 23), (18, 18)]); g.fill(k, (9, 32, 9, 7)); g.fill(ORANGE, (10, 33, 7, 5))
    elif kind == "breather": battery(14, 6, 2)
    elif kind == "water_break":
        g.fill(k, (16, 10, 16, 28)); g.fill((120, 200, 246), (17, 11, 14, 26)); g.fill((232, 246, 255), (17, 18, 14, 9)); g.fill(k, (18, 4, 12, 7)); g.fill(ORANGE, (19, 5, 10, 5)); g.fill(k, (22, 0, 4, 5)); g.fill(WHITE, (19, 12, 2, 24))
        for x, y in ((8, 14), (38, 10), (37, 26)): P(g, (120, 200, 246), [(x, y - 3), (x + 2, y + 1), (x, y + 3), (x - 2, y + 1)])
    elif kind == "second_wind":
        battery(14, 6, 4); P(g, k, [(26, 6), (14, 22), (21, 22), (17, 36), (32, 17), (24, 17), (30, 6)]); P(g, YEL, [(26, 8), (17, 20), (23, 20), (20, 31), (29, 18), (22, 18), (28, 8)])
    return g


BONUS = [("offensive_draw", "OFFENSIVE DRAW"), ("defensive_draw", "DEFENSIVE DRAW"), ("opponent_discard", "OPPONENT DISCARD"), ("offensive_draw_discard", "OFF. DRAW + DISCARD"),
         ("defensive_draw_discard", "DEF. DRAW + DISCARD"), ("challenge", "CHALLENGE"), ("breather", "BREATHER"), ("water_break", "WATER BREAK"), ("second_wind", "SECOND WIND")]
BONUS_BG = {"o": (196, 128, 30), "d": (196, 128, 30)}


def bonus_card(s, x, y, kind, name, w=114):
    b = R(x, y, w, 196); rbox(s, b.move(0, 4), INK); rbox(s, b, rar("uncommon")); inner = b.inflate(-6, -6); rbox(s, inner, WELL, 6)
    a = R(inner.x + 3, inner.y + 3, inner.w - 6, 128); rbox(s, a, (40, 116, 126), 4)
    names = {"OFF. DRAW + DISCARD": ["OFFENSIVE", "DRAW & DISCARD"], "DEF. DRAW + DISCARD": ["DEFENSIVE", "DRAW & DISCARD"]}.get(name) or name.split(" ")
    size = 18 if all(kit_font(18).size(n)[0] <= a.w - 4 for n in names) else 17
    for i, n in enumerate(names): text(s, n, (a.centerx, a.y + 5 + i * 16), size, WHITE, "midtop")
    pic = pygame.transform.scale(bonus(kind), (92, 80)); s.blit(pic, pic.get_rect(midbottom=(a.centerx, a.bottom - 4)))
    short = {"offensive_draw": ("DRAW 1", "OFFENSE"), "defensive_draw": ("DRAW 1", "DEFENSE"), "opponent_discard": ("RIVAL LOSES", "1 CALL"), "offensive_draw_discard": ("DRAW 1, RIVAL", "LOSES 1"),
             "defensive_draw_discard": ("DRAW 1, RIVAL", "LOSES 1"), "challenge": ("UNDO YOUR", "LAST PLAY"), "breather": ("+2 STAMINA", "WHOLE TEAM"), "water_break": ("+3 STAMINA", "WHOLE TEAM"), "second_wind": ("+4 STAMINA", "WHOLE TEAM")}[kind]
    for i, n in enumerate(short): fit(s, n, R(inner.x, a.bottom + 6 + i * 18, inner.w, 18), (17,), MUTED if i else WHITE)


def facts(kind, row):
    from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG as D, OFFENSIVE_PLAY_CATALOG as O
    from src.ui.football_player_perks import POSITION_SHORT as P
    ids = dict(toss=("toss_run", "short_pass"), option=("read_option", "medium_pass"), inside=("rb_run", "rb_run"), screen=("screen_pass", "screen_pass"), pa=("pa_pass", "pa_pass"), deep=("deep_pass", "deep_pass"))
    c = (D if row else O)[ids[kind][row]]
    return " + ".join(P[x] for x in c.contributors), "" if row else f"{c.base_yards:.0f} YDS   {c.clock_seconds}S"


def cards_sheet():
    s = pygame.Surface((1280, 720)); s.fill((36, 42, 46))
    text(s, "PLAYS", (24, 10), 18); text(s, "DEFENSE CALLS", (24, 250), 18)
    for i, (kind, name, stops) in enumerate(PLAYS):
        color = RED if i < 3 else BLUE
        for row, (k, n) in enumerate(((kind, name), ("d_" + kind, CALLS[i]))):
            b = R(20 + i * 208, 34 + row * 240, 200, 206); rbox(s, b.move(0, 4), INK); rbox(s, b, rar("common")); inner = b.inflate(-6, -6); rbox(s, inner, WELL, 6)
            a = R(inner.x + 4, inner.y + 4, inner.w - 8, 146); art(s, a, k, n, color, False, 48, 3)
            text(s, facts(kind, row)[0], (inner.x + 8, inner.bottom - 38), 17, MUTED); text(s, "STOPS " + stops if row else facts(kind, 0)[1], (inner.x + 8, inner.bottom - 20), 17, WHITE)
    text(s, "IN YOUR HAND AT REAL SIZE (FIRST CARD SELECTED)", (24, 492), 18); text(s, "WHEN YOUR HAND IS FULL", (904, 492), 18)
    demo = [dict(kind="toss", name="TOSS RUN", color=RED, rarity="rare", tag=(5, 2, True), ups=(10,), on=True), dict(kind="deep", name="DEEP PASS", color=BLUE, rarity="rare", tag=(0,), pos=("QB", "WR"), foot="32S"),
            dict(kind="inside", name="INSIDE RUN", color=RED, pos=("OL", "RB"), foot="21S", bars=(4, 3)), dict(kind="pa", name="PLAY-ACTION PASS", color=BLUE, rarity="uncommon", tag=(3, 7, True), ups=(10, 11), pos=("OL", "WR"), foot="30S"),
            dict(kind="d_option", name="QB SPY", color=RED, rarity="very_rare", tag=(9,), pos=("S", "DL"), foot="OPTION"), dict(kind="d_deep", name="DEEP COVERAGE", color=BLUE, pos=("S", "CB"), foot="DEEP PASS"),
            dict(kind="d_pa", name="PLAY-ACTION READ", color=BLUE, rarity="rare", tag=(7, 3), ups=(10, 11), pos=("S", "LB"), foot="PLAY-ACTION PASS")]
    for i, d in enumerate(demo): hand(s, 24 + i * 124, 520, **d)
    for i, d in enumerate((demo[0], demo[1], demo[3], demo[4])): hand(s, 904 + i * 80, 520, w=72, **{**d, "on": i == 0})
    return s


def bonus_sheet():
    s = pygame.Surface((1280, 720)); s.fill((36, 42, 46))
    text(s, "BONUS CARDS AT REAL SIZE", (24, 12), 18)
    for i, (k, n) in enumerate(BONUS): bonus_card(s, 24 + i * 138, 40, k, n)
    text(s, "HOVER A CARD TO SEE ITS VARIANTS", (24, 262), 18)
    hand(s, 60, 312, "toss", "TOSS RUN", RED, "rare", (5, 2, True), (10,), on=True)
    for i, (title, body, idx) in enumerate((("TOSS RUN", ("QB + RB carry it wide.", "About 9 yards, 22 seconds."), None), ("GROWS +2", ("This copy gains +1 yard each time", "you run it. Resets on a bad run."), 5), ("POWER UPGRADE", ("Both players get +3 power", "when you play this copy."), 10))):
        b = R(196, 296 + i * 74, 310, 68); rbox(s, b.move(0, 4), INK); rbox(s, b, (74, 86, 94)); rbox(s, b.inflate(-6, -6), WELL, 6)
        x = b.x + 14
        if idx is not None: s.blit(stamp(STAMPS[idx][1], STAMPS[idx][2], 44), (b.x + 10, b.y + 12)); x += 50
        text(s, title, (x, b.y + 8), 18, GOLD if idx == 5 else WHITE)
        for j, n in enumerate(body): text(s, n, (x, b.y + 28 + j * 16), 17, MUTED)
    text(s, "VARIANTS", (560, 262), 18)
    for i, (name, kind, color) in enumerate(STAMPS):
        x, y = 560 + i % 6 * 116, 292 + i // 6 * 116; pic = stamp(kind, color, 60); s.blit(pic, pic.get_rect(midtop=(x + 50, y)))
        for j, n in enumerate(name.replace(" UPGRADE", "|UPGRADE").replace("& 4TH", "&|4TH").split("|")): text(s, n, (x + 50, y + 64 + j * 15), 17, MUTED, "midtop")
    text(s, "HOW A VARIANT LOOKS", (560, 540), 18)
    for i, (label, tag, lit) in enumerate((("AT REST", (0,), False), ("CARD SELECTED", (0,), True), ("APPLIES NOW", (0, 0, True), True), ("WITH A COUNT", (5, 2), True))):
        x = 560 + i * 170; tokens(s, x + 24, 572, tag, (), 48, lit=lit); text(s, label, (x + 48, 640), 17, MUTED, "midtop")
    return s


def match_screen():
    import look_mockup as L
    s = L.match(1, True)
    s.fill((36, 42, 46), (212, 470, 856, 250))
    text(s, "OFFENSE HAND", (232, 480), 18); text(s, "DEFENSE HAND", (640, 480), 18, MUTED)
    hand(s, 232, 512, "toss", "TOSS RUN", RED, "rare", (5, 2, True), (10,), on=True)
    hand(s, 356, 512, "deep", "DEEP PASS", BLUE, "rare", (0,), pos=("QB", "WR"), foot="32S")
    bonus_card(s, 480, 512, "breather", "BREATHER")
    hand(s, 640, 512, "d_screen", "SCREEN READ", BLUE, "very_rare", (9,), pos=("DL", "CB"), foot="SCREEN PASS")
    hand(s, 764, 512, "d_option", "QB SPY", RED, pos=("S", "DL"), foot="OPTION")
    v = pygame.Surface((246, 204), pygame.SRCALPHA); v.fill((30, 35, 39, 120)); s.blit(v, (636, 510))
    b = R(888, 512, 114, 196); rbox(s, b, WELL); text(s, "ACTIVE CALL", b.center, 17, MUTED, "center")
    return s


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    pygame.image.save(cards_sheet(), out / "chalk-cards-color.png")
    pygame.image.save(match_screen(), out / "chalk-match.png")
    pygame.image.save(bonus_sheet(), out / "chalk-bonus-and-stamps.png")
