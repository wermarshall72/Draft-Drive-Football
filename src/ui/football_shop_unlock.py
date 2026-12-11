"""The shop's rarity-unlock popup (plan step 10).

When the human opens the shop before week 3, 5, or 7, one popup names the
rarity that unlocks ("UNCOMMON CARDS UNLOCKED"), its title and border in that
rarity's color, with a single OK button. It is derived from the week; the shop
view remembers that it was closed for the visit, nothing is saved.
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from src.engine.football_shop_models import FootballShopRarity
from src.ui.football_ui_kit import (
    blit_text,
    draw_popup_button,
    draw_veil,
    fit_wrapped,
    PaintedButton,
    rarity_color,
    rarity_label,
)
from src.ui.style import (
    MATCH_INK,
    MATCH_PANEL_DEEP,
    RADIUS_16,
    STROKE_3,
    TEXT_22,
    TEXT_26,
    TEXT_30,
    TEXT_34,
)

OK_LABEL = "OK"
# As wide as the Transfer YES/NO confirm, shorter: a title and one button.
UNLOCK_POPUP_SIZE = (760, 168)


def unlock_title(rarity: FootballShopRarity) -> str:
    return f"{rarity_label(rarity)} CARDS UNLOCKED"


def unlock_popup_rect(surface_size: tuple[int, int]) -> pygame.Rect:
    rect = pygame.Rect((0, 0), UNLOCK_POPUP_SIZE)
    rect.center = (surface_size[0] // 2, surface_size[1] // 2)
    return rect


def draw_unlock_popup(
    surface: pygame.Surface, rarity: FootballShopRarity, ok: Callable[[], None],
) -> tuple[list[PaintedButton], pygame.Rect]:
    """Veil, panel with a rarity-colored border and title, and the OK button."""
    color = rarity_color(rarity)
    draw_veil(surface)
    rect = unlock_popup_rect(surface.get_size())
    pygame.draw.rect(surface, MATCH_INK, rect.move(0, 6), border_radius=RADIUS_16)
    pygame.draw.rect(surface, MATCH_PANEL_DEEP, rect, border_radius=RADIUS_16)
    pygame.draw.rect(surface, color, rect, STROKE_3, border_radius=RADIUS_16)
    title_box = pygame.Rect(rect.left + 24, rect.top + 22, rect.width - 48, 44)
    font, lines = fit_wrapped(unlock_title(rarity), title_box.width, (TEXT_34, TEXT_30, TEXT_26, TEXT_22), 1)
    text = font.render(lines[0], True, color)
    blit_text(surface, font, lines[0], color, title_box,
              topleft=(title_box.centerx - text.get_width() // 2,
                       title_box.centery - font.get_height() // 2))
    width, height = 170, 46
    button = PaintedButton(
        OK_LABEL, ok,
        pygame.Rect(rect.centerx - width // 2, rect.bottom - 22 - height, width, height),
        variant="popup-primary", painter=_paint_popup_button,
    )
    return [button], rect


def _paint_popup_button(surface: pygame.Surface, button: PaintedButton, hovered: bool,
                        pressed: bool) -> None:
    draw_popup_button(surface, button, focused=button.focused, hovered=hovered, pressed=pressed)
