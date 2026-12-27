"""The staff screen (plan step 26, docs/mockups/balatro/step26/a-pick-each.png): every
offered coach on one row, offense then defense. One of each is picked, then HIRE STAFF.

Gold means picked, and only that. The card under the pointer or the keyboard is raised
with a white outline. The whole card is the button. The row's layout works for any number
of coaches a side (``staff_card_rects``); plan step 28 offers three.
"""

from collections.abc import Callable

import pygame

from src.engine.football_coaches import (
    HEAD_COACHES,
    FootballCoachOffer,
    FootballCoachProfile,
    coach_for_id,
)
from src.engine.football_effect_lines import head_coach_line
from src.engine.football_run_state import FootballGameControllerState
from src.ui import pixel
from src.ui.effect_tags import draw_effect, fit_effect
from src.ui.coach_art import draw_coach_portrait
from src.ui.football_draft_interaction import StaffPicks
from src.ui.football_ui_kit import (
    blit_text,
    blit_title,
    draw_button_label,
    narrow_font,
    fit_wrapped,
    plain_font,
    turf_field,
)
from src.ui.motion import CardMotion, TitleFlip
from src.ui.style import (
    BUTTON_OFF_TEXT,
    BUTTON_TEXT,
    CYAN,
    MATCH_FOCUS,
    MATCH_TEXT,
    ORANGE,
    PANEL,
    STAFF_CARD_GAP,
    TEXT_16,
    TEXT_20,
    TEXT_24,
    TEXT_30,
    TEXT_40,
)
from src.ui.theme import Theme
from src.ui.widgets import Button

TITLE = "CHOOSE YOUR STAFF"
SUBTITLE = "Pick one offense coach and one defense coach for the run."
HIRE_LABEL = "HIRE STAFF"
PICKED_LABEL = "PICKED"
STAFF_LABEL = "YOUR STAFF: "
NOBODY_LABEL = "PICK ONE OF EACH"
SIDES = (("OFFENSE", ORANGE), ("DEFENSE", CYAN))

CARD_VARIANT = "coach-pick"
HIRE_VARIANT = "coach-hire"
CARDS = pygame.Rect(24, 132, 1224, 466)
HIRE_RECT = pygame.Rect(960, 628, 296, 56)
STAFF_RECT = pygame.Rect(28, 632, 900, 48)
RAISE = 3 * pixel.DOT  # the highlighted card sits this much higher

_INSET = 16  # around a card's portrait
_TEXT_INSET = 18
_NAME_GAP = 14  # portrait to name
_SENTENCE_GAP = 19  # name to sentence
_LINE = 22
_NAME_LINE = 28
_PICKED_FROM_BOTTOM = 14


def staff_card_rects(offense: int, defense: int) -> list[pygame.Rect]:
    """Each coach's card where it sits: the offense coaches, a wider gap, the defense ones."""
    count = offense + defense
    width = (CARDS.width - STAFF_CARD_GAP * count) // count  # count - 2 gaps, and one double
    return [
        pygame.Rect(CARDS.left + index * (width + STAFF_CARD_GAP) + (STAFF_CARD_GAP if index >= offense else 0),
                    CARDS.top, width, CARDS.height)
        for index in range(count)
    ]


def hit_rect(card: pygame.Rect) -> pygame.Rect:
    """A card's pointer area: where it sits, raised or not."""
    return card.union(card.move(0, -RAISE))


def portrait_rect(card: pygame.Rect) -> pygame.Rect:
    width = card.width - 2 * _INSET
    return pygame.Rect(card.left + _INSET, card.top + _INSET, width, min(248, width + 30))


def _text_width(card: pygame.Rect) -> int:
    return card.width - 2 * _TEXT_INSET


def name_layout(coaches: tuple[FootballCoachProfile, ...], width: int):
    """(font, each coach's name lines): one size for every offer, the largest that keeps
    all 16 names to two lines."""
    for size in (TEXT_30, TEXT_24, TEXT_16):
        font = plain_font(size)
        names = {coach: fit_wrapped(coach.name.upper(), width, (size,), 2)[1] for coach in HEAD_COACHES}
        if all(" ".join(lines) == coach.name.upper() and all(font.size(line)[0] <= width for line in lines)
               for coach, lines in names.items()):
            break
    return font, [names[coach] for coach in coaches]


