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
    assert _contrast(team.base, team.dark) >= 1.5  # the box's outline shows on its fill
    for panel in (style.PANEL, style.PANEL_LO, style.BG0):
        assert _contrast(team.light, panel) >= 4.5
        assert _contrast(team.base, panel) >= 2.0


def test_text_colors_are_readable_and_dim_is_not_one_of_them() -> None:
    for color in (style.WHITE, style.YELLOW, style.MUTED, style.GREEN, style.RED_TEXT, style.ORANGE,
                  style.BLUE, style.CYAN):
        for panel in (style.PANEL, style.PANEL_LO, style.BG0):
            assert _contrast(color, panel) >= 4.5, (color, panel)
    assert style.MATCH_MUTED != style.DIM
    for color in (style.WHITE, style.YELLOW, style.TURF_BACK_TEXT):  # text right on the turf
        for turf in (*style.TURF_BACK, style.TURF_BACK_LINE, style.TURF_BACK_HASH):
            assert _contrast(color, turf) >= 4.5, (color, turf)


def test_button_roles_are_five_different_colors_with_a_visible_focus() -> None:
    assert set(style.BUTTON_ROLES) == {"go", "spend", "open", "back", "danger"}
    fills = [tuple(color[:3]) for color in style.BUTTON_ROLES.values()]
    assert len(set(fills)) == 5
    hue = {role: pygame.Color(color).hsva for role, color in style.BUTTON_ROLES.items()}
    assert 90 <= hue["go"][0] <= 170 and 20 <= hue["spend"][0] <= 45 and 195 <= hue["open"][0] <= 230
    assert hue["back"][1] < 25 and (hue["danger"][0] <= 12 or hue["danger"][0] >= 348)
    for role, color in style.BUTTON_ROLES.items():
        off = pixel.button_fill(role, enabled=False)
        assert luminance(off) < 0.6 * luminance(color), role  # disabled is clearly dimmer
        # A focused button's ring is yellow between ink lines, so it shows by any color.
        surface = pygame.Surface((200, 80))
        surface.fill(color)
        box = pygame.Rect(40, 20, 120, 40)
        pixel.focus_ring(surface, box)
        column = [tuple(surface.get_at((x, box.centery)))[:3] for x in range(20, 40)]
        yellow = [x for x, value in enumerate(column) if value == tuple(style.YELLOW[:3])]
        assert len(yellow) >= 2 and column[yellow[0] - 1] == tuple(style.INK[:3]), role
    assert _contrast(style.YELLOW, style.INK) >= 4.5


def test_every_button_variant_has_a_role() -> None:
    from src.ui.widgets import VARIANT_ROLES, Button

    assert set(VARIANT_ROLES.values()) <= set(style.BUTTON_ROLES)
    box = pygame.Rect(0, 0, 100, 30)
    assert Button("PAUSE", lambda: None, box).job == "back"
    assert Button("HIRE", lambda: None, box, variant="coach-select").job == "go"
    assert Button("NEXT DAY", lambda: None, box, variant="kit", role="spend").job == "spend"


# -- shapes ------------------------------------------------------------------------

def test_panels_are_flat_with_stepped_corners_and_a_small_shadow() -> None:
    surface = pygame.Surface((200, 120), pygame.SRCALPHA)
    box = pygame.Rect(20, 20, 120, 60)
    pixel.panel(surface, box)
    # Each corner steps in by whole dots: three rows of 6, 4, and 2 pixels.
    for row, amount in enumerate((6, 4, 2)):
        y = box.top + row * pixel.DOT
        for x in (box.left + amount - 1, box.right - amount):
            assert surface.get_at((x, y)).a == 0
        assert surface.get_at((box.left + amount, y))[:3] == style.PANEL[:3]
    # No bevel or shading: everything inside is one color.
    inside = {tuple(surface.get_at((x, y))) for x in range(box.left + 6, box.right - 6)
              for y in range(box.top, box.bottom)}
    assert inside == {tuple(style.PANEL)}
    assert surface.get_at((box.centerx, box.bottom + pixel.SHADOW - 1))[:3] == style.INK[:3]
    assert surface.get_at((box.centerx, box.bottom + pixel.SHADOW)).a == 0


def test_the_turf_is_still_muted_and_cached() -> None:
    turf = pixel.turf_field((1280, 720))
    assert turf is pixel.turf_field((1280, 720))
    colors = {tuple(turf.get_at((x, y)))[:3] for x in range(0, 1280, 2) for y in range(0, 720, 6)}
    assert len(colors) <= 4  # flat: no glow, scanlines, or stars
    lights = sorted(luminance(pygame.Color(*color)) for color in colors)
    assert (lights[-1] + 0.05) / (lights[0] + 0.05) < 1.6  # the yard lines are faint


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
