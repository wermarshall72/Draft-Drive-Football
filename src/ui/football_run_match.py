"""The run screen's match handling: routing match input, drawing the match screen and its tips,
and submitting hand cards."""

from collections.abc import Callable

import pygame

from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballConversionAction,
    OffensivePlayAction,
)
from src.engine.football_run_state import (
    FootballGameControllerState,
    FootballHumanDecision,
    FootballRunPhase,
)
from src.ui.football_match_interaction import HandEventKind, MatchInteraction
from src.ui.football_match_kick import KICK_POPUPS
from src.ui.football_match_layout import STRIP_RECT, MatchActions
from src.ui.football_match_outcome import STRIP_HEIGHT
from src.ui.football_tips import TIP_DEFENSE, TIP_FOURTH_DOWN, TIP_OFFENSE, TIP_TWO_POINT
from src.ui.widgets import Button

MATCH_TIP_LEFT = 20
MATCH_TIP_MIN_WIDTH = 300
MATCH_TIPS = {
    FootballHumanDecision.OFFENSIVE_PLAY: TIP_OFFENSE,
    FootballHumanDecision.DEFENSIVE_SCHEME: TIP_DEFENSE,
    FootballHumanDecision.FOURTH_DOWN: TIP_FOURTH_DOWN,
    FootballHumanDecision.CONVERSION: TIP_TWO_POINT,
}


