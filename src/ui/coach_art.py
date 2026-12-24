"""Team-colored head coach portraits: the staff screen, Depth Chart, player popup, and
Collection."""

from functools import lru_cache
from pathlib import Path

import pygame

_COACH_DIR = Path(__file__).parent / "assets" / "draft_coaches"
# Coach ID -> its portrait. The other portraits in the folder (air_raid, pro_style,
# pressure_blitz, coverage, balanced) wait for plan step 28's coaches.
COACH_PORTRAITS = {
    "run_heavy": "ground_and_pound",
    "many_plays": "option_spread",
    "takeaways": "ball_hawk",
    "same_call": "run_stop",
}


@lru_cache(maxsize=9)
def coach_portrait_layers(coach_id: str) -> tuple[pygame.Surface, pygame.Surface]:
    """A coach's portrait and its team-color mask, by coach ID or by the portrait's own name."""
    name = COACH_PORTRAITS.get(coach_id, coach_id)
    return tuple(
        pygame.image.load(_COACH_DIR / f"{name}_{layer}.png")
        for layer in ("base", "primary")
    )


@lru_cache(maxsize=128)
def _colored_coach(coach_id: str, primary: tuple[int, int, int]) -> pygame.Surface:
    base, mask = coach_portrait_layers(coach_id)
    sprite = base.copy()
    # The mask multiplied by the color in place: the same pixels as filling a
    # surface with the color and multiplying the mask onto it, about 9x faster.
    tint = mask.copy()
    tint.fill((*primary, 255), special_flags=pygame.BLEND_RGBA_MULT)
    sprite.blit(tint, (0, 0))
    return sprite


def draw_coach_portrait(
    surface: pygame.Surface, rect: pygame.Rect, coach_id: str, primary: pygame.Color,
) -> None:
    sprite = _colored_coach(coach_id, tuple(primary[:3]))
    scale = min(rect.width / sprite.get_width(), rect.height / sprite.get_height())
    size = (max(1, round(sprite.get_width() * scale)),
            max(1, round(sprite.get_height() * scale)))
    scaled = pygame.transform.scale(sprite, size)
    surface.blit(scaled, scaled.get_rect(midbottom=rect.midbottom))

