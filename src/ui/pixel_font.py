"""The two pixel fonts (plan step 18), with the parts of pygame's font API the UI uses.

* ``PixelFont``: the mockups' own 5x7 capitals, drawn at a whole-number scale with
  a hard ink shadow one dot right and down (counted in the measured size). Titles,
  buttons, headings, names, and numbers. Dark text (ink on yellow) has no shadow.
* ``NarrowFont``: Jersey 10, unsmoothed, for long text (rules, tooltips, tips).
  Only ``NARROW_POINTS`` and its double are crisp.

``kit_font`` picks one by line height (see "Type scale" in style.py). Text that a
font has no glyph for falls back, letter by letter: accents are drawn over the
plain letter, look-alikes are swapped in, and anything else becomes a hollow box.
"""

from __future__ import annotations

import logging
import unicodedata
from functools import lru_cache
from pathlib import Path

import pygame

from src.ui.style import INK, NARROW_FONT_FILE, NARROW_POINTS

log = logging.getLogger(__name__)
FONT_DIR = Path(__file__).parent / "assets" / "fonts"

# Dots per 5x7 letter: columns (with the gap), and rows: one above for accents, the
# letter's seven, and one below for the shadow.
ADVANCE = 6
CELL_HEIGHT = 9
# The narrow font's line at 1x: rows above the baseline and in all.
NARROW_ASCENT = 13
NARROW_HEIGHT = 17

