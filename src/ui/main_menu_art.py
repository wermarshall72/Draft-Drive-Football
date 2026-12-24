"""The main menu's backdrop: a night game seen from the field, with the end zone in the
team's color, goalposts, a packed crowd in both team colors, light towers, the legs of
the big screen (the menu's YOUR PROGRAM box), and the team's helmet large on the right.

Everything is drawn on a ``DOT``-scaled grid (640x360 dots for the 1280x720 canvas) and
enlarged by a whole number without smoothing, so every dot stays crisp.
``draw_menu_field`` draws the still scene, built once per team and cached.
``draw_menu_motion`` puts the only moving pieces on top: a few groups of fans that bob
up one dot in turn, and the ribbons on the goalposts. The pattern is fixed.

``_tinted_helmet`` (the helmet sprite in a team color) is shared with the Settings
helmet and the match scoreboard.
"""

from functools import lru_cache
import logging
from math import ceil
from pathlib import Path

import pygame

from src.ui import pixel
from src.ui.pixel_font import luminance
from src.ui.style import (
    INK,
    MENU_ART_HELMET_SHADE,
    MENU_ART_HIGHLIGHT,
    MENU_CROWD_PLAIN,
    MENU_FIELD_LINE,
    MENU_GOALPOST,
    MENU_GOALPOST_WHITE,
    MENU_LAMP,
    MENU_SEATS,
    MENU_SEATS_EMPTY,
    MENU_SKY,
    MENU_STEEL,
    TURF_BACK,
    TURF_BACK_LINE,
    WHITE,
)
from src.ui.surfaces import opaque_surface
from src.ui.team_colors import at_luminance, team_colors

_ASSET_DIR = Path(__file__).parent / "assets"
_LOG = logging.getLogger(__name__)

DOT = pixel.DOT
ART_SIZE = (640, 360)  # in dots: the 1280x720 canvas at ``DOT`` pixels a dot
HELMET_POS = (436, 190)  # the helmet sprite's top-left, in dots

# The scene's places, in dots.
STANDS_TOP, WALL_TOP, FIELD_TOP = 126, 206, 214
END_ZONE = pygame.Rect(0, FIELD_TOP + 8, 640, 42)
POST_X, POST_TOP = 330, 86  # the goalposts' middle and top
GOALPOSTS = (  # two uprights, the crossbar, the stem
    pygame.Rect(POST_X - 38, POST_TOP, 3, 74), pygame.Rect(POST_X + 36, POST_TOP, 3, 74),
    pygame.Rect(POST_X - 38, POST_TOP + 72, 77, 3), pygame.Rect(POST_X - 1, POST_TOP + 74, 4, 60),
)
RIBBONS = ((POST_X - 34, POST_TOP + 1), (POST_X + 40, POST_TOP + 1))  # each one's top-left
RIBBON_SIZE = (8, 3)
TOWERS = (408, 620)
# The big screen's legs start inside the YOUR PROGRAM box, which is drawn over them, so
# they meet its bottom edge however tall it is.
SCREEN_LEGS = (456, 586)
SCREEN_LEG_TOP, SCREEN_LEG_WIDTH = 30, 6
VANISH_X = 400  # the yard lines fan out from here

# Movement: the picture changes once a step.
STEP_MS = 250
CROWD_GROUPS = 4
CROWD_STEPS = 2  # how many steps a group stays up
MOTION_STEPS = CROWD_GROUPS * CROWD_STEPS  # then it repeats
_RIBBON_WAVE = (0, 1, 0, -1)
_CLEAR = pygame.Color(1, 2, 3)  # the see-through color of a crowd group's picture


def _blend(first, second, amount: float) -> pygame.Color:
    return pygame.Color(*(round(a + (b - a) * amount) for a, b in zip(first[:3], second[:3])))


# -- the helmet sprite (shared) ----------------------------------------------------------

@lru_cache(maxsize=1)
def _helmet_layers() -> tuple[pygame.Surface, pygame.Surface]:
    base = pygame.image.load(_ASSET_DIR / "menu_helmet_base.png")
    shell = pygame.image.load(_ASSET_DIR / "menu_helmet_shell.png")
    if base.get_size() != shell.get_size():
        raise ValueError("Menu helmet layers have different sizes.")
    return base, shell


@lru_cache(maxsize=1)
def _shell_dots() -> tuple[tuple[tuple[int, int], int, int], ...]:
    """(position, intensity, alpha) of each shell pixel, read once for every color."""
    shell = _helmet_layers()[1]
    dots = []
    for y in range(shell.get_height()):
        for x in range(shell.get_width()):
            intensity, _, _, alpha = shell.get_at((x, y))
            if alpha:
                dots.append(((x, y), intensity, alpha))
    return tuple(dots)


