"""Coach selection (plan step 19): the HOW IT WORKS panel and three staff pairs in the
retro kit (docs/mockups/retro/coach_select_8bit_mockup.png).

Each pair card shows two coach columns (portrait, the sword OFFENSE or shield DEFENSE
label, the name in the big pixel font on at most two lines, and the four position rows
with pips), then a bonus box per coach and the HIRE PAIR button. The selected pair is
raised with a yellow frame and the arrow above it. Hovering a coach opens the shared
inspect panel with its full perk rules; a keyboard-focused pair shows both.
"""

from collections.abc import Callable

import pygame

from src.ui import pixel
from src.ui.style import (
    COACH_BUTTON_BOTTOM_GAP,
    COACH_CARD_GAP,
    COACH_PERK_GAP,
    GREEN,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    MATCH_FOCUS,
    MODIFIER_NEGATIVE,
    MODIFIER_NEUTRAL,
    MODIFIER_POSITIVE,
    PANEL_HI,
    RED,
    RED_TEXT,
    STROKE_2,
    TEXT_14,
    TEXT_18,
    TEXT_40,
    YELLOW,
)
from src.engine import football_pauses
from src.engine.football_coaches import FootballCoachProfile
from src.engine.football_run_state import FootballGameControllerState
from src.ui.coach_art import draw_coach_portrait
from src.ui.football_coach_perks import coach_modifier_rows, coach_perk_short, modifier_text
from src.ui.football_draft_interaction import CoachInspection
from src.ui.football_inspect import InspectContent, coach_inspect, coach_pair_inspect
from src.ui.football_ui_kit import (
    blit_text,
    draw_card_button_label,
    draw_offense_label,
    draw_screen_header,
    draw_title_panel,
    fit_wrapped,
    plain_font,
    turf_field,
    team_accent,
)
from src.ui.motion import CardMotion, TitleFlip
from src.ui.theme import Theme
from src.ui.widgets import Button

TITLE = "CHOOSE YOUR STAFF"
SUBTITLE = "PICK 1 PAIR FOR THE RUN"
HIRE_LABEL = "HIRE PAIR"
SIDEBAR_TITLE = "HOW IT WORKS"
# (icon, color, heading, text)
SIDEBAR_POINTS = (
    ("updown", GREEN, "STAT BOOSTS", "Each coach makes two positions stronger."),
    ("star", YELLOW, "BALANCED", "A smaller boost for all four."),
    ("lock", RED, "LOCKED IN", "Staff can't be swapped this run."),
)
LEGEND_TITLE = "LEGEND"
LEGEND = ((GREEN, MODIFIER_POSITIVE, "= +5%"),)
SIDEBAR_KEYS = (("TAB", "NEXT PAIR"), ("ENTER", "HIRE"), ("← →", "BROWSE"))

# Mockup geometry doubled (1 mockup pixel = 2 game pixels).
HEADER_TOP = 10  # keeps the subtitle clear of the selected card's arrow
BODY_TOP = 100
BODY_BOTTOM = 704
SIDEBAR = pygame.Rect(16, BODY_TOP, 264, BODY_BOTTOM - BODY_TOP)
CARDS_LEFT = 296
CARDS_RIGHT = 1262
RAISE = 3 * pixel.DOT  # the selected card sits this much higher

# Offsets inside a pair card.
_COLUMN_INSET = 12
_COLUMN_GAP = 10
_PORTRAIT_TOP = 42
_PORTRAIT_HEIGHT = 132
_SIDE_TOP = 182
_NAME_TOP = 206
_NAME_STEP = 20
_MODS_TOP = 254
_MOD_ROW = 22
_PIPS_LEFT = 40
_DIVIDER = 350
_PERKS_HEAD = 358
_PERK_TOP = 384
_PERK_ROW = 52
_PERK_TEXT_LEFT = 38
_BUTTON_HEIGHT = 48

_NAME_FONT = TEXT_18
_PERK_SIZES = (TEXT_18, TEXT_14)  # the pixel font, then the narrow one


def modifier_color(value: float) -> pygame.Color:
    return MODIFIER_POSITIVE if value > 0 else MODIFIER_NEGATIVE if value < 0 else MODIFIER_NEUTRAL


