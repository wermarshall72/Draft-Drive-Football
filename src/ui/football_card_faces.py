"""Card faces for plays, defenses, bonus cards, and shop services.

One look everywhere (match hand, active defense, shop, Playbook, pile popups): the title
on a band of the card's color - red for a run, blue for a pass (a defense is the color of the
play it beats: "INSIDE RUN DEFENSE"), teal for a bonus card - then the picture: the lead
player with the play's symbol at the top left and their position on a tag at the top right
(football_lead_scene.py), or a bonus card's object. Under it, in a match, the lead's four
energy bars. A play's foot has its variants (football_card_variants.py) and clock; a defense's
has two boxes, green for the play it beats and red for the two that beat it
(``play_symbols.draw_matchup_boxes``), with its variants in a row of their own under the picture.
``draw_card_face`` draws any size down to a 72-pixel hand card; the pile tops
use ``draw_mini_face``. The outline is always the card's rarity; a selected card is framed
in yellow with the rarity just inside. In the hand, a play whose lead's perk works on it as
things stand has a gold title, whose letters wave now and then (``motion.TitleWaves``).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache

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
from src.engine.football_fatigue import is_tired
from src.engine.football_estimates import calculate_standardized_play_estimate
from src.engine.football_shop_catalog import PLAYBOOK_CARD_RARITIES
from src.engine.football_shop_models import FootballShopRarity
from src.ui import pixel
from src.ui.football_card_art import bonus_picture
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
from src.ui.football_lead_scene import LeadLook, Looks, generic_look, lead_scene
from src.ui.football_match_field import PLAY_LINE_COLORS
from src.ui.football_match_lines import play_family_kind
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.play_symbols import draw_matchup_boxes, matchup_boxes
from src.ui.football_ui_kit import (
    audit_text,
    blit_text,
    fit_wrapped,
    narrow_shadow,
    plain_font,
    rarity_color,
)
from src.ui.pixel_font import NARROW_HEIGHT, CondensedFont
from src.ui.style import (
    CARD_BAND_EDGE,
    CARD_BONUS_DARK,
    CARD_BONUS_ART,
    CARD_PASS_ART,
    CARD_RUN_ART,
    CARD_SERVICE_ART,
    CARD_SERVICE_DARK,
    FRESH_GREEN,
    MATCH_GOLD,
    MATCH_INK,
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
NARROW_WIDTH = 90  # below this: small symbols and margins
ROW_STEP = 16  # lines of facts
NARROW_STEP = 13  # stacked narrow-font lines (its capitals are 10 pixels tall)
TIGHT_STEP = 12  # ... on the smallest cards
NAME_STEP = 16  # stacked 5x7 lines in a picture's title
TITLE_TOP = 4
TITLE_PAD = 3  # the least room between a title and its band's edge
TALL_CARD = 175  # a shop or Playbook card with this much room gives variants their own row
PIP_GAP = 2
PIP_HEIGHT = 8
ENERGY_ROW = 14  # the energy bars and the room around them
MATCH_FOOT = 42  # a hand card's part under its energy, the same on plays and defenses
BOXES = 38  # a defense's two boxes ...
TILE_BOXES = 26  # ... and on the Collection's tiles
WIDE_TAG, NARROW_TAG, MINI_TAG = (32, 22), (28, 20), (23, 18)  # the position tag
FACT = TEXT_15  # the narrow font, for everything under the picture


@dataclass(frozen=True)
class FaceRow:
    """The card's lead: a position code, how they look, and in a match their bars."""

    code: str
    look: LeadLook | None = None  # a stand-in when nobody says
    bars: float | None = None  # None outside a match (no energy)
    # Bars a bonus card just gave back flash green: the bars before the refill and
    # the flash's strength (1 at the start, fading to 0).
    flash_from: float | None = None
    flash: float = 0.0

    @property
    def tired(self) -> bool:
        """TIRED by the engine's rule: only ever in a match, where energy is known."""
        return self.bars is not None and is_tired(self.bars)


