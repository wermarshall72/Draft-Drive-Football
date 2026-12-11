"""The KICK menu: punt or kick a field goal on downs 1-3, after a YES/NO check.

The strip shows a small KICK button while the human chooses an offensive play
on downs 1-3. It opens a dropdown (PUNT, KICK FG with the live distance and
make chance); picking one opens a confirmation popup whose YES kicks through
the controller. Fourth down keeps its own one-click PUNT / FIELD GOAL buttons.
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from src.ui.style import (
    KICK_MENU_PAD,
    KICK_MENU_SHADOW,
    RADIUS_8,
    RADIUS_12,
    STROKE_2,
    TEXT_15,
    MATCH_FOCUS,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
)
from src.engine.football import FootballMatchState
from src.engine.football_enums import FootballFourthDownAction, FootballTeamSide
from src.engine.football_run_state import FootballGameControllerState, FootballHumanDecision
from src.engine.football_kicking import (
    field_goal_distance_for_position,
    field_goal_success_probability_for_team,
)
from src.ui.football_match_events import whole_yards
from src.ui.football_ui_kit import (
    blit_text,
    draw_kit_button,
    draw_popup_button,
    draw_popup_panel,
    draw_veil,
    match_font,
)
from src.ui.text import fit_text
from src.ui.widgets import Button

# PopupState kinds for the dropdown and the confirmation.
KICK_MENU = "kick"
KICK_CONFIRM = "kick-confirm"
KICK_POPUPS = (KICK_MENU, KICK_CONFIRM)

KICK_LABEL = "KICK"
KICK_VARIANT = "match-kick"
KICK_OPTION_VARIANT = "kick-option"
PUNT_OPTION = "PUNT"
YES_LABEL = "YES"
NO_LABEL = "NO"
PUNT_DETAIL = "Ends your drive"

KICK_BUTTON_SIZE = (96, 40)
MENU_WIDTH = 300
OPTION_HEIGHT = 40
CONFIRM_SIZE = (580, 164)


def kick_ready(state: FootballGameControllerState) -> bool:
    """True while the human picks an offensive play on downs 1-3."""
    match = state.match
    return (
        match is not None
        and state.human_decision is FootballHumanDecision.OFFENSIVE_PLAY
        and 1 <= match.down <= 3
        and match.game_clock_seconds > 0
    )


def field_goal_odds(match: FootballMatchState) -> tuple[int, int]:
    """(distance in yards, make chance in whole percent) for the human's kick now,
    with every bonus and the rival's Range Denial included."""
    distance = field_goal_distance_for_position(match.offense_field_position)
    chance = field_goal_success_probability_for_team(match, FootballTeamSide.TEAM_A, distance)
    return whole_yards(distance), round(chance * 100)


def field_goal_option(match: FootballMatchState) -> str:
    distance, chance = field_goal_odds(match)
    return f"KICK FG · {distance} YDS · {chance}%"


def confirm_question(action: FootballFourthDownAction) -> str:
    if action is FootballFourthDownAction.FIELD_GOAL:
        return "Are you sure you want to Kick FG?"
    return "Are you sure you want to Punt?"


def confirm_detail(action: FootballFourthDownAction, match: FootballMatchState) -> str:
    if action is FootballFourthDownAction.FIELD_GOAL:
        distance, chance = field_goal_odds(match)
        return f"{distance}-yard field goal · {chance}% to make · ends your drive"
    return PUNT_DETAIL


