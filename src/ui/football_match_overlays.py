"""The match screen's overlays: pause, Depth Chart, Play Log, and pile popups, the kick menu, the
perk tray, and card tooltips."""

from __future__ import annotations

import pygame

from src.engine.football import FootballMatchState
from src.engine.football_effect_lines import perk_line
from src.engine.football_enums import FootballFourthDownAction, FootballTeamSide
from src.engine.football_run_state import FootballGameControllerState
from src.ui.football_card_boxes import draw_card_boxes
from src.ui.football_lead_scene import team_looks
from src.ui.football_match_badges import PERK_BADGE_VARIANT, Badge
from src.ui.football_match_interaction import HandEvent, HandEventKind
from src.ui.football_match_kick import (
    KICK_CONFIRM,
    KICK_MENU,
    draw_kick_confirm,
    draw_kick_menu,
    kick_button_rect,
)
from src.ui.football_match_layout import (
    BADGE_RULES_TOP,
    PERK_CHIP_VARIANT,
    PERK_OVERLAY_TOP,
    PERK_TRAY_RECT,
    RIVAL_COACHES_RECT,
    HAND_RECT,
    STRIP_RECT,
    MatchActions,
)
from src.ui.football_match_perks import (
    TrayPerk,
    draw_perk_popup,
    draw_perk_tray,
    draw_tray_tooltip,
    tray_perks,
)
from src.ui.football_match_popups import (
    DEPTH,
    LOG,
    PAUSE,
    PILE,
    PILE_CARD_VARIANT,
    draw_depth_popup,
    draw_log_popup,
    draw_pile_popup,
)
from src.ui.football_pause_menu import (
    DEPTH_CHART,
    PLAY_LOG,
    MenuEntry,
    draw_pause_audio,
    draw_pause_menu,
)
from src.ui.football_rival_coaches import RivalCoach, draw_boxes_below, draw_rival_chips, match_coaches
from src.ui.football_ui_kit import draw_popup_button
from src.ui.widgets import Button