@dataclass(frozen=True)
class CardFace:
    kind: str  # RUN, PASS, DEFENSE, BONUS, or SERVICE
    name: str
    art: pygame.Color  # its band's
    # The play (or the play a defense beats), a bonus card's action, or a service's upgrade
    # (None: Remove).
    picture: FootballCardFamily | FootballBonusCardAction | FootballCardUpgrade | None
    lead: FaceRow | None = None  # None on a bonus card or service
    clock: str | None = None  # a play's ("22S"; a dash with no clock)
    yards: str | None = None  # a shop or Playbook play's standard yards
    short: tuple[str, ...] = ()  # a bonus card's or service's short text
    note: str | None = None  # FALLBACK, where the variants go
    tag: CardTag | None = None  # a special card's effect
    upgrades: tuple[FootballCardUpgrade, ...] = ()  # the copy's card upgrades
    live: bool = False  # in a match: its variants are muted until it is selected
    gold: bool = False  # the title: the lead's perk works on this play as things stand
    lifts: tuple[int, ...] = ()  # how far up each letter of a gold title is, in its wave

    @property
    def variants(self) -> tuple[Variant, ...]:
        """The effect first, then the upgrades."""
        return card_variants(self.tag, self.upgrades, live=self.live)


@dataclass(frozen=True)
class FaceLayout:
    art: pygame.Rect  # the band and the picture
    name: pygame.Rect  # the band
    lead: pygame.Rect | None  # the energy bars
    variants: tuple[pygame.Rect, ...]
    facts: pygame.Rect  # everything under the picture
    scene: pygame.Rect | None = None  # the picture
    tag: pygame.Rect | None = None  # the lead's position tag
    boxes: tuple[pygame.Rect, ...] = ()  # a defense's green and red boxes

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
    """Four square pips across ``rect`` (the energy bar's segments, colors, half bars, and
    refill flash)."""
    width = (rect.width - 3 * PIP_GAP) // 4
    height = rect.height
    color = bar_color(bars)
    refill = flash > 0 and flash_from is not None and flash_from < bars
    glow = color.lerp(REFILL_GREEN, min(1.0, flash)) if refill else color
    left = rect.left + (rect.width - (4 * width + 3 * PIP_GAP)) // 2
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
    """The lines of a band's title: (font, lines, step). The 5x7 font on one line where the
    band is wide enough, else on a line per word; the narrow font when a word is too wide.
    Every play is measured by the longest one, so a hand's titles match. Words stay whole."""
    big, narrow = plain_font(TEXT_16), plain_font(TEXT_15)
    room = width - 2 * TITLE_PAD
    if name in DEFENSE_TITLES:  # the play over DEFENSE, or a word a line on a narrow card
        for font, step in ((big, NAME_STEP), (narrow, NARROW_STEP)):
            if font.size("OUTSIDE RUN")[0] <= room:
                return font, [name.removesuffix(DEFENSE), DEFENSE.strip()], step
        return narrow, name.split(), NARROW_STEP
    lines = name.split()
    alike = [*lines, "OUTSIDE"] if name in PLAY_TITLES else lines
    if big.size(max(name, "OUTSIDE RUN" if name in PLAY_TITLES else "", key=len))[0] <= room:
        return big, [name], NAME_STEP
    if max(big.size(word)[0] for word in alike) <= room:
        return big, wrap_label(name, big, room) if name not in PLAY_TITLES else lines, NAME_STEP
    if name in PLAY_TITLES:
        return narrow, lines, NARROW_STEP
    whole = wrap_label(name, narrow, room)
    if whole is None:
        narrow = CondensedFont(narrow)
        whole = wrap_label(name, narrow, room) or [name]
    return narrow, whole, NARROW_STEP


# -- the face -------------------------------------------------------------------------


DEFENSE = " DEFENSE"
PLAY_TITLES = frozenset(family.label.upper() for family in FootballCardFamily)
DEFENSE_TITLES = frozenset(title + DEFENSE for title in PLAY_TITLES)


def _label(surface: pygame.Surface, text: str, color, container: pygame.Rect, **anchor) -> pygame.Rect:
    """A line of the narrow font under the picture."""
    return blit_text(surface, plain_font(FACT), text, color, container, **anchor)


