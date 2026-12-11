"""Cached text rendering: the same text in the same font and colors renders once.

Screens redraw their labels on every animated frame; rendering text was the
largest part of a frame. ``CachedFont`` wraps a pygame font and keeps the
surfaces from ``render`` and the sizes from ``size`` in small LRU caches keyed
by the font, the text, the colors, and the font's style, so a cached answer is
always the one the font would give now. Rendered surfaces are shared: callers
blit or transform them (both make copies) and must never draw onto them.
Every font from ``screens._ui_font``, ``coach_fonts.staff_font``, and the kit's
``match_font`` / ``plain_font`` is wrapped (``StatIconFont`` does it).
"""

from __future__ import annotations

from collections import OrderedDict

import pygame

RENDER_CACHE_SIZE = 4096
SIZE_CACHE_SIZE = 8192
_rendered: OrderedDict = OrderedDict()
_sizes: OrderedDict = OrderedDict()


def _color_key(color):
    if color is None or isinstance(color, (str, int)):
        return color
    return tuple(color)


def _remember(cache: OrderedDict, key, value, limit: int):
    cache[key] = value
    if len(cache) > limit:
        cache.popitem(last=False)
    return value


def clear() -> None:
    """Forget every cached render and size (fonts die with ``pygame.quit``)."""
    _rendered.clear()
    _sizes.clear()


class CachedFont:
    """A pygame font whose ``render`` and ``size`` results are cached."""

    def __init__(self, font: pygame.font.Font) -> None:
        self._font = font

    def __getattr__(self, name: str):
        return getattr(self._font, name)

    def _style(self) -> tuple:
        font = self._font
        return (
            getattr(font, "bold", None), getattr(font, "italic", None),
            getattr(font, "underline", None), getattr(font, "strikethrough", None),
        )

    def size(self, text: str) -> tuple[int, int]:
        key = (self._font, text, self._style())
        found = _sizes.get(key)
        if found is not None:
            _sizes.move_to_end(key)
            return found
        return _remember(_sizes, key, self._font.size(text), SIZE_CACHE_SIZE)

    def render(self, text, antialias, color, background=None) -> pygame.Surface:
        key = (self._font, text, bool(antialias), _color_key(color), _color_key(background),
               self._style())
        found = _rendered.get(key)
        if found is not None:
            _rendered.move_to_end(key)
            return found
        if background is None:
            surface = self._font.render(text, antialias, color)
        else:
            surface = self._font.render(text, antialias, color, background)
        return _remember(_rendered, key, surface, RENDER_CACHE_SIZE)
