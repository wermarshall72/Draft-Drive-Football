"""The main menu's pixel-art backdrop: a night stadium (light towers, flags, a pixel
crowd, the field) under the indigo starfield, with the team's helmet large on the
right in the profile's colors and the team's initial on the shell.

The picture is drawn once per team on a ``DOT``-scaled grid (640x360 dots for the
1280x720 canvas) and enlarged by a whole number without smoothing, so every dot
stays crisp. It is cached by its colors and letter: an idle menu never redraws it.

``_tinted_helmet`` (the helmet sprite in a team color) is shared with the Settings
helmet and the match scoreboard.
"""

from functools import lru_cache
import logging
from pathlib import Path

import pygame

from src.ui import pixel
from src.ui.style import (
    BG0,
    BG1,
    DIM,
    INK,
    MENU_ART_HELMET_SHADE,
    MENU_ART_HIGHLIGHT,
    MENU_ART_LAMP_WARM,
    MENU_ART_TURF,
    MENU_ART_TURF_STRIPE,
    MENU_ART_YARD_LINE,
    MUTED,
    PANEL,
    PANEL_EDGE,
    PANEL_HI,
    PANEL_LO,
    WHITE,
)
from src.ui.team_colors import team_colors

_ASSET_DIR = Path(__file__).parent / "assets"
_LOG = logging.getLogger(__name__)

DOT = pixel.DOT
ART_SIZE = (640, 360)  # in dots: the 1280x720 canvas at ``DOT`` pixels a dot
# The menu's controls sit on the left; the art keeps its stars and towers clear of them.
MENU_BACKDROP = pygame.Rect(0, 0, 576, 720)
HELMET_POS = (436, 190)  # the helmet sprite's top-left, in dots
ROOF_Y = 150  # the stands' roof line, in dots
WALL_Y = 246  # the wall between the stands and the field
FIELD_Y = 254
TOWERS = (334, 604)  # light-tower centers, in dots
FLAGS = (300, 352, 404, 456, 508, 560, 612)
# Stars in the sky, in dots: right of the title, clear of the towers and the badge.
STARS = ((300, 22), (352, 12), (388, 44), (300, 92), (462, 70), (520, 96), (560, 62),
         (410, 118), (476, 122), (372, 126), (628, 112))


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


# -- the scene, in dots ------------------------------------------------------------------

def _dither(art: pygame.Surface, color, box: pygame.Rect, phase: int = 0) -> None:
    """Every other dot of ``box`` in ``color``, checkerboard style."""
    for y in range(box.top, box.bottom):
        for x in range(box.left + (y + phase) % 2, box.right, 2):
            art.set_at((x, y), color)


def _sky(art: pygame.Surface) -> None:
    art.fill(BG0)
    art.fill(BG1, (0, ROOF_Y - 24, ART_SIZE[0], ROOF_Y))
    _dither(art, BG1, pygame.Rect(0, ROOF_Y - 52, ART_SIZE[0], 28))
    for x, y in STARS:
        art.fill(DIM, (x - 1, y, 3, 1))
        art.fill(DIM, (x, y - 1, 1, 3))
        art.set_at((x, y), MUTED)


def _tower(art: pygame.Surface, center: int) -> None:
    """A light tower: a pole up from the roof and a bank of lamps with a dithered glow."""
    bank = pygame.Rect(0, 0, 36, 22)
    bank.midtop = (center, 66)
    _dither(art, PANEL, bank.inflate(28, 24), phase=1)
    _dither(art, PANEL_HI, bank.inflate(12, 10))
    pole = pygame.Rect(center - 2, bank.bottom, 5, ROOF_Y - bank.bottom)
    art.fill(INK, pole)
    art.fill(PANEL_HI, pole.inflate(-2, 0))
    art.fill(PANEL_EDGE, (pole.left + 1, pole.top, 1, pole.height))
    for y in range(pole.top + 6, pole.bottom - 2, 8):  # the ladder rungs
        art.fill(INK, (pole.left + 1, y, 3, 1))
    art.fill(INK, bank)
    art.fill(PANEL_LO, bank.inflate(-2, -2))
    for row in range(3):
        for column in range(5):
            lamp = pygame.Rect(bank.left + 3 + column * 6 + row % 2, bank.top + 3 + row * 6, 5, 5)
            art.fill(MENU_ART_LAMP_WARM, lamp)
            art.fill(WHITE, lamp.inflate(-2, -2))


