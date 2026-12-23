"""Main menu mockups: the real menu drawn over three new stadium backdrops, in a
temporary profile. Run: SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/menu_mockup.py"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")
import pygame

pygame.init()
from src.persistence.run_save import RunSaveStore
from src.profile import ProfileController
from src.ui import main_menu, main_menu_art as art_mod, pixel
from src.ui.application import DesktopApplication
from src.ui.style import INK, TURF_BACK, TURF_BACK_LINE, WHITE
from src.ui.team_colors import team_colors

R, C = pygame.Rect, pygame.Color
SKY, SKY2, SEATS, SEATS2, RAIL, STEEL = C(26, 31, 36), C(34, 41, 47), C(38, 45, 51), C(50, 59, 66), C(88, 101, 109), C(120, 132, 140)
CHALK = C(150, 188, 164)
W, H = 640, 360


def mix(a, b, t):
    return C(*(round(x + (y - x) * t) for x, y in zip(a[:3], b[:3])))


def dither(s, color, box, phase=0):
    for y in range(box.top, box.bottom):
        for x in range(box.left + (y + phase) % 2, box.right, 2):
            s.set_at((x, y), color)


def tower(s, x, top, bottom):
    bank = R(x - 18, top, 36, 22)
    dither(s, mix(SKY, WHITE, .10), bank.inflate(30, 26), 1); dither(s, mix(SKY, WHITE, .22), bank.inflate(12, 10))
    s.fill(INK, (x - 2, bank.bottom, 5, bottom - bank.bottom)); s.fill(RAIL, (x - 1, bank.bottom, 3, bottom - bank.bottom))
    s.fill(INK, bank)
    for r in range(3):
        for c in range(5):
            s.fill(C(255, 236, 170), (bank.x + 3 + c * 6 + r % 2, bank.y + 3 + r * 6, 5, 5)); s.fill(WHITE, (bank.x + 4 + c * 6 + r % 2, bank.y + 4 + r * 6, 3, 3))


def stands(s, roof, wall, base, second, share=2, flags=True, x0=0):
    s.fill(SEATS, (x0, roof, W, wall - roof)); s.fill(RAIL, (x0, roof, W, 2))
    crowd = (SEATS2, RAIL, base, SEATS2, STEEL, second, RAIL, base, SEATS2, second, C(196, 204, 208)) if share == 2 else (base, second, base, SEATS2, second, base, C(214, 220, 222), base)
    for row, y in enumerate(range(roof + 6, wall - 3, 4)):
        for col, x in enumerate(range(x0 + 2 + row % 2 * 2, W - 1, 4)):
            p = (col * 37 + row * 73 + col * row * 11) % 23
            if p >= 5:
                s.fill(crowd[(col * 3 + row * 5 + p) % len(crowd)], (x, y, 2, 2))
    for x in range(x0 + 40, W, 88):
        s.fill(SKY2, (x, roof + 2, 4, wall - roof - 2))
        for y in range(roof + 6, wall, 6):
            s.fill(SEATS2, (x, y, 4, 1))
    mid = roof + (wall - roof) // 2
    s.fill(INK, (x0, mid, W, 1)); s.fill(RAIL, (x0, mid + 1, W, 2))
    if flags:
        for i, x in enumerate(range(x0 + 24, W, 52)):
            s.fill(STEEL, (x, roof - 16, 1, 16)); s.fill(INK, (x + 1, roof - 16, 11, 7)); s.fill(second if i % 2 else base, (x + 1, roof - 15, 10, 5))
    s.fill(INK, (x0, wall, W, 1)); s.fill(base, (x0, wall + 1, W, 7)); s.fill(second, (x0, wall + 6, W, 2))


def field(s, top, vanish=400):
    """The menu turf's own two greens, in perspective: stripes and yard lines fan out."""
    for y in range(top, H):
        k = 1 + (y - top) / 60
        for x in range(W):
            s.set_at((x, y), TURF_BACK[int(((x - vanish) / k + 6400) // 40) % 2])
    for line in range(-800, 900, 80):
        last = None
        for y in range(top, H):
            x = round(vanish + line * (1 + (y - top) / 60))
            if 0 <= x < W:
                s.fill(CHALK if y > top + 14 else TURF_BACK_LINE, (x, y, 2 if y > top + 50 else 1, 1))
    for y, w in ((top + 20, 3), (top + 62, 5)):   # hash marks
        for line in range(-800, 900, 16):
            s.fill(mix(TURF_BACK[0], CHALK, .5), (round(vanish + line * (1 + (y - top) / 60)), y, 1, w))


def helmet(s, p, q, letter):
    art_mod._helmet(s, p, q, letter)


def night(p, q, letter):
    """A: the old stadium across the whole screen, in the new grays and greens."""
    s = pygame.Surface((W, H)); s.fill(SKY); s.fill(SKY2, (0, 110, W, 60)); dither(s, SKY2, R(0, 84, W, 26))
    base = team_colors(p).base
    for x in (322, 604): tower(s, x, 58, 150)
    stands(s, 146, 236, base, q); field(s, 244); helmet(s, p, q, letter)
    return pygame.transform.scale_by(s, 2)


def window(p, q, letter):
    """B: today's turf everywhere; the stadium is a picture in a box on the right."""
    scene = pygame.Surface((W, H)); scene.fill(SKY); scene.fill(SKY2, (0, 130, W, 60)); dither(scene, SKY2, R(0, 104, W, 26))
    base = team_colors(p).base
    for x in (322, 596): tower(scene, x, 74, 160)
    stands(scene, 156, 232, base, q, share=1); field(scene, 240, 450); helmet(scene, p, q, letter)
    scene = pygame.transform.scale_by(scene, 2)
    out = pixel.turf_field((1280, 720)).copy()
    box = R(560, 122, 680, 506)
    pixel.rect(out, INK, box.move(0, 4), border_radius=10); pixel.rect(out, C(50, 57, 63), box, border_radius=10)
    inner = box.inflate(-12, -12)
    keep = pygame.Surface(inner.size, pygame.SRCALPHA); pixel.rect(keep, WHITE, keep.get_rect(), border_radius=6)
    pic = pygame.Surface(inner.size, pygame.SRCALPHA); pic.blit(scene, (0, 0), inner.move(0, 18)); pic.blit(keep, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    out.blit(pic, inner)
    return out


def endzone(p, q, letter):
    """C: the end zone in the team's color, goalposts, a packed team-color crowd, and the
    program box as the stadium's big screen."""
    s = pygame.Surface((W, H)); s.fill(SKY); s.fill(SKY2, (0, 96, W, 60)); dither(s, SKY2, R(0, 70, W, 26))
    base = team_colors(p).base
    for x in (408, 620): tower(s, x, 66, 130)
    for x in (456, 586):                       # the big screen's legs (the program box)
        s.fill(INK, (x - 1, 40, 8, 90)); s.fill(RAIL, (x, 40, 6, 90))
    stands(s, 126, 206, base, q, share=1, flags=False); top = 214; field(s, top)
    zone, stripe = mix(p, team_colors(p).base, .35), mix(mix(p, team_colors(p).base, .35), WHITE, .16)
    for y in range(top + 8, top + 50):
        for x in range(W):
            s.set_at((x, y), stripe if ((x + (y - top) * 1) // 9) % 2 else zone)
    s.fill(WHITE, (0, top + 6, W, 2)); s.fill(WHITE, (0, top + 50, W, 3))
    x, y = 330, 86                              # the goalposts
    for color, d in ((INK, 1), (C(255, 200, 72), 0)):
        for r in (R(x - 38, y, 3, 74), R(x + 36, y, 3, 74), R(x - 38, y + 72, 77, 3), R(x - 1, y + 74, 4, 60)):
            s.fill(color, r.inflate(2 * d, 2 * d))
    s.fill(base, (x - 34, y, 8, 3)); s.fill(base, (x + 40, y, 8, 3))
    helmet(s, p, q, letter)
    return pygame.transform.scale_by(s, 2)


def menu(style, name, first, second):
    folder = Path(tempfile.mkdtemp()); os.environ["DDF_DATA_DIR"] = str(folder)
    profile = ProfileController(folder / "p.json"); profile.create_profile(name, first, second)
    main_menu.draw_menu_field = lambda s, p, q, letter="": s.blit(style(C(p), C(q), letter), (0, 0))
    app = DesktopApplication(profile, run_store=RunSaveStore(folder), window_size=(1280, 720))
    out = pygame.Surface((1280, 720)); app.router.draw(out)
    return out


if __name__ == "__main__":
    out = Path(__file__).parent
    for key, style in (("a-night", night), ("b-window", window), ("c-endzone", endzone)):
        pygame.image.save(menu(style, "Molly", "navy", "gold"), out / f"menu-{key}.png")
    sheet = pygame.Surface((1280, 720))
    for i, (style, team) in enumerate(((night, ("Red Foxes", "crimson", "silver")), (endzone, ("Red Foxes", "crimson", "silver")), (window, ("Valley Hawks", "silver", "purple")), (endzone, ("Valley Hawks", "silver", "purple")))):
        sheet.blit(pygame.transform.smoothscale(menu(style, *team), (640, 360)), (i % 2 * 640, i // 2 * 360))
    pygame.image.save(sheet, out / "menu-other-teams.png")
