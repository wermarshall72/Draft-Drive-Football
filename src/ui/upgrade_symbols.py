"""How long a player upgrade lasts: a gold hourglass and NEXT GAME, or a blue circle with a
white up arrow and WHOLE RUN (plan step 31A). The same symbol, color, and words everywhere.

Drawn large and shrunk once. Finished pictures are cached and shared: never draw onto one,
and draw it with ``blit_shrunk`` (or ``draw_duration``, which adds the words).
"""

from __future__ import annotations

from functools import lru_cache

import pygame

from src.engine.football_shop_models import FootballUpgradeDuration
from src.ui.football_ui_kit import blit_text
from src.ui.style import INK, UPGRADE_NEXT_GAME, UPGRADE_WHOLE_RUN, UPGRADE_WHOLE_RUN_DISC, WHITE
from src.ui.surfaces import blit_shrunk, shrink

DURATION_WORDS = {
    FootballUpgradeDuration.TEMPORARY: "NEXT GAME", FootballUpgradeDuration.PERMANENT: "WHOLE RUN",
}
DURATION_COLORS = {
    FootballUpgradeDuration.TEMPORARY: UPGRADE_NEXT_GAME, FootballUpgradeDuration.PERMANENT: UPGRADE_WHOLE_RUN,
}
FINE = 8  # pixels to a unit of the 32-unit drawings
WORDS_GAP = 4


def _hourglass(art: pygame.Surface) -> None:
    def polygon(color, *points) -> None:
        pygame.draw.polygon(art, color, [(x * FINE, y * FINE) for x, y in points])

    polygon(INK, (4, 3), (28, 3), (17.6, 16), (28, 29), (4, 29), (14.4, 16))
    polygon(WHITE, (6, 4), (26, 4), (16.6, 16), (26, 28), (6, 28), (15.4, 16))
    polygon(UPGRADE_NEXT_GAME, (9.5, 9), (22.5, 9), (16, 16.4))  # the sand
    polygon(UPGRADE_NEXT_GAME, (16, 19), (24, 28), (8, 28))
    for top in (0, 26):
        pygame.draw.rect(art, INK, (2 * FINE, top * FINE, 28 * FINE, 6 * FINE), border_radius=2 * FINE)
        pygame.draw.rect(art, UPGRADE_NEXT_GAME, (3 * FINE, (top + 1) * FINE, 26 * FINE, 4 * FINE), border_radius=FINE)


def _up_arrow(art: pygame.Surface) -> None:
    middle = (16 * FINE, 16 * FINE)
    for radius, color in ((16, INK), (15, WHITE), (13, UPGRADE_WHOLE_RUN_DISC)):
        pygame.draw.circle(art, color, middle, radius * FINE)
    pygame.draw.polygon(art, WHITE, [(x * FINE, y * FINE) for x, y in (
        (16, 5.5), (25, 16), (19.5, 16), (19.5, 25.5), (12.5, 25.5), (12.5, 16), (7, 16))])


@lru_cache(maxsize=32)
def duration_symbol(duration: FootballUpgradeDuration, side: int) -> pygame.Surface:
    """The hourglass or the up arrow, ``side`` pixels square."""
    art = pygame.Surface((32 * FINE, 32 * FINE), pygame.SRCALPHA)
    (_hourglass if duration is FootballUpgradeDuration.TEMPORARY else _up_arrow)(art)
    return shrink(art, (side, side))


def duration_width(duration: FootballUpgradeDuration, font, side: int, words: str | None = None) -> int:
    return side + WORDS_GAP + font.size(words or DURATION_WORDS[duration])[0]


def draw_duration(surface: pygame.Surface, duration: FootballUpgradeDuration, font, container: pygame.Rect, *,
                  side: int, words: str | None = None, **anchor) -> pygame.Rect:
    """The symbol, then its words in its color, placed by ``anchor`` (``midleft``...)."""
    row = pygame.Rect(0, 0, duration_width(duration, font, side, words), side)
    for name, value in anchor.items():
        setattr(row, name, value)
    symbol = duration_symbol(duration, side)
    blit_shrunk(surface, symbol, row)
    blit_text(surface, font, words or DURATION_WORDS[duration], DURATION_COLORS[duration], container,
              midleft=(row.left + side + WORDS_GAP, row.centery))
    return row


__all__ = ["DURATION_COLORS", "DURATION_WORDS", "draw_duration", "duration_symbol", "duration_width"]