class FootballCoachView:
    def __init__(
        self, theme: Theme, picks: StaffPicks, focus_index: int, hire: Callable[[str, str], None], *,
        title_flip: TitleFlip | None = None, card_motion: CardMotion | None = None,
    ) -> None:
        self.theme = theme
        self.picks = picks
        self.focus_index = focus_index
        self.hire = hire
        self.title_flip = title_flip
        self.card_motion = card_motion

    def draw_backdrop(self, surface: pygame.Surface) -> None:
        surface.blit(turf_field(surface.get_size()), (0, 0))
        area = surface.get_rect()
        blit_title(surface, plain_font(TEXT_40), ((TITLE, MATCH_FOCUS),), area, (24, 14), self.title_flip)
        blit_text(surface, plain_font(TEXT_20), SUBTITLE, MATCH_TEXT, area, topleft=(24, 62))

    def draw(self, surface: pygame.Surface, state: FootballGameControllerState) -> list[Button]:
        return self.draw_offer(surface, state.team_builder.coach_offer)

    def draw_offer(self, surface: pygame.Surface, offer: FootballCoachOffer) -> list[Button]:
        """The cards, YOUR STAFF, and HIRE STAFF for any number of coaches a side."""
        places = staff_card_rects(len(offer.offense), len(offer.defense))
        self.picks.card_rects = [hit_rect(place) for place in places]
        active = self.picks.active_index(self.focus_index)
        if self.card_motion is not None:
            self.card_motion.row(places, active)
        for side, (label, color) in enumerate(SIDES):
            first = places[side * len(offer.offense)]
            blit_text(surface, plain_font(TEXT_24), label, color, surface.get_rect(),
                      topleft=(first.left + 4, 98))
        name_font, names = name_layout(offer.coaches, _text_width(places[0]))
        most = max(len(lines) for lines in names)
        buttons = []
        for index, (coach, place, name) in enumerate(zip(offer.coaches, places, names)):
            side = int(index >= len(offer.offense))
            up = RAISE if index == active else 0
            if self.card_motion is not None:
                up -= self.card_motion.shift(index, index == active)
            self._draw_card(surface, place.move(0, -up), coach, name_font, name, most,
                            picked=self.picks.picked[side] == coach.coach_id, active=index == active)
            buttons.append(Button(
                coach.name.upper(), lambda side=side, coach=coach: self.picks.pick(side, coach.coach_id),
                hit_rect(place), variant=CARD_VARIANT,
            ))
        staff = " + ".join("?" if coach_id is None else coach_for_id(coach_id).name.upper()
                           for coach_id in self.picks.picked) if any(self.picks.picked) else NOBODY_LABEL
        blit_text(surface, plain_font(TEXT_24), STAFF_LABEL + staff, MATCH_TEXT, STAFF_RECT,
                  midleft=STAFF_RECT.midleft)
        buttons.append(Button(HIRE_LABEL, lambda: self.hire(*self.picks.picked), pygame.Rect(HIRE_RECT),
                              enabled=self.picks.complete, variant=HIRE_VARIANT))
        return buttons

    def _draw_card(self, surface: pygame.Surface, rect: pygame.Rect, coach: FootballCoachProfile,
                   name_font: pygame.font.Font, name: tuple[str, ...], name_rows: int, *,
                   picked: bool, active: bool) -> None:
        if not pixel.touches(surface, rect.inflate(24, 40)):
            return
        if active:
            pixel.rect(surface, MATCH_TEXT, rect.inflate(8, 8), border_radius=14)
        if picked:
            pixel.selected_panel(surface, rect, fill=PANEL)
        else:
            pixel.panel(surface, rect)
        well = portrait_rect(rect)
        pixel.portrait_box(surface, well)
        draw_coach_portrait(surface, well.inflate(-20, -16), coach.coach_id, self.theme.primary)
        left, y = rect.left + _TEXT_INSET, well.bottom + _NAME_GAP
        for row, line in enumerate(name):
            blit_text(surface, name_font, line, MATCH_FOCUS if picked else MATCH_TEXT, rect,
                      topleft=(left, y + row * _NAME_LINE))
        # Every line starts at the same height, under the tallest name.
        y += name_rows * _NAME_LINE + _SENTENCE_GAP
        room = rect.bottom - _PICKED_FROM_BOTTOM - 24 - y
        draw_effect(surface, fit_effect(head_coach_line(coach), _text_width(rect), room, (TEXT_20, TEXT_16),
                                        under=True, tag_font=narrow_font()), (left, y))
        if picked:
            blit_text(surface, plain_font(TEXT_20), PICKED_LABEL, MATCH_FOCUS, rect,
                      midbottom=(rect.centerx, rect.bottom - _PICKED_FROM_BOTTOM))

    def draw_button(self, surface: pygame.Surface, button: Button, *, hovered: bool, pressed: bool) -> None:
        """HIRE STAFF. A card is its own button, drawn with the row."""
        if button.variant == CARD_VARIANT:
            return
        if self.picks.keyboard and button.focused:
            pixel.focus_ring(surface, button.rect)
        face = pixel.button_face(surface, button.rect, button.job, enabled=button.enabled,
                                 lit=hovered, pressed=pressed and button.enabled)
        draw_button_label(surface, face, button.label,
                          BUTTON_TEXT if button.enabled else BUTTON_OFF_TEXT, TEXT_24)
