"""Player draft (plan step 19): the roster tracker plus three candidate cards in the retro
kit (docs/mockups/retro/draft_pool_8bit_mockup.png).

The header matches coach selection. The sidebar lists the staff and every pick in draft
order: an open pick shows its position, UP NEXT or PICKING NOW, the coach pips, and the
coach bonus; a drafted one shows a position tag and the player's name, then coached
power and the partner link, with the bonus on the right. The selected card's partner
position lights up cyan with PARTNER. Each candidate card shows the name and position
tag in its title strip, a portrait (Heisman pose while selected), the stat box (power
base to coached with the coach tag, then volatility and stamina bars), the
partnership with a callout for an already-drafted partner, and the perk: its name with
partner and limit tags, its card line, and its full rules.
"""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

import pygame

from src.ui import pixel
from src.ui.style import (
    CYAN,
    GREEN,
    GREEN_DK,
    INK,
    ORANGE,
    PANEL_HI,
    PANEL_LO,
    RED_DK,
    RED_TEXT,
    SELECTED_FILL,
    DRAFT_BUTTON_BOTTOM_GAP,
    DRAFT_CARD_GAP,
    DRAFT_HEADING_STACK_GAP,
    DRAFT_ROW_GAP,
    MATCH_GOOD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_TEXT,
    MODIFIER_NEGATIVE,
    MODIFIER_NEUTRAL,
    MODIFIER_POSITIVE,
    RADIUS_6,
    RADIUS_9,
    STROKE_1,
    STROKE_2,
    TEXT_10,
    TEXT_11,
    TEXT_12,
    TEXT_13,
    TEXT_14,
    TEXT_18,
    TEXT_40,
    YELLOW,
)
from src.engine.football_enums import FootballPosition
from src.engine.football_roster import FootballPlayer
from src.engine.football_appearance import FootballPlayerAppearance, POSITION_ART
from src.engine.football_coaches import OFFENSIVE_POSITIONS
from src.engine.football_run_state import FootballGameControllerState
from src.engine.football_player_catalog import coached_player_power, player_type_for_id
from src.engine.football_team_builder import (
    PLAYER_DRAFT_ORDER, FootballPlayerCandidate, FootballTeamBuilderState,
)
from src.ui.football_coach_perks import COACH_POSITION_LABELS, modifier_text
from src.ui.football_display import _POSITION_LABELS, player_perk_text
from src.ui.football_draft_interaction import PlayerInspection
from src.ui.football_ui_kit import (
    fitted,
    fitting_font,
    blit_text,
    draw_card_button_label,
    draw_screen_header,
    draw_title_panel,
    fit_wrapped,
    mix,
    narrow_font,
    plain_font,
    night_field,
    team_accent,
)
from src.ui.player_art import draw_draft_player
from src.ui.stat_icons import stat_icon
from src.ui.text import wrap_text_lines
from src.ui.theme import Theme
from src.ui.widgets import Button

SIDEBAR_TITLE = "BUILD YOUR ROSTER"
NO_PARTNER = "No partner"
PARTNER_EXPLANATION = "+10% when both contribute to a play"
PARTNER_LABEL = "PARTNER"
PICKING_NOW = "PICKING NOW"
UP_NEXT = "UP NEXT"

# Mockup geometry doubled (1 mockup pixel = 2 game pixels), as on coach selection.
HEADER_TOP = 10
BODY_TOP = 100
BODY_BOTTOM = 704
SIDEBAR = pygame.Rect(16, BODY_TOP, 264, BODY_BOTTOM - BODY_TOP)
CARDS_LEFT = 296
CARDS_RIGHT = 1262
RAISE = 3 * pixel.DOT  # the selected card sits this much higher

# Tracker rows inside the sidebar.
_STAFF_TOP = 46
_STAFF_STEP = 18  # two staff lines, when both coach names don't fit on one
_ROWS_TOP = 88
_ROW_HEIGHT = 56
_ROW_PAD = 12
_LINE1 = 8
_LINE2 = 30

# Offsets inside a candidate card.
_INSET = 14
_PORTRAIT_TOP = 42
_PORTRAIT_HEIGHT = 112
_STATS_TOP = 162
_STATS_HEIGHT = 92
_PARTNER_TOP = 262
_CALLOUT_STEP = 17  # a two-line partner callout
_PERK_TOP = 342
_PERK_SIZES = (TEXT_14, TEXT_13, TEXT_12, TEXT_11)
_BUTTON_HEIGHT = 48
# Bars: volatility runs 0-20%, stamina 0-100%.
VOLATILITY_BAR_FULL = 0.2


def modifier_color(value: float) -> pygame.Color:
    return MODIFIER_POSITIVE if value > 0 else MODIFIER_NEGATIVE if value < 0 else MODIFIER_NEUTRAL


def power_text(value: float) -> str:
    """Power as the Depth Chart displays it (8-decimal rounding, no trailing zeros)."""
    return f"{round(value, 8):g}"


