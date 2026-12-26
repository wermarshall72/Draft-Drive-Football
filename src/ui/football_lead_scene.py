"""The picture on a play or defense call: the lead player, whole, under the play's symbol
(``play_symbols``), which tells the four plays apart.

``lead_scene`` draws it at any size, from a pile's small card to the Playbook's. The symbol
is at the top left and the position tag at the top right; the player is as big as fits
without touching either, by looking at the player's real outline (``place_scene``). Finished
pictures are cached and shared: never draw onto one.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache

import pygame

from src.engine.football_appearance import POSITION_ART, FootballPlayerAppearance
from src.engine.football_coaches import OFFENSIVE_POSITIONS
from src.engine.football_enums import FootballCardFamily, FootballPosition
from src.engine.football_roster import FootballPlayer
from src.ui.football_ai_team_colors import NEUTRAL_OPPONENT, OpponentColors
from src.ui.play_symbols import card_symbol, dark_color
from src.ui.player_art import (
    PLAIN_HELMET,
    Headwear,
    jersey_colors,
    player_bounds,
    player_head,
    player_shape,
    player_sprite,
    worn_by,
)
from src.ui.style import (
    SKIN_TONES,
    TIRED_LEAD_SHADE,
)
from src.ui.surfaces import blit_shrunk, opaque_surface, shrink
from src.ui.team_colors import uniform, uniform_colors

EDGE = 2  # the least room over the player
SIDE_ROOM = 2  # ... and beside them
SYMBOL_ROOM = 3  # between the symbol and the picture's corner
PLAYER_ROOM = 40  # a lower picture has only the symbol: a player would be too small to know


# -- who is on the card -----------------------------------------------------------------


@dataclass(frozen=True)
class LeadLook:
    """A player as they are drawn: their pose, colors, and head or helmet."""

    asset_key: str
    skin: tuple[int, int, int]
    primary: tuple[int, int, int]
    secondary: tuple[int, int, int]
    wear: Headwear = PLAIN_HELMET


Looks = Mapping[FootballPosition, LeadLook]


def own_look(appearance: FootballPlayerAppearance, wear: Headwear = PLAIN_HELMET) -> LeadLook:
    """One of the user's players, in the user's team's colors."""
    return LeadLook(appearance.asset_key, appearance.skin, *jersey_colors(appearance), wear)


def stand_in(position: FootballPosition, primary, secondary, wear: Headwear = PLAIN_HELMET) -> LeadLook:
    """A player nobody saved a look for (a rival's, the Collection's): their position's
    picture in these team colors, always with the same skin tone."""
    tone = SKIN_TONES[list(FootballPosition).index(position) % len(SKIN_TONES)]
    return LeadLook(POSITION_ART[position], tone,
                    *uniform_colors(tuple(primary)[:3], tuple(secondary)[:3]), wear)


def generic_look(position: FootballPosition) -> LeadLook:
    """A stand-in in the user's colors, for a card drawn with no roster at hand."""
    return stand_in(position, *(uniform() or (NEUTRAL_OPPONENT.primary, NEUTRAL_OPPONENT.secondary)))


def team_looks(players: Mapping[FootballPosition, FootballPlayer],
               appearances: Mapping[FootballPosition, FootballPlayerAppearance],
               ) -> dict[FootballPosition, LeadLook]:
    """The user's players by position: a roster's or a match team's, with their looks."""
    return {position: own_look(look, worn_by(players[position]) if position in players else PLAIN_HELMET)
            for position, look in appearances.items()}


def rival_looks(players: Mapping[FootballPosition, FootballPlayer], colors: OpponentColors) -> dict[FootballPosition, LeadLook]:
    """The rival's eight players, in the rival's colors (``OpponentColors``)."""
    return {position: rival_look(player, colors) for position, player in players.items()}


def rival_look(player: FootballPlayer, colors: OpponentColors) -> LeadLook:
    """One of the rival's players. Every defender wears the same plain helmet, Transfer or
    not: a rival's defense perks are secret, and a face would give them away."""
    wear = worn_by(player) if player.position in OFFENSIVE_POSITIONS else PLAIN_HELMET
    return stand_in(player.position, colors.primary, colors.secondary, wear)


def look_head(look: LeadLook, width: int) -> pygame.Surface:
    """Their head and shoulders, ``width`` pixels wide (draw it with ``blit_shrunk``)."""
    person = FootballPlayerAppearance(look.asset_key, look.skin, look.primary, look.secondary)
    return player_head(person, width, look.wear, rival=True)  # these colors, as they are


# -- where everything goes -------------------------------------------------------------


@dataclass(frozen=True)
class ScenePlan:
    """Where a picture's player and symbol go."""

    player: pygame.Rect | None  # None where there is only room for the symbol
    symbol: pygame.Rect


def ground(size: tuple[int, int]) -> int:
    """How far above the picture's bottom the grass ends, the same on every card of a size."""
    return 2 if size[1] < 60 else 4


def symbol_side(size: tuple[int, int]) -> int:
    """How tall the symbol is on a picture: as readable as its room allows."""
    return max(18, min(56, round(min(size[0] * 0.33, size[1] * 0.4)))) // 2 * 2


