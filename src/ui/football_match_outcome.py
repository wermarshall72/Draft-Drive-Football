"""Outcome strip: the latest result plus fourth-down, conversion, and Challenge calls."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

import pygame

from collections import Counter

from src.engine.football_enums import (
    FootballCardFamily,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballTeamSide,
)
from src.engine.football_run_state import FootballGameControllerState, FootballHumanDecision
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_bonus_cards import bonus_card_required
from src.engine.football_kicking import field_goal_distance_for_position
from src.ui import pixel
from src.ui.football_match_events import Outcome, OutcomeEmphasis, whole_yards
from src.ui.football_match_lines import PlayLineKind
from src.ui.football_match_playback import EVENT_DURATION_MS
from src.ui.football_ui_kit import (
    fitted,
    blit_text,
    fitting_font,
    match_font,
    mix,
    plain_font,
    draw_kit_button,
)
from src.ui.style import (
    MATCH_DANGER,
    MATCH_FOCUS,
    MATCH_GOLD,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_TEXT,
    OUTCOME_OTHER,
    OUTCOME_PASS,
    OUTCOME_RUN,
    STROKE_2,
    TEXT_10,
    TEXT_12,
    TEXT_14,
    TEXT_16,
    TEXT_20,
    TEXT_26,
    TEXT_28,
    TEXT_40,
)
from src.ui.pixel_font import NARROW_HEIGHT
from src.ui.text import fit_text
from src.ui.widgets import Button

STRIP_HEIGHT = 68

OUTCOME_COLORS = {
    PlayLineKind.RUN: OUTCOME_RUN,
    PlayLineKind.PASS: OUTCOME_PASS,
    PlayLineKind.OTHER: OUTCOME_OTHER,
}

HEADLINE_SIZES = (TEXT_40, TEXT_28, TEXT_20)  # the mockup's 4x headline, then 3x and 2x


@dataclass(frozen=True)
class StripAction:
    label: str
    callback: Callable[[], None]
    variant: str = "strip"  # "strip", "strip-primary", "strip-back", ...
    enabled: bool = True


@dataclass(frozen=True)
class StripCallbacks:
    fourth_down: Callable[[FootballFourthDownAction], None]
    conversion: Callable[[FootballConversionAction, str | None], None]
    challenge: Callable[[bool], None]
    challenge_touchdown: Callable[[], None]


def decision_actions(
    state: FootballGameControllerState, callbacks: StripCallbacks
) -> tuple[str, list[StripAction]]:
    """The prompt and buttons for decisions that are not card plays."""
    match = state.match
    decision = state.human_decision
    if match is None:
        return "", []
    if decision is FootballHumanDecision.FOURTH_DOWN:
        distance = field_goal_distance_for_position(match.offense_field_position)
        return "4TH DOWN · MAKE THE CALL", [
            StripAction(
                "GO FOR IT",
                lambda: callbacks.fourth_down(FootballFourthDownAction.GO_FOR_IT),
                "strip-primary",
            ),
            StripAction("PUNT", lambda: callbacks.fourth_down(FootballFourthDownAction.PUNT)),
            StripAction(
                f"FIELD GOAL · {whole_yards(distance)} YDS",
                lambda: callbacks.fourth_down(FootballFourthDownAction.FIELD_GOAL),
            ),
        ]
    if decision is FootballHumanDecision.CONVERSION:
        actions = [
            StripAction(
                "EXTRA POINT",
                lambda: callbacks.conversion(FootballConversionAction.EXTRA_POINT, None),
                "strip-primary",
            )
        ]
        deck = match.team_a_offense_deck
        has_play = deck is not None and any(
            card.card_id in OFFENSIVE_PLAY_CATALOG for card in deck.hand
        )
        prompt = "KICK FOR 1, OR PLAY A CARD TO GO FOR 2"
        if not has_play:
            prompt = "TOUCHDOWN · CHOOSE THE CONVERSION"
            actions.append(
                StripAction(
                    "2-PT · BASIC RUN",
                    lambda: callbacks.conversion(FootballConversionAction.TWO_POINT, None),
                )
            )
        if state.challenge_available:
            actions.append(
                StripAction("CHALLENGE TD", callbacks.challenge_touchdown, "strip-challenge")
            )
        return prompt, actions
    if decision is FootballHumanDecision.CHALLENGE:
        return "CHALLENGE THE LAST PLAY?", [
            StripAction("CHALLENGE", lambda: callbacks.challenge(True), "strip-challenge"),
            StripAction("DECLINE", lambda: callbacks.challenge(False), "strip-back"),
        ]
    return "", []


def status_prompt(state: FootballGameControllerState) -> str:
    decision = state.human_decision
    if decision is FootballHumanDecision.OFFENSIVE_PLAY:
        match = state.match
        if match is not None and bonus_card_required(match, FootballTeamSide.TEAM_A):
            return BONUS_REQUIRED_PROMPT
        return "YOUR BALL · PLAY AN OFFENSE CARD"
    if decision is FootballHumanDecision.DEFENSIVE_SCHEME:
        return DEFENSE_PROMPT
    if decision is FootballHumanDecision.COIN_TOSS:
        return "COIN TOSS · CALL IT"
    if decision is FootballHumanDecision.TOSS_CHOICE:
        return "YOU WON THE TOSS · MAKE YOUR CHOICE"
    return ""


DEFENSE_PROMPT = "PICK ONE DEFENSE FOR THIS DRIVE"
# No play card in hand, but a bonus card that can be played (plan step 13).
BONUS_REQUIRED_PROMPT = "PLAY A BONUS CARD TO DRAW A PLAY"
# Beside an open one-time tip, when the whole prompt has no room.
SHORT_PROMPTS = {
    "4TH DOWN · MAKE THE CALL": "MAKE THE CALL",
    "KICK FOR 1, OR PLAY A CARD TO GO FOR 2": "PLAY A CARD FOR 2",
    "TOUCHDOWN · CHOOSE THE CONVERSION": "CHOOSE ONE",
    "YOUR BALL · PLAY AN OFFENSE CARD": "PLAY AN OFFENSE CARD",
    DEFENSE_PROMPT: "PICK ONE DEFENSE",
    BONUS_REQUIRED_PROMPT: "PLAY A BONUS CARD",
}
TIP_MIN_WIDTH = 420  # an open tip's text is comfortable from here
DEFENSE_SUBLINE = "It stays until they score, punt, or turn it over"


def scouting_line(match) -> str | None:
    """'SCOUTING · HOUNDS LEAN DEEP PASS' from the rival's whole owned offensive deck.

    Counts every owned play copy (never the current hand alone): the family with the
    most copies, or the two tied for most. Three or more tied show no lean; an empty
    deck shows nothing.
    """
    deck = match.team_b_offense_deck if match is not None else None
    if deck is None:
        return None
    counts = Counter(
        OFFENSIVE_PLAY_CATALOG[card.card_id].family
        for card in deck.owned if card.card_id in OFFENSIVE_PLAY_CATALOG
    )
    if not counts:
        return None
    rival = match.team_b.team_name.strip().upper()
    most = max(counts.values())
    leaders = [family for family in FootballCardFamily if counts.get(family) == most]
    if len(leaders) > 2:
        return f"SCOUTING · {rival} SHOW NO CLEAR LEAN"
    lean = " OR ".join(family.label.upper() for family in leaders)
    return f"SCOUTING · {rival} LEAN {lean}"


def prompt_lines(state: FootballGameControllerState) -> tuple[str, ...]:
    """Lines stacked under the strip prompt: the defense call's sub-line and scouting."""
    if state.human_decision is not FootballHumanDecision.DEFENSIVE_SCHEME:
        return ()
    scouting = scouting_line(state.match)
    return (DEFENSE_SUBLINE,) + ((scouting,) if scouting else ())