@lru_cache(maxsize=32)
def _tinted_helmet(primary_rgb: tuple[int, int, int]) -> pygame.Surface:
    """The helmet sprite with its shell in ``primary_rgb`` (one sprite pixel a dot)."""
    sprite = _helmet_layers()[0].copy()
    primary = pygame.Color(*primary_rgb)
    shade, highlight = pygame.Color(MENU_ART_HELMET_SHADE), pygame.Color(MENU_ART_HIGHLIGHT)
    colors = [  # one per intensity, so no pixel mixes its own
        _blend(shade, primary, intensity / 201)[:3] if intensity <= 201
        else _blend(primary, highlight, min(0.55, (intensity - 201) / 115))[:3]
        for intensity in range(256)
    ]
    for position, intensity, alpha in _shell_dots():
        sprite.set_at(position, (*colors[intensity], alpha))
    return sprite


# -- the scene ---------------------------------------------------------------------------

def _apart(first, second) -> int:
    return sum(abs(a - b) for a, b in zip(first[:3], second[:3]))


def crowd_colors(primary, secondary) -> tuple[pygame.Color, pygame.Color]:
    """The two team colors as the crowd, wall, and ribbons wear them: dark ones lifted so
    they show at night, and a second color too close to the first made lighter."""
    first = team_colors(primary).base
    second = at_luminance(secondary, 0.15, 1.0)
    if _apart(first, second) < 120:
        lighter = (luminance(first) + 0.05) * 1.9 - 0.05
        second = (at_luminance(second, lighter, 1.0) if lighter <= 0.9
                  else at_luminance(second, 0.0, (luminance(first) + 0.05) / 1.9 - 0.05))
    return first, second


def end_zone_colors(primary) -> tuple[pygame.Color, pygame.Color]:
    """The end zone and its diagonal stripes: the main color, a dark one lifted."""
    primary = pygame.Color(*primary[:3])
    zone = _blend(primary, team_colors(primary).base, 0.35)
    return zone, _blend(zone, INK if luminance(zone) > 0.55 else WHITE, 0.16)


def goalpost_color(primary) -> pygame.Color:
    """Yellow, or white in front of a yellow, gold, or orange team's crowd and end zone."""
    close = min(_apart(primary, MENU_GOALPOST), _apart(team_colors(primary).base, MENU_GOALPOST))
    return MENU_GOALPOST_WHITE if close < 190 else MENU_GOALPOST


def _dither(art: pygame.Surface, color, box: pygame.Rect, phase: int = 0) -> None:
    for y in range(box.top, box.bottom):
        for x in range(box.left + (y + phase) % 2, box.right, 2):
            art.set_at((x, y), color)


def _light_tower(art: pygame.Surface, x: int) -> None:
    sky = MENU_SKY[0]
    bank = pygame.Rect(x - 18, 66, 36, 22)
    _dither(art, _blend(sky, WHITE, 0.10), bank.inflate(30, 26), 1)
    _dither(art, _blend(sky, WHITE, 0.22), bank.inflate(12, 10))
    art.fill(INK, (x - 2, bank.bottom, 5, STANDS_TOP - bank.bottom))
    art.fill(MENU_STEEL, (x - 1, bank.bottom, 3, STANDS_TOP - bank.bottom))
    art.fill(INK, bank)
    for row in range(3):
        for column in range(5):
            lamp = pygame.Rect(bank.x + 3 + column * 6 + row % 2, bank.y + 3 + row * 6, 5, 5)
            art.fill(MENU_LAMP, lamp)
            art.fill(WHITE, lamp.inflate(-2, -2))


def _fans(first: pygame.Color, second: pygame.Color):
    """((x, y), color, group) of every filled seat; ``group`` is None for a fan who
    stays seated."""
    mix = (first, second, first, MENU_SEATS_EMPTY, second, first, MENU_CROWD_PLAIN, first)
    for row, y in enumerate(range(STANDS_TOP + 6, WALL_TOP - 3, 4)):
        for column, x in enumerate(range(2 + row % 2 * 2, ART_SIZE[0] - 1, 4)):
            seat = (column * 37 + row * 73 + column * row * 11) % 23
            if seat < 5:
                continue
            color = mix[(column * 3 + row * 5 + seat) % len(mix)]
            pick = (column * 29 + row * 47 + column * row * 7) % 61
            group = pick % CROWD_GROUPS if pick < 16 and color != MENU_SEATS_EMPTY else None
            yield (x, y), color, group