_GLYPHS = {
    'A': ".###. #...# #...# ##### #...# #...# #...#",
    'B': "####. #...# #...# ####. #...# #...# ####.",
    'C': ".###. #...# #.... #.... #.... #...# .###.",
    'D': "####. #...# #...# #...# #...# #...# ####.",
    'E': "##### #.... #.... ####. #.... #.... #####",
    'F': "##### #.... #.... ####. #.... #.... #....",
    'G': ".###. #...# #.... #.### #...# #...# .####",
    'H': "#...# #...# #...# ##### #...# #...# #...#",
    'I': ".###. ..#.. ..#.. ..#.. ..#.. ..#.. .###.",
    'J': "..### ...#. ...#. ...#. ...#. #..#. .##..",
    'K': "#...# #..#. #.#.. ##... #.#.. #..#. #...#",
    'L': "#.... #.... #.... #.... #.... #.... #####",
    'M': "#...# ##.## #.#.# #.#.# #...# #...# #...#",
    'N': "#...# #...# ##..# #.#.# #..## #...# #...#",
    'O': ".###. #...# #...# #...# #...# #...# .###.",
    'P': "####. #...# #...# ####. #.... #.... #....",
    'Q': ".###. #...# #...# #...# #.#.# #..#. .##.#",
    'R': "####. #...# #...# ####. #.#.. #..#. #...#",
    'S': ".#### #.... #.... .###. ....# ....# ####.",
    'T': "##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
    'U': "#...# #...# #...# #...# #...# #...# .###.",
    'V': "#...# #...# #...# #...# #...# .#.#. ..#..",
    'W': "#...# #...# #...# #.#.# #.#.# #.#.# .#.#.",
    'X': "#...# #...# .#.#. ..#.. .#.#. #...# #...#",
    'Y': "#...# #...# .#.#. ..#.. ..#.. ..#.. ..#..",
    'Z': "##### ....# ...#. ..#.. .#... #.... #####",
    '0': ".###. #...# #..## #.#.# ##..# #...# .###.",
    '1': "..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.",
    '2': ".###. #...# ....# ...#. ..#.. .#... #####",
    '3': "####. ....# ....# .###. ....# ....# ####.",
    '4': "...#. ..##. .#.#. #..#. ##### ...#. ...#.",
    '5': "##### #.... ####. ....# ....# #...# .###.",
    '6': ".###. #.... #.... ####. #...# #...# .###.",
    '7': "##### ....# ...#. ..#.. .#... .#... .#...",
    '8': ".###. #...# #...# .###. #...# #...# .###.",
    '9': ".###. #...# #...# .#### ....# ....# .###.",
    '+': "..... ..#.. ..#.. ##### ..#.. ..#.. .....",
    '-': "..... ..... ..... ##### ..... ..... .....",
    '%': "##..# ##..# ...#. ..#.. .#... #..## #..##",
    '/': "....# ....# ...#. ..#.. .#... #.... #....",
    '.': "..... ..... ..... ..... ..... .##.. .##..",
    ',': "..... ..... ..... ..... .##.. ..#.. .#...",
    ':': "..... .##.. .##.. ..... .##.. .##.. .....",
    '!': "..#.. ..#.. ..#.. ..#.. ..#.. ..... ..#..",
    '?': ".###. #...# ....# ...#. ..#.. ..... ..#..",
    "'": "..#.. ..#.. .#... ..... ..... ..... .....",
    '[': ".###. .#... .#... .#... .#... .#... .###.",
    ']': ".###. ...#. ...#. ...#. ...#. ...#. .###.",
    '>': ".#... .##.. .###. .#### .###. .##.. .#...",
    '<': "...#. ..##. .###. ####. .###. ..##. ...#.",
    '*': "..... ..... ..#.. .###. ..#.. ..... .....",
    '&': ".##.. #..#. #.#.. .#... #.#.# #..#. .##.#",
    '=': "..... ..... ##### ..... ##### ..... .....",
    ' ': "..... ..... ..... ..... ..... ..... .....",
    '(': "...#. ..#.. .#... .#... .#... ..#.. ...#.",
    ')': ".#... ..#.. ...#. ...#. ...#. ..#.. .#...",
    '"': ".#.#. .#.#. .#.#. ..... ..... ..... .....",
    '#': ".#.#. .#.#. ##### .#.#. ##### .#.#. .#.#.",
    ';': "..... .##.. .##.. ..... .##.. ..#.. .#...",
    '·': "..... ..... ..... .##.. .##.. ..... .....",
    '—': "..... ..... ..... ##### ..... ..... .....",
    '–': "..... ..... ..... .###. ..... ..... .....",
    '−': "..... ..... ..... ##### ..... ..... .....",
    '½': "#...# #..#. #.#.. .#.## #...# ...#. ..###",
    '±': "..#.. ..#.. ##### ..#.. ..#.. ..... #####",
    '×': "..... #...# .#.#. ..#.. .#.#. #...# .....",
    '→': "..... ..#.. ...#. ##### ...#. ..#.. .....",
    '←': "..... ..#.. .#... ##### .#... ..#.. .....",
    '~': "..... ..... .#... #.#.# ...#. ..... .....",
    '°': ".##.. #..#. #..#. .##.. ..... ..... .....",
    '_': "..... ..... ..... ..... ..... ..... #####",
    '|': "..#.. ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
    '\\': "#.... #.... .#... ..#.. ...#. ....# ....#",
    '`': ".#... ..#.. ..... ..... ..... ..... .....",
    '{': "...#. ..#.. ..#.. .#... ..#.. ..#.. ...#.",
    '}': ".#... ..#.. ..#.. ...#. ..#.. ..#.. .#...",
    '^': "..#.. .#.#. #...# ..... ..... ..... .....",
    '@': ".###. #...# #.### #.#.# #.### #.... .###.",
    '$': "..#.. .#### #.#.. .###. ..#.# ####. ..#..",
    '…': "..... ..... ..... ..... ..... ..... #.#.#",
    '•': "..... ..... .###. .###. .###. ..... .....",
    '★': "..#.. ..#.. ##### .###. .###. .#.#. #...#",
    '✓': "..... ....# ....# ...#. #..#. .##.. .#...",
    '¿': "..#.. ..... ..#.. .#... #.... #...# .###.",
    '¡': "..#.. ..... ..#.. ..#.. ..#.. ..#.. ..#..",
    'Ø': ".###. #...# #..## #.#.# ##..# #...# .###.",
    'Æ': ".#### #.#.. #.#.. ##### #.#.. #.#.. #.###",
    'Œ': ".#### #.#.. #.#.. #.### #.#.. #.#.. .####",
    'Đ': "####. .#..# .#..# ###.# .#..# .#..# ####.",
    'Ł': ".#... .#... .##.. .#... ##... .#... .####",
    'Þ': "#.... ####. #...# #...# ####. #.... #....",
    " ": "..... ..... ..... ..... ..... ..... .....",
}
GLYPHS: dict[str, tuple[str, ...]] = {
    character: tuple(rows.split()) for character, rows in _GLYPHS.items()
}
MISSING = tuple("##### #...# #...# #...# #...# #...# #####".split())
# Accents: two rows over a letter squeezed to six (the rows above it, from the top).
_ACCENTS = {
    "\u0300": (".#...", "..#.."),  # grave
    "\u0301": ("...#.", "..#.."),  # acute
    "\u0302": ("..#..", ".#.#."),  # circumflex
    "\u0303": (".##.#", "#.##."),  # tilde
    "\u0308": (".#.#.", "....."),  # diaeresis
    "\u030a": ("..#..", ".#.#."),  # ring
    "\u030c": (".#.#.", "..#.."),  # caron
    "\u0304": (".###.", "....."),  # macron
    "\u0306": (".#.#.", "..#.."),  # breve
    "\u0307": ("..#..", "....."),  # dot above
    "\u030b": ("..#.#", ".#.#."),  # double acute
}
_BELOW = {"\u0327", "\u0328", "\u0326", "\u0323"}  # cedilla, ogonek, comma, dot
_LOOKALIKES = {
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u00ab": "<", "\u00bb": ">",
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2015": "\u2014", "\u00a0": " ", "\u2022": "\u00b7",
    "\u00d0": "\u0110", "\u0131": "I",
}


