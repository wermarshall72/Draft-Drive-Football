"""The shared font factory: which pixel font each size gets, and the bundled file."""

import pygame
import pytest

from src.ui import pixel_font
from src.ui.coach_fonts import staff_font
from src.ui.pixel_font import NARROW_HEIGHT, NarrowFont, PixelFont


@pytest.mark.parametrize(("size", "semibold", "kind"), [
    (18, True, PixelFont), (27, True, PixelFont),
    (NARROW_HEIGHT, True, NarrowFont), (2 * NARROW_HEIGHT, True, NarrowFont),
    (18, False, NarrowFont),  # plain text is long text
])
def test_staff_fonts_pick_the_font_and_line_height(size, semibold, kind) -> None:
    font = staff_font(size, semibold=semibold)
    assert isinstance(font._font._font, kind)
    assert font.size("QB +20%")[0] > 0
    assert font.get_height() == (NARROW_HEIGHT if not semibold else size)


def test_narrow_font_is_bundled_with_its_license() -> None:
    assert (pixel_font.FONT_DIR / pixel_font.NARROW_FONT_FILE).is_file()
    license_text = (pixel_font.FONT_DIR / "Jersey10-OFL.txt").read_text()
    assert "SIL OPEN FONT LICENSE Version 1.1" in license_text
    assert "soft-type-jersey" in license_text


def test_missing_font_file_warns_and_uses_fallback(tmp_path, monkeypatch, caplog) -> None:
    pygame.font.init()
    monkeypatch.setattr(pixel_font, "FONT_DIR", tmp_path)
    assert NarrowFont(1).size("Coach")[0] > 0
    assert f"Could not load font {pixel_font.NARROW_FONT_FILE}" in caplog.text
