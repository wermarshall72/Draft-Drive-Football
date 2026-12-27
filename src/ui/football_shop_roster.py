"""The shop's right column: eight player tiles and five coach spots.

Each player tile shows the head (Transfer gear when signed), the position, the
coached power the Depth Chart's MODIFIED view shows (fresh, no energy loss), and the
gold "+1" of a Sponsor. A coach tile shows its picture, name, short line, and SELL.
A purchase that raises a tile's power flashes it green; a temporary power
upgrade (pending next match) flashes it gold. Clicking a tile, or Enter/Space on
a focused tile, opens the player popup (``football_player_popup``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pygame

from src.ui import pixel
from src.engine.football_coaches import OFFENSIVE_POSITIONS
from src.ui.style import (
    BUTTON_OFF_TEXT,
    BUTTON_TEXT,
    CYAN,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    ORANGE,
    RADIUS_6,
    SHOP_TILE_GAP,
    STROKE_2,
    TEXT_11,
    TEXT_16,
    YELLOW,
)
from src.ui.surfaces import blit_shrunk
from src.ui import frame_clock
from src.engine.football_enums import FootballPosition
from src.engine.football_shop_models import (
    FootballUpgradeDuration,
    MAX_OWNED_COACHES,
    SPONSOR_AP,
    FootballShopCard,
    FootballShopState,
    coach_sale_price,
)
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui.coach_upgrade_art import upgrade_picture
from src.ui.effect_tags import draw_effect, effect_layout
from src.ui.football_coach_upgrade_details import coach_card_line, coach_card_name
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.football_ui_kit import (
    blit_text,
    draw_focus_ring,
    draw_gold_disc,
    mix,
    PaintedButton,
    plain_font,
    rarity_color,
)
from src.ui.player_art import PLAIN_HELMET, Headwear, player_head
from src.ui.stat_text import format_power
from src.ui.upgrade_symbols import duration_symbol

# Geometry on the 1280x720 canvas (docs/mockups/balatro/shop-22k.png).
SQUAD_PANEL = pygame.Rect(860, 98, 400, 552)
PLAYERS_AREA = pygame.Rect(870, 130, 380, 199)
COACHES_TITLE_TOP = 338
COACHES_AREA = pygame.Rect(870, 361, 380, 280)
SPONSOR_BADGE = f"+{SPONSOR_AP}"
POWER_FLASH_MS = 800


def flash_strength(age: int) -> float | None:
    """How strong a flash ``age`` ms old still is: full for the first half of
    ``POWER_FLASH_MS``, then fading to 0; None once it is over. Asks for the next frame
    while it lasts."""
    if age >= POWER_FLASH_MS or age < 0:
        return None
    frame_clock.keep_drawing()  # the flash fades frame by frame
    half = POWER_FLASH_MS / 2
    return 1.0 if age <= half else 1.0 - (age - half) / half


def tile_powers(shop: FootballShopState) -> dict[FootballPosition, tuple[float, float]]:
    """(coached power now, coached power next match) for every position."""
    next_roster = shop.next_match_roster
    return {
        position: (shop.coached_player_stats(shop.roster, position)[0],
                   shop.coached_player_stats(next_roster, position)[0])
        for position in PLAYER_DRAFT_ORDER
    }


def tile_rects() -> list[pygame.Rect]:
    """The eight player tiles in draft order: offense down the left, defense the right."""
    width = (PLAYERS_AREA.width - SHOP_TILE_GAP - 1) // 2
    height = (PLAYERS_AREA.height - 3 * SHOP_TILE_GAP) // 4
    return [pygame.Rect(PLAYERS_AREA.left + (index // 4) * (width + SHOP_TILE_GAP + 1),
                        PLAYERS_AREA.top + (index % 4) * (height + SHOP_TILE_GAP), width, height)
            for index in range(8)]


def coach_rects() -> list[pygame.Rect]:
    """The five coach spots."""
    height = (COACHES_AREA.height - (MAX_OWNED_COACHES - 1) * SHOP_TILE_GAP) // MAX_OWNED_COACHES
    return [pygame.Rect(COACHES_AREA.left, COACHES_AREA.top + index * (height + SHOP_TILE_GAP),
                        COACHES_AREA.width, height) for index in range(MAX_OWNED_COACHES)]


def sell_rect(tile: pygame.Rect) -> pygame.Rect:
    """The SELL button on a coach's tile."""
    return pygame.Rect(tile.right - 62, tile.top + 4, 56, 24)