def _stands(art: pygame.Surface, base: pygame.Color, secondary: pygame.Color) -> None:
    width = ART_SIZE[0]
    art.fill(PANEL_LO, (0, ROOF_Y, width, WALL_Y - ROOF_Y))
    art.fill(PANEL_EDGE, (0, ROOF_Y, width, 2))
    art.fill(PANEL_HI, (0, ROOF_Y + 2, width, 1))
    # The crowd: heads in a fixed pattern (no random stream), a few in the team's colors.
    crowd = (PANEL_HI, PANEL_EDGE, DIM, PANEL_HI, MUTED, base, PANEL_EDGE, secondary, DIM)
    for row, y in enumerate(range(ROOF_Y + 8, WALL_Y - 4, 4)):
        for column, x in enumerate(range(2 + row % 2 * 2, width - 2, 4)):
            pattern = (column * 37 + row * 73 + column * row * 11) % 23
            if pattern < 6:
                continue
            art.fill(crowd[(column * 3 + row * 5 + pattern) % len(crowd)], (x, y, 2, 2))
    for y in (ROOF_Y + 30, ROOF_Y + 62):  # the tier rails
        art.fill(INK, (0, y, width, 1))
        art.fill(PANEL, (0, y + 1, width, 2))
    for x in range(40, width, 96):  # the aisles
        art.fill(PANEL_LO, (x, ROOF_Y + 3, 4, WALL_Y - ROOF_Y - 3))
        for y in range(ROOF_Y + 6, WALL_Y, 6):
            art.fill(PANEL, (x, y, 4, 1))
    for index, x in enumerate(FLAGS):  # flags on the roof in the team's colors
        art.fill(MUTED, (x, ROOF_Y - 16, 1, 16))
        flag = pygame.Rect(x + 1, ROOF_Y - 16, 10, 6)
        art.fill(INK, flag)
        art.fill(base if index % 2 == 0 else secondary, flag.inflate(-2, -2))
    art.fill(INK, (0, WALL_Y, width, 1))
    art.fill(team_colors(base).dark, (0, WALL_Y + 1, width, FIELD_Y - WALL_Y - 1))
    art.fill(PANEL_EDGE, (0, WALL_Y + 1, width, 1))


def _field(art: pygame.Surface) -> None:
    width, height = ART_SIZE
    art.fill(MENU_ART_TURF, (0, FIELD_Y, width, height - FIELD_Y))
    for y in range(FIELD_Y + 6, height, 16):  # mowed stripes
        art.fill(MENU_ART_TURF_STRIPE, (0, y, width, 8))
    _dither(art, BG1, pygame.Rect(0, FIELD_Y, width, 4))  # night falls on the far turf
    # Yard lines fanning out toward the viewer.
    middle = width // 2
    for top in range(-160, width + 160, 64):
        for y in range(FIELD_Y + 2, height):
            spread = 1 + (y - FIELD_Y) / 40
            art.set_at((round(middle + (top - middle) * spread), y), MENU_ART_YARD_LINE)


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


@lru_cache(maxsize=16)
def _stadium(primary_rgb: tuple[int, int, int], secondary_rgb: tuple[int, int, int],
             letter: str) -> pygame.Surface:
    """The whole backdrop at canvas size (``DOT`` pixels a dot)."""
    primary, secondary = pygame.Color(*primary_rgb), pygame.Color(*secondary_rgb)
    art = pygame.Surface(ART_SIZE)
    _sky(art)
    for center in TOWERS:
        _tower(art, center)
    _stands(art, team_colors(primary).base, secondary)
    _field(art)
    _helmet(art, primary, secondary, letter)
    return pygame.transform.scale_by(art, DOT)


def draw_menu_stadium(surface: pygame.Surface, primary: pygame.Color,
                      secondary: pygame.Color, letter: str = "") -> None:
    """Fill ``surface`` with the backdrop (a whole-number enlargement, never smoothed)."""
    art = _stadium(tuple(primary[:3]), tuple(secondary[:3]), letter)
    if art.get_size() != surface.get_size():
        art = pygame.transform.scale(art, surface.get_size())
    surface.blit(art, (0, 0))
