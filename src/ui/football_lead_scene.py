"""The picture on a play or defense call (plan step 24C): the lead player, whole, standing
in front of one thick arrow that tells the four plays apart.

``lead_scene`` draws it at any size, from a pile's small card to the Playbook's. The player
is as big as fits; the arrow is then placed by looking at the player's real outline, so
neither the player nor the position tag hides its tip or its turn (``place_scene``). Finished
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
from src.ui.player_art import (
    PLAIN_HELMET,
    Headwear,
    face_box,
    jersey_colors,
    player_bounds,
    player_head,
    player_shape,
    player_sprite,
    worn_by,
)
from src.ui.style import (
    ARROW_STOP,
    CARD_PASS_ART,
    CARD_PASS_DARK,
    CARD_RUN_ART,
    CARD_RUN_DARK,
    INK,
    SKIN_TONES,
    TIRED_LEAD_SHADE,
)
from src.ui.surfaces import blit_shrunk, opaque_surface, shrink
from src.ui.team_colors import uniform, uniform_colors

EDGE = 3  # the least room between an arrow and the picture's edge
SIDE_ROOM = 2  # ... and beside the player
STEP = 2  # arrows are drawn in 2-pixel steps, like everything else
TIP_SHOWN, TURN_SHOWN, ACROSS_SHOWN = 0.93, 0.80, 0.55  # how much of each must be in sight
SMALLEST_LEAD = 0.5  # a player shrinks to this share of the biggest that fits, at most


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


# -- the arrow ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Arrow:
    """A play's arrow: its corners from tail to tip, and how thick it is. ``stopped`` (a
    defense call) puts a bar across the tip."""

    points: tuple[tuple[int, int], ...]
    thick: int
    stopped: bool = False

    @property
    def upward(self) -> bool:
        return self.points[-1][0] == self.points[-2][0]

    @property
    def tip(self) -> pygame.Rect:
        """The head, with the bar when the play is stopped."""
        x, y = self.points[-1]
        wide, long = 2 * self.thick, head_length(self.thick)
        if self.upward:
            head = pygame.Rect(x - wide // 2, y, wide, long)
        else:
            head = pygame.Rect(x - long, y - wide // 2, long, wide)
        return head.union(self.bar) if self.stopped else head

    @property
    def bar(self) -> pygame.Rect:
        x, y = self.points[-1]
        across, deep = 2 * self.thick + 4, bar_depth(self.thick)
        if self.upward:
            return pygame.Rect(x - across // 2, y - deep, across, deep)
        return pygame.Rect(x, y - across // 2, deep, across)

    def _line(self, start: int, end: int) -> pygame.Rect:
        (x0, y0), (x1, y1) = sorted((self.points[start], self.points[end]))
        half = self.thick // 2
        return pygame.Rect(min(x0, x1) - half, min(y0, y1) - half,
                           abs(x1 - x0) + self.thick, abs(y1 - y0) + self.thick)

    @property
    def turn(self) -> tuple[pygame.Rect, ...]:
        """The corner that tells the play apart: a square and a little of both lines."""
        if len(self.points) == 2:
            return ()
        x, y = self.points[1]
        half, thick = self.thick // 2, self.thick
        if self.upward:  # in from the left, then up
            return (pygame.Rect(x - half - thick, y - half, 2 * thick, thick),
                    pygame.Rect(x - half, y - half - thick, thick, thick))
        return (pygame.Rect(x - half, y - half, 2 * thick, thick),  # up, then right
                pygame.Rect(x - half, y + half, thick, thick))

    @property
    def across(self) -> tuple[pygame.Rect, ...]:
        """The sideways line, which Inside Run has not got."""
        if len(self.points) == 2:
            return ()
        return (self._line(0, 1) if self.upward else self._line(1, 2),)


def head_length(thick: int) -> int:
    return thick + STEP


def bar_depth(thick: int) -> int:
    return max(6, thick * 2 // 3 // STEP * STEP)


def _paint_arrow(surface: pygame.Surface, arrow: Arrow, color) -> None:
    half, long = arrow.thick // 2, head_length(arrow.thick)
    points = list(arrow.points)
    x, y = points[-1]
    points[-1] = (x, y + long - half) if arrow.upward else (x - long + half, y)
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        surface.fill(color, (min(x0, x1) - half, min(y0, y1) - half,
                             abs(x1 - x0) + arrow.thick, abs(y1 - y0) + arrow.thick))
    steps = long // STEP
    for step in range(steps):
        wide = max(STEP, round(arrow.thick * (step + 1) / steps)) * 2 // STEP * STEP
        if arrow.upward:
            surface.fill(color, (x - wide // 2, y + step * STEP, wide, STEP))
        else:
            surface.fill(color, (x - (step + 1) * STEP, y - wide // 2, STEP, wide))
    if arrow.stopped:
        surface.fill(INK, arrow.bar)
        surface.fill(ARROW_STOP, arrow.bar.inflate(-2, -2))


def _thickness(width: int, height: int) -> int:
    return max(4 if height < 40 else 6, min(16, round(min(width / 8, height / 8)) // 2 * 2))


def ground(size: tuple[int, int]) -> int:
    """How far above the picture's bottom the grass ends, the same on every card of a size:
    Outside Run's line runs along under it."""
    return _thickness(*size) * 3 // 4 // STEP * STEP