@dataclass(frozen=True)
class PowerFlash:
    started: int
    label: str  # "+1", or "+1 NEXT" for a pending temporary upgrade
    pending: bool


class PowerFlashTracker:
    """Remembers each tile's power and starts a flash when a purchase raises it."""

    def __init__(self, clock: Callable[[], int]) -> None:
        self.clock = clock
        self._powers: dict[FootballPosition, tuple[float, float]] | None = None
        self._visit: tuple[int, ...] | None = None
        self.flashes: dict[FootballPosition, PowerFlash] = {}

    def update(self, shop: FootballShopState) -> None:
        powers = tile_powers(shop)
        visit = (shop.game_number,)
        if self._powers is not None and self._visit == visit:
            now = self.clock()
            for position, (current, upcoming) in powers.items():
                old_current, old_upcoming = self._powers[position]
                gain = round(current - old_current, 4)
                pending_gain = round(upcoming - old_upcoming, 4)
                if gain > 0:
                    self.flashes[position] = PowerFlash(now, f"+{format_power(gain)}", False)
                elif pending_gain > 0:
                    self.flashes[position] = PowerFlash(now, f"+{format_power(pending_gain)} NEXT", True)
        self._powers, self._visit = powers, visit

    def flash(self, position: FootballPosition) -> tuple[PowerFlash, float] | None:
        """The tile's flash and how strong it still is (1 -> 0), or None."""
        flash = self.flashes.get(position)
        if flash is None:
            return None
        strength = flash_strength(self.clock() - flash.started)
        if strength is None:
            del self.flashes[position]
            return None
        return flash, strength


class PriceFlashTracker:
    """Remembers the Next Day price and starts a flash when it goes up within a visit."""

    def __init__(self, clock: Callable[[], int]) -> None:
        self.clock = clock
        self._seen: tuple[int, int] | None = None  # (week, price)
        self.started: int | None = None

    def update(self, shop: FootballShopState) -> None:
        seen = (shop.game_number, shop.next_day_price)
        if self._seen is not None and seen != self._seen:
            rose = seen[0] == self._seen[0] and seen[1] > self._seen[1]
            self.started = self.clock() if rose else None
        self._seen = seen

    def strength(self) -> float:
        """How strong the flash still is (1 -> 0); 0 when nothing flashes."""
        if self.started is None:
            return 0.0
        strength = flash_strength(self.clock() - self.started)
        if strength is None:
            self.started = None
            return 0.0
        return strength


@dataclass
class PositionTileButton(PaintedButton):
    """One focusable position tile; activating it opens the player popup."""

    position: FootballPosition | None = None
    inspect_key: tuple | None = None


