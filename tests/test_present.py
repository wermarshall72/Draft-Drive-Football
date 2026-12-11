"""Presenting at the logical size with the surface format macOS uses.

The macOS driver gives ``pygame.Surface(size)`` an alpha channel but no SRCALPHA
flag, and blended drawing leaves alpha 0 in it. The dummy driver has no such
channel, so these tests build that surface by hand.
"""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.ui.application import DesktopApplication, opaque_surface
from src.ui.layout import LOGICAL_SIZE
from src.ui.main_menu_art import draw_menu_stadium
from src.ui.theme import Theme

MAC_MASKS = (0xFF0000, 0xFF00, 0xFF, 0xFF000000)
DRAWN = pygame.Rect(400, 300, 200, 80)


@pytest.fixture
def window(monkeypatch) -> pygame.Surface:
    pygame.init()
    monkeypatch.setattr(pygame.display, "flip", lambda: None)
    return pygame.Surface(LOGICAL_SIZE)


def test_a_macos_canvas_is_presented_opaque(window) -> None:
    canvas = pygame.Surface(LOGICAL_SIZE, 0, 32, MAC_MASKS)
    assert not canvas.get_flags() & pygame.SRCALPHA
    canvas.fill((10, 20, 30, 255))
    canvas.fill((200, 150, 100, 0), DRAWN)
    DesktopApplication._present(canvas, window)
    assert window.get_at(DRAWN.center)[:3] == (200, 150, 100)
    assert window.get_at((5, 5))[:3] == (10, 20, 30)
    # Presenting never changes the canvas itself (idle frames keep it).
    assert canvas.get_at(DRAWN.center) == (200, 150, 100, 0)


def test_a_transparent_menu_overlay_shows_the_stadium_behind_it(window) -> None:
    theme = Theme.from_profile(None)
    overlay = pygame.Surface(LOGICAL_SIZE, pygame.SRCALPHA)
    overlay.fill((200, 150, 100, 255), DRAWN)
    DesktopApplication._present(
        pygame.Surface(LOGICAL_SIZE), window, menu_overlay=overlay, theme=theme,
    )
    stadium = pygame.Surface(LOGICAL_SIZE)
    draw_menu_stadium(stadium, theme.primary, theme.secondary)
    stadium.fill((200, 150, 100), DRAWN)
    assert pygame.image.tobytes(window, "RGB") == pygame.image.tobytes(stadium, "RGB")


def test_the_run_canvas_has_no_alpha_channel() -> None:
    """With one (macOS's display format), see-through sprite pixels came out black."""
    canvas = opaque_surface((40, 40))
    assert canvas.get_masks()[3] == 0 and canvas.get_bitsize() == 32
    canvas.fill((10, 20, 30))
    canvas.blit(pygame.Surface((40, 40), pygame.SRCALPHA), (0, 0))
    assert canvas.get_at((5, 5))[:3] == (10, 20, 30)
