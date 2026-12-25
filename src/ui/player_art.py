"""The pixel players: a uniform in the team's colors under a perk's own head, or a helmet.

``worn_by`` says which: a drafted player shows his perk's head, and a Transfer a helmet with his
tier's stripe. ``PLAIN_HELMET`` is for a player whose perk must not show (every rival defender) or
who has none.

``scripts/process_perk_heads.py`` draws every picture ahead of time, all on one canvas and already
facing the right way: a bare-headed body for each pose, and what each head or helmet puts on it.
The team's colors are added here (``_colored``).
"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pygame

from src.engine.football_appearance import FootballPlayerAppearance
from src.engine.football_enums import FootballPlayerPerkKind, FootballTransferTier
from src.engine.football_roster import FootballPlayer
from src.ui.perk_heads import HEAD_SKIN
from src.ui.surfaces import blit_shrunk, shrink
from src.ui.team_colors import uniform

_ASSET_DIR = Path(__file__).parent / "assets" / "players"
Color = tuple[int, int, int]

# Offense faces right and defense faces left, on both teams.
_LEFT_FACING = frozenset({"defensive_line", "linebacker", "cornerback", "defensive_back", "heisman_left"})
_CLOSE_UP = "close_up"  # the safety's plain shoulders facing right: every close-up on offense
_POSES = 11  # eight positions, the two highlighted poses, and the close-up
_WEARS = 13  # a side's ten heads and the three helmets

CANVAS = (365, 428)


@dataclass(frozen=True)
class Headwear:
    """What is on a player's shoulders: a perk's bare head, or a helmet (a Transfer's when
    ``transfer`` is set)."""

    head: FootballPlayerPerkKind | None = None
    transfer: FootballTransferTier | None = None


PLAIN_HELMET = Headwear()


def worn_by(player: FootballPlayer) -> Headwear:
    """A player's head, always read from who he is now, so nothing about it is saved."""
    if player.transfer is not None:
        return Headwear(transfer=player.transfer)
    return Headwear(player.perks[0]) if player.perks else PLAIN_HELMET


def faces_left(asset_key: str) -> bool:
    return asset_key in _LEFT_FACING


def highlighted_pose(asset_key: str) -> str:
    """The stiff-arm sprite for a highlighted player, facing the way they always do."""
    return "heisman_left" if faces_left(asset_key) else "heisman"


# -- the pictures ----------------------------------------------------------------------------


@dataclass(frozen=True)
class _Picture:
    """A trimmed picture, its place on the canvas, and where the main color, second color, and
    skin tone go in it: a gray mask each (None where there is none), whose 255 is twice the color."""

    base: pygame.Surface
    place: tuple[int, int]
    masks: tuple[pygame.Surface | None, ...]


def _load(name: str) -> _Picture:
    base = pygame.image.load(_ASSET_DIR / f"{name}.png")
    box = base.get_bounding_rect()
    base = base.subsurface(box).copy()
    path = _ASSET_DIR / f"{name}_tint.png"
    if not path.exists():
        return _Picture(base, box.topleft, (None, None, None))
    tint = pygame.image.tobytes(pygame.image.load(path).subsurface(box), "RGB")
    masks = []
    for channel in range(3):
        levels = tint[channel::3]
        if not any(levels):
            masks.append(None)
            continue
        gray = bytearray(b"\xff" * (4 * len(levels)))
        gray[0::4] = gray[1::4] = gray[2::4] = levels
        mask = pygame.Surface(box.size, pygame.SRCALPHA)
        mask.blit(pygame.image.frombuffer(bytes(gray), box.size, "RGBA"), (0, 0))
        masks.append(mask)
    return _Picture(base, box.topleft, tuple(masks))


@lru_cache(maxsize=_POSES)
def _body(asset_key: str) -> _Picture:
    return _load(asset_key)


@lru_cache(maxsize=_POSES * _WEARS)
def _worn(asset_key: str, wear: Headwear) -> _Picture:
    """The head or helmet on this body, with its neck, collar, and shadow, and the hands in front."""
    name = wear.head.value if wear.head is not None else wear.transfer.value if wear.transfer is not None else "plain"
    return _load(f"{asset_key}-{name}")