def _stands(art: pygame.Surface, first: pygame.Color, second: pygame.Color) -> None:
    """Two tiers packed with fans, aisles, rails, and the wall in both colors."""
    width = ART_SIZE[0]
    art.fill(MENU_SEATS, (0, STANDS_TOP, width, WALL_TOP - STANDS_TOP))
    art.fill(MENU_STEEL, (0, STANDS_TOP, width, 2))
    for position, color, _group in _fans(first, second):
        art.fill(color, (position, (2, 2)))
    for x in range(40, width, 88):
        art.fill(MENU_SKY[1], (x, STANDS_TOP + 2, 4, WALL_TOP - STANDS_TOP - 2))
        for y in range(STANDS_TOP + 6, WALL_TOP, 6):
            art.fill(MENU_SEATS_EMPTY, (x, y, 4, 1))
    middle = (STANDS_TOP + WALL_TOP) // 2
    art.fill(INK, (0, middle, width, 1))
    art.fill(MENU_STEEL, (0, middle + 1, width, 2))
    art.fill(INK, (0, WALL_TOP, width, 1))
    art.fill(first, (0, WALL_TOP + 1, width, 5))
    art.fill(second, (0, WALL_TOP + 6, width, 2))


def _field(art: pygame.Surface) -> None:
    """The turf every screen shares, in perspective: its stripes and yard lines fan
    out toward the viewer."""
    width, height = ART_SIZE
    for y in range(FIELD_TOP, height):
        spread = 1 + (y - FIELD_TOP) / 60
        stripe = 40 * spread
        index = int(-VANISH_X // stripe)
        while (left := ceil(VANISH_X + index * stripe)) < width:
            right = ceil(VANISH_X + (index + 1) * stripe)
            art.fill(TURF_BACK[index % 2], (max(0, left), y, right - max(0, left), 1))
            index += 1
        for line in range(-800, 900, 80):
            x = round(VANISH_X + line * spread)
            art.fill(MENU_FIELD_LINE if y > FIELD_TOP + 14 else TURF_BACK_LINE,
                     (x, y, 2 if y > FIELD_TOP + 50 else 1, 1))
    hash_color = _blend(TURF_BACK[0], MENU_FIELD_LINE, 0.5)
    y = FIELD_TOP + 62
    for line in range(-800, 900, 16):
        art.fill(hash_color, (round(VANISH_X + line * (1 + (y - FIELD_TOP) / 60)), y, 1, 5))


def _end_zone(art: pygame.Surface, primary: pygame.Color) -> None:
    zone, stripe = end_zone_colors(primary)
    art.fill(zone, END_ZONE)
    for y in range(END_ZONE.top, END_ZONE.bottom):
        for x in range(9 - (y - FIELD_TOP) % 18, END_ZONE.right, 18):
            art.fill(stripe, (x, y, 9, 1))
    art.fill(WHITE, (0, END_ZONE.top - 2, END_ZONE.width, 2))
    art.fill(WHITE, (0, END_ZONE.bottom, END_ZONE.width, 3))


def _goalposts(art: pygame.Surface, color: pygame.Color) -> None:
    for piece in GOALPOSTS:
        art.fill(INK, piece.inflate(2, 2))
    for piece in GOALPOSTS:
        art.fill(color, piece)


def _helmet(art: pygame.Surface, primary: pygame.Color, secondary: pygame.Color,
            letter: str) -> None:
    """The team's helmet standing on the field, with its initial in the secondary color."""
    from src.ui import team_helmet  # it imports this module

    left, top = HELMET_POS
    shadow = pygame.Rect(left + 4, top + 122, 172, 12)
    for y in range(shadow.top, shadow.bottom):
        inset = abs(y - shadow.centery) * 7
        for x in range(shadow.left + inset + y % 2, shadow.right - inset, 2):
            art.set_at((x, y), INK)
    try:
        sprite = _tinted_helmet(tuple(primary[:3]))
    except (OSError, pygame.error, ValueError) as error:
        _LOG.warning("Could not load menu helmet artwork: %s", error)
        helmet = _fallback_helmet(art, primary)
        fallback = True
    else:
        bounds = sprite.get_bounding_rect()
        art.blit(sprite, (left, top))
        helmet = bounds.move(left, top)
        fallback = False
    if letter:
        size, box = team_helmet._letter_fit(letter, helmet, fallback)
        art.blit(team_helmet.outlined_letter(letter, size, tuple(secondary[:3])), box)


def _fallback_helmet(art: pygame.Surface, primary: pygame.Color) -> pygame.Rect:
    """A plain pixel helmet when the sprite can't load: a shell, ear hole, and facemask."""
    left, top = HELMET_POS
    shell = pygame.Rect(left + 10, top + 6, 140, 118)
    pygame.draw.ellipse(art, INK, shell)
    pygame.draw.ellipse(art, primary, shell.inflate(-6, -6))
    pygame.draw.ellipse(art, _blend(primary, WHITE, 0.35), (shell.left + 22, shell.top + 14, 50, 18))
    pygame.draw.circle(art, INK, (shell.centerx + 8, shell.centery + 20), 8)
    for y in (shell.centery + 4, shell.centery + 24, shell.centery + 44):
        art.fill(INK, (shell.right - 30, y - 1, 64, 6))
        art.fill(WHITE, (shell.right - 29, y, 62, 4))
    art.fill(INK, (shell.right + 28, shell.centery + 2, 6, 48))
    art.fill(WHITE, (shell.right + 29, shell.centery + 3, 4, 46))
    return shell


@lru_cache(maxsize=2)
def _scene(primary_rgb: tuple[int, int, int], secondary_rgb: tuple[int, int, int],
           letter: str) -> pygame.Surface:
    """The whole still scene in dots, back to front."""
    primary, secondary = pygame.Color(*primary_rgb), pygame.Color(*secondary_rgb)
    first, second = crowd_colors(primary, secondary)
    art = opaque_surface(ART_SIZE)
    art.fill(MENU_SKY[0])
    art.fill(MENU_SKY[1], (0, 96, ART_SIZE[0], 60))
    _dither(art, MENU_SKY[1], pygame.Rect(0, 70, ART_SIZE[0], 26))
    for x in TOWERS:
        _light_tower(art, x)
    for x in SCREEN_LEGS:
        leg = pygame.Rect(x, SCREEN_LEG_TOP, SCREEN_LEG_WIDTH, STANDS_TOP - SCREEN_LEG_TOP)
        art.fill(INK, leg.inflate(2, 0))
        art.fill(MENU_STEEL, leg)
    _stands(art, first, second)
    _field(art)
    _end_zone(art, primary)
    _goalposts(art, goalpost_color(primary))
    _helmet(art, primary, secondary, letter)
    return art


@lru_cache(maxsize=4)
def _menu_field(size: tuple[int, int], primary_rgb: tuple[int, int, int],
                secondary_rgb: tuple[int, int, int], letter: str) -> pygame.Surface:
    return pygame.transform.scale(_scene(primary_rgb, secondary_rgb, letter), size)


@lru_cache(maxsize=4)
def _crowd_groups(size: tuple[int, int], primary_rgb: tuple[int, int, int],
                  secondary_rgb: tuple[int, int, int], letter: str) -> tuple[pygame.Surface, ...]:
    """One see-through picture of the stands per group, with its fans up one dot. Only
    fans in plain sight are in it, so nothing is drawn over the goalposts or helmet."""
    art = _scene(primary_rgb, secondary_rgb, letter)
    width = ART_SIZE[0]
    groups = [opaque_surface((width, WALL_TOP - STANDS_TOP)) for _ in range(CROWD_GROUPS)]
    for group in groups:
        group.fill(_CLEAR)
    for (x, y), color, group in _fans(*crowd_colors(primary_rgb, secondary_rgb)):
        if group is None:
            continue
        body = [art.get_at((x + dx, y + dy)) for dx in (0, 1) for dy in (0, 1)]
        above = [art.get_at((x + dx, y - 1)) for dx in (0, 1)]
        if any(dot != color for dot in body) or any(dot != MENU_SEATS for dot in above):
            continue
        top = y - STANDS_TOP
        groups[group].fill(MENU_SEATS, (x, top + 1, 2, 1))
        groups[group].fill(color, (x, top - 1, 2, 2))
    scaled = []
    for group in groups:
        picture = pygame.transform.scale(
            group, (size[0], group.get_height() * size[1] // ART_SIZE[1]))
        picture.set_colorkey(_CLEAR, pygame.RLEACCEL)
        scaled.append(picture)
    return tuple(scaled)


def draw_menu_field(surface: pygame.Surface, primary: pygame.Color,
                    secondary: pygame.Color, letter: str = "") -> None:
    """Fill ``surface`` with the still scene (at 1280x720 a whole-number enlargement)."""
    surface.blit(_menu_field(surface.get_size(), tuple(primary[:3]), tuple(secondary[:3]), letter), (0, 0))


def draw_menu_motion(surface: pygame.Surface, primary: pygame.Color,
                     secondary: pygame.Color, letter: str, step: int) -> None:
    """The moving pieces at ``step`` (a count of ``STEP_MS``), over the still scene."""
    size = surface.get_size()
    rgb = tuple(primary[:3]), tuple(secondary[:3])
    across, down = size[0] / ART_SIZE[0], size[1] / ART_SIZE[1]
    group = step // CROWD_STEPS % CROWD_GROUPS
    surface.blit(_crowd_groups(size, *rgb, letter)[group], (0, round(STANDS_TOP * down)))
    color = team_colors(primary).base
    width, height = RIBBON_SIZE
    for left, top in RIBBONS:
        for column in range(0, width, 2):
            # The end tied to the post stays put; a wave runs down the rest.
            lift = _RIBBON_WAVE[(column // 2 - step) % len(_RIBBON_WAVE)] if column else 0
            surface.fill(color, (round((left + column) * across), round((top + lift) * down),
                                 round(2 * across), round(height * down)))
