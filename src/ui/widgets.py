from dataclasses import dataclass
from typing import Callable

import pygame

from src.ui import pixel
from src.ui.coach_fonts import staff_font
from src.ui.style import DIM, INK, TEXT_13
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
        if self.focused and self.enabled:
            pixel.focus_ring(surface, self.rect)
        lit = self.enabled and (self.focused or hovered)
        main = self.variant == "primary" and self.enabled
        face = pixel.button_face(
            surface, self.rect, main=main, pressed=pressed and self.enabled,
            fill=None if main else theme.panel if not self.enabled
            else theme.border if lit else theme.panel_high,
        )
        foreground = INK if main else theme.text if self.enabled else DIM
        label = font.render(self.label, True, foreground)
        max_width = max(1, face.width - 12)
        if label.get_width() > max_width:
            label = staff_font(TEXT_13, semibold=True).render(self.label, True, foreground)
        surface.blit(label, label.get_rect(center=face.center))


def draw_text(
    surface: pygame.Surface,
    text: str,
    position: tuple[int, int],
    font: pygame.font.Font,
    color: pygame.Color,
) -> None:
    surface.blit(font.render(text, True, color), position)
