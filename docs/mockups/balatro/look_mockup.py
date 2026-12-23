"""Helper for chalk_mockup.py: the first match-screen draft (reference only)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from shop_mockup import *  # noqa: F401,F403
from shop_mockup import BLUE, BOX, EDGE, GOLD, GREEN, INK, MUTED, NAVY, ORANGE, R, RED, SLOT, WELL, WHITE

HERE = Path(__file__).parent
CLEAR = (0, 0, 0, 0)
NAMES = {"toss": ("TOSS", "RUN"), "option": ("READ", "OPTION"), "inside": ("INSIDE", "RUN"),
         "screen": ("SCREEN", "PASS"), "pa": ("PLAY-ACTION", "PASS"), "deep": ("DEEP", "PASS")}
CALLS = {"toss": ("EDGE", "FORCE"), "option": ("QB", "SPY"), "inside": ("RUN", "FIT"),
         "screen": ("SCREEN", "READ"), "pa": ("PLAY-ACTION", "READ"), "deep": ("DEEP", "COVERAGE")}
KINDS = tuple(NAMES)


def play_grid(kind, w=WHITE):
    g = pygame.Surface((16, 16), pygame.SRCALPHA)
    line, poly = pygame.draw.line, pygame.draw.polygon
    if kind == "toss":        # sweep wide, then up
        g.fill(w, (0, 12, 12, 2)); g.fill(w, (10, 5, 2, 8)); poly(g, w, [(6, 6), (15, 6), (11, 1), (10, 1)])
    elif kind == "option":    # one path splits in two
        g.fill(w, (7, 10, 2, 6))
        for d in (-1, 1):
            for i in range(5):
                g.fill(w, (7 + d * i, 9 - i, 2, 2))
        for x in (0, 11):
            g.fill(w, (x, 1, 5, 2)); g.fill(w, (0 if x == 0 else 14, 1, 2, 5))
    elif kind == "inside":    # straight up between two blockers
        g.fill(w, (7, 5, 2, 11)); poly(g, w, [(3, 6), (12, 6), (8, 1), (7, 1)])
        g.fill(w, (0, 9, 4, 5)); g.fill(w, (12, 9, 4, 5))
    elif kind == "screen":    # a short throw behind a wall of blockers
        for x in (1, 6, 11):
            g.fill(w, (x, 1, 4, 4))
        g.fill(w, (0, 11, 11, 2)); poly(g, w, [(10, 7), (10, 16), (15, 12), (15, 11)])
    elif kind == "pa":        # a dotted fake run, then the real throw
        for y in (13, 9, 5):
            g.fill(w, (2, y, 2, 2))
        g.fill(w, (1, 1, 4, 2))
        for i in range(8):
            g.fill(w, (6 + i, 12 - i, 2, 2))
        g.fill(w, (9, 3, 7, 2)); g.fill(w, (14, 3, 2, 7))
    elif kind == "deep":      # a long arc downfield
        pygame.draw.lines(g, w, False, [(1, 14), (3, 8), (7, 4), (12, 4)], 2)
        poly(g, w, [(11, 0), (15, 5), (10, 9)])
    return g


def call_grid(kind):
    """The defense call's own picture (option 1)."""
    g = pygame.Surface((16, 16), pygame.SRCALPHA)
    w = WHITE
    if kind == "toss":        # turn the edge back inside
        g.fill(w, (13, 1, 3, 14)); g.fill(w, (5, 7, 7, 2)); pygame.draw.polygon(g, w, [(6, 3), (6, 12), (1, 8), (1, 7)])
    elif kind == "option":    # an eye
        pygame.draw.ellipse(g, w, (0, 3, 16, 10)); pygame.draw.ellipse(g, CLEAR, (2, 5, 12, 6)); g.fill(w, (6, 6, 4, 4))
    elif kind == "inside":    # a brick wall
        for y, xs in ((2, (0, 8)), (7, (-4, 4, 12)), (12, (0, 8))):
            for x in xs:
                g.fill(w, R(x, y, 7, 4).clip(R(0, 0, 16, 16)))
    elif kind == "screen":    # a magnifying glass
        pygame.draw.circle(g, w, (6, 6), 6, 2)
        for i in range(5):
            g.fill(w, (10 + i, 10 + i, 2, 2))
    elif kind == "pa":        # not fooled: a mask
        pygame.draw.ellipse(g, w, (0, 3, 16, 9)); g.fill(CLEAR, (3, 6, 3, 2)); g.fill(CLEAR, (10, 6, 3, 2)); g.fill(CLEAR, (6, 10, 4, 2)); g.fill(w, (0, 2, 3, 4)); g.fill(w, (13, 2, 3, 4))
    elif kind == "deep":      # a roof over the top
        pygame.draw.lines(g, w, False, [(0, 8), (7, 1), (8, 1), (15, 8)], 3); g.fill(w, (3, 12, 3, 3)); g.fill(w, (10, 12, 3, 3))
    return g


