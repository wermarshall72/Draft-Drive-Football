"""The shop's roster strip: a tall DEPTH CHART button and eight position tiles.

Each tile shows the player's head (Transfer gear when signed), the position, and
the coached power the Depth Chart's MODIFIED view shows (fresh, no energy loss).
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
    CYAN,
    ORANGE,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_HIGH,
    ROSTER_GROUP_GAP,
    ROSTER_TILE_GAP,
    RADIUS_2,
    RADIUS_6,
    TEXT_9,
    TEXT_11,
    TEXT_16,
    TEXT_22,
    ROSTER_TILE_CAPTION,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_INK,
    MATCH_TEXT,
    RADIUS_10,
    STROKE_2,
)
from src.ui import frame_clock
from src.engine.football_enums import FootballPosition
from src.engine.football_shop_models import FootballShopState
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.football_ui_kit import (
    asset_icon,
    blit_text,
    draw_focus_ring,
    mix,
    PaintedButton,
    plain_font,
)
from src.ui.player_art import player_head
from src.ui.stat_icons import stat_icon
from src.ui.stat_text import format_power

# Geometry on the 1280x720 logical surface (shop content starts at x=20).
STRIP_TOP = 84
STRIP_HEIGHT = 68
DEPTH_BUTTON_WIDTH = 108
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


def strip_rects(content: pygame.Rect) -> tuple[pygame.Rect, list[pygame.Rect]]:
    """The DEPTH CHART button and the eight tiles (offense, gap, defense)."""
    depth = pygame.Rect(content.left, STRIP_TOP, DEPTH_BUTTON_WIDTH, STRIP_HEIGHT)
    left = depth.right + 8
    width = (content.right - left - ROSTER_GROUP_GAP - ROSTER_TILE_GAP * 6) // 8
    tiles: list[pygame.Rect] = []
    x = left
    for index in range(8):
        if index == 4:
            x += ROSTER_GROUP_GAP - ROSTER_TILE_GAP
        tiles.append(pygame.Rect(x, STRIP_TOP, width, STRIP_HEIGHT))
        x += width + ROSTER_TILE_GAP
    return depth, tiles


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
    transfer: bool = False,
    pending: bool = False,
    flash: tuple[PowerFlash, float] | None = None,
    highlighted: bool = False,
    focused: bool = False,
) -> None:
    if focused:
        draw_focus_ring(surface, rect)
    side = ORANGE if position in OFFENSIVE_POSITIONS else CYAN
    strength = flash[1] if flash is not None else 0.0
    tint = MATCH_GOLD if flash is not None and flash[0].pending else MATCH_GOOD
    fill = MATCH_PANEL_HIGH if highlighted else MATCH_PANEL_DEEP
    pixel.rect(surface, MATCH_INK, rect, border_radius=RADIUS_10)
    inner = rect.inflate(-4, -4)
    pixel.rect(surface, mix(fill, tint, 0.3 * strength), inner)
    pixel.rect(surface, MATCH_PANEL_EDGE if highlighted else MATCH_PANEL_HIGH,
               (inner.left, inner.top, inner.width, 2))
    # The head sits on the side's rail: orange for offense, cyan for defense.
    head_width = min(56, rect.height - 16)
    head = player_head(appearance, head_width, transfer)
    surface.set_clip(inner.clip(surface.get_clip()))
    surface.blit(head, head.get_rect(midbottom=(rect.left + 6 + head_width // 2, inner.bottom - 4)))
    surface.set_clip(None)
    pixel.rect(surface, side, (inner.left, inner.bottom - 4, inner.width, 4))
    if flash is not None:
        pixel.rect(surface, mix(fill, tint, strength), inner, STROKE_2)

    # Position, power, and caption right-aligned beside the head.
    text = pygame.Rect(rect.left + 6 + head_width, rect.top + 6, rect.width - 6 - head_width - 8,
                       rect.height - 14)
    blit_text(surface, plain_font(TEXT_16), POSITION_SHORT[position], side, text, topright=text.topright)
    color = mix(MATCH_TEXT, tint, strength) if flash is not None else MATCH_TEXT
    number = blit_text(surface, plain_font(TEXT_22), format_power(power), color, text,
                       midright=(text.right, text.centery))
    caption = blit_text(surface, plain_font(TEXT_9), "POWER", ROSTER_TILE_CAPTION, text,
                        topright=(text.right, number.bottom + 2))
    # The power icon on the caption's line, so the number reads as the player's power.
    icon = stat_icon("power", 12)
    surface.blit(icon, icon.get_rect(midright=(caption.left - 2, caption.centery)))
    if flash is not None:
        chip_font = plain_font(TEXT_11)
        label = flash[0].label
        chip = pygame.Rect(0, 0, chip_font.size(label)[0] + 10, 18)
        chip.topleft = (rect.left + 5, rect.top + 5)
        chip_layer = pygame.Surface(chip.size, pygame.SRCALPHA)
        pixel.rect(chip_layer, (*tint[:3], round(255 * strength)), chip_layer.get_rect(), border_radius=RADIUS_6)
        surface.blit(chip_layer, chip.topleft)
        if strength > 0.35:
            blit_text(surface, chip_font, label, MATCH_INK, chip, center=chip.center)
    elif pending:
        icon = asset_icon("upgrade_temporary.png", 14)
        surface.blit(icon, icon.get_rect(topleft=(rect.left + 7, rect.top + 7)))


def draw_depth_chart_button(surface: pygame.Surface, rect: pygame.Rect, *, highlighted: bool,
                            focused: bool, pressed: bool) -> None:
    """The tall DEPTH CHART button: a small 4x2 roster glyph over a two-line label."""
    if focused:
        draw_focus_ring(surface, rect)
    draw = pixel.button_face(
        surface, rect, pressed=pressed, fill=MATCH_PANEL_EDGE if highlighted else MATCH_PANEL_HIGH,
    )
    font = plain_font(TEXT_16)
    lines = ("DEPTH", "CHART")
    cell_w, cell_h, gap = 8, 6, 3
    glyph_h = cell_h * 2 + 3
    block = glyph_h + 7 + len(lines) * font.get_height()
    y = draw.centery - block // 2
    x0 = draw.centerx - (4 * cell_w + 3 * gap) // 2
    for row in range(2):
        for col in range(4):
            pixel.rect(surface, MATCH_TEXT if row == 0 else ROSTER_TILE_CAPTION,
                             (x0 + col * (cell_w + gap), y + row * (cell_h + 3), cell_w, cell_h), border_radius=RADIUS_2)
    y += glyph_h + 7
    for line in lines:
        blit_text(surface, font, line, MATCH_TEXT, draw, midtop=(draw.centerx, y))
        y += font.get_height()
