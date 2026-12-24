"""Team-colored head coach portraits: the staff screen, Depth Chart, player popup, and
Collection."""

from functools import lru_cache
from pathlib import Path

import pygame

_COACH_DIR = Path(__file__).parent / "assets" / "draft_coaches"
# Coach ID -> its portrait, where the picture has a name of its own. The seven coaches drawn
# for plan step 28 share theirs (``scripts/process_coach_portraits.py``).
COACH_PORTRAITS = {
    "run_heavy": "ground_and_pound",
    "many_plays": "option_spread",
    "pass_heavy": "air_raid",
    "same_play": "pro_style",
    "takeaways": "ball_hawk",
    "same_call": "run_stop",
    "run_wall": "pressure_blitz",
    "pass_wall": "coverage",
    "many_calls": "balanced",
}
_GROUND_ROWS = 24  # the bottom of a picture: grass only
_CENTERED = 0.03  # a coach standing this close to a picture's middle is in the middle


@lru_cache(maxsize=32)
def coach_portrait_layers(coach_id: str) -> tuple[pygame.Surface, pygame.Surface]:
    """A coach's portrait and its team-color mask, by coach ID or by the portrait's own name."""
    name = COACH_PORTRAITS.get(coach_id, coach_id)
    return tuple(
        pygame.image.load(_COACH_DIR / f"{name}_{layer}.png")
        for layer in ("base", "primary")
    )


@lru_cache(maxsize=32)
def _standing_offset(coach_id: str) -> float:
    """How far right of the picture's middle the coach stands, as a share of its width:
    not 0 when an arm reaches past the grass."""
    base = coach_portrait_layers(coach_id)[0]
    width, height = base.get_size()
    grass = base.subsurface((0, height - _GROUND_ROWS, width, _GROUND_ROWS)).get_bounding_rect(128)
    offset = grass.centerx / width - 0.5
    return offset if abs(offset) > _CENTERED else 0.0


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
    place = scaled.get_rect(midbottom=rect.midbottom)
    place.x -= round(_standing_offset(coach_id) * size[0])  # everyone's feet in the same spot
    surface.blit(scaled, place.clamp(rect) if place.width <= rect.width else place)

