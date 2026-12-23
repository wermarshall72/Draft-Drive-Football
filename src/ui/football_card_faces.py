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

from dataclasses import dataclass, field, replace

import pygame

from src.ui import pixel
from src.ui.pixel_font import NARROW_HEIGHT
from src.ui.style import (
    CARD_FACE_ROW_GAP,
    CARD_TAG_SIZE,
    CARD_BONUS_FILL,
    CARD_TIRED_FILL,
    FRESH_GREEN,
    REFILL_GREEN,
    TIRED_ORANGE,
    RADIUS_6,
    RADIUS_7,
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
from src.engine.football_card_upgrades import CARD_UPGRADE_POWER
from src.engine.football_enums import (
    FootballBonusCardAction,
    FootballCardFamily,
    FootballCardUpgrade,
    FootballPosition,
)
from src.engine.football_estimates import calculate_standardized_play_estimate
from src.ui.football_card_tags import CardTag, plain_tag, tag_color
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

BAND_HEIGHT = 26
NARROW_WIDTH = 90  # below this, the smaller size set
STATS_HEIGHT = 44
BONUS_STATS_HEIGHT = 30  # a bonus card's, which leaves its text more room
BODY_LINE_HEIGHT = 12  # the closest bonus text lines may sit (15 when there is room)
NARROW_STEP = 13  # stacked narrow-font lines (its capitals are 10 pixels tall)
THICK_FRAME = 4  # a selected or active card's frame; the name fits inside it either way
# A player row on a hand card: the position code and its energy pips on one line
# ("QB" then four pips), as in the match mockup.
ROW_HEIGHT = 22
PIP_GAP = 2
PIP_HEIGHT = 10
MAX_PIP_WIDTH = 10
# Every STOPS label (hand, shop, Playbook, pile list) draws its family in this one
# size: the narrow font, the size that keeps PLAY-ACTION PASS whole on the
# narrowest (72 px) hand card.
STOPS_SIZE = TEXT_9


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
    tag: CardTag | None = None  # a plan step 22D card's situation tag, above the rows
    # The copy's card upgrades (plan step 22G), as marks at the band's right end.
    upgrades: tuple[FootballCardUpgrade, ...] = ()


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


def draw_energy_pips(
    surface: pygame.Surface,
    rect: pygame.Rect,
    bars: float,
    *,
    flash_from: float | None = None,
    flash: float = 0.0,
) -> None:
    """Four pips right-aligned in ``rect`` (the energy bar's segments, colors, half
    bars, and refill flash, drawn as the mockup's square pips)."""
    width = max(2, min(MAX_PIP_WIDTH, (rect.width - 3 * PIP_GAP) // 4))
    height = min(PIP_HEIGHT, rect.height)
    color = bar_color(bars)
    refill = flash > 0 and flash_from is not None and flash_from < bars
    glow = color.lerp(REFILL_GREEN, min(1.0, flash)) if refill else color
    left = rect.right - (4 * width + 3 * PIP_GAP)
    top = rect.centery - height // 2
    for index in range(4):
        pip = pygame.Rect(left + index * (width + PIP_GAP), top, width, height)
        pygame.draw.rect(surface, PANEL, pip)
        fill = max(0.0, min(1.0, bars - index))
        if fill > 0:
            part = pip.copy()
            part.width = max(1, round(pip.width * fill))
            pygame.draw.rect(surface, color, part)
            if refill:
                start = max(0.0, min(1.0, flash_from - index))
                if start < fill:
                    lit = part.copy()
                    lit.left = pip.left + round(pip.width * start)
                    lit.width = max(1, part.right - lit.left)
                    pygame.draw.rect(surface, glow, lit)


def pip_area_width(card_width: int) -> int:
    """How wide a row's pips are on a hand card ``card_width`` wide."""
    row = card_width - 2 * (THICK_FRAME + pixel.DOT)
    room = row - 4 - plain_font(TEXT_16).size("QB")[0] - 4 - 2
    width = max(2, min(MAX_PIP_WIDTH, (room - 3 * PIP_GAP) // 4))
    return 4 * width + 3 * PIP_GAP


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
    pixel_lines: int | None = None,
) -> tuple[pygame.font.Font, list[str], int]:
    """The biggest size whose words fit ``width`` on at most ``max_lines`` lines inside
    ``height`` (``pixel_lines`` for the 5x7 font, when given); returns (font, lines,
    line height). Falls back to the smallest size, fitted and truncated."""
    for size in sizes:
        font = plain_font(size)
        line_height = _line_height(font)
        narrow = size == NARROW_HEIGHT
        limit = max_lines if narrow or pixel_lines is None else min(max_lines, pixel_lines)
        # The narrow font may run two pixels nearer each edge to keep a word whole.
        lines = _wrap_words(text, font, width + (4 if narrow else 0))
        if lines is not None and len(lines) <= limit and len(lines) * line_height <= height:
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


def band_label(text: str, width: int, icon: str | None = None, short: str | None = None,
               ) -> tuple[pygame.font.Font, str, bool]:
    """(font, text, with the icon) for a band ``width`` wide: the full label whenever
    it fits (so a defense card says DEFENSE CALL), in the 5x7 font when it can, else
    the narrow one; the icon goes before the text shrinks; ``short`` only when the
    full label can't fit even in the narrow font."""
    big = plain_font(TEXT_16)
    mark = pixel.icon(icon, MATCH_INK).get_width() + 8 if icon is not None else None
    labels = [text] + ([short] if short else [])
    for label in labels:
        for font in (big, plain_font(NARROW_HEIGHT)):
            label_width = font.size(label)[0]
            if mark is not None and label_width + mark <= width - 4:
                return font, label, True
            if label_width <= width - 2:
                return font, label, False
    return plain_font(NARROW_HEIGHT), labels[-1], False


# -- card upgrade marks (plan step 22G) ------------------------------------------------

UPGRADE_MARK_GAP = 3
UPGRADE_ROW_HEIGHT = 16  # the marks' row, just under the band


def _power_mark_text() -> str:
    return f"+{CARD_UPGRADE_POWER:g}"


def _mark_width(upgrade: FootballCardUpgrade) -> int:
    if upgrade is FootballCardUpgrade.POWER:
        return plain_font(TEXT_11).size(_power_mark_text())[0] + 8
    return 3 * 4 + 2 * 2 + 8  # three full pips


def upgrade_marks_width(upgrades: tuple[FootballCardUpgrade, ...]) -> int:
    """The marks' total width (0 without upgrades)."""
    if not upgrades:
        return 0
    return sum(_mark_width(upgrade) for upgrade in upgrades) + UPGRADE_MARK_GAP * (len(upgrades) - 1)


def draw_upgrade_marks(
    surface: pygame.Surface, row: pygame.Rect, upgrades: tuple[FootballCardUpgrade, ...],
) -> list[pygame.Rect]:
    """The copy's upgrade marks, centred in ``row`` (just under a card's band): a
    gold "+3" for a Power Upgrade, three full green pips for a No-Tire Upgrade (its
    players' energy stays full). Returns each mark's rect."""
    height = max(10, min(14, row.height - 2))
    left = row.centerx - upgrade_marks_width(upgrades) // 2
    rects = []
    for upgrade in upgrades:
        mark = pygame.Rect(left, row.centery - height // 2, _mark_width(upgrade), height)
        pixel.rect(surface, MATCH_INK, mark, border_radius=RADIUS_6)
        if upgrade is FootballCardUpgrade.POWER:
            blit_text(surface, plain_font(TEXT_11), _power_mark_text(), MATCH_GOLD, mark.inflate(2, 2),
                      center=mark.center)
        else:
            for index in range(3):
                pixel.rect(surface, FRESH_GREEN,
                           pygame.Rect(mark.left + 4 + index * 6, mark.top + 3, 4, height - 6))
        rects.append(mark)
        left = mark.right + UPGRADE_MARK_GAP
    return rects


def upgrade_sentences(upgrades: tuple[FootballCardUpgrade, ...]) -> tuple[str, ...]:
    """One plain sentence per card upgrade, for tooltips and inspect panels."""
    sentences = {
        FootballCardUpgrade.POWER: f"Power Upgrade: both its players get +{CARD_UPGRADE_POWER:g} power.",
        FootballCardUpgrade.NO_TIRE: "No-Tire Upgrade: its players lose no bars.",
    }
    return tuple(sentences[upgrade] for upgrade in upgrades)


def draw_band(
    surface: pygame.Surface, band: pygame.Rect, text: str, color, icon: str | None = None,
    short: str | None = None, fit_width: int | None = None,
) -> None:
    """A colored band with its label (or ``short`` when it can't fit), and the sword or
    shield when both fit. ``fit_width`` chooses the label for a narrower band (a hand
    card's thick selected frame), so selecting a card never changes it."""
    pixel.rect(surface, color, band)
    font, text, with_icon = band_label(text, fit_width or band.width, icon, short)
    width = font.size(text)[0]
    if with_icon and icon is not None:
        mark = pixel.icon(icon, MATCH_INK)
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


def stops_lines(label: str, width: int) -> list[str]:
    """A family under STOPS in ``STOPS_SIZE``, wrapped to ``width`` (inside a word only
    after its own hyphen); never shortened."""
    font = plain_font(STOPS_SIZE)
    if font.size(label)[0] <= width:
        return [label]
    return wrap_label(label, font, width + 4) or [label]


def stops_height(width: int) -> int:
    """The STOPS box on a hand card ``width`` wide: STOPS over as many lines as the
    longest family takes there, so every defense card of a hand matches."""
    families = {definition.family.label.upper() for definition in DEFENSIVE_SCHEME_CATALOG.values()}
    lines = max(len(stops_lines(label, width - 12)) for label in families)
    return max(STATS_HEIGHT, (lines + 1) * NARROW_STEP + 8)


def tag_lines(tag: CardTag | None, width: int) -> list[str]:
    """The tag in the narrow font, on as few lines as fit ``width`` (breaking at
    spaces), never shortened."""
    if tag is None:
        return []
    return wrap_label(tag.text, plain_font(CARD_TAG_SIZE), width + 4) or [tag.text]


def _draw_tag(surface: pygame.Surface, rect: pygame.Rect, lines: list[str], bottom: int,
              tag: CardTag, step: int = NARROW_STEP) -> None:
    """The tag's lines centred in ``rect``, ending at ``bottom``."""
    font = plain_font(CARD_TAG_SIZE)
    top = bottom - len(lines) * step - 2
    for index, line in enumerate(lines):
        blit_text(surface, font, line, tag_color(tag), rect,
                  midtop=(rect.centerx, top + index * step - 2))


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
    for example the shop's price button) and return where each region went.

    The match mockup's card: the band, the name in the 5x7 font on up to two lines
    (the narrow font, on up to three, when it can't), one row per player (the code
    and its four energy pips), then EST YDS / CLOCK or STOPS. Everything is placed
    inside the thick selected frame, so selecting a card changes no font or line."""
    narrow = rect.width < NARROW_WIDTH
    pixel.shadow(surface, rect, 4)
    pixel.bevel(surface, rect, face.fill, edge, edge=border)
    inset = border + pixel.DOT
    thick = THICK_FRAME + pixel.DOT
    band = pygame.Rect(rect.left + inset, rect.top + inset, rect.width - 2 * inset, BAND_HEIGHT - 2)
    draw_band(surface, band, face.band_text, face.band_color, band_icon(face), face.band_short,
              fit_width=rect.width - 2 * thick)

    inner = rect.inflate(-2 * thick, 0)
    if face.body is not None:
        stats_height = BONUS_STATS_HEIGHT
    elif face.stops is not None:
        stats_height = stops_height(rect.width)
    else:
        stats_height = STATS_HEIGHT
    stats = pygame.Rect(inner.left, rect.bottom - bottom_gap - stats_height, inner.width, stats_height)
    if face.body is not None:
        middle_height = 2 * 38 + CARD_FACE_ROW_GAP
        if rect.height - bottom_gap > 190:
            middle_height += 15  # a tall hand card has room for one more line
        # The name keeps room for three narrow lines (a long name on a narrow card).
        room = stats.top - 2 - (rect.top + thick + BAND_HEIGHT - 2) - 3 * _line_height(plain_font(TEXT_15)) - 2
        middle_height = max(2 * 30, min(middle_height, room))
        middle = pygame.Rect(inner.left, stats.top - 2 - middle_height, inner.width, middle_height)
    else:
        rows = max(1, len(face.rows[:2]))
        middle_height = rows * ROW_HEIGHT + (rows - 1) * CARD_FACE_ROW_GAP
        middle = pygame.Rect(inner.left, stats.top - CARD_FACE_ROW_GAP - middle_height,
                             inner.width, middle_height)

    # Name (and the family when the name doesn't say it) between the band and rows.
    name_top = rect.top + thick + BAND_HEIGHT - 2  # just under the band, selected or not
    if face.upgrades:  # a copy's card upgrades: their marks' row comes first
        draw_upgrade_marks(surface, pygame.Rect(inner.left, name_top, inner.width, UPGRADE_ROW_HEIGHT),
                           face.upgrades)
        name_top += UPGRADE_ROW_HEIGHT
    name_area = pygame.Rect(0, name_top, rect.width - 2 * thick, max(10, middle.top - name_top - 1))
    name_area.centerx = rect.centerx
    # A special card's tag sits just above the rows; the name keeps the rest.
    tags = tag_lines(face.tag, name_area.width)
    if tags:
        tag_bottom = name_area.bottom
        name_area.height = max(10, name_area.height - len(tags) * NARROW_STEP - 2)
        _draw_tag(surface, rect, tags, tag_bottom, face.tag)
    sizes = NAME_SIZES
    subtitle_font = plain_font(TEXT_10, False)
    subtitle_lines = (wrap_label(face.subtitle, subtitle_font, name_area.width + 4) or [face.subtitle]
                      ) if face.subtitle else []
    subtitle_height = len(subtitle_lines) * NARROW_STEP + 2 if subtitle_lines else 0

    def fit(height: int):
        return fit_name(face.name, name_area.width, height, sizes, pixel_lines=2)

    font, lines, line_height = fit(name_area.height - subtitle_height)
    subtitle = face.subtitle
    if subtitle:
        bigger = fit(name_area.height)
        if bigger[0].get_height() > font.get_height():
            # The family line gives way to a bigger name.
            font, lines, line_height = bigger
            subtitle = None
    if subtitle and len(lines) * line_height + subtitle_height > name_area.height:
        subtitle = None  # no room even for the smallest name and the family: the name wins
        font, lines, line_height = fit(name_area.height)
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
        row_rect = pygame.Rect(middle.left, middle.top + index * (ROW_HEIGHT + CARD_FACE_ROW_GAP),
                               middle.width, ROW_HEIGHT)
        _draw_row(surface, row_rect, row)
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
        if face.upgrades:  # a copy's card upgrades: their marks' row comes first
            draw_upgrade_marks(surface, pygame.Rect(inner.left, name_area.top, inner.width,
                                                    UPGRADE_ROW_HEIGHT), face.upgrades)
            name_area.top += UPGRADE_ROW_HEIGHT
            name_area.height -= UPGRADE_ROW_HEIGHT
        tags = tag_lines(face.tag, inner.width)
        if tags:  # a special card's tag just above the chips
            tag_bottom = name_area.bottom
            name_area.height -= len(tags) * NARROW_STEP + 2
            _draw_tag(surface, rect, tags, tag_bottom, face.tag)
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
    """The shield, then STOPS over the family in ``STOPS_SIZE``, always whole."""
    shield = pixel.draw_icon(surface, "shield", color, midleft=(stats.left + 8, stats.centery))
    column = pygame.Rect(shield.right + 8, stats.top, stats.right - 6 - shield.right - 8, stats.height)
    font = plain_font(STOPS_SIZE)
    lines = stops_lines(label, column.width)
    # The narrow font's capitals start 3 pixels down its line.
    y = stats.top + (stats.height - (len(lines) + 1) * NARROW_STEP) // 2 - 3
    for index, line in enumerate(["STOPS", *lines]):
        blit_text(surface, font, line, MATCH_MUTED if index == 0 else color,
                  stats, topleft=(column.left, y + index * NARROW_STEP))


def _draw_stops(surface: pygame.Surface, stats: pygame.Rect, card: pygame.Rect, label: str,
                color: pygame.Color) -> None:
    """STOPS over the family in ``STOPS_SIZE``, wrapped to the box, never shortened."""
    font = plain_font(STOPS_SIZE)
    lines = ["STOPS", *stops_lines(label, stats.width)]
    top = stats.top + (stats.height - len(lines) * NARROW_STEP) // 2 - 3  # capitals start 3 down
    for index, line in enumerate(lines):
        blit_text(surface, font, line, MATCH_MUTED if index == 0 else color, card,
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


def _draw_row(surface: pygame.Surface, rect: pygame.Rect, row: FaceRow) -> None:
    """One player: the position code at the left and, in a match, its four energy pips
    at the right; a TIRED player's row turns orange. A ready perk puts a gold star on
    the row's corner."""
    tired = row.bars is not None and row.bars <= 1.5
    pygame.draw.rect(surface, CARD_TIRED_FILL if tired else MATCH_INK, rect)
    if tired:
        pygame.draw.rect(surface, TIRED_ORANGE, rect, pixel.DOT)
    color = TIRED_ORANGE if tired else team().light
    font = plain_font(TEXT_16)
    if row.bars is None:
        blit_text(surface, font, row.code, color, rect, center=(rect.centerx, rect.centery + 1))
    else:
        code = blit_text(surface, font, row.code, color, rect, midleft=(rect.left + 4, rect.centery + 1))
        pips = pygame.Rect(code.right + 4, rect.top, rect.right - 2 - code.right - 4, rect.height)
        draw_energy_pips(surface, pips, row.bars, flash_from=row.flash_from, flash=row.flash)
    if row.perk:
        pixel.draw_icon(surface, "star", scale=1, center=(rect.left + 1, rect.top + 1))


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
    tag: CardTag | None = None,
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
        tag=tag,
    )


def scheme_face(
    definition: FootballSchemeDefinition,
    *,
    bars: dict[FootballPosition, float] | None = None,
    flash: dict[FootballPosition, tuple[float, float]] | None = None,
    tag: CardTag | None = None,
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
        tag=tag,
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


def service_face(service_line: str, upgrade: FootballCardUpgrade | None = None) -> CardFace:
    """Remove One Card, or a card upgrade (plan step 22G) when ``upgrade`` is given."""
    if upgrade is FootballCardUpgrade.POWER:
        return CardFace(
            band_text="SERVICE", band_color=PLAY_LINE_OTHER, name="POWER UPGRADE",
            body=f"One play or defense call: both its players +{CARD_UPGRADE_POWER:g} power.",
            single=(_power_mark_text(), service_line, MATCH_GOLD),
        )
    if upgrade is FootballCardUpgrade.NO_TIRE:
        return CardFace(
            band_text="SERVICE", band_color=PLAY_LINE_OTHER, name="NO-TIRE UPGRADE",
            body="One play or defense call: its players lose no bars.",
            single=("NO TIRE", service_line, FRESH_GREEN),
        )
    return CardFace(
        band_text="SERVICE",
        band_color=PLAY_LINE_OTHER,
        name="REMOVE 1 CARD",
        body="Remove one card from your playbook for good.",
        single=("-1", service_line, MATCH_TEXT),
    )


def shop_face(
    definition: CardDefinition, service_line: str = "PICK ANY COPY",
    service: FootballCardUpgrade | None = None,
) -> CardFace:
    """The shop / Playbook face: no energy outside a match. With no definition, a
    service: Remove One Card, or the card upgrade ``service``."""
    if definition is None:
        return service_face(service_line, service)
    if isinstance(definition, FootballBonusCardDefinition):
        return bonus_face(definition)
    if isinstance(definition, FootballPlayDefinition):
        yards = calculate_standardized_play_estimate(definition.action).expected_yards
        return play_face(definition, cells=((f"{yards:.1f}", "EST YDS"),
                                            (f"{definition.clock_seconds}s", "CLOCK")),
                         tag=plain_tag(definition))
    return scheme_face(definition, tag=plain_tag(definition))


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
    upgrades: tuple[FootballCardUpgrade, ...] = (),
    service: FootballCardUpgrade | None = None,
) -> pygame.Rect:
    """The shop / Playbook card above a ``bottom_gap`` footer strip; returns the
    inner rect. ``upgrades`` marks an owned copy's card upgrades (Playbook);
    ``service`` names the card-upgrade service on a definition-less card."""
    face = shop_face(definition, service_line, service)
    if upgrades:
        face = replace(face, upgrades=upgrades)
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


def definition_identity(
    definition: CardDefinition, service: FootballCardUpgrade | None = None,
) -> tuple[str, str, pygame.Color, str]:
    if definition is None:
        if service is not None:
            name = "Power Upgrade" if service is FootballCardUpgrade.POWER else "No-Tire Upgrade"
            return name, "SERVICE", PLAY_LINE_OTHER, ""
        return "Remove 1 Card", "SERVICE", PLAY_LINE_OTHER, ""
    if isinstance(definition, FootballBonusCardDefinition):
        return definition.name, "BONUS", MATCH_GOLD, ""
    codes = " · ".join(position_code(position) for position in definition.contributors)
    if isinstance(definition, FootballPlayDefinition):
        return definition.name, run_or_pass(definition.family), family_color(definition.family), codes
    return definition.name, "DEFENSE", family_color(definition.family), codes


def draw_identity_tile(
    surface: pygame.Surface, rect: pygame.Rect, identity: tuple[str, str, pygame.Color, str],
    upgrades: tuple[FootballCardUpgrade, ...] = (), tag: CardTag | None = None,
) -> None:
    """A tile in place of the old artwork (inspect panels, popups): the band and the
    positions big ("QB · OL"), or BONUS / SERVICE, with a copy's upgrade marks and a
    special card's ``tag`` along the bottom."""
    _name, band_text, band_color, codes = identity
    pixel.rect(surface, MATCH_PANEL_DEEP, rect, border_radius=RADIUS_7)
    band = pygame.Rect(rect.left, rect.top, rect.width, min(20, rect.height // 3))
    draw_band(surface, band, band_text, band_color)
    top = band.bottom
    if upgrades:
        draw_upgrade_marks(surface, pygame.Rect(rect.left, top + 2, rect.width, UPGRADE_ROW_HEIGHT), upgrades)
        top += UPGRADE_ROW_HEIGHT + 2
    body = pygame.Rect(rect.left, top, rect.width, rect.bottom - top)
    tags = tag_lines(tag, rect.width - 8)
    if tags:
        _draw_tag(surface, rect, tags, rect.bottom - 2, tag)
        body.height -= len(tags) * NARROW_STEP + 2
    text = codes or band_text
    font = fitting_font(text, body.width - 8, TEXT_16)
    blit_text(surface, font, text, MATCH_TEXT if codes else band_color, body, center=body.center)


MINI_TIGHT_STEP = 12  # the narrow font's letters are 10 px tall
MINI_CODES_HEIGHT = 12


def draw_mini_face(
    surface: pygame.Surface, rect: pygame.Rect, identity: tuple[str, str, pygame.Color, str],
    *, edge: pygame.Color = MATCH_PANEL_EDGE, border: int = 2,
    upgrades: tuple[FootballCardUpgrade, ...] = (), tag: CardTag | None = None,
) -> None:
    """A small card (deck / discard pile top, Read Keys): band, positions, name, a
    special card's ``tag`` under the name, and a copy's upgrade marks."""
    name, band_text, band_color, codes = identity
    fill = CARD_BONUS_FILL if band_text == "BONUS" else MATCH_PANEL_HIGH
    pixel.shadow(surface, rect, 2)
    pixel.bevel(surface, rect, fill, MATCH_GOLD if band_text == "BONUS" else edge, edge=border)
    inset = border + pixel.DOT
    band = pygame.Rect(rect.left + inset, rect.top + inset, rect.width - 2 * inset, 18)
    draw_band(surface, band, band_text, band_color)
    top = band.bottom
    if upgrades:
        draw_upgrade_marks(surface, pygame.Rect(band.left, top + 1, band.width, UPGRADE_ROW_HEIGHT), upgrades)
        top += UPGRADE_ROW_HEIGHT + 1
    name_font, name_lines, step = fit_name(name.upper(), rect.width - 8, rect.height // 2, (TEXT_11,))
    tags = tag_lines(tag, rect.width - 8)
    name_bottom = rect.bottom - 5
    tag_step = NARROW_STEP
    if name_bottom - top < len(name_lines) * step + len(tags) * tag_step + 2:
        step = tag_step = MINI_TIGHT_STEP  # upgrade marks over a long name and a long tag
    if tags:
        _draw_tag(surface, rect, tags, name_bottom, tag, tag_step)
        name_bottom -= len(tags) * tag_step + 2
    middle = pygame.Rect(rect.left, top, rect.width, name_bottom - len(name_lines) * step - top)
    if codes and middle.height >= MINI_CODES_HEIGHT:  # the name and tag come before the positions
        font = fitting_font(codes, rect.width - 8, TEXT_16)
        blit_text(surface, font, codes, MATCH_TEXT, middle, center=middle.center)
    for index, line in enumerate(reversed(name_lines)):
        blit_text(surface, name_font, line, MATCH_TEXT, rect,
                  midbottom=(rect.centerx, name_bottom - index * step))


__all__ = [
    "CardFace", "FaceLayout", "FaceRow", "bar_color", "bonus_face", "card_band", "card_identity",
    "definition_identity", "draw_card_face", "draw_energy_bar", "draw_identity_tile",
    "draw_mini_face", "draw_play_card_face", "draw_shop_card", "family_color", "family_subtitle", "fit_name",
    "play_face", "run_or_pass", "scheme_face", "service_face", "shop_face",
]
