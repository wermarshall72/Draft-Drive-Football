"""A practice match card: everything it does, readable without pointing at it.

The band has the play; the picture its symbol, its player and power, and the scheme it is good and
bad against; then the green box in the play's range, the big play chance, stamina bars, and what can
go wrong. A special card has its own color, pattern, and written effect
(look A of docs/mockups/simpler/4-card-looks.png), and every card a thick rarity frame.
"""

from __future__ import annotations

import math
from functools import lru_cache

import pygame

from src.engine.football_enums import FootballCardFamily, FootballPosition
from src.engine.football_shop_models import FootballShopRarity
from src.engine.practice_rules import (
    EFFECTS, FULL_BARS, LEADS, OPPOSITES, CardReading, PlayNumbers, PracticeEffect, Rating, effect_line, play_rating,
    scheme_rating,
)
from src.ui import pixel, style
from src.ui.football_lead_scene import LeadLook, place_scene, stand_in
from src.ui.football_ui_kit import blit_text, mix, narrow_font, narrow_shadow, plain_font, rarity_color
from src.ui.play_symbols import card_symbol, dark_color, family_color
from src.ui.player_art import player_sprite
from src.ui.style import (
    GREEN, INK, MUTED, PANEL, RED_TEXT, STROKE_9, TEXT_17, TEXT_27, TEXT_56, WHITE, YELLOW,
)
from src.ui.surfaces import blit_shrunk, opaque_surface, shrink

E = PracticeEffect
SIZE = (200, 292)
EDGE = 7  # the rarity frame
BAND = 36
PICTURE = 86
FOOT = 48
EFFECT_COLORS = {
    E.GROWS: style.PRACTICE_GROWS, E.COPIES: style.PRACTICE_COPIES, E.REPEAT: style.PRACTICE_REPEAT,
    E.SWITCH: style.PRACTICE_SWITCH, E.RED_ZONE: style.PRACTICE_RED_ZONE, E.LAST_TWO: style.PRACTICE_LAST_TWO,
    E.WEAR_DOWN: style.PRACTICE_WEAR_DOWN, E.FRESH_LEGS: style.PRACTICE_FRESH_LEGS,
}
PLAYER_NAMES = {
    FootballPosition.O_LINE: "O-LINE", FootballPosition.RB: "RB",
    FootballPosition.QB: "QB", FootballPosition.WR: "WR",
}