def _draw_band(surface: pygame.Surface, box: pygame.Rect, face: CardFace, tight: bool = False) -> pygame.Rect:
    """The title on the card's color across the top of ``box``; returns the band. A
    ``tight`` one (the smallest cards) sets its lines closer, for a taller picture."""
    font, lines, step = fit_title(face.name, box.width)
    tight = tight and step == NARROW_STEP
    if tight:
        step = TIGHT_STEP
    top = box.top + (0 if tight else TITLE_TOP)
    rows = [(line, font, top + index * step) for index, line in enumerate(lines)]
    # A line of the 5x7 font is as tall as its step; the narrow font's hangs lower.
    below = 5 if step == NAME_STEP else 4
    band = pygame.Rect(box.left, box.top, box.width, rows[-1][2] + step + below - box.top)
    pixel.rect(surface, face.art, band, border_radius=RADIUS_5)
    surface.fill(face.art, (band.left, band.bottom - 8, band.width, 8))
    edge = tuple(int(value * CARD_BAND_EDGE) for value in face.art[:3])
    surface.fill(edge, (band.left, band.bottom - 2, band.width, 2))
    if face.gold:
        lifts = iter(face.lifts)
        for line, line_font, y in rows:
            _draw_gold_line(surface, line_font, line, band, y, lifts)
        return band
    for line, line_font, y in rows:
        anchor = {"midtop": (band.centerx, y)}
        narrow_shadow(surface, line_font, line, **anchor)
        blit_text(surface, line_font, line, MATCH_TEXT, band, **anchor)
    return band


def _draw_gold_line(surface: pygame.Surface, font, line: str, band: pygame.Rect, y: int,
                    lifts: Iterator[int]) -> None:
    """A line of a gold title: each letter in a dark outline, so it reads on red and blue,
    and ``lifts`` pixels up. A still line is one picture."""
    ups = [0 if letter == " " else next(lifts, 0) for letter in line]
    place = pygame.Rect((0, 0), font.size(line))
    place.midtop = (band.centerx, y)
    audit_text(line, place, band)
    if not any(ups):
        surface.blit(_gold_text(font, line), place.move(-OUTLINE, -OUTLINE))
        return
    for index, (letter, up) in enumerate(zip(line, ups)):
        if letter != " ":
            left = place.left + font.size(line[:index + 1])[0] - font.size(letter)[0]
            surface.blit(_gold_text(font, letter), (left - OUTLINE, y - up - OUTLINE))


OUTLINE = 1


@lru_cache(maxsize=256)
def _gold_text(font, text: str) -> pygame.Surface:
    ink, gold = font.render(text, True, MATCH_INK), font.render(text, True, MATCH_GOLD)
    image = pygame.Surface((ink.get_width() + 2 * OUTLINE, ink.get_height() + 2 * OUTLINE + 1), pygame.SRCALPHA)
    for dx in range(2 * OUTLINE + 1):
        for dy in range(2 * OUTLINE + 2):
            image.blit(ink, (dx, dy))
    image.blit(gold, (OUTLINE, OUTLINE))
    return image


def title_letters(face: CardFace) -> int:
    """How many letters of the title wave."""
    return len(face.name.replace(" ", ""))


def _draw_art(surface: pygame.Surface, box: pygame.Rect, face: CardFace, tag_size: tuple[int, int],
              tight: bool = False) -> tuple[pygame.Rect, pygame.Rect, pygame.Rect | None]:
    """The title band and the picture under it; returns the band, the picture, and the
    position tag (None on a bonus card or service)."""
    band = _draw_band(surface, box, face, tight)
    room = pygame.Rect(box.left, band.bottom, box.width, box.bottom - band.bottom)
    if face.lead is not None:
        return band, room, draw_lead_picture(surface, room, face, tag_size)
    surface.fill(CARD_SERVICE_DARK if face.kind == "SERVICE" else CARD_BONUS_DARK, room)
    if isinstance(face.picture, FootballCardUpgrade):
        image = big_symbol(UPGRADE_SYMBOLS[face.picture], 3 if room.height >= 60 <= room.width else 2)
    else:
        image = bonus_picture(face.picture, room.width - 4, room.height - 4)
    if image.get_height() <= room.height:
        surface.blit(image, image.get_rect(center=room.center))
    return band, room, None


def draw_lead_picture(surface: pygame.Surface, room: pygame.Rect, face: CardFace,
                      tag_size: tuple[int, int]) -> pygame.Rect | None:
    """The lead and the play's symbol (in a shield on a defense), filling ``room``, with
    their position on a tag at the top right. A TIRED lead is dimmed and their tag turns
    orange. Returns the tag, if any."""
    lead = face.lead
    defense = face.kind == "DEFENSE"
    if not lead.code:  # the Collection's tile, which stands for all four leads
        surface.blit(lead_scene(face.picture, lead.look, room.size, defense), room)
        return None
    corner = pygame.Rect(room.width - tag_size[0], 0, *tag_size)
    surface.blit(lead_scene(face.picture, lead.look, room.size, defense, tuple(corner), lead.tired), room)
    tag = corner.move(room.topleft)
    surface.fill(TIRED_ORANGE if lead.tired else MATCH_GOLD, tag)
    font = plain_font(TEXT_16 if tag.width >= NARROW_TAG[0] else FACT)
    blit_text(surface, font, lead.code, MATCH_INK, tag, center=(tag.centerx, tag.centery + 1))
    return tag


