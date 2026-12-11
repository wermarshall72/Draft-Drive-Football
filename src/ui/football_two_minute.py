"""The 2:00 WARNING popup (plan step 14).

When an action stops the clock at 2:00 in a regulation half, the match screen
pauses (mid-replay too) and shows this popup, styled like the shop's
rarity-unlock popup: a title, one subline ("2:00 LEFT IN THE 1ST HALF"), and a
single OK button. Enter, Esc, or a click outside closes it. It is derived from
the match events (``MatchPlayback.warnings``); nothing is saved.
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from src.ui.football_ui_kit import (
    blit_text,
    draw_popup_button,
    draw_veil,
    fit_wrapped,
    PaintedButton,
)
from src.ui.style import (
    MATCH_FOCUS,
    MATCH_INK,
    MATCH_PANEL_DEEP,
    MATCH_TEXT,
    RADIUS_16,
    STROKE_3,
    TEXT_16,
    TEXT_18,
    TEXT_20,
    TEXT_22,
    TEXT_26,
    TEXT_30,
    TEXT_34,
)

WARNING_TITLE = "2:00 WARNING"
OK_LABEL = "OK"
WARNING_OK_VARIANT = "popup-primary"
# The rarity-unlock popup's width, a little taller for the subline.
WARNING_POPUP_SIZE = (760, 206)


def draw_alert_frame(
    surface: pygame.Surface, size: tuple[int, int], title: str,
) -> tuple[pygame.Rect, pygame.Rect]:
    """The shared alert look (2:00 WARNING, COIN TOSS): veil, a centred panel of
    ``size`` with a gold border, and its gold title. Returns (panel, title box)."""
    color = MATCH_FOCUS
    draw_veil(surface)
    rect = pygame.Rect((0, 0), size)
    rect.center = (surface.get_width() // 2, surface.get_height() // 2)
    pygame.draw.rect(surface, MATCH_INK, rect.move(0, 6), border_radius=RADIUS_16)
    pygame.draw.rect(surface, MATCH_PANEL_DEEP, rect, border_radius=RADIUS_16)
    pygame.draw.rect(surface, color, rect, STROKE_3, border_radius=RADIUS_16)
    title_box = pygame.Rect(rect.left + 24, rect.top + 20, rect.width - 48, 44)
    draw_centered_line(surface, title_box, title, (TEXT_34, TEXT_30, TEXT_26, TEXT_22), color)
    return rect, title_box


def draw_centered_line(
    surface: pygame.Surface, box: pygame.Rect, text: str, sizes: tuple[int, ...],
    color: pygame.Color,
) -> None:
    """One line centred in ``box`` at the largest of ``sizes`` that fits."""
    font, lines = fit_wrapped(text, box.width, sizes, 1)
    rendered = font.render(lines[0], True, color)
    blit_text(surface, font, lines[0], color, box,
              topleft=(box.centerx - rendered.get_width() // 2,
                       box.centery - font.get_height() // 2))


def draw_warning_popup(
    surface: pygame.Surface, subline: str, ok: Callable[[], None],
) -> tuple[list[PaintedButton], pygame.Rect]:
    """Veil, panel with a gold border and title, the subline, and the OK button."""
    rect, title_box = draw_alert_frame(surface, WARNING_POPUP_SIZE, WARNING_TITLE)
    sub_box = pygame.Rect(rect.left + 24, title_box.bottom + 6, rect.width - 48, 28)
    draw_centered_line(surface, sub_box, subline, (TEXT_20, TEXT_18, TEXT_16), MATCH_TEXT)
    width, height = 170, 46
    button = PaintedButton(
        OK_LABEL, ok,
        pygame.Rect(rect.centerx - width // 2, rect.bottom - 22 - height, width, height),
        variant=WARNING_OK_VARIANT, painter=_paint_popup_button,
    )
    return [button], rect


def _paint_popup_button(surface: pygame.Surface, button: PaintedButton, hovered: bool,
                        pressed: bool) -> None:
    draw_popup_button(surface, button, focused=button.focused, hovered=hovered, pressed=pressed)