def pair_card_rects(count: int) -> list[pygame.Rect]:
    """Each pair card where it sits unselected."""
    width = (CARDS_RIGHT - CARDS_LEFT - COACH_CARD_GAP * (count - 1)) // max(1, count)
    return [pygame.Rect(CARDS_LEFT + i * (width + COACH_CARD_GAP), BODY_TOP, width, BODY_BOTTOM - BODY_TOP)
            for i in range(count)]


def raised(card: pygame.Rect, active: bool) -> pygame.Rect:
    """Where a card is drawn: the selected one is raised."""
    return card.move(0, -RAISE) if active else pygame.Rect(card)


def hit_rect(card: pygame.Rect) -> pygame.Rect:
    """A card's pointer area: where it sits, raised or not."""
    return card.union(card.move(0, -RAISE))


def _column_rects(card: pygame.Rect) -> tuple[pygame.Rect, pygame.Rect]:
    width = (card.width - 2 * _COLUMN_INSET - _COLUMN_GAP) // 2
    top = card.top + _PORTRAIT_TOP
    height = _MODS_TOP + 4 * _MOD_ROW - _PORTRAIT_TOP
    return (pygame.Rect(card.left + _COLUMN_INSET, top, width, height),
            pygame.Rect(card.right - _COLUMN_INSET - width, top, width, height))


def _perk_rects(card: pygame.Rect) -> tuple[pygame.Rect, pygame.Rect]:
    inner = card.inflate(-2 * _COLUMN_INSET, 0)
    return tuple(pygame.Rect(inner.left, card.top + _PERK_TOP + row * (_PERK_ROW + COACH_PERK_GAP),
                             inner.width, _PERK_ROW) for row in range(2))


def perk_text_rect(row: pygame.Rect) -> pygame.Rect:
    """Room for a perk's words beside its sword or shield."""
    return pygame.Rect(row.left + _PERK_TEXT_LEFT, row.top, row.width - _PERK_TEXT_LEFT - 8, row.height)


def perk_lines(text: str, width: int):
    """A perk line in the largest font that keeps it to two lines."""
    return fit_wrapped(text, width, _PERK_SIZES, 2)


def name_lines(name: str, width: int) -> tuple[str, ...]:
    """A coach name in the big pixel font, on one or two lines."""
    return fit_wrapped(name, width, (_NAME_FONT,), 2)[1]


def select_button_rect(card: pygame.Rect) -> pygame.Rect:
    """The HIRE PAIR button of a card as drawn (pass the raised card when selected)."""
    return pygame.Rect(card.left + 14, card.bottom - COACH_BUTTON_BOTTOM_GAP - _BUTTON_HEIGHT,
                       card.width - 28, _BUTTON_HEIGHT)


