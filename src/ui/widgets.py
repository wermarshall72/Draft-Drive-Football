from dataclasses import dataclass
from typing import Callable

import pygame

from src.ui import pixel
from src.ui.coach_fonts import staff_font
from src.ui.style import BUTTON_OFF_TEXT, BUTTON_TEXT, TEXT_13
from src.ui.theme import Theme


# Each button variant's job, which picks its color (style.BUTTON_ROLES). A button can
# name another with ``role``; a variant not listed is a quiet "back" button.
VARIANT_ROLES = {
    "primary": "go", "kit-primary": "go", "popup-primary": "go", "strip-primary": "go",
    "coach-select": "go", "popup-toss": "go", "draft-select": "go", "continue": "go",
    "kit": "open", "kit-small": "open", "kit-toggle-on": "open",
    "strip": "open", "strip-challenge": "open", "strip-back": "back",
    "popup-danger": "danger", "abandon": "danger",
}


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
    role: str | None = None  # a style.BUTTON_ROLES name, when not the variant's own

    @property
    def hit_rect(self) -> pygame.Rect:
        return self.click_rect if self.click_rect is not None else self.rect

    @property
    def job(self) -> str:
        """The role that colors this button."""
        return self.role or VARIANT_ROLES.get(self.variant, "back")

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
        face = pixel.button_face(surface, self.rect, self.job, enabled=self.enabled,
                                 lit=self.enabled and hovered, pressed=pressed and self.enabled)
        foreground = BUTTON_TEXT if self.enabled else BUTTON_OFF_TEXT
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
