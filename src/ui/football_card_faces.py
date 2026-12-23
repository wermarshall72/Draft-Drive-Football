"""Card faces for plays, defense calls, bonus cards, and shop services (plan step 22J,
matching docs/mockups/balatro/chalk-cards-color.png and chalk-bonus-and-stamps.png).

One look everywhere (match hand, active call slot, shop, Playbook, pile popups): the
picture on top - the card's name over its X's and O's diagram, on red for a run, blue
for a pass, teal for a bonus card - then its two players and what it needs, then its
variants at the bottom left (football_card_variants.py) and a play's clock at the bottom
right. ``draw_card_face`` draws any size down to a 72-pixel hand card; the pile tops and
Read Keys use ``draw_mini_face``. The outline is always the card's rarity; a selected card is
framed in yellow with the rarity just inside, and nothing in it moves.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from src.engine.football import FootballCardCopy
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    BONUS_CARD_TEAM_BARS,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    FootballBonusCardDefinition,
    FootballPlayDefinition,
    FootballSchemeDefinition,
)
from src.engine.football_enums import (
    FootballBonusCardAction,
    FootballCardFamily,
    FootballCardUpgrade,
    FootballPosition,
)
from src.engine.football_estimates import calculate_standardized_play_estimate
from src.engine.football_shop_catalog import PLAYBOOK_CARD_RARITIES
from src.engine.football_shop_models import FootballShopRarity
from src.ui import pixel
from src.ui.football_card_art import bonus_picture, diagram, min_rows, play_kind
from src.ui.football_card_tags import CardTag, plain_tag
from src.ui.football_card_variants import (
    NARROW_SIDE,
    SIDE,
    UPGRADE_NAMES,
    UPGRADE_SYMBOLS,
    Variant,
    big_symbol,
    card_variants,
    draw_variant_row,
)
from src.ui.football_match_field import PLAY_LINE_COLORS
from src.ui.football_match_lines import play_family_kind
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.football_ui_kit import (
    blit_text,
    fit_wrapped,
    narrow_shadow,
    plain_font,
    rarity_color,
)
from src.ui.pixel_font import NARROW_HEIGHT
from src.ui.style import (
    CARD_ART_EDGE,
    CARD_BONUS_ART,
    CARD_PASS_ART,
    CARD_RUN_ART,
    CARD_SERVICE_ART,
    CARD_TIRED_FILL,
    FRESH_GREEN,
    MATCH_GOLD,
    MATCH_MUTED,
    MATCH_PANEL_EDGE_SOFT,
    MATCH_TEXT,
    PANEL,
    PANEL_LO,
    RADIUS_5,
    RADIUS_7,
    REFILL_GREEN,
    TEXT_15,
    TEXT_16,
    TIRED_ORANGE,
    YELLOW,
)

CardDefinition = FootballPlayDefinition | FootballSchemeDefinition | FootballBonusCardDefinition | None

FRAME = 3  # the rarity outline
NARROW_WIDTH = 90  # below this: small symbols, thin pips, and a squeezed diagram
ONE_ROW_WIDTH = 106  # inside a defense call this wide, both players share one row
ONE_ROW_PLAYER = 47  # ... each this wide, so a gap sets them apart
ROW_STEP = 16  # player rows and lines of facts
NARROW_STEP = 13  # stacked narrow-font lines (its capitals are 10 pixels tall)
NAME_STEP = 16  # stacked 5x7 lines in a picture's title
TITLE_TOP = 4
BIG_TITLE_WIDTH = 130  # a picture this wide sets its title in the 5x7 font
TALL_CARD = 175  # a shop or Playbook card with this much room gives variants their own row
PIP_GAP = 2
PIP_HEIGHT = 8
WIDE_PIP, MIDDLE_PIP, NARROW_PIP = 7, 5, 3
FACT = TEXT_15  # the narrow font, for everything under the picture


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
    kind: str  # RUN, PASS, DEFENSE, BONUS, or SERVICE
    name: str
    art: pygame.Color
    # A diagram's name, a bonus card's action, or a service's upgrade (None: Remove).
    picture: str | FootballBonusCardAction | FootballCardUpgrade | None
    rows: tuple[FaceRow, ...] = ()
    clock: str | None = None  # a play's ("22S"; a dash with no clock)
    yards: str | None = None  # a shop or Playbook play's standard yards
    stops: str | None = None  # the play a defense call stops
    short: tuple[str, ...] = ()  # a bonus card's or service's short text
    note: str | None = None  # FALLBACK, where the variants go
    tag: CardTag | None = None  # a special card's effect
    upgrades: tuple[FootballCardUpgrade, ...] = ()  # the copy's card upgrades
    live: bool = False  # in a match: its variants are muted until it is selected

    @property
    def variants(self) -> tuple[Variant, ...]:
        """The effect first, then the upgrades."""
        return card_variants(self.tag, self.upgrades, live=self.live)


@dataclass(frozen=True)
class FaceLayout:
    art: pygame.Rect
    name: pygame.Rect
    rows: tuple[pygame.Rect, ...]
    variants: tuple[pygame.Rect, ...]
    facts: pygame.Rect  # everything under the picture

    @property
    def middle(self) -> pygame.Rect:
        return self.art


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
    """Four pips filling ``rect`` (the energy bar's segments, colors, half bars, and
    refill flash, drawn as the mockup's square pips)."""
    width = (rect.width - 3 * PIP_GAP) // 4
    height = rect.height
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


def fit_title(name: str, width: int) -> tuple[pygame.font.Font, list[str], int]:
    """A picture's title: (font, lines, step). One line of the 5x7 font on a shop or
    Playbook card; the narrow font everywhere else, so a hand's titles match and leave
    the diagram its room. Words stay whole."""
    big, narrow = plain_font(TEXT_16), plain_font(TEXT_15)
    if width >= BIG_TITLE_WIDTH and big.size(name)[0] <= width:
        return big, [name], NAME_STEP
    return narrow, wrap_label(name, narrow, width) or [name], NARROW_STEP


STOPS_SHORT = {"PLAY-ACTION PASS": "PLAY-ACTION"}  # where the full name can't fit


def stops_lines(label: str, width: int) -> list[str]:
    """STOPS over the play it stops, whole: the full name when it fits on one line, the
    short one ("PLAY-ACTION") when that does, else split after its hyphen."""
    font = plain_font(FACT)
    for text in (label, STOPS_SHORT.get(label, label)):
        if font.size(text)[0] <= width:
            return ["STOPS", text]
    return ["STOPS", *(wrap_label(STOPS_SHORT.get(label, label), font, width) or [label])]


# -- the face -------------------------------------------------------------------------


def _label(surface: pygame.Surface, text: str, color, container: pygame.Rect, **anchor) -> pygame.Rect:
    """A line of the narrow font under the picture."""
    return blit_text(surface, plain_font(FACT), text, color, container, **anchor)


def _draw_art(surface: pygame.Surface, box: pygame.Rect, face: CardFace) -> pygame.Rect:
    """The picture: the title on the card's color with the diagram or object under it.
    Returns the title's area."""
    pixel.rect(surface, face.art, box, border_radius=RADIUS_5)
    edge = tuple(int(value * CARD_ART_EDGE) for value in face.art[:3])
    surface.fill(edge, (box.left + 2, box.bottom - 4, box.width - 4, 2))
    surface.fill(edge, (box.left + 4, box.bottom - 2, box.width - 8, 2))
    font, lines, step = fit_title(face.name, box.width if box.width < NARROW_WIDTH else box.width - 2)
    top = box.top + TITLE_TOP
    for index, line in enumerate(lines):
        anchor = {"midtop": (box.centerx, top + index * step)}
        narrow_shadow(surface, font, line, **anchor)
        blit_text(surface, font, line, MATCH_TEXT, box, **anchor)
    title = pygame.Rect(box.left, top, box.width, len(lines) * step + 2)
    room = pygame.Rect(box.left, title.bottom, box.width, box.bottom - 6 - title.bottom)
    is_diagram = face.kind not in ("BONUS", "SERVICE")
    if is_diagram:
        # A pile's small card can't always fit the diagram's double-size pixels.
        scale = 2 if room.height // 2 >= min_rows(face.picture) else 1
        if room.height // scale < min_rows(face.picture):
            return title
        image = diagram(face.picture, face.art, (box.width - 2) // scale, room.height // scale, scale)
    elif isinstance(face.picture, FootballCardUpgrade):
        image = big_symbol(UPGRADE_SYMBOLS[face.picture], 3 if room.height >= 60 <= room.width else 2)
    else:
        image = bonus_picture(face.picture, room.width, room.height)
    if image.get_height() <= room.height:
        place = image.get_rect(midbottom=(room.centerx, room.bottom))
        if not is_diagram:
            place.centery = room.centery
        surface.blit(image, place)
    return title


def _draw_player(surface: pygame.Surface, box: pygame.Rect, row: FaceRow, pip: int) -> None:
    """One player: the position code and, at the box's right, their four energy pips; a
    TIRED player's turns orange, and a ready perk puts a gold star by the code."""
    tired = row.bars is not None and row.bars <= 1.5
    if tired:
        pygame.draw.rect(surface, CARD_TIRED_FILL, box)
    code = _label(surface, row.code, TIRED_ORANGE if tired else MATCH_MUTED, box,
                  midleft=(box.left + 2, box.centery))
    if row.perk:
        pixel.draw_icon(surface, "star", scale=1, midleft=(code.right + 2, box.centery))
    if row.bars is not None:
        pips = pygame.Rect(0, 0, 4 * pip + 3 * PIP_GAP, PIP_HEIGHT)
        pips.midright = (box.right - 1, box.centery + 1)
        draw_energy_pips(surface, pips, row.bars, flash_from=row.flash_from, flash=row.flash)


def _variants_width(face: CardFace, side: int) -> int:
    """The least room the card's variants (or its note) need: symbols just touching."""
    if face.note is not None:
        return plain_font(FACT).size(face.note)[0]
    count = len(face.variants)
    return count * side - (count - 1) if count else 0


def _draw_foot(surface: pygame.Surface, inner: pygame.Rect, bottom: int, face: CardFace, side: int,
               room: int, lit: bool) -> tuple[pygame.Rect, ...]:
    """The variants (or the note) at the bottom left, in ``room`` pixels."""
    left = inner.left + 4
    if face.note is not None:
        _label(surface, face.note, MATCH_GOLD, inner, midleft=(left, bottom - side // 2))
        return ()
    return draw_variant_row(surface, face.variants, (left, bottom - side), side=side, room=room, lit=lit)


def draw_card_face(
    surface: pygame.Surface,
    rect: pygame.Rect,
    face: CardFace,
    *,
    edge: pygame.Color,
    selected: bool = False,
    lit: bool | None = None,
    bottom_gap: int = 0,
) -> FaceLayout:
    """Draw ``face`` in ``rect``, outlined in ``edge`` (its rarity), above a
    ``bottom_gap`` strip left free (the shop's price button). A ``selected`` card has a
    yellow frame with its rarity just inside; ``lit`` shows its variants in full color
    (by default when selected). Returns where everything went."""
    lit = selected if lit is None else lit
    pixel.shadow(surface, rect, 2 * pixel.DOT)
    pixel.bevel(surface, rect, PANEL_LO, YELLOW if selected else edge, edge=FRAME)
    inner = rect.inflate(-2 * FRAME, -2 * FRAME)
    narrow = rect.width < NARROW_WIDTH
    margin = 1 if narrow else 3
    if selected and narrow:  # no room inside: the rarity is the frame's inner pixel
        pixel.rect(surface, edge, inner.inflate(2, 2), 1, border_radius=RADIUS_7)
    elif selected:
        pixel.rect(surface, edge, inner, 2, border_radius=RADIUS_7)
    content = pygame.Rect(inner.left, inner.top, inner.width,
                          (rect.bottom - bottom_gap if bottom_gap else inner.bottom) - inner.top)
    side = NARROW_SIDE if narrow else SIDE
    if face.kind in ("BONUS", "SERVICE"):
        return _draw_object_card(surface, content, face, margin)
    if face.rows and face.rows[0].bars is not None:
        return _draw_match_card(surface, content, face, margin, side, narrow, lit)
    return _draw_plain_card(surface, content, face, margin, side, lit)


def _art_box(content: pygame.Rect, margin: int, below: int, face: CardFace) -> pygame.Rect:
    """The picture's box, leaving ``below`` pixels under it. A word too long for it
    (CHALLENGE on the narrowest card) makes it fill the card edge to edge."""
    font = plain_font(FACT)
    if max(font.size(word)[0] for word in face.name.replace("-", " ").split()) > content.width - 2 * margin:
        margin = 0
    return pygame.Rect(content.left + margin, content.top + margin, content.width - 2 * margin,
                       content.height - margin - below)


def _draw_match_card(surface: pygame.Surface, inner: pygame.Rect, face: CardFace, margin: int,
                     side: int, narrow: bool, lit: bool) -> FaceLayout:
    """A hand card: the picture, the two players and their energy, then the variants and
    the clock (a play) or STOPS and the variants (a defense call)."""
    foot = side + 5
    room = inner.width - 8
    clock_row = 0
    stops: list[str] = []
    one_row = face.stops is not None and inner.width >= ONE_ROW_WIDTH
    if face.stops is not None:
        stops = stops_lines(face.stops, inner.width - 2)
    elif face.clock is not None:
        beside = room - plain_font(FACT).size(face.clock)[0] - 5
        if _variants_width(face, side) <= beside:
            room = beside
        else:
            clock_row = NARROW_STEP  # the clock gets its own line, still at the right
    players = ROW_STEP if one_row else 2 * ROW_STEP
    below = 3 + players + (len(stops) * NARROW_STEP + 3 if stops else 0) + clock_row + foot
    art = _art_box(inner, margin, below, face)
    title = _draw_art(surface, art, face)
    top = art.bottom + 3
    boxes = []
    if one_row:
        for index, row in enumerate(face.rows[:2]):
            box = pygame.Rect(inner.left + 2 + index * (inner.width // 2), top, ONE_ROW_PLAYER, ROW_STEP)
            _draw_player(surface, box, row, MIDDLE_PIP)
            boxes.append(box)
    else:
        for index, row in enumerate(face.rows[:2]):
            box = pygame.Rect(inner.left + 3, top + index * ROW_STEP, inner.width - 6, ROW_STEP)
            _draw_player(surface, box, row, NARROW_PIP if narrow else WIDE_PIP)
            boxes.append(box)
    y = top + players
    for index, line in enumerate(stops):
        _label(surface, line, MATCH_TEXT if index else MATCH_MUTED, inner,
               midtop=(inner.centerx, y + index * NARROW_STEP - 1))
    variants = _draw_foot(surface, inner, inner.bottom - 5, face, side, room, lit)
    if face.clock is not None and not stops:
        center = inner.bottom - 5 - side // 2 if not clock_row else inner.bottom - 5 - side - NARROW_STEP // 2
        _label(surface, face.clock, MATCH_TEXT, inner, midright=(inner.right - 4, center))
    return FaceLayout(art, title, tuple(boxes), variants,
                      pygame.Rect(inner.left, top, inner.width, inner.bottom - top))


def _draw_plain_card(surface: pygame.Surface, inner: pygame.Rect, face: CardFace, margin: int,
                     side: int, lit: bool) -> FaceLayout:
    """A card outside a match (shop, Playbook, pile popups): the picture, its players,
    its yards and clock or what it stops, and its variants at the bottom left - on their
    own row on a tall card, beside the facts on a short one."""
    font = plain_font(FACT)
    players = " + ".join(row.code for row in face.rows[:2])
    width = inner.width - 12
    marks = _variants_width(face, side)

    def facts(space: int) -> list[str]:
        if face.stops is None:
            line = "   ".join(text for text in (face.yards, face.clock) if text)
            return [players, line] if line else [players]
        for label in (face.stops, STOPS_SHORT.get(face.stops, face.stops)):
            if font.size(f"STOPS {label}")[0] <= space:
                return [players, f"STOPS {label}"]
        return [players, *stops_lines(face.stops, space)]

    beside = width - (marks + 6 if marks else 0)
    lines = facts(beside)
    tall = inner.height >= TALL_CARD
    stacked = tall or len(lines) > 2 or any(font.size(line)[0] > beside for line in lines)
    if stacked:
        lines = facts(width)
        below = 4 + len(lines) * ROW_STEP + (side + 6 if marks or tall else 2)
    else:
        below = 4 + max(len(lines) * ROW_STEP + 2, side + 4)
    art = _art_box(inner, margin, below, face)
    title = _draw_art(surface, art, face)
    top = art.bottom + 4
    for index, line in enumerate(lines):
        y = top + index * ROW_STEP - 1
        anchor = ({"topleft": (inner.left + 6, y)} if stacked or not marks
                  else {"topright": (inner.right - 6, y)})
        _label(surface, line, MATCH_TEXT if index else MATCH_MUTED, inner, **anchor)
    variants = _draw_foot(surface, inner, inner.bottom - 4, face, side, width, lit)
    return FaceLayout(art, title, (), variants,
                      pygame.Rect(inner.left, top, inner.width, inner.bottom - top))


def _draw_object_card(surface: pygame.Surface, inner: pygame.Rect, face: CardFace,
                      margin: int) -> FaceLayout:
    """A bonus card or a shop service: its object and its short text."""
    font = plain_font(FACT)
    width = inner.width - 4
    joined = " ".join(face.short)
    if inner.height < TALL_CARD and font.size(joined)[0] <= width:
        lines = [joined]
    else:
        lines = [line for part in face.short for line in fit_wrapped(part, width, (FACT,), 3)[1]]
    step = ROW_STEP if len(lines) <= 2 else NARROW_STEP
    below = len(lines) * step + 8
    art = _art_box(inner, margin, below, face)
    title = _draw_art(surface, art, face)
    top = art.bottom + 3
    for index, line in enumerate(lines):
        _label(surface, line, MATCH_TEXT, inner, midtop=(inner.centerx, top + index * step))
    return FaceLayout(art, title, (), (), pygame.Rect(inner.left, top, inner.width, inner.bottom - top))


def draw_mini_face(surface: pygame.Surface, rect: pygame.Rect, face: CardFace, *,
                   edge: pygame.Color, selected: bool = False, lit: bool | None = None) -> FaceLayout:
    """A small card (a discard pile's top, Read Keys): the title over the diagram with
    its extra marks left out, and its variants along the bottom."""
    lit = selected if lit is None else lit
    pixel.shadow(surface, rect, pixel.DOT)
    pixel.bevel(surface, rect, PANEL_LO, YELLOW if selected else edge, edge=pixel.DOT)
    inner = rect.inflate(-2 * pixel.DOT, -2 * pixel.DOT)
    variants = face.variants
    art = _art_box(inner, 1, NARROW_SIDE + 4 if variants else 1, face)
    title = _draw_art(surface, art, face)
    drawn = draw_variant_row(surface, variants, (inner.left + 3, inner.bottom - NARROW_SIDE - 2),
                             side=NARROW_SIDE, room=inner.width - 6, lit=lit)
    return FaceLayout(art, title, (), drawn, pygame.Rect(inner.left, art.bottom, inner.width,
                                                         inner.bottom - art.bottom))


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


def family_art(family: FootballCardFamily) -> pygame.Color:
    """A picture's color: red for a run, blue for a pass (and for the call that stops it)."""
    return CARD_RUN_ART if run_or_pass(family) == "RUN" else CARD_PASS_ART


def _row_flash(
    flash: dict[FootballPosition, tuple[float, float]] | None, position: FootballPosition
) -> tuple[float | None, float]:
    """(bars before a refill, flash strength) for a row, or no flash."""
    if flash and position in flash:
        return flash[position]
    return None, 0.0


def _rows(definition, bars, perk_positions, flash) -> tuple[FaceRow, ...]:
    return tuple(
        FaceRow(position_code(position), bars[position] if bars is not None else None,
                position in perk_positions, *_row_flash(flash, position))
        for position in definition.contributors
    )


def play_face(
    definition: FootballPlayDefinition,
    *,
    clock: str | None = None,
    yards: str | None = None,
    bars: dict[FootballPosition, float] | None = None,
    perk_positions: frozenset[FootballPosition] = frozenset(),
    flash: dict[FootballPosition, tuple[float, float]] | None = None,
    tag: CardTag | None = None,
    upgrades: tuple[FootballCardUpgrade, ...] = (),
    note: str | None = None,
    live: bool = False,
) -> CardFace:
    return CardFace(
        kind=run_or_pass(definition.family),
        name=definition.name.upper(),
        art=family_art(definition.family),
        picture=play_kind(definition.family),
        rows=_rows(definition, bars, perk_positions, flash),
        clock=clock,
        yards=yards,
        note=note,
        tag=tag,
        upgrades=upgrades,
        live=live,
    )


def scheme_face(
    definition: FootballSchemeDefinition,
    *,
    bars: dict[FootballPosition, float] | None = None,
    flash: dict[FootballPosition, tuple[float, float]] | None = None,
    tag: CardTag | None = None,
    upgrades: tuple[FootballCardUpgrade, ...] = (),
    note: str | None = None,
    live: bool = False,
) -> CardFace:
    return CardFace(
        kind="DEFENSE",
        name=definition.name.upper(),
        art=family_art(definition.family),
        picture=play_kind(definition.family, defense=True),
        rows=_rows(definition, bars, frozenset(), flash),
        stops=definition.family.label.upper(),
        note=note,
        tag=tag,
        upgrades=upgrades,
        live=live,
    )


def bonus_short_text(definition: FootballBonusCardDefinition) -> tuple[str, str]:
    """A bonus card's effect in two short lines."""
    action = FootballBonusCardAction
    if definition.offense_bars:
        return f"+{definition.offense_bars + BONUS_CARD_TEAM_BARS} STAMINA", "WHOLE TEAM"
    return {
        action.OFFENSIVE_DRAW: ("DRAW 1", "OFFENSE"),
        action.DEFENSIVE_DRAW: ("DRAW 1", "DEFENSE"),
        action.OPPONENT_DISCARD: ("RIVAL LOSES", "1 CALL"),
        action.OFFENSIVE_DRAW_DISCARD: ("DRAW 1, RIVAL", "LOSES 1"),
        action.DEFENSIVE_DRAW_DISCARD: ("DRAW 1, RIVAL", "LOSES 1"),
        action.CHALLENGE: ("UNDO YOUR", "LAST PLAY"),
    }[definition.action]


def bonus_face(definition: FootballBonusCardDefinition) -> CardFace:
    return CardFace(
        kind="BONUS", name=definition.name.upper(), art=CARD_BONUS_ART, picture=definition.action,
        short=bonus_short_text(definition),
    )


def service_face(service_line: str, upgrade: FootballCardUpgrade | None = None) -> CardFace:
    """Remove One Card, or a card upgrade (plan step 22G) when ``upgrade`` is given."""
    return CardFace(
        kind="SERVICE", name=UPGRADE_NAMES[upgrade] if upgrade is not None else "REMOVE ONE CARD",
        art=CARD_SERVICE_ART, picture=upgrade, short=(service_line,),
    )


def shop_face(
    definition: CardDefinition, service_line: str = "PICK ANY COPY",
    service: FootballCardUpgrade | None = None, upgrades: tuple[FootballCardUpgrade, ...] = (),
) -> CardFace:
    """The shop / Playbook face: no energy outside a match. With no definition, a
    service: Remove One Card, or the card upgrade ``service``."""
    if definition is None:
        return service_face(service_line, service)
    if isinstance(definition, FootballBonusCardDefinition):
        return bonus_face(definition)
    if isinstance(definition, FootballPlayDefinition):
        yards = calculate_standardized_play_estimate(definition.action).expected_yards
        return play_face(definition, yards=f"{yards:.1f} YDS", clock=f"{definition.clock_seconds}S",
                         tag=plain_tag(definition), upgrades=upgrades)
    return scheme_face(definition, tag=plain_tag(definition), upgrades=upgrades)


def card_definition(card_id: str, offensive: bool) -> CardDefinition:
    """The play, defense call, or bonus card with this id in an offense or defense deck."""
    if not offensive:
        return DEFENSIVE_SCHEME_CATALOG[card_id]
    return BONUS_CARD_CATALOG.get(card_id) or OFFENSIVE_PLAY_CATALOG[card_id]


def copy_face(card: FootballCardCopy, offensive: bool) -> CardFace:
    """A card lying in a pile (or the rival's, in Read Keys) during a match: no energy or
    count, its variants muted."""
    definition = card_definition(card.card_id, offensive)
    if isinstance(definition, FootballBonusCardDefinition):
        return bonus_face(definition)
    tag = plain_tag(definition)
    if isinstance(definition, FootballPlayDefinition):
        return play_face(definition, clock=f"{definition.clock_seconds}S", tag=tag,
                         upgrades=card.upgrades, live=True)
    return scheme_face(definition, tag=tag, upgrades=card.upgrades, live=True)


def card_rarity(card_id: str) -> FootballShopRarity:
    """The rarity of any card that can be in a deck."""
    return PLAYBOOK_CARD_RARITIES.get(card_id, FootballShopRarity.COMMON)


def card_edge(card_id: str) -> pygame.Color:
    """The outline of a card wherever it appears: its rarity's color."""
    return rarity_color(card_rarity(card_id))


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
) -> FaceLayout:
    """The shop / Playbook card above a ``bottom_gap`` footer strip. ``upgrades`` are an
    owned copy's (Playbook); ``service`` names the card-upgrade service on a
    definition-less card."""
    return draw_card_face(surface, rect, shop_face(definition, service_line, service, upgrades),
                          edge=rarity_color(rarity), selected=selected, bottom_gap=bottom_gap)


__all__ = [
    "CardFace", "FaceLayout", "FaceRow", "bar_color", "bonus_face", "bonus_short_text", "card_definition",
    "card_edge", "card_rarity", "copy_face", "draw_card_face", "draw_energy_bar", "draw_mini_face",
    "draw_play_card_face", "family_art", "family_color", "family_subtitle", "fit_name", "fit_title",
    "play_face", "run_or_pass", "scheme_face", "service_face", "shop_face", "stops_lines",
]
