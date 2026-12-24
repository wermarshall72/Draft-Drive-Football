"""Pixel-art draft poses and independently tinted uniform and skin layers."""

from functools import lru_cache
from pathlib import Path

import pygame

from src.ui.style import TRANSFER_GOLD, TRANSFER_VISOR
from src.engine.football_appearance import FootballPlayerAppearance
from src.ui.surfaces import shrink
from src.ui.team_colors import uniform

_ASSET_DIR = Path(__file__).parent / "assets" / "draft_players"

# Offense faces right and defense faces left, on both teams. These sprites are drawn
# facing right in their files and mirrored here, once, as their layers load:
# sprite -> the file it mirrors.
_MIRRORED = {"defensive_back": "defensive_back", "heisman_left": "heisman"}
_LEFT_FACING = frozenset({"defensive_line", "linebacker", "cornerback", "defensive_back"})
_SPRITES = 10  # eight positions and the two highlighted poses


@lru_cache(maxsize=_SPRITES)
def _player_layers(asset_key: str) -> tuple[pygame.Surface, ...]:
    layers = (
        pygame.image.load(_ASSET_DIR / f"{_MIRRORED.get(asset_key, asset_key)}_{layer}.png")
        for layer in ("base", "primary", "secondary", "skin")
    )
    if asset_key in _MIRRORED:
        layers = (pygame.transform.flip(layer, True, False) for layer in layers)
    return tuple(layers)


def faces_left(asset_key: str) -> bool:
    return asset_key in _LEFT_FACING


def highlighted_pose(asset_key: str) -> str:
    """The stiff-arm sprite for a highlighted player, facing the way they always do."""
    return "heisman_left" if faces_left(asset_key) else "heisman"


@lru_cache(maxsize=128)
def _tinted_player(
    primary: tuple[int, int, int],
    secondary: tuple[int, int, int],
    skin: tuple[int, int, int],
    asset_key: str,
) -> pygame.Surface:
    base, *masks = _player_layers(asset_key)
    sprite = base.copy()
    for mask, color in zip(masks, (primary, secondary, skin)):
        # The mask multiplied by the color in place: the same pixels as filling a
        # surface with the color and multiplying the mask onto it, about 9x faster.
        tint = mask.copy()
        tint.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
        sprite.blit(tint, (0, 0))
    return sprite


# Each helmet is an ellipse (center x, center y, x radius, y radius) on the 500x540
# sprite as it is drawn (so already mirrored), measured from the art; tint layers are
# opaque grayscale masks.
_HELMETS = {
    "quarterback": (245, 72, 76, 54),
    "running_back": (240, 72, 80, 54),
    "wide_receiver": (237, 70, 74, 54),
    "lineman": (332, 118, 78, 66),
    "defensive_line": (127, 106, 74, 62),
    "linebacker": (212, 72, 78, 54),
    "cornerback": (174, 72, 78, 54),
    "defensive_back": (257, 72, 78, 54),
    "heisman": (242, 72, 78, 54),
    "heisman_left": (257, 72, 78, 54),
}
_RIM = 8  # about one and a half art pixels on the source


def _in_helmet(asset_key: str, x: int, y: int) -> bool:
    cx, cy, rx, ry = _HELMETS[asset_key]
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0


def _tinted(layer: pygame.Surface, x: int, y: int) -> bool:
    """A tint-mask pixel that is tinted (bright and opaque)."""
    red, _green, _blue, alpha = layer.get_at((x, y))
    return alpha > 127 and red > 127


@lru_cache(maxsize=_SPRITES)
def transfer_gear(asset_key: str) -> pygame.Surface:
    """A same-size overlay with the Transfer gear for one sprite (team colors aside):
    the helmet stripe in gold, a gold rim on the shell, and a dark visor."""
    _base, primary, secondary, skin = _player_layers(asset_key)
    width, height = primary.get_size()
    cx, cy, rx, ry = _HELMETS[asset_key]
    overlay = pygame.Surface((width, height), pygame.SRCALPHA)

    def helmet(x: int, y: int) -> bool:
        return (0 <= x < width and 0 <= y < height and _in_helmet(asset_key, x, y)
                and (_tinted(primary, x, y) or _tinted(secondary, x, y)))

    def face(x: int, y: int) -> bool:
        return 0 <= x < width and 0 <= y < height and _tinted(skin, x, y)

    for y in range(max(0, cy - ry), min(height, cy + ry + 1)):
        for x in range(max(0, cx - rx), min(width, cx + rx + 1)):
            if not _in_helmet(asset_key, x, y):
                continue
            if face(x, y):
                overlay.set_at((x, y), TRANSFER_VISOR)
            elif helmet(x, y) and (_tinted(secondary, x, y) or any(
                not (helmet(x + dx, y + dy) or face(x + dx, y + dy))
                for dx, dy in ((-_RIM, 0), (_RIM, 0), (0, -_RIM))
            )):
                overlay.set_at((x, y), (*TRANSFER_GOLD, 255))
    return overlay