def _draw_energy(surface: pygame.Surface, box: pygame.Rect, row: FaceRow) -> None:
    """The lead's four energy pips across the card."""
    pips = pygame.Rect(box.left, 0, box.width, PIP_HEIGHT)
    pips.centery = box.centery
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
    if face.lead is not None and face.lead.bars is not None:
        return _draw_match_card(surface, content, face, margin, side, narrow, lit)
    return _draw_plain_card(surface, content, face, margin, side, lit)


def _art_box(content: pygame.Rect, margin: int, below: int, face: CardFace) -> pygame.Rect:
    """The picture's box, leaving ``below`` pixels under it. A word too long for it
    (CHALLENGE on the narrowest card) makes it fill the card edge to edge."""
    font = plain_font(FACT)
    widest = max(font.size(word)[0] for word in face.name.replace("-", " ").split())
    if widest + 2 * TITLE_PAD > content.width - 2 * margin:
        margin = 0
    return pygame.Rect(content.left + margin, content.top + margin, content.width - 2 * margin,
                       content.height - margin - below)


def _extra_row(face: CardFace, side: int) -> int:
    """The row a defense's variants (or its note) take under the picture, clear of the player
    and the boxes."""
    return NARROW_STEP + 4 if face.note is not None else side + 4 if face.variants else 0


def _draw_boxes(surface: pygame.Surface, inner: pygame.Rect, face: CardFace, margin: int,
                height: int) -> tuple[pygame.Rect, ...]:
    """A defense's green and red boxes along the card's bottom."""
    area = pygame.Rect(inner.left + margin, inner.bottom - margin - height, inner.width - 2 * margin, height)
    draw_matchup_boxes(surface, area, face.picture)
    return matchup_boxes(area)


def _draw_match_card(surface: pygame.Surface, inner: pygame.Rect, face: CardFace, margin: int,
                     side: int, narrow: bool, lit: bool) -> FaceLayout:
    """A hand card: the title, the lead, their energy, then a play's variants and clock, or a
    defense's two boxes. Every card's energy and foot are at the same height; a defense's
    variants take a row from its picture."""
    if face.kind == "DEFENSE":
        extra = _extra_row(face, side)
        art = _art_box(inner, margin, extra + ENERGY_ROW + MATCH_FOOT, face)
        title, scene, tag = _draw_art(surface, art, face, NARROW_TAG if narrow else WIDE_TAG)
        variants = _draw_foot(surface, inner, art.bottom + extra - 1, face, side, inner.width - 8, lit)
        lead = pygame.Rect(inner.left + 4, art.bottom + extra, inner.width - 8, ENERGY_ROW)
        _draw_energy(surface, lead, face.lead)
        boxes = _draw_boxes(surface, inner, face, margin, BOXES)
        return FaceLayout(art, title, lead, variants,
                          pygame.Rect(inner.left, art.bottom, inner.width, inner.bottom - art.bottom), scene, tag, boxes)
    room = inner.width - 8
    clock_row = 0
    if face.clock is not None:
        beside = room - plain_font(FACT).size(face.clock)[0] - 5
        if _variants_width(face, side) <= beside:
            room = beside
        else:
            clock_row = NARROW_STEP  # the clock gets its own line, still at the right
    art = _art_box(inner, margin, ENERGY_ROW + MATCH_FOOT, face)
    title, scene, tag = _draw_art(surface, art, face, NARROW_TAG if narrow else WIDE_TAG)
    top = art.bottom
    lead = pygame.Rect(inner.left + 4, top, inner.width - 8, ENERGY_ROW)
    _draw_energy(surface, lead, face.lead)
    variants = _draw_foot(surface, inner, inner.bottom - 5, face, side, room, lit)
    if face.clock is not None:
        center = inner.bottom - 5 - side // 2 if not clock_row else inner.bottom - 5 - side - NARROW_STEP // 2
        _label(surface, face.clock, MATCH_TEXT, inner, midright=(inner.right - 4, center))
    return FaceLayout(art, title, lead, variants,
                      pygame.Rect(inner.left, top, inner.width, inner.bottom - top), scene, tag)


