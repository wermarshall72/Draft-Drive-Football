"""Making solid pictures, and shrinking see-through ones, without stray black.

``opaque_surface`` is the only way ``src/ui`` makes a solid picture (a test guards it).
"""

from __future__ import annotations

import pygame


def opaque_surface(size: tuple[int, int]) -> pygame.Surface:
    """A surface with no alpha channel. ``pygame.Surface(size)`` copies the display's
    format, which on macOS has one; blended drawing leaves it at 0, and the next
    sprite drawn there would paint its see-through pixels black."""
    return pygame.Surface(size, 0, 32, (0xFF0000, 0xFF00, 0xFF, 0))


def shrink(sprite: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """A see-through ``sprite`` smoothly scaled to ``size``. Draw it with ``blit_shrunk``.

    ``smoothscale`` averages see-through pixels as the black they are stored as, which
    darkens every soft edge under a plain ``blit``. So the colors are weighted by their
    alpha first (premultiplied) and stay that way, and ``blit_shrunk`` adds them as they are."""
    return pygame.transform.smoothscale(sprite.premul_alpha(), size)


def blit_shrunk(surface: pygame.Surface, picture: pygame.Surface, dest,
                area: pygame.Rect | tuple[int, int, int, int] | None = None) -> pygame.Rect:
    """Draw a picture made by ``shrink``."""
    return surface.blit(picture, dest, area, special_flags=pygame.BLEND_PREMULTIPLIED)