class MatchOverlaysMixin:
    """Popups, the kick menu, the perk tray, and tooltips for ``FootballMatchScreen``."""

    def toggle_perk_popup(self, key: tuple[str, ...]) -> None:
        """Open a chip's or badge's rules popup, or close it when that popup is open."""
        self.perk_popup_key = None if self.perk_popup_key == key else key
        self.perk_tip.reset()
        self._hold_for_perk()  # at once: the next play must not come in under it

    def close_perk_popup(self) -> None:
        self.perk_popup_key = None
        self.perk_popup_rect = None

    def _handle_perk_popup_event(self, event: pygame.event.Event) -> HandEvent | None:
        """While the rules popup is open it takes every key but Tab and every click.

        Esc, Enter, and Space close it; P pauses the replay behind it for longer; a
        click on a chip or badge switches to (or closes) its popup; any other click closes
        it. Nothing reaches the hand or strip, so the popup never makes a match decision
        or advances a replay.
        """
        if self.perk_popup_key is None or self.popup.open:
            return None
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_TAB:
                return None
            if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.close_perk_popup()
            elif event.key == pygame.K_p:
                self.toggle_replay_pause()  # stay paused once the rules close, or not
            return HandEvent(HandEventKind.HANDLED)
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button != 1:
                return HandEvent(HandEventKind.HANDLED)
            perks = [*self._tray, *self._badges]
            chip = next((item for item, rect in perks if rect.collidepoint(event.pos)), None)
            if chip is not None:
                self.toggle_perk_popup(chip.key)
            elif self.perk_popup_rect is None or not self.perk_popup_rect.collidepoint(event.pos):
                self.close_perk_popup()
            return HandEvent(HandEventKind.HANDLED)
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            return HandEvent(HandEventKind.HANDLED)
        return None

    def open_pause(self) -> None:
        self.close_perk_popup()
        self._freeze("popup")
        self.interaction.cancel_drag()
        self.pause_menu.leave_views()
        self.popup.show(PAUSE)
        self._popup_from_pause = False

    def open_depth_chart(self) -> None:
        self.close_perk_popup()
        self._freeze("popup")
        self.pause_menu.cancel_quit()
        self._popup_from_pause = self.popup.kind == PAUSE
        self.popup.show(DEPTH)

    def open_play_log(self) -> None:
        self.close_perk_popup()
        self._freeze("popup")
        self.pause_menu.cancel_quit()
        self._popup_from_pause = self.popup.kind == PAUSE
        self.popup.show(LOG)

    def open_pile(self, pile_id: str) -> None:
        self.close_perk_popup()
        self._freeze("popup")
        self.interaction.cancel_drag()
        self._popup_from_pause = False
        self.popup.show(PILE, pile_id)

    def open_kick_menu(self) -> None:
        """The KICK dropdown; while it or its YES/NO popup is open no card can be played."""
        self.close_perk_popup()
        self._freeze("popup")
        self.interaction.cancel_drag()
        self.card_tip.reset()
        self._popup_from_pause = False
        self.kick_choice = None
        self.popup.show(KICK_MENU)

    def toggle_kick_menu(self) -> None:
        if self.popup.kind == KICK_MENU:
            self.close_popups()
        else:
            self.open_kick_menu()

    def choose_kick(self, action: FootballFourthDownAction) -> None:
        """A dropdown option: ask YES/NO before kicking."""
        self.kick_choice = action
        self.popup.show(KICK_CONFIRM)

    def _confirm_kick(self, actions: MatchActions) -> None:
        action = self.kick_choice
        self.close_popups()
        if action is not None:
            actions.early_kick(action)

    def close_popups(self) -> None:
        self.kick_choice = None
        self.kick_panel_rect = None
        self.pause_menu.cancel_quit()
        self.pause_menu.leave_views()
        self.popup.close()
        self._popup_from_pause = False
        self._thaw("popup")

    def back_from_popup(self) -> None:
        if self.popup.kind == PAUSE and self.pause_menu.audio_open:
            self.pause_menu.close_audio()
            return
        if self.popup.kind == PAUSE and self.pause_menu.cancel_quit():
            return
        if self.popup.kind == DEPTH and self.popup.review.team_popup:
            self.popup.review.close_team_upgrades()
            return
        if self._popup_from_pause and self.popup.kind in (DEPTH, LOG):
            self.popup.show(PAUSE)
            self._popup_from_pause = False
            return
        self.close_popups()

    def _handle_kick_event(self, event: pygame.event.Event) -> HandEvent | None:
        """The KICK dropdown and its YES/NO popup: Esc or a click outside closes them
        with nothing spent, K closes the dropdown; arrows, Enter, and clicks on their
        own buttons pass through to the screen's focus handling."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE or (
                event.key == pygame.K_k and self.popup.kind == KICK_MENU
            ):
                self.close_popups()
                return HandEvent(HandEventKind.HANDLED)
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_TAB,
                             pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT):
                return None
            return HandEvent(HandEventKind.HANDLED)  # number keys and the rest do nothing
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            inside = self.kick_panel_rect is not None and self.kick_panel_rect.collidepoint(event.pos)
            on_kick = self.popup.kind == KICK_MENU and kick_button_rect(STRIP_RECT).collidepoint(event.pos)
            if not inside or on_kick:
                self.close_popups()
                self._swallow_mouse_up = True
                return HandEvent(HandEventKind.HANDLED)
        if event.type == pygame.MOUSEWHEEL:
            return HandEvent(HandEventKind.HANDLED)
        return None

    def _draw_popup(
        self,
        surface: pygame.Surface,
        state: FootballGameControllerState,
        display: FootballMatchState,
        focus_index: int,
        hover_index: int | None,
        pressed_index: int | None,
        actions: MatchActions,
    ) -> list[Button]:
        kind = self.popup.kind
        match = state.match
        assert match is not None
        if kind == KICK_MENU:
            buttons, self.kick_panel_rect = draw_kick_menu(
                surface, match, kick_button_rect(STRIP_RECT), self.choose_kick,
                focus_index=focus_index, hover_index=hover_index, pressed_index=pressed_index,
            )
            return buttons
        if kind == KICK_CONFIRM:
            assert self.kick_choice is not None
            buttons, self.kick_panel_rect = draw_kick_confirm(
                surface, match, self.kick_choice, lambda: self._confirm_kick(actions),
                self.close_popups,
                focus_index=focus_index, hover_index=hover_index, pressed_index=pressed_index,
            )
            return buttons
        if kind == PAUSE and self.pause_menu.audio_open:
            return draw_pause_audio(
                surface, self.pause_menu, focus_index=focus_index,
                hover_index=hover_index, pressed_index=pressed_index,
            )
        if kind == PAUSE:
            entries = self.pause_menu.entries(
                keep_playing=self.close_popups,
                return_to_menu=actions.return_to_menu,
                quit_run=actions.quit_run,
                extra=(MenuEntry(DEPTH_CHART, self.open_depth_chart, "kit"),
                       MenuEntry(PLAY_LOG, self.open_play_log, "kit")),
            )
            return draw_pause_menu(
                surface, self.pause_menu, entries, focus_index=focus_index,
                hover_index=hover_index, pressed_index=pressed_index,
            )
        elif kind == DEPTH:
            buttons = draw_depth_popup(
                surface, self.shown_state(state, display), self.theme, self._small_font, self._label_font,
                self.popup, self.back_from_popup, self.title_flip,
            )
            for index, button in enumerate(buttons):
                button.focused = focus_index == index
                button.draw(surface, self._label_font, self.theme,
                            hovered=hover_index == index, pressed=pressed_index == index)
            return buttons
        elif kind == LOG:
            buttons = draw_log_popup(surface, display, self.popup, self.back_from_popup)
        else:
            buttons = draw_pile_popup(surface, match, self.popup, self.back_from_popup,
                                      focus_index=focus_index, hover_index=hover_index,
                                      looks=team_looks(match.team_a.players, state.player_appearances))
        for index, button in enumerate(buttons):
            if button.variant == PILE_CARD_VARIANT:
                continue  # drawn with its pile
            draw_popup_button(surface, button, focused=focus_index == index,
                              hovered=hover_index == index, pressed=pressed_index == index)
        return buttons

    def _draw_tray(
        self, surface: pygame.Surface, display: FootballMatchState, offset: int,
        focus_index: int, hover_index: int | None,
    ) -> list[Button]:
        """The perk chips, then the rival's coaches, focusable right after the hand; each
        opens its rules."""
        def local(index: int | None) -> int | None:
            return index - offset if index is not None and index >= offset else None

        keys = [item.key for item in tray_perks(display)]
        coaches = match_coaches(display)
        keys += [coach.key for coach in coaches]
        badges = [badge.key for badge, _rect in self._badges]
        if self.perk_popup_key is not None and self.perk_popup_key not in (*keys, *badges):
            self.close_perk_popup()
        open_index = keys.index(self.perk_popup_key) if self.perk_popup_key in keys else None
        self._tray = draw_perk_tray(
            surface, PERK_TRAY_RECT, display,
            focused=local(focus_index), hovered=local(hover_index), open_index=open_index,
        )
        def coach_at(index: int | None) -> int | None:
            return index - len(self._tray) if index is not None and index >= len(self._tray) else None

        self._tray += draw_rival_chips(
            surface, RIVAL_COACHES_RECT, coaches, focused=coach_at(local(focus_index)),
            hovered=coach_at(local(hover_index)), open_index=coach_at(open_index),
        )
        return [
            Button(item.label, lambda key=item.key: self.toggle_perk_popup(key),
                   rect, variant=PERK_CHIP_VARIANT)
            for item, rect in self._tray
        ]

    def _badge_buttons(self) -> list[Button]:
        """The badges in the box under the field; each opens its perk's rules."""
        return [
            Button(f"PERK {badge.name}", lambda key=badge.key: self.toggle_perk_popup(key), rect,
                   variant=PERK_BADGE_VARIANT)
            for badge, rect in self._badges
        ]

    def _draw_badge_rules(self, surface: pygame.Surface, display: FootballMatchState,
                          badge: Badge, rect: pygame.Rect) -> pygame.Rect:
        """A badge's line just under it, gold: the perk worked on this play. A rival's is told
        from the human's side, with no progress: that stays its own business."""
        line = perk_line(badge.perk.kind, rival=badge.side is not FootballTeamSide.TEAM_A)
        item = TrayPerk(badge.position, (badge.perk,), (None,), ((line, True),), badge.transfer)
        return draw_perk_popup(surface, item, (rect.left, BADGE_RULES_TOP))

    def _draw_perk_overlays(
        self, surface: pygame.Surface, display: FootballMatchState, buttons: list[Button],
        focus_index: int, hover_index: int | None,
    ) -> None:
        """The tray's open rules popup or hover tooltip, just under the scoreboard, or a
        badge's rules (hovered or clicked) just under the box."""
        self.perk_tip_rect = None
        self.perk_popup_rect = None
        if self.popup.open or not (self._tray or self._badges):
            self.perk_tip.reset()
            return
        by_key = {item.key: (item, rect) for item, rect in self._tray}
        badges = {badge.key: (badge, rect) for badge, rect in self._badges}
        if self.perk_popup_key is not None:
            self.perk_tip.reset()
            if self.perk_popup_key in badges:
                self.perk_popup_rect = self._draw_badge_rules(surface, display, *badges[self.perk_popup_key])
                return
            item, rect = by_key[self.perk_popup_key]
            if isinstance(item, RivalCoach):
                self.perk_popup_rect = draw_boxes_below(surface, (item.box,), rect, PERK_OVERLAY_TOP)
                return
            self.perk_popup_rect = draw_perk_popup(
                surface, item, (rect.left - 12, PERK_OVERLAY_TOP),
            )
            return
        chip_keys = {
            index: item.key
            for index, (item, _rect) in enumerate(self._tray, start=self._tray_offset(buttons))
        }
        first = next((index for index, button in enumerate(buttons)
                      if button.variant == PERK_BADGE_VARIANT), len(buttons))
        badge_keys = {first + index: badge.key for index, (badge, _rect) in enumerate(self._badges)}
        # A badge that slides in under a resting mouse is not hovered until the mouse moves
        # onto it: only then may its rules hold the replay.
        hovered = chip_keys.get(hover_index) if hover_index is not None else None
        key = badge_keys.get(hover_index) if hover_index is not None else None
        if key is not None and self.pointer is not None and badges[key][1].collidepoint(self.pointer):
            hovered = key
        shown = self.perk_tip.update(hovered, chip_keys.get(focus_index, badge_keys.get(focus_index)))
        self.perk_tip.shown_key = shown
        if shown is None:
            return
        if shown in badges:
            self.perk_tip_rect = self._draw_badge_rules(surface, display, *badges[shown])
            return
        item, rect = by_key[shown]
        if isinstance(item, RivalCoach):
            self.perk_tip_rect = draw_boxes_below(surface, (item.box,), rect, PERK_OVERLAY_TOP)
            return
        self.perk_tip_rect = draw_tray_tooltip(surface, item, rect, PERK_OVERLAY_TOP)

    @staticmethod
    def _tray_offset(buttons: list[Button]) -> int:
        return next(
            (index for index, button in enumerate(buttons) if button.variant == PERK_CHIP_VARIANT),
            len(buttons),
        )

    def _draw_card_tooltip(
        self,
        surface: pygame.Surface,
        display: FootballMatchState,
        buttons: list[Button],
        focus_index: int,
        hover_index: int | None,
    ) -> None:
        """The hovered or keyboard-focused card's boxes, beside it in the hand's rows."""
        point = self.pointer
        cards = self.hand.hover_cards
        if self.interaction.dragging:
            self.card_tip.reset()
            return
        hovered = next((card.key for card in cards if (card.button == hover_index and hover_index is not None)
                        or (hover_index is None and point is not None and card.rect.collidepoint(point))), None)
        focused = next((card.key for card in cards if card.button == focus_index), None)
        if self.playback.blocking():  # a replay's hands are already past it: only the call in force
            cards = tuple(card for card in cards if card.in_force)
            hovered = hovered if hovered in {card.key for card in cards} else None
            focused = None
        shown = self.card_tip.update(hovered, focused)
        self.card_tip.shown_key = shown
        card = next((card for card in cards if card.key == shown), None)
        if card is None:
            return
        self.card_tip_rects = draw_card_boxes(
            surface, self.hand.hover_boxes(display, card), card.rect, area=HAND_RECT)
        self.card_tip_rect = self.card_tip_rects[0]
