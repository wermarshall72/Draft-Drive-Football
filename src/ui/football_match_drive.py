"""A replay's PAUSE and SKIP buttons on the field, and the box that ends a rival drive.

Presentation only. The box announces how the rival's drive ended (never the
rival's defense call) over the drive chart, shows the score, and offers one
button that plays the held possession change.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from src.ui import pixel
from src.ui.style import (
    STROKE_1,
    TEXT_13,
    TEXT_16,
    TEXT_14,
    TEXT_66,
    MATCH_FOCUS,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_EDGE,
    MATCH_TEXT,
    TEXT_19,
    TEXT_30,
    RADIUS_12,
    BUTTON_TEXT,
)
from src.ui.football_match_replay import RivalDriveEnd
from src.ui.football_match_field import field_geometry
from src.ui.football_ui_kit import (
    fitted, fit_wrapped, blit_text, draw_button_label, match_font, narrow_shadow, plain_font,
)
from src.ui.widgets import Button
from src.ui.team_colors import team_colors

SKIP_DRIVE_LABEL = "SKIP TO END OF DRIVE"
SKIP_LABEL = "SKIP"
SKIP_VARIANT = "match-skip"
# The replay's own pause: named with its key, so it is never mistaken for PAUSE [ESC].
REPLAY_PAUSE_LABEL, REPLAY_PLAY_LABEL = "PAUSE [P]", "PLAY [P]"
REPLAY_PAUSE_VARIANT = "replay-pause"
PAUSED_LABEL = "PAUSED · PRESS P TO PLAY"
READING_LABEL = "PAUSED WHILE YOU READ"
BOX_BUTTON_VARIANT = "drive-box"
SKIP_FONT_SIZE = TEXT_13
BOX_SIZE = (560, 236)
BOX_ALPHA = 212  # about 83% opaque, so the drive chart shows through
BOX_BUTTON_SIZE = (200, 36)


def skip_button_rect(field_rect: pygame.Rect, label: str) -> pygame.Rect:
    """Bottom-right of the playing area, under the yard numbers and clear of the end zone."""
    geometry = field_geometry(field_rect)
    width = match_font(SKIP_FONT_SIZE).size(label)[0] + 24
    rect = pygame.Rect(0, 0, width, 22)
    rect.bottomright = (geometry.playing.right - 8, geometry.turf.bottom - 3)
    return rect


def pause_button_rect(field_rect: pygame.Rect, skip_label: str) -> pygame.Rect:
    """Left of SKIP, the same size whether it says PAUSE or PLAY."""
    skip = skip_button_rect(field_rect, skip_label)
    font = match_font(SKIP_FONT_SIZE)
    width = max(font.size(label)[0] for label in (REPLAY_PAUSE_LABEL, REPLAY_PLAY_LABEL)) + 40
    return pygame.Rect(skip.left - 8 - width, skip.top, width, skip.height)


def draw_replay_pause(
    surface: pygame.Surface, button: Button, *, focused: bool, hovered: bool, pressed: bool,
) -> None:
    """Two bars and PAUSE in gray, or the play arrow and PLAY in green."""
    if focused:
        pixel.focus_ring(surface, button.rect)
    face = pixel.button_face(surface, button.rect, button.job, lit=hovered, pressed=pressed)
    if button.label == REPLAY_PLAY_LABEL:
        for step in range(5):  # an arrow in the font's own dots
            pygame.draw.rect(surface, BUTTON_TEXT, (face.left + 10 + 2 * step, face.centery - 5 + step,
                                                    2, 10 - 2 * step))
    else:
        for x in (face.left + 10, face.left + 16):
            pygame.draw.rect(surface, BUTTON_TEXT, (x, face.centery - 5, 4, 10))
    font = match_font(SKIP_FONT_SIZE)
    middle = (face.left + 26 + (face.width - 34) // 2, face.centery)
    narrow_shadow(surface, font, button.label, center=middle)
    blit_text(surface, font, button.label, BUTTON_TEXT, face, center=middle)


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


SCORE_SIZE = TEXT_66  # the scoreboard's big pixel scores
NAME_SIZES = (TEXT_16, TEXT_14)  # the 5x7 font, then the narrow one on up to two lines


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
    """Draw the box over the middle of the field; returns its button's rect.

    A see-through panel in a gray frame: the headline, the detail, then
    each team's whole name in its own light color over its score in big pixel
    digits, and the one button."""
    rect = box_rect(field_rect)
    pixel.shadow(surface, rect)
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pixel.rect(panel, (*MATCH_PANEL[:3], BOX_ALPHA), panel.get_rect(), border_radius=RADIUS_12)
    surface.blit(panel, rect.topleft)
    pixel.rect(surface, MATCH_PANEL_EDGE, rect, pixel.DOT, border_radius=RADIUS_12)

    inner = rect.inflate(-40, 0)
    headline_font = _fitted_font(drive.headline, inner.width, (TEXT_30, TEXT_19))
    headline_font, headline = fitted(headline_font, drive.headline, inner.width)
    blit_text(surface, headline_font, headline, MATCH_FOCUS, rect,
              midtop=(rect.centerx, rect.top + 14))
    if drive.detail:
        detail_font = _fitted_font(drive.detail, inner.width, (TEXT_16, TEXT_13))
        blit_text(surface, *fitted(detail_font, drive.detail, inner.width),
                  MATCH_MUTED, rect, midtop=(rect.centerx, rect.top + 48))

    half = inner.width // 2
    score_font = plain_font(SCORE_SIZE)
    for index, side in enumerate((human, rival)):
        cell = pygame.Rect(inner.left + index * half, rect.top + 72, half, 110)
        name_font, lines = fit_wrapped(side.name.upper(), half - 16, NAME_SIZES, 2)
        step = name_font.get_height() - (1 if name_font.get_height() % 9 == 0 else 3)
        name_bottom = cell.top + 2 * step
        for row, line in enumerate(lines):
            blit_text(surface, name_font, line, team_colors(side.primary).light, cell,
                      midbottom=(cell.centerx, name_bottom - (len(lines) - 1 - row) * step))
        score = blit_text(surface, score_font, str(side.score), MATCH_TEXT, cell,
                          midtop=(cell.centerx, name_bottom + 4))
        pygame.draw.rect(surface, team_colors(side.primary).base,
                         (score.left, score.bottom + 2, score.width - pixel.DOT * 3, pixel.DOT * 2))
    pygame.draw.line(surface, MATCH_PANEL_EDGE, (rect.centerx, rect.top + 86),
                     (rect.centerx, rect.top + 170), STROKE_1)

    button = box_button_rect(field_rect)
    draw_box_button(surface, button, drive.button, focused=focused, hovered=hovered, pressed=pressed)
    return button


def draw_box_button(
    surface: pygame.Surface, rect: pygame.Rect, label: str, *, focused: bool, hovered: bool,
    pressed: bool,
) -> None:
    """The button that moves on, at the bottom of the box."""
    if focused:
        pixel.focus_ring(surface, rect)
    face = pixel.button_face(surface, rect, "go", lit=hovered, pressed=pressed)
    draw_button_label(surface, face, label, MATCH_TEXT, TEXT_16, container=rect)
