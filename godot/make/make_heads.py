"""The project's own perk heads on tougher bodies: no helmets, stronger contrast, one hard dark edge. Reads src/, writes only godot/art/heads/.

    SDL_VIDEODRIVER=dummy PYTHONDONTWRITEBYTECODE=1 .venv/bin/python godot/make/make_heads.py
"""
import colorsys
from concurrent.futures import ProcessPoolExecutor
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import pygame  # noqa: E402

from src.engine.football_enums import FootballPlayerPerkKind as Perk  # noqa: E402
from src.ui import player_art as art  # noqa: E402
from src.ui.perk_heads import HEAD_SKIN  # noqa: E402

pygame.init()
OUT = ROOT / "godot" / "art" / "heads"
NAVY, GOLD = (28, 60, 170), (255, 190, 20)
BIG, WIDE, PAD = 2, 1.12, 8
POSES = {"lineman": "iron_man", "running_back": "home_run", "quarterback": "clutch", "wide_receiver": "wild_card"}
DEFENSE = ("last_stand", "bruiser", "shapeshifter", "ball_hawk", "closer", "stubborn", "brick_wall", "no_fly", "pickpocket", "bounty_hunter")
OFFENSE = ("iron_man", "home_run", "clutch", "wild_card", "broken_record", "bulldozer", "sky_high", "spark_plug", "moneybags", "clock_killer")


def harden(picture, body):
    for y in range(picture.get_height()):
        for x in range(picture.get_width()):
            r, g, b, a = picture.get_at((x, y))
            if not a:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if body and 0.22 < h < 0.48 and s > 0.2 and y > 330:
                picture.set_at((x, y), (0, 0, 0, 0))
                continue
            if (body and 0.72 < h < 0.98 or not body and 0.72 < h < 0.93) and s < 0.5:  # lilac trim becomes white
                s *= 0.1
                v = min(1, v * 1.15)
            v = max(0.0, min(1.0, (v - 0.5) * 1.2 + 0.52))
            r, g, b = colorsys.hsv_to_rgb(h, min(1, s * 1.1), v)
            picture.set_at((x, y), (int(r * 255), int(g * 255), int(b * 255), a))
    return picture


def grow(picture, wide):
    picture = pygame.transform.scale2x(picture)  # keeps edges crisp where plain stretching blurs them
    return pygame.transform.smoothscale(picture, (round(365 * BIG * wide), 428 * BIG))


def make(pose, perk):
    whole, wear = pygame.Rect((0, 0), art.CANVAS), art.Headwear(Perk(perk))
    colors = (NAVY, GOLD, HEAD_SKIN[Perk(perk)])
    body, head = pygame.Surface(art.CANVAS, pygame.SRCALPHA), pygame.Surface(art.CANVAS, pygame.SRCALPHA)
    art._paint(body, whole, art._body(pose), colors)
    art._paint(head, whole, art._worn(pose, wear), colors)
    big, top = grow(harden(body, True), WIDE), grow(harden(head, False), 1)
    canvas = pygame.Surface((big.get_width() + 80, big.get_height()), pygame.SRCALPHA)
    canvas.blit(big, (0, 0))
    neck = art._FACES[pose][0] + art._FACES[pose][2] / 2
    canvas.blit(top, (neck * BIG * (WIDE - 1), 0))
    box = canvas.get_bounding_rect(40)
    trimmed = canvas.subsurface(box).copy()
    dark = pygame.mask.from_surface(trimmed, 110).to_surface(setcolor=(5, 7, 14, 255), unsetcolor=(0, 0, 0, 0))
    done = pygame.Surface((box.width + 2 * PAD, box.height + 2 * PAD), pygame.SRCALPHA)
    for step in range(16):
        away = pygame.Vector2(PAD, 0).rotate(step * 22.5)
        done.blit(dark, (PAD + away.x, PAD + away.y))
    done.blit(trimmed, (PAD, PAD))
    x, y, w, h = art._FACES[pose]  # where the face is on the finished picture
    return done, (round(x * BIG + neck * BIG * (WIDE - 1) - box.x + PAD), y * BIG - box.y + PAD, w * BIG, h * BIG)


# -- the big close-ups, redrawn from the original pictures ------------------------------------------

sys.path[:0] = [str(ROOT / "scripts"), str(Path(__file__).resolve().parent)]
import arcade_heads as heads  # noqa: E402
from arcade_paint import SCALE, TOP  # noqa: E402
from redraw import redraw  # noqa: E402

LARGE = 3  # times the game's own picture
CORNER = (75, 62)  # the game's picture on the drawing it was cut from
NECK = pygame.Vector2((52.5 * SCALE - CORNER[0]) * LARGE, ((30 + TOP + 1) * SCALE - CORNER[1]) * LARGE)
WHITE, INK = (236, 238, 246), (5, 7, 14)


def _dots(cells):
    picture = pygame.Surface((heads.GRID, heads.GRID), pygame.SRCALPHA)
    for (x, y), (r, g, b, team, second, skin) in cells.items():
        spot = x + heads.MARGIN, y + heads.MARGIN
        if 0 <= spot[0] < heads.GRID and 0 <= spot[1] < heads.GRID:
            picture.set_at(spot, (*(min(255, int(own + team * main)) for own, main in zip((r, g, b), NAVY)), 255))
    return harden(picture, False)