@lru_cache(maxsize=128)
def _transfer_sprite(
    primary: tuple[int, int, int],
    secondary: tuple[int, int, int],
    skin: tuple[int, int, int],
    asset_key: str,
) -> pygame.Surface:
    sprite = _tinted_player(primary, secondary, skin, asset_key).copy()
    sprite.blit(transfer_gear(asset_key), (0, 0))
    return sprite


def jersey_colors(appearance: FootballPlayerAppearance):
    """The two colors a player wears: the user's current team's (whatever was saved with
    the player), else the appearance's own."""
    return uniform() or (appearance.primary, appearance.secondary)


def draw_draft_player(
    surface: pygame.Surface,
    rect: pygame.Rect,
    appearance: FootballPlayerAppearance,
    active: bool = False,
    transfer: bool = False,
) -> None:
    """The pixel player; ``transfer`` adds the Transfer gear (visor, gold trim)."""
    asset_key = highlighted_pose(appearance.asset_key) if active else appearance.asset_key
    sprite = (_transfer_sprite if transfer else _tinted_player)(
        *jersey_colors(appearance), appearance.skin, asset_key,
    )
    scale = min(rect.width / sprite.get_width(), rect.height / sprite.get_height())
    size = (max(1, round(sprite.get_width() * scale)),
            max(1, round(sprite.get_height() * scale)))
    scaled = pygame.transform.scale(sprite, size)
    surface.blit(scaled, scaled.get_rect(center=rect.center))


@lru_cache(maxsize=16)
def _bounds(asset_key: str) -> pygame.Rect:
    """The part of a sprite that has any pixels (the same whatever its colors)."""
    black = (0, 0, 0)
    return _tinted_player(black, black, black, asset_key).get_bounding_rect()


def player_sprite(asset_key: str, primary, secondary, skin, transfer: bool = False) -> pygame.Surface:
    """The whole player with no empty border, feet on the bottom edge (shared: never draw
    onto it)."""
    sprite = (_transfer_sprite if transfer else _tinted_player)(primary, secondary, skin, asset_key)
    return sprite.subsurface(_bounds(asset_key))


def helmet_box(asset_key: str, scale: float) -> pygame.Rect:
    """Where the helmet and face are on ``player_sprite`` drawn at ``scale``."""
    cx, cy, rx, ry = _HELMETS[asset_key]
    bounds = _bounds(asset_key)
    left, top = (cx - rx - bounds.left) * scale, (cy - ry - bounds.top) * scale
    return pygame.Rect(round(left), round(top), round(2 * rx * scale), round(3 * ry * scale))


def player_head(appearance: FootballPlayerAppearance, width: int, transfer: bool = False,
                *, rival: bool = False) -> pygame.Surface:
    """The player's helmet and shoulders cropped from the full sprite, ``width`` wide
    (the shop's position tiles, the match's perk badges). ``transfer`` adds the Transfer
    gear; a ``rival`` wears the appearance's own colors, not the user's. Draw it with
    ``blit_shrunk``."""
    colors = (appearance.primary, appearance.secondary) if rival else jersey_colors(appearance)
    return _player_head(*colors, appearance.skin,
                        appearance.asset_key, max(1, width), transfer)


@lru_cache(maxsize=64)
def _player_head(primary, secondary, skin, asset_key: str, width: int, transfer: bool) -> pygame.Surface:
    sprite = (_transfer_sprite if transfer else _tinted_player)(primary, secondary, skin, asset_key)
    cx, cy, rx, ry = _HELMETS[asset_key]
    side = round(max(rx, ry) * 2.9)
    crop = pygame.Rect(0, 0, side, side)
    crop.center = (cx, cy + round(ry * 0.55))
    crop = crop.clip(sprite.get_rect())
    head = sprite.subsurface(crop)
    return shrink(head, (width, max(1, round(width * crop.height / crop.width))))