CALLOUT_CYCLE_MS = 1400
HEADLINE_MIDDLE = 22  # the headline row's middle, from the strip's top


def callout_text(callouts: tuple[str, ...], elapsed_ms: int) -> str | None:
    """The callout shown now: several perks on one play take turns, numbered."""
    if not callouts:
        return None
    index = (max(0, elapsed_ms) // CALLOUT_CYCLE_MS) % len(callouts)
    text = callouts[index]
    return f"{text}  {index + 1}/{len(callouts)}" if len(callouts) > 1 else text


def draw_outcome_strip(
    surface: pygame.Surface,
    rect: pygame.Rect,
    outcome: Outcome | None,
    *,
    prompt: str,
    actions: list[StripAction],
    playback_label: str | None,
    elapsed_ms: int,
    sub_lines: tuple[str, ...] = (),
    reserve_right: int = 0,
    tip: pygame.Rect | None = None,
) -> list[pygame.Rect]:
    """Draw the strip and return one rect per entry in ``actions``.

    ``sub_lines`` stack under the prompt (smaller, right-aligned); the second one is
    skipped when it would not fit. ``reserve_right`` keeps that many pixels free at
    the right end (the KICK button) left of nothing else. ``tip`` is the room an open
    one-time tip may take, from its left edge: it takes the place of the headline and
    detail, and its width is set here so it ends before the prompt and buttons.
    """
    emphasis = outcome.emphasis if outcome is not None else OutcomeEmphasis.NORMAL
    color = OUTCOME_COLORS[outcome.kind] if outcome is not None else OUTCOME_OTHER
    edge = {
        OutcomeEmphasis.NORMAL: None,
        OutcomeEmphasis.SCORE: MATCH_GOLD,
        OutcomeEmphasis.TURNOVER: MATCH_DANGER,
    }[emphasis]
    fill = MATCH_PANEL
    if emphasis is not OutcomeEmphasis.NORMAL and elapsed_ms < EVENT_DURATION_MS:
        pulse = max(0.0, 1 - elapsed_ms / EVENT_DURATION_MS)
        fill = mix(MATCH_PANEL, edge, 0.28 * pulse)
    pixel.panel(surface, rect, fill=fill, border=edge)
    bar = pygame.Rect(rect.left + 12, rect.top + 12, 6, rect.height - 24)
    pixel.rect(surface, color, bar)

    # Right side: decision buttons, then the prompt or replay label.
    button_rects: list[pygame.Rect] = []
    right = rect.right - 10
    if reserve_right:
        right -= reserve_right + 14
    left = bar.right + 14
    room = max(60, right - left)  # between the color bar and the KICK button
    label = playback_label or prompt
    label_color = MATCH_FOCUS if prompt and not playback_label else MATCH_MUTED
    detail_text = ""
    if outcome is not None:
        detail_text = outcome.detail + (f" · {outcome.why}" if outcome.why else "")
    else:
        detail_text = "Waiting for the first snap"
    detail_need = plain_font(TEXT_14).size(detail_text)[0]  # the narrow font
    callout = callout_text(outcome.callouts, elapsed_ms) if outcome is not None else None
    callout_font = plain_font(TEXT_12)
    pill_need = callout_font.size(callout)[0] + 18 if callout is not None else 0

    # Choose a layout where everything is whole: the prompt or replay label as a
    # column at the right (with its sub-lines), or, when it is one line, at the right
    # of the headline row so the detail runs under it; its big font before the narrow
    # one; and the callout pill beside the detail, else beside the headline.
    headline_text = outcome.headline if outcome is not None else "OPENING DRIVE"
    label_layouts = []  # (label placement, label width, pill on the headline row)
    if label:
        big_need = max([match_font(TEXT_16).size(label)[0],
                        *(plain_font(TEXT_16).size(line)[0] for line in sub_lines)])
        narrow_need = max([match_font(NARROW_HEIGHT).size(label)[0],
                           *(plain_font(NARROW_HEIGHT).size(line)[0] for line in sub_lines)])
        places = ("column",) if sub_lines else ("column", "top")
        for place in places:
            for width in (big_need, narrow_need):
                label_layouts += [(place, width, False), (place, width, True)]
    else:
        label_layouts = [(None, 0, False), (None, 0, True)]
    # Buttons: full height at the right in the big font, then the narrow one; when
    # even that leaves too little room, short buttons on the headline row, so the
    # detail runs on under them.
    button_layouts = [("side", None)]
    if actions:
        button_layouts = [("side", False), ("side", True), ("top", False), ("top", True)]
    layouts = [(buttons, narrow_buttons, *layout)
               for buttons, narrow_buttons in button_layouts for layout in label_layouts]

    def buttons_width(narrow_buttons: bool | None) -> int:
        if not actions:
            return 0
        return sum(_action_width(action, bool(narrow_buttons)) for action in actions) \
            + 10 * (len(actions) - 1) + 14

    def fits(buttons: str, narrow_buttons: bool | None, place: str | None, width: int,
             pill_on_top: bool, headline_need: int) -> bool:
        taken = buttons_width(narrow_buttons)
        top = room - taken - (width + 18 if place else 0)
        # The detail row runs on under short buttons, unless the full-height prompt
        # column stands left of them.
        bottom = room - (taken if buttons == "side" or place == "column" else 0) \
            - (width + 18 if place == "column" else 0)
        top_need = headline_need + (pill_need + 12 if pill_need and pill_on_top else 0)
        bottom_need = detail_need + (pill_need + 12 if pill_need and not pill_on_top else 0)
        return top_need <= top and bottom_need <= bottom

    # The headline in its smallest pixel size first; the narrow font only when
    # nothing else lets every part stay whole.
    needs = [plain_font(size).size(headline_text)[0] for size in (HEADLINE_SIZES[-1], NARROW_HEIGHT)]
    if outcome is not None and outcome.team and not any(
        fits(*layout, need) for need in needs for layout in layouts
    ):
        # A special card's tag beside a very long team name: the team gives way (the
        # scoreboard and the line's color still say whose play it was).
        outcome = replace(outcome, detail=outcome.detail.replace(f" · {outcome.team}", "", 1))
        detail_text = outcome.detail + (f" · {outcome.why}" if outcome.why else "")
        detail_need = plain_font(TEXT_14).size(detail_text)[0]
    buttons, narrow_buttons, place, width, pill_on_top = next(
        (layout for need in needs for layout in layouts if fits(*layout, need)), layouts[-1])
    top_right = detail_right = right
    if actions:
        widths = [_action_width(action, bool(narrow_buttons)) for action in actions]
        total = sum(widths) + 10 * (len(actions) - 1)
        x = right - total
        for action, button_width in zip(actions, widths):
            if buttons == "side":
                button_rects.append(pygame.Rect(x, rect.top + 10, button_width, rect.height - 20))
            else:
                button_rects.append(pygame.Rect(x, rect.top + 8, button_width, SHORT_BUTTON_HEIGHT))
            x += button_width + 10
        right = top_right = right - total - 14
        if buttons == "side" or place == "column":
            detail_right = right
    if tip is not None:
        tip.width = _draw_beside_tip(surface, rect, label, label_color, sub_lines, tip.left, right) - tip.left
        return button_rects
    if place == "column":
        top_right = detail_right = _draw_column(surface, rect, label, label_color, sub_lines, right,
                                                width, bool(playback_label)) - 18
    elif place == "top":
        font = fitting_font(label, width, TEXT_16, icons=True)
        drawn = blit_text(surface, font, label, label_color, rect,
                          midright=(right, rect.top + HEADLINE_MIDDLE))
        top_right = drawn.left - 18

    headline_width = max(60, top_right - left)
    detail_width = max(60, detail_right - left)
    headline_box = pygame.Rect(left, rect.top, max(headline_width, detail_width), rect.height)
    if outcome is None:
        title_font = plain_font(TEXT_26)
        blit_text(surface, *fitted(title_font, "OPENING DRIVE", headline_width),
                  OUTCOME_OTHER, headline_box, topleft=(left, rect.top + 9))
        detail_font = plain_font(TEXT_14, False)
        blit_text(surface, *fitted(detail_font, detail_text, detail_width),
                  MATCH_MUTED, headline_box, topleft=(left + 1, rect.bottom - 25))
        return button_rects

    # The callout pill: at the right of the detail row when both fit there whole,
    # else at the right of the headline row.
    if callout is not None:
        pill = pygame.Rect(0, 0, pill_need, 20)
        if not pill_on_top:
            pill.bottomright = (left + detail_width, rect.bottom - 6)
            detail_width -= pill_need + 12
        else:
            pill.midright = (left + headline_width, rect.top + HEADLINE_MIDDLE)
            headline_width = max(60, headline_width - pill_need - 12)
        pixel.rect(surface, mix(MATCH_PANEL_DEEP, MATCH_GOLD, 0.18), pill)
        pixel.rect(surface, MATCH_GOLD, pill, STROKE_2)
        blit_text(surface, *fitted(callout_font, callout, pill.width - 14), MATCH_GOLD,
                  pill, center=pill.center)

    headline_font = plain_font(NARROW_HEIGHT)
    for size in HEADLINE_SIZES:
        candidate = plain_font(size)
        if candidate.size(outcome.headline)[0] <= headline_width:
            headline_font = candidate
            break
    headline = fit_text(outcome.headline, headline_font, headline_width)
    blit_text(surface, headline_font, headline, color, headline_box,
              midleft=(left, rect.top + HEADLINE_MIDDLE))
    # The big pixel font when the whole row fits in it, else the narrow one.
    fits_big = plain_font(TEXT_16).size(detail_text)[0] <= detail_width
    detail_font = plain_font(TEXT_16 if fits_big else TEXT_14)
    _draw_detail(surface, outcome, detail_font, headline_box, left + 1, rect.bottom - 25, detail_width)
    return button_rects


def _draw_beside_tip(
    surface: pygame.Surface, rect: pygame.Rect, prompt: str, color: pygame.Color,
    sub_lines: tuple[str, ...], left: int, right: int,
) -> int:
    """The prompt right of an open tip, whole or not at all: the full prompt with as many
    sub-lines as fit, then its short version, each in the big font before the narrow
    one. Returns where the tip ends."""
    room = right - left - TIP_MIN_WIDTH - 18
    short = SHORT_PROMPTS.get(prompt)
    choices = [(prompt, sub_lines[:count]) for count in range(len(sub_lines), -1, -1)]
    choices += [(short, ())] if short else []
    for text, lines in choices if prompt else ():
        for size in (TEXT_16, NARROW_HEIGHT):
            width = max([match_font(size).size(text)[0], *(plain_font(size).size(line)[0] for line in lines)])
            if width <= room:
                return _draw_column(surface, rect, text, color, lines, right, width, False) - 18
    return right


def _draw_column(
    surface: pygame.Surface, rect: pygame.Rect, label: str, color: pygame.Color,
    sub_lines: tuple[str, ...], right: int, width: int, replaying: bool,
) -> int:
    """The prompt (or replay label) and its sub-lines, right-aligned at ``right`` in a
    column ``width`` wide, centred on the strip; returns the column's left edge."""
    font = fitting_font(label, width, TEXT_16, icons=True)
    box = pygame.Rect(right - width, rect.top, width, rect.height)
    extra = [] if replaying else _sub_lines(sub_lines, width, rect.height - 8 - font.get_height())
    height = font.get_height() + sum(line_font.get_height() for _line, line_font, _c in extra)
    y = rect.centery - height // 2
    drawn = blit_text(surface, font, label, color, box, topright=(right, y))
    left_edge = drawn.left
    y = drawn.bottom
    for line, line_font, line_color in extra:
        line_rect = blit_text(surface, line_font, line, line_color, box, topright=(right, y))
        left_edge = min(left_edge, line_rect.left)
        y = line_rect.bottom
    return left_edge


def _fit_detail(outcome: Outcome, font: pygame.font.Font, width: int) -> str:
    """The detail shortened to ``width``: the start gives way before its tail (the
    clock reason and the period end), which stays readable when it fits alone."""
    detail, tail = outcome.detail, outcome.tail
    if not tail or font.size(detail)[0] <= width or not detail.endswith(tail):
        return fit_text(detail, font, width)
    end = " · " + tail
    room = width - font.size(end)[0]
    head = detail[: -len(end)]
    if room < font.size("...")[0] + 20:
        return fit_text(tail, font, width)
    return fit_text(head, font, room) + end


def _draw_detail(
    surface: pygame.Surface,
    outcome: Outcome,
    font: pygame.font.Font,
    box: pygame.Rect,
    x: int,
    y: int,
    width: int,
) -> None:
    """The detail row, with the WHY reason after it in brighter text.

    The detail gives way first: when both don't fit, it shrinks (to no less than
    about 60px) and then disappears, so the reason stays readable.
    """
    why = outcome.why
    if not why:
        blit_text(surface, font, _fit_detail(outcome, font, width), MATCH_MUTED, box, topleft=(x, y))
        return
    separator = " · "
    why_width = font.size(why)[0]
    room = width - why_width - font.size(separator)[0]
    if outcome.detail and room >= min(60, font.size(outcome.detail)[0]):
        drawn = blit_text(surface, font, _fit_detail(outcome, font, room), MATCH_MUTED, box,
                          topleft=(x, y))
        drawn = blit_text(surface, font, separator, MATCH_MUTED, box, topleft=(drawn.right, y))
        blit_text(surface, font, why, MATCH_TEXT, box, topleft=(drawn.right, y))
    else:
        blit_text(surface, *fitted(font, why, width), MATCH_TEXT, box, topleft=(x, y))


def _sub_lines(lines: tuple[str, ...], width: int, room: int) -> list[tuple[str, pygame.font.Font, pygame.Color]]:
    """(text, font, color) for the prompt's sub-lines that fit ``width`` and ``room``."""
    fitted: list[tuple[str, pygame.font.Font, pygame.Color]] = []
    for index, line in enumerate(lines):
        font = fitting_font(line, width, TEXT_16)
        if font.size(line)[0] > width or font.get_height() > room:
            continue  # skip rather than truncate (scouting is optional)
        fitted.append((line, font, MATCH_MUTED if index == 0 else MATCH_TEXT))
        room -= font.get_height()
    return fitted


SHORT_BUTTON_HEIGHT = 30  # strip buttons moved up to the headline row


def _action_width(action: StripAction, narrow: bool = False) -> int:
    """A strip button's width for its label in the big font, or the narrow one (the
    room keeps the shortcut number clear of the label)."""
    if narrow:
        return max(96, match_font(NARROW_HEIGHT).size(action.label)[0] + 30)
    return max(118, match_font(TEXT_16).size(action.label)[0] + 36)


def draw_strip_button(
    surface: pygame.Surface,
    button: Button,
    *,
    shortcut: int | None,
    focused: bool,
    hovered: bool,
    pressed: bool,
) -> None:
    rect = button.rect
    draw_kit_button(surface, button, focused=focused, hovered=hovered, pressed=pressed)
    if shortcut is not None and button.enabled:
        blit_text(surface, match_font(TEXT_10), str(shortcut), MATCH_TEXT, rect,
                  topright=(rect.right - 4, rect.top + 1))