def _shoulders(skin):
    body = pygame.Surface(art.CANVAS, pygame.SRCALPHA)
    art._paint(body, body.get_rect(), art._body("close_up"), (NAVY, GOLD, skin))
    big = redraw(harden(body, True).subsurface((0, 0, 365, 300)), LARGE, 1.6, 26, 0)
    return pygame.transform.smoothscale(big, (round(big.get_width() * WIDE), big.get_height()))


def _collar(canvas, neck, chain):
    wide, deep = 5.4 * SCALE * LARGE, 2.9 * SCALE * LARGE
    twice = pygame.Surface((800, 400), pygame.SRCALPHA)

    def ring(color, thick, down, by=(1, 1), step=2):
        for degrees in range(0, 181, step):
            way = pygame.Vector2(1, 0).rotate(degrees)
            pygame.draw.circle(twice, color, (400 + 2 * wide * by[0] * way.x, 100 + 2 * (deep * by[1] * way.y + down)), thick)

    ring(INK, 25, 0)
    ring(WHITE, 15, 3)
    if chain:
        for color, thick, shift in ((INK, 15, 12), (chain[1], 11, 12), (chain[0], 5, 9)):
            ring(color, thick, shift, (1.12, 1.9), 8)
    canvas.blit(pygame.transform.smoothscale(twice, (400, 200)), (neck.x - 200, neck.y - 50))


def close_up(perk):
    left, head = perk in DEFENSE, heads.HEADS[perk]
    shoulders = _shoulders(head.skin)
    face, neck = heads.split_head(perk)
    if perk == "last_stand":  # a scrap of neck sticks out behind his beard
        neck = {spot: paint for spot, paint in neck.items() if spot[0] >= 28}
    face, neck = _dots(face), _dots(neck)
    dot = heads.DOT * heads.SIZE * head.scale * LARGE
    face, neck = redraw(face, dot), redraw(neck, dot, 0.9, 40, 0)
    margin = heads.MARGIN * heads.DOT
    chin = pygame.Vector2(520 + (head.eyes[0] - heads.EYES[0]) * 0.6 + margin, head.chin + margin) * heads.SIZE * head.scale * LARGE
    canvas = pygame.Surface((1400, 1100), pygame.SRCALPHA)
    foot = pygame.Vector2(NECK.x + 120, NECK.y + 160)
    at = foot + (0, 0.6 * SCALE * LARGE) - chin
    canvas.blit(shoulders, (foot.x - NECK.x * WIDE, foot.y - NECK.y))
    shade = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
    shade.blit(pygame.mask.from_surface(face, 120).to_surface(setcolor=(8, 8, 40, 150), unsetcolor=(0, 0, 0, 0)), (at.x, at.y + 30))
    shade = pygame.transform.gaussian_blur(shade, 14)
    canvas.blit(pygame.mask.from_surface(canvas, 200).to_surface(setsurface=shade, unsetcolor=(0, 0, 0, 0)), (0, 0))
    wide, deep = 5.4 * SCALE * LARGE, 2.9 * SCALE * LARGE  # the jersey's front hides the neck's foot
    for x in range(neck.get_width()):
        along = (at.x + x - foot.x) / wide
        end = foot.y - at.y + (deep * (1 - along * along) ** 0.5 if abs(along) < 1 else -6)
        neck.fill((0, 0, 0, 0), (x, max(0, int(end)), 1, neck.get_height()))
    canvas.blit(neck, at)
    _collar(canvas, foot, head.chain)
    canvas.blit(face, at)
    box = canvas.get_bounding_rect(40)
    box.height = min(box.height, int(foot.y) + 330 - box.y)
    trimmed, pad = canvas.subsurface(box).copy(), 12
    dark = pygame.mask.from_surface(trimmed, 110).to_surface(setcolor=INK, unsetcolor=(0, 0, 0, 0))
    done = pygame.Surface((box.width + 2 * pad, box.height + 2 * pad), pygame.SRCALPHA)
    for step in range(32):
        away = pygame.Vector2(pad - 1, 0).rotate(step * 11.25)
        done.blit(dark, (pad + away.x, pad + away.y))
    done.blit(trimmed, (pad, pad))
    x, y, w, h = (side * LARGE for side in art._FACES["close_up"])
    place = pygame.Rect(foot.x - NECK.x + x - box.x + pad, foot.y - NECK.y + y - box.y + pad, w, h)
    if left:
        done = pygame.transform.flip(done, True, False)
        place.x = done.get_width() - place.right
    return done, tuple(place)


def save(name):
    pose, perk = name.split("-")
    picture, face = make(pose, perk) if pose in POSES else close_up(perk)
    pygame.image.save(picture, OUT / f"{name}.png")
    return f'\t"{name}": Rect2{face},'


if __name__ == "__main__":
    names = [*(f"{pose}-{perk}" for pose, perk in POSES.items()), *(f"close_up-{perk}" for perk in OFFENSE), *(f"linebacker-{perk}" for perk in DEFENSE)]
    print("## Made by make/make_heads.py: each picture's face, so a card can frame it.\nconst FACES := {")
    print(save(names[0]))  # also builds the smoothing tool, once
    with ProcessPoolExecutor(4) as pool:
        print("\n".join(pool.map(save, names[1:])))
    print("}")
