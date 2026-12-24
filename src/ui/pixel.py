"""Pixel-art drawing shared by every screen: flat boxes with stepped rounded
corners, small drop shadows, flat buttons colored by their job, meters, key caps,
dashed slots, the pixel icons, and the turf background (plan step 22J, matching
docs/mockups/balatro/).

One dot of the pixel art is ``DOT`` game pixels. Everything here
draws still pictures: nothing asks the frame clock for frames.
"""

from __future__ import annotations

from functools import lru_cache

import pygame

from src.ui.style import (
    BG1,
    BUTTON_FOCUS,
    BUTTON_HOVER_LIFT,
    BUTTON_OFF,
    BUTTON_ROLES,
    CYAN,
    DIM,
    GREEN,
    INK,
    MUTED,
    ORANGE,
    PANEL,
    PANEL_EDGE,
    PANEL_HI,
    PANEL_LO,
    RADIUS_7,
    RADIUS_12,
    SELECTED_FILL,
    TURF_BACK,
    TURF_BACK_HASH,
    TURF_BACK_LINE,
    WHITE,
    YELLOW,
)
from src.ui.surfaces import opaque_surface

DOT = 2
SHADOW = 2 * DOT


def touches(surface: pygame.Surface, box: pygame.Rect) -> bool:
    """Whether drawing in ``box`` can show: a movement's frame redraws only the clip."""
    return bool(surface.get_clip().colliderect(box))


# -- boxes ---------------------------------------------------------------------------

def _steps(radius: int) -> tuple[tuple[int, int, int], ...]:
    """A corner's rows from the outside in: (offset, height, how much it cuts off)."""
    if radius == 1:
        return ((0, 1, 1),)
    dots = radius // DOT
    return tuple((row * DOT, DOT, (dots - row) * DOT) for row in range(dots))