class RunMatchMixin:
    """Match input, drawing, and submissions for ``FootballRunScreen``."""

    @property
    def match_interaction(self) -> MatchInteraction:
        return self.match_screen.interaction

    def _match_screen_active(self, state: FootballGameControllerState) -> bool:
        return (
            state.phase is FootballRunPhase.MATCH
            or self.match_screen.holds_final_playback(state)
        )

    def _handle_match_event(self, event: pygame.event.Event) -> None:
        popup_before = self.match_screen.popup.kind
        self._dispatch_match_event(event)
        self._sync_match_pause_focus(popup_before)

    def _sync_match_pause_focus(self, before: str | None) -> None:
        """Open the match pause on KEEP PLAYING and restore the old focus on close."""
        after = self.match_screen.popup.kind
        if before == after or self.controller is None:
            return
        if after in KICK_POPUPS:
            # The KICK dropdown and its YES/NO popup start on their first button.
            if before is None:
                self._kick_saved_focus = self.focus_index
            self.focus_index = 0
        elif after is None and before in KICK_POPUPS:
            self.focus_index = self._kick_saved_focus
        elif after == "pause" and before is None:
            self.pause.saved_focus = self.focus_index
            self.focus_index = 0
        elif after == "pause":
            self.focus_index = {"depth": 1, "log": 2}.get(before, 0)
        elif after is None and before == "pause":
            self.focus_index = self.pause.saved_focus
        else:
            return
        self.buttons = []
        self.hover_index = None
        self.pressed_index = None

    def _dispatch_match_event(self, event: pygame.event.Event) -> None:
        hand_event = self.match_screen.handle_event(event)
        if hand_event.kind is HandEventKind.SELECTED:
            assert hand_event.copy_id is not None
            self._submit_match_hand_card(hand_event.copy_id)
            return
        if hand_event.kind is HandEventKind.INVALID_DROP:
            self.last_error = "Drop the card on the field to play it."
            self.state = self._require_controller().state
            return
        if hand_event.kind is HandEventKind.HANDLED:
            self.hover_index = None if self.match_screen.popup.open else self.hover_index
            return
        super().handle_event(event)

    def _match_tip(self, state: FootballGameControllerState) -> None:
        """Offer this decision's tip before the match draws (the tip hides the card tooltip)."""
        screen = self.match_screen
        if state.match is not None:
            screen.sync_playback(state.match)  # a replay starting this frame blocks the tip
            if state.phase is FootballRunPhase.MATCH:
                screen.update_toss(state)
        if screen.popup.open or screen.toss_showing():
            self.tips.update(None, hold=True)  # tips wait for the COIN TOSS popup too
        elif screen.input_blocked() or state.phase is not FootballRunPhase.MATCH:
            self.tips.update(None)
        else:
            match = state.match
            key = (len(match.match_events) if match is not None else 0, state.human_decision)
            self.tips.update(MATCH_TIPS.get(state.human_decision), key)
        screen.suppress_card_tip = self.tips.current is not None

    def _draw_match_tip(self, surface: pygame.Surface, buttons: list[Button],
                        prompt_width: int) -> None:
        """Over the outcome strip's headline area, clear of its prompt and buttons."""
        if (
            self.tips.current is None or self.match_screen.popup.open
            or self.match_screen.toss_showing()
        ):
            return
        strip_lefts = [b.rect.left for b in buttons if b.variant.startswith("strip")]
        right = min(strip_lefts, default=STRIP_RECT.right - 10) - 14
        if prompt_width:
            right -= prompt_width + 18
        # Cover the whole headline area so no half-hidden headline peeks out.
        width = max(MATCH_TIP_MIN_WIDTH, right - MATCH_TIP_LEFT)
        rect = pygame.Rect(MATCH_TIP_LEFT, STRIP_RECT.top + 4, width, STRIP_HEIGHT - 8)
        self.tips.draw(surface, rect)

    def _draw_match_screen(
        self,
        surface: pygame.Surface,
        state: FootballGameControllerState,
    ) -> None:
        controller = self._require_controller
        self.match_screen.theme = self.theme
        actions = MatchActions(
            play_card=self._submit_match_hand_card,
            fallback=self._submit_match_fallback,
            fourth_down=lambda action: self._submit_match_action(
                lambda: controller().choose_fourth_down(action)
            ),
            conversion=lambda action, copy_id: self._submit_match_action(
                lambda: controller().choose_conversion(action, copy_id)
            ),
            challenge=lambda accept: self._submit_match_action(
                lambda: controller().respond_to_challenge(accept)
            ),
            challenge_touchdown=lambda: self._submit_match_action(
                controller().challenge_touchdown
            ),
            green_dog=lambda copy_id: self._submit_match_action(
                lambda: controller().respond_to_green_dog(copy_id)
            ),
            early_kick=lambda action: self._submit_match_action(
                lambda: controller().choose_early_kick(action)
            ),
            coin_toss=lambda call: self._submit_match_action(
                lambda: controller().call_coin_toss(call)
            ),
            toss_choice=lambda choice: self._submit_match_action(
                lambda: controller().choose_toss(choice)
            ),
            return_to_menu=self._return_to_menu,
            quit_run=self._quit_run,
        )
        self._match_tip(state)
        buttons = self.match_screen.draw(
            surface, state, actions,
            focus_index=self.focus_index, hover_index=self.hover_index,
            pressed_index=self.pressed_index, error=self.last_error,
        )
        self._set_buttons(buttons)
        self._draw_match_tip(surface, buttons, self.match_screen.strip_prompt_width)

    def _submit_match_hand_card(self, copy_id: str) -> None:
        state = self._current_state()
        decision = state.human_decision
        if decision is FootballHumanDecision.OFFENSIVE_PLAY:
            self._submit_match_action(
                lambda: self._require_controller().choose_offensive_play(copy_id)
            )
        elif decision is FootballHumanDecision.DEFENSIVE_SCHEME:
            self._submit_match_action(
                lambda: self._require_controller().choose_defensive_scheme(copy_id)
            )
        elif decision is FootballHumanDecision.CONVERSION:
            self._submit_match_action(
                lambda: self._require_controller().choose_conversion(
                    FootballConversionAction.TWO_POINT, copy_id
                )
            )
        elif decision is FootballHumanDecision.GREEN_DOG:
            self._submit_match_action(
                lambda: self._require_controller().respond_to_green_dog(copy_id)
            )
        elif decision is FootballHumanDecision.CHALLENGE:
            raise RuntimeError("Challenge prompts use the explicit decision buttons.")
        else:
            raise RuntimeError("A hand card can only be played during a play or scheme call.")

    def _submit_match_fallback(self, offensive: bool) -> None:
        self._submit_match_action(
            lambda: (
                self._require_controller().choose_offensive_play(OffensivePlayAction.RB_RUN)
                if offensive
                else self._require_controller().choose_defensive_scheme(DefensiveSchemeAction.RB_RUN)
            )
        )

    def _submit_match_action(self, action: Callable[[], object]) -> None:
        self._submit(action)
