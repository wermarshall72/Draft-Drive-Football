"""Draws the choices for plan step 24C, the full-player card. Reference only.

SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/card_look_mockup.py
"""
from lead_card_mockup import CODE, DARK, PASS, RUN, pips, title
from shop_mockup import BOX, EDGE, GOLD, INK, MUTED, ROOT, WELL, WHITE, rbox, text

import pygame

from src.engine.football_appearance import POSITION_ART, FootballPlayerAppearance as Look
from src.engine.football_enums import FootballPosition as P
from src.ui.football_card_art import diagram
from src.ui.player_art import draw_draft_player
from src.ui.style import SKIN_TONES

R = pygame.Rect
YEL = (255, 200, 72)
KIND = {"INSIDE RUN": "inside", "OUTSIDE RUN": "outside", "SHORT PASS": "short", "DEEP PASS": "deep"}
OUT = ROOT / "docs/mockups/balatro/step24c"
TONE = {P.RB: 1, P.LINEBACKERS: 3, P.QB: 0, P.WR: 4, P.O_LINE: 2, P.D_LINE: 4, P.CORNERBACKS: 0, P.SAFETIES: 2}
# One thick arrow for each play, as (x, y) shares of the picture.
ROUTE = {"INSIDE RUN": [(.5, 1), (.5, .1)], "OUTSIDE RUN": [(.3, .92), (.86, .92), (.86, .1)],
         "SHORT PASS": [(.14, .92), (.14, .42), (.86, .42)], "DEEP PASS": [(.14, .92), (.14, .1), (.9, .1)]}


def mix(a, b, k):
    return tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def player(pos, w, h):
    big = pygame.Surface((500, 540), pygame.SRCALPHA)
    draw_draft_player(big, big.get_rect(), Look(POSITION_ART[pos], SKIN_TONES[TONE[pos] % len(SKIN_TONES)],
                                                (24, 44, 120), YEL))
    big = big.subsurface(big.get_bounding_rect())
    k = min(w / big.get_width(), h / big.get_height())
    return pygame.transform.smoothscale(big, (int(big.get_width() * k), int(big.get_height() * k)))


def arrow(s, body, play, color):
    pts = [(body.x + x * body.w, body.y + y * body.h) for x, y in ROUTE[play]]
    for a, b in zip(pts, pts[1:]):
        r = R(min(a[0], b[0]) - 4, min(a[1], b[1]) - 4, abs(a[0] - b[0]) + 8, abs(a[1] - b[1]) + 8)
        pygame.draw.rect(s, color, r)
    (x0, y0), (x, y) = pts[-2:]
    for i in range(6):
        if y0 == y:
            pygame.draw.rect(s, color, (x + 8 - i * 3, y - 2 - i * 3, 3, 4 + i * 6))
        else:
            pygame.draw.rect(s, color, (x - 2 - i * 3, y - 8 + i * 3, 4 + i * 6, 3))


def card(s, box, play, pos, how, bars=4, clock="22S", stops=False):
    color = RUN if "RUN" in play else PASS
    rbox(s, box.move(0, 4), INK); rbox(s, box, EDGE)
    inner = box.inflate(-6, -6); rbox(s, inner, WELL)
    top = 50 if stops else 38
    band = R(inner.x, inner.y, inner.w, top)
    body = R(inner.x, band.bottom, inner.w, inner.h - top - 38)
    rbox(s, band, color); pygame.draw.rect(s, color, (band.x, band.bottom - 8, band.w, 8))
    pygame.draw.rect(s, DARK[color], body)
    clip = s.get_clip(); s.set_clip(body)
    room = body.h - 26
    if how == "drawing":
        pic = diagram(("d_" if stops else "") + KIND[play], DARK[color])
        k = (body.w - 4) / pic.get_width()
        pic = pygame.transform.scale(pic, (int(pic.get_width() * k), int(pic.get_height() * k)))
        pic.set_alpha(150); s.blit(pic, pic.get_rect(midtop=(body.centerx, body.y + 26)))
    elif how == "arrow":
        arrow(s, body.inflate(-14, -16), play, mix(DARK[color], color, .75))
    elif how == "strip":
        room -= 36
    art = player(pos, body.w - 4, room)
    if how == "strip":
        s.blit(art, art.get_rect(midbottom=(body.centerx, body.bottom - 38)))
        strip = R(body.x, body.bottom - 36, body.w, 36); pygame.draw.rect(s, color, strip)
        pic = diagram(("d_" if stops else "") + KIND[play], color)
        s.blit(pic, pic.get_rect(center=strip.center))
    else:
        s.blit(art, art.get_rect(midbottom=(body.centerx, body.bottom - 1)))
    tab = R(body.x, body.y, 38 if box.w >= 100 else 32, 25)
    if stops:
        tab.right = body.right
    pygame.draw.rect(s, GOLD, tab); text(s, CODE[pos], tab.center, 20, INK, "center")
    s.set_clip(clip)
    title(s, play, band, stops)
    pips(s, inner.x + 4, body.bottom + 5, inner.w - 8, bars)
    if not stops:
        text(s, clock, (inner.right - 4, inner.bottom - 18), 15, MUTED, "topright")


