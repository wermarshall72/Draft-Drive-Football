"""Card faces for plays, defense calls, bonus cards, and Remove One Card
(docs/card-energy-redesign-proposal.md §1).

One layout everywhere (match hand, shop, Playbook, inspect panels), top to
bottom: a RUN / PASS / DEFENSE / BONUS band; the name in the biggest size that
fits (up to three lines, never split mid-word); the family when the name doesn't
say it; the card's two players, each centred and big (in a match with a
4-segment energy bar under it); and two equal cells at the bottom (estimated
yards and clock), STOPS + the family, or a bonus card's clock. Small cards
(piles, popups) use ``draw_mini_face``. There is no card artwork.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pygame

from src.ui import pixel
from src.ui.pixel_font import NARROW_HEIGHT
from src.ui.style import (
    CARD_FACE_ROW_GAP,
    CARD_BONUS_FILL,
    CARD_TIRED_FILL,
    FRESH_GREEN,
    REFILL_GREEN,
    TIRED_ORANGE,
    RADIUS_6,
    RADIUS_7,
    STROKE_1,
    TEXT_8,
    TEXT_9,
    TEXT_10,
    TEXT_11,
    MATCH_FOCUS,
    MATCH_GOLD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_EDGE_SOFT,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    PLAY_LINE_OTHER,
    BG0,
    PANEL,
    SELECTED_FILL,
    TEXT_13,
    TEXT_15,
    TEXT_16,
    TEXT_17,
    TEXT_18,
    TEXT_20,
)
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    BONUS_CARD_TEAM_BARS,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    FootballBonusCardDefinition,
    FootballPlayDefinition,
    FootballSchemeDefinition,
)
from src.engine.football_enums import FootballBonusCardAction, FootballCardFamily, FootballPosition
from src.engine.football_estimates import calculate_standardized_play_estimate
from src.ui.football_match_events import bars_gained_text, bonus_effect
from src.ui.football_match_lines import play_family_kind
from src.ui.football_match_field import PLAY_LINE_COLORS
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.team_colors import team
from src.ui.football_ui_kit import (
    fitted,
    blit_text,
    fitting_font,
    fit_wrapped,
    match_font,
    plain_font,
    rarity_color,
)

CardDefinition = FootballPlayDefinition | FootballSchemeDefinition | FootballBonusCardDefinition | None

BAND_HEIGHT = 22
NARROW_WIDTH = 90  # below this, the smaller size set
STATS_HEIGHT = 40
BONUS_STATS_HEIGHT = 36  # a bonus card's, which leaves its text more room
BODY_LINE_HEIGHT = 13  # the closest bonus text lines may sit (15 when there is room)
NARROW_STEP = 13  # stacked narrow-font lines (its capitals are 10 pixels tall)
THICK_FRAME = 4  # a selected or active card's frame; the name fits inside it either way


@dataclass(frozen=True)
class FaceRow:
    """One player on the card: a position code and, in a match, their bars."""

    code: str
    bars: float | None = None  # None outside a match (no energy)
    perk: bool = False  # a gold star: a perk of this player's is ready or would fire
    # Bars a bonus card just gave back flash green: the bars before the refill and
    # the flash's strength (1 at the start, fading to 0).
    flash_from: float | None = None
    flash: float = 0.0


@dataclass(frozen=True)
class CardFace:
    band_text: str
    band_color: pygame.Color
    name: str
    subtitle: str | None = None
    rows: tuple[FaceRow, ...] = ()
    body: str | None = None  # bonus effect / service text in place of the rows
    cells: tuple[tuple[str, str], tuple[str, str]] | None = None  # (value, caption) x 2
    stops: tuple[str, pygame.Color] | None = None  # (family label, color)
    single: tuple[str, str, pygame.Color] | None = None  # (value, caption, color)
    fill: pygame.Color = field(default_factory=lambda: pygame.Color(MATCH_PANEL_HIGH))
    band_short: str | None = None  # the band text when ``band_text`` can't fit


@dataclass(frozen=True)
class FaceLayout:
    band: pygame.Rect
    name: pygame.Rect
    rows: tuple[pygame.Rect, ...]
    middle: pygame.Rect  # the rows' (or body's) area
    stats: pygame.Rect


# -- energy bars ----------------------------------------------------------------------


def bar_color(bars: float) -> pygame.Color:
    """Green with three bars or more, gold at 2-2½, orange at 1½ or fewer."""
    if bars > 2.5:
        return FRESH_GREEN
    if bars > 1.5:
        return MATCH_GOLD
    return TIRED_ORANGE


def draw_energy_bar(
    surface: pygame.Surface,
    rect: pygame.Rect,
    bars: float,
    *,
    flash_from: float | None = None,
    flash: float = 0.0,
) -> None:
    """Four segments; a half bar fills half a segment. The part above
    ``flash_from`` (bars just given back) is tinted ``REFILL_GREEN`` by ``flash``."""
    gap = 3 if rect.width >= 48 else 2
    width = (rect.width - 3 * gap) / 4
    color = bar_color(bars)
    radius = max(1, rect.height // 2 - 1)
    refill = flash > 0 and flash_from is not None and flash_from < bars
    glow = color.lerp(REFILL_GREEN, min(1.0, flash)) if refill else color
    for index in range(4):
        segment = pygame.Rect(round(rect.left + index * (width + gap)), rect.top, round(width), rect.height)
        pixel.rect(surface, MATCH_PANEL_EDGE_SOFT, segment, border_radius=radius)
        fill = max(0.0, min(1.0, bars - index))
        if fill > 0:
            part = segment.copy()
            part.width = max(2, round(segment.width * fill))
            pixel.rect(surface, color, part, border_radius=radius)
            if refill:
                start = max(0.0, min(1.0, flash_from - index))
                if start < fill:
                    lit = segment.copy()
                    lit.left = segment.left + round(segment.width * start)
                    lit.width = max(2, part.right - lit.left)
                    pixel.rect(surface, glow, lit, border_radius=radius)


def _star(surface: pygame.Surface, center: tuple[float, float], radius: float = 4.5) -> None:
    import math

    points = []
    for index in range(10):
        r = radius if index % 2 == 0 else radius * 0.45
        angle = -math.pi / 2 + index * math.pi / 5
        points.append((center[0] + r * math.cos(angle), center[1] + r * math.sin(angle)))
    pygame.draw.polygon(surface, MATCH_GOLD, points)


# -- text fitting ---------------------------------------------------------------------


SOFT_BREAKS = {"QUARTERBACK": "QUARTER-BACK"}  # only where the whole word cannot fit
NAME_SIZES = (TEXT_16, TEXT_15)  # the pixel font, then the narrow one


def _name_pieces(text: str) -> list[tuple[str, bool]]:
    """(piece, starts a new word): words, split after their own hyphens
    ('MAX-PROTECT' -> 'MAX-', 'PROTECT'); never inside a word otherwise."""
    pieces: list[tuple[str, bool]] = []
    for word in text.split():
        parts = word.split("-")
        for index, part in enumerate(parts):
            piece = part + ("-" if index < len(parts) - 1 else "")
            if piece:
                pieces.append((piece, index == 0))
    return pieces


def _line_height(font: pygame.font.Font) -> int:
    """Name lines sit closer than the font's own height (a dot between capitals)."""
    return 14 if font.get_height() == NARROW_HEIGHT else font.get_height() - 1