@lru_cache(maxsize=1024)
def glyph_rows(character: str) -> tuple[str, ...]:
    """A capital's dots, ``CELL_HEIGHT`` rows of five (the last row is the shadow's)."""
    blank = "....."
    rows = GLYPHS.get(character) or GLYPHS.get(_LOOKALIKES.get(character, ""))
    if rows is not None:
        return (blank, *rows, blank)
    base, *marks = unicodedata.normalize("NFKD", character).upper() or " "
    rows = GLYPHS.get(base) or GLYPHS.get(_LOOKALIKES.get(base, ""))
    if rows is None:
        return (blank, *MISSING, blank)
    for mark in marks:
        if mark in _ACCENTS:
            return (*_ACCENTS[mark], rows[0], *rows[2:], blank)
        if mark in _BELOW:
            return (blank, *rows, "..#..")
    return (blank, *rows, blank)


def _letters(text: str) -> str:
    """``text`` as this font draws it: capitals, combining accents joined, and no
    characters of zero width."""
    joined = unicodedata.normalize("NFC", str(text)).upper()
    return "".join(
        character for character in unicodedata.normalize("NFC", joined)
        if unicodedata.category(character) not in ("Mn", "Cf", "Me")
    )


def luminance(color: pygame.Color) -> float:
    linear = [
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in (component / 255 for component in color[:3])
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


class PixelFont:
    """The 5x7 font at one whole-number scale."""

    def __init__(self, scale: int) -> None:
        self.scale = max(1, int(scale))

    def get_height(self) -> int:
        return CELL_HEIGHT * self.scale

    get_linesize = get_height

    def get_ascent(self) -> int:
        return 8 * self.scale

    def get_descent(self) -> int:
        return -self.scale

    def size(self, text: str) -> tuple[int, int]:
        # The gap after the last letter holds its shadow.
        return len(_letters(text)) * ADVANCE * self.scale, self.get_height()

    def render(self, text, antialias, color, background=None) -> pygame.Surface:
        ink = pygame.Color(color)
        scale = self.scale
        surface = pygame.Surface(self.size(text), pygame.SRCALPHA, 32)
        if background is not None:
            surface.fill(background)
        shadowed = luminance(ink) > 0.1
        # A letter with no shadow moves half a dot, so it still centers.
        nudge = 0 if shadowed else scale // 2
        for shade, offset in ((INK, scale), (ink, nudge)) if shadowed else ((ink, nudge),):
            x = offset
            for character in _letters(text):
                for row, dots in enumerate(glyph_rows(character)):
                    column = dots.find("#")
                    while column >= 0:
                        end = column
                        while end < 5 and dots[end] == "#":
                            end += 1
                        surface.fill(shade, (x + column * scale, row * scale + offset,
                                             (end - column) * scale, scale))
                        column = dots.find("#", end)
                x += ADVANCE * scale
        return surface


# Dots the narrow font has no glyph for, 10 rows from its cap line down.
_NARROW_EXTRA = {
    "\u00bd": (
        ".#......", "##.....#", ".#....#.", ".#...#..", "....#...",
        "...#.##.", "..#.#..#", ".#.....#", "......#.", "....####",
    ),
}
_NARROW_LOOKALIKES = {"\u2212": "-", "\u2192": ">", "\u2605": "*", "\u2713": "+"}


class NarrowFont:
    """Jersey 10 at a crisp size, cut to a tight line and never smoothed."""

    def __init__(self, scale: int = 1) -> None:
        self.scale = 2 if scale >= 2 else 1
        self._known: dict[str, bool] = {}
        self._load()

    def _load(self) -> None:
        points = NARROW_POINTS if self.scale == 1 else NARROW_POINTS * 2 - 1
        try:
            self._font = pygame.font.Font(str(FONT_DIR / NARROW_FONT_FILE), points)
        except (OSError, pygame.error):
            log.warning("Could not load font %s; using pygame's own.", NARROW_FONT_FILE)
            self._font = pygame.font.Font(None, points)
        self._missing = self._font.metrics("\uffff")[0]

    def get_height(self) -> int:
        return NARROW_HEIGHT * self.scale

    get_linesize = get_height

    def get_ascent(self) -> int:
        return NARROW_ASCENT * self.scale

    def get_descent(self) -> int:
        return (NARROW_ASCENT - NARROW_HEIGHT) * self.scale

    def _has(self, character: str) -> bool:
        if character not in self._known:
            metrics = self._font.metrics(character)[0]
            self._known[character] = character == " " or (
                metrics is not None and metrics != self._missing
            )
        return self._known[character]

    def _pieces(self, text: str) -> list[str]:
        """Runs the font can draw, and single characters it cannot."""
        pieces: list[str] = []
        run = ""
        for character in unicodedata.normalize("NFC", str(text)):
            if not self._has(character):
                character = _NARROW_LOOKALIKES.get(character, character)
            if not self._has(character) and character not in _NARROW_EXTRA:
                if unicodedata.category(character) in ("Mn", "Cf", "Me"):
                    continue
                base = unicodedata.normalize("NFKD", character)[0]
                character = base if self._has(base) else character
            if self._has(character):
                run += character
                continue
            if run:
                pieces.append(run)
                run = ""
            pieces.append(character)
        if run:
            pieces.append(run)
        return pieces

    def _width(self, piece: str) -> int:
        if piece in _NARROW_EXTRA or not self._has(piece[0]):
            return 9 * self.scale
        return self._font.size(piece)[0]

    def size(self, text: str) -> tuple[int, int]:
        return sum(self._width(piece) for piece in self._pieces(text)), self.get_height()

    def render(self, text, antialias, color, background=None) -> pygame.Surface:
        ink = pygame.Color(color)
        surface = pygame.Surface(self.size(text), pygame.SRCALPHA, 32)
        if background is not None:
            surface.fill(background)
        top = self.get_ascent() - self._font.get_ascent()
        x = 0
        for piece in self._pieces(text):
            if piece in _NARROW_EXTRA or not self._has(piece[0]):
                dots = _NARROW_EXTRA.get(piece, (
                    "#######", *("#.....#",) * 8, "#######"))
                cap = self.get_ascent() - 10 * self.scale
                for row, line in enumerate(dots):
                    for column, dot in enumerate(line):
                        if dot == "#":
                            surface.fill(ink, (x + column * self.scale, cap + row * self.scale,
                                               self.scale, self.scale))
            else:
                surface.blit(self._font.render(piece, False, ink), (x, top))
            x += self._width(piece)
        return surface


@lru_cache(maxsize=256)
def _condensed(text: str, ink: tuple[int, int, int, int], font: "NarrowFont") -> pygame.Surface:
    wide = font.render(text, False, ink)
    height = wide.get_height()
    columns = [tuple(wide.get_at((x, y))[3] > 0 for y in range(height)) for x in range(wide.get_width())]
    keep: list[int] = []
    start = 0
    for x in range(len(columns) + 1):
        if x < len(columns) and any(columns[x]):
            continue
        # Letter ``start`` to ``x``: drop one column that repeats its neighbor, near the
        # middle, so its strokes keep their thickness.
        letter = list(range(start, x))
        repeats = [i for i in letter[2:-2] if columns[i] == columns[i + 1]]
        if len(letter) >= 5 and repeats:
            letter.remove(min(repeats, key=lambda i: abs(2 * i + 1 - start - x)))
        keep += letter
        if x < len(columns):
            keep.append(x)  # the gap
        start = x + 1
    surface = pygame.Surface((max(1, len(keep)), height), pygame.SRCALPHA, 32)
    for left, x in enumerate(keep):
        surface.blit(wide, (left, 0), (x, 0, 1, height))
    return surface


class CondensedFont:
    """The narrow font with each wide letter one dot narrower: only for a word that would
    otherwise touch the edge of the smallest card's title band."""

    def __init__(self, font: NarrowFont) -> None:
        self._font = font

    def get_height(self) -> int:
        return self._font.get_height()

    def size(self, text: str) -> tuple[int, int]:
        return self.render(text, False, INK).get_size()

    def render(self, text, antialias, color, background=None) -> pygame.Surface:
        return _condensed(text, tuple(pygame.Color(color)), self._font)


def kit_font(size: int) -> PixelFont | NarrowFont:
    """The font for a line height from style.py's type scale: the 5x7 font for a
    multiple of 9, the narrow one for a multiple of ``NARROW_HEIGHT``."""
    if size % NARROW_HEIGHT == 0:
        return NarrowFont(size // NARROW_HEIGHT)
    return PixelFont(size // CELL_HEIGHT)