def position_coach_modifier(builder: FootballTeamBuilderState, position: FootballPosition) -> float:
    """The selected staff's modifier for ``position`` (offense coach for offense, else defense)."""
    pair = builder.selected_coach_pair
    if pair is None:
        return 0.0
    coach = pair.offense if position in OFFENSIVE_POSITIONS else pair.defense
    return coach.position_modifiers.get(position, 0.0)


def draft_coached_power(builder: FootballTeamBuilderState, player: FootballPlayer) -> float:
    """Coached power with the engine's own math, matching the Depth Chart's Modified Stats."""
    return coached_player_power(player, position_coach_modifier(builder, player.position))


@dataclass(frozen=True)
class TrackerRow:
    """What one draft tracker row shows."""

    position: FootballPosition
    modifier: float
    chip: str  # the coach bonus, e.g. "+20%"
    status: str  # "drafted", "current", or "up_next"
    name: str | None = None
    power: str | None = None  # coached power, e.g. "55"
    partner: str | None = None  # the partner's short position ("CB"), None for basic players
    partner_drafted: bool = False


def tracker_row(builder: FootballTeamBuilderState, position: FootballPosition) -> TrackerRow:
    modifier = position_coach_modifier(builder, position)
    drafted = builder.selected_players.get(position)
    if drafted is None:
        status = "current" if position is builder.required_position else "up_next"
        return TrackerRow(position, modifier, modifier_text(modifier), status)
    partner = _player_type(drafted).partner_position
    return TrackerRow(
        position, modifier, modifier_text(modifier), "drafted", drafted.name,
        power_text(draft_coached_power(builder, drafted)),
        short_position(partner) if partner is not None else None,
        partner is not None and partner in builder.selected_players,
    )


def tracker_partner_text(row: TrackerRow) -> str:
    """A drafted row's partner link: 'CB' after the check once drafted, else 'Partner CB'."""
    if row.partner is None:
        return NO_PARTNER
    return row.partner if row.partner_drafted else f"Partner {row.partner}"


def partner_callout(builder: FootballTeamBuilderState, player: FootballPlayer) -> tuple[str, bool] | None:
    """The card's partner line: ('Pairs with X (WR)', True), ('WR pick still to come', False), or None."""
    partner = _player_type(player).partner_position
    if partner is None:
        return None
    drafted = builder.selected_players.get(partner)
    if drafted is None:
        return f"{_partner_label(partner)} pick still to come", False
    return f"Pairs with {drafted.name} ({_partner_label(partner)})", True


def pair_card_rects(count: int) -> list[pygame.Rect]:
    """Each candidate card where it sits unselected."""
    width = (CARDS_RIGHT - CARDS_LEFT - DRAFT_CARD_GAP * (count - 1)) // max(1, count)
    return [pygame.Rect(CARDS_LEFT + i * (width + DRAFT_CARD_GAP), BODY_TOP, width, BODY_BOTTOM - BODY_TOP)
            for i in range(count)]


def raised(card: pygame.Rect, active: bool) -> pygame.Rect:
    """Where a card is drawn: the selected one is raised."""
    return card.move(0, -RAISE) if active else pygame.Rect(card)


def hit_rect(card: pygame.Rect) -> pygame.Rect:
    """A card's pointer area: where it sits, raised or not."""
    return card.union(card.move(0, -RAISE))


def tracker_row_rects() -> dict[FootballPosition, pygame.Rect]:
    return {
        position: pygame.Rect(SIDEBAR.left + 14, SIDEBAR.top + _ROWS_TOP + index * (_ROW_HEIGHT + DRAFT_ROW_GAP),
                              SIDEBAR.width - 28, _ROW_HEIGHT)
        for index, position in enumerate(PLAYER_DRAFT_ORDER)
    }


def draft_button_rect(card: pygame.Rect) -> pygame.Rect:
    """The DRAFT button of a card as drawn (pass the raised card when selected)."""
    return pygame.Rect(card.left + _INSET, card.bottom - DRAFT_BUTTON_BOTTOM_GAP - _BUTTON_HEIGHT,
                       card.width - 2 * _INSET, _BUTTON_HEIGHT)


def short_position(position: FootballPosition) -> str:
    """The short position name of tags and links ('QB', 'OL', 'SAF')."""
    return COACH_POSITION_LABELS[position]


def _partner_label(position: FootballPosition) -> str:
    """The partner position as the partnership line spells it ('WR', 'O-line')."""
    return _draft_position_label(position)


_CHECK_WIDTH = 10


def _draw_check(surface: pygame.Surface, left: int, centery: int, color: pygame.Color) -> int:
    """A small check mark; returns its right edge."""
    pygame.draw.lines(surface, color, False,
                      ((left, centery), (left + 3, centery + 3), (left + 9, centery - 4)), STROKE_2)
    return left + _CHECK_WIDTH


