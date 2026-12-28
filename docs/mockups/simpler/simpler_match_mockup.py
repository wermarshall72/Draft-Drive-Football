"""What a much simpler match could look like (after the 2026-12-27 playtest). Reference only.
SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/simpler/simpler_match_mockup.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent / "balatro" / "step31")]
import pygame

pygame.init()
pygame.display.set_mode((1280, 720))
from src.engine.football_enums import FootballCardFamily as F, FootballPosition as P
from src.ui import pixel
from src.ui.football_match_field import _turf_surface
from src.ui.football_lead_scene import stand_in
from src.ui.pixel_font import kit_font
from src.ui.play_symbols import card_symbol, flat_symbol
from src.ui.player_art import player_sprite

W, H = 1280, 720
BG, BOX, INK, WHITE, GRAY = (32, 36, 40), (45, 50, 56), (18, 20, 23), (255, 255, 255), (170, 176, 184)
GOLD, GREEN, RED, BLUE = (255, 200, 72), (74, 214, 120), (236, 84, 80), (56, 132, 226)
OURS, THEIRS = (40, 60, 170), (190, 24, 60)
DARK = {True: (112, 30, 34), False: (24, 60, 120)}
WHO = {F.INSIDE_RUN: P.O_LINE, F.OUTSIDE_RUN: P.RB, F.SHORT_PASS: P.QB, F.DEEP_PASS: P.WR}
STOPPER = {F.INSIDE_RUN: P.D_LINE, F.OUTSIDE_RUN: P.LINEBACKERS, F.SHORT_PASS: P.CORNERBACKS, F.DEEP_PASS: P.SAFETIES}


def text(s, words, size, color, **at):
    font = kit_font(size)
    shadow, face = font.render(words, False, INK), font.render(words, False, color)
    box = face.get_rect(**at)
    s.blit(shadow, box.move(2, 2))
    s.blit(face, box)
    return box


def person(s, position, area, colors=(OURS, GOLD), flip=False):
    look = stand_in(position, *colors)
    pic = player_sprite(look.asset_key, look.primary, look.secondary, look.skin, look.wear)
    pic = pic.subsurface(pic.get_bounding_rect())
    r = min(area.w / pic.get_width(), area.h / pic.get_height())
    pic = pygame.transform.smoothscale(pic, (round(pic.get_width() * r), round(pic.get_height() * r)))
    s.blit(pygame.transform.flip(pic, flip, False), pic.get_rect(midbottom=area.midbottom))


def card(s, x, y, family, yards, line=None, defense=False, lift=0, boosted=False, w=190, h=268, name=None, sub=None, colors=(OURS, GOLD)):
    box = pygame.Rect(x, y - lift, w, h)
    color = RED if family.is_run else BLUE
    pygame.draw.rect(s, INK, box.inflate(8, 8).move(0, 3), border_radius=14)
    pygame.draw.rect(s, GOLD if lift else (205, 210, 216), box.inflate(6, 6), border_radius=13)
    pygame.draw.rect(s, BOX, box, border_radius=10)
    band = pygame.Rect(box.x, box.y, w, 40)
    pygame.draw.rect(s, color, band, border_top_left_radius=10, border_top_right_radius=10)
    text(s, name or family.label.upper(), 18, WHITE, center=band.center)
    art = pygame.Rect(box.x, band.bottom, w, 118)
    s.fill(DARK[family.is_run], art)
    person(s, (STOPPER if defense else WHO)[family], pygame.Rect(art.x + 52, art.y + 6, w - 62, 110), colors)
    s.blit(card_symbol(family, defense, 44), (art.x + 8, art.y + 8))
    middle = box.centerx
    if line:
        text(s, yards, 45, GREEN if boosted else WHITE, center=(middle, art.bottom + 30))
        for i, words in enumerate(line):
            text(s, words, 17, GOLD, center=(middle, art.bottom + 68 + 20 * i))
    else:
        text(s, yards, 54, GREEN if boosted else WHITE, center=(middle, art.bottom + 40))
        text(s, sub or "YARDS", 18, GRAY, center=(middle, art.bottom + 84))
    return box


def back(s, box, words="?"):
    pygame.draw.rect(s, INK, box.inflate(8, 8), border_radius=12)
    pygame.draw.rect(s, THEIRS, box, border_radius=9)
    pygame.draw.rect(s, (255, 160, 180), box.inflate(-12, -12), 3, border_radius=6)
    text(s, words, 54, WHITE, center=box.center)


def stage(s, height, down, ball=.42):
    s.fill(BG)
    for x, name, score, color, left in ((16, "OWLS", "14", OURS, True), (864, "PUMAS", "10", THEIRS, False)):
        box = pygame.Rect(x, 12, 400, 60)
        pygame.draw.rect(s, color, box, border_radius=10)
        text(s, name, 27, WHITE, **({"midleft": (box.x + 20, box.centery)} if left else {"midright": (box.right - 20, box.centery)}))
        text(s, score, 45, WHITE, **({"midright": (box.right - 20, box.centery)} if left else {"midleft": (box.x + 20, box.centery)}))
    text(s, down, 27, GOLD, center=(640, 30))
    text(s, "1ST HALF 04:57", 18, GRAY, center=(640, 59))
    field = pygame.Rect(16, 86, 1248, height)
    s.fill(OURS, field)
    s.fill(THEIRS, (field.right - 110, field.y, 110, height))
    play = pygame.Rect(field.x + 110, field.y, field.w - 220, height)
    s.blit(_turf_surface(play.size), play)
    x = play.x + round(play.w * ball)
    pygame.draw.line(s, (90, 190, 255), (x, play.y), (x, play.bottom - 1), 4)
    pygame.draw.line(s, GOLD, (x + 62, play.y), (x + 62, play.bottom - 1), 4)
    pygame.draw.ellipse(s, INK, (x - 17, play.centery - 11, 34, 22))
    pygame.draw.ellipse(s, (170, 90, 40), (x - 14, play.centery - 8, 28, 16))
    return play, x


def offense():
    s = pygame.Surface((W, H))
    play, _ = stage(s, 292, "2ND & 6")
    box = pygame.Rect(play.right - 150, play.y + 60, 116, 156)
    text(s, "THEIR DEFENSE", 18, WHITE, center=(box.centerx, box.y - 24))
    back(s, box)
    cards = [(F.INSIDE_RUN, "6", None, False), (F.OUTSIDE_RUN, "9", None, True),
             (F.SHORT_PASS, "7", None, False),
             (F.INSIDE_RUN, "4", ("Your next defense", "stops 2 more yards"), False)]
    x = 640 - (4 * 190 + 3 * 26) // 2
    for i, (family, yards, line, up) in enumerate(cards):
        card(s, x + i * 216, 430, family, yards, line, lift=22 if up else 0, boosted=up,
             name="WEAR THEM OUT" if line else None, sub="7 +2 RUN HEAVY" if up else None)
    text(s, "DECK 6", 18, GRAY, midleft=(30, 690))
    pygame.draw.rect(s, BLUE, (1120, 640, 140, 56), border_radius=10)
    text(s, "KICK", 27, WHITE, center=(1190, 668))
    return s


def result():
    s = pygame.Surface((W, H))
    stage(s, 292, "2ND & 6")
    veil = pygame.Surface((W, H), pygame.SRCALPHA)
    veil.fill((10, 12, 14, 170))
    s.blit(veil, (0, 0))
    card(s, 150, 200, F.OUTSIDE_RUN, "9", boosted=True, sub="YARDS")
    text(s, "VS", 45, WHITE, center=(405, 330))
    card(s, 470, 200, F.OUTSIDE_RUN, "-6", defense=True, sub="YARDS", colors=(THEIRS, WHITE))
    text(s, "=", 54, WHITE, center=(722, 330))
    plate = pygame.Rect(790, 220, 350, 220)
    pygame.draw.rect(s, INK, plate.inflate(10, 10), border_radius=18)
    pygame.draw.rect(s, BOX, plate, border_radius=14)
    text(s, "STOPPED!", 36, RED, center=(plate.centerx, plate.y + 48))
    text(s, "+3 YARDS", 54, WHITE, center=(plate.centerx, plate.y + 128))
    text(s, "3RD & 3", 27, GOLD, center=(plate.centerx, plate.bottom - 34))
    text(s, "9 - 6 = 3", 45, GRAY, center=(640, 580))
    return s


def defense():
    s = pygame.Surface((W, H))
    stage(s, 610, "RIVAL BALL", .7)
    veil = pygame.Surface((W, H), pygame.SRCALPHA)
    veil.fill((10, 12, 14, 175))
    s.blit(veil, (0, 0))
    panel = pygame.Rect(190, 96, 900, 560)
    pygame.draw.rect(s, INK, panel.inflate(10, 10), border_radius=20)
    pygame.draw.rect(s, BG, panel, border_radius=16)
    text(s, "PICK A DEFENSE", 45, GOLD, center=(640, 140))
    text(s, "PUMAS PLAYS", 18, GRAY, midright=(470, 206))
    for i, family in enumerate((F.INSIDE_RUN,) * 4 + (F.OUTSIDE_RUN,) * 2 + (F.SHORT_PASS, F.DEEP_PASS)):
        tile = pygame.Rect(490 + i * 50, 184, 44, 44)
        pygame.draw.rect(s, RED if family.is_run else BLUE, tile, border_radius=8)
        s.blit(flat_symbol(family, 32, WHITE, INK), (tile.x + 6, tile.y + 6))
    for i, (family, a, b) in enumerate(((F.INSIDE_RUN, "-6", "Outside Run -3"), (F.SHORT_PASS, "-6", "Deep Pass -3"),
                                       (F.OUTSIDE_RUN, "-8", "Inside Run -5"))):
        card(s, 290 + i * 255, 286, family, a, (b,), defense=True, boosted=i == 2, lift=18 if i == 0 else 0, h=258)
    text(s, "Wear Them Out: +2", 17, GREEN, center=(290 + 2 * 255 + 95, 566))
    text(s, "One defense for the whole drive", 17, GRAY, center=(640, 626))
    return s


for name, draw in (("1-offense", offense), ("2-result", result), ("3-defense", defense)):
    pygame.image.save(draw(), str(HERE / f"{name}.png"))
