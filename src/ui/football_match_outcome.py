"""The box under the field: the latest play's name, detail, and perk badges, plus the
fourth-down, conversion, and Challenge calls. The result itself is on the field
(``football_match_plate.py``)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from itertools import product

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
from src.ui.football_match_badges import (
    BADGE_SIZES, Badge, BadgeTurns, badge_width, draw_badges, pages_width,
)
from src.ui.football_match_events import Outcome, OutcomeEmphasis, whole_yards
from src.ui.football_match_lines import PlayLineKind
from src.ui.football_match_playback import EVENT_DURATION_MS
from src.ui.football_ui_kit import (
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
    MATCH_TEXT,
    OUTCOME_OTHER,
    OUTCOME_PASS,
    OUTCOME_RUN,
    TEXT_10,
    TEXT_16,
    TEXT_20,
    TEXT_28,
    BADGE_GAP,
)
from src.ui.pixel_font import NARROW_HEIGHT
from src.ui.widgets import Button

STRIP_HEIGHT = 68

OUTCOME_COLORS = {
    PlayLineKind.RUN: OUTCOME_RUN,
    PlayLineKind.PASS: OUTCOME_PASS,
    PlayLineKind.OTHER: OUTCOME_OTHER,
}

NAME_SIZES = (TEXT_28, TEXT_20, NARROW_HEIGHT)  # the mockup's 3x name, then 2x, then narrow
DETAIL_SIZES = (TEXT_16, NARROW_HEIGHT)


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


HEADLINE_MIDDLE = 22  # the name row's middle, from the strip's top
OPENING_NAME, OPENING_DETAIL = "OPENING DRIVE", "Waiting for the first snap"


def box_lines(told: Outcome | None) -> tuple[str, tuple[tuple[str, str], ...]]:
    """The box's (name, detail choices): the whole detail first, then ever shorter ones for
    when the room runs out. Each detail is (text, the WHY reason after it)."""
    if told is None:
        return OPENING_NAME, ((OPENING_DETAIL, ""),)
    if not told.play:  # a defense call, a bonus card, the coin toss: no play, so no plate
        details = [(told.detail, told.why)]
        if told.tail and told.detail.endswith(" · " + told.tail):
            details.append((told.detail.removesuffix(" · " + told.tail), told.why))
        return told.headline, (*details, ("", told.why), ("", ""))
    tail = tuple(part for part in told.tail.split(" · ") if part)

    def text(team: bool, tail_parts: tuple[str, ...]) -> str:
        names = (told.team,) if team and told.team else ()
        lead = (*names, *told.notes) if told.team_first else (*told.notes, *names)
        return " · ".join((*lead, *tail_parts))

    # The team goes first (the scoreboard, the arrow, and the name's color still tell),
    # then why the clock stopped, the reason, and the period's end (a banner says it).
    choices = [(text(True, tail), told.why), (text(False, tail), told.why)]
    choices += [(text(False, tail[1:]), told.why)] if len(tail) > 1 else []
    choices += [(text(False, tail[-1:]), ""), (text(False, ()), ""), ("", "")]
    return told.play, tuple(dict.fromkeys(choices))


def _joined(detail: tuple[str, str]) -> str:
    return " · ".join(part for part in detail if part)


@dataclass(frozen=True)
class _Layout:
    """Everything whole: which sizes, which detail, how many badges at a time, and where
    the prompt and buttons stand."""

    name_size: int
    detail: int  # an index into the detail choices
    detail_size: int
    badges: int  # shown at a time
    badge_size: int
    badge_left: int  # from the name's left edge
    buttons: str  # "side", or "top": short, on the name's row
    narrow_buttons: bool
    place: str | None  # the prompt's: "column", "top", or None
    label_width: int


@lru_cache(maxsize=512)
def _layout(
    room: int, name: str, details: tuple[tuple[str, str], ...],
    badges: tuple[tuple[str, str], ...], label: str, sub_lines: tuple[str, ...],
    button_labels: tuple[str, ...],
) -> _Layout:
    """The nicest layout that keeps every part whole. When room is short the detail gives
    way before the play's name, a badge, the prompt, or a button does."""
    names = [(size, plain_font(size).size(name)[0], cost)
             for size, cost in zip(NAME_SIZES, (0, 6, 12))]
    rows = [(index, size, plain_font(size).size(_joined(detail))[0], loss + cost)
            for (index, detail), loss in zip(enumerate(details), (0, 9, 20, 30, 40, 60))
            for size, cost in zip(DETAIL_SIZES, (0, 2))]
    shows = [(0, BADGE_SIZES[0], 0, 0)]
    if badges:
        shows = []
        for size, cost in zip(BADGE_SIZES, (0, 3)):
            widths = tuple(badge_width(*badge, size) for badge in badges)
            for each in ((2, 1) if len(badges) > 1 else (1,)):
                shows.append((each, size, pages_width(widths, each),
                              cost + (8 if each == 1 and len(badges) > 1 else 0)))
    labels = [(None, 0, 0)]
    if label:
        big = max([match_font(TEXT_16).size(label)[0],
                   *(plain_font(TEXT_16).size(line)[0] for line in sub_lines)])
        narrow = max([match_font(NARROW_HEIGHT).size(label)[0],
                      *(plain_font(NARROW_HEIGHT).size(line)[0] for line in sub_lines)])
        labels = [(place, width, cost + extra)
                  for place, extra in ((("column", 0),) if sub_lines else (("column", 0), ("top", 1)))
                  for width, cost in ((big, 0), (narrow, 2))]
    rights = [("side", False, 0)]
    if button_labels:
        rights = [("side", False, 0), ("side", True, 3), ("top", False, 4), ("top", True, 7)]

    choices = sorted(product(names, rows, shows, labels, rights),
                     key=lambda choice: sum(part[-1] for part in choice))
    best = None
    for choice in choices:
        (name_size, name_need, _c), (detail, detail_size, detail_need, _d), \
            (each, badge_size, badge_need, _e), (place, label_width, _f), (buttons, narrow_buttons, _g) = choice
        taken = sum(_button_width(text, narrow_buttons) for text in button_labels)
        taken += 10 * (len(button_labels) - 1) + 14 if button_labels else 0
        label_room = label_width + 18 if place else 0
        top = room - taken - label_room
        # The detail row runs on under short buttons, unless the full-height prompt
        # column stands left of them.
        bottom = room - (taken if buttons == "side" or place == "column" else 0) \
            - (label_room if place == "column" else 0)
        # A badge is as tall as both rows, so it needs the room of the shorter one.
        badge_left = max(name_need, detail_need) + BADGE_GAP
        best = _Layout(name_size, detail, detail_size, each, badge_size, badge_left, buttons,
                       narrow_buttons, place, label_width)
        if (badge_left + badge_need <= min(top, bottom)) if badges else (
                name_need <= top and detail_need <= bottom):
            return best
    assert best is not None
    return best  # the smallest of everything