def _wrap_words(text: str, font: pygame.font.Font, width: int) -> list[str] | None:
    """Greedy wrap at spaces and hyphens, or None when one piece is too wide."""
    lines: list[str] = []
    for piece, new_word in _name_pieces(text):
        if font.size(piece)[0] > width:
            return None
        joined = f"{lines[-1]} {piece}" if lines and new_word else (lines[-1] + piece if lines else piece)
        if lines and font.size(joined)[0] <= width:
            lines[-1] = joined
        else:
            lines.append(piece)
    return lines


def wrap_label(text: str, font: pygame.font.Font, width: int) -> list[str] | None:
    """``text`` on as few lines as fit ``width``, breaking at spaces, and inside a word
    only after its own hyphen when the whole word is too wide; None when a piece
    still can't fit."""
    lines: list[str] = []
    for word in text.split():
        pieces = [word] if font.size(word)[0] <= width else _wrap_words(word, font, width)
        if pieces is None:
            return None
        for index, piece in enumerate(pieces):
            if lines and index == 0 and font.size(f"{lines[-1]} {piece}")[0] <= width:
                lines[-1] = f"{lines[-1]} {piece}"
            else:
                lines.append(piece)
    return lines


def fit_name(
    text: str, width: int, height: int, sizes: tuple[int, ...] = NAME_SIZES, max_lines: int = 3,
) -> tuple[pygame.font.Font, list[str], int]:
    """The biggest size whose words fit ``width`` on at most ``max_lines`` lines inside
    ``height``; returns (font, lines, line height). Falls back to the smallest size,
    fitted and truncated."""
    for size in sizes:
        font = plain_font(size)
        line_height = _line_height(font)
        # The narrow font may run two pixels nearer each edge to keep a word whole.
        lines = _wrap_words(text, font, width + (4 if size == NARROW_HEIGHT else 0))
        if lines is not None and len(lines) <= max_lines and len(lines) * line_height <= height:
            return font, lines, line_height
    font = plain_font(sizes[-1])
    for word, broken in SOFT_BREAKS.items():
        if word in text:  # break the long word where a reader would
            lines = _wrap_words(text.replace(word, broken), font, width + 4)
            if lines is not None:
                return font, lines, _line_height(font)
    _font, lines = fit_wrapped(text, width, (sizes[-1],), max_lines)
    return font, list(lines), _line_height(font)


