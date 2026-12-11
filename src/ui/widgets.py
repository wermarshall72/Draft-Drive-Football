from dataclasses import dataclass
from typing import Callable

import pygame

from src.ui.style import (
    RADIUS_8,
    RADIUS_10,
    STROKE_1,
    STROKE_2,
)
from src.ui.theme import Theme


@dataclass
class Button:
    label: str
    action: Callable[[], None]
    rect: pygame.Rect
    enabled: bool = True
    focused: bool = False
    variant: str = "quiet"
    pressed: bool = False
    # Optional smaller area that receives clicks (hover and focus still use ``rect``).
    click_rect: pygame.Rect | None = None

    @property
    def hit_rect(self) -> pygame.Rect:
        return self.click_rect if self.click_rect is not None else self.rect

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        theme: Theme,
        *,
        hovered: bool = False,
        pressed: bool = False,
    ) -> None:
        if self.variant == "primary" and self.enabled:
            fill = theme.primary_accent
            border = theme.primary_accent
            foreground = theme.primary_ink
        elif not self.enabled:
            fill = theme.panel
            border = theme.border_soft
            foreground = theme.muted
        elif self.focused or hovered:
            fill = theme.panel_high
            fill = _mix(fill, theme.primary_accent, 0.18)
            border = theme.secondary_accent if self.focused else theme.border
            foreground = theme.text
        else:
            fill = theme.panel
            border = theme.border_soft
            foreground = theme.text

        button_rect = self.rect.move(0, 2) if pressed and self.enabled else self.rect
        if self.focused and self.enabled:
            focus_rect = button_rect.inflate(6, 6)
            pygame.draw.rect(
                surface,
                theme.secondary_accent,
                focus_rect,
                width=STROKE_2,
                border_radius=RADIUS_10,
            )
        pygame.draw.rect(surface, fill, button_rect, border_radius=RADIUS_8)
        pygame.draw.rect(
            surface,
            border,
            button_rect,
            width=STROKE_2 if self.focused else STROKE_1,
            border_radius=RADIUS_8,
        )
        label = font.render(self.label, True, foreground)
        max_width = max(1, button_rect.width - 22)
        if label.get_width() > max_width:
            target_height = max(1, round(label.get_height() * max_width / label.get_width()))
            label = pygame.transform.smoothscale(label, (max_width, target_height))
        surface.blit(label, label.get_rect(center=button_rect.center))


def _mix(
    first: pygame.Color, second: pygame.Color, amount: float
) -> pygame.Color:
    return pygame.Color(
        round(first.r + (second.r - first.r) * amount),
        round(first.g + (second.g - first.g) * amount),
        round(first.b + (second.b - first.b) * amount),
    )


def draw_text(
    surface: pygame.Surface,
    text: str,
    position: tuple[int, int],
    font: pygame.font.Font,
    color: pygame.Color,
) -> None:
    surface.blit(font.render(text, True, color), position)


