"""An item's one line as every screen draws it: its trigger on a small tag, then what happens.

The words come from ``football_effect_lines``. The tag is gold; in a match it is gray while
the effect doesn't count on this play (``lit=False``, from ``football_effect_live``). A line
is wrapped whole, never cut: the effect stands beside its tag when it fits there, else it
starts under it.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pygame

from src.engine.football_effect_lines import EffectLine
from src.ui import pixel
from src.ui.football_ui_kit import blit_text, plain_font
from src.ui.style import (
    MATCH_TEXT,
    RADIUS_6,
    TRIGGER_OFF,
    TRIGGER_OFF_TEXT,
    TRIGGER_ON,
    TRIGGER_ON_TEXT,
)
from src.ui.text import wrap_text_lines, wrap_without_orphan


@dataclass(frozen=True)
class EffectLayout:
    """A line laid out in a width: the tag's box and each piece of text, from its top left."""

    font: pygame.font.Font
    tag_font: pygame.font.Font
    trigger: str | None
    tag: tuple[int, int, int, int] | None
    rows: tuple[tuple[str, int, int], ...]  # (text, x, y)
    width: int
    height: int


@lru_cache(maxsize=64)
def _capital(font: pygame.font.Font) -> tuple[int, int]:
    """Where the font's capitals sit in its line: (top, height)."""
    ink = font.render("E", False, MATCH_TEXT).get_bounding_rect()
    return ink.top, ink.height


def _pad(font: pygame.font.Font) -> tuple[int, int]:
    """The tag's room around its words: (sides, top and bottom)."""
    return (5, 3) if _capital(font)[1] < 12 else (6, 5)


def tag_size(trigger: str, font: pygame.font.Font) -> tuple[int, int]:
    across, down = _pad(font)
    return font.size(trigger)[0] + 2 * across, _capital(font)[1] + 2 * down


@lru_cache(maxsize=2048)
def effect_layout(line: EffectLine, font: pygame.font.Font, width: int, *,
                  under: bool = False, centered: bool = False, first_width: int | None = None,
                  tag_font: pygame.font.Font | None = None) -> EffectLayout:
    """``line`` in ``width``. ``under`` always puts the effect below its tag (cards with
    room); ``centered`` centers every row. ``first_width`` is the tag's row's own room, where
    something else stands at its right. ``tag_font`` is the tag's own, when it differs."""
    tag_font = tag_font or font
    top_width = width if first_width is None else first_width
    above, capital = _capital(font)
    pad = (tag_size("E", tag_font)[1] - capital) // 2  # from the tag's top to capitals beside it
    step, below = capital + max(5, capital // 2), capital // 4  # rows of text, and their tails
    tag, rows, y = None, [], 0

    def left(size: int) -> int:
        return (width - size) // 2 if centered else 0

    if line.trigger is None:
        texts = wrap_without_orphan(line.effect, font, width)
    else:
        across, down = tag_size(line.trigger, tag_font)
        beside = font.size(line.effect)[0]
        if not under and across + 6 + beside <= top_width:
            x = left(across + 6 + beside)
            return EffectLayout(font, tag_font, line.trigger, (x, 0, across, down), (
                (line.effect, x + across + 6, pad - above),), width, down)
        tag, y = (left(across), 0, across, down), down + _pad(font)[1] + (1 if tag_font is font else 5)
        texts = wrap_without_orphan(line.effect, font, width)
        if not (under or centered) and top_width - across - 6 >= width // 3:
            # Its first words beside the tag, when that saves a row.
            words, first = line.effect.split(), ""
            while words and font.size(f"{first} {words[0]}".strip())[0] <= top_width - across - 6:
                first = f"{first} {words.pop(0)}".strip()
            rest = wrap_text_lines(" ".join(words), font, width)
            if first and len(rest) < len(texts):
                rows.append((first, across + 6, pad - above))
                texts = rest
    for text in texts:
        rows.append((text, left(font.size(text)[0]), y - above))
        y += step
    return EffectLayout(font, tag_font, line.trigger, tag, tuple(rows), width, y - step + capital + below)


def fit_effect(line: EffectLine, width: int, height: int, sizes: tuple[int, ...], *,
               under: bool = False, centered: bool = False,
               tag_font: pygame.font.Font | None = None) -> EffectLayout:
    """The largest of ``sizes`` that shows the whole line in ``width`` x ``height``."""
    for size in sizes:
        layout = effect_layout(line, plain_font(size), width, under=under, centered=centered, tag_font=tag_font)
        if layout.height <= height and all(
                layout.font.size(text)[0] <= width for text, _x, _y in layout.rows) and (
                layout.tag is None or layout.tag[2] <= width):
            return layout
    return layout


def draw_tag(surface: pygame.Surface, box: pygame.Rect, trigger: str, font: pygame.font.Font,
             lit: bool = True) -> None:
    pixel.rect(surface, TRIGGER_ON if lit else TRIGGER_OFF, box, border_radius=RADIUS_6)
    blit_text(surface, font, trigger, TRIGGER_ON_TEXT if lit else TRIGGER_OFF_TEXT, box,
              topleft=(box.left + _pad(font)[0], box.top + _pad(font)[1] - _capital(font)[0]))


def draw_effect(surface: pygame.Surface, layout: EffectLayout, topleft: tuple[int, int], *,
                lit: bool = True, ink=MATCH_TEXT) -> int:
    """Draw ``layout`` and return the y under it."""
    x, y = topleft
    if layout.tag is not None:
        draw_tag(surface, pygame.Rect(layout.tag).move(x, y), layout.trigger, layout.tag_font, lit)
    height = layout.font.get_height()  # the font's own room above and under the capitals
    area = pygame.Rect(x - 1, y - height, layout.width + 2, layout.height + 2 * height)
    for text, left, top in layout.rows:
        blit_text(surface, layout.font, text, ink, area, topleft=(x + left, y + top))
    return y + layout.height


__all__ = ["EffectLayout", "draw_effect", "draw_tag", "effect_layout", "fit_effect", "tag_size"]