def _draw_plain_card(surface: pygame.Surface, inner: pygame.Rect, face: CardFace, margin: int,
                     side: int, lit: bool) -> FaceLayout:
    """A card outside a match (shop, Playbook, pile popups): the title, the lead, then one
    row like a hand card's: its variants at the left, a play's yards and clock at the right.
    The facts get a row of their own only where the two would meet. A defense has its two
    boxes at the bottom, and its variants over them."""
    if face.kind == "DEFENSE":
        height = BOXES if face.lead.code else TILE_BOXES
        extra = _extra_row(face, side)
        art = _art_box(inner, margin, extra + height + 2 * margin, face)
        title, scene, tag = _draw_art(surface, art, face, WIDE_TAG)
        variants = _draw_foot(surface, inner, art.bottom + extra - 1, face, side, inner.width - 12, lit)
        boxes = _draw_boxes(surface, inner, face, margin, height)
        return FaceLayout(art, title, None, variants,
                          pygame.Rect(inner.left, art.bottom, inner.width, inner.bottom - art.bottom), scene, tag, boxes)
    font = plain_font(FACT)
    facts = card_facts(face)[-1] if face.yards or face.clock else ""  # the tag says who leads it
    width = inner.width - 12
    marks = _variants_width(face, side)
    stacked = bool(facts) and marks > 0 and marks + 6 + font.size(facts)[0] > width
    foot = side + 8 if face.lead.code else margin  # the Collection's tile has nothing to add
    art = _art_box(inner, margin, foot + (ROW_STEP if stacked else 0), face)
    title, scene, tag = _draw_art(surface, art, face, WIDE_TAG)
    top = art.bottom
    if facts:
        middle = top + 2 + ROW_STEP // 2 if stacked else inner.bottom - foot // 2
        _label(surface, facts, MATCH_TEXT, inner, midright=(inner.right - 6, middle))
    variants = _draw_foot(surface, inner, inner.bottom - 4, face, side, width, lit)
    return FaceLayout(art, title, None, variants,
                      pygame.Rect(inner.left, top, inner.width, inner.bottom - top), scene, tag)


def card_facts(face: CardFace) -> tuple[str, ...]:
    """The lines under a play's or call's picture outside a match."""
    lines = (f"LED BY {face.lead.code}",) if face.lead is not None else ()
    facts = "   ".join(text for text in (face.yards, face.clock) if text)
    return (*lines, facts) if facts else lines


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
    title, scene, tag = _draw_art(surface, art, face, WIDE_TAG)
    top = art.bottom + 3
    for index, line in enumerate(lines):
        _label(surface, line, MATCH_TEXT, inner, midtop=(inner.centerx, top + index * step))
    return FaceLayout(art, title, None, (), pygame.Rect(inner.left, top, inner.width, inner.bottom - top), scene, tag)


def draw_mini_face(surface: pygame.Surface, rect: pygame.Rect, face: CardFace, *,
                   edge: pygame.Color, selected: bool = False, lit: bool | None = None) -> FaceLayout:
    """A small card (a discard pile's top): the title, the lead, and the symbol, and its variants
    along the bottom. It has no room for a defense's boxes."""
    lit = selected if lit is None else lit
    pixel.shadow(surface, rect, pixel.DOT)
    pixel.bevel(surface, rect, PANEL_LO, YELLOW if selected else edge, edge=pixel.DOT)
    inner = rect.inflate(-2 * pixel.DOT, -2 * pixel.DOT)
    variants = face.variants
    art = _art_box(inner, 1, NARROW_SIDE + 4 if variants else 1, face)
    title, scene, tag = _draw_art(surface, art, face, MINI_TAG if rect.width < NARROW_WIDTH else NARROW_TAG,
                                 tight=rect.width < NARROW_WIDTH)
    drawn = draw_variant_row(surface, variants, (inner.left + 3, inner.bottom - NARROW_SIDE - 2),
                             side=NARROW_SIDE, room=inner.width - 6, lit=lit)
    return FaceLayout(art, title, None, drawn, pygame.Rect(inner.left, art.bottom, inner.width,
                                                         inner.bottom - art.bottom), scene, tag)


# -- building faces -------------------------------------------------------------------


