"""The end of a rival drive: the field's SKIP button and the drive result box.

Presentation only. The box announces how the rival's drive ended (never the
rival's defense call) over the drive chart, shows the score, and offers one
button that plays the held possession change.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from src.ui import pixel
from src.ui.style import (
    RED_DK,
    STROKE_4,
    STROKE_1,
    STROKE_2,
    TEXT_13,
    TEXT_16,
    TEXT_42,
    MATCH_FOCUS,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    TEXT_19,
    TEXT_22,
    TEXT_26,
    TEXT_30,
)
from src.ui.football_match_replay import RivalDriveEnd
from src.ui.football_match_field import field_geometry
from src.ui.football_ui_kit import fitted, blit_text, draw_button_label, match_font, plain_font, team_accent

SKIP_DRIVE_LABEL = "SKIP TO END OF DRIVE"
SKIP_LABEL = "SKIP"
SKIP_VARIANT = "match-skip"
BOX_BUTTON_VARIANT = "drive-box"
SKIP_FONT_SIZE = TEXT_13
BOX_SIZE = (540, 206)
BOX_ALPHA = 212  # about 83% opaque, so the drive chart shows through
BOX_BUTTON_SIZE = (200, 36)


def skip_button_rect(field_rect: pygame.Rect, label: str) -> pygame.Rect:
    """Bottom-right of the playing area, under the yard numbers and clear of the end zone."""
    geometry = field_geometry(field_rect)
    width = match_font(SKIP_FONT_SIZE).size(label)[0] + 24
    rect = pygame.Rect(0, 0, width, 22)
    rect.bottomright = (geometry.playing.right - 8, geometry.turf.bottom - 3)
    return rect


@dataclass(frozen=True)
class ScoreSide:
    name: str
    score: int
    primary: pygame.Color
    secondary: pygame.Color


def box_rect(field_rect: pygame.Rect) -> pygame.Rect:
    rect = pygame.Rect((0, 0), BOX_SIZE)
    rect.center = field_rect.center
    return rect


def box_button_rect(field_rect: pygame.Rect) -> pygame.Rect:
    box = box_rect(field_rect)
    rect = pygame.Rect((0, 0), BOX_BUTTON_SIZE)
    rect.midbottom = (box.centerx, box.bottom - 14)
    return rect


def _fitted_font(text: str, width: int, sizes: tuple[int, ...]) -> pygame.font.Font:
    for size in sizes:
        font = plain_font(size)
        if font.size(text)[0] <= width:
            return font
    return plain_font(sizes[-1])


def _outlined_number(
    surface: pygame.Surface, text: str, center: tuple[int, int], fill: pygame.Color,
    outline: pygame.Color,
) -> pygame.Rect:
    """A large score filled with the team's primary and outlined in its secondary."""
    font = plain_font(TEXT_42)
    edge = font.render(text, True, outline)
    body = font.render(text, True, fill)
    rect = body.get_rect(center=center)
    for dx in (-2, 0, 2):
        for dy in (-2, 0, 2):
            if dx or dy:
                surface.blit(edge, rect.move(dx, dy))
    surface.blit(body, rect)
    return rect.inflate(4, 4)


def score_colors(primary: pygame.Color, secondary: pygame.Color) -> tuple[pygame.Color, pygame.Color]:
    """Fill and outline kept visible on navy; a fill matching its outline gets ink edges."""
    fill = team_accent(primary)
    outline = team_accent(secondary)
    if _distance(fill, outline) < 60:
        outline = MATCH_INK if sum(fill[:3]) > 380 else MATCH_TEXT
    return fill, outline


def _distance(first: pygame.Color, second: pygame.Color) -> float:
    return sum((a - b) ** 2 for a, b in zip(first[:3], second[:3])) ** 0.5


def draw_drive_box(
    surface: pygame.Surface,
    field_rect: pygame.Rect,
    drive: RivalDriveEnd,
    human: ScoreSide,
    rival: ScoreSide,
    *,
    focused: bool,
    hovered: bool,
    pressed: bool,
) -> pygame.Rect:
    """Draw the box over the middle of the field; returns its button's rect."""
    rect = box_rect(field_rect)
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    panel.fill((*MATCH_PANEL[:3], BOX_ALPHA))
    surface.blit(panel, rect.topleft)
    pixel.rect(surface, MATCH_INK, rect, STROKE_2)
    pixel.rect(surface, RED_DK, rect.inflate(-4, -4), STROKE_4)

    inner = rect.inflate(-40, 0)
    headline_font = _fitted_font(drive.headline, inner.width, (TEXT_30, TEXT_26, TEXT_22, TEXT_19))
    headline_font, headline = fitted(headline_font, drive.headline, inner.width)
    blit_text(surface, headline_font, headline, MATCH_TEXT, rect,
              midtop=(rect.centerx, rect.top + 14))
    if drive.detail:
        detail_font = match_font(TEXT_13)
        blit_text(surface, *fitted(detail_font, drive.detail, inner.width),
                  MATCH_MUTED, rect, midtop=(rect.centerx, rect.top + 50))

    name_font = match_font(TEXT_13)
    half = inner.width // 2
    for index, side in enumerate((human, rival)):
        cell = pygame.Rect(inner.left + index * half, rect.top + 72, half, 74)
        blit_text(surface, *fitted(name_font, side.name.upper(), half - 16),
                  MATCH_TEXT, cell, midtop=(cell.centerx, cell.top))
        fill, outline = score_colors(side.primary, side.secondary)
        _outlined_number(surface, str(side.score), (cell.centerx, cell.top + 46), fill, outline)
    pygame.draw.line(surface, MATCH_PANEL_EDGE, (rect.centerx, rect.top + 86),
                     (rect.centerx, rect.top + 136), STROKE_1)

    button = box_button_rect(field_rect)
    draw_box_button(surface, button, drive.button, focused=focused, hovered=hovered, pressed=pressed)
    return button


def draw_box_button(
    surface: pygame.Surface, rect: pygame.Rect, label: str, *, focused: bool, hovered: bool,
    pressed: bool,
) -> None:
    """The neutral button at the bottom of the box."""
    if focused:
        pixel.focus_ring(surface, rect)
    lit = focused or hovered
    face = pixel.button_face(surface, rect, pressed=pressed, fill=MATCH_PANEL_EDGE if lit else MATCH_PANEL_HIGH,
                             top=MATCH_FOCUS if lit else None)
    draw_button_label(surface, face, label, MATCH_TEXT, TEXT_16, container=rect)