class FootballCoachView:
    def __init__(
        self, theme: Theme, inspection: CoachInspection, focus_index: int,
        choose_coach: Callable[[int], None], team_name: str = "", *,
        title_flip: TitleFlip | None = None, card_motion: CardMotion | None = None,
    ) -> None:
        self.theme = theme
        self.inspection = inspection
        self.focus_index = focus_index
        self.choose_coach = choose_coach
        self.team_name = team_name
        self.title_flip = title_flip
        self.card_motion = card_motion
        self.accent = team_accent(theme.primary)

    # -- header ------------------------------------------------------------------

    def draw_backdrop(self, surface: pygame.Surface) -> None:
        surface.blit(turf_field(surface.get_size()), (0, 0))
        draw_screen_header(surface, TITLE, self.team_name, SUBTITLE,
                           top=HEADER_TOP, max_name=760, font=TEXT_40, flip=self.title_flip)

    # -- body --------------------------------------------------------------------

    def draw(self, surface: pygame.Surface, content: pygame.Rect,
             state: FootballGameControllerState) -> list[Button]:
        self._draw_sidebar(surface)
        offer = state.team_builder.coach_offer
        self.inspection.card_rects = [hit_rect(card) for card in pair_card_rects(len(offer))]
        active = self.inspection.active_index(self.focus_index)
        cards = [raised(card, index == active) for index, card in enumerate(pair_card_rects(len(offer)))]
        self.inspection.coach_rects = []
        # Choose this frame's panel first so the cards can highlight its coach.
        contents: dict[tuple, tuple[InspectContent, pygame.Rect]] = {}
        for index, (pair, rect) in enumerate(zip(offer, cards)):
            anchor = pygame.Rect(rect.left, rect.top + _PORTRAIT_TOP, rect.width,
                                 _PERK_TOP + 2 * _PERK_ROW + COACH_PERK_GAP - _PORTRAIT_TOP)
            for column, perk_row, coach in zip(_column_rects(rect), _perk_rects(rect),
                                               (pair.offense, pair.defense)):
                key = ("coach", index, coach.side.value)
                self.inspection.coach_rects += [(key, column), (key, perk_row)]
                contents[key] = (coach_inspect(coach, self._portrait_painter(coach)), anchor)
            contents[("coach", index, "pair")] = (coach_pair_inspect(index + 1, pair.offense, pair.defense),
                                                  anchor)
        self.inspection.inspect.prepare(
            contents, self.inspection.hover_coach, self.inspection.focus_key(self.focus_index),
        )
        if self.card_motion is not None:
            self.card_motion.row(pair_card_rects(len(offer)), active)
        for index in range(len(offer)):
            self._draw_card(surface, cards[index].move(0, self._shift(index, active == index)), index,
                            offer[index], active == index)
        return [
            Button(f"CHOOSE STAFF 0{index + 1}", lambda choice=index: self.choose_coach(choice),
                   select_button_rect(rect), variant="coach-select")
            for index, rect in enumerate(cards)
        ]

    def _portrait_painter(self, coach: FootballCoachProfile):
        return lambda target, box: draw_coach_portrait(target, box, coach.coach_id, self.theme.primary)

    def _highlighted(self, key: tuple) -> bool:
        return self.inspection.hover_coach == key or self.inspection.inspect.shown_key == key

    def draw_overlay(self, surface: pygame.Surface) -> None:
        """Paint the inspect panel above the cards (after buttons are drawn)."""
        self.inspection.inspect.paint(surface)

    # -- HOW IT WORKS ------------------------------------------------------------------

    def _draw_sidebar(self, surface: pygame.Surface) -> None:
        rect = SIDEBAR
        draw_title_panel(surface, rect, SIDEBAR_TITLE)
        box = rect.inflate(-32, 0)
        heading = plain_font(TEXT_18)
        y = rect.top + 50
        for name, color, title, text in SIDEBAR_POINTS:
            mark = pixel.draw_icon(surface, name, color, topleft=(box.left, y))
            blit_text(surface, heading, title, RED_TEXT if color == RED else color, rect,
                      midleft=(box.left + 26, mark.centery))
            font, lines = fit_wrapped(text, box.width - 4, (TEXT_18, TEXT_14), 2)
            line_y = y + 26
            for line in lines:
                blit_text(surface, font, line, MATCH_MUTED, rect, topleft=(box.left + 4, line_y))
                line_y += 20
            y += 98
        # The pip legend.
        y = rect.top + 344
        pygame.draw.rect(surface, PANEL_HI, (box.left, y, box.width, pixel.DOT))
        blit_text(surface, heading, LEGEND_TITLE, MATCH_MUTED, rect, topleft=(box.left, y + 12))
        x = box.left + 2
        for color, ink, text in LEGEND:
            pip = pixel.pips(surface, (x, y + 44), 1, 1, color)
            label = blit_text(surface, heading, text, ink, rect, midleft=(pip.right + 8, pip.centery))
            x = label.right + 20
        # The keys.
        y = rect.top + 440
        pygame.draw.rect(surface, PANEL_HI, (box.left, y, box.width, pixel.DOT))
        caps = [pygame.Rect(box.left + 4, y + 16 + row * 40, heading.size(keys)[0] + 12, 28)
                for row, (keys, _action) in enumerate(SIDEBAR_KEYS)]
        action_left = max(cap.right for cap in caps) + 12
        for cap, (keys, action) in zip(caps, SIDEBAR_KEYS):
            face = pixel.keycap(surface, cap)
            blit_text(surface, heading, keys, MATCH_INK, cap, center=face.center)
            blit_text(surface, heading, action, MATCH_TEXT, rect, midleft=(action_left, cap.centery))

    # -- pair cards ----------------------------------------------------------------------

    def _draw_card(self, surface: pygame.Surface, rect: pygame.Rect, index: int, pair,
                   active: bool) -> None:
        if not pixel.touches(surface, rect.inflate(20, 50)):
            return
        draw_title_panel(surface, rect, f"PAIR 0{index + 1}", active=active, sizes=(TEXT_18,))
        if active:
            pixel.selection_arrow(surface, rect)
        for column, coach in zip(_column_rects(rect), (pair.offense, pair.defense)):
            self._draw_coach_column(surface, column, coach,
                                    self._highlighted(("coach", index, coach.side.value)))
        pygame.draw.rect(surface, PANEL_HI, (rect.left + _COLUMN_INSET, rect.top + _DIVIDER,
                                             rect.width - 2 * _COLUMN_INSET, pixel.DOT))
        blit_text(surface, plain_font(TEXT_18), "PERKS" if football_pauses.HEAD_COACH_PERKS_ON else "BONUS", YELLOW if active else MATCH_MUTED, rect,
                  topleft=(rect.left + _COLUMN_INSET + 2, rect.top + _PERKS_HEAD))
        for perk_row, coach in zip(_perk_rects(rect), (pair.offense, pair.defense)):
            self._draw_perk_row(surface, perk_row, coach,
                                self._highlighted(("coach", index, coach.side.value)))

    def _draw_coach_column(self, surface: pygame.Surface, column: pygame.Rect,
                           coach: FootballCoachProfile, hovered: bool) -> None:
        top = column.top - _PORTRAIT_TOP
        portrait = pygame.Rect(column.left, column.top, column.width, _PORTRAIT_HEIGHT)
        pixel.portrait_box(surface, portrait)
        if hovered:
            pixel.rect(surface, MATCH_FOCUS, portrait, STROKE_2)
        draw_coach_portrait(surface, portrait.inflate(-8, -8), coach.coach_id, self.theme.primary)
        offense = coach.side.value == "offense"
        draw_offense_label(surface, coach.side.value.upper(), offense, column,
                           (column.left, top + _SIDE_TOP + 9), size=TEXT_18)
        name_font = plain_font(_NAME_FONT)
        for line_index, line in enumerate(name_lines(coach.name, column.width)):
            blit_text(surface, name_font, line, MATCH_TEXT, column,
                      topleft=(column.left, top + _NAME_TOP + line_index * _NAME_STEP))
        font = plain_font(TEXT_18)
        for row, (position_label, value) in enumerate(coach_modifier_rows(coach)):
            y = top + _MODS_TOP + row * _MOD_ROW
            blit_text(surface, font, position_label, MATCH_MUTED, column, topleft=(column.left, y))
            steps = min(4, round(abs(value) / 0.05))  # one pip per 5%
            pixel.pips(surface, (column.left + _PIPS_LEFT, y + 4), steps, 4, modifier_color(value))
            blit_text(surface, font, modifier_text(value), modifier_color(value), column,
                      topright=(column.right, y))

    def _draw_perk_row(self, surface: pygame.Surface, row: pygame.Rect, coach: FootballCoachProfile,
                       hovered: bool) -> None:
        pixel.inset(surface, row, MATCH_PANEL_HIGH if hovered else MATCH_PANEL_DEEP)
        offense = coach.side.value == "offense"
        pixel.draw_icon(surface, "sword" if offense else "shield",
                        center=(row.left + 18, row.centery))
        text_box = perk_text_rect(row)
        font, lines = perk_lines(coach_perk_short(coach), text_box.width)
        step = 20 if font.get_height() <= 18 else font.get_height()
        y = text_box.centery - step * len(lines) // 2 + 1
        for line in lines:
            blit_text(surface, font, line, MATCH_TEXT, text_box, topleft=(text_box.left, y))
            y += step

    # -- buttons -----------------------------------------------------------------

    def _shift(self, index: int, active: bool) -> int:
        """How far below its resting place a card is drawn this frame (``CardMotion``):
        only its picture moves, never its button or hover areas."""
        return 0 if self.card_motion is None else self.card_motion.shift(index, active)

    def draw_button(self, surface: pygame.Surface, button: Button, index: int, *,
                    pressed: bool) -> None:
        active = self.inspection.active_index(self.focus_index) == index
        place = button.rect.move(0, self._shift(index, active))
        if self.inspection.keyboard and button.focused:
            pixel.focus_ring(surface, place)
        face = pixel.button_face(surface, place, button.job, pressed=pressed and button.enabled,
                                 enabled=button.enabled, lit=active)
        draw_card_button_label(surface, face, HIRE_LABEL, active)
