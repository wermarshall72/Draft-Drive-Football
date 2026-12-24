"""Presenting at the logical size with the surface format macOS uses.

The macOS driver gives ``pygame.Surface(size)`` an alpha channel but no SRCALPHA
flag, and blended drawing leaves alpha 0 in it. The dummy driver has no such
channel, so these tests build that surface by hand.
"""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.ui.application import DesktopApplication
from src.ui.layout import LOGICAL_SIZE
from src.ui.main_menu_art import draw_menu_field
from src.ui.surfaces import opaque_surface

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


def test_the_menu_draws_its_field_into_a_macos_canvas(window, tmp_path) -> None:
    """The menu's backdrop is part of its canvas (no separate overlay), so it is
    presented like every screen, opaque on macOS's display format."""
    from src.profile import ProfileController

    controller = ProfileController(tmp_path / "team.json")
    controller.create_profile("Owls", "navy", "gold")
    desktop = DesktopApplication(controller, seed_factory=lambda: 1)
    canvas = pygame.Surface(LOGICAL_SIZE, 0, 32, MAC_MASKS)
    desktop.router.draw(canvas)
    DesktopApplication._present(canvas, window)
    field = pygame.Surface(LOGICAL_SIZE)
    draw_menu_field(field, desktop.theme.primary, desktop.theme.secondary, "O")
    for point in ((950, 480), (800, 600), (700, 200)):  # helmet, turf
        assert window.get_at(point)[:3] == field.get_at(point)[:3]


@pytest.mark.parametrize("size", [LOGICAL_SIZE, (2560, 1440), (1440, 900), (1600, 720)])
def test_presenting_leaves_nothing_of_the_last_frame(window, size) -> None:
    """Only the bars around the picture are cleared."""
    old = (255, 0, 255)
    target = pygame.Surface(size)
    target.fill(old)
    canvas = opaque_surface(LOGICAL_SIZE)
    canvas.fill((10, 20, 30))
    DesktopApplication._present(canvas, target)
    right, bottom = size[0] - 1, size[1] - 1
    for point in ((0, 0), (right, 0), (0, bottom), (right, bottom), (right // 2, bottom // 2)):
        assert target.get_at(point)[:3] != old


def test_the_run_canvas_has_no_alpha_channel() -> None:
    """With one (macOS's display format), see-through sprite pixels came out black."""
    canvas = opaque_surface((40, 40))
    assert canvas.get_masks()[3] == 0 and canvas.get_bitsize() == 32
    canvas.fill((10, 20, 30))
    canvas.blit(pygame.Surface((40, 40), pygame.SRCALPHA), (0, 0))
    assert canvas.get_at((5, 5))[:3] == (10, 20, 30)
