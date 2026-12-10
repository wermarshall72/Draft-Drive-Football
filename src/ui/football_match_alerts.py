"""The match screen's blocking popups: the coin toss and the 2:00 warning."""

from __future__ import annotations

import pygame

from src.engine.football import FootballMatchState
from src.engine.football_enums import FootballCoinTossAction
from src.engine.football_run_state import FootballGameControllerState
from src.ui.football_coin_toss import (
    SPIN_MS,
    TossPhase,
    choice_buttons,
    draw_toss_popup,
    toss_view,
)
from src.ui.football_match_interaction import HandEvent, HandEventKind
from src.ui.football_match_playback import MatchPlayback
from src.ui.football_match_replay import warning_subline
from src.ui.football_two_minute import draw_warning_popup
from src.ui.football_ui_kit import draw_popup_button
from src.ui.widgets import Button


class MatchAlertsMixin:
    """Coin-toss and 2:00-warning popups for ``FootballMatchScreen``."""

    def _handle_warning_event(self, event: pygame.event.Event) -> HandEvent | None:
        """The 2:00 WARNING popup blocks input: Enter, Space, Esc, or a click outside
        close it; a click on OK reaches its button; every other key does nothing."""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_ESCAPE):
                self.close_warning()
            return HandEvent(HandEventKind.HANDLED)
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1 and (
                self.warning_rect is None or not self.warning_rect.collidepoint(event.pos)
            ):
                self.close_warning()
                self._swallow_mouse_up = True
                return HandEvent(HandEventKind.HANDLED)
            return None if event.button == 1 else HandEvent(HandEventKind.HANDLED)
        if event.type == pygame.MOUSEWHEEL:
            return HandEvent(HandEventKind.HANDLED)
        return None

    def _handle_toss_event(self, event: pygame.event.Event) -> HandEvent:
        """The COIN TOSS popup takes every input while it shows: H / T call the
        toss, Left / Right / Tab move between its buttons, Enter or Space presses
        the focused one, a click presses a button (or skips the spin), and Esc
        opens the pause menu. Nothing reaches the hand or the field."""
        view = self.toss
        assert view is not None
        handled = HandEvent(HandEventKind.HANDLED)
        count = len(self.toss_buttons)
        if event.type == pygame.KEYDOWN:
            key = event.key
            if key == pygame.K_ESCAPE:
                self.open_pause()
            elif view.phase is TossPhase.SPIN:
                if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    self.skip_toss_spin()
            elif view.phase is TossPhase.CALL and key in (pygame.K_h, pygame.K_t):
                self.call_toss(
                    FootballCoinTossAction.CALL_HEADS if key == pygame.K_h
                    else FootballCoinTossAction.CALL_TAILS
                )
            elif key in (pygame.K_LEFT, pygame.K_UP) and count:
                self.toss_focus = (self.toss_focus - 1) % count
            elif key in (pygame.K_RIGHT, pygame.K_DOWN, pygame.K_TAB) and count:
                self.toss_focus = (self.toss_focus + 1) % count
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE) and count:
                self.toss_buttons[min(self.toss_focus, count - 1)].action()
            return handled
        if event.type == pygame.MOUSEMOTION:
            self.interaction.pointer = event.pos
            self.toss_hover = next(
                (index for index, button in enumerate(self.toss_buttons)
                 if button.rect.collidepoint(event.pos)),
                None,
            )
            return handled
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._swallow_mouse_up = True
            if view.phase is TossPhase.SPIN:
                self.skip_toss_spin()
                return handled
            for index, button in enumerate(self.toss_buttons):
                if button.rect.collidepoint(event.pos):
                    self.toss_focus = index
                    button.action()
                    break
            return handled
        if event.type == pygame.MOUSEBUTTONUP and self._swallow_mouse_up:
            self._swallow_mouse_up = False
        return handled

    def call_toss(self, call: FootballCoinTossAction) -> None:
        """HEADS or TAILS: the spin starts now for the call event about to be recorded."""
        actions = self._toss_actions
        state_events = len(self._match_events)
        self.toss_spin = (state_events, self.clock())
        self.toss_focus = 0
        self.toss_hover = None
        if actions is not None:
            actions.coin_toss(call)

    def skip_toss_spin(self) -> None:
        self.toss_spin = None
        self.toss_focus = 0

    def choose_toss(self, choice: FootballCoinTossAction) -> None:
        self.toss_spin = None
        if self._toss_actions is not None:
            self._toss_actions.toss_choice(choice)

    def close_toss(self) -> None:
        """CONTINUE after the rival won the toss (presentation only)."""
        if self.toss is not None and self.toss.call_index is not None:
            self.toss_closed.add(self.toss.call_index)
        self.toss = None
        # The round banner (overtime) waited behind the popup: show it now.
        self.playback.step_started = self.clock()
        self.toss_spin = None
        self.toss_focus = 0
        self.toss_hover = None

    def toss_showing(self) -> bool:
        """The COIN TOSS popup is on screen (not waiting behind a replay)."""
        return self.toss is not None and not self.playback.blocking()

    def update_toss(self, state: FootballGameControllerState) -> None:
        """Work out this frame's COIN TOSS view (None when none is on screen)."""
        match = state.match
        assert match is not None
        key = MatchPlayback._key(match)
        if key != self._toss_match_key:
            # A new (or resumed) match: no spin is running, nothing was closed.
            self._toss_match_key = key
            self.toss_spin = None
            self.toss_closed = set()
            self.toss_focus = 0
        spinning = None
        if self.toss_spin is not None:
            index, started = self.toss_spin
            if self.clock() - started < SPIN_MS and index < len(match.match_events):
                spinning = index
            elif index < len(match.match_events):
                self.toss_spin = None
        previous = self.toss
        self.toss = toss_view(state, spinning=spinning, closed=self.toss_closed)
        if previous is None or self.toss is None or previous.phase is not self.toss.phase:
            self.toss_focus = 0
        if self.toss is None:
            self.toss_buttons = []

    def _draw_toss(self, surface: pygame.Surface, state: FootballGameControllerState) -> list[Button]:
        view = self.toss
        assert view is not None and state.match is not None
        if view.phase is TossPhase.CALL:
            actions = (
                lambda: self.call_toss(FootballCoinTossAction.CALL_HEADS),
                lambda: self.call_toss(FootballCoinTossAction.CALL_TAILS),
            )
        elif view.phase is TossPhase.CHOICE:
            actions = tuple(
                (lambda choice=choice: self.choose_toss(choice))
                for _label, choice in choice_buttons(view.overtime)
            )
        elif view.phase is TossPhase.RIVAL:
            actions = (self.close_toss,)
        else:
            actions = ()
        elapsed = None
        if view.phase is TossPhase.SPIN and self.toss_spin is not None:
            elapsed = self.clock() - self.toss_spin[1]
        buttons = draw_toss_popup(
            surface, view, state.match.team_b.team_name,
            elapsed_ms=elapsed, actions=actions, focus=self.toss_focus,
            hover=self.toss_hover, pressed=None,
        )
        self.toss_buttons = list(buttons)
        return list(buttons)

    def _draw_warning(
        self, surface: pygame.Surface, match: FootballMatchState,
        hover_index: int | None, pressed_index: int | None,
    ) -> list[Button]:
        """The 2:00 WARNING popup: its OK is the only button (PAUSE waits)."""
        index = self.playback.warning_index
        assert index is not None
        buttons, self.warning_rect = draw_warning_popup(
            surface, warning_subline(match.match_events[index]), self.close_warning,
        )
        for position, button in enumerate(buttons):
            draw_popup_button(surface, button, focused=True, hovered=hover_index == position,
                              pressed=pressed_index == position)
        return list(buttons)

    def close_warning(self) -> None:
        """OK on the 2:00 WARNING popup: continue a paused replay, or the decision."""
        self.playback.close_warning(self.clock())
        self.warning_rect = None
