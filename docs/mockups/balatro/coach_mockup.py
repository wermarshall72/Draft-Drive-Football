"""Draws step 22K's coach pictures and the new shop (sample data, reference only).

Run from the project folder: SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/coach_mockup.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import shop_mockup as M
from coach_art import tile
from shop_mockup import BLUE, BOX, EDGE, GOLD, GREEN, INK, MUTED, ORANGE, R, RED, WELL, WHITE, fit, pygame, rar, rbox, text
from src.ui.football_card_art import diagram
from src.ui.pixel_font import kit_font

P = pygame.draw

COACHES = [
    ("common", "TWO-MINUTE DRILL", "Offense +5% power", "two_minute", 3),
    ("common", "FRONT SEVEN FILM", "Defense +5% power", "film", 3),
    ("common", "4TH-QTR CONDITIONING", "Tired offense stays stronger", "dumbbell", 3),
    ("common", "IRON LUNGS", "Tired defense stays stronger", "lungs", 3),
    ("common", "GO-FOR-IT COACH", "4th down plays +2 yards", "fourth", 3),
    ("common", "SPECIAL TEAMS COACH", "Better returns and kicks", "special", 3),
    ("uncommon", "HALFTIME ADJUSTMENTS", "Behind at half: +5 power", "board", 3),
    ("uncommon", "TEMPO INSTALL", "Your plays use 10% less clock", "tempo", 3),
    ("uncommon", "VERTICAL THREAT", "Deep passes gain 10% more", "vertical", 3),
    ("uncommon", "BALL-SECURITY CLINIC", "20% fewer interceptions", "lock", 3),
    ("uncommon", "BALANCED ATTACK", "Switch run and pass: +2 yards", "scale", 3),
    ("uncommon", "KEEP THE CHAINS", "1st downs: +1 yard, up to +3", "chains", 3),
    ("uncommon", "SMALL PLAYBOOK", "8 or fewer cards: +2 yards", "small_book", 3),
    ("rare", "NEXT MAN UP", "Tired offense keeps 75%", "next_man", 4),
    ("rare", "DEEP ROTATION", "Tired defense keeps 75%", "rotation", 4),
    ("rare", "MULTIPLE LOOKS", "+1 yard per kind of play run", "looks", 4),
    ("rare", "IDENTITY OFFENSE", "6+ of a kind: +2 yards", "sword", 4),
    ("rare", "IDENTITY DEFENSE", "6+ of a kind: rival -2 yards", "wall", 4),
    ("rare", "WAR CHEST", "+1 power per 5 AP saved", "chest", 4),
    ("rare", "WIN STREAK", "+1 power per win in a row", "streak", 4),
    ("very_rare", "COACH OF THE YEAR", "+2 power per other coach", "trophy", 6),
]


def frame(s, box, rarity):
    rbox(s, box.move(0, 5), INK); rbox(s, box, rar(rarity)); rbox(s, box.inflate(-6, -6), WELL, 6)
    price = R(box.x + 7, box.bottom - 34, box.w - 14, 25)
    return R(box.x + 7, box.y + 7, box.w - 14, price.y - box.y - 11), price


def wrap(words, width, size=17):
    lines = [""]
    for w in words.split():
        t = (lines[-1] + " " + w).strip()
        if kit_font(size).size(t)[0] <= width or not lines[-1]:
            lines[-1] = t
        else:
            lines.append(w)
    return lines


def coach_card(s, box, i, ap=None, lift=False):
    rarity, name, line, kind, cost = COACHES[i]
    box = R(box)
    body, price = frame(s, box, rarity)
    s.blit(tile(kind, 78), (body.x, body.y))
    x = body.x + 84
    text(s, "COACH", (x, body.y), 17, GOLD)
    for k, l in enumerate(wrap(name, body.right - x)[:3]):
        text(s, l, (x, body.y + 20 + k * 18), 17)
    rows = wrap(line, body.w)
    for k, l in enumerate(rows[:2]):
        text(s, l, (body.centerx, body.bottom - 18 * len(rows) + k * 18), 17, MUTED, "midtop")
    M.button(s, price, "", ORANGE, ap or cost)


def service_card(s, box, rarity, band, color, name, line, ap, paint):
    box = R(box)
    body, price = frame(s, box, rarity)
    b = R(body.x, body.y, body.w, 20); rbox(s, b, color, 3); text(s, band, b.center, 17, WHITE, "center")
    art = R(body.x, b.bottom + 4, 78, body.bottom - b.bottom - 4); rbox(s, art, color, 4); paint(art)
    x = art.right + 6
    for k, l in enumerate(wrap(name, body.right - x)):
        text(s, l, (x, art.y + k * 18), 17)
    rows = wrap(line, body.right - x)
    for k, l in enumerate(rows):
        text(s, l, (x, body.bottom - 18 * len(rows) + k * 18), 17, GOLD if "AP" in line else MUTED)
    M.button(s, price, "", ORANGE, ap)


def pay_paint(s, kind, color):
    def paint(art):
        d = diagram(kind, color, 36, 30, 2)
        s.blit(d, d.get_rect(center=art.center))
        c = (art.right - 15, art.bottom - 15)
        P.circle(s, INK, c, 16); P.circle(s, GOLD, c, 14); P.circle(s, (255, 226, 130), c, 11)
        text(s, "AP", (c[0] + 1, c[1]), 17, INK, "center")
    return paint


def nil_card(s, box, who, name, ap=4):
    box = R(box)
    body, price = frame(s, box, "rare")
    art = R(body.x, body.y, 78, body.h); rbox(s, art, M.SLOT, 4)
    M.draw_draft_player(s, art.inflate(-10, -6), M.LOOKS[who])
    c = (art.right - 13, art.y + 13)
    P.circle(s, INK, c, 13); P.circle(s, GOLD, c, 11); text(s, "+1", c, 17, INK, "center")
    x = art.right + 6; w = body.right - x
    fit(s, name, R(x, body.y + 2, w, 20)); text(s, "SPONSOR", (x + w // 2, body.y + 32), 17, GOLD, "center")
    text(s, "+1 AP", (x + w // 2, body.y + 60), 27, GOLD, "center")
    fit(s, "EVERY SHOP", R(x, body.bottom - 20, w, 18), (17,), MUTED)
    M.button(s, price, "", ORANGE, ap)


def coach_tile(s, box, i=None, hover=False):
    b = R(box)
    if i is None:
        rbox(s, b, WELL); text(s, "OPEN SPOT", b.center, 17, MUTED, "center"); return
    rarity, name, line, kind, cost = COACHES[i]
    rbox(s, b, GOLD if hover else rar(rarity)); rbox(s, b.inflate(-4, -4), WELL, 6)
    s.blit(tile(kind, 46), (b.x + 4, b.y + 3))
    x = b.x + 64
    text(s, name, (x, b.y + 7), 17)
    text(s, line, (x, b.y + 28), 17, MUTED)
    M.button(s, (b.right - 78, b.y + 13, 70, 24), f"SELL {cost // 2}", (84, 97, 105), size=17)


def sheet():
    s = pygame.Surface((1420, 1240)); s.fill((36, 40, 45))
    y = 14
    for title, rarity, note in (("COMMON", "common", "FROM WEEK 1"), ("UNCOMMON", "uncommon", "FROM WEEK 3"),
                                ("RARE", "rare", "FROM WEEK 5"), ("VERY RARE", "very_rare", "FROM WEEK 7")):
        text(s, title, (20, y), 18, rar(rarity)); text(s, note, (160, y), 17, MUTED)
        row = [i for i, c in enumerate(COACHES) if c[0] == rarity]
        for k, i in enumerate(row):
            coach_card(s, (20 + k * 198, y + 24, 189, 186), i)
        if rarity == "very_rare":
            text(s, "ONE-TIME CARDS AND THE GOLD PLAYER UPGRADE", (290, y), 18, GOLD)
            x = 218
            nil_card(s, (x, y + 24, 189, 186), 3, "O-LINE")
            body, price = frame(s, R(x + 198, y + 24, 189, 186), "very_rare")
            s.blit(tile("bye", 78), (body.x, body.y))
            for k, l in enumerate(("BYE", "WEEK")):
                text(s, l, (body.x + 84, body.y + 20 + k * 18), 17)
            text(s, "Skip this week's", (body.centerx, body.bottom - 36), 17, MUTED, "midtop"); text(s, "game, once a run", (body.centerx, body.bottom - 18), 17, MUTED, "midtop")
            M.button(s, price, "", ORANGE, 6)
            for k, (n, d, c) in enumerate((("RUN PAYDAY", "inside", RED), ("PASS PAYDAY", "deep", BLUE),
                                           ("RUN STOP PAYDAY", "d_inside", RED), ("PASS STOP PAYDAY", "d_deep", BLUE))):
                service_card(s, (20 + k * 198, y + 254, 189, 186), "uncommon", "PAYDAY", c, n, f"Pays {(4, 3, 2, 3)[k]} AP", 2, pay_paint(s, d, c))
        y += 250
    return s


def play_card(s, box, rarity, kind, color, band, name, lines, ap):
    def paint(art):
        d = diagram(kind, color, 36, 36, 2); s.blit(d, d.get_rect(center=art.center))
    box = R(box)
    body, price = frame(s, box, rarity)
    b = R(body.x, body.y, body.w, 20); rbox(s, b, color, 3); text(s, band, b.center, 17, WHITE, "center")
    art = R(body.x, b.bottom + 4, 78, body.bottom - b.bottom - 4); rbox(s, art, color, 4); paint(art)
    x = art.right + 6; w = body.right - x
    for k, l in enumerate(name):
        fit(s, l, R(x, art.y + k * 18, w, 18))
    for k, l in enumerate(lines):
        fit(s, l, R(x, body.bottom - 18 * (len(lines) - k), w, 18), (17,), MUTED)
    M.button(s, price, "", ORANGE, ap)


def shop():
    s = pygame.Surface((1280, 720)); M.turf(s); M.header(s)
    slots = lambda px: [R(px + 10 + i % 2 * 199, 132 + i // 2 * 173, 189, 160) for i in range(6)]
    M.panel(s, (20, 98, 408, 552), "TEAM", "PLAYERS + COACHES")
    M.panel(s, (440, 98, 408, 552), "PLAYBOOK", "PLAYS + CALLS")
    t = slots(20); b = slots(440)
    M.card(s, t[0], M.TEAM[0][0], M.TEAM[0][1], **M.TEAM[0][2])
    coach_card(s, t[1], 10)
    nil_card(s, t[2], 3, "O-LINE")
    coach_card(s, t[3], 18)
    play_card(s, b[0], "common", "deep", BLUE, "PASS", ("DEEP", "PASS"), ("QB + WR", "12 YDS  32S"), 2)
    play_card(s, b[1], "common", "toss", RED, "RUN", ("TOSS", "RUN"), ("QB + RB", "7 YDS  22S"), 2)
    play_card(s, b[2], "common", "d_option", RED, "DEFENSE CALL", ("QB SPY",), ("S + DL", "STOPS OPTION"), 2)
    service_card(s, b[3], "uncommon", "PAYDAY", RED, "RUN PAYDAY", "Pays 4 AP", 2, pay_paint(s, "inside", RED))
    for bank in (t, b):
        M.locked(s, bank[4], 5, 4); M.locked(s, bank[5], 6, None)
    M.panel(s, (860, 98, 400, 552), "YOUR PLAYERS", "POWER")
    for i in range(8):
        q = R(870 + (i // 4) * 193, 130 + i % 4 * 51, 187, 46)
        rbox(s, q.inflate(2, 2), EDGE); M.player_tile(s, q, i)
    text(s, "YOUR COACHES", (874, 338), 18); text(s, "3 / 5", (1246, 338), 17, MUTED, "topright")
    for k, i in enumerate((4, 14, 7, None, None)):
        coach_tile(s, (870, 361 + k * 57, 380, 52), i, hover=False)
    y = 662
    M.button(s, (20, y, 240, 44), "NEXT DAY", ORANGE, 2)
    M.button(s, (272, y, 150, 44), "PLAYBOOK", BLUE); M.button(s, (434, y, 190, 44), "DEPTH CHART", BLUE)
    text(s, "Next Day costs 1 AP more each time.", (797, y + 22), 17, WHITE, "center")
    M.button(s, (970, y, 290, 44), "START MATCH", GREEN)
    return s


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
    pygame.image.save(sheet(), out / "coach-pictures.png")
    pygame.image.save(shop(), out / "shop-22k.png")
