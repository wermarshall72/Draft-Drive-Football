"""Draws card ideas for the four-play redesign, where one lead player is on each card.

Reference only. Run from the project folder:
SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/lead_card_mockup.py
"""
from shop_mockup import BOX, EDGE, GOLD, GREEN, INK, MUTED, ORANGE, SLOT, WELL, WHITE, rbox, text

import pygame

from src.engine.football_appearance import POSITION_ART, FootballPlayerAppearance as Look
from src.engine.football_enums import FootballPosition as P
from src.ui.football_card_art import diagram
from src.ui.football_card_variants import symbol_image
from src.ui.pixel_font import kit_font
from src.ui.player_art import draw_draft_player, player_head
from src.ui.style import CARD_PASS_ART, CARD_RUN_ART, SKIN_TONES

R = pygame.Rect
CODE = {P.QB: "QB", P.RB: "RB", P.WR: "WR", P.O_LINE: "OL",
        P.D_LINE: "DL", P.LINEBACKERS: "LB", P.CORNERBACKS: "CB", P.SAFETIES: "S"}
RUN, PASS = tuple(CARD_RUN_ART)[:3], tuple(CARD_PASS_ART)[:3]
DARK = {RUN: (126, 38, 36), PASS: (24, 66, 126)}
NAVY, YEL = (24, 44, 120), (255, 200, 72)
KIND = {"INSIDE RUN": "inside", "OUTSIDE RUN": "toss", "SHORT PASS": "screen", "DEEP PASS": "deep"}


def look(pos, tone):
    return Look(POSITION_ART[pos], SKIN_TONES[tone % len(SKIN_TONES)], NAVY, YEL)


def pips(s, x, y, width, bars):
    w = (width - 6) // 4
    color = ORANGE if bars <= 1.5 else GREEN
    for i in range(4):
        pygame.draw.rect(s, INK, (x + i * (w + 2), y, w, 8))
        full = max(0, min(1, bars - i))
        pygame.draw.rect(s, color, (x + i * (w + 2) + 1, y + 1, round((w - 2) * full), 6))


def big(width):
    """The biggest font for a two-letter position on a card this wide."""
    return 40 if width >= 100 else 30


def title(s, play, box, stops=False):
    y = box.y + (4 if not stops else 2)
    if stops:
        text(s, "STOPS", (box.centerx, y), 15, WHITE, "midtop")
        y += 13
    for word in play.split():
        size = next((z for z in (18, 17, 16, 15) if kit_font(z).size(word)[0] <= box.w - 4), 15)
        text(s, word, (box.centerx, y), size, WHITE, "midtop")
        y += 16


