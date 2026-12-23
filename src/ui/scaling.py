"""Sharp bilinear scaling on several cores: every dot enlarged by the next whole number
with hard edges, then smoothed down to size.

The same pixels as ``scale_by`` then ``smoothscale`` in one go, a few times faster on a
large window. pygame releases the GIL while it scales, and each pass below only mixes
pixels along one axis, so bands cut along the other axis join without seams (bands cut
across a pass would not: smoothscale's rounding restarts with each call).
"""

from __future__ import annotations

import math
import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import pygame

_WORKERS = min(6, os.cpu_count() or 1)
_POOL = ThreadPoolExecutor(_WORKERS, thread_name_prefix="scale")  # threads start on first use


def _in_bands(job: Callable[[int, int], None], start: int, length: int) -> None:
    """``job(start, size)`` over ``length`` from ``start``, split into bands; all done on
    return."""
    bands = min(2 * _WORKERS, max(1, length))
    edges = [start + length * band // bands for band in range(bands + 1)]
    list(_POOL.map(lambda start, end: job(start, end - start) if end > start else None,
                   edges, edges[1:]))


def _at_once(job: Callable[[int, int], None], start: int, length: int) -> None:
    job(start, length)


class SharpScaler:
    """Scales pictures of one size and format to another, keeping the last result so that a
    part of the picture that changed can be scaled alone, to the same pixels."""

    def __init__(self, surface: pygame.Surface, size: tuple[int, int]) -> None:
        width, height = surface.get_size()
        self.key = self.key_for(surface, size)
        self.size = size
        self.times = max(1, math.ceil(size[0] / width))
        self.exact = size == (width * self.times, height * self.times)
        alpha = surface.get_flags() & pygame.SRCALPHA
        self.result = pygame.Surface(size, alpha, surface)
        if not self.exact:
            # ``narrow`` has the final width and ``tall`` also has its rows repeated.
            # Smoothing across before repeating rows does that pass once per row instead
            # of ``times``.
            self._narrow = pygame.Surface((size[0], height), alpha, surface)
            self._tall = (pygame.Surface((size[0], height * self.times), alpha, surface)
                          if self.times > 1 else self._narrow)

    @staticmethod
    def key_for(surface: pygame.Surface, size: tuple[int, int]) -> tuple:
        return surface.get_size(), size, surface.get_flags() & pygame.SRCALPHA, surface.get_masks()

    def scale(self, surface: pygame.Surface, area: pygame.Rect | None = None) -> pygame.Rect:
        """Scale ``surface``, or only its ``area`` when the rest is as it was last time.
        Returns the part of ``result`` that shows it."""
        width, height = surface.get_size()
        new_width, new_height = self.size
        times = self.times
        area = surface.get_rect() if area is None else area.clip(surface.get_rect())
        if not area:
            return pygame.Rect(0, 0, 0, 0)
        # A part stays on this thread: waking idle cores for it costs twice the CPU time.
        run = _in_bands if area.size == (width, height) else _at_once

        if self.exact:
            def enlarge(y: int, rows: int) -> None:
                pygame.transform.scale(
                    surface.subsurface((area.left, y, area.width, rows)), (area.width * times, rows * times),
                    self.result.subsurface((area.left * times, y * times, area.width * times, rows * times)))

            run(enlarge, area.top, area.height)
            return pygame.Rect(area.left * times, area.top * times, area.width * times, area.height * times)

        def across(y: int, rows: int) -> None:
            band = surface.subsurface((0, y, width, rows))
            if times > 1:
                band = pygame.transform.scale(band, (width * times, rows))
            out = self._narrow.subsurface((0, y, new_width, rows))
            pygame.transform.smoothscale(band, (new_width, rows), out)
            if times > 1:
                pygame.transform.scale(
                    out, (new_width, rows * times),
                    self._tall.subsurface((0, y * times, new_width, rows * times)))

        def down(x: int, columns: int) -> None:
            pygame.transform.smoothscale(
                self._tall.subsurface((x, 0, columns, height * times)), (columns, new_height),
                self.result.subsurface((x, 0, columns, new_height)))

        # A dot's soft edge reaches into the pixels beside it.
        left = max(0, area.left * new_width // width - 2)
        top = max(0, area.top * new_height // height - 2)
        right = min(new_width, math.ceil(area.right * new_width / width) + 2)
        bottom = min(new_height, math.ceil(area.bottom * new_height / height) + 2)
        run(across, area.top, area.height)
        run(down, left, right - left)
        return pygame.Rect(left, top, right - left, bottom - top)


def sharp_scale(surface: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """``surface`` at ``size``, as a new surface in the same format."""
    scaler = SharpScaler(surface, size)
    scaler.scale(surface)
    return scaler.result