def cards():
    s = pygame.Surface((1300, 1080)); s.fill((37, 74, 48))
    text(s, "SAME LEAD, DIFFERENT PLAYS: HOW TO TELL THEM APART", (22, 10), 24, YEL)
    rows = (("plain", "1: PLAYER ONLY"), ("arrow", "2: BIG PLAY ARROW BEHIND"),
            ("drawing", "3: PLAY DRAWING BEHIND"), ("strip", "4: PLAY DRAWING BELOW"))
    for i, (how, name) in enumerate(rows):
        y = 44 + i * 258
        rbox(s, R(12, y, 1276, 250), BOX); text(s, name, (26, y + 7), 20, YEL)
        for j, play in enumerate(KIND):
            card(s, R(26 + j * 124, y + 34, 116, 204), play, P.RB, how, 4 - j)
            card(s, R(536 + j * 124, y + 34, 116, 204), play, P.LINEBACKERS, how, stops=True)
        for j, (play, pos) in enumerate((("INSIDE RUN", P.O_LINE), ("DEEP PASS", P.WR))):
            card(s, R(1050 + j * 78, y + 34, 72, 204), play, pos, how)
        card(s, R(1206, y + 34, 72, 204), "SHORT PASS", P.D_LINE, how, stops=True)
    pygame.image.save(s, OUT / "card-choices.png")


def field():
    shot = pygame.image.load(ROOT / "docs/mockups/balatro/step24a/hand-hover.png")
    turf = shot.subsurface(R(140, 118, 700, 272))
    s = pygame.Surface((1440, 700)); s.fill((29, 33, 36))
    for i, name in enumerate(("A: ARROW ONLY (TODAY)", "B: LEAD'S HELMET LEADS THE ARROW",
                              "C: WHOLE LEAD PLAYER AT THE END", "D: LEAD ON THE RESULT PLATE")):
        x, y = 10 + (i % 2) * 720, 8 + (i // 2) * 346
        text(s, name, (x + 4, y + 4), 20, YEL)
        s.blit(turf, (x, y + 34))
        sx, ex, ly = x + 252, x + 252 + 160, y + 34 + 132
        pygame.draw.line(s, INK, (sx, ly), (ex, ly), 13); pygame.draw.line(s, RUN, (sx, ly), (ex, ly), 7)
        pygame.draw.polygon(s, RUN, ((ex + 16, ly), (ex - 4, ly - 13), (ex - 4, ly + 13)))
        plate = R(0, 0, 92, 36); plate.midleft = (ex + 26, ly)
        if i == 1:
            from src.ui.player_art import player_head
            h = player_head(Look("running_back", SKIN_TONES[1], (24, 44, 120), YEL), 52)
            s.blit(h, h.get_rect(center=(ex + 14, ly - 4))); plate.left = ex + 48
        if i == 2:
            p = player(P.RB, 110, 92); s.blit(p, p.get_rect(midbottom=(ex + 26, ly + 34))); plate.midbottom = (ex + 26, ly - 62)
        if i == 3:
            plate.w = 146
        rbox(s, plate, INK); rbox(s, plate.inflate(-4, -4), WELL)
        spot = plate.center
        if i == 3:
            from src.ui.player_art import player_head
            h = player_head(Look("running_back", SKIN_TONES[1], (24, 44, 120), YEL), 36)
            s.blit(h, h.get_rect(midleft=(plate.x + 6, plate.centery - 1))); text(s, "RB", (plate.x + 58, plate.centery), 18, GOLD, "center")
            spot = (plate.right - 36, plate.centery)
        text(s, "+16", spot, 24, RUN, "center")
    pygame.image.save(s, OUT / "field-choices.png")


if __name__ == "__main__":
    cards(); field()