def draw_position_tile(
    surface: pygame.Surface,
    rect: pygame.Rect,
    position: FootballPosition,
    power: float,
    appearance,
    *,
    wear: Headwear = PLAIN_HELMET,
    pending: bool = False,
    sponsor: bool = False,
    flash: tuple[PowerFlash, float] | None = None,
    highlighted: bool = False,
    focused: bool = False,
) -> None:
    """The player's head, the position in its side's color, and the coached power; the
    Sponsor badge and the temporary-upgrade hourglass at the top left."""
    if focused:
        draw_focus_ring(surface, rect)
    side = ORANGE if position in OFFENSIVE_POSITIONS else CYAN
    strength = flash[1] if flash is not None else 0.0
    tint = MATCH_GOLD if flash is not None and flash[0].pending else MATCH_GOOD
    fill = MATCH_PANEL_HIGH if highlighted else MATCH_PANEL
    inner = rect.inflate(-2 * pixel.DOT, -2 * pixel.DOT)
    pixel.bevel(surface, rect, mix(fill, tint, 0.3 * strength), MATCH_PANEL_EDGE, edge=pixel.DOT)
    head = player_head(appearance, rect.height - 4, wear)
    clip = surface.get_clip()
    surface.set_clip(inner.clip(clip))
    blit_shrunk(surface, head, head.get_rect(midleft=(rect.left + 5, rect.centery)))
    surface.set_clip(clip)
    if flash is not None:
        pixel.rect(surface, mix(fill, tint, strength), inner, STROKE_2)

    text = pygame.Rect(rect.left + rect.height, rect.top + 2, rect.width - rect.height - 8, rect.height - 4)
    blit_text(surface, plain_font(TEXT_16), POSITION_SHORT[position], side, text,
              topright=(text.right, rect.top + 6))
    color = mix(MATCH_TEXT, tint, strength) if flash is not None else MATCH_TEXT
    blit_text(surface, plain_font(TEXT_16), format_power(power), color, text,
              bottomright=(text.right, rect.bottom - 4))
    left = rect.left + 3
    if sponsor:
        badge = draw_gold_disc(surface, (left + 12, rect.top + 14), 10, SPONSOR_BADGE)
        left = badge.right + 2
    if flash is not None:
        chip_font = plain_font(TEXT_11)
        label = flash[0].label
        chip = pygame.Rect(0, 0, chip_font.size(label)[0] + 10, 18)
        chip.midleft = (rect.left + rect.height + 6, rect.centery)
        chip_layer = pygame.Surface(chip.size, pygame.SRCALPHA)
        pixel.rect(chip_layer, (*tint[:3], round(255 * strength)), chip_layer.get_rect(), border_radius=RADIUS_6)
        surface.blit(chip_layer, chip.topleft)
        if strength > 0.35:
            blit_text(surface, chip_font, label, MATCH_INK, chip, center=chip.center)
    elif pending:
        icon = duration_symbol(FootballUpgradeDuration.TEMPORARY, 16)
        blit_shrunk(surface, icon, icon.get_rect(midleft=(rect.left + rect.height + 8, rect.centery)))


SELL_ASK = "SURE?"  # the SELL button after its first click


@dataclass
class CoachTileButton(PaintedButton):
    """One owned coach: focusable as a whole, sold by its SELL button (or Enter)."""

    card_id: str | None = None
    inspect_key: tuple | None = None


def draw_coach_tile(surface: pygame.Surface, rect: pygame.Rect, card: FootballShopCard, *,
                    asking: bool, highlighted: bool, focused: bool, pressed: bool, enabled: bool = True) -> None:
    """An owned coach: picture, name, line, and SELL with the AP it pays back
    ("SURE?" after the first click)."""
    pixel.bevel(surface, rect, MATCH_PANEL_DEEP, YELLOW if highlighted else rarity_color(card.rarity),
                edge=pixel.DOT)
    art = upgrade_picture(card.card_id, rect.height - 6)
    surface.blit(art, (rect.left + 3, rect.top + 3))
    sell = sell_rect(rect)
    text = pygame.Rect(rect.left + 55, rect.top, sell.left - 6 - rect.left - 55, rect.height)
    font = plain_font(TEXT_11)
    blit_text(surface, font, coach_card_name(card), MATCH_TEXT, text, topleft=(text.left, rect.top + 1))
    draw_effect(surface, effect_layout(coach_card_line(card), font, rect.right - 6 - text.left,
                                       first_width=text.width), (text.left, rect.top + 17))
    if focused:
        pixel.focus_ring(surface, sell, 0)
    face = pixel.button_face(surface, sell, "danger" if asking else "back", enabled=enabled,
                             lit=highlighted and enabled, pressed=pressed and enabled)
    label = SELL_ASK if asking else f"SELL {coach_sale_price(card.cost)}"
    blit_text(surface, font, label, BUTTON_TEXT if enabled else BUTTON_OFF_TEXT, face, center=face.center)


def draw_open_spot(surface: pygame.Surface, rect: pygame.Rect) -> None:
    pixel.inset(surface, rect)
    blit_text(surface, plain_font(TEXT_11), "OPEN SPOT", MATCH_MUTED, rect, center=rect.center)
