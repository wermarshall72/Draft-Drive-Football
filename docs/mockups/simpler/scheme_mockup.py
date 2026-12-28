"""Defense with no cards: always the same four schemes, which tire and can be upgraded. Reference only.
SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/simpler/scheme_mockup.py
"""
from simpler_match_mockup import *  # noqa: F401,F403

SCHEMES = [(F.INSIDE_RUN, 4, 2, 1, "USED LAST DRIVE"), (F.OUTSIDE_RUN, 7, 4, 3, "UPGRADED +1"),
           (F.SHORT_PASS, 6, 4, 0, None), (F.DEEP_PASS, 6, 4, 0, None)]


def picker():
    s = pygame.Surface((W, H))
    stage(s, 610, "PUMAS BALL", .7)
    veil = pygame.Surface((W, H), pygame.SRCALPHA)
    veil.fill((10, 12, 14, 175))
    s.blit(veil, (0, 0))
    panel = pygame.Rect(90, 110, 1100, 520)
    pygame.draw.rect(s, INK, panel.inflate(10, 10), border_radius=20)
    pygame.draw.rect(s, BG, panel, border_radius=16)
    text(s, "WHAT WILL YOU STOP?", 45, GOLD, center=(640, 156))
    for i, (family, stop, bars, level, note) in enumerate(SCHEMES):
        box = pygame.Rect(122 + i * 264, 210, 236, 372)
        color = RED if family.is_run else BLUE
        pygame.draw.rect(s, INK, box.inflate(14, 14), border_radius=16)
        pygame.draw.rect(s, GOLD if i == 1 else (170, 176, 184), box.inflate(8, 8), border_radius=13)
        pygame.draw.rect(s, BOX, box, border_radius=10)
        band = pygame.Rect(box.x, box.y, box.w, 44)
        pygame.draw.rect(s, color, band, border_top_left_radius=10, border_top_right_radius=10)
        text(s, family.label.upper(), 27 if len(family.label) < 11 else 18, WHITE, center=band.center)
        art = pygame.Rect(box.x, band.bottom, box.w, 142)
        s.fill(DARK[family.is_run], art)
        person(s, STOPPER[family], pygame.Rect(art.x + 72, art.y + 6, 156, 134))
        s.blit(card_symbol(family, True, 58), (art.x + 10, art.y + 10))
        text(s, f"-{stop}", 54, RED if stop < 6 else GREEN if level else WHITE, center=(box.centerx, art.bottom + 38))
        text(s, "YARDS", 18, GRAY, center=(box.centerx, art.bottom + 78))
        for b in range(4):
            pygame.draw.rect(s, GREEN if b < bars else (80, 86, 92), (box.centerx - 74 + b * 38, art.bottom + 98, 34, 14))
        text(s, "STAMINA", 18, GRAY, center=(box.centerx, art.bottom + 130))
        if note:
            text(s, note, 18, GOLD if level == 3 else RED, center=(box.centerx, box.bottom - 20))
    return s


def moment(title, color, family, sub, yards, stopped):
    s = pygame.Surface((W, H))
    play, x = stage(s, 610, "PUMAS BALL", .6)
    plate = pygame.Rect(330, 250, 620, 236)
    pygame.draw.rect(s, INK, plate.inflate(14, 14), border_radius=22)
    pygame.draw.rect(s, color, plate.inflate(6, 6), border_radius=18)
    pygame.draw.rect(s, BOX, plate, border_radius=14)
    if stopped:
        person(s, STOPPER[family], pygame.Rect(plate.x + 20, plate.y + 20, 190, 196))
    else:
        person(s, WHO[family], pygame.Rect(plate.x + 20, plate.y + 20, 190, 196), (THEIRS, WHITE), True)
    text(s, title, 45, color, center=(plate.x + 410, plate.y + 52))
    text(s, yards, 54, WHITE, center=(plate.x + 410, plate.y + 122))
    text(s, sub, 18, GRAY, center=(plate.x + 410, plate.y + 184))
    return s


pygame.image.save(picker(), str(HERE / "6-pick-a-scheme.png"))
both = pygame.Surface((W, 2 * 420))
both.blit(moment("STOPPED!", GREEN, F.OUTSIDE_RUN, "THEY RAN OUTSIDE. YOU WERE READY.", "NO GAIN", True), (0, 0), (0, 160, W, 415))
both.blit(moment("BEAT YOU DEEP!", RED, F.DEEP_PASS, "YOU WERE STOPPING OUTSIDE RUN", "+24 YARDS", False), (0, 424), (0, 160, W, 415))
pygame.image.save(both, str(HERE / "7-stopped-or-beaten.png"))