def family_color(family: FootballCardFamily) -> pygame.Color:
    return PLAY_LINE_COLORS[play_family_kind(family)]


def run_or_pass(family: FootballCardFamily) -> str:
    return "RUN" if play_family_kind(family).value == "run" else "PASS"


def position_code(position: FootballPosition) -> str:
    return POSITION_SHORT[position]


def family_art(family: FootballCardFamily) -> pygame.Color:
    """A picture's color: red for a run, blue for a pass (and for the defense that beats it)."""
    return CARD_RUN_ART if run_or_pass(family) == "RUN" else CARD_PASS_ART


def _row_flash(
    flash: dict[FootballPosition, tuple[float, float]] | None, position: FootballPosition
) -> tuple[float | None, float]:
    """(bars before a refill, flash strength) for a row, or no flash."""
    if flash and position in flash:
        return flash[position]
    return None, 0.0


def _lead(definition, bars, flash, looks) -> FaceRow:
    position = definition.lead
    look = (looks or {}).get(position) or generic_look(position)
    return FaceRow(position_code(position), look, bars[position] if bars is not None else None,
                   *_row_flash(flash, position))


def play_face(
    definition: FootballPlayDefinition,
    *,
    clock: str | None = None,
    yards: str | None = None,
    bars: dict[FootballPosition, float] | None = None,
    gold: bool = False,
    flash: dict[FootballPosition, tuple[float, float]] | None = None,
    tag: CardTag | None = None,
    upgrades: tuple[FootballCardUpgrade, ...] = (),
    note: str | None = None,
    live: bool = False,
    looks: Looks | None = None,
) -> CardFace:
    return CardFace(
        kind=run_or_pass(definition.family),
        name=definition.name.upper(),
        art=family_art(definition.family),
        picture=definition.family,
        lead=_lead(definition, bars, flash, looks),
        clock=clock,
        yards=yards,
        note=note,
        tag=tag,
        upgrades=upgrades,
        live=live,
        gold=gold,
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
    looks: Looks | None = None,
) -> CardFace:
    return CardFace(
        kind="DEFENSE",
        name=definition.name.upper(),
        art=family_art(definition.family),
        picture=definition.family,
        lead=_lead(definition, bars, flash, looks),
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
    looks: Looks | None = None,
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
                         tag=plain_tag(definition), upgrades=upgrades, looks=looks)
    return scheme_face(definition, tag=plain_tag(definition), upgrades=upgrades, looks=looks)


def card_definition(card_id: str, offensive: bool) -> CardDefinition:
    """The play, defense call, or bonus card with this id in an offense or defense deck."""
    if not offensive:
        return DEFENSIVE_SCHEME_CATALOG[card_id]
    return BONUS_CARD_CATALOG.get(card_id) or OFFENSIVE_PLAY_CATALOG[card_id]


def copy_face(card: FootballCardCopy, offensive: bool, looks: Looks | None = None) -> CardFace:
    """A card lying in a pile during a match: no energy or
    count, its variants muted."""
    definition = card_definition(card.card_id, offensive)
    if isinstance(definition, FootballBonusCardDefinition):
        return bonus_face(definition)
    tag = plain_tag(definition)
    if isinstance(definition, FootballPlayDefinition):
        return play_face(definition, clock=f"{definition.clock_seconds}S", tag=tag,
                         upgrades=card.upgrades, live=True, looks=looks)
    return scheme_face(definition, tag=tag, upgrades=card.upgrades, live=True, looks=looks)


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
    looks: Looks | None = None,
) -> FaceLayout:
    """The shop / Playbook card above a ``bottom_gap`` footer strip. ``upgrades`` are an
    owned copy's (Playbook); ``service`` names the card-upgrade service on a
    definition-less card."""
    return draw_card_face(surface, rect, shop_face(definition, service_line, service, upgrades, looks),
                          edge=rarity_color(rarity), selected=selected, bottom_gap=bottom_gap)


__all__ = [
    "CardFace", "FaceLayout", "FaceRow", "bar_color", "bonus_face", "bonus_short_text", "card_definition",
    "card_edge", "card_facts", "card_rarity", "copy_face", "draw_card_face", "draw_energy_bar", "draw_lead_picture",
    "draw_mini_face",
    "draw_play_card_face", "family_art", "family_color", "fit_name", "fit_title",
    "play_face", "run_or_pass", "scheme_face", "service_face", "shop_face", "title_letters",
]
