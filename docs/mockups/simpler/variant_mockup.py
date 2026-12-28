"""Cards you can tell apart without hovering, and exact yards on every card. Reference only.
SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/simpler/variant_mockup.py
"""
from simpler_match_mockup import *  # noqa: F401,F403
from src.engine.football_enums import FootballCardEffect as E
from src.ui.football_card_variants import DISC_COLORS, EFFECT_SYMBOLS
from src.ui.style import RARITY_COLORS
from src.engine.football_shop_models import FootballShopRarity as R

RAR = {r: tuple(pygame.Color(c))[:3] for r, c in RARITY_COLORS.items()}
# play, yards, base, big play, stamina bars, effect name, its line, color, pattern, rarity
CARDS = [
    (F.OUTSIDE_RUN, 6, 6, 8, 4, None, None, None, None, R.COMMON),
    (F.OUTSIDE_RUN, 7, 6, 8, 3, "GROWS", "+1 yard each use", (70, 170, 80), "leaf", R.RARE),
    (F.SHORT_PASS, 5, 5, 6, 4, "LAST 2:00", "Half the clock", (240, 150, 34), "rays", R.UNCOMMON),
    (F.INSIDE_RUN, 4, 4, 4, 4, "WEAR DOWN", "Next defense +2", (120, 84, 200), "chevron", R.UNCOMMON),
    (F.DEEP_PASS, 11, 8, 20, 2, "COPIES", "+1 per Deep Pass", (30, 160, 170), "check", R.VERY_RARE),
]


def pattern(size, kind, color, strength=60):
    w, h = size
    s = pygame.Surface(size)
    s.fill(tuple(int(c * .55) for c in color))
    light = tuple(min(255, int(c * .55) + strength) for c in color)
    if kind == "leaf":
        for y in range(-10, h, 26):
            for x in range(-10 + (y // 26 % 2) * 14, w, 28):
                pygame.draw.polygon(s, light, ((x, y + 18), (x + 10, y), (x + 20, y + 18)))
    elif kind == "rays":
        import math
        for a in range(0, 360, 30):
            p = [(w / 2, h / 2)] + [(w / 2 + 400 * math.cos(math.radians(b)), h / 2 + 400 * math.sin(math.radians(b))) for b in (a, a + 14)]
            pygame.draw.polygon(s, light, p)
    elif kind == "chevron":
        for y in range(-60, h + 60, 28):
            pygame.draw.lines(s, light, False, ((-5, y), (w / 2, y + 34), (w + 5, y)), 9)
    elif kind == "check":
        for y in range(0, h, 20):
            for x in range((y // 20 % 2) * 20, w, 40):
                s.fill(light, (x, y, 20, 20))
    return s


def rounded(s, picture, box, radius=8):
    mask = pygame.Surface(box.size, pygame.SRCALPHA)
    pygame.draw.rect(mask, WHITE, mask.get_rect(), border_radius=radius)
    top = picture.convert_alpha()
    top.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    s.blit(top, box)


def big_card(s, x, y, data, look, lift=0):
    family, yards, base, big, bars, effect, line, color, kind, rarity = data
    box = pygame.Rect(x, y - lift, 200, 292)
    run = RED if family.is_run else BLUE
    edge = RAR[rarity]
    pygame.draw.rect(s, INK, box.inflate(20, 20), border_radius=18)
    pygame.draw.rect(s, edge, box.inflate(14, 14), border_radius=15)
    pygame.draw.rect(s, BOX, box, border_radius=8)
    if effect and look == "B":
        rounded(s, pattern(box.size, kind, color), box)
    band = pygame.Rect(box.x, box.y, 200, 36)
    pygame.draw.rect(s, run, band, border_top_left_radius=8, border_top_right_radius=8)
    text(s, family.label.upper(), 18, WHITE, center=band.center)
    art = pygame.Rect(box.x, band.bottom, 200, 112)
    if effect and look in "AB":
        s.blit(pattern(art.size, kind, color, 45), art)
    else:
        s.fill(DARK[family.is_run], art)
    person(s, WHO[family], pygame.Rect(art.x + 70, art.y + 6, 124, 104))
    s.blit(card_symbol(family, False, 44), (art.x + 10, art.y + 8))
    changed = GREEN if yards > base else RED if yards < base else WHITE
    low = art.bottom
    if effect and look == "B":
        pygame.draw.rect(s, BOX, (box.x + 10, low + 6, 180, 86), border_radius=8)
    text(s, str(yards), 54, changed, center=(box.x + 58, low + 36))
    text(s, "YARDS", 18, GRAY, center=(box.x + 58, low + 74))
    text(s, f"{big}%", 27, GOLD, center=(box.x + 145, low + 20))
    text(s, "BIG PLAY", 17, GRAY, center=(box.x + 145, low + 40))
    for i in range(4):
        pygame.draw.rect(s, GREEN if i < bars else (80, 86, 92), (box.x + 106 + i * 20, low + 58, 16, 10))
    text(s, "STAMINA", 17, GRAY, center=(box.x + 145, low + 80))
    if effect:
        foot = pygame.Rect(box.x, box.bottom - 50, 200, 50)
        if look == "C":
            foot = pygame.Rect(box.x - 7, box.bottom - 50, 214, 34)
        pygame.draw.rect(s, color, foot, border_bottom_left_radius=8, border_bottom_right_radius=8)
        if look == "C":
            pygame.draw.rect(s, INK, foot, 3)
            text(s, effect, 18, WHITE, center=foot.center)
        else:
            text(s, effect, 18, WHITE, center=(foot.centerx, foot.y + 15))
            text(s, line, 17, WHITE, center=(foot.centerx, foot.y + 37))
    return box


def looks():
    s = pygame.Surface((1280, 1080))
    s.fill(BG)
    for row, (look, words) in enumerate((("A", "A  COLORED PICTURE + EFFECT WRITTEN ON THE CARD"), ("B", "B  WHOLE CARD PATTERNED"),
                                         ("C", "C  RIBBON WITH THE EFFECT'S NAME"))):
        text(s, words, 18, GOLD, topleft=(40, 8 + row * 358))
        for i, data in enumerate(CARDS):
            big_card(s, 50 + i * 244, 46 + row * 358, data, look)
    return s


def exact():
    s = pygame.Surface((W, H))
    stage(s, 262, "2ND & 6")
    panel = pygame.Rect(872, 100, 268, 74)
    pygame.draw.rect(s, INK, panel.inflate(6, 6), border_radius=12)
    pygame.draw.rect(s, THEIRS, panel, border_radius=10)
    text(s, "PUMAS DEFENSE", 18, WHITE, center=(panel.centerx, panel.y + 16))
    for i, (family, stop) in enumerate(((F.INSIDE_RUN, 4), (F.OUTSIDE_RUN, 2), (F.SHORT_PASS, 1), (F.DEEP_PASS, 0))):
        s.blit(card_symbol(family, True, 34), (panel.x + 10 + i * 65, panel.y + 34))
        text(s, f"-{stop}" if stop else "0", 18, WHITE, midleft=(panel.x + 47 + i * 65, panel.y + 52))
    hand = [(F.INSIDE_RUN, 2, 6, 4, 4, None, None, None, None, R.COMMON), CARDS[1], CARDS[2], CARDS[4]]
    for i, data in enumerate(hand):
        big_card(s, 170 + i * 250, 392, data, "A", lift=14 if i == 1 else 0)
    return s


pygame.image.save(looks(), str(HERE / "4-card-looks.png"))
pygame.image.save(exact(), str(HERE / "5-exact-yards.png"))
