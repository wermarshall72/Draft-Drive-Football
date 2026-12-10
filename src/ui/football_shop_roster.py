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

from src.engine.football_enums import FootballPosition
from src.engine.football_shop_models import FootballShopState
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.football_ui_kit import (
    MATCH_GOLD, MATCH_GOOD, MATCH_INK, MATCH_TEXT, PaintedButton, asset_icon, blit_text,
    draw_focus_ring, mix, plain_font,
)
from src.ui.player_art import player_head
from src.ui.stat_icons import stat_icon

# Geometry on the 1280x720 logical surface (shop content starts at x=20).
STRIP_TOP = 80
STRIP_HEIGHT = 76
STRIP_GAP_BELOW = 10
DEPTH_BUTTON_WIDTH = 112
TILE_GAP = 8
GROUP_GAP = 18  # between the offense and defense tiles
POWER_FLASH_MS = 800

# Translucent grey glass over the stadium backdrop.
TILE_GLASS = (150, 160, 174)
TILE_FILL_ALPHA = 44
TILE_GLOSS_ALPHA = 30
TILE_EDGE = (205, 214, 226)
TILE_LABEL = pygame.Color("#d4dce7")
TILE_CAPTION = pygame.Color("#97a6b8")


def format_power(value: float) -> str:
    """Coached power to one decimal ("66", "52.2"), as the tiles and Depth Chart show it."""
    return f"{round(value + 0.0, 1):g}"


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
    left = depth.right + 12
    width = (content.right - left - GROUP_GAP - TILE_GAP * 6) // 8
    tiles: list[pygame.Rect] = []
    x = left
    for index in range(8):
        if index == 4:
            x += GROUP_GAP - TILE_GAP
        tiles.append(pygame.Rect(x, STRIP_TOP, width, STRIP_HEIGHT))
        x += width + TILE_GAP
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
        age = self.clock() - flash.started
        if age >= POWER_FLASH_MS or age < 0:
            del self.flashes[position]
            return None
        # Full strength for the first half, then fade out.
        half = POWER_FLASH_MS / 2
        return flash, 1.0 if age <= half else 1.0 - (age - half) / half


@dataclass
class PositionTileButton(PaintedButton):
    """One focusable position tile; activating it opens the player popup."""

    position: FootballPosition | None = None
    inspect_key: tuple | None = None


def _spaced(surface: pygame.Surface, font: pygame.font.Font, text: str, color, topleft: tuple[int, int],
            spacing: float, container: pygame.Rect) -> pygame.Rect:
    """Letter-spaced small caps (each letter is still a text-audited blit)."""
    x, y = topleft
    start = x
    for char in text:
        rect = blit_text(surface, font, char, color, container, topleft=(round(x), y))
        x += rect.width + spacing
    return pygame.Rect(start, y, round(x - spacing - start), font.get_height())


