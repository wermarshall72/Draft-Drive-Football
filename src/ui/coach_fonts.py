"""The UI's fonts (pixel_font.py) with stat icons and cached text, by line height."""

from src.ui.pixel_font import NARROW_HEIGHT, kit_font
from src.ui.stat_icons import StatIconFont


def staff_font(size: int, *, semibold: bool = False) -> StatIconFont:
    """The font for a ``TEXT_n`` size. Plain (not semibold) text is long text, so it
    takes the narrow font, at the crisp size nearest below."""
    if not semibold and size % NARROW_HEIGHT:
        size = NARROW_HEIGHT * max(1, size // (2 * NARROW_HEIGHT) * 2)
    return StatIconFont(kit_font(size))
