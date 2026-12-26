"""Step 31, second try: the play's symbol IS the card's picture (no arrow).

Reference only. Run from the project folder:
SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/step31/matchup_final_mockup.py
"""
from matchup_mockup import (BG, COLOR, F, GOLD, GRAY, GREEN, H, HEADS, INK, ORDER, OUT, P, RED, W, WHITE, YARDS,
                            Headwear, big, level, shield, stand_in, text)
import pygame

from src.ui.player_art import player_sprite
from src.ui.style import CARD_PASS_DARK, CARD_RUN_DARK

DARK = {f: tuple(CARD_RUN_DARK if f in ORDER[:2] else CARD_PASS_DARK)[:3] for f in ORDER}
TITLE = {F.INSIDE_RUN: ("INSIDE", "RUN"), F.OUTSIDE_RUN: ("OUTSIDE", "RUN"),
         F.SHORT_PASS: ("SHORT", "PASS"), F.DEEP_PASS: ("DEEP", "PASS")}


def icon(s, family, center, size, color=WHITE, detail=INK, outline=True):
    """Hammer (power up the middle), bolt (speed outside), target (a short, exact throw),
    rocket (a long one). On a 32-unit square, drawn large and shrunk."""
    k = 8
    art = pygame.Surface((36 * k, 36 * k), pygame.SRCALPHA)

    def pts(*points):
        return [((x + 2) * k, (y + 2) * k) for x, y in points]

    def fill(shape, paint):
        pygame.draw.polygon(art, paint, pts(*shape))

    if family is F.INSIDE_RUN:
        hammer = pygame.Surface(art.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(hammer, color, (15.5 * k, 13 * k, 5 * k, 21 * k), border_radius=k)
        pygame.draw.rect(hammer, color, (7 * k, 3 * k, 22 * k, 11 * k), border_radius=2 * k)
        pygame.draw.rect(hammer, detail, (11 * k, 3 * k, k, 11 * k))
        pygame.draw.rect(hammer, detail, (24 * k, 3 * k, k, 11 * k))
        turned = pygame.transform.rotate(hammer, -38)
        art.blit(turned, turned.get_rect(center=art.get_rect().center))
    elif family is F.OUTSIDE_RUN:
        fill(((20, 0), (5, 18), (14, 18), (10, 32), (27, 12), (17, 12), (25, 0)), color)
    elif family is F.SHORT_PASS:
        middle = (18 * k, 18 * k)
        for radius, paint in ((16, color), (12, detail), (9, color), (5, detail), (2, color)):
            pygame.draw.circle(art, paint, middle, radius * k)
    else:
        rocket = pygame.Surface(art.get_size(), pygame.SRCALPHA)
        body = [(16, 0), (21, 5), (22, 11), (22, 21), (10, 21), (10, 11), (11, 5)]
        for shape in (body, [(10, 13), (4, 20), (4, 26), (10, 21)], [(22, 13), (28, 20), (28, 26), (22, 21)]):
            pygame.draw.polygon(rocket, color, pts(*shape))
        pygame.draw.circle(rocket, detail, (18 * k, 12 * k), 3 * k)
        pygame.draw.polygon(rocket, GOLD, pts((12, 23), (20, 23), (16, 32)))
        turned = pygame.transform.rotate(rocket, -40)
        art.blit(turned, turned.get_rect(center=art.get_rect().center))
    small = pygame.transform.smoothscale(art, (size, size))
    box = small.get_rect(center=center)
    if outline:
        dark = pygame.mask.from_surface(small, 90).to_surface(setcolor=(*INK, 255), unsetcolor=(0, 0, 0, 0))
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            s.blit(dark, box.move(dx, dy))
    s.blit(small, box)


def player(s, position, head, area):
    look = stand_in(position, (40, 60, 170), (255, 200, 72), Headwear(HEADS[head]))
    picture = player_sprite(look.asset_key, look.primary, look.secondary, look.skin, look.wear)
    picture = picture.subsurface(picture.get_bounding_rect())
    ratio = min(area.w / picture.get_width(), area.h / picture.get_height())
    picture = pygame.transform.smoothscale(picture, (round(picture.get_width() * ratio), round(picture.get_height() * ratio)))
    s.blit(picture, picture.get_rect(midbottom=area.midbottom))


def card(family, defense, head, foot=True):
    """At twice the real size, so the symbol can be judged."""
    s = pygame.Surface((W * 2, H * 2), pygame.SRCALPHA)
    pygame.draw.rect(s, (216, 222, 226), s.get_rect(), border_radius=14)
    inner = s.get_rect().inflate(-12, -12)
    pygame.draw.rect(s, (22, 26, 29), inner, border_radius=9)
    band = pygame.Rect(inner.x, inner.y, inner.w, 84)
    pygame.draw.rect(s, COLOR[family], band, border_top_left_radius=9, border_top_right_radius=9)
    first, second = TITLE[family]
    if defense:
        text(s, "STOPS", (band.centerx, band.y + 1), 30, WHITE, "midtop")
        text(s, first, (band.centerx, band.y + 27), 27, WHITE, "midtop")
        text(s, second, (band.centerx, band.y + 55), 27, WHITE, "midtop")
    else:
        text(s, first, (band.centerx, band.y + 10), 27, WHITE, "midtop")
        text(s, second, (band.centerx, band.y + 44), 27, WHITE, "midtop")
    scene = pygame.Rect(inner.x, band.bottom, inner.w, 206)
    pygame.draw.rect(s, DARK[family], scene)
    center = (scene.x + 62, scene.y + 66)
    if defense:
        shield(s, center, 104, WHITE)
        icon(s, family, (center[0], center[1] - 2), 66, COLOR[family], WHITE, outline=False)
    else:
        icon(s, family, center, 100, WHITE, COLOR[family])
    player(s, P.LINEBACKERS if defense else P.RB, head, pygame.Rect(scene.x + 74, scene.y + 44, scene.w - 78, 160))
    tag = pygame.Rect(scene.right - 56, scene.y, 56, 38)
    pygame.draw.rect(s, GOLD, tag)
    text(s, "LB" if defense else "RB", tag.center, 27, INK, "center")
    for i in range(4):
        pygame.draw.rect(s, GREEN, (inner.x + 4 + i * 54, scene.bottom + 5, 50, 12))
    if defense and foot:
        for i, play in enumerate(ORDER):
            hit = level(family, play)
            box = pygame.Rect(inner.x + 3 + i * 54, scene.bottom + 23, 51, 66)
            pygame.draw.rect(s, ((104, 30, 30), (112, 80, 14), (24, 110, 52))[hit], box, border_radius=6)
            icon(s, play, (box.centerx, box.y + 21), 32, WHITE, (40, 40, 40), outline=False)
            text(s, f"+{YARDS[play][hit]:.0f}", (box.centerx, box.bottom - 3), 18, WHITE, "midbottom")
    elif not defense:
        text(s, "22S" if family in ORDER[:2] else "24S" if family is F.SHORT_PASS else "28S",
             (inner.right - 8, inner.bottom - 6), 18, WHITE, "bottomright")
    return s


def sheet(name, title, line, cards, width=1240, height=600, draw=None):
    s = pygame.Surface((width, height))
    s.fill(BG)
    text(s, title, (24, 18), 27, GOLD)
    text(s, line, (24, 54), 18, WHITE)
    for i, (family, defense, head) in enumerate(cards):
        x = 24 + i * 252
        text(s, "YOUR DEFENSE" if defense else "THEIR PLAY", (x + W, 100), 18, GRAY, "midtop")
        s.blit(card(family, defense, head), (x, 126))
    if draw:
        draw(s)
    pygame.image.save(s, OUT / name)


def verdicts(s):
    rows = (("SAME SYMBOL", "STOPPED", GREEN, F.INSIDE_RUN), ("SAME COLOR", "SLOWED", GOLD, F.OUTSIDE_RUN),
            ("OTHER COLOR", "WIDE OPEN", RED, F.DEEP_PASS))
    for i, (why, word, color, family) in enumerate(rows):
        x, y = 830, 180 + i * 130
        pygame.draw.circle(s, INK, (x, y), 43)
        pygame.draw.circle(s, COLOR[family], (x, y), 40)
        icon(s, family, (x, y), 54, WHITE, COLOR[family], outline=False)
        text(s, "VS", (x + 60, y), 18, GRAY, "center")
        shield(s, (x + 122, y), 78, WHITE)
        icon(s, F.INSIDE_RUN, (x + 122, y - 2), 50, COLOR[F.INSIDE_RUN], WHITE, outline=False)
        text(s, why, (x + 178, y - 30), 18, GRAY)
        text(s, word, (x + 178, y - 4), 27, color)


sheet("final-match-the-symbol.png", "MATCH THE SYMBOL", "Same symbol: stopped. Same color: slowed. Other color: wide open.",
      ((F.INSIDE_RUN, False, 0), (F.INSIDE_RUN, True, 10), (F.DEEP_PASS, True, 13)), draw=verdicts)
sheet("final-all-plays.png", "THE FOUR PLAYS", "Hammer, lightning, target, rocket. Runs are red. Passes are blue.",
      tuple((f, False, i) for i, f in enumerate(ORDER)), width=1044)
sheet("final-all-defenses.png", "THE FOUR DEFENSES", "The bottom row: average yards each play gains against it.",
      tuple((f, True, 10 + i) for i, f in enumerate(ORDER)), width=1044)
# Real size, as in a hand.
s = pygame.Surface((8 * 126 + 30, 240))
s.fill(BG)
for i in range(8):
    family, defense = ORDER[i % 4], i >= 4
    s.blit(pygame.transform.smoothscale(card(family, defense, i % 4 + (10 if defense else 0)), (W, H)), (20 + i * 126, 17))
pygame.image.save(s, OUT / "final-real-size.png")
