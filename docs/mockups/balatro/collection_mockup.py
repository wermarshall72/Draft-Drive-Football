"""Draws the Collection screen's two layouts for plan step 22N (reference only).

Run from the project folder: SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/collection_mockup.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]
import pygame
from shop_mockup import BLUE, BOX, EDGE, GOLD, GREEN, INK, MUTED, SLOT, WELL, WHITE, rbox, text

from src.engine.football_appearance import POSITION_ART, FootballPlayerAppearance as Look
from src.engine.football_card_effects import FootballCardEffect as Effect
from src.engine.football_coaches import COACHES_BY_ID, DEFENSIVE_COACHES, OFFENSIVE_COACHES
from src.engine.football_player_catalog import PLAYER_TYPES, TRANSFER_PLAYER_TYPES
from src.engine.football_shop_catalog import (
    BONUS_CARD_CATALOG, CARD_EFFECT_RARITIES, COACH_UPGRADE_CATALOG, DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
)
from src.ui.coach_art import draw_coach_portrait
from src.ui.coach_upgrade_art import upgrade_picture
from src.ui.football_card_faces import card_edge, draw_card_face, shop_face
from src.ui.football_player_perks import perk_rules
from src.ui.football_ui_kit import rarity_color, rarity_label
from src.ui.player_art import player_head
from src.ui.style import SKIN_TONES

R = pygame.Rect
TABS = ("PLAYS", "BONUS + SHOP", "PLAYERS", "COACHES", "UPGRADES")
NAVY, YEL = (0, 0, 110), (255, 200, 72)


def wrap(s, words, x, y, width, size=17, color=WHITE, gap=4):
    from src.ui.pixel_font import kit_font
    font, line = kit_font(size), ""
    for word in [*words.split(), None]:
        trial = f"{line} {word}".strip() if word else None
        if trial and font.size(trial)[0] <= width:
            line = trial
            continue
        text(s, line, (x, y), size, color)
        y += font.get_height() + gap
        line = word
    return y


def frame(tab, count):
    s = pygame.Surface((1280, 720))
    s.fill((37, 74, 48))
    for x in range(0, 1280, 160):
        pygame.draw.rect(s, (41, 82, 53), (x, 0, 80, 720))
    text(s, "COLLECTION", (24, 14), 40, YEL, drop=True)
    text(s, count, (1010, 28), 17, WHITE, "topright")
    rbox(s, R(1050, 14, 206, 46), SLOT)
    text(s, "BACK [ESC]", (1153, 37), 18, WHITE, "center")
    x = 24
    for name in TABS:
        rbox(s, R(x, 74, 236, 44), BLUE if name == tab else SLOT)
        text(s, name, (x + 118, 96), 18, WHITE, "center")
        x += 249
    return s


def heading(s, words, x, y, width):
    r = text(s, words, (x, y), 18, GOLD)
    pygame.draw.rect(s, EDGE, (r.right + 12, r.centery, x + width - r.right - 12, 2))


def tile(s, box, color, chosen=False):
    rbox(s, box, YEL if chosen else color)
    rbox(s, box.inflate(-6, -6), WELL)


def details(s):
    rbox(s, R(884, 130, 372, 574), BOX)
    return R(904, 146, 332, 540)


def tag(s, words, color, x, y):
    return text(s, words, (x, y), 17, color)


def players():
    s = frame("PLAYERS", "56 PLAYERS")
    rbox(s, R(24, 130, 846, 574), BOX)
    everyone = [*[p for p in PLAYER_TYPES if p.perk and p.specialist], *TRANSFER_PLAYER_TYPES]
    positions = list(dict.fromkeys(p.position for p in everyone))
    for row, position in enumerate(positions):
        y = 144 + row * 69
        text(s, position.value.replace("_", " ")[:2].upper() if len(position.value) < 3 else
             {"O_LINE": "OL", "D_LINE": "DL", "LINEBACKERS": "LB", "CORNERBACKS": "CB", "SAFETIES": "S"}[position.value],
             (40, y + 30), 20, GOLD, "midleft")
        mine = [p for p in everyone if p.position is position]
        for column, player in enumerate(mine[:7]):
            box = R(84 + column * 111, y, 105, 63)
            chosen = row == 1 and column == 2
            transfer = player in TRANSFER_PLAYER_TYPES
            tile(s, box, rarity_color("very_rare") if transfer else EDGE, chosen)
            head = player_head(Look(POSITION_ART[position], SKIN_TONES[(row + column) % len(SKIN_TONES)], NAVY, YEL), 60, transfer)
            s.blit(head, head.get_rect(midbottom=(box.centerx, box.bottom - 3)))
            if chosen:
                pick = player, head
    player, head = pick
    d = details(s)
    big = pygame.transform.scale_by(head, 2)
    s.blit(big, big.get_rect(midtop=(d.centerx, d.top)))
    y = d.top + big.get_height() + 14
    y = wrap(s, player.name.upper(), d.x, y, d.w, 20)
    text(s, "RUNNING BACK · DRAFT OR TRANSFER", (d.x, y + 2), 17, MUTED)
    text(s, f"POWER {player.base_power}   VOLATILITY {player.base_volatility_pct}%   STAMINA {player.base_stamina_pct}%",
         (d.x, y + 30), 17, WHITE)
    text(s, player.perk.name.upper(), (d.x, y + 68), 20, GOLD)
    y = wrap(s, perk_rules(player.perk), d.x, y + 98, d.w)
    return s


def plays():
    s = frame("PLAYS", "12 CARDS · 11 SPECIALS")
    rbox(s, R(24, 130, 846, 574), BOX)
    offense, defense = list(OFFENSIVE_PLAY_CATALOG.values())[:6], list(DEFENSIVE_SCHEME_CATALOG.values())[:6]
    heading(s, "PLAYS", 40, 142, 814)
    heading(s, "DEFENSE CALLS", 40, 340, 814)
    for row, cards in enumerate((offense, defense)):
        for column, card in enumerate(cards):
            draw_card_face(s, R(42 + column * 137, 166 + row * 198, 126, 164), shop_face(card),
                           edge=card_edge(card.action.value), selected=(row, column) == (0, 5))
    heading(s, "SPECIAL VERSIONS", 40, 540, 814)
    names = {Effect.LATER_DOWNS: "3RD + 4TH DOWN", Effect.THIRD_DOWN: "3RD DOWN"}
    for i, effect in enumerate(CARD_EFFECT_RARITIES):
        box = R(40 + i % 4 * 205, 566 + i // 4 * 45, 197, 39)
        tile(s, box, rarity_color(CARD_EFFECT_RARITIES[effect]))
        text(s, names.get(effect, effect.value.replace("_", " ").upper()), box.center, 17, WHITE, "center")
    d = details(s)
    card = offense[5]
    draw_card_face(s, R(d.centerx - 88, d.top, 176, 228), shop_face(card), edge=card_edge("deep_pass"))
    text(s, card.name.upper(), (d.x, 392), 20)
    tag(s, rarity_label("common").upper(), rarity_color("common"), d.x, 418)
    y = wrap(s, card.description, d.x, 446, d.w)
    y = wrap(s, "Uses your QB and WR.", d.x, y + 6, d.w)
    y = wrap(s, "Stopped by Deep Coverage.", d.x, y + 6, d.w, color=MUTED)
    text(s, "IN YOUR PLAYBOOK: 2", (d.x, 672), 17, GOLD)
    return s


def coaches(layout):
    s = frame("COACHES", "10 HEAD COACHES · 21 SHOP COACHES")
    cards = COACH_UPGRADE_CATALOG
    if layout == "A":
        rbox(s, R(24, 130, 846, 574), BOX)
        heading(s, "HEAD COACHES", 40, 142, 814)
        for i, coach in enumerate((*OFFENSIVE_COACHES, *DEFENSIVE_COACHES)):
            box = R(40 + i * 82, 168, 76, 108)
            tile(s, box, EDGE)
            draw_coach_portrait(s, box.inflate(-12, -10), coach.coach_id, pygame.Color(*NAVY))
        heading(s, "SHOP COACHES", 40, 292, 814)
        for i, card in enumerate(cards):
            box = R(42 + i % 7 * 117, 318 + i // 7 * 126, 110, 118)
            tile(s, box, rarity_color(card.rarity), card.card_id == "win_streak")
            s.blit(upgrade_picture(card.card_id, 100), (box.x + 5, box.y + 9))
        d = details(s)
        card = next(c for c in cards if c.card_id == "win_streak")
        s.blit(upgrade_picture(card.card_id, 180), (d.centerx - 90, d.top))
        text(s, card.name.upper(), (d.x, 346), 20)
        tag(s, f"{rarity_label(card.rarity).upper()} · {card.cost} AP · FROM WEEK 5", rarity_color(card.rarity), d.x, 374)
        wrap(s, card.description, d.x, 404, d.w)
        text(s, "ON YOUR TEAM NOW", (d.x, 672), 17, GOLD)
        return s
    rbox(s, R(24, 130, 1232, 574), BOX)
    heading(s, "SHOP COACHES", 40, 142, 1180)
    for i, card in enumerate(cards[:12]):
        box = R(40 + i % 3 * 398, 170 + i // 3 * 131, 388, 123)
        tile(s, box, rarity_color(card.rarity))
        s.blit(upgrade_picture(card.card_id, 84), (box.x + 10, box.y + 10))
        text(s, card.name.upper(), (box.x + 104, box.y + 10), 17, rarity_color(card.rarity))
        s.set_clip(R(box.x, box.y, box.w - 8, box.h - 6))
        wrap(s, card.description, box.x + 104, box.y + 32, 274, 17, gap=1)
        s.set_clip(None)
    pygame.draw.rect(s, EDGE, (1240, 170, 8, 516))
    pygame.draw.rect(s, WHITE, (1240, 170, 8, 220))
    return s


if __name__ == "__main__":
    here = Path(__file__).parent
    for name, picture in {"a-plays": plays(), "a-players": players(), "a-coaches": coaches("A"), "b-coaches": coaches("B")}.items():
        pygame.image.save(picture, here / f"collection-{name}.png")