def kick_button_rect(strip: pygame.Rect) -> pygame.Rect:
    width, height = KICK_BUTTON_SIZE
    return pygame.Rect(strip.right - 10 - width, strip.centery - height // 2, width, height)


def menu_rect(anchor: pygame.Rect) -> pygame.Rect:
    height = KICK_MENU_PAD * 2 + OPTION_HEIGHT * 2 + 6
    rect = pygame.Rect(0, 0, MENU_WIDTH, height)
    rect.topright = (anchor.right, anchor.bottom + 6)
    return rect


def confirm_rect(surface_size: tuple[int, int]) -> pygame.Rect:
    rect = pygame.Rect((0, 0), CONFIRM_SIZE)
    rect.center = (surface_size[0] // 2, surface_size[1] // 2)
    return rect


def draw_kick_button(
    surface: pygame.Surface, button: Button, *, focused: bool, hovered: bool, pressed: bool,
    open_: bool = False,
) -> None:
    """A small kit button: 'KICK' with a drawn down-pointing caret."""
    label = Button("", button.action, button.rect, enabled=button.enabled,
                   variant="kit-toggle-on" if open_ else "kit")
    draw_kit_button(surface, label, focused=focused, hovered=hovered, pressed=pressed)
    rect = button.rect.move(0, 2) if pressed else button.rect
    font = match_font(TEXT_15)
    text = font.size(button.label)[0]
    caret = 10
    left = rect.centerx - (text + 8 + caret) // 2
    blit_text(surface, font, button.label, MATCH_TEXT, rect, midleft=(left, rect.centery))
    x = left + text + 8
    y = rect.centery - 2
    pygame.draw.polygon(surface, MATCH_TEXT, ((x, y), (x + caret, y), (x + caret // 2, y + 5)))


def draw_kick_menu(
    surface: pygame.Surface,
    match: FootballMatchState,
    anchor: pygame.Rect,
    choose: Callable[[FootballFourthDownAction], None],
    *,
    focus_index: int,
    hover_index: int | None,
    pressed_index: int | None,
) -> tuple[list[Button], pygame.Rect]:
    """The dropdown under the KICK button: PUNT, then KICK FG with its live odds."""
    rect = menu_rect(anchor)
    pygame.draw.rect(surface, KICK_MENU_SHADOW, rect.move(0, 5), border_radius=RADIUS_12)
    pygame.draw.rect(surface, MATCH_PANEL_DEEP, rect, border_radius=RADIUS_12)
    pygame.draw.rect(surface, MATCH_PANEL_EDGE, rect, STROKE_2, border_radius=RADIUS_12)
    options = (
        (PUNT_OPTION, FootballFourthDownAction.PUNT),
        (field_goal_option(match), FootballFourthDownAction.FIELD_GOAL),
    )
    buttons: list[Button] = []
    font = match_font(TEXT_15)
    for index, (label, action) in enumerate(options):
        row = pygame.Rect(rect.left + KICK_MENU_PAD, rect.top + KICK_MENU_PAD + index * (OPTION_HEIGHT + 6),
                          rect.width - KICK_MENU_PAD * 2, OPTION_HEIGHT)
        button = Button(label, lambda action=action: choose(action), row, variant=KICK_OPTION_VARIANT)
        buttons.append(button)
        focused, hovered = focus_index == index, hover_index == index
        drawn = row.move(0, 1) if pressed_index == index else row
        fill = MATCH_PANEL_HIGH if focused or hovered else MATCH_PANEL
        pygame.draw.rect(surface, fill, drawn, border_radius=RADIUS_8)
        pygame.draw.rect(surface, MATCH_FOCUS if focused else MATCH_PANEL_EDGE, drawn, STROKE_2,
                         border_radius=RADIUS_8)
        blit_text(surface, font, fit_text(label, font, drawn.width - 28), MATCH_TEXT, drawn,
                  midleft=(drawn.left + 14, drawn.centery))
    return buttons, rect


def draw_kick_confirm(
    surface: pygame.Surface,
    match: FootballMatchState,
    action: FootballFourthDownAction,
    yes: Callable[[], None],
    no: Callable[[], None],
    *,
    focus_index: int,
    hover_index: int | None,
    pressed_index: int | None,
) -> tuple[list[Button], pygame.Rect]:
    """'Are you sure you want to Punt?' with YES (primary) and NO inside the panel."""
    draw_veil(surface)
    rect = confirm_rect(surface.get_size())
    draw_popup_panel(surface, rect, confirm_question(action), confirm_detail(action, match))
    width, height, gap = 170, 46, 20
    top = rect.bottom - 24 - height
    left = rect.centerx - width - gap // 2
    buttons = [
        Button(YES_LABEL, yes, pygame.Rect(left, top, width, height), variant="popup-primary"),
        Button(NO_LABEL, no, pygame.Rect(left + width + gap, top, width, height), variant="popup"),
    ]
    for index, button in enumerate(buttons):
        button.focused = focus_index == index
        draw_popup_button(surface, button, focused=focus_index == index,
                          hovered=hover_index == index, pressed=pressed_index == index)
    return buttons, rect