def rect(surface: pygame.Surface, color, box, width: int = 0, border_radius: int = 0,
         **corners: int) -> pygame.Rect:
    """``pygame.draw.rect`` with corners rounded in whole 2-pixel steps by
    ``border_radius`` (a style ``RADIUS_n``). A ``border_*_radius`` of 0 keeps that
    corner square."""
    box = pygame.Rect(box)
    limit = min(box.width // 4, box.height // 4)
    if corners:
        radii = tuple(
            max(0, min(corners.get(f"border_{name}_radius", border_radius), limit))
            for name in ("top_left", "top_right", "bottom_left", "bottom_right"))
    else:
        radii = (max(0, min(border_radius, limit)),) * 4
    if not any(radii):
        return pygame.draw.rect(surface, color, box, max(0, width))
    if not touches(surface, box):
        return box
    left, top = box.topleft
    fill = surface.fill
    for x, y, across, down in _pieces(box.width, box.height, max(0, width), radii):
        fill(color, (left + x, top + y, across, down))
    return box


@lru_cache(maxsize=1024)
def _pieces(across: int, down: int, width: int, radii: tuple[int, int, int, int]) -> tuple:
    """The plain rectangles (x, y, width, height) a rounded box is filled with, or its
    ``width``-pixel outline."""
    tl, tr, bl, br = radii
    top_room, bottom_room = max(tl, tr), max(bl, br)
    pieces: list[tuple[int, int, int, int]] = []

    def add(x: int, y: int, wide: int, tall: int) -> None:
        if wide > 0 and tall > 0:
            pieces.append((x, y, wide, tall))

    def cut(radius: int, offset: int) -> int:
        for start, height, amount in _steps(radius):
            if start <= offset < start + height:
                return amount
        return 0

    if width <= 0:
        for edge, sign, first, second, room in (
            (0, 1, tl, tr, top_room), (down, -1, bl, br, bottom_room)):
            for offset, height, _amount in _steps(room):
                y = edge + offset if sign > 0 else edge - offset - height
                near, far = cut(first, offset), cut(second, offset)
                add(near, y, across - near - far, height)
        # A radius of an odd size leaves its last pixel to the middle.
        top_done = sum(step[1] for step in _steps(top_room))
        bottom_done = sum(step[1] for step in _steps(bottom_room))
        add(0, top_done, across, down - top_done - bottom_done)
        return tuple(pieces)

    for edge, sign, first, second in ((0, 1, tl, tr), (down, -1, bl, br)):
        # The outline's top or bottom, corners included.
        near, far = cut(first, 0), cut(second, 0)
        add(near, edge if sign > 0 else edge - width, across - near - far, width)
        for radius, side in ((first, -1), (second, 1)):
            for offset, height, amount in _steps(radius):
                if offset == 0:
                    continue
                y = edge + offset if sign > 0 else edge - offset - height
                # Down each corner a step as wide as the line, so it never breaks.
                span = max(width, DOT)
                add(amount if side < 0 else across - amount - span, y, span, height)
    add(0, tl, width, down - tl - bl)
    add(across - width, tr, width, down - tr - br)
    return tuple(pieces)


def shadow(surface: pygame.Surface, box: pygame.Rect, offset: int = SHADOW,
           radius: int = RADIUS_12) -> None:
    """The small drop shadow straight under a box."""
    rect(surface, INK, box.move(0, min(offset, SHADOW)), border_radius=radius)


def bevel(surface: pygame.Surface, box: pygame.Rect, fill=PANEL, border=None, *,
          edge: int = 2 * DOT) -> pygame.Rect:
    """A flat box with rounded corners, outlined ``edge`` wide in ``border`` (no
    outline when None). Returns the inside, a dot in from the outline."""
    box = pygame.Rect(box)
    if border is None:
        rect(surface, fill, box, border_radius=RADIUS_12)
    else:
        rect(surface, border, box, border_radius=RADIUS_12)
        rect(surface, fill, box.inflate(-2 * edge, -2 * edge), border_radius=RADIUS_7)
    return box.inflate(-2 * (DOT + edge), -2 * (DOT + edge))


def panel(surface: pygame.Surface, box: pygame.Rect, *, fill=PANEL, border=None,
          drop: bool = True) -> pygame.Rect:
    """A flat box with its drop shadow; returns the inside. Its title sits right on it."""
    if drop:
        shadow(surface, box)
    return bevel(surface, box, fill, border)


def small_panel(surface: pygame.Surface, box: pygame.Rect, fill=PANEL_LO, border=PANEL_EDGE,
                offset: int = SHADOW) -> pygame.Rect:
    """A thin-framed box for tooltips and tiles; returns the inside."""
    shadow(surface, box, offset)
    return bevel(surface, box, fill, border, edge=DOT)


def selected_panel(surface: pygame.Surface, box: pygame.Rect, *, fill=SELECTED_FILL) -> pygame.Rect:
    """The selected card: a yellow frame."""
    shadow(surface, box)
    return bevel(surface, box, fill, YELLOW)


def inset(surface: pygame.Surface, box: pygame.Rect, fill=PANEL_LO) -> None:
    """A well (stats, perks): a darker flat box."""
    rect(surface, fill, box, border_radius=RADIUS_7)


def button_fill(role: str, *, enabled: bool = True, lit: bool = False) -> pygame.Color:
    """A button's color from its job (``style.BUTTON_ROLES``); ``lit`` while hovered."""
    if not enabled:
        return BUTTON_OFF
    color = BUTTON_ROLES[role]
    return color.lerp(WHITE, BUTTON_HOVER_LIFT) if lit else color


def button_face(surface: pygame.Surface, box: pygame.Rect, role: str = "back", *,
                enabled: bool = True, lit: bool = False, on: bool = False, fill=None,
                pressed: bool = False) -> pygame.Rect:
    """A flat rounded button in its role's color over a small drop shadow (both inside
    ``box``); returns the face to center the label in. ``on`` rings a chosen toggle in
    yellow; a disabled button is dark and has no shadow."""
    box = pygame.Rect(box)
    face = pygame.Rect(box.left, box.top, box.width, box.height - 2 * DOT)
    radius = RADIUS_12 if box.height >= 34 else RADIUS_7
    if enabled:
        rect(surface, INK, box, border_radius=radius)
        if pressed:
            face.top += DOT
    rect(surface, button_fill(role, enabled=enabled, lit=lit) if fill is None else fill,
         face, border_radius=radius)
    if on:
        rect(surface, BUTTON_FOCUS, face, DOT, border_radius=radius)
    return face


def focus_ring(surface: pygame.Surface, box: pygame.Rect, gap: int = 2) -> None:
    """The ring around a focused control: yellow between two ink lines, so it shows
    beside every button color, on boxes, and on turf."""
    outer = box.inflate(2 * (gap + 2 * DOT), 2 * (gap + 2 * DOT))
    rect(surface, INK, outer.inflate(DOT, DOT), 3 * DOT, border_radius=RADIUS_12)
    rect(surface, BUTTON_FOCUS, outer, DOT, border_radius=RADIUS_12)


# -- meters, keys, slots ---------------------------------------------------------------

def pips(surface: pygame.Surface, topleft: tuple[int, int], filled: int, total: int,
         color=GREEN, *, size: int = 4 * DOT, gap: int = DOT) -> pygame.Rect:
    """A row of square pips, ``filled`` of ``total`` lit."""
    x, y = topleft
    for index in range(total):
        pygame.draw.rect(surface, INK, (x, y, size + DOT, size + DOT))
        pygame.draw.rect(surface, color if index < filled else PANEL_HI, (x, y, size, size))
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


def portrait_box(surface: pygame.Surface, box: pygame.Rect) -> None:
    """A portrait's flat backdrop."""
    rect(surface, PANEL_HI, box, border_radius=RADIUS_7)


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

TURF_STRIPE = 80


@lru_cache(maxsize=2)
def turf_field(size: tuple[int, int]) -> pygame.Surface:
    """The background of every screen but the match: still, muted turf with faint yard
    lines and hash marks (shared: never draw onto it)."""
    width, height = size
    field = opaque_surface(size)
    for index, x in enumerate(range(0, width, TURF_STRIPE)):
        field.fill(TURF_BACK[index % 2], (x, 0, TURF_STRIPE, height))
    for x in range(0, width, 2 * TURF_STRIPE):
        field.fill(TURF_BACK_LINE, (x, 0, DOT, height))
        for y in (8, height // 2 - 12, height // 2 + 4, height - 16):
            for step in range(32, 2 * TURF_STRIPE, 32):
                field.fill(TURF_BACK_HASH, (x + step, y, DOT, 3 * DOT))
    return field
