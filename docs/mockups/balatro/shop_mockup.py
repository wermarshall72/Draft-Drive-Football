"""Draws the two shop layouts for the Balatro-style look (sample data, reference only).

Run from the project folder: SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/shop_mockup.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import pygame

pygame.init()
pygame.display.set_mode((1280, 720))
from src.engine.football_appearance import FootballPlayerAppearance as Look
from src.ui import pixel
from src.ui.coach_art import draw_coach_portrait
from src.ui.pixel_font import glyph_rows, kit_font
from src.ui.player_art import draw_draft_player, player_head
from src.ui.style import RARITY_COLORS
from src.ui.team_helmet import helmet_sprite

R = pygame.Rect
WHITE, MUTED, INK = (250, 250, 246), (168, 180, 186), (20, 24, 27)
BOX, WELL, SLOT, EDGE = (50, 57, 63), (30, 35, 39), (66, 77, 84), (88, 101, 109)
RED, GREEN, ORANGE, BLUE = (232, 84, 76), (52, 168, 112), (240, 150, 34), (52, 132, 220)
GOLD, PURPLE = (255, 200, 72), (150, 108, 214)
NAVY = (24, 44, 120)
RARITY = {str(getattr(k, "value", k)).lower().replace(" ", "_"): v for k, v in RARITY_COLORS.items()}


def rar(name):
    return pygame.Color(RARITY[name])


def rbox(s, box, color, radius=8):
    """A filled box with stepped pixel corners."""
    x, y, w, h = box
    for i, cut in enumerate((6, 4, 2)[: max(1, radius // 3)]):
        pygame.draw.rect(s, color, (x + cut, y + i * 2, w - 2 * cut, h - i * 4))
    k = max(1, radius // 3) * 2
    pygame.draw.rect(s, color, (x, y + k, w, h - 2 * k))


def text(s, words, pos, size=17, color=WHITE, at="topleft", drop=False):
    pic = kit_font(size).render(words, True, color)
    r = pic.get_rect(**{at: pos})
    s.blit(pic, r)
    return r


def fit(s, words, box, sizes=(18, 17), color=WHITE):
    for size in sizes:
        if kit_font(size).size(words)[0] <= box.w:
            break
    return text(s, words, box.center, size, color, "center")


def button(s, box, label, color, price=None, size=18, sub=None):
    box = R(box)
    rbox(s, box.move(0, 4), INK)
    rbox(s, box, color)
    f = kit_font(size)
    if price is None:
        if sub:
            text(s, label, (box.centerx, box.y + 6), size, WHITE, "midtop")
            text(s, sub, (box.centerx, box.bottom - 4), 17, WHITE, "midbottom")
        else:
            text(s, label, box.center, size, WHITE, "center")
        return
    icon = pixel.icon("whistle", WHITE)
    cost = f"{price} AP"
    lw = f.size(label)[0] + 12 if label else 0
    w = lw + icon.get_width() + 6 + f.size(cost)[0]
    x = box.centerx - w // 2
    if label:
        text(s, label, (x, box.centery), size, WHITE, "midleft")
    s.blit(icon, icon.get_rect(midleft=(x + lw, box.centery)))
    text(s, cost, (x + lw + icon.get_width() + 6, box.centery), size, WHITE, "midleft")


def turf(s):
    for i in range(0, 1280, 80):
        s.fill((44, 88, 62) if i // 80 % 2 else (48, 94, 67), (i, 0, 80, 720))
    for x in range(0, 1280, 160):
        s.fill((66, 112, 84), (x, 0, 2, 720))
        for y in range(8, 720, 16):
            for d in (32, 64, 96, 128):
                if y < 24 or 340 < y < 376 or y > 696:
                    s.fill((62, 108, 80), (x + d, y, 2, 6))


def panel(s, box, title=None, note=None, color=WHITE):
    box = R(box)
    rbox(s, box.move(0, 5), (24, 44, 34), 9)
    rbox(s, box, BOX, 9)
    if title:
        text(s, title, (box.x + 14, box.y + 9), 18, color)
        if note:
            text(s, note, (box.right - 14, box.y + 9), 17, MUTED, "topright")


def sign(s, x, y):
    """SHOP in scoreboard bulbs; some bulbs brighter, as mid-shimmer."""
    board = R(x, y, 164, 58)
    rbox(s, board.move(0, 4), INK)
    rbox(s, board, WELL)
    n = 0
    for i, letter in enumerate("SHOP"):
        for r, row in enumerate(glyph_rows(letter)):
            for c, dot in enumerate(row):
                p = (x + 13 + (i * 6 + c) * 6, y + 11 + r * 6)
                lit = dot == "#"
                hot = lit and 7 <= i * 6 + c - r // 2 <= 10
                pygame.draw.circle(s, (255, 255, 235) if hot else GOLD if lit else (44, 50, 54), p, 3 if lit else 2)


def looks():
    skins = [(150, 98, 66), (224, 172, 128), (98, 62, 42), (196, 140, 98)]
    keys = ["quarterback", "running_back", "wide_receiver", "lineman", "lineman", "linebacker",
            "defensive_back", "defensive_back"]
    return [Look(k, skins[i % 4], NAVY, (240, 190, 50)) for i, k in enumerate(keys)]


LOOKS = looks()
POS = ["QB", "RB", "WR", "OL", "DL", "LB", "CB", "S"]
POWER = ["52.8", "48", "66", "46.8", "56.7", "55.7", "53.6", "55.7"]


def symbol(kind, side):
    """One bold symbol per play type, drawn on a 16 x 16 grid."""
    g = pygame.Surface((16, 16), pygame.SRCALPHA)
    w = WHITE
    if kind == "deep":      # a ball's long arc
        pygame.draw.lines(g, w, False, [(1, 14), (3, 8), (7, 4), (12, 4)], 2)
        pygame.draw.polygon(g, w, [(11, 0), (15, 5), (10, 9)])
    elif kind == "toss":    # sweep wide, then up
        pygame.draw.lines(g, w, False, [(1, 12), (9, 12), (11, 10), (11, 5)], 2)
        pygame.draw.polygon(g, w, [(7, 6), (15, 6), (11, 1)])
    elif kind == "spy":     # an eye in a shield
        pygame.draw.polygon(g, w, [(2, 1), (13, 1), (13, 9), (8, 15), (7, 15), (2, 9)])
        pygame.draw.ellipse(g, INK, (4, 4, 8, 5))
        g.fill(w, (7, 5, 2, 3))
    elif kind == "clock":
        pygame.draw.circle(g, w, (8, 8), 7, 2)
        g.fill(w, (7, 4, 2, 5)); g.fill(w, (7, 8, 5, 2))
    return pygame.transform.scale(g, (side, side))


def card(s, box, rarity, kind, **d):
    box = R(box)
    rbox(s, box.move(0, 5), INK)
    rbox(s, box, rar(rarity))
    inner = box.inflate(-6, -6)
    rbox(s, inner, WELL, 6)
    price = R(inner.x + 4, inner.bottom - 31, inner.w - 8, 25)
    body = R(inner.x + 4, inner.y + 4, inner.w - 8, price.y - inner.y - 8)
    if kind == "player":
        art = R(body.x, body.y, 66, body.h)
        rbox(s, art, SLOT, 4)
        draw_draft_player(s, art.inflate(-4, -6), LOOKS[d["who"]])
        x = art.right + 8
        w = body.right - x
        fit(s, d["name"], R(x, body.y + 2, w, 20))
        text(s, d["big"], (x + w // 2, body.y + 44), 27, d.get("color", GREEN), "center")
        fit(s, d["sub"], R(x, body.bottom - 38, w, 18), (17,))
        fit(s, d["length"], R(x, body.bottom - 20, w, 18), (17,), MUTED)
    elif kind == "coach":
        art = R(body.x, body.y, 60, 58)
        rbox(s, art, SLOT, 4)
        draw_coach_portrait(s, art.inflate(-4, -4), d["who"], pygame.Color(*NAVY))
        x = art.right + 6
        text(s, "COACH", (x, body.y), 17, GOLD)
        for i, line in enumerate(d["name"]):
            text(s, line, (x, body.y + 18 + i * 18), 17)
        for i, line in enumerate(d["lines"]):
            text(s, line, (body.centerx, body.bottom - 36 + i * 18), 17, MUTED, "midtop")
    else:
        band = R(body.x, body.y, body.w, 20)
        rbox(s, band, d["color"], 3)
        text(s, d["band"], band.center, 17, WHITE, "center")
        art = R(body.x, band.bottom + 4, 58, body.bottom - band.bottom - 4)
        rbox(s, art, d["color"], 4)
        pic = symbol(d["sym"], 48)
        s.blit(pic, pic.get_rect(center=art.center))
        x = art.right + 6
        w = body.right - x
        for i, line in enumerate(d["name"]):
            fit(s, line, R(x, band.bottom + 4 + i * 18, w, 18))
        for i, line in enumerate(d["lines"]):
            fit(s, line, R(x, body.bottom - 18 * (len(d["lines"]) - i), w, 18), (17,), MUTED)
    button(s, price, "", ORANGE, d["ap"])


def locked(s, box, number, ap):
    box = R(box)
    rbox(s, box, WELL)
    pixel.draw_icon(s, "lock", MUTED, scale=2, center=(box.centerx, box.y + 34))
    text(s, f"SLOT {number}", (box.centerx, box.y + 66), 18, MUTED, "center")
    if ap:
        button(s, (box.x + 7, box.bottom - 34, box.w - 14, 25), "", (84, 97, 105), ap)
    else:
        text(s, f"UNLOCK SLOT {number - 1} FIRST", (box.centerx, box.bottom - 24), 17, MUTED, "center")


TEAM = [
    ("uncommon", "player", dict(who=1, name="RB", big="+2", sub="POWER", length="WHOLE RUN", ap=3)),
    ("rare", "coach", dict(who="air_raid", name=("VERTICAL", "THREAT"), lines=("Deep passes", "gain 10% more"), ap=3)),
    ("common", "player", dict(who=6, name="CB", big="+10", sub="STAMINA", length="NEXT GAME", ap=2)),
    ("rare", "player", dict(who=3, name="O-LINE", big="+1 AP", sub="EVERY SHOP", length="WHOLE RUN", ap=4, color=GOLD)),
]
BOOK = [
    ("common", "play", dict(band="PASS", color=BLUE, sym="deep", name=("DEEP", "PASS"), lines=("QB + WR", "12 YDS  32S"), ap=2)),
    ("common", "play", dict(band="RUN", color=RED, sym="toss", name=("TOSS", "RUN"), lines=("QB + RB", "7 YDS  22S"), ap=2)),
    ("common", "play", dict(band="DEFENSE CALL", color=GREEN, sym="spy", name=("QB SPY",), lines=("S + DL", "STOPS OPTION"), ap=2)),
    ("rare", "play", dict(band="CARD EFFECT", color=PURPLE, sym="clock", name=("LAST 2:00",), lines=("DEEP PASS", "HALF CLOCK"), ap=2)),
]
COACHES = [("ground_and_pound", ("GO-FOR-IT", "COACH"), "4th down: +2 yds", "uncommon", 1),
           ("pressure_blitz", ("DEEP", "ROTATION"), "Tired: keep 75%", "rare", 1),
           ("pro_style", ("TEMPO", "INSTALL"), "10% less clock", "rare", 1)]


def header(s):
    sign(s, 20, 12)
    text(s, "WEEK 5 · DAY 2", (20, 76), 17, WHITE)
    rbox(s, R(200, 12, 484, 72), BOX)
    text(s, "WON WEEK 4  31-24", (216, 20), 17, (110, 226, 150))
    text(s, "WEEK 5", (668, 20), 17, GOLD, "topright")
    results = "WWLW"
    for i in range(13):
        x = 222 + i * 35 + (10 if i > 9 else 0)
        if i < 12:
            s.fill(EDGE, (x + 10, 58, 28, 2))
        c = {"W": GREEN, "L": RED}.get(results[i] if i < 4 else "", WELL)
        size = 22 if i == 4 else 14
        r = R(0, 0, size, size); r.center = (x + 5, 59)
        if i == 3:
            pygame.draw.rect(s, WHITE, r.inflate(6, 6), 2)
        pygame.draw.rect(s, GOLD if i == 4 else c, r)
    rbox(s, R(696, 12, 284, 72), BOX)
    h = helmet_sprite((226, 150, 30), 48)
    s.blit(h, h.get_rect(midleft=(708, 48)))
    text(s, "NEXT OPPONENT", (782, 24), 17, MUTED)
    text(s, "MINERS", (782, 46), 27)
    rbox(s, R(992, 12, 130, 72), WELL)
    s.blit(pixel.icon("whistle", GOLD), (1006, 40))
    text(s, "14", (1036, 48), 36, GOLD, "midleft")
    text(s, "AP", (1108, 54), 18, GOLD, "midright")
    button(s, (1134, 12, 126, 68), "PAUSE", (84, 97, 105), sub="ESC")


def footer(s, y=662):
    button(s, (20, y, 240, 44), "NEXT DAY", GREEN, 2)
    button(s, (272, y, 150, 44), "PLAYBOOK", BLUE)
    button(s, (434, y, 190, 44), "DEPTH CHART", BLUE)
    text(s, "Next Day goes up 1 AP each time.", (800, y + 14), 17, WHITE, "center")
    text(s, "Unspent AP carries over.", (800, y + 32), 17, WHITE, "center")
    button(s, (970, y, 290, 44), "START MATCH", RED)


def offers(s, box, title, note, items, cols, prices):
    panel(s, box, title, note)
    box = R(box)
    rows = 6 // cols
    gap = 10
    w = (box.w - 20 - gap * (cols - 1)) // cols
    h = (box.h - 34 - 10 - (gap + 3) * (rows - 1)) // rows
    for i in range(6):
        b = R(box.x + 10 + i % cols * (w + gap), box.y + 34 + i // cols * (h + gap + 3), w, h)
        if i < 4:
            card(s, b, items[i][0], items[i][1], **items[i][2])
        else:
            locked(s, b, i + 1, prices[i - 4])


def coach_tile(s, b, i):
    b = R(b)
    if i >= 3:
        rbox(s, b, WELL)
        text(s, "OPEN SPOT", b.center, 17, MUTED, "center")
        return
    who, name, line, rarity, sell = COACHES[i]
    rbox(s, b, rar(rarity))
    rbox(s, b.inflate(-6, -6), WELL, 6)
    art = R(b.x + 7, b.y + 7, b.h - 14, b.h - 14)
    rbox(s, art, SLOT, 4)
    draw_coach_portrait(s, art.inflate(-4, -4), who, pygame.Color(*NAVY))
    x = art.right + 8
    if b.h > 70:
        text(s, name[0], (x, b.y + 8), 17); text(s, name[1], (x, b.y + 25), 17)
        text(s, line, (x, b.bottom - 27), 17, MUTED)
        button(s, (b.right - 54, b.y + 9, 46, 22), "SELL", (84, 97, 105), size=17)
    else:
        text(s, " ".join(name), (x, b.y + 7), 17)
        text(s, line, (x, b.y + 26), 17, MUTED)
        button(s, (b.right - 82, b.y + 11, 72, 24), "SELL", (84, 97, 105), size=17)


def player_tile(s, b, i):
    b = R(b)
    rbox(s, b, BOX)
    head = player_head(LOOKS[i], b.h - 4)
    s.blit(head, head.get_rect(midleft=(b.x + 5, b.centery)))
    text(s, POS[i], (b.right - 8, b.y + 6), 18, ORANGE if i < 4 else (110, 200, 236), "topright")
    text(s, POWER[i], (b.right - 8, b.bottom - 6), 18, WHITE, "bottomright")
    if i == 2:
        pygame.draw.circle(s, INK, (b.x + 13, b.y + 13), 10)
        pygame.draw.circle(s, GOLD, (b.x + 13, b.y + 13), 8)
        text(s, "+1", (b.x + 14, b.y + 13), 17, INK, "center")


def layout_a():
    s = pygame.Surface((1280, 720)); turf(s); header(s)
    for i in range(8):
        player_tile(s, (20 + i * 156, 96, 148, 54), i)
    offers(s, (20, 162, 614, 368), "TEAM", "PLAYERS + COACHES", TEAM, 3, (4, None))
    offers(s, (646, 162, 614, 368), "PLAYBOOK", "PLAYS + DEFENSE CALLS", BOOK, 3, (4, None))
    panel(s, (20, 542, 1240, 108))
    text(s, "YOUR", (34, 566), 18); text(s, "COACHES", (34, 588), 18); text(s, "3 / 5", (34, 612), 17, MUTED)
    for i in range(5):
        coach_tile(s, (138 + i * 223, 552, 213, 86), i)
    footer(s)
    return s


def layout_b():
    s = pygame.Surface((1280, 720)); turf(s); header(s)
    offers(s, (20, 98, 408, 552), "TEAM", "PLAYERS + COACHES", TEAM, 2, (4, None))
    offers(s, (440, 98, 408, 552), "PLAYBOOK", "PLAYS + CALLS", BOOK, 2, (4, None))
    panel(s, (860, 98, 400, 552), "YOUR PLAYERS", "POWER")
    for i in range(8):
        b = R(870 + (i // 4) * 193, 130 + i % 4 * 53, 187, 48)
        rbox(s, b.inflate(2, 2), EDGE)
        player_tile(s, b, i)
    text(s, "YOUR COACHES", (874, 352), 18); text(s, "3 / 5", (1246, 352), 17, MUTED, "topright")
    for i in range(5):
        coach_tile(s, (870, 374 + i * 54, 380, 49), i)
    footer(s)
    return s


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
    pygame.image.save(layout_a(), out / "shop-layout-a.png")
    pygame.image.save(layout_b(), out / "shop-layout-b.png")
