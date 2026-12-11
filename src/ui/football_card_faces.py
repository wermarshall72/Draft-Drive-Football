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

from src.ui.style import (
    CARD_FACE_ROW_GAP,
    CARD_BONUS_FILL,
    CARD_TIRED_FILL,
    FRESH_GREEN,
    REFILL_GREEN,
    TIRED_ORANGE,
    RADIUS_6,
    RADIUS_7,
    RADIUS_8,
    RADIUS_10,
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
    TEXT_12,
    TEXT_13,
    TEXT_14,
    TEXT_15,
    TEXT_16,
    TEXT_17,
    TEXT_18,
    TEXT_20,
    TEXT_22,
    TEXT_24,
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
from src.ui.football_ui_kit import (
    audit_text,
    blit_text,
    fit_wrapped,
    match_font,
    plain_font,
    rarity_color,
)
from src.ui.text import fit_text, wrap_text_lines

CardDefinition = FootballPlayDefinition | FootballSchemeDefinition | FootballBonusCardDefinition | None

BAND_HEIGHT = 22
NARROW_WIDTH = 90  # below this, the smaller size set
STATS_HEIGHT = 40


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
        pygame.draw.rect(surface, MATCH_PANEL_EDGE_SOFT, segment, border_radius=radius)
        fill = max(0.0, min(1.0, bars - index))
        if fill > 0:
            part = segment.copy()
            part.width = max(2, round(segment.width * fill))
            pygame.draw.rect(surface, color, part, border_radius=radius)
            if refill:
                start = max(0.0, min(1.0, flash_from - index))
                if start < fill:
                    lit = segment.copy()
                    lit.left = segment.left + round(segment.width * start)
                    lit.width = max(2, part.right - lit.left)
                    pygame.draw.rect(surface, glow, lit, border_radius=radius)


def _star(surface: pygame.Surface, center: tuple[float, float], radius: float = 4.5) -> None:
    import math

    points = []
    for index in range(10):
        r = radius if index % 2 == 0 else radius * 0.45
        angle = -math.pi / 2 + index * math.pi / 5
        points.append((center[0] + r * math.cos(angle), center[1] + r * math.sin(angle)))
    pygame.draw.polygon(surface, MATCH_GOLD, points)


# -- text fitting ---------------------------------------------------------------------


NAME_SQUEEZE = 0.75  # a single long word may be drawn down to 75% of its width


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


def _wrap_words(text: str, font: pygame.font.Font, width: int) -> list[str] | None:
    """Greedy wrap at spaces and hyphens, or None when one piece is too wide even
    squeezed. A line holding one piece may be up to ``width / NAME_SQUEEZE`` wide
    (drawn squeezed); a line joining pieces must fit ``width``."""
    lines: list[str] = []
    for piece, new_word in _name_pieces(text):
        if font.size(piece)[0] > width / NAME_SQUEEZE:
            return None
        joined = f"{lines[-1]} {piece}" if lines and new_word else (lines[-1] + piece if lines else piece)
        if lines and font.size(joined)[0] <= width:
            lines[-1] = joined
        else:
            lines.append(piece)
    return lines


def fit_name(
    text: str, width: int, height: int, sizes: tuple[int, ...], max_lines: int = 3,
) -> tuple[pygame.font.Font, list[str], int]:
    """The biggest size whose words fit ``width`` (a lone long word squeezed to at
    most 75%) on at most ``max_lines`` lines inside ``height``; returns (font,
    lines, line height). Falls back to the smallest size, fitted and truncated."""
    for size in sizes:
        font = plain_font(size)
        line_height = font.get_height() - 3
        lines = _wrap_words(text, font, width)
        if lines is not None and len(lines) <= max_lines and len(lines) * line_height <= height:
            return font, lines, line_height
    font = plain_font(sizes[-1])
    _font, lines = fit_wrapped(text, width, (sizes[-1],), max_lines)
    return font, list(lines), font.get_height() - 3


def blit_name_line(
    surface: pygame.Surface, font: pygame.font.Font, line: str, color, center_x: int, top: int, width: int,
    container: pygame.Rect,
) -> pygame.Rect:
    """Draw one name line centred at ``center_x``, squeezed sideways to ``width``
    when it is wider."""
    image = font.render(line, True, color)
    if image.get_width() > width:
        image = pygame.transform.smoothscale(image, (width, image.get_height()))
    rect = surface.blit(image, image.get_rect(midtop=(center_x, top)))
    audit_text(line, rect, container)
    return rect


# -- the face -------------------------------------------------------------------------


def _fit_body(text: str, width: int, height: int) -> tuple[pygame.font.Font, tuple[str, ...]]:
    """The largest body size (13 down to 8) whose wrapped lines fit the box, never
    splitting a word while a smaller size keeps it whole."""
    sizes = (TEXT_13, TEXT_12, TEXT_11, TEXT_10, TEXT_9, TEXT_8)
    for index, size in enumerate(sizes):
        if any(plain_font(size).size(word)[0] > width for word in text.split()):
            continue
        lines_fit = max(1, height // plain_font(size).get_height())
        font, lines = fit_wrapped(text, width, sizes[index:index + 1], lines_fit)
        if len(wrap_text_lines(text, font, width)) <= lines_fit:
            return font, lines
    return fit_wrapped(text, width, sizes[-1:], max(1, height // plain_font(sizes[-1]).get_height()))


def _band_text(face: CardFace, width: int, narrow: bool) -> tuple[pygame.font.Font, str]:
    """The band's font and text: the full text at the largest size from 14 (12 when
    narrow) down to 11 that fits, else the short text."""
    top = 12 if narrow else 14
    for size in range(top, 10, -1):
        font = plain_font(size)
        if font.size(face.band_text)[0] <= width:
            return font, face.band_text
    font = plain_font(top)
    return font, fit_text(face.band_short or face.band_text, font, width)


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
    pygame.draw.rect(surface, MATCH_INK, rect.move(0, 4), border_radius=RADIUS_10)
    pygame.draw.rect(surface, face.fill, rect, border_radius=RADIUS_10)
    band = pygame.Rect(rect.left + border, rect.top + border, rect.width - 2 * border, BAND_HEIGHT)
    pygame.draw.rect(surface, face.band_color, band,
                     border_top_left_radius=RADIUS_8, border_top_right_radius=RADIUS_8)
    blit_text(surface, *_band_text(face, band.width - 6, narrow), MATCH_INK, band, center=band.center)
    pygame.draw.rect(surface, edge, rect, border, border_radius=RADIUS_10)

    inner = rect.inflate(-12, 0)
    stats = pygame.Rect(inner.left, rect.bottom - bottom_gap - STATS_HEIGHT, inner.width, STATS_HEIGHT)
    row_height = 38 if any(row.bars is not None for row in face.rows) else 34
    middle_height = 2 * row_height + CARD_FACE_ROW_GAP
    middle = pygame.Rect(inner.left, stats.top - 5 - middle_height, inner.width, middle_height)

    # Name (and the family when the name doesn't say it) between the band and rows.
    name_width = rect.width - 2 * border - 2
    name_area = pygame.Rect(0, band.bottom + 4, name_width, max(10, middle.top - band.bottom - 7))
    name_area.centerx = rect.centerx
    sizes = (TEXT_16, TEXT_15, TEXT_14, TEXT_13, TEXT_12, TEXT_11, TEXT_10, TEXT_9, TEXT_8) if not narrow else (TEXT_14, TEXT_13, TEXT_12, TEXT_11, TEXT_10, TEXT_9, TEXT_8)
    subtitle_font = plain_font(TEXT_10, False)
    subtitle_height = subtitle_font.get_height() if face.subtitle else 0
    font, lines, line_height = fit_name(face.name, name_area.width, name_area.height - subtitle_height, sizes)
    subtitle = face.subtitle
    if subtitle:
        bigger = fit_name(face.name, name_area.width, name_area.height, sizes)
        if bigger[0].get_height() > font.get_height():
            # The family line gives way to a bigger name.
            font, lines, line_height = bigger
            subtitle = None
    block = len(lines) * line_height + (subtitle_height if subtitle else 0)
    y = name_area.top + max(0, (name_area.height - block) // 2)
    for line in lines:
        blit_name_line(surface, font, line, MATCH_TEXT, rect.centerx, y, name_area.width, rect)
        y += line_height
    if subtitle:
        blit_text(surface, subtitle_font, fit_text(subtitle, subtitle_font, name_area.width), MATCH_MUTED,
                  rect, midtop=(rect.centerx, y + 1))

    # The two players (or a bonus card's effect).
    row_rects: list[pygame.Rect] = []
    if face.body is not None:
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, middle, border_radius=RADIUS_6)
        body_font, body_lines = _fit_body(face.body, middle.width - 8, middle.height - 6)
        top = middle.centery - len(body_lines) * body_font.get_height() // 2
        for index, line in enumerate(body_lines):
            blit_text(surface, body_font, line, MATCH_TEXT, middle,
                      midtop=(middle.centerx, top + index * body_font.get_height()))
    for index, row in enumerate(face.rows[:2]):
        row_rect = pygame.Rect(middle.left, middle.top + index * (row_height + CARD_FACE_ROW_GAP), middle.width, row_height)
        _draw_row(surface, row_rect, row, narrow)
        row_rects.append(row_rect)

    # Bottom.
    pygame.draw.rect(surface, MATCH_PANEL_DEEP, stats, border_radius=RADIUS_7)
    if face.cells is not None:
        half = stats.width // 2
        value_font = match_font(TEXT_15 if narrow else TEXT_17)
        for index, (value, caption) in enumerate(face.cells):
            cell = pygame.Rect(stats.left + index * half, stats.top, half, stats.height)
            blit_text(surface, value_font, fit_text(value, value_font, cell.width - 4), MATCH_TEXT, cell,
                      center=(cell.centerx, cell.centery - 5))
            caption_font = plain_font(TEXT_8)
            if caption_font.size(caption)[0] > cell.width - 2:
                caption = caption.split()[-1]  # 'EST YDS' -> 'YDS' on narrow cards
            blit_text(surface, caption_font, fit_text(caption, caption_font, cell.width - 2), MATCH_MUTED,
                      cell, center=(cell.centerx, cell.bottom - 8))
        pygame.draw.line(surface, MATCH_PANEL_EDGE_SOFT, (stats.left + half, stats.top + 7),
                         (stats.left + half, stats.bottom - 7))
    elif face.stops is not None:
        label, color = face.stops
        blit_text(surface, plain_font(TEXT_9), "STOPS", MATCH_MUTED, stats, midtop=(stats.centerx, stats.top + 4))
        stops_font, stops_lines = fit_wrapped(label, stats.width - 6, (TEXT_14, TEXT_13, TEXT_12, TEXT_11, TEXT_10), 1)
        blit_text(surface, stops_font, stops_lines[0], color, stats,
                  midbottom=(stats.centerx, stats.bottom - 4))
    elif face.single is not None:
        value, caption, color = face.single
        value_font = match_font(TEXT_15 if narrow else TEXT_17)
        blit_text(surface, value_font, fit_text(value, value_font, stats.width - 4), color, stats,
                  center=(stats.centerx, stats.centery - 5))
        blit_text(surface, plain_font(TEXT_8), caption, MATCH_MUTED, stats, center=(stats.centerx, stats.bottom - 8))
    return FaceLayout(band, name_area, tuple(row_rects), middle, stats)


def _draw_row(surface: pygame.Surface, rect: pygame.Rect, row: FaceRow, narrow: bool) -> None:
    tired = row.bars is not None and row.bars <= 1.5
    pygame.draw.rect(surface, CARD_TIRED_FILL if tired else MATCH_PANEL_DEEP, rect, border_radius=RADIUS_6)
    if tired:
        pygame.draw.rect(surface, TIRED_ORANGE, rect, STROKE_1, border_radius=RADIUS_6)
    color = TIRED_ORANGE if tired else MATCH_TEXT
    if row.bars is None:
        blit_text(surface, match_font(TEXT_18 if narrow else TEXT_20), row.code, color, rect, center=rect.center)
    else:
        blit_text(surface, match_font(TEXT_16 if narrow else TEXT_18), row.code, color, rect,
                  center=(rect.centerx, rect.top + 13))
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
) -> pygame.Rect:
    """The shop / Playbook card above a ``bottom_gap`` footer strip; returns the
    inner rect."""
    face = shop_face(definition, service_line)
    draw_card_face(surface, rect, face, edge=rarity_color(rarity), border=2, bottom_gap=bottom_gap)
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
    pygame.draw.rect(surface, MATCH_PANEL_DEEP, rect, border_radius=RADIUS_7)
    band = pygame.Rect(rect.left, rect.top, rect.width, min(20, rect.height // 3))
    pygame.draw.rect(surface, band_color, band, border_top_left_radius=RADIUS_7, border_top_right_radius=RADIUS_7)
    band_font = plain_font(TEXT_12 if band.height >= 18 else TEXT_10)
    blit_text(surface, band_font, band_text, MATCH_INK, band, center=band.center)
    body = pygame.Rect(rect.left, band.bottom, rect.width, rect.bottom - band.bottom)
    text = codes or band_text
    for size in (TEXT_24, TEXT_22, TEXT_20, TEXT_18, TEXT_16, TEXT_14, TEXT_12):
        font = plain_font(size)
        if font.size(text)[0] <= body.width - 8 and font.get_height() <= body.height:
            break
    blit_text(surface, font, text, MATCH_TEXT if codes else band_color, body, center=body.center)


def draw_mini_face(
    surface: pygame.Surface, rect: pygame.Rect, identity: tuple[str, str, pygame.Color, str],
    *, edge: pygame.Color = MATCH_PANEL_EDGE, border: int = 2,
) -> None:
    """A small card (deck / discard pile top, pile list): band, positions, name."""
    name, band_text, band_color, codes = identity
    fill = CARD_BONUS_FILL if band_text == "BONUS" else MATCH_PANEL_HIGH
    pygame.draw.rect(surface, MATCH_INK, rect.move(0, 2), border_radius=RADIUS_8)
    pygame.draw.rect(surface, fill, rect, border_radius=RADIUS_8)
    band = pygame.Rect(rect.left + border, rect.top + border, rect.width - 2 * border, 16)
    pygame.draw.rect(surface, band_color, band, border_top_left_radius=RADIUS_6, border_top_right_radius=RADIUS_6)
    band_font = plain_font(TEXT_11)
    blit_text(surface, band_font, fit_text(band_text, band_font, band.width - 4), MATCH_INK, band,
              center=band.center)
    pygame.draw.rect(surface, MATCH_GOLD if band_text == "BONUS" else edge, rect, border, border_radius=RADIUS_8)
    name_font, name_lines = fit_wrapped(name.upper(), rect.width - 8, (TEXT_11, TEXT_10, TEXT_9, TEXT_8), 2)
    name_height = len(name_lines) * (name_font.get_height() - 2)
    middle = pygame.Rect(rect.left, band.bottom, rect.width, rect.bottom - 5 - name_height - band.bottom)
    if codes:
        for size in (TEXT_18, TEXT_16, TEXT_14, TEXT_12):
            font = plain_font(size)
            if font.size(codes)[0] <= rect.width - 8:
                break
        blit_text(surface, font, codes, MATCH_TEXT, middle, center=middle.center)
    for index, line in enumerate(reversed(name_lines)):
        blit_text(surface, name_font, line, MATCH_TEXT, rect,
                  midbottom=(rect.centerx, rect.bottom - 5 - index * (name_font.get_height() - 2)))


__all__ = [
    "CardFace", "FaceLayout", "FaceRow", "bar_color", "bonus_face", "card_band", "card_identity",
    "definition_identity", "draw_card_face", "draw_energy_bar", "draw_identity_tile",
    "draw_mini_face", "draw_play_card_face", "family_color", "family_subtitle", "fit_name",
    "play_face", "run_or_pass", "scheme_face", "service_face", "shop_face",
]