def stop_symbol(kind, side):
    """The play it stops, with a stop badge in the corner (option 2)."""
    pic = pygame.Surface((side + side // 2, side), pygame.SRCALPHA)
    pic.blit(pygame.transform.scale(play_grid(kind), (side, side)), (0, 0))
    badge = pygame.Surface((9, 9), pygame.SRCALPHA)
    pygame.draw.circle(badge, INK, (4, 4), 4)
    for i in range(5):
        badge.fill(GOLD, (2 + i, 2 + i, 1, 1)); badge.fill(GOLD, (6 - i, 2 + i, 1, 1))
    k = side // 16
    pic.blit(pygame.transform.scale(badge, (9 * k, 9 * k)), (pic.get_width() - 9 * k, side - 9 * k))
    return pic


def art_for(kind, defense, side, style):
    if not defense:
        return pygame.transform.scale(play_grid(kind), (side, side))
    return stop_symbol(kind, side) if style == 2 else pygame.transform.scale(call_grid(kind), (side, side))


def pips(s, x, y, n, off):
    for i in range(4):
        s.fill((SLOT if i >= n else (70, 110, 86) if off else (92, 214, 120)), (x + i * 9, y, 7, 8))


def hand_card(s, box, kind, *, defense=False, style=2, tag=None, rarity="common", on=False, dim=False, pos=("QB", "RB"),
              yds=7, clock=22, bars=(4, 4)):
    box = R(box)
    if on:
        box = box.move(0, -8)
    rbox(s, box.move(0, 5), INK)
    rbox(s, box, GOLD if on else rar(rarity))
    inner = box.inflate(-6, -6)
    rbox(s, inner, WELL, 6)
    run = kind in ("toss", "option", "inside")
    color = GREEN if defense else RED if run else BLUE
    art = R(inner.x + 4, inner.y + 4, inner.w - 8, 54)
    rbox(s, art, color, 4)
    pic = art_for(kind, defense, 48, style)
    s.blit(pic, pic.get_rect(center=art.center))
    names = (CALLS if defense else NAMES)[kind]
    y = art.bottom + 3
    for line in names:
        fit(s, line, R(inner.x + 2, y, inner.w - 4, 17)); y += 17
    if tag:
        text(s, tag, (inner.centerx, y), 17, GOLD, "midtop")
    y = art.bottom + 54
    for i, code in enumerate(pos):
        text(s, code, (inner.x + 6, y + i * 18), 17, MUTED)
        pips(s, inner.right - 41, y + 4 + i * 18, bars[i], dim)
    if defense:
        text(s, "STOPS", (inner.centerx, inner.bottom - 34), 17, MUTED, "midtop")
        fit(s, " ".join(NAMES[kind]).replace("READ ", ""), R(inner.x + 2, inner.bottom - 19, inner.w - 4, 16), (17,), WHITE)
    else:
        for x, big, small in ((inner.x + inner.w // 4 + 2, str(yds), "YDS"), (inner.right - inner.w // 4 - 2, f"{clock}S", "CLOCK")):
            text(s, big, (x, inner.bottom - 36), 18, WHITE, "midtop"); text(s, small, (x, inner.bottom - 17), 17, MUTED, "midtop")
    if dim:
        veil = pygame.Surface(box.size, pygame.SRCALPHA); veil.fill((24, 29, 32, 135)); s.blit(veil, box)


def team_box(s, box, name, score, color, flip=False):
    box = R(box)
    rbox(s, box.move(0, 4), INK); rbox(s, box, color)
    rbox(s, box.inflate(-8, -8), tuple(int(c * .55) for c in color), 6)
    text(s, name, (box.right - 16, box.y + 12) if flip else (box.x + 86, box.y + 12), 18, WHITE, "topright" if flip else "topleft")
    text(s, str(score), (box.right - 16, box.bottom - 10) if flip else (box.x + 86, box.bottom - 10), 36, WHITE, "bottomright" if flip else "bottomleft")
    h = helmet_sprite(color, 52)
    if not flip:
        h = pygame.transform.flip(h, True, False)
    s.blit(h, h.get_rect(midleft=(box.x + 14, box.centery)))


def deck_box(s, box, title, draw, disc):
    panel(s, box, title)
    box = R(box)
    back = R(box.x + 16, box.y + 40, 70, 100)
    rbox(s, back.move(0, 4), INK); rbox(s, back, (240, 190, 50)); rbox(s, back.inflate(-8, -8), NAVY, 6)
    text(s, "M", back.center, 27, WHITE, "center")
    slot = back.move(82, 0)
    rbox(s, slot, WELL)
    text(s, "EMPTY", slot.center, 17, MUTED, "center")
    for r, n, word in ((back, draw, "DRAW"), (slot, disc, "DISCARD")):
        text(s, str(n), (r.centerx, r.bottom + 8), 27, WHITE, "midtop"); text(s, word, (r.centerx, r.bottom + 38), 17, MUTED, "midtop")


def match(style, gray):
    s = pygame.Surface((1280, 720))
    if gray:
        s.fill((36, 42, 46))
    else:
        turf(s)
    team_box(s, (16, 8, 432, 92), "MOLLY", 7, NAVY)
    for i, p in enumerate(POS):
        b = R(200 + i % 4 * 60, 34 + i // 4 * 26, 54, 22)
        rbox(s, b, GREEN if i in (1, 3, 5) else SLOT, 4); text(s, p, b.center, 17, WHITE, "center")
    rbox(s, R(460, 12, 360, 92), INK); rbox(s, R(460, 8, 360, 92), WELL)
    text(s, "06:54", (592, 14), 36, GOLD, "midtop")
    text(s, "2ND & 9 · OWN 36", (592, 56), 18, WHITE, "midtop"); text(s, "1ST HALF · WEEK 5 · 3-1", (592, 78), 17, MUTED, "midtop")
    button(s, (726, 18, 84, 40), "PAUSE", (84, 97, 105), size=17)
    team_box(s, (832, 8, 432, 92), "GRIFFINS", 0, (196, 150, 20), True)
    field = pygame.image.load(HERE / "match-field.png")
    rbox(s, R(12, 112, 1256, 290), INK); s.blit(field, (16, 116))
    panel(s, (16, 408, 1248, 58))
    text(s, "GRIFFINS SET THEIR DEFENSE", (34, 416), 27); text(s, "THEIR SCHEME IS HIDDEN", (34, 444), 17, MUTED)
    text(s, "YOUR BALL · PLAY A CARD", (1130, 436), 18, GOLD, "midright"); button(s, (1146, 415, 104, 38), "KICK", BLUE)
    deck_box(s, (16, 480, 192, 232), "OFFENSE", 5, 0); deck_box(s, (1072, 480, 192, 232), "DEFENSE", 3, 1)
    text(s, "OFFENSE HAND", (232, 482), 18); text(s, "DEFENSE HAND", (644, 482), 18, MUTED)
    w = 114
    for i, d in enumerate((dict(kind="deep", tag="LAST 2:00", rarity="rare", on=True, pos=("QB", "WR"), yds=13, clock=32),
                           dict(kind="toss", tag="GROWS +2", rarity="rare", yds=9), dict(kind="inside", pos=("OL", "RB"), yds=6, clock=21, bars=(4, 3)))):
        hand_card(s, (232 + i * (w + 10), 508, w, 200), **d)
    for i, d in enumerate((dict(kind="screen", tag="TIRES", rarity="very_rare", pos=("DL", "CB")), dict(kind="option", pos=("S", "DL")))):
        hand_card(s, (644 + i * (w + 10), 508, w, 200), defense=True, style=style, dim=True, **d)
    b = R(892, 508, w, 200); rbox(s, b, WELL); text(s, "ACTIVE CALL", b.center, 17, MUTED, "center")
    return s


def symbols():
    s = pygame.Surface((1280, 720)); turf(s)
    panel(s, (20, 14, 1240, 224), "PLAYS")
    panel(s, (20, 250, 1240, 224), "DEFENSE CALLS · OPTION 1: EACH CALL HAS ITS OWN SYMBOL")
    panel(s, (20, 486, 1240, 224), "DEFENSE CALLS · OPTION 2: THE PLAY IT STOPS, WITH A STOP BADGE")
    for row, (defense, style) in enumerate(((False, 0), (True, 1), (True, 2))):
        for i, kind in enumerate(KINDS):
            b = R(44 + i * 202, 46 + row * 236, 182, 180)
            rbox(s, b, WELL)
            color = GREEN if defense else RED if i < 3 else BLUE
            art = R(b.x + 8, b.y + 8, b.w - 16, 116)
            rbox(s, art, color, 4)
            pic = art_for(kind, defense, 96, style)
            s.blit(pic, pic.get_rect(center=art.center))
            fit(s, " ".join((CALLS if defense else NAMES)[kind]), R(b.x, art.bottom + 6, b.w, 20))
            fit(s, ("STOPS " + " ".join(NAMES[kind]).replace("READ ", "")) if defense else ("RUN" if i < 3 else "PASS"), R(b.x, art.bottom + 26, b.w, 18), (17,), MUTED)
    return s
