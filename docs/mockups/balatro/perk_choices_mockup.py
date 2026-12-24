"""Draws the choices for plan step 25 (perks on cards, the new draft). Reference only.

SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/perk_choices_mockup.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import pygame

pygame.display.init()
pygame.font.init()
from src.engine.football_appearance import POSITION_ART
from src.engine.football_enums import FootballCardFamily as F, FootballPosition as P
from src.ui import pixel
from src.ui.football_lead_scene import LeadLook, lead_scene
from src.ui.football_ui_kit import plain_font
from src.ui.pixel import turf_field
from src.ui.player_art import player_sprite
from src.ui.style import CARD_PASS_ART, CARD_RUN_ART, SKIN_TONES
from src.ui.surfaces import blit_shrunk, opaque_surface, shrink

R = pygame.Rect
OUT = ROOT / "docs/mockups/balatro/step25"
WELL, BOX, EDGE, INK = (30, 34, 40), (49, 56, 64), (170, 178, 190), (14, 16, 20)
GOLD, WHITE, MUTED, GREEN, BLUE = (255, 200, 72), (255, 255, 255), (150, 158, 168), (94, 222, 128), (48, 130, 222)
NAVY, YEL = (0, 0, 110), (255, 200, 30)
NAMES = {F.INSIDE_RUN: ("INSIDE", "RUN"), F.OUTSIDE_RUN: ("OUTSIDE", "RUN"), F.SHORT_PASS: ("SHORT", "PASS"), F.DEEP_PASS: ("DEEP", "PASS")}


def text(s, words, size, color, **at):
    font = plain_font(size)
    for shift, ink in ((2, INK), (0, color)):
        pic = font.render(words, False, ink)
        s.blit(pic, pic.get_rect(**at).move(shift, shift))


def rbox(s, r, color, radius=8):
    pixel.rect(s, color, r, border_radius=radius)


def look(pos, tone):
    return LeadLook(POSITION_ART[pos], SKIN_TONES[tone], NAVY, YEL)


def card(s, box, family, pos, code, tone, perk="", on=False):
    rbox(s, box.move(0, 4), INK); rbox(s, box, GOLD if on else EDGE)
    inner = box.inflate(-6, -6); rbox(s, inner, WELL)
    band = R(inner.x, inner.y, inner.w, 40)
    pygame.draw.rect(s, CARD_RUN_ART if family.is_run else CARD_PASS_ART, band)
    for i, line in enumerate(NAMES[family]):
        text(s, line, 16, WHITE, midtop=(band.centerx, band.y + 3 + i * 17))
    foot = 34 + (20 if perk else 0)
    body = R(inner.x, band.bottom, inner.w, inner.h - 40 - foot)
    tag = R(0, 0, 32, 20)
    s.blit(lead_scene(family, look(pos, tone), body.size, False, tuple(tag)), body)
    pygame.draw.rect(s, GOLD, tag.move(body.topleft)); text_plain(s, code, 16, INK, center=tag.move(body.topleft).center)
    y = body.bottom
    if perk:
        strip = R(inner.x, y, inner.w, 20)
        pygame.draw.rect(s, GOLD if on else BOX, strip)
        text_plain(s, perk, 13, INK if on else MUTED, center=strip.center)
        y = strip.bottom
    for i in range(4):
        pygame.draw.rect(s, GREEN, (inner.x + 2 + i * (inner.w - 2) // 4, y + 4, (inner.w - 2) // 4 - 3, 7))
    text(s, "22S" if family.is_run else "28S", 13, WHITE, bottomright=(inner.right - 4, inner.bottom - 2))


def text_plain(s, words, size, color, **at):
    pic = plain_font(size).render(words, False, color)
    s.blit(pic, pic.get_rect(**at))


HAND = ((F.INSIDE_RUN, P.RB, "RB", 1, "BULLDOZER", True), (F.OUTSIDE_RUN, P.QB, "QB", 0, "CLUTCH", False),
        (F.SHORT_PASS, P.WR, "WR", 4, "WILD CARD", True), (F.DEEP_PASS, P.O_LINE, "OL", 3, "IRON MAN", False))


def cards():
    s = opaque_surface((1280, 520)); s.blit(turf_field((1280, 520)), (0, 0))
    for col, (title, sub) in enumerate((("1. ALWAYS SHOWN", "GOLD WHEN IT WORKS THIS PLAY"),
                                        ("2. ONLY WHEN IT WORKS", "NOTHING OTHERWISE"),
                                        ("3. NOT ON CARDS", "HOVER BOX ONLY"))):
        left = 16 + col * 422
        rbox(s, R(left, 14, 404, 492), BOX)
        text(s, title, 28, GOLD, midtop=(left + 202, 26)); text(s, sub, 16, WHITE, midtop=(left + 202, 62))
        for i, (family, pos, code, tone, perk, on) in enumerate(HAND):
            show = perk if col == 0 or (col == 1 and on) else ""
            card(s, R(left + 8 + i * 98, 100, 92, 214), family, pos, code, tone, show, on and bool(show))
        tip = R(left + 40, 336, 324, 150)
        rbox(s, tip.move(0, 4), INK); rbox(s, tip, WELL)
        text(s, "HOVER BOX, ALL THREE", 13, MUTED, topleft=(tip.x + 14, tip.y + 10))
        text(s, "RB DIVE", 28, WHITE, topleft=(tip.x + 14, tip.y + 30))
        text(s, "BULLDOZER RB", 16, GOLD, topleft=(tip.x + 14, tip.y + 70))
        text(s, "RUNS THEY LEAD GAIN MORE.", 16, WHITE, topleft=(tip.x + 14, tip.y + 94))
        text(s, "ON FOR THIS PLAY", 13, GREEN, topleft=(tip.x + 14, tip.y + 122))
    pygame.image.save(s, OUT / "perk-on-cards.png")


def draft():
    s = opaque_surface((1280, 720)); s.blit(turf_field((1280, 720)), (0, 0))
    text(s, "DRAFT YOUR RB", 40, GOLD, topleft=(24, 18)); text(s, "PICK 2 OF 8", 16, WHITE, topleft=(26, 70))
    rbox(s, R(24, 104, 250, 592), BOX); text(s, "YOUR TEAM", 28, WHITE, topleft=(40, 116))
    rows = [("QB", "CLUTCH", GREEN), ("RB", "PICKING NOW", GOLD)] + [(c, "", MUTED) for c in ("WR", "OL", "DL", "LB", "CB", "S")]
    for i, (code, name, color) in enumerate(rows):
        r = R(36, 160 + i * 65, 226, 57); rbox(s, r, GOLD if i == 1 else WELL)
        if i == 1: rbox(s, r.inflate(-4, -4), WELL)
        text(s, code, 28, color, midleft=(r.x + 14, r.centery)); text(s, name, 16, WHITE if name else MUTED, midleft=(r.x + 74, r.centery))
    picks = (("BULLDOZER RB", ("RUNS THEY LEAD", "GAIN MORE YARDS."), 1, (54, 9, 55)),
             ("SPARK PLUG RB", ("FIRST DOWNS THEY", "LEAD DRAW A CARD."), 4, (52, 8, 58)),
             ("HOME RUN RB", ("BIG PLAYS ARE MORE", "LIKELY WHEN THEY LEAD."), 0, (55, 11, 52)))
    for i, (name, lines, tone, stats) in enumerate(picks):
        r = R(292 + i * 328, 104, 312, 520); rbox(s, r.move(0, 5), INK); rbox(s, r, GOLD if i == 0 else EDGE); rbox(s, r.inflate(-6, -6), BOX)
        text(s, name, 28, GOLD if i == 0 else WHITE, midtop=(r.centerx, r.y + 14))
        well = R(r.x + 16, r.y + 56, r.w - 32, 188); rbox(s, well, WELL)
        art = player_sprite("heisman" if i == 0 else POSITION_ART[P.RB], NAVY, YEL, SKIN_TONES[tone]); k = 172 / art.get_height()
        pic = shrink(art, (round(art.get_width() * k), 172)); blit_shrunk(s, pic, pic.get_rect(midbottom=(well.centerx, well.bottom - 6)))
        perk = R(r.x + 16, r.y + 256, r.w - 32, 92); rbox(s, perk, GOLD); rbox(s, perk.inflate(-6, -6), WELL)
        for j, line in enumerate(lines): text(s, line, 16, WHITE, midtop=(perk.centerx, perk.y + 22 + j * 24))
        for j, (label, value) in enumerate(zip(("POWER", "VOLATILITY", "STAMINA"), (stats[0], f"{stats[1]}%", f"{stats[2]}%"))):
            text(s, label, 16, MUTED, topleft=(r.x + 24, r.y + 364 + j * 28)); text(s, str(value), 16, WHITE, topright=(r.right - 24, r.y + 364 + j * 28))
        b = R(r.x + 16, r.bottom - 62, r.w - 32, 46); rbox(s, b, (52, 168, 110)); text(s, "DRAFT", 28, WHITE, center=b.center)
    b = R(292, 640, 968, 52); rbox(s, b, BLUE); text(s, "NEW CHOICES  (3 LEFT THIS DRAFT)", 28, WHITE, center=b.center)
    pygame.image.save(s, OUT / "draft.png")


cards()
draft()
