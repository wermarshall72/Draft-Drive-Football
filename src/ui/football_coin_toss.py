"""The COIN TOSS popup (plan step 15).

Before the opening kickoff, and again before overtime, the human calls heads or
tails in a popup drawn over the field in the 2:00 WARNING style
(``draw_alert_frame``). The coin spins for about ``SPIN_MS`` (a click or Enter
skips it), then the result shows: "HEADS · YOU WON THE TOSS" with RECEIVE /
KICK OFF (OFFENSE FIRST / DEFENSE FIRST before overtime), or
"TAILS · <RIVAL> WON THE TOSS" with the rival's choice and one CONTINUE.

Everything shown is derived from the controller state and the match events
(``toss_view``); the only local state is when the current spin began and which
rival-won results the human has closed. A run saved mid-toss shows the popup
again with the same outcome (``pending_toss``). The toss reveals nothing about
defense calls.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

import pygame

from src.ui.style import (
    COIN_EDGE,
    COIN_GOLD,
    COIN_SHINE,
    STROKE_2,
    TEXT_40,
    MATCH_DIM,
    MATCH_FOCUS,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_TEXT,
    TEXT_13,
    TEXT_14,
    TEXT_15,
    TEXT_16,
    TEXT_18,
    TEXT_20,
    TEXT_22,
    TEXT_24,
)
from src.engine.football import FootballMatchEvent
from src.engine.football_enums import FootballCoinTossAction, FootballTeamSide, TOSS_CALLS
from src.engine.football_run_state import FootballGameControllerState, FootballHumanDecision
from src.ui.football_match_replay import human_decided
from src.ui.football_two_minute import draw_alert_frame, draw_centered_line
from src.ui.football_ui_kit import draw_popup_button, PaintedButton, plain_font

COIN_TOSS_TITLE = "COIN TOSS"
SPIN_MS = 1500
TOSS_POPUP_SIZE = (760, 340)
HEADS_LABEL = "HEADS"
TAILS_LABEL = "TAILS"
RECEIVE_LABEL = "RECEIVE"
KICK_OFF_LABEL = "KICK OFF"
OFFENSE_FIRST_LABEL = "OFFENSE FIRST"
DEFENSE_FIRST_LABEL = "DEFENSE FIRST"
CONTINUE_LABEL = "CONTINUE"
TOSS_BUTTON_VARIANT = "popup-toss"
COIN_RADIUS = 46
SPIN_HALF_TURNS = 7  # an odd count: the coin lands on the face it started away from


class TossPhase(Enum):
    CALL = "call"  # HEADS / TAILS
    SPIN = "spin"  # the coin in the air (click or Enter skips)
    CHOICE = "choice"  # the human won: RECEIVE / KICK OFF or OFFENSE / DEFENSE FIRST
    RIVAL = "rival"  # the rival won and chose: CONTINUE


@dataclass(frozen=True)
class TossView:
    phase: TossPhase
    overtime: bool
    # The call event (None while the call is still to be made).
    call_index: int | None = None
    call: FootballCoinTossAction | None = None
    coin: str | None = None  # "heads" or "tails"
    human_won: bool = False
    rival_choice: FootballCoinTossAction | None = None


def latest_call(events: tuple[FootballMatchEvent, ...]) -> int | None:
    """The index of the newest coin-toss call, or None."""
    for index in range(len(events) - 1, -1, -1):
        if events[index].action in TOSS_CALLS:
            return index
    return None


def pending_toss(events: tuple[FootballMatchEvent, ...]) -> int | None:
    """The rival-won toss whose result the human has not acted on yet, or None.

    Saves happen after each human decision, so a call the rival won with no
    human choice recorded after it was still on screen when the run was saved.
    """
    for index in range(len(events) - 1, -1, -1):
        event = events[index]
        if event.action in TOSS_CALLS:
            return index if event.toss_winner is FootballTeamSide.TEAM_B else None
        if human_decided(events, index):
            return None
    return None


def toss_view(
    state: FootballGameControllerState,
    *,
    spinning: int | None,
    closed: frozenset[int] | set[int],
) -> TossView | None:
    """What the popup shows now, or None when no toss is on screen.

    ``spinning`` is the call event index whose spin is still running; ``closed``
    holds the call indices of rival-won results the human already closed.
    """
    match = state.match
    if match is None:
        return None
    decision = state.human_decision
    overtime = match.period >= 3
    if decision is FootballHumanDecision.COIN_TOSS:
        return TossView(TossPhase.CALL, overtime)
    events = match.match_events
    if decision is FootballHumanDecision.TOSS_CHOICE:
        index = latest_call(events)
    else:
        index = pending_toss(events)
        if index is None or index in closed:
            return None
    if index is None:
        return None
    event = events[index]
    human_won = event.toss_winner is FootballTeamSide.TEAM_A
    choice = None
    if not human_won and index + 1 < len(events):
        following = events[index + 1].action
        if isinstance(following, FootballCoinTossAction):
            choice = following
    phase = (
        TossPhase.SPIN if spinning == index
        else TossPhase.CHOICE if human_won else TossPhase.RIVAL
    )
    return TossView(
        phase, overtime, index, event.action, event.toss_result, human_won, choice,
    )


def result_line(view: TossView, rival: str) -> str:
    """'HEADS · YOU WON THE TOSS' or 'TAILS · HOUNDS WON THE TOSS'."""
    coin = (view.coin or "").upper()
    winner = "YOU" if view.human_won else rival.upper()
    return f"{coin} · {winner} WON THE TOSS"


def rival_choice_line(choice: FootballCoinTossAction | None, rival: str) -> str:
    name = rival.upper()
    return {
        FootballCoinTossAction.RECEIVE: f"{name} WILL RECEIVE",
        FootballCoinTossAction.KICK: f"{name} WILL KICK OFF",
        FootballCoinTossAction.OFFENSE_FIRST: f"{name} WILL PLAY OFFENSE FIRST",
        FootballCoinTossAction.DEFENSE_FIRST: f"{name} WILL PLAY DEFENSE FIRST",
    }.get(choice, "")


def choice_buttons(overtime: bool) -> tuple[tuple[str, FootballCoinTossAction], ...]:
    if overtime:
        return (
            (OFFENSE_FIRST_LABEL, FootballCoinTossAction.OFFENSE_FIRST),
            (DEFENSE_FIRST_LABEL, FootballCoinTossAction.DEFENSE_FIRST),
        )
    return (
        (RECEIVE_LABEL, FootballCoinTossAction.RECEIVE),
        (KICK_OFF_LABEL, FootballCoinTossAction.KICK),
    )


def _sublines(view: TossView, rival: str) -> tuple[str, str]:
    """(main line, small hint line) under the coin."""
    if view.phase is TossPhase.CALL:
        main = "OVERTIME · CALL IT IN THE AIR" if view.overtime else "CALL IT IN THE AIR"
        return main, "[H] HEADS  ·  [T] TAILS"
    if view.phase is TossPhase.SPIN:
        called = "HEADS" if view.call is FootballCoinTossAction.CALL_HEADS else "TAILS"
        return f"YOU CALLED {called}", "CLICK OR PRESS ENTER TO SKIP"
    if view.phase is TossPhase.CHOICE:
        hint = (
            "PICK WHO HAS THE BALL FIRST IN ROUND 1"
            if view.overtime
            else "RECEIVE NOW, OR KICK OFF AND RECEIVE TO START THE 2ND HALF"
        )
        return result_line(view, rival), hint
    return result_line(view, rival), rival_choice_line(view.rival_choice, rival)


def draw_coin(surface: pygame.Surface, center: tuple[int, int], face: str,
              elapsed_ms: int | None) -> None:
    """The coin: spinning (squashed and bobbing) while ``elapsed_ms`` < SPIN_MS,
    else flat on ``face`` ("heads" / "tails"), or blank before the call."""
    x, y = center
    width = COIN_RADIUS * 2
    letter = {"heads": "H", "tails": "T"}.get(face, "H")
    if elapsed_ms is not None and elapsed_ms < SPIN_MS:
        progress = max(0.0, elapsed_ms / SPIN_MS)
        half_turns = SPIN_HALF_TURNS * (1.0 - (1.0 - progress) ** 2)  # slows as it lands
        width = max(4, int(COIN_RADIUS * 2 * abs(math.cos(half_turns * math.pi))))
        y -= int(26 * math.sin(math.pi * progress))
        # The face flips every half turn and finishes on the result.
        if (SPIN_HALF_TURNS - math.floor(half_turns + 0.5)) % 2:
            letter = "T" if letter == "H" else "H"
    rect = pygame.Rect(0, 0, width, COIN_RADIUS * 2)
    rect.center = (x, y)
    pygame.draw.ellipse(surface, COIN_EDGE, rect.move(0, 4))
    pygame.draw.ellipse(surface, COIN_GOLD, rect)
    if rect.width > 12:
        inner = rect.inflate(-max(2, rect.width // 6), -COIN_RADIUS // 3)
        pygame.draw.ellipse(surface, COIN_EDGE, inner, STROKE_2)
    if rect.width > COIN_RADIUS:
        shine = pygame.Rect(0, 0, max(2, rect.width // 5), COIN_RADIUS // 2)
        shine.center = (rect.centerx - rect.width // 5, rect.centery - COIN_RADIUS // 3)
        pygame.draw.ellipse(surface, COIN_SHINE, shine)
        font = plain_font(TEXT_40)
        text = font.render(letter, True, MATCH_INK)
        scale = rect.width / (COIN_RADIUS * 2)
        if scale < 0.98:
            text = pygame.transform.smoothscale(
                text, (max(1, int(text.get_width() * scale)), text.get_height())
            )
        surface.blit(text, text.get_rect(center=rect.center))


def draw_toss_popup(
    surface: pygame.Surface,
    view: TossView,
    rival: str,
    *,
    elapsed_ms: int | None,
    actions: tuple[Callable[[], None], ...],
    focus: int,
    hover: int | None,
    pressed: int | None,
) -> list[PaintedButton]:
    """The popup; ``actions`` holds one callback per button of this phase (none
    while spinning). Returns the buttons."""
    rect, title_box = draw_alert_frame(surface, TOSS_POPUP_SIZE, COIN_TOSS_TITLE)
    coin_center = (rect.centerx, title_box.bottom + 14 + COIN_RADIUS)
    face = view.coin or ""
    draw_coin(surface, coin_center, face,
              elapsed_ms if view.phase is TossPhase.SPIN else None)
    main, hint = _sublines(view, rival)
    main_box = pygame.Rect(rect.left + 24, coin_center[1] + COIN_RADIUS + 14, rect.width - 48, 30)
    main_color = MATCH_FOCUS if view.phase in (TossPhase.CHOICE, TossPhase.RIVAL) else MATCH_TEXT
    draw_centered_line(surface, main_box, main, (TEXT_24, TEXT_22, TEXT_20, TEXT_18), main_color)
    hint_box = pygame.Rect(rect.left + 24, main_box.bottom + 2, rect.width - 48, 22)
    hint_color = MATCH_TEXT if view.phase is TossPhase.RIVAL else MATCH_MUTED
    if view.phase is TossPhase.SPIN:
        hint_color = MATCH_DIM
    draw_centered_line(surface, hint_box, hint, (TEXT_16, TEXT_15, TEXT_14, TEXT_13), hint_color)
    labels = button_labels(view)
    buttons: list[PaintedButton] = []
    width, height, gap = (210 if len(labels) > 1 else 190), 46, 24
    total = len(labels) * width + (len(labels) - 1) * gap
    left = rect.centerx - total // 2
    for position, (label, action) in enumerate(zip(labels, actions)):
        button = PaintedButton(
            label, action,
            pygame.Rect(left + position * (width + gap), rect.bottom - 22 - height, width, height),
            variant=TOSS_BUTTON_VARIANT,
        )
        button.focused = position == focus
        draw_popup_button(surface, button, focused=position == focus,
                          hovered=hover == position, pressed=pressed == position)
        buttons.append(button)
    return buttons


def button_labels(view: TossView) -> tuple[str, ...]:
    if view.phase is TossPhase.CALL:
        return (HEADS_LABEL, TAILS_LABEL)
    if view.phase is TossPhase.CHOICE:
        return tuple(label for label, _choice in choice_buttons(view.overtime))
    if view.phase is TossPhase.RIVAL:
        return (CONTINUE_LABEL,)
    return ()
