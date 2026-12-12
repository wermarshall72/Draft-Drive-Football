"""Pixel-art drawing shared by every screen (plan step 18): notched boxes, bevel
panels, title strips, hard shadows, meters, key caps, dashed slots, portrait
spotlights, the pixel icons, and the night-field background.

One dot of the mockups (docs/mockups/retro/) is ``DOT`` game pixels. Everything here
draws still pictures: nothing asks the frame clock for frames.
"""

from __future__ import annotations

from functools import lru_cache

import pygame

from src.ui.style import (
    BG0,
    STAR_CLEARANCE,
    BG1,
    CYAN,
    DIM,
    FIELD_YARD_LINE,
    GREEN,
    INK,
    MUTED,
    ORANGE,
    PANEL,
    PANEL_EDGE,
    PANEL_HI,
    PANEL_LO,
    SELECTED_FILL,
    WHITE,
    YELLOW,
    YEL_DK,
)
from src.ui.team_colors import team

DOT = 2
SHADOW = 3 * DOT


# -- boxes ---------------------------------------------------------------------------

def rect(surface: pygame.Surface, color, box, width: int = 0, border_radius: int = 0,
         **corners: int) -> pygame.Rect:
    """``pygame.draw.rect`` with square corners, each missing one notched pixel when
    ``border_radius`` (a style ``RADIUS_n``) is not 0. A ``border_*_radius`` of 0
    keeps that corner whole."""
    box = pygame.Rect(box)
    notch = min(border_radius, box.width // 4, box.height // 4) if border_radius > 0 else 0
    if notch and 0 < width < notch:
        notch = width
    radii = [corners.get(f"border_{name}_radius", border_radius)
             for name in ("top_left", "top_right", "bottom_left", "bottom_right")]
    if notch <= 0 or not any(radii):
        return pygame.draw.rect(surface, color, box, width)
    tl, tr, bl, br = (notch if radius > 0 else 0 for radius in radii)
    thick = width if width > 0 else notch
    left, top, right, bottom = box.left, box.top, box.right, box.bottom
    if width <= 0:
        pygame.draw.rect(surface, color, (left, top + notch, box.width, box.height - 2 * notch))
    else:
        pygame.draw.rect(surface, color, (left, top + tl, thick, box.height - tl - bl))
        pygame.draw.rect(surface, color, (right - thick, top + tr, thick, box.height - tr - br))
    pygame.draw.rect(surface, color, (left + tl, top, box.width - tl - tr, thick))
    pygame.draw.rect(surface, color, (left + bl, bottom - thick, box.width - bl - br, thick))
    return box


def shadow(surface: pygame.Surface, box: pygame.Rect, offset: int = SHADOW) -> None:
    """The hard ink shadow right and down of a panel."""
    rect(surface, INK, box.move(offset, offset), border_radius=DOT)


def bevel(surface: pygame.Surface, box: pygame.Rect, fill=PANEL, border=None, *,
          edge: int = 2 * DOT, high=PANEL_HI, low=PANEL_LO) -> pygame.Rect:
    """The mockups' ``bevel_box``: an ink outline with notched corners, a border, the
    fill, and a light top-left and dark bottom-right line. Returns the inside."""
    box = pygame.Rect(box)
    rect(surface, INK, box, border_radius=DOT)
    pygame.draw.rect(surface, team().dark if border is None else border, box.inflate(-2 * DOT, -2 * DOT))
    inside = box.inflate(-2 * (DOT + edge), -2 * (DOT + edge))
    pygame.draw.rect(surface, fill, inside)
    pygame.draw.rect(surface, high, (inside.left, inside.top, inside.width, DOT))
    pygame.draw.rect(surface, high, (inside.left, inside.top, DOT, inside.height))
    pygame.draw.rect(surface, low, (inside.left, inside.bottom - DOT, inside.width, DOT))
    pygame.draw.rect(surface, low, (inside.right - DOT, inside.top, DOT, inside.height))
    return inside


def panel(surface: pygame.Surface, box: pygame.Rect, *, fill=PANEL, border=None,
          strip: int = 0, strip_color=None, drop: bool = True) -> pygame.Rect:
    """A bevel panel with its shadow, framed in the team color; ``strip`` is the height
    of a title strip across its top, from the panel's top edge."""
    if drop:
        shadow(surface, box)
    inside = bevel(surface, box, fill, border)
    if strip:
        bar = pygame.Rect(inside.left, inside.top, inside.width, box.top + strip - inside.top)
        pygame.draw.rect(surface, team().dark if strip_color is None else strip_color, bar)
    return inside


def small_panel(surface: pygame.Surface, box: pygame.Rect, fill=PANEL_LO, border=PANEL_EDGE,
                offset: int = 2 * DOT) -> pygame.Rect:
    """A thin-framed panel for tooltips and tiles; returns the inside."""
    shadow(surface, box, offset)
    return bevel(surface, box, fill, border, edge=DOT)


def selected_panel(surface: pygame.Surface, box: pygame.Rect, *, fill=SELECTED_FILL,
                   strip: int = 0) -> pygame.Rect:
    """The selected card: a yellow frame with a white glint along its top."""
    rect(surface, INK, box.move(4 * DOT, 5 * DOT), border_radius=DOT)
    inside = bevel(surface, box, fill, YELLOW)
    if strip:
        pygame.draw.rect(surface, YEL_DK, (inside.left, inside.top, inside.width,
                                          box.top + strip - inside.top))
    glint(surface, box)
    return inside


def glint(surface: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surface, WHITE, (box.left + DOT, box.top + DOT, box.width - 2 * DOT, DOT))


def inset(surface: pygame.Surface, box: pygame.Rect, fill=PANEL_LO) -> None:
    """A sunk box (stats, perks): dark with an ink edge."""
    pygame.draw.rect(surface, fill, box)
    pygame.draw.rect(surface, INK, box, DOT)


def button_face(surface: pygame.Surface, box: pygame.Rect, *, main: bool = False,
                fill=None, top=None, low=None, pressed: bool = False) -> pygame.Rect:
    """A flat key with a light top line and a dark lower edge (both inside ``box``);
    returns the face to center the label in. The main button is yellow."""
    fill = fill if fill is not None else YELLOW if main else PANEL_HI
    top = top if top is not None else WHITE if main else PANEL_EDGE
    low = low if low is not None else YEL_DK if main else INK
    lip = DOT if pressed else 2 * DOT
    pygame.draw.rect(surface, low, box)
    face = pygame.Rect(box.left, box.top + (2 * DOT - lip), box.width, box.height - 2 * DOT)
    pygame.draw.rect(surface, fill, face)
    pygame.draw.rect(surface, top, (face.left, face.top, face.width, DOT))
    return face


def focus_ring(surface: pygame.Surface, box: pygame.Rect, gap: int = 2) -> None:
    """The ring around a focused control: cream inside an ink edge, so it shows on the
    yellow main button as well as on dark panels."""
    outer = box.inflate(2 * (gap + 2 * DOT), 2 * (gap + 2 * DOT))
    rect(surface, INK, outer, DOT, border_radius=DOT)
    rect(surface, WHITE, outer.inflate(-2 * DOT, -2 * DOT), DOT)


# -- meters, keys, slots ---------------------------------------------------------------

def pips(surface: pygame.Surface, topleft: tuple[int, int], filled: int, total: int,
         color=GREEN, *, size: int = 4 * DOT, gap: int = DOT) -> pygame.Rect:
    """A row of square pips, ``filled`` of ``total`` lit."""
    x, y = topleft
    for index in range(total):
        lit = index < filled
        pygame.draw.rect(surface, INK, (x, y, size + DOT, size + DOT))
        pygame.draw.rect(surface, color if lit else PANEL_HI if size <= 2 * DOT else PANEL_LO,
                         (x, y, size, size))
        x += size + DOT + gap
    return pygame.Rect(topleft[0], y, x - gap - topleft[0], size + DOT)


def stat_bar(surface: pygame.Surface, box: pygame.Rect, share: float, color=GREEN,
             cells: int = 10) -> None:
    """A bar of ``cells`` blocks, filled to ``share`` (0-1); any share shows one block."""
    lit = min(cells, max(1 if share > 0 else 0, round(share * cells)))
    for index in range(cells):
        left = box.left + box.width * index // cells
        right = box.left + box.width * (index + 1) // cells - DOT
        pygame.draw.rect(surface, color if index < lit else INK,
                         (left, box.top, max(1, right - left), box.height))


def keycap(surface: pygame.Surface, box: pygame.Rect) -> pygame.Rect:
    """A key: a cream cap with a grey lower edge (letters go on it in ink). Returns the cap."""
    pygame.draw.rect(surface, INK, box)
    cap = box.inflate(-2 * DOT, -2 * DOT)
    pygame.draw.rect(surface, WHITE, cap)
    pygame.draw.rect(surface, MUTED, (cap.left, cap.bottom - DOT, cap.width, DOT))
    cap.height -= DOT
    return cap


def dashed_slot(surface: pygame.Surface, box: pygame.Rect, color=DIM, fill=BG1) -> None:
    """An empty or locked slot: a dashed outline."""
    if fill is not None:
        pygame.draw.rect(surface, fill, box)
    dash, step = 3 * DOT, 5 * DOT
    for x in range(box.left, box.right, step):
        length = min(dash, box.right - x)
        pygame.draw.rect(surface, color, (x, box.top, length, DOT))
        pygame.draw.rect(surface, color, (x, box.bottom - DOT, length, DOT))
    for y in range(box.top, box.bottom, step):
        length = min(dash, box.bottom - y)
        pygame.draw.rect(surface, color, (box.left, y, DOT, length))
        pygame.draw.rect(surface, color, (box.right - DOT, y, DOT, length))


@lru_cache(maxsize=32)
def _spotlight(size: tuple[int, int], rgb: tuple[int, int, int]) -> pygame.Surface:
    surface = pygame.Surface(size, pygame.SRCALPHA)
    across, down = size[0] // DOT, size[1] // DOT
    for y in range(down):
        for x in range((y % 2), across, 2):
            dx, dy = (x - across / 2) / (across * 0.36), (y - down * 0.6) / (down * 0.4)
            if dx * dx + dy * dy < 1:
                surface.fill(rgb, (x * DOT, y * DOT, DOT, DOT))
    return surface


def portrait_box(surface: pygame.Surface, box: pygame.Rect, *, base: bool = True) -> None:
    """A portrait's backdrop: a sunk box, a dithered spotlight, and a team base line."""
    inset(surface, box)
    inner = box.inflate(-2 * DOT, -2 * DOT)
    surface.blit(_spotlight(inner.size, tuple(team().dark[:3])), inner.topleft)
    if base:
        pygame.draw.rect(surface, team().base, (inner.left, inner.bottom - DOT, inner.width, DOT))


# -- icons ('#' main, 'o' dark, 'w' light) -----------------------------------------------

ICONS = {
    "sword": "........ww .......w#o ......w#o. .....w#o.. o...w#o... oo.w#o.... .ooo#o.... "
             "..ooo..... .oo.oo.... oo...o....",
    "shield": "oooooooo. o#w####o. o#w####o. o######o. o######o. .o####o.. ..o##o... ...oo....",
    "lock": "..ooo... .o...o.. .o...o.. oooooooo o#w####o o##oo##o o###o##o o######o oooooooo",
    "cursor": "ooooooooooo o#########o .o#######o. ..o#####o.. ...o###o... ....o#o.... .....o.....",
    "play": "#.... ##... ###.. ####. ###.. ##... #....",
    "star": "....o.... ...o#o... ...o#o... oo#w##oo. o#w####o. .o####o.. .o#oo#o.. o#o..o#o. oo....oo.",
    "updown": "..o.....o.. .o#o....o.. o###o...o.. ..#....o#o. ..#...o###o ..#.....#.. ........#..",
    "link": ".ooo..... o#.#o.... o#.#ooo.. .o##..#o. ..ooo.#o. .....o#o. ......o..",
    # The AP whistle: a round chamber with its opening, the mouthpiece to the right.
    "whistle": "...ooooooooo ..o#w######o .o#w##oooooo o#######o... o##oo###o... "
               "o##oo###o... .o#####o.... ..ooooo.....",
}
ICON_COLORS = {"sword": ORANGE, "shield": CYAN, "lock": MUTED, "cursor": YELLOW, "play": INK,
               "star": YELLOW, "updown": GREEN, "link": CYAN, "whistle": YELLOW}


@lru_cache(maxsize=64)
def _icon(name: str, rgb: tuple[int, int, int], scale: int) -> pygame.Surface:
    rows = ICONS[name].split()
    surface = pygame.Surface((len(rows[0]) * scale, len(rows) * scale), pygame.SRCALPHA)
    shades = {"#": rgb, "o": INK, "w": WHITE}
    for y, row in enumerate(rows):
        for x, dot in enumerate(row):
            if dot in shades:
                surface.fill(shades[dot], (x * scale, y * scale, scale, scale))
    return surface


def icon(name: str, color=None, scale: int = DOT) -> pygame.Surface:
    """A pixel icon (shared: never draw onto it)."""
    color = pygame.Color(ICON_COLORS[name] if color is None else color)
    return _icon(name, tuple(color[:3]), scale)


def draw_icon(surface: pygame.Surface, name: str, color=None, *, scale: int = DOT,
              **anchor) -> pygame.Rect:
    """Draw an icon at a pygame Rect anchor (``center=...``, ``midleft=...``)."""
    image = icon(name, color, scale)
    box = image.get_rect(**anchor)
    surface.blit(image, box)
    return box


_BALL = (
    "....kkkkkkk....",
    "..kkbbbbbbbkk..",
    ".kbbbwbwbwbbbk.",
    "kbbbwwwwwwwbbbk",
    "kdbbbwbwbwbbbdk",
    ".kdddddddddddk.",
    "..kkdddddddkk..",
    "....kkkkkkk....",
)


@lru_cache(maxsize=8)
def football(color: tuple[int, int, int], scale: int = DOT) -> pygame.Surface:
    """The pixel football in ``color``, with an ink outline and white laces."""
    ball = pygame.Surface((len(_BALL[0]), len(_BALL)), pygame.SRCALPHA)
    inks = {"k": INK, "b": color, "d": pygame.Color(color).lerp(INK, 0.35), "w": WHITE}
    for y, row in enumerate(_BALL):
        for x, mark in enumerate(row):
            if mark in inks:
                ball.set_at((x, y), inks[mark])
    return pygame.transform.scale_by(ball, scale)


def draw_football(surface: pygame.Surface, center: tuple[int, int], color, scale: int = DOT) -> None:
    ball = football(tuple(pygame.Color(color))[:3], scale)
    surface.blit(ball, ball.get_rect(center=center))


@lru_cache(maxsize=8)
def trophy(scale: int, gold: tuple[int, int, int], dark: tuple[int, int, int],
           light: tuple[int, int, int]) -> pygame.Surface:
    """The pixel trophy (24x26 dots at ``scale``): a gold cup with handles, a stem, and
    a stepped base, outlined in ink (shared: never draw onto it)."""
    cup = pygame.Surface((24, 26), pygame.SRCALPHA)
    for left in (0, 17):  # the handles: gold loops behind the bowl
        loop = pygame.Rect(left, 4, 7, 9)
        cup.fill(INK, loop)
        cup.fill(gold, loop.inflate(-2, -2))
        cup.fill((0, 0, 0, 0), loop.inflate(-4, -4))
    insets = (0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 3, 4)
    for row, inset in enumerate(insets):  # the bowl narrows to its foot
        y = 2 + row
        left, right = 4 + inset, 20 - inset
        cup.fill(INK, (left, y, right - left, 1))
        cup.fill(gold, (left + 1, y, right - left - 2, 1))
        cup.fill(light, (left + 2, y, 1, 1))
        cup.fill(dark, (right - 3, y, 1, 1))
    cup.fill(INK, (7 + 1, 14, 8 - 2, 1))
    cup.fill(INK, (3, 0, 18, 2))  # the rim
    cup.fill(light, (4, 1, 16, 1))
    cup.fill(INK, (10, 14, 4, 5))  # the stem and its knot
    cup.fill(gold, (11, 14, 2, 5))
    cup.fill(INK, (8, 16, 8, 2))
    cup.fill(gold, (9, 16, 6, 1))
    cup.fill(INK, (6, 19, 12, 4))  # the base
    cup.fill(gold, (7, 20, 10, 2))
    cup.fill(light, (7, 20, 10, 1))
    cup.fill(INK, (4, 23, 16, 3))
    cup.fill(dark, (5, 24, 14, 1))
    return pygame.transform.scale_by(cup, scale)


def selection_arrow(surface: pygame.Surface, box: pygame.Rect) -> None:
    """The arrow above a selected card. It stays still."""
    draw_icon(surface, "cursor", midbottom=(box.centerx, box.top - DOT))


# -- background ----------------------------------------------------------------------------

# Where the stars may sit, in night-field dots (``DOT`` pixels each) on a 1280x720 canvas.
_STARS = ((300, 8), (360, 22), (420, 6), (470, 30), (250, 26), (520, 14), (600, 36), (230, 6))


@lru_cache(maxsize=2)
def night_field(size: tuple[int, int]) -> pygame.Surface:
    """The run screens' background: a night sky dithered into a dark field, with faint
    yard lines. Its stars come after the screen's text (``draw_stars``)."""
    width, height = size[0] // DOT, size[1] // DOT
    small = pygame.Surface((width, height))
    small.fill(BG0)
    middle = height // 2
    small.fill(BG1, (0, middle, width, height - middle))
    for y in range(middle - 30, middle + 30):
        for x in range(y % 2, width, 2):
            small.set_at((x, y), BG1)
    for y in range(44, height, 32):
        for x in range(0, width, 4):
            small.fill(FIELD_YARD_LINE, (x, y, 2, 1))
    return pygame.transform.scale(small, size)


def star_rects(size: tuple[int, int]) -> list[pygame.Rect]:
    """Each star's 3x3-dot cross, in pixels, on a night field of ``size``."""
    fx, fy = size[0] / (size[0] // DOT), size[1] / (size[1] // DOT)
    return [pygame.Rect(round((x - 1) * fx), round((y - 1) * fy), round(3 * fx), round(3 * fy))
            for x, y in _STARS]


def draw_stars(surface: pygame.Surface, avoid: tuple[pygame.Rect, ...] = ()) -> list[pygame.Rect]:
    """Draw the night field's stars, skipping any that would come within
    ``STAR_CLEARANCE`` of something already drawn (only bare sky, ``BG0``, may surround
    a star) or of an ``avoid`` rect. Call it once the title, subtitle, and tracker are
    drawn. Returns the stars drawn."""
    drawn = []
    bounds = surface.get_rect()
    for star in star_rects(surface.get_size()):
        room = star.inflate(2 * STAR_CLEARANCE, 2 * STAR_CLEARANCE)
        if not bounds.contains(room) or room.collidelist(list(avoid)) != -1:
            continue
        sky = pygame.mask.from_threshold(surface.subsurface(room), BG0, (1, 1, 1, 255))
        if sky.count() != room.width * room.height:
            continue
        third_w, third_h = star.width // 3, star.height // 3
        surface.fill(DIM, (star.left, star.top + third_h, star.width, third_h))
        surface.fill(DIM, (star.left + third_w, star.top, third_w, star.height))
        surface.fill(MUTED, (star.left + third_w, star.top + third_h, third_w, third_h))
        drawn.append(star)
    return drawn