@lru_cache(maxsize=32)
def pattern(effect: PracticeEffect, size: tuple[int, int]) -> pygame.Surface:
    """An effect's own background (cached, shared): no two effects share a shape."""
    color, (w, h) = EFFECT_COLORS[effect], size
    picture = opaque_surface(size)
    back = mix(INK, color, style.PRACTICE_PATTERN_SHADE)
    mark = mix(back, WHITE, style.PRACTICE_PATTERN_LIGHT)
    picture.fill(back)
    if effect is E.GROWS:  # leaves
        for row, y in enumerate(range(-10, h, 26)):
            for x in range(-14 * (row % 2), w, 28):
                pygame.draw.polygon(picture, mark, ((x, y + 18), (x + 10, y), (x + 20, y + 18)))
    elif effect is E.COPIES:  # a checkerboard
        for y in range(0, h, 20):
            for x in range(y % 40, w, 40):
                picture.fill(mark, (x, y, 20, 20))
    elif effect is E.REPEAT:  # rings
        for radius in range(16, w, 32):
            pygame.draw.circle(picture, mark, (w // 2, h // 2), radius, 9)
    elif effect is E.SWITCH:  # zigzags
        for x in range(-20, w + 20, 34):
            points = [(x + (12 if step % 2 else 0), step * 16 - 8) for step in range(h // 16 + 3)]
            pygame.draw.lines(picture, mark, False, points, STROKE_9)
    elif effect is E.RED_ZONE:  # the end zone's slanted stripes
        for x in range(-h, w, 32):
            pygame.draw.polygon(picture, mark, ((x, h), (x + 14, h), (x + 14 + h, 0), (x + h, 0)))
    elif effect is E.LAST_TWO:  # a clock's rays
        for turn in range(0, 360, 30):
            tips = [(w / 2 + 2 * w * math.cos(math.radians(a)), h / 2 + 2 * w * math.sin(math.radians(a)))
                    for a in (turn, turn + 14)]
            pygame.draw.polygon(picture, mark, [(w / 2, h / 2), *tips])
    elif effect is E.WEAR_DOWN:  # arrows pushing down
        for y in range(-60, h + 60, 28):
            pygame.draw.lines(picture, mark, False, ((-5, y), (w // 2, y + 34), (w + 5, y)), STROKE_9)
    else:  # dots
        for row, y in enumerate(range(8, h + 8, 20)):
            for x in range(8 + 12 * (row % 2), w + 8, 24):
                pygame.draw.circle(picture, mark, (x, y), 5)
    return picture


def draw_person(surface: pygame.Surface, look: LeadLook, area: pygame.Rect, *, defense: bool = False,
                tag: pygame.Rect | None = None) -> None:
    """A player standing in ``area``, clear of the symbol's corner and ``tag``."""
    plan = place_scene(look.asset_key, area.size, defense=defense,
                       tag=tag.move(-area.left, -area.top) if tag is not None else None)
    if plan.player is not None:
        picture = _person(look, plan.player.size)
        blit_shrunk(surface, picture, plan.player.move(area.topleft))


@lru_cache(maxsize=128)
def _person(look: LeadLook, size: tuple[int, int]) -> pygame.Surface:
    return shrink(player_sprite(look.asset_key, look.primary, look.secondary, look.skin, look.wear), size)


def draw_symbol(surface: pygame.Surface, family: FootballCardFamily, side: int, *, defense: bool = False,
                **anchor) -> pygame.Rect:
    symbol = card_symbol(family, defense, side)
    return blit_shrunk(surface, symbol, symbol.get_rect(**anchor))


def draw_bars(surface: pygame.Surface, half_bars: int, box: pygame.Rect) -> None:
    """Stamina: four bars, the last one half full when half a bar is back."""
    gap = 4
    wide = (box.width - gap * (FULL_BARS - 1)) // FULL_BARS
    for index in range(FULL_BARS):
        bar = pygame.Rect(box.left + index * (wide + gap), box.top, wide, box.height)
        surface.fill(style.PRACTICE_BAR_OFF, bar)
        filled = max(0, min(2, half_bars - 2 * index))
        surface.fill(GREEN, (bar.left, bar.top, bar.width * filled // 2, bar.height))


def moved_color(value: int, normal: int) -> pygame.Color:
    """Green above normal, red below: for the user's own power and schemes, never a card's range."""
    if value == normal:
        return WHITE
    return GREEN if value > normal else RED_TEXT


def draw_range(surface: pygame.Surface, play: PlayNumbers, low: int, high: int, area: pygame.Rect) -> None:
    """The play's whole range, which never changes, with the green box where it lands now."""
    ends = [(str(play.low), {"midleft": area.midleft}), (str(play.high), {"midright": area.midright})]
    for words, anchor in ends:
        blit_text(surface, narrow_font(), words, MUTED, area, **anchor)
    bar = range_bar(area)
    pixel.rect(surface, INK, bar.inflate(4, 4))
    surface.fill(style.PRACTICE_BAR_OFF, bar)
    surface.fill(GREEN, green_box(play, low, high, bar))


def range_bar(area: pygame.Rect) -> pygame.Rect:
    return pygame.Rect(area.left + 26, area.centery - 6, area.width - 52, 12)


def green_box(play: PlayNumbers, low: int, high: int, bar: pygame.Rect) -> pygame.Rect:
    """Each whole yard of the range is an equal slice of the bar."""
    count = play.high - play.low + 1
    left = bar.left + bar.width * (low - play.low) // count
    return pygame.Rect(left, bar.top, bar.left + bar.width * (high - play.low + 1) // count - left, bar.height)


def draw_yards(surface: pygame.Surface, low: int, high: int, color: pygame.Color, area: pygame.Rect) -> None:
    """"4 to 6 YARDS", the numbers big."""
    big, small = plain_font(TEXT_56), narrow_font()
    parts = [(big, str(low), color), (small, "to", WHITE), (big, str(high), color), (small, "YARDS", MUTED)]
    x = area.centerx - sum(font.size(text)[0] for font, text, _color in parts) // 2 - 6
    for font, text, shade in parts:
        x = blit_text(surface, font, text, shade, area, midleft=(x, area.centery)).right + 4


# -- matrices -----------------------------------------------------------------------------

RATING_COLORS = {Rating.GOOD: style.PRACTICE_GOOD, Rating.OK: style.PRACTICE_OK, Rating.BAD: style.PRACTICE_BAD}


def matrix_squares(family: FootballCardFamily, *, defense: bool) -> tuple[tuple[FootballCardFamily, Rating], ...]:
    """One play against the four schemes, or (``defense``) one scheme against the four plays."""
    rate = scheme_rating if defense else play_rating
    return tuple((other, rate(family, other)) for other in LEADS)


def draw_matrix(surface: pygame.Surface, family: FootballCardFamily, area: pygame.Rect, *, defense: bool) -> None:
    """The 2x2 matrix of one play or one scheme: what it meets, and GOOD, OK, or BAD."""
    gap = 4
    wide, high = (area.width - gap) // 2, (area.height - gap) // 2
    for index, (other, rating) in enumerate(matrix_squares(family, defense=defense)):
        square = pygame.Rect(area.left + index % 2 * (wide + gap), area.top + index // 2 * (high + gap), wide, high)
        surface.fill(RATING_COLORS[rating], square)
        symbol = draw_symbol(surface, other, 30 if wide < 140 else 34, defense=not defense, midleft=(square.left + 4, square.centery))
        room = pygame.Rect(symbol.right, square.top, square.right - symbol.right, square.height)
        blit_text(surface, plain_font(TEXT_17), rating.value, WHITE, room, center=(room.centerx, room.centery - 9))
        name = other.label.upper() + ("" if defense else " D")
        narrow_shadow(surface, narrow_font(), name, center=(room.centerx, room.centery + 11))
        blit_text(surface, narrow_font(), name, WHITE, room, center=(room.centerx, room.centery + 11))


def draw_badge(surface: pygame.Surface, family: FootballCardFamily, rating: Rating, **anchor) -> pygame.Rect:
    """A small colored square: the scheme this play is GOOD or BAD against."""
    badge = pygame.Rect(0, 0, 34, 32)
    for name, place in anchor.items():
        setattr(badge, name, place)
    pixel.rect(surface, INK, badge.inflate(4, 4), border_radius=style.RADIUS_8)
    pixel.rect(surface, RATING_COLORS[rating], badge, border_radius=style.RADIUS_8)
    draw_symbol(surface, family, 26, defense=True, center=badge.center)
    return badge


def draw_frame(surface: pygame.Surface, box: pygame.Rect, edge, *, selected: bool = False) -> None:
    """The thick rarity frame, with a yellow line around the chosen card."""
    pixel.rect(surface, INK, box.inflate(2 * EDGE + 8, 2 * EDGE + 8), border_radius=style.RADIUS_12)
    if selected:
        pixel.rect(surface, YELLOW, box.inflate(2 * EDGE + 8, 2 * EDGE + 8), 4, border_radius=style.RADIUS_12)
    pixel.rect(surface, edge, box.inflate(2 * EDGE, 2 * EDGE), border_radius=style.RADIUS_12)
    surface.fill(PANEL, box)


def draw_practice_card(surface: pygame.Surface, box: pygame.Rect, card: CardReading,
                       colors: tuple, *, selected: bool = False) -> None:
    """``card`` at ``box`` (``SIZE``), its player in ``colors``."""
    family, effect = card.card.family, card.card.effect
    rarity = EFFECTS[effect].rarity if effect is not None else FootballShopRarity.COMMON
    draw_frame(surface, box, rarity_color(rarity), selected=selected)
    band = pygame.Rect(box.left, box.top, box.width, BAND)
    surface.fill(family_color(family), band)
    blit_text(surface, plain_font(TEXT_17), family.label.upper(), WHITE, band, center=band.center)

    art = pygame.Rect(box.left, band.bottom, box.width, PICTURE)
    if effect is None:
        surface.fill(dark_color(family), art)
    else:
        surface.blit(pattern(effect, art.size), art)
    position, play = LEADS[family], card.play
    name = f"{PLAYER_NAMES[position]} {card.power}"
    tag = pygame.Rect((0, 0), narrow_font().size(name)).inflate(10, 2)
    tag.topright = art.topright
    draw_person(surface, stand_in(position, *colors), art, tag=tag)
    draw_symbol(surface, family, 40, topleft=(art.left + 4, art.top + 4))
    surface.fill(INK, tag)
    blit_text(surface, narrow_font(), name, moved_color(card.power, card.full_power), tag, center=tag.center)
    draw_badge(surface, OPPOSITES[family], Rating.GOOD, bottomleft=(art.left + 4, art.bottom - 4))
    draw_badge(surface, family, Rating.BAD, bottomright=(art.right - 4, art.bottom - 4))

    yards = pygame.Rect(box.left, art.bottom, box.width, 46)
    # One color always: the player reads the box's place, and no color says how the play is doing.
    draw_yards(surface, card.low, card.high, WHITE, yards)
    draw_range(surface, play, card.low, card.high, pygame.Rect(box.left + 6, yards.bottom - 4, box.width - 12, 18))
    left = pygame.Rect(box.left, yards.bottom + 16, 100, 42)
    right = left.move(100, 0)
    blit_text(surface, plain_font(TEXT_27), f"{card.big_play}%", YELLOW, left, center=(left.centerx, left.top + 14))
    blit_text(surface, narrow_font(), "BIG PLAY", MUTED, left, center=(left.centerx, left.top + 33))
    draw_bars(surface, card.half_bars, pygame.Rect(right.left + 10, right.top + 9, 80, 10))
    blit_text(surface, narrow_font(), "STAMINA", MUTED, right, center=(right.centerx, right.top + 33))

    risk = pygame.Rect(box.left, left.bottom, box.width, box.bottom - FOOT - left.bottom)
    words = [f"TURNOVER {card.turnover}%"]
    if card.miss:
        words.append(f"MISS {card.miss}%")
    for index, text in enumerate(words):
        center = risk.left + risk.width * (2 * index + 1) // (2 * len(words))
        blit_text(surface, narrow_font(), text, WHITE, risk, center=(center, risk.centery))

    if effect is not None:
        foot = pygame.Rect(box.left, box.bottom - FOOT, box.width, FOOT)
        surface.fill(EFFECT_COLORS[effect], foot)
        blit_text(surface, plain_font(TEXT_17), EFFECTS[effect].name, WHITE, foot, center=(foot.centerx, foot.top + 15))
        line = effect_line(card.card)
        narrow_shadow(surface, narrow_font(), line, center=(foot.centerx, foot.top + 35))
        blit_text(surface, narrow_font(), line, WHITE, foot, center=(foot.centerx, foot.top + 35))


def hover_lines(card: CardReading) -> tuple[str, ...]:
    """What the face leaves out: how much a big play, sack, or loss is worth, and the time."""
    low, high = card.play.big_yards
    least, most = card.play.loss_yards
    bad = "LOSS" if card.card.family.is_run else "SACK"
    return (f"BIG PLAY {card.big_play}%: {low} to {high} more yards",
            f"{bad} {card.loss}%: lose {least} to {most} yards",
            f"Uses {card.seconds} seconds")