def _arrows(family: FootballCardFamily, stopped: bool, size: tuple[int, int], tag: pygame.Rect | None):
    """The places a play's arrow may go, the best first."""
    width, height = size
    thick = _thickness(width, height)
    bar = bar_depth(thick) if stopped else 0
    side = thick + (2 if stopped else 0) + EDGE  # from an edge to the middle of a head beside it
    floor = height - thick // 2 - 1
    left, right = 0, width
    if tag is not None and tag.left <= 0:
        left = tag.right + 1
    elif tag is not None:
        right = tag.left - 1

    def arrow(*points) -> Arrow:
        return Arrow(points, thick, stopped)

    if family is FootballCardFamily.INSIDE_RUN:
        middle = width // 2
        for shift in range(0, width // 2, STEP):
            for x in dict.fromkeys((middle + shift, middle - shift)):
                if left + side - EDGE <= x <= right - side + EDGE and side <= x <= width - side:
                    yield arrow((x, height), (x, EDGE + bar))
    elif family is FootballCardFamily.OUTSIDE_RUN:
        x, tip = width - side, EDGE + bar
        if right < width:  # up to the tag, or beside it on a picture with no room under it
            if floor - tag.bottom - 2 - bar >= head_length(thick) + 2 * thick:
                tip += tag.bottom + 2 - EDGE
            else:
                x = right - side + EDGE
        yield arrow((width // 5, floor), (x, floor), (x, tip))
    elif family is FootballCardFamily.SHORT_PASS:
        x = EDGE + thick // 2
        deepest = 2 * side + thick  # always clearly lower than the deep pass's
        for y in range(height * 7 // 10, deepest, -STEP) or (height * 7 // 10,):
            under = tag is None or tag.left <= 0 or y - thick - 2 >= tag.bottom
            yield arrow((x, height), (x, y), (width - EDGE - bar if under else right - 1 - bar, y))
    else:
        y = side
        for x in range(left + 1 + thick // 2, left + width // 3, STEP):
            yield arrow((x, height), (x, y), (right - (EDGE if right == width else 1) - bar, y))


# -- putting them together ------------------------------------------------------------------


@dataclass(frozen=True)
class ScenePlan:
    """Where a picture's player and arrow go."""

    player: pygame.Rect
    arrow: Arrow
    shown: float  # 1 when enough of the arrow's tip, turn, and sideways line is in sight


def _seen(mask: pygame.Mask, at: tuple[int, int], boxes: tuple[pygame.Rect, ...], tag: pygame.Rect | None) -> float:
    """How much of ``boxes`` neither the player (``mask`` at ``at``) nor the tag covers."""
    area = covered = 0
    for box in boxes:
        area += box.width * box.height
        covered += mask.overlap_area(pygame.Mask(box.size, fill=True), (box.left - at[0], box.top - at[1]))
        if tag is not None:
            both = box.clip(tag)
            covered += both.width * both.height
    return 1 - covered / area if area else 1.0


@lru_cache(maxsize=1024)
def _outline(asset_key: str, size: tuple[int, int]) -> pygame.Mask:
    # Every head at once: the picture is laid out the same whoever is on it.
    shape = player_shape(asset_key)
    sprite = shape.subsurface(player_bounds(asset_key))
    # Only its alpha counts, which ``shrink`` leaves the same (and this is faster).
    return pygame.mask.from_surface(pygame.transform.smoothscale(sprite, size), 90)


def _best(family, stopped, size, tag, asset_key, scale) -> ScenePlan | None:
    """The best place for one play's player and arrow at a size."""
    sprite = player_bounds(asset_key).size
    who = pygame.Rect(0, 0, max(1, round(sprite[0] * scale)), max(1, round(sprite[1] * scale)))
    who.bottom = size[1] - ground(size)
    mask = _outline(asset_key, who.size)
    slack = max(0, (size[0] - who.width) // 2 - SIDE_ROOM + 1)
    face = face_box(asset_key, scale)
    best = None
    for shift in range(0, slack + 1, 2):
        for side in dict.fromkeys((shift, -shift)):
            who.centerx = size[0] // 2 + side
            if tag is not None and face.move(who.topleft).colliderect(tag):
                continue
            for arrow in _arrows(family, stopped, size, tag):
                shown = 1.0
                for boxes, least in (((arrow.tip,), TIP_SHOWN), (arrow.turn, TURN_SHOWN),
                                     (arrow.across, ACROSS_SHOWN)):
                    shown = min(shown, _seen(mask, who.topleft, boxes, tag) / least)
                    if best is not None and shown <= best.shown:
                        break
                else:
                    if shown >= 1:
                        return ScenePlan(who.copy(), arrow, 1.0)
                if best is None or shown > best.shown:
                    best = ScenePlan(who.copy(), arrow, shown)
    return best


@lru_cache(maxsize=1024)
def _plans(asset_key: str, stopped: bool, size: tuple[int, int], tag: tuple[int, int, int, int] | None):
    """All four plays with one lead: the player is the same size on each."""
    corner = pygame.Rect(tag) if tag is not None else None
    sprite = player_bounds(asset_key).size
    biggest = min((size[0] - 2 * SIDE_ROOM) / sprite[0], (size[1] - ground(size) - EDGE) / sprite[1])
    fallback = None
    share = 1.0
    while share >= SMALLEST_LEAD:
        plans = {}
        for family in FootballCardFamily:
            plan = _best(family, stopped, size, corner, asset_key, biggest * share)
            if plan is None:
                break
            plans[family] = plan
            if plan.shown < 1 and fallback is not None and plan.shown <= fallback[0]:
                break
        else:
            worst = min(plan.shown for plan in plans.values())
            if worst >= 1:
                return plans
            if fallback is None or worst > fallback[0]:
                fallback = worst, plans
        share -= 0.04
    assert fallback is not None, (asset_key, stopped, size, tag)
    return fallback[1]


def place_scene(family: FootballCardFamily, asset_key: str, size: tuple[int, int], *, stopped: bool = False,
                tag: pygame.Rect | None = None) -> ScenePlan:
    """Where the player and the arrow stand in a picture of ``size``, clear of ``tag``."""
    return _plans(asset_key, stopped, tuple(size), tuple(tag) if tag is not None else None)[family]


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


def scene_colors(family: FootballCardFamily) -> tuple[pygame.Color, pygame.Color]:
    """The picture's background and its arrow: the run or pass color, dark and bright."""
    return (CARD_RUN_DARK, CARD_RUN_ART) if family.is_run else (CARD_PASS_DARK, CARD_PASS_ART)


@lru_cache(maxsize=512)
def lead_scene(family: FootballCardFamily, look: LeadLook, size: tuple[int, int], stopped: bool = False,
               tag: tuple[int, int, int, int] | None = None, tired: bool = False) -> pygame.Surface:
    """The finished picture (cached and shared). A ``tired`` player is dimmed. Nothing is
    drawn around the player: the art's own dark outline stands out on both arrows."""
    plan = place_scene(family, look.asset_key, size, stopped=stopped,
                       tag=pygame.Rect(tag) if tag is not None else None)
    dark, bright = scene_colors(family)
    scene = opaque_surface(size)
    scene.fill(dark)
    _paint_arrow(scene, plan.arrow, bright)
    sprite = player_sprite(look.asset_key, look.primary, look.secondary, look.skin, look.wear)
    player = shrink(sprite, plan.player.size)
    if tired:
        player = _dimmed(player)
    blit_shrunk(scene, player, plan.player)
    return scene


@lru_cache(maxsize=64)
def arrow_picture(family: FootballCardFamily, stopped: bool, size: tuple[int, int]) -> pygame.Surface:
    """A play's arrow alone, for a card that stands for no one player (cached, shared)."""
    dark, bright = scene_colors(family)
    picture = opaque_surface(size)
    picture.fill(dark)
    _paint_arrow(picture, next(iter(_arrows(family, stopped, size, None))), bright)
    return picture
