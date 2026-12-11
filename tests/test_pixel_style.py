"""The retro kit: the pixel fonts, the team's shades, readable colors, crisp scaling."""

import ast
import os
import unicodedata
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.profile import COLOR_CHOICES
from src.ui import pixel, style
from src.ui.application import _scaled
from src.ui.football_ui_kit import plain_font
from src.ui.layout import LOGICAL_SIZE
from src.ui.pixel_font import (
    CELL_HEIGHT, MISSING, NARROW_HEIGHT, NarrowFont, PixelFont, glyph_rows, kit_font, luminance,
)
from src.ui.team_colors import FRAME_LUMINANCE, team_colors

SRC = Path(__file__).resolve().parents[1] / "src"
WHITE = pygame.Color("white")


@pytest.fixture(autouse=True)
def _pygame():
    pygame.init()


def _contrast(first, second) -> float:
    lighter, darker = sorted((luminance(pygame.Color(first)), luminance(pygame.Color(second))),
                             reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


# -- the fonts ---------------------------------------------------------------------

def _drawn_characters() -> set[str]:
    """Every character in the source's string literals, docstrings aside."""
    found: set[str] = set()
    for path in SRC.rglob("*.py"):
        tree = ast.parse(path.read_text())
        docs = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                found.update(c for c in node.value if c.isprintable() and unicodedata.category(c) != "Mn")
    return found


@pytest.mark.slow
def test_both_fonts_draw_every_character_the_game_uses() -> None:
    narrow = NarrowFont(1)
    for character in sorted(_drawn_characters() - {"﻿", "￿"}):
        assert glyph_rows(character) != MISSING, character
        assert narrow.size(character)[0] > 0, character


@pytest.mark.parametrize("text", ["José Núñez", "Ångström", "日本", "😀", ""])
def test_typed_names_never_break_the_fonts(text) -> None:
    for font in (PixelFont(2), NarrowFont(1)):
        assert font.render(text, True, WHITE).get_size() == font.size(text)


@pytest.mark.parametrize("scale", [1, 2, 3, 4, 8])
def test_pixel_font_dots_are_whole_squares_and_the_shadow_is_measured(scale) -> None:
    font = PixelFont(scale)
    image = font.render("WIN 42%", True, WHITE)
    assert image.get_size() == font.size("WIN 42%")
    assert image.get_height() == font.get_height() == CELL_HEIGHT * scale
    colors = set()
    for x in range(0, image.get_width(), scale):
        for y in range(0, image.get_height(), scale):
            block = {tuple(image.get_at((x + dx, y + dy)))
                     for dx in range(scale) for dy in range(scale)
                     if x + dx < image.get_width()}
            assert len(block) == 1  # one color per dot: no smoothing, no half dots
            colors |= block
    assert tuple(WHITE) in colors and (*style.INK[:3], 255) in colors


def test_narrow_font_is_never_smoothed() -> None:
    image = NarrowFont(1).render("Every such play", True, WHITE)
    alphas = {image.get_at((x, y)).a for x in range(image.get_width()) for y in range(image.get_height())}
    assert alphas == {0, 255}


def test_every_text_size_is_a_crisp_one() -> None:
    sizes = {name: value for name, value in vars(style).items()
             if name.startswith("TEXT_") and isinstance(value, int)}
    assert sizes
    for name, size in sizes.items():
        assert size % NARROW_HEIGHT == 0 or size % CELL_HEIGHT == 0, name
        assert kit_font(size).get_height() == size, name
        assert plain_font(size).get_height() == size, name


# -- colors ------------------------------------------------------------------------

@pytest.mark.parametrize("color", [c.hex_value for c in COLOR_CHOICES] + ["#000000", "#FFFFFF"])
def test_every_team_color_gives_visible_frames_that_never_look_selected(color) -> None:
    team = team_colors(color)
    low, high = FRAME_LUMINANCE
    assert low - 0.01 <= luminance(team.dark) <= high + 0.01
    assert _contrast(team.dark, style.YELLOW) >= 4.5  # nothing like the selected frame
    assert _contrast(team.dark, style.WHITE) >= 4.5  # the title on the strip
    assert _contrast(team.dark, style.BG0) >= 1.5  # the frame against the night
    for panel in (style.PANEL, style.PANEL_LO, style.BG0):
        assert _contrast(team.light, panel) >= 4.5
        assert _contrast(team.base, panel) >= 2.0


def test_text_colors_are_readable_and_dim_is_not_one_of_them() -> None:
    for color in (style.WHITE, style.YELLOW, style.MUTED, style.GREEN, style.RED, style.ORANGE,
                  style.BLUE, style.CYAN):
        for panel in (style.PANEL, style.PANEL_LO, style.BG0):
            assert _contrast(color, panel) >= 4.5, (color, panel)
    assert _contrast(style.YELLOW, style.INK) >= 4.5  # the main button's label
    assert style.MATCH_MUTED != style.DIM


# -- shapes ------------------------------------------------------------------------

def test_panels_have_square_corners_with_one_notch() -> None:
    surface = pygame.Surface((200, 120), pygame.SRCALPHA)
    box = pygame.Rect(20, 20, 120, 60)
    pixel.panel(surface, box, strip=30)
    for corner in (box.topleft, (box.right - 1, box.top)):
        assert surface.get_at(corner).a == 0
    assert surface.get_at((box.left + pixel.DOT, box.top + pixel.DOT)).a == 255
    assert surface.get_at((box.centerx, box.bottom + pixel.SHADOW - 1)).a == 255  # the hard shadow


# -- window scaling ----------------------------------------------------------------

def _dots(size=LOGICAL_SIZE) -> pygame.Surface:
    canvas = pygame.Surface(size)
    for x in range(0, size[0], 4):
        canvas.fill("white", (x, 0, 2, size[1]))
    return canvas


def test_a_whole_number_window_repeats_every_pixel_exactly() -> None:
    canvas = _dots((320, 180))
    doubled = _scaled(canvas, (640, 360))
    assert pygame.image.tobytes(doubled, "RGB") == pygame.image.tobytes(
        pygame.transform.scale_by(canvas, 2), "RGB")


@pytest.mark.parametrize("size", [(400, 225), (480, 270), (500, 281), (240, 135)])
def test_other_windows_keep_every_dot_the_same_size(size) -> None:
    """Each 2-pixel dot keeps the same amount of ink, so none looks fatter or thinner."""
    canvas = _dots((320, 180))
    row = _scaled(canvas, size)
    assert row.get_size() == size
    step = size[0] / 320 * 4
    dots = round(size[0] / step)
    ink = [0.0] * dots
    for x in range(size[0]):
        ink[min(dots - 1, int((x + step / 4) / step))] += row.get_at((x, size[1] // 2)).r / 255
    middle = ink[2:-2]
    assert max(middle) - min(middle) <= 0.75 * size[0] / 320


def test_bigger_windows_are_not_blurred_away() -> None:
    """At 1.5x a dot's middle still is white and the gap's is black."""
    scaled = _scaled(_dots((320, 180)), (480, 270))
    values = [scaled.get_at((x, 100)).r for x in range(100, 160)]
    assert max(values) >= 245 and min(values) <= 10
