"""Step 31 ideas for showing which defense stops which play, on the game's real cards.

Reference only. Run from the project folder:
SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/step31/matchup_mockup.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
import pygame

pygame.init()
pygame.display.set_mode((9, 9))
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG as CALLS, OFFENSIVE_PLAY_CATALOG as PLAYS
from src.engine.football_enums import FootballCardFamily as F, FootballPosition as P
from src.ui.football_card_faces import draw_card_face, play_face, scheme_face
from src.ui.football_lead_scene import stand_in
from src.ui.perk_heads import HEAD_SKIN
from src.ui.pixel_font import kit_font
from src.ui.player_art import Headwear
from src.ui.style import CARD_PASS_ART, CARD_RUN_ART

OUT = Path(__file__).parent
BG, WHITE, INK = (34, 39, 43), (242, 242, 242), (14, 16, 18)
GOLD, GREEN, GRAY, RED = (255, 200, 72), (94, 220, 120), (150, 158, 164), (240, 90, 80)
ORDER = (F.INSIDE_RUN, F.OUTSIDE_RUN, F.SHORT_PASS, F.DEEP_PASS)
SHORT = {F.INSIDE_RUN: "INSIDE", F.OUTSIDE_RUN: "OUTSIDE", F.SHORT_PASS: "SHORT", F.DEEP_PASS: "DEEP"}
COLOR = {f: tuple(CARD_RUN_ART if f in ORDER[:2] else CARD_PASS_ART)[:3] for f in ORDER}
# Average yards between equal players: open, slowed, stopped (measured from FAMILY_PROFILES).
YARDS = {F.INSIDE_RUN: (7.3, 4.1, 1.4), F.OUTSIDE_RUN: (9.7, 5.8, 3.2),
         F.SHORT_PASS: (7.8, 4.3, 2.2), F.DEEP_PASS: (9.3, 6.5, 3.2)}
HEADS = list(HEAD_SKIN)
W, H = 116, 206


def level(call, play):
    return 2 if call is play else 1 if COLOR[call] == COLOR[play] else 0


def text(s, words, at, size=14, color=WHITE, anchor="topleft"):
    picture = kit_font(size).render(words, False, color)
    box = picture.get_rect(**{anchor: at})
    s.blit(picture, box)
    return box


def symbol(s, family, center, size, color=WHITE):
    """Hammer, lightning bolt, dart, rocket: drawn on a 24-unit square."""
    def at(x, y):
        return round(center[0] + (x - 12) * size / 24), round(center[1] + (y - 12) * size / 24)

    shapes = {
        F.INSIDE_RUN: (((3, 3), (21, 3), (21, 11), (3, 11)), ((9, 11), (15, 11), (15, 22), (9, 22))),
        F.OUTSIDE_RUN: (((14, 1), (4, 13), (11, 13), (8, 23), (20, 10), (13, 10), (18, 1)),),
        F.SHORT_PASS: (((23, 12), (14, 6), (14, 10), (7, 10), (3, 5), (1, 5), (3, 12), (1, 19), (3, 19), (7, 14),
                        (14, 14), (14, 18)),),
        F.DEEP_PASS: (((12, 0), (17, 6), (17, 14), (21, 19), (16, 19), (12, 17), (8, 19), (3, 19), (7, 14), (7, 6)),
                      ((10, 19), (14, 19), (12, 24))),
    }[family]
    for grow in (True, False):
        for shape in shapes:
            points = [at(*p) for p in shape]
            if grow:
                pygame.draw.polygon(s, INK, points, 4)
            pygame.draw.polygon(s, INK if grow else color, points)


def shield(s, center, size, color):
    x, y, r = *center, size / 2
    points = [(x - r, y - r * .9), (x, y - r * 1.1), (x + r, y - r * .9), (x + r, y + r * .1),
              (x + r * .6, y + r * .75), (x, y + r * 1.15), (x - r * .6, y + r * .75), (x - r, y + r * .1)]
    pygame.draw.polygon(s, color, points)
    pygame.draw.polygon(s, INK, points, 3)


def card(family, defense, head):
    s = pygame.Surface((W, H + 6), pygame.SRCALPHA)
    lead = P.LINEBACKERS if defense else P.RB
    catalog = CALLS if defense else PLAYS
    item = next(d for d in catalog.values() if d.family is family and d.lead is lead and d.effect is None)
    look = stand_in(lead, (40, 60, 170), (255, 200, 72), Headwear(HEADS[head]))
    face = (scheme_face if defense else play_face)(item, bars={lead: 4.0}, looks={lead: look})
    draw_card_face(s, pygame.Rect(0, 0, W, H), face, edge=pygame.Color(216, 222, 226))
    return s


def badge(s, family, defense, center=(94, 142), size=34):
    """The play's symbol: on a gold disc, or in a white shield on a defense."""
    if defense:
        shield(s, center, size + 6, WHITE)
        symbol(s, family, (center[0], center[1] - 1), size - 10, COLOR[family])
    else:
        pygame.draw.circle(s, INK, center, size // 2 + 2)
        pygame.draw.circle(s, COLOR[family], center, size // 2)
        symbol(s, family, center, size - 10)


def bars(s, call):
    """How far each play gets against this defense, in the card's lower half."""
    box = pygame.Rect(6, 118, W - 12, 66)
    pygame.draw.rect(s, (18, 21, 24), box, border_radius=4)
    for row, family in enumerate(ORDER):
        y, hit = box.y + 10 + row * 15, level(call, family)
        symbol(s, family, (box.x + 10, y), 13, COLOR[family])
        color = (RED, GOLD, GREEN)[hit]
        yards = YARDS[family][hit]
        pygame.draw.rect(s, color, (box.x + 21, y - 4, round(yards * 5.4), 8))
        text(s, f"{yards:.0f}", (box.right - 4, y), 15, WHITE, "midright")


def field(s, family, defense):
    """A tiny field: ground in front, air behind; a wall stands where the ball would go."""
    box = pygame.Rect(6, 120, W - 12, 64)
    pygame.draw.rect(s, (38, 110, 52), box, border_radius=4)
    pygame.draw.line(s, WHITE, (box.x + 4, box.bottom - 9), (box.right - 4, box.bottom - 9), 2)
    ball = (box.centerx, box.bottom - 5)
    spot = {F.INSIDE_RUN: (box.centerx, box.bottom - 24), F.OUTSIDE_RUN: (box.right - 12, box.bottom - 24),
            F.SHORT_PASS: (box.x + 26, box.y + 24), F.DEEP_PASS: (box.x + 60, box.y + 9)}
    x, y = spot[family]
    if defense:
        pygame.draw.rect(s, INK, (x - 15, y - 6, 30, 12))
        pygame.draw.rect(s, GOLD, (x - 13, y - 4, 26, 8))
    else:
        pygame.draw.line(s, WHITE, ball, (x, y), 4)
        pygame.draw.circle(s, COLOR[family], (x, y), 6)
    pygame.draw.circle(s, (150, 84, 40), ball, 4)


def big(s, scale=2):
    return pygame.transform.scale(s, (s.get_width() * scale, s.get_height() * scale))


def sheet(name, title, line, pairs, decorate, right=None):
    s = pygame.Surface((1240, 580))
    s.fill(BG)
    text(s, title, (24, 18), 27, GOLD)
    text(s, line, (24, 56), 15 * 1, WHITE) if False else text(s, line, (24, 54), 18, WHITE)
    x = 24
    for family, defense, head in pairs:
        c = card(family, defense, head)
        decorate(c, family, defense)
        s.blit(big(c), (x, 126))
        text(s, "THEIR PLAY" if not defense else "YOUR DEFENSE", (x + W, 100), 18, GRAY, "midtop")
        x += 2 * W + 22
    if right:
        right(s, x)
    pygame.image.save(s, OUT / name)


def verdicts(s, x):
    rows = (("SAME SYMBOL", "STOPPED", GREEN, F.INSIDE_RUN), ("SAME COLOR", "SLOWED", GOLD, F.OUTSIDE_RUN),
            ("OTHER COLOR", "WIDE OPEN", RED, F.DEEP_PASS))
    for i, (why, word, color, family) in enumerate(rows):
        y = 170 + i * 130
        pygame.draw.circle(s, COLOR[family], (x + 36, y), 32)
        symbol(s, family, (x + 36, y), 42)
        shield(s, (x + 122, y), 66, WHITE)
        symbol(s, F.INSIDE_RUN, (x + 122, y - 2), 40, COLOR[F.INSIDE_RUN])
        text(s, why, (x + 172, y - 26), 18, GRAY)
        text(s, word, (x + 172, y - 2), 27, color)


RUN_PAIR = ((F.INSIDE_RUN, False, 0), (F.INSIDE_RUN, True, 10), (F.DEEP_PASS, True, 13))
sheet("matchup-1-symbols.png", "1  MATCH THE SYMBOL", "Same symbol stops it. Same color slows it. Like matching cards.",
      RUN_PAIR, badge, verdicts)
sheet("matchup-2-bars.png", "2  YARD BARS", "Each defense shows how many yards every play gets against it.",
      tuple((f, True, 10 + i) for i, f in enumerate(ORDER)), lambda c, f, d: bars(c, f))
sheet("matchup-3-field.png", "3  FIELD MAP", "The gold wall stands where the ball would go.",
      ((F.INSIDE_RUN, False, 0), (F.INSIDE_RUN, True, 10), (F.DEEP_PASS, False, 1), (F.DEEP_PASS, True, 13)), field)


def both(c, family, defense):
    if defense:
        bars(c, family)
    badge(c, family, defense, (92, 84) if defense else (94, 142), 30 if defense else 34)


sheet("matchup-4-both.png", "4  SYMBOLS + BARS", "Match the symbol to stop it. The bars show what gets through.",
      ((F.INSIDE_RUN, False, 0), (F.INSIDE_RUN, True, 10), (F.SHORT_PASS, False, 1), (F.SHORT_PASS, True, 12)), both)

# The upgrade symbols, on the shop's kind of tile.
s = pygame.Surface((760, 300))
s.fill(BG)
for i, (words, color) in enumerate((("NEXT GAME", GOLD), ("WHOLE RUN", (80, 170, 255)))):
    box = pygame.Rect(24 + i * 368, 24, 344, 252)
    pygame.draw.rect(s, (22, 26, 29), box, border_radius=12)
    pygame.draw.rect(s, color, box, 4, border_radius=12)
    text(s, "QB", (box.x + 190, box.y + 30), 27)
    text(s, "+4" if i == 0 else "+2", (box.x + 190, box.y + 72), 54, GREEN)
    text(s, "POWER", (box.x + 190, box.y + 138), 27)
    x, y = box.x + 92, box.y + 92
    if i == 0:
        for top in (-1, 1):
            pygame.draw.rect(s, color, (x - 44, y + top * 52 - 7, 88, 14), border_radius=4)
        pygame.draw.polygon(s, WHITE, [(x - 34, y - 45), (x + 34, y - 45), (x + 5, y), (x + 34, y + 45), (x - 34, y + 45), (x - 5, y)])
        pygame.draw.polygon(s, color, [(x - 20, y - 26), (x + 20, y - 26), (x, y - 2)])
        pygame.draw.polygon(s, color, [(x - 30, y + 45), (x + 30, y + 45), (x, y + 18)])
    else:
        pygame.draw.circle(s, WHITE, (x, y), 58)
        pygame.draw.circle(s, (40, 120, 220), (x, y), 53)
        pygame.draw.polygon(s, WHITE, [(x, y - 36), (x + 32, y), (x + 13, y), (x + 13, y + 34), (x - 13, y + 34), (x - 13, y), (x - 32, y)])
    text(s, words, (box.centerx, box.bottom - 22), 27, color, "midbottom")
pygame.image.save(s, OUT / "upgrade-symbols.png")
