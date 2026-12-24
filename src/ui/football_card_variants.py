"""Variants (plan step 22J): a card's special effect and its card upgrades, each drawn
as a round symbol.

A card shows its variants in a row at the bottom left, the effect first: muted at rest,
in full color while the card is hovered or selected, always in full color in the shop
and Playbook. In a match a gold ring marks an effect that applies on the current snap,
and a counted effect keeps its count ("+2") under the symbol. The hover boxes show the
big symbol, the name, and one plain sentence (football_card_boxes.py).

The symbols on cards are their own small drawings, one dot per pixel; the big ones are
the mockup's, enlarged by a whole number.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pygame

from src.engine.football_card_upgrades import CARD_UPGRADE_POWER
from src.engine.football_enums import FootballCardEffect, FootballCardUpgrade
from src.ui import pixel
from src.ui.football_card_tags import EFFECT_TEXT, ON, PLAIN, CardTag
from src.ui.football_ui_kit import blit_text, plain_font
from src.ui.pixel_font import NARROW_HEIGHT
from src.ui.style import (
    INK,
    RADIUS_5,
    VARIANT_REST_GRAY,
    VARIANT_REST_SHADE,
    WHITE,
    YELLOW,
)

SIDE = 24  # on a card, and on a narrow one
NARROW_SIDE = 20
BIG_SIDE = 40  # in a hover box
COUNT_HEIGHT = 13

_GOLD = (255, 200, 72)
_RED = (222, 60, 60)
_ORANGE = (240, 150, 34)
_SUN = (236, 110, 40)
_SLATE = (70, 84, 98)
_GREEN = (110, 236, 130)
_PALETTE = {"w": WHITE, "k": INK, "y": _GOLD, "r": _RED, "o": _SUN, "d": _SLATE, "g": _GREEN}

EFFECT_SYMBOLS = {
    FootballCardEffect.TWO_MINUTE: "clock",
    FootballCardEffect.LATER_DOWNS: "marker",
    FootballCardEffect.THIRD_DOWN: "marker",
    FootballCardEffect.RED_ZONE: "post",
    FootballCardEffect.COMEBACK: "comeback",
    FootballCardEffect.STRONG_EARLY: "sunrise",
    FootballCardEffect.GROWS: "sprout",
    FootballCardEffect.PUNISHES_REPEATS: "repeat",
    FootballCardEffect.STAYS_UP: "shield",
    FootballCardEffect.FIRST_DOWNS: "flame",
    FootballCardEffect.TIRES: "low",
    FootballCardEffect.COPIES: "stack",
    FootballCardEffect.NEW_PLAY: "sparkle",
    FootballCardEffect.SAME_LEAD: "player",
    FootballCardEffect.DRAWS: "draw",
    FootballCardEffect.BALL_HUNTER: "ball",
    FootballCardEffect.SAME_CALL: "equal",
    FootballCardEffect.NEW_CALL: "switch",
    FootballCardEffect.GOAL_LINE: "goal",
}
UPGRADE_SYMBOLS = {
    FootballCardUpgrade.POWER: "arm",
    FootballCardUpgrade.NO_TIRE: "full",
}
UPGRADE_NAMES = {
    FootballCardUpgrade.POWER: "POWER UPGRADE",
    FootballCardUpgrade.NO_TIRE: "NO-TIRE UPGRADE",
}
UPGRADE_TEXT = {
    FootballCardUpgrade.POWER: f"Its lead gets +{CARD_UPGRADE_POWER:g} power.",
    FootballCardUpgrade.NO_TIRE: "Its lead loses no bars.",
}

DISC_COLORS = {
    "clock": (232, 236, 240), "marker": _ORANGE, "post": _RED, "comeback": (52, 132, 220),
    "sunrise": (250, 214, 80), "sprout": (70, 176, 90), "repeat": (150, 108, 214),
    "shield": (120, 136, 150), "flame": (240, 96, 40), "low": (60, 66, 74),
    "arm": (232, 84, 76), "full": (52, 168, 112),
    "stack": (24, 140, 156), "sparkle": (214, 72, 150), "player": (56, 76, 180),
    "draw": (160, 98, 48), "ball": (28, 66, 84), "equal": (150, 30, 66),
    "switch": (172, 206, 60), "goal": (44, 116, 62),
}

# The small symbols, 12 x 12 pixels in the middle of the disc.
GLYPHS = {
    "clock": (".....rr.....", "............", ".....kk.....", ".....kk.....", ".....kk.....",
              "r....kk....r", "r....kkkkk.r", ".....kkkkk..", "............", "............",
              "............", ".....rr....."),
    "marker": ("..wwwwwwww..", "..wwwwkkkw..", "..wwwkkkkw..", "..wwkkwkkw..", "..wkkwwkkw..",
               "..wkkkkkkw..", "..wkkkkkkw..", "..wwwwwkkw..", "..wwwwwkkw..", "..wwwwwwww..",
               ".....kk.....", ".....kk....."),
    "post": (".yy......yy.", ".yy......yy.", ".yy......yy.", ".yy......yy.", ".yy......yy.",
             ".yyyyyyyyyy.", ".yyyyyyyyyy.", ".....yy.....", ".....yy.....", ".....yy.....",
             ".....yy.....", "....yyyy...."),
    "comeback": (".....ww.....", "....wwww....", "...wwwwww...", "..wwwwwwww..", ".wwwwwwwwww.",
                 "wwwwwwwwwwww", "....wwww....", "....wwww....", "....wwww....", "....wwww....",
                 "....wwww....", "....wwww...."),
    "sunrise": (".....oo.....", ".o...oo...o.", ".oo......oo.", "..o.oooo.o..", "...oooooo...",
                "..oooooooo..", "..oooooooo..", "kkkkkkkkkkkk", "kkkkkkkkkkkk", "............",
                "..kkkkkkkk..", "............"),
    "sprout": ("............", ".www....www.", "wwwww..wwwww", "wwwwwwwwwwww", ".wwwwwwwwww.",
               "...wwwwww...", ".....ww.....", ".....ww.....", ".....ww.....", "....wwww....",
               "..wwwwwwww..", "............"),
    "repeat": ("......w.....", "......ww....", "..wwwwwww...", ".wwwwwwww...", ".ww...ww..w.",
               ".ww...w..ww.", ".ww..w...ww.", ".w..ww...ww.", "...wwwwwwww.", "...wwwwwww..",
               "....ww......", ".....w......"),
    "shield": (".wwwwwwwwww.", ".wwwwwwwwww.", ".wwddddddww.", ".wwddddddww.", ".wwddddddww.",
               ".wwddddddww.", ".wwddddddww.", "..wwddddww..", "..wwwddwww..", "...wwwwww...",
               "....wwww....", ".....ww....."),
    "flame": (".....y......", ".....yy.....", ".....yyy....", "..y.yyyyy...", "..yyyyyyyy..",
              ".yyyyyyyyyy.", ".yyyywwyyyy.", ".yyywwwwyyy.", ".yywwwwwwyy.", "..ywwwwwwy..",
              "..yywwwwyy..", "....yyyy...."),
    "low": ("............", "............", "wwwwwwwwwww.", "wkkkkkkkkkw.", "wkrrkkkkkkww",
            "wkrrkkkkkkww", "wkrrkkkkkkww", "wkrrkkkkkkww", "wkkkkkkkkkw.", "wwwwwwwwwww.",
            "............", "............"),
    "full": ("............", "............", "wwwwwwwwwww.", "wkkkkkkkkkw.", "wkggkggkggww",
             "wkggkggkggww", "wkggkggkggww", "wkggkggkggww", "wkkkkkkkkkw.", "wwwwwwwwwww.",
             "............", "............"),
    "stack": ("....wwwwwwww", "....wkkkkkkw", "....wkkkkkkw", "..wwwwwwwwkw", "..wkkkkkkwkw",
              "..wkkkkkkwkw", "wwwwwwwwkwkw", "wyyyyyywkwww", "wyyyyyywkw..", "wyyyyyywww..",
              "wyyyyyyw....", "wwwwwwww...."),
    "sparkle": (".....ww.....", ".....ww.....", ".....ww.....", "....wwww....", "...wwwwww...",
                "wwwwwwwwwwww", "wwwwwwwwwwww", "...wwwwww...", "....wwww....", ".....ww.....",
                ".....ww.....", ".....ww....."),
    "player": ("............", "...yyyyyy...", "..yyyyyyyy..", "..yyyywwww..", "..yyyywkkkk.",
               "..yyyywwww..", "..yyyyykkkk.", "...yyyyy....", ".wwwwwwwwww.", "wwwwwwwwwwww",
               "wwwwwwwwwwww", ".wwwwwwwwww."),
    "draw": ("wwwwwww.....", "wkkkkkw.....", "wkkkkkw..g..", "wkkkkkw..g..", "wkkkkkwggggg",
             "wkkkkkwggggg", "wkkkkkw..g..", "wkkkkkw..g..", "wkkkkkw.....", "wkkkkkw.....",
             "wwwwwww.....", "............"),
    "ball": ("............", "............", "....oooo....", "..oooooooo..", ".owoowwoowo.",
             "owowwwwwwowo", "owowwwwwwowo", ".owoowwoowo.", "..oooooooo..", "....oooo....",
             "............", "............"),
    "equal": ("............", "............", ".wwwwwwwwww.", ".wwwwwwwwww.", ".wwwwwwwwww.",
              "............", "............", ".wwwwwwwwww.", ".wwwwwwwwww.", ".wwwwwwwwww.",
              "............", "............"),
    "switch": ("........k...", "........kk..", "kkkkkkkkkkk.", "kkkkkkkkkkkk", "........kkk.",
               "........k...", "...k........", ".kkk........", "kkkkkkkkkkkk", ".kkkkkkkkkkk",
               "..kk........", "...k........"),
    "goal": ("oo........oo", "oo........oo", "oo........oo", "oo........oo", "............",
             "wwwwwwwwwwww", "wwwwwwwwwwww", "............", "ww.ww.ww.ww.", ".ww.ww.ww.ww",
             "............", "............"),
    "arm": ("............", ".......wwww.", ".......wwwww", "..ww......ww", "..ww......ww",
            "wwwwww..www.", "wwwwww..www.", "..ww......ww", "..ww......ww", ".......wwwww",
            ".......wwww.", "............"),
}


@dataclass(frozen=True)
class Variant:
    """One variant on a card: what it is, whether it applies now, and its count."""

    symbol: str
    name: str  # "GROWS", "POWER UPGRADE"
    sentence: str
    active: bool = False  # a match effect that applies on the current snap (gold ring)
    live: bool = False  # in a match (muted at rest); False in the shop and Playbook
    count: int = 0
    now: str | None = None  # what it does on the current snap ("+3 yards now")

    @property
    def title(self) -> str:
        return f"{self.name} +{self.count}" if self.count else self.name


def card_variants(tag: CardTag | None, upgrades: tuple[FootballCardUpgrade, ...] = (),
                  *, live: bool = False) -> tuple[Variant, ...]:
    """A card's variants in order: its effect, then its upgrades. ``live`` marks a card
    in a match."""
    variants = []
    if tag is not None:
        assert tag.effect is not None
        variants.append(Variant(
            EFFECT_SYMBOLS[tag.effect], tag.name, EFFECT_TEXT[tag.effect],
            active=tag.state == ON, live=live or tag.state != PLAIN, count=tag.count,
            now=tag.now,
        ))
    in_match = live or (tag is not None and tag.state != PLAIN)
    variants.extend(
        Variant(UPGRADE_SYMBOLS[upgrade], UPGRADE_NAMES[upgrade], UPGRADE_TEXT[upgrade], live=in_match)
        for upgrade in upgrades)
    return tuple(variants)


# -- the symbols ------------------------------------------------------------------------


def _disc(side: int, color) -> pygame.Surface:
    """A sticker: an ink edge, a white rim, and the variant's color."""
    disc = pygame.Surface((side, side), pygame.SRCALPHA)
    center = (side - 1) / 2
    rings = ((side / 2, INK), (side / 2 - 1.2, WHITE), (side / 2 - 2.4, color))
    for y in range(side):
        for x in range(side):
            distance = ((x - center) ** 2 + (y - center) ** 2) ** 0.5
            for radius, shade in rings:
                if distance <= radius:
                    disc.set_at((x, y), shade)
    return disc


