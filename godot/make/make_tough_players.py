"""Tougher versions of the project's own players: smaller heads on wider bodies, dark visors, steel masks, jersey numbers,
no grass pad. Reads src/, writes only godot/art/tough/.

    SDL_VIDEODRIVER=dummy PYTHONDONTWRITEBYTECODE=1 .venv/bin/python godot/make/make_tough_players.py
"""
import colorsys
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import pygame  # noqa: E402

from src.ui import player_art as art  # noqa: E402

pygame.init()
OUT = ROOT / "godot" / "art" / "tough"
NAVY, GOLD = (24, 44, 128), (255, 190, 20)
SKINS = ((141, 85, 54), (92, 56, 38), (196, 142, 98), (120, 72, 46))
FONT = str(ROOT / "godot/art/fonts/Block-Heavy.ttf")
BIG = 2
# pose, number, where it goes on the chest (canvas), its turn and height
POSES = (("lineman", "", (0, 0), 0, 0), ("running_back", "22", (181, 210), -4, 60), ("quarterback", "7", (184, 208), 0, 62), ("wide_receiver", "", (0, 0), 0, 0))
HEAD, WIDE = 0.80, 1.13


def harden(picture, body):
    """More contrast, no lilac, and no grass."""
    for y in range(picture.get_height()):
        for x in range(picture.get_width()):
            r, g, b, a = picture.get_at((x, y))
            if not a:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if body and 0.22 < h < 0.48 and s > 0.2 and y > 330:
                picture.set_at((x, y), (0, 0, 0, 0))
                continue
            if 0.72 < h < 0.98 and s < 0.5:  # trim, mask, and shoes: cold steel
                h, s = 0.6, s * 0.35
            v = max(0.0, min(1.0, (v - 0.5) * 1.28 + 0.49))
            r, g, b = colorsys.hsv_to_rgb(h, min(1, s * 1.05), v)
            picture.set_at((x, y), (int(r * 255), int(g * 255), int(b * 255), a))


def visor(head, face, tilt):
    """A dark visor with a hard glare across the eyes, and a black gap behind the mask."""
    k = face.width / 94
    spot = lambda x, y: (face.x + x * k - tilt * (y - 60) * k * 0.06, face.y + (y + tilt * (x - 50) * 0.09) * k)
    for y in range(int(face.y + 84 * k), min(head.get_height(), int(face.y + 114 * k))):
        for x in range(int(face.x + 24 * k), min(head.get_width(), int(face.x + 96 * k))):
            r, g, b, a = head.get_at((x, y))
            if a and r > b + 12:
                head.set_at((x, y), (12, 13, 20, a))
    pygame.draw.polygon(head, (9, 11, 19), [spot(*p) for p in ((21, 63), (92, 62), (92, 87), (36, 89), (25, 80))])
    pygame.draw.polygon(head, (36, 50, 82), [spot(*p) for p in ((24, 64), (90, 63), (90, 69), (25, 71))])
    for a, b in ((50, 60), (64, 68)):
        pygame.draw.polygon(head, (215, 235, 255), [spot(a + 8, 63), spot(b + 8, 63), spot(b - 4, 87), spot(a - 4, 88)])


for look in ("", "-eyes"):
    for index, (name, number, chest, turn, tall) in enumerate(POSES):
        colors = (NAVY, GOLD, SKINS[index])
        whole = pygame.Rect((0, 0), art.CANVAS)
        body, head = pygame.Surface(art.CANVAS, pygame.SRCALPHA), pygame.Surface(art.CANVAS, pygame.SRCALPHA)
        art._paint(body, whole, art._body(name), colors)
        art._paint(head, whole, art._worn(name, art.PLAIN_HELMET), colors)
        harden(body, True)
        harden(head, False)
        face = pygame.Rect(art._FACES[name])
        if look == "":
            visor(head, face, 1 if name == "lineman" else 0)
        big = pygame.transform.smoothscale(body, (round(365 * BIG * WIDE), 428 * BIG))
        if number:
            mark = pygame.font.Font(FONT, tall * BIG)
            words, edge = mark.render(number, True, (245, 246, 250)), mark.render(number, True, (8, 10, 22))
            plate = pygame.Surface((words.get_width() + 12, words.get_height() + 12), pygame.SRCALPHA)
            for x in (0, 6, 12):
                for y in (0, 6, 12):
                    plate.blit(edge, (x, y))
            plate.blit(words, (6, 6))
            plate = pygame.transform.rotate(plate, turn)
            big.blit(plate, plate.get_rect(center=(chest[0] * BIG * WIDE, chest[1] * BIG)))
        # the smaller head sits a little lower, down between the shoulders
        small = pygame.transform.smoothscale(head, (round(365 * BIG * HEAD), round(428 * BIG * HEAD)))
        neck = (face.centerx + 2, face.bottom + 8)
        big.blit(small, (neck[0] * BIG * WIDE - neck[0] * BIG * HEAD, (neck[1] + 7) * BIG - neck[1] * BIG * HEAD))
        trimmed = big.subsurface(big.get_bounding_rect(40)).copy()
        # one hard dark edge around everything
        pad = 7
        dark = pygame.mask.from_surface(trimmed, 110).to_surface(setcolor=(5, 7, 14, 255), unsetcolor=(0, 0, 0, 0))
        done = pygame.Surface((trimmed.get_width() + 2 * pad, trimmed.get_height() + 2 * pad), pygame.SRCALPHA)
        for step in range(16):
            away = pygame.Vector2(pad, 0).rotate(step * 22.5)
            done.blit(dark, (pad + away.x, pad + away.y))
        done.blit(trimmed, (pad, pad))
        pygame.image.save(done, OUT / f"{name}{look}.png")
s = pygame.Surface((1600, 620)); s.fill((20, 50, 34))
for i, (name, *_r) in enumerate(POSES):
    p = pygame.image.load(OUT / f"{name}.png"); s.blit(pygame.transform.smoothscale_by(p, min(390 / p.get_width(), 600 / p.get_height())), (i * 400, 10))
if len(sys.argv) > 1:
    pygame.image.save(s, sys.argv[1])
