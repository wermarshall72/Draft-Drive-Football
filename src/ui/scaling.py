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


def _in_bands(job: Callable[[int, int], None], length: int) -> None:
    """``job(start, size)`` over ``length``, split into bands; all done on return."""
    bands = 2 * _WORKERS
    edges = [length * band // bands for band in range(bands + 1)]
    list(_POOL.map(lambda start, end: job(start, end - start) if end > start else None,
                   edges, edges[1:]))


def sharp_scale(surface: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """``surface`` at ``size``, as a new surface in the same format."""
    width, height = surface.get_size()
    new_width, new_height = size
    times = max(1, math.ceil(new_width / width))
    alpha = surface.get_flags() & pygame.SRCALPHA
    result = pygame.Surface(size, alpha, surface)

    if size == (width * times, height * times):
        def enlarge(y: int, rows: int) -> None:
            pygame.transform.scale(
                surface.subsurface((0, y, width, rows)), (new_width, rows * times),
                result.subsurface((0, y * times, new_width, rows * times)))

        _in_bands(enlarge, height)
        return result

    # ``narrow`` has the final width and ``tall`` also has its rows repeated. Smoothing
    # across before repeating rows does that pass once per row instead of ``times``.
    narrow = pygame.Surface((new_width, height), alpha, surface)
    tall = pygame.Surface((new_width, height * times), alpha, surface) if times > 1 else narrow

    def across(y: int, rows: int) -> None:
        band = surface.subsurface((0, y, width, rows))
        if times > 1:
            band = pygame.transform.scale(band, (width * times, rows))
        out = narrow.subsurface((0, y, new_width, rows))
        pygame.transform.smoothscale(band, (new_width, rows), out)
        if times > 1:
            pygame.transform.scale(
                out, (new_width, rows * times),
                tall.subsurface((0, y * times, new_width, rows * times)))

    def down(x: int, columns: int) -> None:
        pygame.transform.smoothscale(
            tall.subsurface((x, 0, columns, height * times)), (columns, new_height),
            result.subsurface((x, 0, columns, new_height)))

    _in_bands(across, height)
    _in_bands(down, new_width)
    return result