@lru_cache(maxsize=64)
def _small_symbol(symbol: str, side: int, muted: bool) -> pygame.Surface:
    image = _disc(side, DISC_COLORS[symbol])
    rows = GLYPHS[symbol]
    corner = (side - len(rows)) // 2
    for y, row in enumerate(rows):
        for x, dot in enumerate(row):
            if dot in _PALETTE:
                image.set_at((corner + x, corner + y), _PALETTE[dot])
    if muted:
        gray = pygame.transform.grayscale(image)
        gray.set_alpha(VARIANT_REST_GRAY)
        image.blit(gray, (0, 0))
        shade = VARIANT_REST_SHADE
        image.fill((shade, shade, shade, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return image


@lru_cache(maxsize=32)
def big_symbol(symbol: str, scale: int = 2) -> pygame.Surface:
    """The hover box's symbol: the mockup's 20 x 20 drawing, enlarged (shared)."""
    grid = pygame.Surface((20, 20), pygame.SRCALPHA)
    color = DISC_COLORS[symbol]
    pygame.draw.circle(grid, INK, (10, 10), 10)
    pygame.draw.circle(grid, WHITE, (10, 10), 9)
    pygame.draw.circle(grid, color, (10, 10), 8)
    polygon = pygame.draw.polygon
    if symbol == "clock":
        grid.fill(INK, (9, 4, 2, 7))
        grid.fill(INK, (9, 9, 5, 2))
        for tick in ((9, 3, 2, 1), (9, 16, 2, 1), (3, 9, 1, 2), (16, 9, 1, 2)):
            grid.fill(_RED, tick)
    elif symbol == "post":
        for bar in ((5, 4, 2, 7), (13, 4, 2, 7), (5, 10, 10, 2), (9, 11, 2, 5)):
            grid.fill(_GOLD, bar)
    elif symbol == "comeback":
        polygon(grid, WHITE, [(10, 3), (16, 9), (4, 9)])
        grid.fill(WHITE, (8, 9, 4, 7))
    elif symbol == "sunrise":
        pygame.draw.circle(grid, _SUN, (10, 12), 4)
        grid.fill(color, (5, 13, 11, 4))
        grid.fill(INK, (4, 13, 13, 1))
        for ray in ((9, 4, 2, 3), (4, 7, 2, 2), (14, 7, 2, 2), (3, 11, 2, 1), (15, 11, 2, 1)):
            grid.fill(_SUN, ray)
    elif symbol == "sprout":
        grid.fill(WHITE, (9, 8, 2, 8))
        pygame.draw.ellipse(grid, WHITE, (3, 4, 7, 5))
        pygame.draw.ellipse(grid, WHITE, (10, 6, 7, 5))
    elif symbol == "repeat":
        pygame.draw.circle(grid, WHITE, (10, 10), 6, 2)
        grid.fill(color, (12, 4, 5, 4))
        polygon(grid, WHITE, [(10, 2), (15, 5), (10, 8)])
    elif symbol == "shield":
        polygon(grid, WHITE, [(4, 4), (15, 4), (15, 10), (10, 16), (9, 16), (4, 10)])
        polygon(grid, _SLATE, [(10, 6), (13, 6), (13, 9), (10, 13)])
    elif symbol == "flame":
        polygon(grid, _GOLD, [(10, 2), (15, 9), (14, 15), (6, 15), (5, 9), (8, 9)])
        polygon(grid, WHITE, [(10, 9), (12, 13), (11, 15), (9, 15), (8, 13)])
    elif symbol in ("low", "full"):
        grid.fill(WHITE, (4, 6, 11, 8))
        grid.fill(WHITE, (15, 8, 2, 4))
        grid.fill(INK, (5, 7, 9, 6))
        if symbol == "low":
            grid.fill(_RED, (6, 8, 2, 4))
        else:
            for index in range(3):
                grid.fill(_GREEN, (6 + index * 3, 8, 2, 4))
    else:  # the "4" marker and the "+3": the small drawing sits on the grid as it is
        for y, row in enumerate(GLYPHS[symbol]):
            for x, dot in enumerate(row):
                if dot in _PALETTE:
                    grid.set_at((4 + x, 4 + y), _PALETTE[dot])
    return pygame.transform.scale_by(grid, scale)


def symbol_image(symbol: str, side: int = SIDE, *, muted: bool = False) -> pygame.Surface:
    """A small symbol as cards draw it (shared: never draw onto it)."""
    return _small_symbol(symbol, side, muted)


@lru_cache(maxsize=4)
def _ring(side: int) -> pygame.Surface:
    """The gold ring of an effect that applies on this snap, just outside the symbol."""
    size = side + 4
    ring = pygame.Surface((size, size), pygame.SRCALPHA)
    center = (size - 1) / 2
    for y in range(size):
        for x in range(size):
            if size / 2 - 2.2 <= ((x - center) ** 2 + (y - center) ** 2) ** 0.5 <= size / 2:
                ring.set_at((x, y), YELLOW)
    return ring


def row_width(count: int, side: int) -> int:
    """How wide ``count`` symbols are side by side, ring room included."""
    return count * side + max(0, count - 1) + 2 if count else 0


def draw_variant_row(
    surface: pygame.Surface, variants: tuple[Variant, ...], topleft: tuple[int, int], *,
    side: int = SIDE, room: int | None = None, lit: bool = False,
) -> tuple[pygame.Rect, ...]:
    """The symbols in a row from ``topleft``, inside ``room`` pixels; returns each one's
    rect. ``lit`` shows them in full color (a hovered or selected card)."""
    if not variants:
        return ()
    step = side + 1
    if room is not None and len(variants) > 1:
        step = min(step, (room - side) // (len(variants) - 1))
    rects = tuple(pygame.Rect(topleft[0] + index * step, topleft[1], side, side)
                  for index in range(len(variants)))
    for variant, rect in zip(variants, rects):
        surface.blit(symbol_image(variant.symbol, side, muted=variant.live and not lit), rect)
    for variant, rect in zip(variants, rects):
        if variant.active:
            surface.blit(_ring(side), rect.move(-2, -2))
        if variant.count:
            font = plain_font(NARROW_HEIGHT)
            text = f"+{variant.count}"
            plate = pygame.Rect(0, 0, font.size(text)[0] + 6, COUNT_HEIGHT)
            plate.midbottom = (rect.centerx, rect.bottom + 2)
            plate.left = max(plate.left, topleft[0] - 2)
            pixel.rect(surface, INK, plate, border_radius=RADIUS_5)
            blit_text(surface, font, text, YELLOW, plate.inflate(4, 8),
                      center=(plate.centerx, plate.centery))
    return rects


__all__ = [
    "BIG_SIDE", "EFFECT_SYMBOLS", "NARROW_SIDE", "SIDE", "UPGRADE_NAMES", "UPGRADE_SYMBOLS", "UPGRADE_TEXT",
    "Variant", "big_symbol", "card_variants", "draw_variant_row", "row_width", "symbol_image",
]