def spaced_width(font: pygame.font.Font, text: str, spacing: float) -> int:
    return round(sum(font.size(char)[0] for char in text) + spacing * max(0, len(text) - 1))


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
    radius = 10
    if focused:
        draw_focus_ring(surface, rect, radius)
    glass = pygame.Surface(rect.size, pygame.SRCALPHA)
    local = glass.get_rect()
    fill_alpha = TILE_FILL_ALPHA + (18 if highlighted else 0)
    pygame.draw.rect(glass, (*TILE_GLASS, fill_alpha), local, border_radius=radius)
    # A soft gloss on the top half.
    gloss = pygame.Surface(rect.size, pygame.SRCALPHA)
    for y in range(local.height // 2):
        alpha = round(TILE_GLOSS_ALPHA * (1 - y / (local.height / 2)))
        pygame.draw.line(gloss, (255, 255, 255, alpha), (0, y), (local.width, y))
    mask = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), local, border_radius=radius)
    gloss.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    glass.blit(gloss, (0, 0))
    strength = flash[1] if flash is not None else 0.0
    tint = MATCH_GOLD if flash is not None and flash[0].pending else MATCH_GOOD
    if flash is not None:
        overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(overlay, (*tint[:3], round(70 * strength)), local, border_radius=radius)
        glass.blit(overlay, (0, 0))
    # The head sits on the tile's bottom edge, clipped by its rounded corners.
    head_width = min(56, rect.height - 16)
    head = player_head(appearance, head_width, transfer)
    spot = pygame.Surface((head_width, head_width), pygame.SRCALPHA)
    pygame.draw.ellipse(spot, (0, 0, 0, 52), spot.get_rect().inflate(-6, -10))
    glass.blit(spot, spot.get_rect(midbottom=(6 + head_width // 2, local.bottom + 2)))
    head_layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    head_layer.blit(head, head.get_rect(midbottom=(6 + head_width // 2, local.bottom + 1)))
    head_layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    glass.blit(head_layer, (0, 0))
    edge_alpha = 150 if highlighted else 84
    edge = (*mix(pygame.Color(*TILE_EDGE), tint, strength)[:3], max(edge_alpha, round(255 * strength)))
    pygame.draw.rect(glass, edge, local, 2 if flash is not None else 1, border_radius=radius)
    surface.blit(glass, rect.topleft)

    # Position, power, and caption right-aligned beside the head.
    text = pygame.Rect(rect.left + 6 + head_width, rect.top + 7, rect.width - 6 - head_width - 9,
                       rect.height - 14)
    label_font = plain_font(12)
    code = POSITION_SHORT[position]
    _spaced(surface, label_font, code, TILE_LABEL,
            (text.right - spaced_width(label_font, code, 1.5), text.top), 1.5, text)
    number_font = plain_font(28)
    color = mix(MATCH_TEXT, tint, strength) if flash is not None else MATCH_TEXT
    number = blit_text(surface, number_font, format_power(power), color, text,
                       midright=(text.right + 1, text.centery + 1))
    caption_font = plain_font(9)
    caption_top = min(number.bottom - 4, text.bottom - caption_font.get_height())
    caption_left = text.right - spaced_width(caption_font, "POWER", 1.2)
    _spaced(surface, caption_font, "POWER", TILE_CAPTION, (caption_left, caption_top), 1.2, text)
    # The power icon on the caption's line, so the number reads as the player's power.
    icon = stat_icon("power", 12)
    surface.blit(icon, icon.get_rect(midright=(caption_left - 3, caption_top + caption_font.get_height() // 2)))
    if flash is not None:
        chip_font = plain_font(11)
        label = flash[0].label
        chip = pygame.Rect(0, 0, chip_font.size(label)[0] + 10, 16)
        chip.topleft = (rect.left + 5, rect.top + 5)
        chip_layer = pygame.Surface(chip.size, pygame.SRCALPHA)
        pygame.draw.rect(chip_layer, (*tint[:3], round(255 * strength)), chip_layer.get_rect(), border_radius=6)
        surface.blit(chip_layer, chip.topleft)
        if strength > 0.35:
            blit_text(surface, chip_font, label, MATCH_INK, chip, center=chip.center)
    elif pending:
        icon = asset_icon("upgrade_temporary.png", 14)
        surface.blit(icon, icon.get_rect(topleft=(rect.left + 7, rect.top + 7)))


def draw_depth_chart_button(surface: pygame.Surface, rect: pygame.Rect, *, highlighted: bool,
                            focused: bool, pressed: bool) -> None:
    """The tall DEPTH CHART button: a small 4x2 roster glyph over a two-line label,
    in the same grey glass as the tiles."""
    radius = 10
    if focused:
        draw_focus_ring(surface, rect, radius)
    draw = rect.move(0, 2) if pressed else rect
    glass = pygame.Surface(draw.size, pygame.SRCALPHA)
    local = glass.get_rect()
    pygame.draw.rect(glass, (*TILE_GLASS, TILE_FILL_ALPHA + (26 if highlighted else 10)), local,
                     border_radius=radius)
    pygame.draw.rect(glass, (*TILE_EDGE, 170 if highlighted else 100), local, 1, border_radius=radius)
    surface.blit(glass, draw.topleft)
    font = plain_font(13)
    lines = ("DEPTH", "CHART")
    cell_w, cell_h, gap = 8, 6, 3
    glyph_h = cell_h * 2 + 3
    block = glyph_h + 7 + len(lines) * font.get_height()
    y = draw.centery - block // 2
    x0 = draw.centerx - (4 * cell_w + 3 * gap) // 2
    for row in range(2):
        for col in range(4):
            pygame.draw.rect(surface, MATCH_TEXT if row == 0 else TILE_CAPTION,
                             (x0 + col * (cell_w + gap), y + row * (cell_h + 3), cell_w, cell_h), border_radius=2)
    y += glyph_h + 7
    for line in lines:
        width = spaced_width(font, line, 1.5)
        _spaced(surface, font, line, MATCH_TEXT, (draw.centerx - width // 2, y), 1.5, draw)
        y += font.get_height()