def _draw_arrow(surface: pygame.Surface, left: int, centery: int, color: pygame.Color) -> int:
    """A small right arrow between base and coached power; returns its right edge."""
    pygame.draw.rect(surface, color, (left, centery - 1, 10, 2))
    for step in range(4):
        pygame.draw.rect(surface, color, (left + 8 + step, centery - 4 + step, 2, 8 - 2 * step))
    return left + 12


def _position_tag(surface: pygame.Surface, left: int, centery: int, text: str, container: pygame.Rect,
                  *, fill=PANEL_LO, ink=MATCH_TEXT) -> pygame.Rect:
    """A short position name in a small dark box."""
    font = plain_font(TEXT_18)
    tag = pygame.Rect(left, 0, font.size(text)[0] + 8, 22)
    tag.centery = centery
    pygame.draw.rect(surface, INK, tag)
    pygame.draw.rect(surface, fill, tag.inflate(-2 * pixel.DOT, -2 * pixel.DOT))
    blit_text(surface, font, text, ink, container, midleft=(tag.left + 5, tag.centery + 1))
    return tag


class FootballPlayerDraftView:
    def __init__(
        self, theme: Theme, inspection: PlayerInspection, focus_index: int,
        choose_player: Callable[[FootballPosition, FootballPlayerCandidate, FootballPlayerAppearance], None],
        team_name: str = "",
    ) -> None:
        self.theme = theme
        self.player_inspection = inspection
        self.focus_index = focus_index
        self.choose_player = choose_player
        self.team_name = team_name
        self.accent = team_accent(theme.primary)
        self.tracker_rects: dict[FootballPosition, pygame.Rect] = {}
        self._perk_size = _PERK_SIZES[0]

    # -- header ------------------------------------------------------------------

    def draw_backdrop(self, surface: pygame.Surface, state: FootballGameControllerState | None = None) -> None:
        surface.blit(night_field(surface.get_size()), (0, 0))
        if state is None:
            return
        builder = state.team_builder
        position = builder.required_position
        current = _POSITION_LABELS[position] if position is not None else "COMPLETE"
        pick = min(len(builder.selected_players) + 1, len(PLAYER_DRAFT_ORDER))
        draw_screen_header(surface, "DRAFT POOL · ", self.team_name,
                           f"Pick {pick} of {len(PLAYER_DRAFT_ORDER)}", self.theme.primary, accent=current,
                           top=HEADER_TOP, max_name=760, font=TEXT_40)

    # -- body --------------------------------------------------------------------

    def draw(self, surface: pygame.Surface, content: pygame.Rect,
             state: FootballGameControllerState) -> list[Button]:
        builder = state.team_builder
        offers = tuple(candidate for candidate in builder.current_offer
                       if isinstance(candidate, FootballPlayerCandidate))
        if len(offers) != len(builder.current_offer):
            raise RuntimeError("The controller returned a non-player draft offer.")
        self.player_inspection.set_offers(offers)
        places = pair_card_rects(len(offers))
        self.player_inspection.card_rects = [hit_rect(card) for card in places]
        active = self.player_inspection.active_index(self.focus_index)
        cards = [raised(card, index == active) for index, card in enumerate(places)]
        self.player_inspection.partner_row = None
        if active is not None and 0 <= active < len(offers):
            self.player_inspection.partner_row = _player_type(offers[active].player).partner_position
        self._draw_sidebar(surface, builder)

        # One perk text size for all three cards, so the row reads evenly.
        self._perk_size = min((_perk_size(_player_type(c.player), _perk_text_rect(rect, _player_type(c.player).perk))
                               for c, rect in zip(offers, places)), default=_PERK_SIZES[0])
        buttons: list[Button] = []
        self.player_inspection.portraits = [None] * len(offers)
        appearances = [
            FootballPlayerAppearance(
                POSITION_ART[candidate.position], self.player_inspection.skin_tones[index],
                tuple(self.theme.primary[:3]), tuple(self.theme.secondary[:3]),
            )
            for index, candidate in enumerate(offers)
        ]
        for index in range(len(offers)):
            self._draw_card(surface, cards[index], index, offers[index], appearances[index], builder,
                            active == index)
        for candidate, rect, appearance in zip(offers, cards, appearances):
            buttons.append(Button(
                f"DRAFT {candidate.position.value}",
                lambda player=candidate, art=appearance: self.choose_player(player.position, player, art),
                draft_button_rect(rect), variant="draft-select",
            ))
        return buttons

    # -- sidebar: staff and draft tracker ------------------------------------------

    def _draw_sidebar(self, surface: pygame.Surface, builder: FootballTeamBuilderState) -> None:
        rect = SIDEBAR
        draw_title_panel(surface, rect, SIDEBAR_TITLE)
        box = rect.inflate(-32, 0)
        self._draw_staff(surface, rect, box, builder)
        self.tracker_rects = tracker_row_rects()
        for position, row in self.tracker_rects.items():
            self._draw_tracker_row(surface, row, position, builder)

    def _draw_staff(self, surface: pygame.Surface, rect: pygame.Rect, box: pygame.Rect,
                    builder: FootballTeamBuilderState) -> None:
        """STAFF and both coach names on one line, or one coach a line when they don't fit."""
        label_font = narrow_font()
        pair = builder.selected_coach_pair
        names_left = box.left + label_font.size("STAFF")[0] + 10
        width = box.right - names_left
        top = rect.top + _STAFF_TOP
        if pair is None:
            blit_text(surface, label_font, "STAFF", MATCH_MUTED, rect, midleft=(box.left, top + 8))
            blit_text(surface, label_font, "No staff", MATCH_TEXT, rect, midleft=(names_left, top + 8))
            return
        offense, defense = pair.offense.name, pair.defense.name
        separator = " · "
        font = narrow_font()
        one_line = font.size(offense + separator + defense)[0] <= width
        first = top + (8 if one_line else 0)
        blit_text(surface, label_font, "STAFF", MATCH_MUTED, rect,
                  midleft=(box.left, first + (0 if one_line else _STAFF_STEP // 2)))
        name_font, offense_text = fitted(font, offense, width - font.size(separator.rstrip())[0])
        drawn = blit_text(surface, name_font, offense_text, ORANGE, rect, midleft=(names_left, first))
        drawn = blit_text(surface, font, separator if one_line else separator.rstrip(), MATCH_MUTED, rect,
                          midleft=(drawn.right, first))
        if one_line:
            blit_text(surface, font, defense, CYAN, rect, midleft=(drawn.right, first))
            return
        blit_text(surface, *fitted(font, defense, width), CYAN, rect,
                  midleft=(names_left, first + _STAFF_STEP))

    def _draw_tracker_row(self, surface: pygame.Surface, row: pygame.Rect, position: FootballPosition,
                          builder: FootballTeamBuilderState) -> None:
        info = tracker_row(builder, position)
        drafted = info.status == "drafted"
        current = info.status == "current"
        partner_lit = position is self.player_inspection.partner_row
        pygame.draw.rect(surface, INK, row)
        if current:
            pygame.draw.rect(surface, YELLOW, row.inflate(-2 * pixel.DOT, -2 * pixel.DOT))
            pygame.draw.rect(surface, SELECTED_FILL, row.inflate(-4 * pixel.DOT, -4 * pixel.DOT))
            pixel.draw_icon(surface, "play", YELLOW, midright=(row.left - pixel.DOT, row.centery))
        else:
            pygame.draw.rect(surface, MATCH_PANEL if drafted else PANEL_LO,
                             row.inflate(-2 * pixel.DOT, -2 * pixel.DOT))
        if partner_lit:
            pixel.rect(surface, CYAN, row, pixel.DOT)
            pygame.draw.rect(surface, CYAN, (row.left + 2, row.top + 2, 4, row.height - 4))

        font = plain_font(TEXT_18)
        text = pygame.Rect(row.left + _ROW_PAD, row.top, row.width - 2 * _ROW_PAD, row.height)
        line1 = row.top + _LINE1
        line2 = row.top + _LINE2
        # The coach bonus on the right of the second line.
        chip = blit_text(surface, font, info.chip, modifier_color(info.modifier), text,
                         topright=(text.right, line2))
        if not drafted:
            blit_text(surface, font, _POSITION_LABELS[position], MATCH_TEXT if current else MATCH_MUTED, text,
                      topleft=(text.left, line1))
            steps = min(4, round(abs(info.modifier) / 0.05))  # one pip per 5%, as on coach pick
            pixel.pips(surface, (text.right - 46, line1 + 4), steps, 4, modifier_color(info.modifier))
            if partner_lit:
                self._draw_partner_mark(surface, text, line2)
            else:
                blit_text(surface, font, PICKING_NOW if current else UP_NEXT,
                          YELLOW if current else MATCH_MUTED, text, topleft=(text.left, line2))
            return
        tag = _position_tag(surface, text.left - 2, line1 + 9, short_position(position), text,
                            fill=CYAN if partner_lit else PANEL_LO, ink=MATCH_INK if partner_lit else MATCH_TEXT)
        small = narrow_font()
        name_left = tag.right + 8
        blit_text(surface, *fitted(small, info.name, text.right - name_left), MATCH_TEXT, text,
                  midleft=(name_left, tag.centery))
        middle = line2 + 9
        power = blit_text(surface, small, f"PWR {info.power}", modifier_color(info.modifier), text,
                          midleft=(text.left, middle))
        x = power.right + 10
        room = chip.left - 6
        if partner_lit:
            # The selected card's partner: PARTNER in place of this row's own link.
            link = pixel.draw_icon(surface, "link", midleft=(x, middle))
            blit_text(surface, small, PARTNER_LABEL, CYAN, text, midleft=(link.right + 4, middle))
            return
        if info.partner is not None and info.partner_drafted:
            x = _draw_check(surface, x, middle, MATCH_GOOD) + 4
        blit_text(surface, *fitted(small, tracker_partner_text(info), room - x),
                  MATCH_TEXT if info.partner_drafted else MATCH_MUTED, text, midleft=(x, middle))

    @staticmethod
    def _draw_partner_mark(surface: pygame.Surface, text: pygame.Rect, top: int) -> None:
        link = pixel.draw_icon(surface, "link", topleft=(text.left, top + 2))
        blit_text(surface, plain_font(TEXT_18), PARTNER_LABEL, CYAN, text,
                  topleft=(link.right + 6, top))

    # -- candidate cards -----------------------------------------------------------

    def _draw_card(self, surface: pygame.Surface, rect: pygame.Rect, index: int,
                   candidate: FootballPlayerCandidate, appearance: FootballPlayerAppearance,
                   builder: FootballTeamBuilderState, active: bool) -> None:
        draw_title_panel(surface, rect, "", active=active)
        if active:
            pixel.selection_arrow(surface, rect)
        strip_middle = rect.top + 20
        tag_text = short_position(candidate.position)
        tag_width = plain_font(TEXT_18).size(tag_text)[0] + 8
        tag = _position_tag(surface, rect.right - 12 - tag_width, strip_middle, tag_text, rect)
        name_room = tag.left - 8 - (rect.left + 12)
        font = fitting_font(candidate.name, name_room, TEXT_18)
        blit_text(surface, *fitted(font, candidate.name, name_room), MATCH_INK if active else MATCH_TEXT,
                  pygame.Rect(rect.left + 12, rect.top, name_room, 40), midleft=(rect.left + 12, strip_middle + 1))

        inner = rect.inflate(-2 * _INSET, 0)
        portrait = pygame.Rect(inner.left, rect.top + _PORTRAIT_TOP, inner.width, _PORTRAIT_HEIGHT)
        pixel.portrait_box(surface, portrait)
        art = portrait.inflate(-10, -8)
        draw_draft_player(surface, art, appearance, active)
        self.player_inspection.portraits[index] = (art, appearance, active)

        self._draw_stats(surface, pygame.Rect(inner.left, rect.top + _STATS_TOP, inner.width, _STATS_HEIGHT),
                         candidate.player, builder)
        self._draw_partnership(surface, partner_box(rect), candidate.player, builder)
        self._draw_perk(surface, _perk_box(rect), _player_type(candidate.player))

    def _draw_stats(self, surface: pygame.Surface, box: pygame.Rect, player: FootballPlayer,
                    builder: FootballTeamBuilderState) -> None:
        pixel.inset(surface, box)
        layout = stat_box_layout(box, player, builder)
        font, small = plain_font(TEXT_18), narrow_font()
        for icon, rect in zip(layout.icons, layout.icon_rects):
            surface.blit(icon, rect)
        for (text, color), rect in zip(layout.labels, layout.label_rects):
            blit_text(surface, small, text, color, box, topleft=rect.topleft)
        # Power: base, then coached power in the coach's color, with the coach tag before it.
        modifier = layout.modifier
        pygame.draw.rect(surface, GREEN_DK if modifier > 0 else RED_DK if modifier < 0 else PANEL_HI, layout.tag)
        blit_text(surface, small, layout.tag_text, MATCH_TEXT, box, center=layout.tag.center)
        for text, color, rect in layout.numbers:
            blit_text(surface, font, text, color, box, topleft=rect.topleft)
        if layout.arrow is not None:
            _draw_arrow(surface, layout.arrow.left, layout.arrow.centery, MATCH_MUTED)
        # Volatility and stamina: a pixel bar and the value.
        for (value, full, color), bar, (text, rect) in zip(layout.bar_values, layout.bars, layout.values):
            pixel.stat_bar(surface, bar, min(1.0, value / full), color)
            blit_text(surface, font, text, MATCH_TEXT, box, topleft=rect.topleft)

    def _draw_partnership(self, surface: pygame.Surface, box: pygame.Rect, player: FootballPlayer,
                          builder: FootballTeamBuilderState) -> None:
        partner = _player_type(player).partner_position
        heading = plain_font(TEXT_18)
        link = pixel.draw_icon(surface, "link", topleft=(box.left, box.top + 2))
        if partner is None:
            blit_text(surface, heading, NO_PARTNER, MATCH_MUTED, box, topleft=(link.right + 6, box.top))
            return
        label = blit_text(surface, heading, PARTNER_LABEL, CYAN, box, topleft=(link.right + 6, box.top))
        blit_text(surface, heading, _partner_label(partner), MATCH_TEXT, box, topleft=(label.right + 4, box.top))
        small = narrow_font()
        blit_text(surface, small, PARTNER_EXPLANATION, MATCH_MUTED, box, topleft=(box.left, box.top + 20))
        callout = pygame.Rect(box.left, box.top + 41, box.width, 22)
        text, linked = partner_callout(builder, player)
        if not linked:
            blit_text(surface, *fitted(small, text, callout.width), MATCH_MUTED, box,
                      midleft=(callout.left, callout.centery))
            return
        text_left = callout.left + 8 + _CHECK_WIDTH + 6
        lines = [text]
        if small.size(text)[0] > callout.right - 8 - text_left:
            # Two lines, in a taller box that starts higher (the perk box stays put).
            lines = list(wrap_text_lines(text, small, callout.right - 8 - text_left))
            callout = pygame.Rect(box.left, box.bottom - 4 - len(lines) * _CALLOUT_STEP,
                                  box.width, 4 + len(lines) * _CALLOUT_STEP)
        pixel.rect(surface, mix(MATCH_PANEL_DEEP, MATCH_GOOD, 0.12), callout, border_radius=RADIUS_6)
        pixel.rect(surface, mix(MATCH_GOOD, MATCH_PANEL_DEEP, 0.5), callout, STROKE_1, border_radius=RADIUS_6)
        _draw_check(surface, callout.left + 8, callout.centery, MATCH_GOOD)
        first = callout.centery - (len(lines) - 1) * _CALLOUT_STEP / 2
        for index, line in enumerate(lines):
            blit_text(surface, *fitted(small, line, callout.right - 8 - text_left), MATCH_TEXT, callout,
                      midleft=(text_left, round(first + index * _CALLOUT_STEP)))

    def _draw_perk(self, surface: pygame.Surface, box: pygame.Rect, player_type) -> None:
        pixel.inset(surface, box)
        perk = player_type.perk
        inner = _perk_text_rect_in(box, perk)
        paragraphs = _perk_paragraphs(player_type)
        if perk is not None:
            heading_top = box.inflate(-20, -14).top
            star = pixel.draw_icon(surface, "star", topleft=(inner.left - 2, heading_top))
            draw_perk_heading(surface, pygame.Rect(star.right + 6, heading_top, inner.right - star.right - 6, 18),
                              perk, color=YELLOW)
        else:
            inner.top -= _PERK_TAG_SPACE
        # The shared size fits every card; a card whose text alone runs longer shrinks itself.
        size = min(self._perk_size, _perk_size(player_type, _perk_text_rect_in(box, perk)))
        line_height = _perk_line_height(player_type, inner, size)
        y = inner.top
        for index, text in enumerate(paragraphs):
            # The card line is prominent; the full rules follow in a muted color.
            emphasis = perk is not None and index == 0
            font, lines = fit_wrapped(text, inner.width, (size,), 99)
            for line in lines:
                blit_text(surface, font, line, MATCH_TEXT if emphasis else MATCH_MUTED, box,
                          topleft=(inner.left, y))
                y += line_height
            if emphasis:
                y += 4

    # -- buttons -----------------------------------------------------------------

    def draw_button(self, surface: pygame.Surface, button: Button, index: int, *, pressed: bool) -> None:
        active = self.player_inspection.active_index(self.focus_index) == index
        if self.player_inspection.keyboard and button.focused:
            pixel.focus_ring(surface, button.rect)
        face = pixel.button_face(surface, button.rect, main=active, pressed=pressed and button.enabled)
        position = FootballPosition(button.label.removeprefix("DRAFT ").strip())
        draw_card_button_label(surface, face, f"DRAFT {_POSITION_LABELS[position]}", active)


@dataclass(frozen=True)
class StatBoxLayout:
    """Where everything in a candidate's stat box goes: three evenly spaced rows
    (POWER, VOLATILITY, STAMINA), each an icon and label, then power's coach tag and
    numbers, or a bar and the value."""

    rows: tuple[int, int, int]
    icons: tuple[pygame.Surface, ...]
    icon_rects: tuple[pygame.Rect, ...]
    labels: tuple[tuple[str, pygame.Color], ...]
    label_rects: tuple[pygame.Rect, ...]
    modifier: float
    tag_text: str
    tag: pygame.Rect
    numbers: tuple[tuple[str, pygame.Color, pygame.Rect], ...]  # base, (coached)
    arrow: pygame.Rect | None
    bar_values: tuple[tuple[float, float, pygame.Color], ...]
    bars: tuple[pygame.Rect, pygame.Rect]
    values: tuple[tuple[str, pygame.Rect], tuple[str, pygame.Rect]]


STAT_LABEL_GAP = 8  # between a label and what follows it


def stat_box_layout(box: pygame.Rect, player: FootballPlayer, builder: FootballTeamBuilderState) -> StatBoxLayout:
    inner = box.inflate(-16, 0)
    font, small = plain_font(TEXT_18), narrow_font()
    line = font.get_height()
    step = (box.height - line) // 3
    first = box.top + (box.height - line - 2 * step) // 2
    rows = (first, first + step, first + 2 * step)
    stats = (("power", "POWER", ORANGE), ("volatility", "VOLATILITY", RED_TEXT), ("stamina", "STAMINA", GREEN))
    icons = tuple(stat_icon(stat, 12) for stat, _label, _color in stats)
    label_left = inner.left + max(icon.get_width() for icon in icons) + 6
    icon_rects = tuple(icon.get_rect(midleft=(inner.left, top + line // 2)) for icon, top in zip(icons, rows))
    label_rects = tuple(pygame.Rect((label_left, top + (line - small.get_height()) // 2), small.size(label))
                        for (_stat, label, _color), top in zip(stats, rows))

    modifier = position_coach_modifier(builder, player.position)
    base = f"{player.power:g}"
    coached = power_text(draft_coached_power(builder, player))
    numbers: list[tuple[str, pygame.Color, pygame.Rect]] = []
    arrow = None
    right = inner.right
    if coached != base:
        rect = pygame.Rect((0, rows[0]), font.size(coached))
        rect.right = right
        numbers.append((coached, modifier_color(modifier), rect))
        arrow = pygame.Rect(rect.left - 16, rows[0] + line // 2 - 4, 12, 8)
        right = arrow.left - 4
    rect = pygame.Rect((0, rows[0]), font.size(base))
    rect.right = right
    numbers.insert(0, (base, MATCH_TEXT, rect))
    tag_text = f"{modifier_text(modifier)} COACH"
    tag = pygame.Rect(0, 0, small.size(tag_text)[0] + 8, line)
    tag.midright = (rect.left - 6, rows[0] + line // 2)

    texts = (_draft_percentage(player.volatility), _draft_percentage(player.stamina))
    value_width = max(font.size(text)[0] for text in ("99%", *texts))
    bar_left = max(label_rects[1].right, label_rects[2].right) + STAT_LABEL_GAP
    bar_right = inner.right - value_width - 8
    bars = tuple(pygame.Rect(bar_left, top + line // 2 - 5, bar_right - bar_left, 10) for top in rows[1:])
    values = tuple((text, pygame.Rect((inner.right - font.size(text)[0], top), font.size(text)))
                   for text, top in zip(texts, rows[1:]))
    return StatBoxLayout(
        rows, icons, icon_rects, tuple((label, color) for _stat, label, color in stats), label_rects,
        modifier, tag_text, tag, tuple(numbers), arrow,
        ((player.volatility, VOLATILITY_BAR_FULL, RED_TEXT), (player.stamina, 1.0, GREEN)), bars, values,
    )


def partner_box(card: pygame.Rect) -> pygame.Rect:
    """The partnership block of a card (as drawn)."""
    inner = card.inflate(-2 * _INSET, 0)
    return pygame.Rect(inner.left, card.top + _PARTNER_TOP, inner.width, _PERK_TOP - _PARTNER_TOP - 4)


_PERK_TAG_SPACE = 24


def _perk_box(card: pygame.Rect) -> pygame.Rect:
    inner = card.inflate(-2 * _INSET, 0)
    top = card.top + _PERK_TOP
    return pygame.Rect(inner.left, top, inner.width, draft_button_rect(card).top - 8 - top)


_HEADING_NAME_SIZES = (TEXT_14, TEXT_13, TEXT_12, TEXT_11)
_HEADING_TAG_ROW = 18  # height of the stacked tag row


def _perk_heading_tags(perk, status: str | None) -> list[str]:
    from src.ui.football_player_perks import limit_label, partner_tag

    limit = limit_label(perk)
    if limit and status:
        limit = f"{limit} {status}"
    return [text for text in (partner_tag(perk), limit) if text]


def perk_heading_layout(perk, status: str | None, width: int) -> tuple[int, bool]:
    """The perk name size and whether its tags stack on a second row.

    The name and tags share one row at the largest size that fits; otherwise
    the name takes its own row (at the largest size that fits the width) and
    the tags sit on a small row under it. The name is never shortened.
    """
    tag_font = plain_font(TEXT_10)
    tags = _perk_heading_tags(perk, status)
    tags_width = sum(tag_font.size(text)[0] + 8 + 3 for text in tags)
    name = perk.name.upper()
    for size in _HEADING_NAME_SIZES:
        if plain_font(size).size(name)[0] + 4 + tags_width <= width:
            return size, False
    if not tags:
        return _HEADING_NAME_SIZES[-1], False
    size = next(
        (size for size in _HEADING_NAME_SIZES if plain_font(size).size(name)[0] <= width),
        _HEADING_NAME_SIZES[-1],
    )
    return size, True


def perk_heading_extra(perk, status: str | None, width: int) -> int:
    """Extra height a stacked heading needs below its one-row height."""
    _size, stacked = perk_heading_layout(perk, status, width)
    return _HEADING_TAG_ROW + DRAFT_HEADING_STACK_GAP if stacked else 0


def draw_perk_heading(surface: pygame.Surface, row: pygame.Rect, perk, status: str | None = None,
                      *, color=MATCH_TEXT) -> int:
    """The perk name with its partner ('WITH WR') and limit ('1/DRIVE') tags.

    In a match, ``status`` (READY, USED, ARMED, or IDLE) joins the limit tag.
    Returns the bottom of the heading, which is below ``row`` when the tags
    stack under a long name (see ``perk_heading_extra``).
    """
    size, stacked = perk_heading_layout(perk, status, row.width)
    tags = _perk_heading_tags(perk, status)
    tag_font = plain_font(TEXT_10)
    name_font = plain_font(size)
    if stacked:
        tag_row = pygame.Rect(row.left, row.bottom + DRAFT_HEADING_STACK_GAP, row.width, _HEADING_TAG_ROW)
        x = row.left
        for text in tags:
            tag = pygame.Rect(x, tag_row.top, tag_font.size(text)[0] + 8, tag_row.height)
            _draw_perk_tag(surface, tag, text, tag_font)
            x = tag.right + 3
        name_right = row.right
        bottom = tag_row.bottom
    else:
        x = row.right
        for text in reversed(tags):
            tag = pygame.Rect(0, 0, tag_font.size(text)[0] + 8, max(18, row.height))
            tag.midright = (x, row.centery)
            _draw_perk_tag(surface, tag, text, tag_font)
            x = tag.left - 3
        name_right = x - 4 if tags else row.right
        bottom = row.bottom
    name_box = pygame.Rect(row.left, row.top - 2, max(20, name_right - row.left), row.height + 4)
    blit_text(surface, *fitted(name_font, perk.name.upper(), name_box.width),
              color, name_box, midleft=(row.left, row.centery))
    return bottom


def _draw_perk_tag(surface: pygame.Surface, tag: pygame.Rect, text: str, font) -> None:
    partner = text.startswith("WITH ")
    ready = text.endswith(("READY", "ARMED"))
    color = MATCH_GOOD if partner or ready else MATCH_MUTED
    pixel.rect(surface, MATCH_PANEL, tag, border_radius=RADIUS_9)
    pixel.rect(surface, color, tag, STROKE_1, border_radius=RADIUS_9)
    blit_text(surface, font, text, MATCH_GOOD if partner or ready else MATCH_MUTED, tag,
              center=tag.center)


def _perk_text_rect_in(box: pygame.Rect, perk=None) -> pygame.Rect:
    """The perk text area below the perk name and its tags (stacked when long)."""
    inner = box.inflate(-20, -14)
    space = _PERK_TAG_SPACE + (perk_heading_extra(perk, None, inner.width) if perk is not None else 0)
    return pygame.Rect(inner.left, inner.top + space, inner.width, inner.height - space)


def _perk_text_rect(card: pygame.Rect, perk=None) -> pygame.Rect:
    return _perk_text_rect_in(_perk_box(card), perk)


def _perk_paragraphs(player_type) -> list[str]:
    """The card line and the full rules; the perk name is drawn in the heading row."""
    paragraphs = player_perk_text(player_type).split("\n")
    if player_type.perk is not None:
        return paragraphs[1:]
    return paragraphs


def _perk_size(player_type, rect: pygame.Rect) -> int:
    """The largest perk text size whose wrapped lines fit ``rect``."""
    paragraphs = _perk_paragraphs(player_type)
    for size in _PERK_SIZES:
        height = 0
        for index, text in enumerate(paragraphs):
            emphasis = player_type.perk is not None and index == 0
            font, lines = fit_wrapped(text, rect.width, (size,), 99)
            height += len(lines) * font.get_height() + (4 if emphasis else 0)
        if height <= rect.height:
            return size
    return _PERK_SIZES[-1]


def _perk_line_height(player_type, rect: pygame.Rect, size: int) -> int:
    """The font's own line height, or a little less for the few longest perks."""
    height = plain_font(size).get_height()
    lines = sum(len(fit_wrapped(text, rect.width, (size,), 99)[1])
                for text in _perk_paragraphs(player_type))
    return height if lines * height + 4 <= rect.height else max(height - 2, (rect.height - 4) // lines)


def _player_type(player: FootballPlayer):
    if player.player_type_id is None:
        raise RuntimeError("Drafted players must have a catalog player type.")
    return player_type_for_id(player.player_type_id)


def _draft_percentage(value: float) -> str:
    percentage = format(Decimal(str(value)) * 100, "f")
    if "." in percentage:
        percentage = percentage.rstrip("0").rstrip(".")
    return f"{percentage}%"


def _draft_position_label(position: FootballPosition) -> str:
    labels = {
        FootballPosition.QB: "QB",
        FootballPosition.RB: "RB",
        FootballPosition.WR: "WR",
        FootballPosition.O_LINE: "O-line",
        FootballPosition.D_LINE: "D-line",
        FootballPosition.LINEBACKERS: "Linebackers",
        FootballPosition.CORNERBACKS: "Cornerbacks",
        FootballPosition.SAFETIES: "Safeties",
    }
    return labels[position]