def symbol_place(size: tuple[int, int], defense: bool) -> pygame.Rect:
    """The symbol's place: the picture's top left corner, the same for all four plays."""
    if size[1] < PLAYER_ROOM:
        symbol = card_symbol(FootballCardFamily.INSIDE_RUN, defense, size[1] - 2 * SIDE_ROOM)
        return symbol.get_rect(midleft=(2 * SYMBOL_ROOM, size[1] // 2))
    symbol = card_symbol(FootballCardFamily.INSIDE_RUN, defense, symbol_side(size))
    return symbol.get_rect(topleft=(SYMBOL_ROOM, SYMBOL_ROOM))


@lru_cache(maxsize=1024)
def _outline(asset_key: str, size: tuple[int, int]) -> pygame.Mask:
    # Every head at once: the picture is laid out the same whoever is on it.
    shape = player_shape(asset_key)
    sprite = shape.subsurface(player_bounds(asset_key))
    # Only its alpha counts, which ``shrink`` leaves the same (and this is faster).
    return pygame.mask.from_surface(pygame.transform.smoothscale(sprite, size), 30)


@lru_cache(maxsize=1024)
def _plan(asset_key: str, size: tuple[int, int], defense: bool, tag: tuple[int, int, int, int] | None) -> ScenePlan:
    symbol = symbol_place(size, defense)
    if size[1] < PLAYER_ROOM:
        return ScenePlan(None, symbol)
    corners = [symbol.inflate(2, 2)] + ([pygame.Rect(tag)] if tag is not None else [])
    filled = [(pygame.Mask(corner.size, fill=True), corner) for corner in corners]
    sprite = player_bounds(asset_key).size
    feet = size[1] - ground(size)
    biggest = min((size[0] - 2 * SIDE_ROOM) / sprite[0], (feet - EDGE) / sprite[1])
    for step in range(50, 4, -1):  # from the biggest that fits down to a tenth of it
        scale = biggest * step / 50
        who = pygame.Rect(0, 0, max(1, round(sprite[0] * scale)), max(1, round(sprite[1] * scale)))
        who.bottom = feet
        mask = _outline(asset_key, who.size)
        slack = max(0, (size[0] - who.width) // 2 - SIDE_ROOM + 1)
        for shift in sorted(range(-slack, slack + 1), key=abs):
            who.centerx = size[0] // 2 + shift
            if not any(mask.overlap(corner, (at.left - who.left, at.top - who.top)) for corner, at in filled):
                return ScenePlan(who, symbol)
    return ScenePlan(who, symbol)


def place_scene(asset_key: str, size: tuple[int, int], *, defense: bool = False,
                tag: pygame.Rect | None = None) -> ScenePlan:
    """Where the player and the symbol stand in a picture of ``size``: the player as big as
    fits without touching the symbol or ``tag``, the same on all four plays."""
    return _plan(asset_key, tuple(size), defense, tuple(tag) if tag is not None else None)


def _dimmed(player: pygame.Surface) -> pygame.Surface:
    """A TIRED lead: gray and darker. (``grayscale`` damages the alpha of a see-through
    picture, so the player's own is put back.)"""
    alpha = player.copy()
    alpha.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    gray = pygame.transform.grayscale(player)
    gray.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MAX)
    gray.fill(TIRED_LEAD_SHADE, special_flags=pygame.BLEND_RGBA_MULT)
    gray.blit(alpha, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return gray


@lru_cache(maxsize=512)
def lead_scene(family: FootballCardFamily, look: LeadLook, size: tuple[int, int], defense: bool = False,
               tag: tuple[int, int, int, int] | None = None, tired: bool = False) -> pygame.Surface:
    """The finished picture (cached and shared). A ``tired`` player is dimmed. Nothing is
    drawn around the player: the art's own dark outline stands out on both colors."""
    plan = place_scene(look.asset_key, size, defense=defense, tag=pygame.Rect(tag) if tag is not None else None)
    scene = opaque_surface(size)
    scene.fill(dark_color(family))
    if plan.player is not None:
        sprite = player_sprite(look.asset_key, look.primary, look.secondary, look.skin, look.wear)
        player = shrink(sprite, plan.player.size)
        blit_shrunk(scene, _dimmed(player) if tired else player, plan.player)
    blit_shrunk(scene, card_symbol(family, defense, plan.symbol.height), plan.symbol)
    return scene


@lru_cache(maxsize=64)
def symbols_picture(families: tuple[FootballCardFamily, ...], defense: bool, size: tuple[int, int]) -> pygame.Surface:
    """Plays' symbols alone, side by side, for a card that stands for no one player (cached, shared)."""
    picture = opaque_surface(size)
    picture.fill(dark_color(families[0]))
    side = min(size[1] - 8, (size[0] - 4 * (len(families) + 1)) // len(families), 56) // 2 * 2
    for index, family in enumerate(families):
        symbol = card_symbol(family, defense, side)
        center = (size[0] * (2 * index + 1) // (2 * len(families)), size[1] // 2)
        blit_shrunk(picture, symbol, symbol.get_rect(center=center))
    return picture