def _paint(target: pygame.Surface, area: pygame.Rect, picture: _Picture, colors: tuple[Color, Color, Color]) -> None:
    """Add the part of the picture inside ``area`` of the canvas, in a team's colors, to ``target``."""
    place = picture.base.get_rect(topleft=picture.place)
    seen = place.clip(area)
    if not seen:
        return
    part = seen.move(-place.left, -place.top)
    base = picture.base.subsurface(part)
    if any(picture.masks):
        base = base.copy()
        for mask, color in zip(picture.masks, colors):
            if mask is not None:
                tint = mask.subsurface(part).copy()
                tint.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
                for _half in range(2):
                    base.blit(tint, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    target.blit(base, (seen.left - area.left, seen.top - area.top))


def _dressed(primary: Color, secondary: Color, skin: Color, asset_key: str, wear: Headwear,
             area: pygame.Rect) -> pygame.Surface:
    """The finished player, only the part inside ``area`` of the canvas."""
    colors = (primary, secondary, skin if wear.head is None else HEAD_SKIN[wear.head])
    sprite = pygame.Surface(area.size, pygame.SRCALPHA)
    for picture in (_body(asset_key), _worn(asset_key, wear)):
        _paint(sprite, area, picture, colors)
    return sprite


@lru_cache(maxsize=64)
def _player(primary: Color, secondary: Color, skin: Color, asset_key: str, wear: Headwear) -> pygame.Surface:
    """The whole finished player on the shared canvas (never draw onto it)."""
    return _dressed(primary, secondary, skin, asset_key, wear, pygame.Rect((0, 0), CANVAS))


def jersey_colors(appearance: FootballPlayerAppearance):
    """The two colors a player wears: the user's current team's (whatever was saved with
    the player), else the appearance's own."""
    return uniform() or (appearance.primary, appearance.secondary)


# -- where things are ------------------------------------------------------------------------

# Each face on the canvas, crown to chin and ear to nose, bare or in a helmet. The script prints
# these: a changed pose needs its new ones.
_FACES = {
    "quarterback": (144, 53, 94, 113), "running_back": (139, 48, 94, 113), "wide_receiver": (129, 53, 94, 113),
    "lineman": (184, 105, 107, 124), "defensive_line": (69, 90, 107, 124), "linebacker": (113, 52, 98, 116),
    "cornerback": (99, 51, 100, 118), "defensive_back": (129, 48, 94, 113), "heisman": (139, 48, 94, 113),
    "heisman_left": (114, 48, 94, 113), "close_up": (139, 48, 94, 113),
}


@lru_cache(maxsize=_POSES)
def player_shape(asset_key: str) -> pygame.Surface:
    """Everything any player at this position may cover, whatever his head: pictures are laid
    out around it, so a tall mohawk is never cut off and never makes one body smaller."""
    return pygame.image.load(_ASSET_DIR / f"{asset_key}-shape.png")


@lru_cache(maxsize=_POSES)
def player_bounds(asset_key: str) -> pygame.Rect:
    """The part of the canvas ``player_shape`` uses."""
    return player_shape(asset_key).get_bounding_rect(16)


def player_sprite(asset_key: str, primary, secondary, skin, wear: Headwear = PLAIN_HELMET) -> pygame.Surface:
    """The player cut to ``player_shape``, feet on the bottom edge: the same size whatever
    the head (shared: never draw onto it)."""
    return _player(primary, secondary, skin, asset_key, wear).subsurface(player_bounds(asset_key))


def _face(asset_key: str) -> pygame.Rect:
    """The face on the canvas with room for a helmet's mask and star."""
    return pygame.Rect(_FACES[asset_key]).inflate(16, 8)


def face_box(asset_key: str, scale: float) -> pygame.Rect:
    """Where the face or helmet is on ``player_sprite`` drawn at ``scale``."""
    face, bounds = _face(asset_key), player_bounds(asset_key)
    return pygame.Rect(round((face.left - bounds.left) * scale), round((face.top - bounds.top) * scale),
                       round(face.width * scale), round(face.height * scale))


# -- drawing -----------------------------------------------------------------------------------

# What ``draw_draft_player`` fits into its box: all of every player in every pose.
FRAME = pygame.Rect(13, 1, 332, 425)


def draft_player_place(rect: pygame.Rect) -> tuple[pygame.Rect, float]:
    """Where ``FRAME`` goes in ``rect``, and its scale: the same for every player."""
    scale = min(rect.width / FRAME.width, rect.height / FRAME.height)
    place = pygame.Rect(0, 0, max(1, round(FRAME.width * scale)), max(1, round(FRAME.height * scale)))
    place.center = rect.center
    return place, scale


def draft_face_box(rect: pygame.Rect, asset_key: str) -> pygame.Rect:
    """Where ``draw_draft_player`` puts the face or helmet."""
    place, scale = draft_player_place(rect)
    face = _face(asset_key)
    return pygame.Rect(round(place.left + (face.left - FRAME.left) * scale),
                       round(place.top + (face.top - FRAME.top) * scale),
                       round(face.width * scale), round(face.height * scale))


def draw_draft_player(
    surface: pygame.Surface,
    rect: pygame.Rect,
    appearance: FootballPlayerAppearance,
    active: bool = False,
    wear: Headwear = PLAIN_HELMET,
) -> None:
    """The whole pixel player, as big as ``rect`` allows any player to be."""
    asset_key = highlighted_pose(appearance.asset_key) if active else appearance.asset_key
    place, _scale = draft_player_place(rect)
    blit_shrunk(surface, _draft_player(*jersey_colors(appearance), appearance.skin, asset_key, wear, place.size), place)


@lru_cache(maxsize=64)
def _draft_player(primary, secondary, skin, asset_key: str, wear: Headwear, size: tuple[int, int]) -> pygame.Surface:
    return shrink(_player(primary, secondary, skin, asset_key, wear).subsurface(FRAME), size)


def player_head(appearance: FootballPlayerAppearance, width: int, wear: Headwear = PLAIN_HELMET,
                *, rival: bool = False) -> pygame.Surface:
    """The player's head and shoulders cropped from the full sprite, ``width`` wide
    (the shop's position tiles, the match's perk badges). A ``rival`` wears the
    appearance's own colors, not the user's. Draw it with ``blit_shrunk``."""
    colors = (appearance.primary, appearance.secondary) if rival else jersey_colors(appearance)
    return _player_head(*colors, appearance.skin, appearance.asset_key, max(1, width), wear)


HEAD_CROP = 164  # a close-up: the whole face or helmet and most of the tallest hair
_UNDER_CHIN = 16


@lru_cache(maxsize=64)
def _player_head(primary, secondary, skin, asset_key: str, width: int, wear: Headwear) -> pygame.Surface:
    # Always on the same plain shoulders: no hand or ball gets into the picture.
    asset_key = "defensive_back" if faces_left(asset_key) else _CLOSE_UP
    face = pygame.Rect(_FACES[asset_key])
    crop = pygame.Rect(0, 0, HEAD_CROP, HEAD_CROP)
    crop.midbottom = (face.centerx, face.bottom + _UNDER_CHIN)
    return shrink(_dressed(primary, secondary, skin, asset_key, wear, crop), (width, width))