# -- the face -------------------------------------------------------------------------


def _fit_body(text: str, width: int, height: int) -> tuple[pygame.font.Font, tuple[str, ...]]:
    """The body text wrapped in the narrow font."""
    return fit_wrapped(text, width, (TEXT_13,), max(1, height // BODY_LINE_HEIGHT))


def draw_band(
    surface: pygame.Surface, band: pygame.Rect, text: str, color, icon: str | None = None,
    short: str | None = None,
) -> None:
    """A colored band with its label (or ``short`` when it can't fit), and the sword or
    shield when both fit."""
    pixel.rect(surface, color, band)
    font = fitting_font(text, band.width - 4, TEXT_16)
    if short is not None and font.size(text)[0] > band.width - 2:
        text = short
        font = fitting_font(text, band.width - 4, TEXT_16)
    width = font.size(text)[0]
    if icon is not None:
        mark = pixel.icon(icon, MATCH_INK)
        if width + mark.get_width() + 8 <= band.width - 4:
            left = band.centerx - (width + mark.get_width() + 6) // 2
            surface.blit(mark, mark.get_rect(midleft=(left, band.centery)))
            blit_text(surface, font, text, MATCH_INK, band, midleft=(left + mark.get_width() + 6, band.centery))
            return
    blit_text(surface, font, text, MATCH_INK, band, center=band.center)


def band_icon(face: CardFace) -> str | None:
    """The sword on plays, the shield on defense calls."""
    if face.stops is not None:
        return "shield"
    return "sword" if face.cells is not None else None


def draw_card_face(
    surface: pygame.Surface,
    rect: pygame.Rect,
    face: CardFace,
    *,
    edge: pygame.Color = MATCH_PANEL_EDGE,
    border: int = 2,
    bottom_gap: int = 6,
) -> FaceLayout:
    """Draw ``face`` in ``rect`` (a ``bottom_gap`` strip left free at the bottom,
    for example the shop's price button) and return where each region went."""
    narrow = rect.width < NARROW_WIDTH
    pixel.shadow(surface, rect, 4)
    pixel.bevel(surface, rect, face.fill, edge, edge=border)
    inset = border + pixel.DOT
    band = pygame.Rect(rect.left + inset, rect.top + inset, rect.width - 2 * inset, BAND_HEIGHT - 2)
    draw_band(surface, band, face.band_text, face.band_color, band_icon(face), face.band_short)

    inner = rect.inflate(-12, 0)
    stats_height = STATS_HEIGHT if face.body is None else BONUS_STATS_HEIGHT
    stats = pygame.Rect(inner.left, rect.bottom - bottom_gap - stats_height, inner.width, stats_height)
    row_height = 38 if any(row.bars is not None for row in face.rows) else 38 if face.body is not None else 28
    middle_height = 2 * row_height + CARD_FACE_ROW_GAP
    if face.body is not None and rect.height - bottom_gap > 190:
        middle_height += 15  # a tall hand card has room for one more line
    middle = pygame.Rect(inner.left, stats.top - (2 if face.body is not None else 5) - middle_height, inner.width, middle_height)

    # Name (and the family when the name doesn't say it) between the band and rows,
    # inside the thick frame whatever this card's frame, so selecting a card never
    # changes its name's size or line breaks.
    thick = THICK_FRAME + pixel.DOT
    name_top = rect.top + thick + BAND_HEIGHT
    name_area = pygame.Rect(0, name_top, rect.width - 2 * thick, max(10, middle.top - name_top - 1))
    name_area.centerx = rect.centerx
    sizes = NAME_SIZES
    subtitle_font = plain_font(TEXT_10, False)
    subtitle_lines = (wrap_label(face.subtitle, subtitle_font, name_area.width + 4) or [face.subtitle]
                      ) if face.subtitle else []
    subtitle_height = len(subtitle_lines) * NARROW_STEP + 2 if subtitle_lines else 0
    font, lines, line_height = fit_name(face.name, name_area.width, name_area.height - subtitle_height, sizes)
    subtitle = face.subtitle
    if subtitle:
        bigger = fit_name(face.name, name_area.width, name_area.height, sizes)
        if bigger[0].get_height() > font.get_height():
            # The family line gives way to a bigger name.
            font, lines, line_height = bigger
            subtitle = None
    if subtitle and len(lines) * line_height + subtitle_height > name_area.height:
        subtitle = None  # no room even for the smallest name and the family: the name wins
        font, lines, line_height = fit_name(face.name, name_area.width, name_area.height, sizes)
    block = len(lines) * line_height + (subtitle_height if subtitle else 0)
    y = name_area.top + max(0, (name_area.height - block) // 2)
    for line in lines:
        blit_text(surface, font, line, MATCH_TEXT, rect, midtop=(rect.centerx, y))
        y += line_height
    if subtitle:
        for index, line in enumerate(subtitle_lines):
            blit_text(surface, subtitle_font, line, MATCH_MUTED, rect,
                      midtop=(rect.centerx, y + 1 + index * NARROW_STEP))

    # The two players (or a bonus card's effect).
    row_rects: list[pygame.Rect] = []
    if face.body is not None:
        pixel.rect(surface, MATCH_PANEL_DEEP, middle, border_radius=RADIUS_6)
        body_font, body_lines = _fit_body(face.body, middle.width - 2, middle.height - 4)
        step = min(15, (middle.height - 4) // len(body_lines))
        top = middle.centery - len(body_lines) * step // 2
        for index, line in enumerate(body_lines):
            blit_text(surface, body_font, line, MATCH_TEXT, middle,
                      midtop=(middle.centerx, top + index * step - 1))
    for index, row in enumerate(face.rows[:2]):
        row_rect = pygame.Rect(middle.left, middle.top + index * (row_height + CARD_FACE_ROW_GAP), middle.width, row_height)
        _draw_row(surface, row_rect, row, narrow)
        row_rects.append(row_rect)

    # Bottom.
    pixel.rect(surface, MATCH_PANEL_DEEP, stats)
    if face.cells is not None:
        _draw_cells(surface, stats, face.cells, match_font(TEXT_15 if narrow else TEXT_17))
    elif face.stops is not None:
        _draw_stops(surface, stats, rect, *face.stops)
    elif face.single is not None:
        value, caption, color = face.single
        value_font = match_font(TEXT_15 if narrow else TEXT_17)
        blit_text(surface, *fitted(value_font, value, stats.width - 4), color, stats,
                  midtop=(stats.centerx, stats.top))
        blit_text(surface, plain_font(TEXT_8), caption, MATCH_MUTED, stats, midbottom=(stats.centerx, stats.bottom - 2))
    return FaceLayout(band, name_area, tuple(row_rects), middle, stats)


# -- the shop's card (shop offers and the Playbook) ------------------------------------

SHOP_BAND_HEIGHT = 22
SHOP_CHIP_HEIGHT = 26
SHOP_STATS_HEIGHT = 44
SHOP_GAP = 6


def draw_shop_card(
    surface: pygame.Surface,
    rect: pygame.Rect,
    face: CardFace,
    *,
    edge: pygame.Color = MATCH_PANEL_EDGE,
    selected: bool = False,
    bottom_gap: int = 6,
) -> FaceLayout:
    """A shop or Playbook card as the shop mockup draws it, above a ``bottom_gap`` strip
    left for its price button: the type strip with its sword or shield, the name on up
    to two lines (three in the narrow font), the two position chips side by side, and
    the STOPS or EST YDS / CLOCK box. A bonus or service card shows its effect in place
    of the chips. ``edge`` is the rarity color; a selected card is framed in yellow
    with the rarity just inside."""
    if selected:
        inside = pixel.selected_panel(surface, rect, fill=SELECTED_FILL)
        pygame.draw.rect(surface, edge, inside.inflate(2 * pixel.DOT, 2 * pixel.DOT), pixel.DOT)
    else:
        pixel.shadow(surface, rect, 2 * pixel.DOT)
        inside = pixel.bevel(surface, rect, face.fill if face.body is not None else PANEL, edge,
                             edge=2 * pixel.DOT)
    band = pygame.Rect(inside.left, inside.top, inside.width, SHOP_BAND_HEIGHT)
    draw_band(surface, band, face.band_text, face.band_color, band_icon(face), face.band_short)
    inner = inside.inflate(-2 * pixel.DOT, 0)
    stats = pygame.Rect(inner.left, rect.bottom - bottom_gap - SHOP_STATS_HEIGHT, inner.width,
                        SHOP_STATS_HEIGHT)
    if face.body is not None:
        middle = pygame.Rect(inner.left, 0, inner.width, 0)
        name_area = pygame.Rect(inner.left, band.bottom + SHOP_GAP, inner.width, 0)
        font, lines, line_height = fit_name(face.name, inner.width, 40, NAME_SIZES, 2)
        name_area.height = len(lines) * line_height
        middle.top = name_area.bottom + SHOP_GAP
        middle.height = stats.top - SHOP_GAP - middle.top
    else:
        middle = pygame.Rect(inner.left, stats.top - SHOP_GAP - SHOP_CHIP_HEIGHT, inner.width,
                             SHOP_CHIP_HEIGHT)
        name_area = pygame.Rect(inner.left, band.bottom + 2, inner.width,
                                middle.top - 2 - band.bottom - 2)
        font, lines, line_height = fit_name(face.name, inner.width, name_area.height, NAME_SIZES)
    subtitle = face.subtitle
    subtitle_font = plain_font(TEXT_10, False)
    if subtitle and (len(lines) * line_height + NARROW_STEP + 2 > name_area.height
                     or subtitle_font.size(subtitle)[0] > inner.width):
        subtitle = None  # the family line gives way to the name
    block = len(lines) * line_height + (NARROW_STEP + 2 if subtitle else 0)
    y = name_area.top + max(0, (name_area.height - block) // 2)
    for line in lines:
        blit_text(surface, font, line, MATCH_TEXT, rect, midtop=(rect.centerx, y))
        y += line_height
    if subtitle:
        blit_text(surface, subtitle_font, subtitle, MATCH_MUTED, rect, midtop=(rect.centerx, y + 1))

    chips: list[pygame.Rect] = []
    if face.body is not None:
        pixel.inset(surface, middle)
        body_font, body_lines = _fit_body(face.body, middle.width - 8, middle.height - 4)
        step = min(15, (middle.height - 4) // len(body_lines))
        top = middle.centery - len(body_lines) * step // 2
        for index, line in enumerate(body_lines):
            blit_text(surface, body_font, line, MATCH_TEXT, middle,
                      midtop=(middle.centerx, top + index * step - 1))
    else:
        codes = face.rows[:2]
        width = (middle.width - SHOP_GAP * (len(codes) - 1)) // max(1, len(codes))
        for index, row in enumerate(codes):
            chip = pygame.Rect(middle.left + index * (width + SHOP_GAP), middle.top, width, middle.height)
            pygame.draw.rect(surface, MATCH_INK, chip)
            pygame.draw.rect(surface, MATCH_PANEL_HIGH, chip.inflate(-2 * pixel.DOT, -2 * pixel.DOT))
            chip_font = fitting_font(row.code, chip.width - 6, TEXT_16)
            blit_text(surface, chip_font, row.code, team().light, chip, center=(chip.centerx, chip.centery + 1))
            chips.append(chip)

    pixel.inset(surface, stats, BG0)
    if face.cells is not None:
        _draw_cells(surface, stats, face.cells, plain_font(TEXT_18))
    elif face.stops is not None:
        _draw_shop_stops(surface, stats, *face.stops)
    elif face.single is not None:
        value, caption, color = face.single
        value_font = plain_font(TEXT_18)
        blit_text(surface, *fitted(value_font, value, stats.width - 4), color, stats,
                  midtop=(stats.centerx, stats.top + 4))
        blit_text(surface, plain_font(TEXT_8), caption, MATCH_MUTED, stats,
                  midbottom=(stats.centerx, stats.bottom - 2))
    return FaceLayout(band, name_area, tuple(chips), middle, stats)


def _draw_shop_stops(surface: pygame.Surface, stats: pygame.Rect, label: str, color: pygame.Color) -> None:
    """The shield, then STOPS over the family, always whole: the family in the 5x7 font
    when it fits, else the narrow font (wrapped when even that is too wide)."""
    shield = pixel.draw_icon(surface, "shield", color, midleft=(stats.left + 8, stats.centery))
    column = pygame.Rect(shield.right + 8, stats.top, stats.right - 6 - shield.right - 8, stats.height)
    caption = plain_font(TEXT_9)
    font = fitting_font(label, column.width, TEXT_16)
    lines = [label] if font.size(label)[0] <= column.width else (wrap_label(label, font, column.width) or [label])
    narrow = font.get_height() == NARROW_HEIGHT
    steps = [NARROW_STEP + (0 if narrow else 2)] + [NARROW_STEP if narrow else font.get_height()] * len(lines)
    # The narrow font's capitals start 3 pixels down its line.
    y = stats.top + (stats.height - sum(steps)) // 2 - 3
    for index, line in enumerate(["STOPS", *lines]):
        blit_text(surface, caption if index == 0 else font, line, MATCH_MUTED if index == 0 else color,
                  stats, topleft=(column.left, y + (3 if index and not narrow else 0)))
        y += steps[index]


def _draw_stops(surface: pygame.Surface, stats: pygame.Rect, card: pygame.Rect, label: str,
                color: pygame.Color) -> None:
    """STOPS and the family, always whole: one line in the biggest font that fits, else
    stacked narrow lines (two under STOPS; three without it on the narrowest cards)."""
    caption_font = plain_font(TEXT_9)
    font = fitting_font(label, stats.width, TEXT_16)
    if font.size(label)[0] <= stats.width:
        blit_text(surface, caption_font, "STOPS", MATCH_MUTED, stats, midtop=(stats.centerx, stats.top + 3))
        blit_text(surface, font, label, color, stats, midbottom=(stats.centerx, stats.bottom - 2))
        return
    lines = wrap_label(label, font, stats.width) or [label]
    caption = len(lines) < 3
    if caption:
        lines = ["STOPS", *lines]
    top = stats.top + (stats.height - len(lines) * NARROW_STEP) // 2 - 3  # capitals start 3 down
    for index, line in enumerate(lines):
        blit_text(surface, font, line, MATCH_MUTED if caption and index == 0 else color, card,
                  midtop=(stats.centerx, top + index * NARROW_STEP))


def _draw_cells(surface: pygame.Surface, stats: pygame.Rect, cells, value_font) -> None:
    """The yards and clock boxes: side by side, or on a narrow card as two lines.
    Captions that share a first word ('BASE YDS', 'BASE CLOCK') and can't both fit
    become that one word under both values, so it is never lost."""
    caption_font = plain_font(TEXT_8)
    widths = [caption_font.size(caption)[0] for _value, caption in cells]
    half = stats.width // 2
    shared = {caption.split()[0] for _value, caption in cells}
    if (len(shared) == 1 and all(len(caption.split()) > 1 for _value, caption in cells)
            and max(widths) > half - 2):
        word = shared.pop()
        for index, (value, _caption) in enumerate(cells):
            cell = pygame.Rect(stats.left + index * half, stats.top,
                               stats.width - half if index else half, stats.height)
            blit_text(surface, *fitted(value_font, value, cell.width - 1), MATCH_TEXT, cell,
                      midtop=(cell.centerx, cell.top + 3))
        pygame.draw.line(surface, MATCH_PANEL_EDGE_SOFT, (stats.left + half, stats.top + 7),
                         (stats.left + half, stats.top + 20))
        blit_text(surface, caption_font, word, MATCH_MUTED, stats, midbottom=(stats.centerx, stats.bottom - 2))
        return
    if max(widths) > half - 2:
        wide = stats.width - widths[1] - 2  # the longer caption may take the wider cell
        if widths[0] + 2 <= wide:
            half = wide
        elif all(value_font.size(value)[0] + 3 + width <= stats.width + 4
                 for (value, _caption), width in zip(cells, widths)):
            # Each line may use the two spare pixels either side of the box.
            for index, (value, caption) in enumerate(cells):
                line = pygame.Rect(stats.left - 2, stats.top + 1 + index * (stats.height // 2 - 1),
                                   stats.width + 4, stats.height // 2 - 1)
                value_width = value_font.size(value)[0]
                left = line.centerx - (value_width + 3 + widths[index]) // 2
                blit_text(surface, value_font, value, MATCH_TEXT, line, midleft=(left, line.centery))
                blit_text(surface, caption_font, caption, MATCH_MUTED, line,
                          midleft=(left + value_width + 3, line.centery))
            return
    for index, (value, caption) in enumerate(cells):
        cell = pygame.Rect(stats.left + index * half, stats.top,
                           stats.width - half if index else half, stats.height)
        blit_text(surface, *fitted(value_font, value, cell.width - 1), MATCH_TEXT, cell,
                  midtop=(cell.centerx, cell.top + 3))
        if caption_font.size(caption)[0] > cell.width - 2:
            caption = caption.split()[-1]  # 'EST YDS' -> 'YDS' on the narrowest cards
        blit_text(surface, *fitted(caption_font, caption, cell.width - 2), MATCH_MUTED,
                  cell, midbottom=(cell.centerx, cell.bottom - 2))
    pygame.draw.line(surface, MATCH_PANEL_EDGE_SOFT, (stats.left + half, stats.top + 7),
                     (stats.left + half, stats.bottom - 7))


def _draw_row(surface: pygame.Surface, rect: pygame.Rect, row: FaceRow, narrow: bool) -> None:
    tired = row.bars is not None and row.bars <= 1.5
    pixel.rect(surface, CARD_TIRED_FILL if tired else MATCH_PANEL_DEEP, rect, border_radius=RADIUS_6)
    if tired:
        pixel.rect(surface, TIRED_ORANGE, rect, STROKE_1, border_radius=RADIUS_6)
    color = TIRED_ORANGE if tired else MATCH_TEXT
    if row.bars is None:
        blit_text(surface, match_font(TEXT_18 if narrow else TEXT_20), row.code, color, rect, center=rect.center)
    else:
        blit_text(surface, match_font(TEXT_16 if narrow else TEXT_18), row.code, color, rect,
                  midtop=(rect.centerx, rect.top + 4))
        draw_energy_bar(surface, pygame.Rect(rect.left + 6, rect.bottom - 13, rect.width - 12, 8), row.bars,
                        flash_from=row.flash_from, flash=row.flash)
    if row.perk:
        _star(surface, (rect.left + 8, rect.top + 8))


# -- building faces -------------------------------------------------------------------


def family_color(family: FootballCardFamily) -> pygame.Color:
    return PLAY_LINE_COLORS[play_family_kind(family)]


def run_or_pass(family: FootballCardFamily) -> str:
    return "RUN" if play_family_kind(family).value == "run" else "PASS"


def family_subtitle(name: str, family: FootballCardFamily) -> str | None:
    """The family under the name, only when the name doesn't already say it."""
    label = family.label.upper()
    return None if label in name.upper() else label


def position_code(position: FootballPosition) -> str:
    return POSITION_SHORT[position]


def _row_flash(
    flash: dict[FootballPosition, tuple[float, float]] | None, position: FootballPosition
) -> tuple[float | None, float]:
    """(bars before a refill, flash strength) for a row, or no flash."""
    if flash and position in flash:
        return flash[position]
    return None, 0.0


def play_face(
    definition: FootballPlayDefinition,
    *,
    cells: tuple[tuple[str, str], tuple[str, str]],
    bars: dict[FootballPosition, float] | None = None,
    perk_positions: frozenset[FootballPosition] = frozenset(),
    band_text: str | None = None,
    flash: dict[FootballPosition, tuple[float, float]] | None = None,
) -> CardFace:
    return CardFace(
        band_text=band_text or run_or_pass(definition.family),
        band_color=family_color(definition.family) if band_text is None else MATCH_FOCUS,
        name=definition.name.upper(),
        subtitle=family_subtitle(definition.name, definition.family),
        rows=tuple(
            FaceRow(position_code(position), bars[position] if bars is not None else None,
                    position in perk_positions, *_row_flash(flash, position))
            for position in definition.contributors
        ),
        cells=cells,
    )


def scheme_face(
    definition: FootballSchemeDefinition,
    *,
    bars: dict[FootballPosition, float] | None = None,
    flash: dict[FootballPosition, tuple[float, float]] | None = None,
) -> CardFace:
    color = family_color(definition.family)
    return CardFace(
        band_text="DEFENSE CALL",
        band_short="DEFENSE",
        band_color=color,
        name=definition.name.upper(),
        rows=tuple(
            FaceRow(position_code(position), bars[position] if bars is not None else None,
                    False, *_row_flash(flash, position))
            for position in definition.contributors
        ),
        stops=(definition.family.label.upper(), color),
    )


def bonus_box_text(definition: FootballBonusCardDefinition) -> str:
    """The effect in a bonus card's middle box, with the stamina (bars) it gives."""
    team = BONUS_CARD_TEAM_BARS
    if definition.offense_bars:
        return f"YOU {bars_gained_text(definition.action)} · RIVAL +{team} STA"
    return f"{bonus_effect(definition.action)} · BOTH +{team} STA"


def bonus_face(definition: FootballBonusCardDefinition) -> CardFace:
    challenge = definition.action is FootballBonusCardAction.CHALLENGE
    return CardFace(
        band_text="BONUS",
        band_color=MATCH_GOLD,
        name=definition.name.upper(),
        body=bonus_box_text(definition),
        single=("NO TIME" if challenge else "10s", "1/HALF", MATCH_GOLD),
        fill=CARD_BONUS_FILL,
    )


def service_face(service_line: str) -> CardFace:
    return CardFace(
        band_text="SERVICE",
        band_color=PLAY_LINE_OTHER,
        name="REMOVE 1 CARD",
        body="Remove one card from your playbook for good.",
        single=("-1", service_line, MATCH_TEXT),
    )


def shop_face(definition: CardDefinition, service_line: str = "PICK ANY COPY") -> CardFace:
    """The shop / Playbook face: no energy outside a match."""
    if definition is None:
        return service_face(service_line)
    if isinstance(definition, FootballBonusCardDefinition):
        return bonus_face(definition)
    if isinstance(definition, FootballPlayDefinition):
        yards = calculate_standardized_play_estimate(definition.action).expected_yards
        return play_face(definition, cells=((f"{yards:.1f}", "EST YDS"),
                                            (f"{definition.clock_seconds}s", "CLOCK")))
    return scheme_face(definition)


def card_band(definition: CardDefinition) -> pygame.Color:
    if definition is None:
        return PLAY_LINE_OTHER
    if isinstance(definition, FootballBonusCardDefinition):
        return MATCH_GOLD
    return family_color(definition.family)


def draw_play_card_face(
    surface: pygame.Surface,
    rect: pygame.Rect,
    definition: CardDefinition,
    rarity: object,
    *,
    bottom_gap: int,
    service_line: str = "PICK ANY COPY",
    selected: bool = False,
) -> pygame.Rect:
    """The shop / Playbook card above a ``bottom_gap`` footer strip; returns the
    inner rect."""
    face = shop_face(definition, service_line)
    draw_shop_card(surface, rect, face, edge=rarity_color(rarity), selected=selected, bottom_gap=bottom_gap)
    return rect.inflate(-12, 0)


# -- small cards (piles, popups, inspect panels) --------------------------------------


def card_identity(card_id: str, offensive: bool) -> tuple[str, str, pygame.Color, str]:
    """(name, band text, band color, positions 'QB · OL' or '') for a card id."""
    if offensive and card_id in BONUS_CARD_CATALOG:
        return BONUS_CARD_CATALOG[card_id].name, "BONUS", MATCH_GOLD, ""
    if offensive:
        play = OFFENSIVE_PLAY_CATALOG[card_id]
        codes = " · ".join(position_code(position) for position in play.contributors)
        return play.name, run_or_pass(play.family), family_color(play.family), codes
    scheme = DEFENSIVE_SCHEME_CATALOG[card_id]
    codes = " · ".join(position_code(position) for position in scheme.contributors)
    return scheme.name, "DEFENSE", family_color(scheme.family), codes


def definition_identity(definition: CardDefinition) -> tuple[str, str, pygame.Color, str]:
    if definition is None:
        return "Remove 1 Card", "SERVICE", PLAY_LINE_OTHER, ""
    if isinstance(definition, FootballBonusCardDefinition):
        return definition.name, "BONUS", MATCH_GOLD, ""
    codes = " · ".join(position_code(position) for position in definition.contributors)
    if isinstance(definition, FootballPlayDefinition):
        return definition.name, run_or_pass(definition.family), family_color(definition.family), codes
    return definition.name, "DEFENSE", family_color(definition.family), codes


def draw_identity_tile(
    surface: pygame.Surface, rect: pygame.Rect, identity: tuple[str, str, pygame.Color, str],
) -> None:
    """A tile in place of the old artwork (inspect panels, popups): the band and the
    positions big ("QB · OL"), or BONUS / SERVICE."""
    _name, band_text, band_color, codes = identity
    pixel.rect(surface, MATCH_PANEL_DEEP, rect, border_radius=RADIUS_7)
    band = pygame.Rect(rect.left, rect.top, rect.width, min(20, rect.height // 3))
    draw_band(surface, band, band_text, band_color)
    body = pygame.Rect(rect.left, band.bottom, rect.width, rect.bottom - band.bottom)
    text = codes or band_text
    font = fitting_font(text, body.width - 8, TEXT_16)
    blit_text(surface, font, text, MATCH_TEXT if codes else band_color, body, center=body.center)


def draw_mini_face(
    surface: pygame.Surface, rect: pygame.Rect, identity: tuple[str, str, pygame.Color, str],
    *, edge: pygame.Color = MATCH_PANEL_EDGE, border: int = 2,
) -> None:
    """A small card (deck / discard pile top, pile list): band, positions, name."""
    name, band_text, band_color, codes = identity
    fill = CARD_BONUS_FILL if band_text == "BONUS" else MATCH_PANEL_HIGH
    pixel.shadow(surface, rect, 2)
    pixel.bevel(surface, rect, fill, MATCH_GOLD if band_text == "BONUS" else edge, edge=border)
    inset = border + pixel.DOT
    band = pygame.Rect(rect.left + inset, rect.top + inset, rect.width - 2 * inset, 18)
    draw_band(surface, band, band_text, band_color)
    name_font, name_lines, step = fit_name(name.upper(), rect.width - 8, rect.height // 2, (TEXT_11,))
    name_height = len(name_lines) * step
    middle = pygame.Rect(rect.left, band.bottom, rect.width, rect.bottom - 5 - name_height - band.bottom)
    if codes:
        font = fitting_font(codes, rect.width - 8, TEXT_16)
        blit_text(surface, font, codes, MATCH_TEXT, middle, center=middle.center)
    for index, line in enumerate(reversed(name_lines)):
        blit_text(surface, name_font, line, MATCH_TEXT, rect,
                  midbottom=(rect.centerx, rect.bottom - 5 - index * step))


__all__ = [
    "CardFace", "FaceLayout", "FaceRow", "bar_color", "bonus_face", "card_band", "card_identity",
    "definition_identity", "draw_card_face", "draw_energy_bar", "draw_identity_tile",
    "draw_mini_face", "draw_play_card_face", "draw_shop_card", "family_color", "family_subtitle", "fit_name",
    "play_face", "run_or_pass", "scheme_face", "service_face", "shop_face",
]