def card(s, box, style, play, pos, perk, bars, clock="22S", variant=None, stops=False, tone=0):
    color = RUN if "RUN" in play else PASS
    rbox(s, box.move(0, 4), INK)
    rbox(s, box, EDGE)
    inner = box.inflate(-6, -6)
    rbox(s, inner, WELL)
    foot = 24
    top = 50 if stops else 38
    person, code = look(pos, tone), CODE[pos]
    band = R(inner.x, inner.y, inner.w, top)
    if style == "A":  # the player fills the card; the position is a big plate under them
        body = R(inner.x, band.bottom, inner.w, inner.h - top - foot - 62)
        pygame.draw.rect(s, DARK[color], body)
        rbox(s, band, color); pygame.draw.rect(s, color, (band.x, band.bottom - 8, band.w, 8))
        clip = s.get_clip(); s.set_clip(body)
        head = player_head(person, round(body.w * 0.98))
        s.blit(head, head.get_rect(midtop=(body.centerx, body.y + 2)))
        s.set_clip(clip)
        plate = R(inner.x, body.bottom, inner.w, 32)
        pygame.draw.rect(s, GOLD, plate)
        text(s, code, plate.center, big(box.w) - 8, INK, "center")
        y = plate.bottom + 3
    elif style == "B":  # today's play picture on top, the player's row under it
        body = R(inner.x, band.bottom, inner.w, inner.h - top - foot - 74)
        rbox(s, band, color); pygame.draw.rect(s, color, (band.x, band.bottom - 8, band.w, 8))
        pygame.draw.rect(s, color, body)
        pic = diagram(KIND[play], color)
        k = min(body.w / pic.get_width(), body.h / pic.get_height())
        pic = pygame.transform.scale(pic, (int(pic.get_width() * k), int(pic.get_height() * k)))
        s.blit(pic, pic.get_rect(center=body.center))
        side = 44 if box.w >= 100 else 34
        head = player_head(person, side)
        s.blit(head, head.get_rect(midleft=(inner.x + 2, body.bottom + 23)))
        text(s, code, (inner.x + side + (inner.w - side) // 2 + 1, body.bottom + 23), big(box.w) - 8, GOLD, "center")
        y = body.bottom + 47
    else:  # C: the whole player in action, with the position in the corner
        body = R(inner.x, band.bottom, inner.w, inner.h - top - foot - 30)
        pygame.draw.rect(s, DARK[color], body)
        rbox(s, band, color); pygame.draw.rect(s, color, (band.x, band.bottom - 8, band.w, 8))
        clip = s.get_clip(); s.set_clip(body)
        art = pygame.Surface((400, 400), pygame.SRCALPHA)
        draw_draft_player(art, art.get_rect(), person)
        art = art.subsurface(art.get_bounding_rect())
        k = min((body.w + 6) / art.get_width(), (body.h - 24) / art.get_height())
        art = pygame.transform.smoothscale(art, (int(art.get_width() * k), int(art.get_height() * k)))
        s.blit(art, art.get_rect(midbottom=(body.centerx, body.bottom - 1)))
        s.set_clip(clip)
        tab = R(body.x, body.y, 44 if box.w >= 100 else 36, 28)
        pygame.draw.rect(s, GOLD, tab)
        text(s, code, tab.center, 24, INK, "center")
        y = body.bottom + 4
    title(s, play, band, stops)
    name = perk if kit_font(15).size(perk)[0] <= inner.w - 2 else perk.split()[0]
    text(s, name, (inner.centerx, y), 15, WHITE, "midtop")
    pips(s, inner.x + 4, y + 16, inner.w - 8, bars)
    if variant:
        s.blit(symbol_image(variant, 16), (inner.x + 3, inner.bottom - 19))
    if not stops:
        text(s, clock, (inner.right - 4, inner.bottom - 18), 15, MUTED, "topright")


HAND = [("INSIDE RUN", P.RB, "BULLDOZER", 4, "21S"), ("OUTSIDE RUN", P.QB, "WILD CARD", 3, "22S"),
        ("SHORT PASS", P.WR, "SKY HIGH", 1.5, "23S"), ("DEEP PASS", P.O_LINE, "IRON MAN", 4, "32S")]
DEF = [("INSIDE RUN", P.D_LINE, "BRICK WALL", 4), ("DEEP PASS", P.SAFETIES, "BALL HAWK", 4)]


def main():
    s = pygame.Surface((1280, 1010))
    s.fill((37, 74, 48))
    text(s, "ONE LEAD PLAYER ON EVERY CARD: 3 IDEAS", (24, 12), 30, YEL)
    rows = [("A", "BIG FACE", "Player fills the card,", "position on a gold plate"),
            ("B", "PLAY PICTURE", "Play drawing stays,", "smaller face below it"),
            ("C", "FULL PLAYER", "Whole player,", "position in the corner")]
    for i, (style, head, one, two) in enumerate(rows):
        y = 62 + i * 314
        rbox(s, R(16, y, 1248, 302), BOX)
        text(s, f"{style}: {head}", (32, y + 10), 24, YEL)
        text(s, f"{one} {two}", (300, y + 16), 17, WHITE)
        for x, label in ((32, "OFFENSE"), (550, "DEFENSE CALLS"), (838, "A FULL HAND (SMALLEST SIZE)")):
            text(s, label, (x, y + 42), 15, MUTED)
        for j, (play, pos, perk, bars, clock) in enumerate(HAND):
            card(s, R(32 + j * 126, y + 66, 116, 218), style, play, pos, perk, bars, clock, tone=j)
            card(s, R(838 + j * 80, y + 66, 72, 218), style, play, pos, perk, bars, clock, tone=j)
        for j, (play, pos, perk, bars) in enumerate(DEF):
            card(s, R(550 + j * 126, y + 66, 116, 218), style, play, pos, perk, bars, stops=True, tone=j + 1)
        card(s, R(838 + 4 * 80, y + 66, 72, 218), style, *DEF[0][:4], stops=True, tone=1)
    pygame.image.save(s, "docs/mockups/balatro/lead-cards.png")


if __name__ == "__main__":
    main()
