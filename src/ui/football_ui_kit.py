"""Shared look for the match, shop, Depth Chart, and Playbook screens.

Colors, fonts, the fit-audited ``blit_text``, popup panels and
buttons, rarity colors, and the portrait card shell used by match hands and shop
offers all live here so no screen has to import another screen's modules.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import pygame

from src.ui import pixel
from src.ui.coach_fonts import staff_font
from src.ui.motion import TitleFlip, blit_flipped
from src.ui.pixel import turf_field  # noqa: F401  (every run screen's backdrop)
from src.ui.pixel_font import NARROW_HEIGHT
from src.ui.stat_icons import StatIconFont, stat_icon, without_stat_icons
from src.ui.style import (
    BUTTON_OFF_TEXT,
    BUTTON_TEXT,
    MATCH_CANVAS,
    TURF_BACK_TEXT,
    MATCH_DANGER,
    MATCH_FOCUS,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_TEXT,
    YEL_DK,
    CYAN,
    GOLD_DISC,
    GOLD_DISC_SHINE,
    ORANGE,
    TEXT_40,
    RARITY_COLORS,
    RADIUS_9,
    TEXT_13,
    TEXT_16,
    TEXT_17,
    TEXT_18,
    TEXT_19,
    TEXT_22,
    TEXT_28,
    TEXT_11,
    TEXT_12,
    TEXT_14,
    TEXT_15,
)
from src.ui.team_colors import team_colors
from src.ui.text import fit_text, wrap_text_lines


def rarity_color(rarity: object) -> pygame.Color:
    """Rarity color for a ``FootballShopRarity`` (or its string value)."""
    return pygame.Color(RARITY_COLORS[getattr(rarity, "value", rarity)])


def rarity_label(rarity: object) -> str:
    return str(getattr(rarity, "value", rarity)).replace("_", " ").upper()


@lru_cache(maxsize=None)
def match_font(size: int, bold: bool = True) -> StatIconFont:
    """The kit font of a ``TEXT_n`` size, with stat icons."""
    return staff_font(size, semibold=bold)


@lru_cache(maxsize=None)
def plain_font(size: int, bold: bool = True) -> pygame.font.Font:
    """A font that never inserts stat icons, for card names."""
    return without_stat_icons(match_font(size, bold))


def mix(first: pygame.Color, second: pygame.Color, amount: float) -> pygame.Color:
    return pygame.Color(
        round(first.r + (second.r - first.r) * amount),
        round(first.g + (second.g - first.g) * amount),
        round(first.b + (second.b - first.b) * amount),
    )


def team_accent(color: pygame.Color) -> pygame.Color:
    """The team color nudged so it stays visible on the indigo panels."""
    return pygame.Color(team_colors(color).base)


def narrow_font(scale: int = 1) -> pygame.font.Font:
    """The narrow font, for text the 5x7 font is too wide for."""
    return plain_font(NARROW_HEIGHT * scale)


def fitting_font(text: str, width: int, *sizes: int, icons: bool = False) -> pygame.font.Font:
    """The first of ``sizes`` (then the narrow font) that draws ``text`` inside ``width``."""
    pick = match_font if icons else plain_font
    for size in sizes:
        font = pick(size)
        if font.size(text)[0] <= width:
            return font
    return pick(NARROW_HEIGHT)


def fitted(font: pygame.font.Font, text: str, width: int) -> tuple[pygame.font.Font, str]:
    """``font`` and ``text`` when it fits ``width``; else the narrow font, shortened only
    when even that is too wide."""
    if font.size(text)[0] <= width:
        return font, text
    font = plain_font(NARROW_HEIGHT)
    return font, fit_text(text, font, width)


# -- text placement with an optional fit audit -------------------------------------

_TEXT_AUDIT: list[tuple[str, pygame.Rect, pygame.Rect]] | None = None


@contextmanager
def text_audit() -> Iterator[list[tuple[str, pygame.Rect, pygame.Rect]]]:
    """Record every ``blit_text`` call as (text, drawn rect, container) for tests."""
    global _TEXT_AUDIT
    previous = _TEXT_AUDIT
    records: list[tuple[str, pygame.Rect, pygame.Rect]] = []
    _TEXT_AUDIT = records
    try:
        yield records
    finally:
        _TEXT_AUDIT = previous


def audit_text(text: str, rect: pygame.Rect, container: pygame.Rect) -> None:
    """Record text drawn without ``blit_text`` (for example squeezed) for tests."""
    if _TEXT_AUDIT is not None:
        _TEXT_AUDIT.append((text, pygame.Rect(rect), pygame.Rect(container)))


def placed_text(
    font: pygame.font.Font, text: str, color: pygame.Color, container: pygame.Rect, **anchor,
) -> tuple[pygame.font.Font, pygame.Surface, pygame.Rect]:
    """What ``blit_text`` draws and where: the font it settles on, the picture (shared:
    never draw onto it), and its place."""
    rendered = font.render(text, True, color)
    rect = rendered.get_rect(**anchor)
    if font.get_height() % NARROW_HEIGHT and (
        rect.left < container.left or rect.right > container.right
    ):
        font = match_font(NARROW_HEIGHT) if isinstance(font, StatIconFont) else narrow_font()
        rendered = font.render(text, True, color)
        rect = rendered.get_rect(**anchor)
    return font, rendered, rect


def blit_text(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    color: pygame.Color,
    container: pygame.Rect,
    **anchor: tuple[int, int] | int,
) -> pygame.Rect:
    """Render ``text`` at ``anchor`` (pygame Rect keywords); it must fit ``container``.

    Text too wide for its container in the 5x7 font is drawn in the narrow one."""
    _font, rendered, rect = placed_text(font, text, color, container, **anchor)
    surface.blit(rendered, rect)
    if _TEXT_AUDIT is not None:
        _TEXT_AUDIT.append((text, rect, pygame.Rect(container)))
    return rect


# -- AP amounts: the gold whistle, then "N AP" ---------------------------------------

AP_ICON_GAP = 2 * pixel.DOT
_AP_AUDIT: list[tuple[str, pygame.Rect, pygame.Rect]] | None = None


@contextmanager
def ap_audit() -> Iterator[list[tuple[str, pygame.Rect, pygame.Rect]]]:
    """Record every ``draw_ap_amount`` as (text, whistle rect, text rect) for tests."""
    global _AP_AUDIT
    previous = _AP_AUDIT
    records: list[tuple[str, pygame.Rect, pygame.Rect]] = []
    _AP_AUDIT = records
    try:
        yield records
    finally:
        _AP_AUDIT = previous


def ap_amount_width(font: pygame.font.Font, text: str, *, scale: int = pixel.DOT) -> int:
    """The width ``draw_ap_amount`` takes: the whistle, a gap, and the text."""
    return pixel.icon("whistle", scale=scale).get_width() + AP_ICON_GAP + font.size(text)[0]


def draw_ap_amount(surface: pygame.Surface, font: pygame.font.Font, text: str, color,
                   container: pygame.Rect, *, whistle=None, scale: int = pixel.DOT,
                   **anchor) -> pygame.Rect:
    """An AP amount ("2 AP", "+1 AP NEXT SHOP") behind the gold whistle, placed by a
    pygame Rect anchor (``center=...``, ``midleft=...``). Returns the whole area.
    ``scale=1`` draws the small whistle for a narrow line in a tight box."""
    icon = pixel.icon("whistle", whistle, scale)
    box = pygame.Rect(0, 0, ap_amount_width(font, text, scale=scale), max(icon.get_height(), font.get_height()))
    setattr(box, *next(iter(anchor.items())))
    mark = icon.get_rect(midleft=(box.left, box.centery))
    surface.blit(icon, mark)
    drawn = blit_text(surface, font, text, color, container,
                      midleft=(mark.right + AP_ICON_GAP, box.centery + 1))
    record_ap(text, mark, drawn)
    return box.union(drawn)


def record_ap(text: str, whistle: pygame.Rect, drawn: pygame.Rect) -> None:
    """Record an AP amount drawn after its whistle without ``draw_ap_amount`` (the
    shop's wallet) for tests."""
    if _AP_AUDIT is not None:
        _AP_AUDIT.append((text, pygame.Rect(whistle), pygame.Rect(drawn)))


def fit_wrapped(
    text: str, width: int, sizes: tuple[int, ...], max_lines: int
) -> tuple[pygame.font.Font, tuple[str, ...]]:
    """The largest size whose words each fit ``width`` within ``max_lines`` lines.

    Words are never split mid-word unless even the smallest size cannot fit one;
    then the final line is shortened with an ellipsis.
    """
    return _fit_wrapped(text, width, tuple(plain_font(size) for size in sizes), max_lines)


@lru_cache(maxsize=4096)
def _fit_wrapped(
    text: str, width: int, fonts: tuple[pygame.font.Font, ...], max_lines: int
) -> tuple[pygame.font.Font, tuple[str, ...]]:
    """``fit_wrapped`` for the given (cached) fonts. Every card face asks this each
    frame, so results are remembered; keyed on the font objects themselves, so fonts
    reloaded after ``plain_font.cache_clear()`` never reuse an old answer."""
    for font in fonts:
        if all(font.size(word)[0] <= width for word in text.split()):
            lines = wrap_text_lines(text, font, width)
            if len(lines) <= max_lines:
                return font, lines
    font = fonts[-1]
    lines = wrap_text_lines(text, font, width)
    if len(lines) > max_lines:
        lines = (*lines[: max_lines - 1], fit_text(" ".join(lines[max_lines - 1:]), font, width))
    return font, lines


@lru_cache(maxsize=2048)
def balanced_lines(text: str, font: pygame.font.Font, width: int) -> tuple[str, ...]:
    """``text`` on as few lines as fit ``width``, broken where the longest line is
    shortest, so no word is left alone under a full line. Words stay whole."""
    words = text.split()
    count = len(wrap_text_lines(text, font, width))
    if count < 2 or any(font.size(word)[0] > width for word in words):
        return tuple(wrap_text_lines(text, font, width))
    best: tuple[int, tuple[str, ...]] | None = None
    for breaks in combinations(range(1, len(words)), count - 1):
        edges = (0, *breaks, len(words))
        lines = tuple(" ".join(words[a:b]) for a, b in zip(edges, edges[1:]))
        widest = max(font.size(line)[0] for line in lines)
        if best is None or widest < best[0]:
            best = widest, lines
    return best[1]


def draw_gold_disc(surface: pygame.Surface, center: tuple[int, int], radius: int, label: str) -> pygame.Rect:
    """A gold disc with a word: the Sponsor's "+1" badge and the Payday cards' "AP"."""
    pygame.draw.circle(surface, MATCH_INK, center, radius + 2)
    pygame.draw.circle(surface, GOLD_DISC, center, radius)
    if radius > 12:
        pygame.draw.circle(surface, GOLD_DISC_SHINE, center, radius - 3)
    disc = pygame.Rect(0, 0, 2 * radius + 4, 2 * radius + 4)
    disc.center = center
    blit_text(surface, narrow_font(), label, MATCH_INK, disc, center=(center[0] + 1, center[1]))
    return disc


def blit_wrapped(
    surface: pygame.Surface,
    text: str,
    rect: pygame.Rect,
    sizes: tuple[int, ...],
    color: pygame.Color,
    *,
    max_lines: int,
    align: str = "center",
    line_step: int = -1,
) -> int:
    """Wrap ``text`` into ``rect`` (top-aligned); returns the bottom y."""
    font, lines = fit_wrapped(text, rect.width, sizes, max_lines)
    y = rect.top
    for line in lines:
        if align == "center":
            blit_text(surface, font, line, color, rect, midtop=(rect.centerx, y))
        else:
            blit_text(surface, font, line, color, rect, topleft=(rect.left, y))
        y += font.get_height() + line_step
    return y


# -- stat icons drawn directly -------------------------------------------------------

def draw_stat_value(
    surface: pygame.Surface,
    stat: str,
    value: str,
    container: pygame.Rect,
    *,
    size: int = TEXT_22,
    color: pygame.Color = MATCH_TEXT,
    center: tuple[int, int] | None = None,
    midleft: tuple[int, int] | None = None,
    icon_height: int | None = None,
) -> pygame.Rect:
    """An explicit stat icon followed by ``value`` (never the stat word)."""
    font = plain_font(size)
    icon = stat_icon(stat, icon_height or round(font.get_height() * 0.82))
    gap = 4
    width = icon.get_width() + gap + font.size(value)[0]
    box = pygame.Rect(0, 0, width, font.get_height())
    if center is not None:
        box.center = center
    else:
        box.midleft = midleft or container.midleft
    surface.blit(icon, icon.get_rect(midleft=(box.left, box.centery)))
    blit_text(surface, font, value, color, container,
              midleft=(box.left + icon.get_width() + gap, box.centery))
    return box


_ASSET_DIR = Path(__file__).parent / "assets"


@lru_cache(maxsize=16)
def asset_icon(filename: str, height: int) -> pygame.Surface:
    image = pygame.image.load(_ASSET_DIR / filename)
    width = max(1, round(image.get_width() * height / image.get_height()))
    return pygame.transform.scale(image, (width, height))


def draw_lock(surface: pygame.Surface, center: tuple[int, int], size: int,
              color: pygame.Color) -> None:
    """The pixel padlock, at the whole-number scale nearest ``size``."""
    pixel.draw_icon(surface, "lock", color, scale=max(1, round(size / 9)), center=center)


# -- panels and popups ----------------------------------------------------------------

def blit_title(surface: pygame.Surface, font: pygame.font.Font, parts, container: pygame.Rect,
               topleft: tuple[int, int], flip: TitleFlip | None = None) -> pygame.Rect:
    """A screen's main title, from (words, color) ``parts`` in a row; returns its area.
    While ``flip`` runs its letters flip in one after another, then it is plain text."""
    parts = [(text, color) for text, color in parts if text]
    letters, first, area = sum(len(text) for text, _color in parts), 0, None
    for text, color in parts:
        corner = topleft if area is None else (area.right, topleft[1])
        scales = None if flip is None else flip.scales(first, len(text), letters)
        if scales is None:
            rect = blit_text(surface, font, text, color, container, topleft=corner)
        else:
            used, rendered, rect = placed_text(font, text, color, container, topleft=corner)
            left = 0
            for index, scale in enumerate(scales):
                right = used.size(text[:index + 1])[0]
                if scale > 0 and right > left:
                    letter = rendered.subsurface((left, 0, right - left, rect.height))
                    blit_flipped(surface, letter, (rect.left + left, rect.top), scale)
                left = right
            audit_text(text, rect, container)
            flip.ask(rect)
        first += len(text)
        area = rect if area is None else area.union(rect)
    return area


def draw_screen_header(
    surface: pygame.Surface, title: str, team_name: str, tail: str,
    *, accent: str = "", left: int = 20, top: int = 14, max_name: int = 420, font: int = TEXT_40,
    flip: TitleFlip | None = None,
) -> pygame.Rect:
    """A run screen's header, right on the turf: the yellow title (``accent`` follows in
    white) over its underline, then the team's name and ``tail``. ``flip`` flips the title
    in when the screen opens. Returns the title."""
    area = pygame.Rect(left, top, surface.get_width() - left - 20, 70)
    title_font = plain_font(font)
    rect = blit_title(surface, title_font, ((title, MATCH_FOCUS), (accent, MATCH_TEXT)), area,
                      (left, top), flip)
    pixel.rect(surface, YEL_DK, (left, rect.bottom, rect.width - 4, 4))
    middle = rect.bottom + 18
    name = (team_name or "Your team").upper()
    tail = f" · {tail}"
    sub = plain_font(TEXT_16)
    if sub.size(name)[0] > max_name or sub.size(name + tail)[0] > max_name + 200:
        sub = narrow_font()
    name_rect = blit_text(surface, sub, fit_text(name, sub, max_name), MATCH_TEXT, area,
                          midleft=(left, middle))
    blit_text(surface, sub, tail, TURF_BACK_TEXT, area, midleft=(name_rect.right, middle))
    return rect


def draw_title_panel(surface: pygame.Surface, rect: pygame.Rect, title: str, *, active: bool = False,
                     sizes: tuple[int, ...] = (TEXT_17,), drop: bool = True,
                     strip: int | None = None) -> None:
    """A flat card or panel with its title across the top, framed in yellow (its title
    too) when it is the selected one. The title centers in the ``strip`` pixels at the
    top (default ``CARD_STRIP``)."""
    middle = CARD_STRIP // 2 + 3 if strip is None else (pixel.DOT + strip) // 2
    if active:
        pixel.selected_panel(surface, rect)
    else:
        pixel.panel(surface, rect, drop=drop)
    font = fitting_font(title, rect.width - 24, *sizes)
    blit_text(surface, font, title, MATCH_FOCUS if active else MATCH_TEXT, rect,
              midleft=(rect.left + 12, rect.top + middle))


def draw_offense_label(surface: pygame.Surface, text: str, offense: bool, container: pygame.Rect,
                       midleft: tuple[int, int], *, size: int = TEXT_16, color=None) -> pygame.Rect:
    """An offense or defense heading behind its sword or shield."""
    mark = pixel.draw_icon(surface, "sword" if offense else "shield", midleft=midleft)
    ink = color if color is not None else ORANGE if offense else CYAN
    return blit_text(surface, plain_font(size), text, ink, container,
                     midleft=(midleft[0] + 26, mark.centery))


CARD_STRIP = 34  # the title row of a ``draw_card`` panel


def draw_card(surface: pygame.Surface, rect: pygame.Rect, heading: str,
              accent: pygame.Color = MATCH_FOCUS) -> None:
    """A titled panel (How to Play sections, Settings cards)."""
    draw_title_panel(surface, rect, heading.upper())


def draw_veil(surface: pygame.Surface) -> None:
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    overlay.fill((*MATCH_CANVAS[:3], 205))
    surface.blit(overlay, (0, 0))


POPUP_STRIP = 48  # the title row of a popup


def draw_popup_panel(surface: pygame.Surface, rect: pygame.Rect, title: str, subtitle: str) -> pygame.Rect:
    pixel.panel(surface, rect)
    font = fitting_font(title, rect.width - 40, TEXT_28, TEXT_19)
    blit_text(surface, font, title, MATCH_TEXT, rect, midleft=(rect.left + 20, rect.top + 28))
    if subtitle:
        blit_text(surface, match_font(TEXT_13, False), subtitle, MATCH_MUTED, rect,
                  topleft=(rect.left + 22, rect.top + 54))
    return pygame.Rect(rect.left + 20, rect.top + 86, rect.width - 40, rect.height - 86 - 64)


def draw_popup_button(
    surface: pygame.Surface, button, *, focused: bool, hovered: bool, pressed: bool
) -> None:
    draw_kit_button(surface, button, focused=focused, hovered=hovered, pressed=pressed, font_size=TEXT_17)


def draw_button_label(surface: pygame.Surface, face: pygame.Rect, label: str,
                      ink: pygame.Color, size: int, *, container: pygame.Rect | None = None,
                      icons: bool = True) -> None:
    """A button's label centered on its face, in the narrow font when it is too long."""
    font = fitting_font(label, face.width - 12, size, icons=icons)
    font, text = fitted(font, label, face.width - 8)
    box = face if container is None else container
    if ink != BUTTON_OFF_TEXT:
        narrow_shadow(surface, font, text, center=face.center)
    blit_text(surface, font, text, ink, box, center=face.center)


def narrow_shadow(surface: pygame.Surface, font, text: str, **anchor) -> None:
    """The ink shadow the 5x7 font already has, for a narrow-font label that sits on a
    button's or a card's color."""
    if font.get_height() % NARROW_HEIGHT == 0:
        shade = font.render(text, True, MATCH_INK)
        surface.blit(shade, shade.get_rect(**anchor).move(1, 1))


def draw_card_button_label(surface: pygame.Surface, face: pygame.Rect, label: str, main: bool) -> None:
    """A pick card's button label (HIRE PAIR, DRAFT QB); the main one leads with the
    play arrow."""
    font = plain_font(TEXT_18)
    if not main:
        blit_text(surface, font, label, BUTTON_TEXT, face, center=face.center)
        return
    arrow = pixel.icon("play", BUTTON_TEXT)
    width = arrow.get_width() + 10 + font.size(label)[0]
    left = face.centerx - width // 2
    surface.blit(arrow, arrow.get_rect(midleft=(left, face.centery)))
    blit_text(surface, font, label, BUTTON_TEXT, face, midleft=(left + arrow.get_width() + 10, face.centery))


def draw_kit_button(
    surface: pygame.Surface,
    button,
    *,
    focused: bool,
    hovered: bool,
    pressed: bool,
    font_size: int = TEXT_16,
) -> None:
    """Every labeled button: its role's color, a yellow ring when focused, and a yellow
    edge when it is a toggle that is on."""
    rect = button.rect
    size = TEXT_13 if button.variant == "kit-small" else font_size
    if focused and button.enabled:
        pixel.focus_ring(surface, rect)
    face = pixel.button_face(surface, rect, button.job, enabled=button.enabled,
                             lit=button.enabled and hovered, on=button.variant == "kit-toggle-on",
                             pressed=pressed and button.enabled)
    draw_button_label(surface, face, button.label, BUTTON_TEXT if button.enabled else BUTTON_OFF_TEXT,
                      size, container=rect)


# -- portrait card shell -------------------------------------------------------------


def draw_alpha_veil(surface: pygame.Surface, rect: pygame.Rect, alpha: int, radius: int = RADIUS_9) -> None:
    veil = pygame.Surface(rect.size, pygame.SRCALPHA)
    pixel.rect(veil, (*MATCH_CANVAS[:3], alpha), veil.get_rect(), border_radius=radius)
    surface.blit(veil, rect.topleft)


# -- buttons that paint themselves ---------------------------------------------------

from dataclasses import dataclass  # noqa: E402
from typing import Callable  # noqa: E402

from src.ui.widgets import Button  # noqa: E402


@dataclass
class PaintedButton(Button):
    """A Button drawn by ``painter(surface, button, hovered, pressed)`` or the kit style."""

    painter: Callable[..., None] | None = None

    def draw(self, surface, font, theme, *, hovered: bool = False, pressed: bool = False) -> None:
        if self.painter is not None:
            self.painter(surface, self, hovered, pressed)
        else:
            draw_kit_button(surface, self, focused=self.focused, hovered=hovered, pressed=pressed)


def kit_button(label: str, action: Callable[[], None], rect: pygame.Rect, *,
               variant: str = "kit", enabled: bool = True, role: str | None = None) -> PaintedButton:
    return PaintedButton(label, action, pygame.Rect(rect), enabled=enabled, variant=variant, role=role)


def paint_main_button(surface: pygame.Surface, button: PaintedButton, hovered: bool,
                      pressed: bool) -> None:
    """A screen's main button, with the still play arrow before its label (shop, result,
    bracket, and champion screens)."""
    if button.focused:
        pixel.focus_ring(surface, button.rect)
    face = pixel.button_face(surface, button.rect, button.job, lit=hovered, pressed=pressed)
    draw_card_button_label(surface, face, button.label, True)


def main_button(label: str, action: Callable[[], None], rect: pygame.Rect) -> PaintedButton:
    """The main button (``paint_main_button``); its variant stays kit-primary."""
    return PaintedButton(label, action, pygame.Rect(rect), variant="kit-primary",
                         painter=paint_main_button)


def draw_focus_ring(surface: pygame.Surface, rect: pygame.Rect, radius: int = RADIUS_9) -> None:
    pixel.focus_ring(surface, rect)


def draw_message_banner(surface: pygame.Surface, rect: pygame.Rect, text: str, *,
                        danger: bool = False) -> None:
    """A 2-line pill for transition and error messages."""
    accent = MATCH_DANGER if danger else MATCH_FOCUS
    pixel.bevel(surface, rect, MATCH_PANEL_DEEP, mix(accent, MATCH_PANEL_DEEP, 0.35), edge=2)
    pixel.rect(surface, accent, (rect.left + 8, rect.top + 8, 4, rect.height - 16))
    box = pygame.Rect(rect.left + 18, rect.top + 4, rect.width - 26, rect.height - 8)
    font, lines = fit_wrapped(text, box.width, (TEXT_15, TEXT_14, TEXT_13, TEXT_12, TEXT_11), 2)
    total = len(lines) * font.get_height()
    y = box.centery - total // 2
    for line in lines:
        blit_text(surface, font, line, MATCH_TEXT, rect, topleft=(box.left, y))
        y += font.get_height()


@lru_cache(maxsize=16)
def smooth_icon(filename: str, height: int) -> pygame.Surface:
    """A packaged icon smoothly downscaled for small UI badges."""
    image = pygame.image.load(_ASSET_DIR / filename)
    width = max(1, round(image.get_width() * height / image.get_height()))
    if pygame.display.get_surface() is not None:
        image = image.convert_alpha()
    return pygame.transform.smoothscale(image, (width, height))