@dataclass(frozen=True)
class StripView:
    """What the strip drew: a rect per decision button, the badges on show with theirs,
    and in how many turns they come."""

    buttons: list[pygame.Rect]
    badges: list[tuple[Badge, pygame.Rect]]
    turns: int = 1


def draw_outcome_strip(
    surface: pygame.Surface,
    rect: pygame.Rect,
    outcome: Outcome | None,
    *,
    prompt: str,
    actions: list[StripAction],
    playback_label: str | None,
    elapsed_ms: int,
    badges: tuple[Badge, ...] = (),
    badge_turns: BadgeTurns | None = None,
    paused: bool = False,
    sub_lines: tuple[str, ...] = (),
    reserve_right: int = 0,
    tip: pygame.Rect | None = None,
) -> StripView:
    """Draw the strip.

    ``badges`` are the perks to show and ``badge_turns`` their own time (from
    ``elapsed_ms`` by default). ``paused`` lights the replay label. ``sub_lines`` stack
    under the prompt (smaller, right-aligned). ``reserve_right`` keeps that many pixels
    free at the right end (the KICK button). ``tip`` is the room an open one-time tip may
    take, from its left edge: it takes the place of the name, detail, and badges, and its
    width is set here so it ends before the prompt and buttons.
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

    right = rect.right - 10
    if reserve_right:
        right -= reserve_right + 14
    left = bar.right + 14
    label = playback_label or prompt
    label_color = MATCH_FOCUS if (prompt and not playback_label) or paused else MATCH_MUTED
    name, details = box_lines(outcome)
    layout = _layout(max(60, right - left), name, details,
                     tuple((badge.name, badge.effect) for badge in badges), label, sub_lines,
                     tuple(action.label for action in actions))

    # Right side: decision buttons, then the prompt or replay label.
    button_rects: list[pygame.Rect] = []
    if actions:
        widths = [_button_width(action.label, layout.narrow_buttons) for action in actions]
        x = right - sum(widths) - 10 * (len(actions) - 1)
        right = x - 14
        for button_width in widths:
            top, height = (rect.top + 10, rect.height - 20) if layout.buttons == "side" else (
                rect.top + 8, SHORT_BUTTON_HEIGHT)
            button_rects.append(pygame.Rect(x, top, button_width, height))
            x += button_width + 10
    if tip is not None:
        tip.width = _draw_beside_tip(surface, rect, label, label_color, sub_lines, tip.left, right) - tip.left
        return StripView(button_rects, [])
    if layout.place == "column":
        right = _draw_column(surface, rect, label, label_color, sub_lines, right,
                             layout.label_width, bool(playback_label)) - 18
    elif layout.place == "top":
        font = fitting_font(label, layout.label_width, TEXT_16, icons=True)
        right = blit_text(surface, font, label, label_color, rect,
                          midright=(right, rect.top + HEADLINE_MIDDLE)).left - 18

    blit_text(surface, plain_font(layout.name_size), name, color, rect,
              midleft=(left, rect.top + HEADLINE_MIDDLE))
    detail, why = details[layout.detail]
    font, x, y = plain_font(layout.detail_size), left + 1, rect.bottom - 25
    if detail:
        x = blit_text(surface, font, detail, MATCH_MUTED, rect, topleft=(x, y)).right
    if why:
        if detail:
            x = blit_text(surface, font, " · ", MATCH_MUTED, rect, topleft=(x, y)).right
        blit_text(surface, font, why, MATCH_TEXT, rect, topleft=(x, y))
    if not badges:
        return StripView(button_rects, [])
    if badge_turns is None:
        badge_turns = BadgeTurns()
        badge_turns.update("badges", elapsed_ms, 0)
    shown = draw_badges(surface, rect, left + layout.badge_left, right, badges, layout.badges,
                        layout.badge_size, badge_turns)
    return StripView(button_rects, shown, -(-len(badges) // layout.badges))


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


def _button_width(label: str, narrow: bool) -> int:
    """A strip button's width for its label in the big font, or the narrow one (the
    room keeps the shortcut number clear of the label)."""
    if narrow:
        return max(96, match_font(NARROW_HEIGHT).size(label)[0] + 30)
    return max(118, match_font(TEXT_16).size(label)[0] + 36)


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

