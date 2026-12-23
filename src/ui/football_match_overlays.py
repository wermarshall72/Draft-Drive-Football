"""The match screen's overlays: pause, Depth Chart, Play Log, and pile popups, the kick menu, the
perk tray, and card tooltips."""

from __future__ import annotations

import pygame

from src.engine.football import FootballMatchState
from src.engine.football_enums import FootballFourthDownAction
from src.engine.football_run_state import FootballGameControllerState
from src.ui import pixel
from src.ui.football_card_faces import upgrade_sentences
from src.ui.football_match_interaction import HandEvent, HandEventKind
from src.ui.football_match_kick import (
    KICK_CONFIRM,
    KICK_MENU,
    draw_kick_confirm,
    draw_kick_menu,
    kick_button_rect,
)
from src.ui.football_match_layout import (
    PERK_CHIP_VARIANT,
    PERK_OVERLAY_TOP,
    PERK_TRAY_RECT,
    HAND_RECT,
    STRIP_RECT,
    MatchActions,
)
from src.ui.football_match_perks import (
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
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.ui.football_ui_kit import fitted, fit_wrapped, blit_text, draw_popup_button, plain_font
from src.ui.text import wrap_text_lines
from src.ui.style import (
    MATCH_FOCUS,
    TEXT_16,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_TEXT,
    TEXT_13,
)
from src.ui.football_card_tags import card_title, effect_text
from src.ui.widgets import Button

TOOLTIP_FONT_SIZE = TEXT_13


TOOLTIP_WIDTH = 236
TOOLTIP_PAD = 8
TOOLTIP_STEP = 14  # narrow-font lines (its capitals are 10 pixels tall)


def tooltip_content(
    lines: tuple[str, ...], title: str | None, body: str | None, width: int, height: int,
) -> tuple[pygame.font.Font, list[str], list[str], list[str]]:
    """(title font, title lines, body lines, stat lines) that fit ``height``.

    The card's name, what it does, and the last line ("Rival call: secret") always
    stay; when the box would be too tall the stat lines go first, from the end (the
    perk and energy lines, then the clock, the risk, and the yards)."""
    title_font = plain_font(TEXT_16)
    title_lines: list[str] = []
    if title:
        title_font, title_lines = fit_wrapped(title.upper(), width, (TEXT_16, TEXT_13), 2)
        title_lines = list(title_lines)
    narrow = plain_font(TOOLTIP_FONT_SIZE, False)
    body_lines = list(wrap_text_lines(body, narrow, width)) if body else []
    stats, last = list(lines[:-1]), list(lines[-1:])

    def needed() -> int:
        top = len(title_lines) * (title_font.get_height() - 1)
        return (2 * TOOLTIP_PAD + top + (4 if title_lines else 0)
                + (len(body_lines) * TOOLTIP_STEP + 4 if body_lines else 0)
                + (len(stats) + len(last)) * TOOLTIP_STEP)

    while stats and needed() > height:
        stats.pop()
    return title_font, title_lines, body_lines, stats + last


def draw_card_tooltip(
    surface: pygame.Surface,
    lines: tuple[str, ...],
    anchor: pygame.Rect,
    *,
    right_limit: int = 1272,
    title: str | None = None,
    body: str | None = None,
    area: pygame.Rect = HAND_RECT,
) -> pygame.Rect:
    """A small tooltip beside the hovered card: the name, what the card does, the
    estimate lines, and the muted last line (the rival's call is secret).

    It sits to the right of the card (the left when there is no room), inside the
    hand's rows: its top never rises above the hand (``area``), so it never covers
    the outcome strip, and it never takes clicks."""
    width = TOOLTIP_WIDTH
    inner = width - 2 * TOOLTIP_PAD
    title_font, title_lines, body_lines, stat_lines = tooltip_content(
        lines, title, body, inner, area.height)
    narrow = plain_font(TOOLTIP_FONT_SIZE, False)
    height = (2 * TOOLTIP_PAD + len(title_lines) * (title_font.get_height() - 1)
              + (4 if title_lines else 0) + (len(body_lines) * TOOLTIP_STEP + 4 if body_lines else 0)
              + len(stat_lines) * TOOLTIP_STEP)
    rect = pygame.Rect(0, 0, width, height)
    rect.left = anchor.right + 8
    if rect.right > right_limit:
        rect.right = anchor.left - 8
    rect.left = max(rect.left, 4)
    rect.bottom = min(anchor.bottom, area.bottom)
    rect.top = max(rect.top, area.top)
    pixel.small_panel(surface, rect, MATCH_PANEL_DEEP, MATCH_PANEL_EDGE)
    x, y = rect.left + TOOLTIP_PAD, rect.top + TOOLTIP_PAD
    box = rect.inflate(-TOOLTIP_PAD, 0)
    for line in title_lines:
        blit_text(surface, title_font, line, MATCH_FOCUS, box, topleft=(x, y))
        y += title_font.get_height() - 1
    y += 4 if title_lines else 0
    for line in body_lines:
        blit_text(surface, narrow, line, MATCH_TEXT, box, topleft=(x, y - 3))
        y += TOOLTIP_STEP
    y += 4 if body_lines else 0
    last = len(stat_lines) - 1
    for index, line in enumerate(stat_lines):
        blit_text(surface, *fitted(narrow, line, inner), MATCH_MUTED if index == last else MATCH_TEXT,
                  box, topleft=(x, y - 3))
        y += TOOLTIP_STEP
    return rect


class MatchOverlaysMixin:
    """Popups, the kick menu, the perk tray, and tooltips for ``FootballMatchScreen``."""

    def toggle_perk_popup(self, key: tuple[str, str]) -> None:
        """Open a chip's rules popup, or close it when that chip's popup is open."""
        self.perk_popup_key = None if self.perk_popup_key == key else key
        self.perk_tip.reset()

    def close_perk_popup(self) -> None:
        self.perk_popup_key = None
        self.perk_popup_rect = None

    def _handle_perk_popup_event(self, event: pygame.event.Event) -> HandEvent | None:
        """While the rules popup is open it takes every key but Tab and every click.

        Esc, Enter, and Space close it; a click on a chip switches to (or closes)
        that chip's popup; any other click closes it. Nothing reaches the hand or
        strip, so the popup never makes a match decision or advances a replay.
        """
        if self.perk_popup_key is None or self.popup.open:
            return None
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_TAB:
                return None
            if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.close_perk_popup()
            return HandEvent(HandEventKind.HANDLED)
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button != 1:
                return HandEvent(HandEventKind.HANDLED)
            chip = next((item for item, rect in self._tray if rect.collidepoint(event.pos)), None)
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
        self._freeze()
        self.interaction.cancel_drag()
        self.pause_menu.leave_audio()
        self.popup.show(PAUSE)
        self._popup_from_pause = False

    def open_depth_chart(self) -> None:
        self.close_perk_popup()
        self._freeze()
        self.pause_menu.cancel_quit()
        self._popup_from_pause = self.popup.kind == PAUSE
        self.popup.show(DEPTH)

    def open_play_log(self) -> None:
        self.close_perk_popup()
        self._freeze()
        self.pause_menu.cancel_quit()
        self._popup_from_pause = self.popup.kind == PAUSE
        self.popup.show(LOG)

    def open_pile(self, pile_id: str) -> None:
        self.close_perk_popup()
        self._freeze()
        self.interaction.cancel_drag()
        self._popup_from_pause = False
        self.popup.show(PILE, pile_id)

    def open_kick_menu(self) -> None:
        """The KICK dropdown; while it or its YES/NO popup is open no card can be played."""
        self.close_perk_popup()
        self._freeze()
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
        self.pause_menu.leave_audio()
        self.popup.close()
        self._popup_from_pause = False
        self._thaw()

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
                extra=(MenuEntry(DEPTH_CHART, self.open_depth_chart),
                       MenuEntry(PLAY_LOG, self.open_play_log)),
            )
            return draw_pause_menu(
                surface, self.pause_menu, entries, focus_index=focus_index,
                hover_index=hover_index, pressed_index=pressed_index,
            )
        elif kind == DEPTH:
            buttons = draw_depth_popup(
                surface, state, self.theme, self._small_font, self._label_font,
                self.popup, self.back_from_popup,
            )
            for index, button in enumerate(buttons):
                button.focused = focus_index == index
                button.draw(surface, self._label_font, self.theme,
                            hovered=hover_index == index, pressed=pressed_index == index)
            return buttons
        elif kind == LOG:
            buttons = draw_log_popup(surface, display, self.popup, self.back_from_popup)
        else:
            buttons = draw_pile_popup(surface, match, self.popup, self.back_from_popup)
        for index, button in enumerate(buttons):
            draw_popup_button(surface, button, focused=focus_index == index,
                              hovered=hover_index == index, pressed=pressed_index == index)
        return buttons

    def _draw_tray(
        self, surface: pygame.Surface, display: FootballMatchState, offset: int,
        focus_index: int, hover_index: int | None,
    ) -> list[Button]:
        """The perk chips, focusable right after the hand; each opens its rules popup."""
        def local(index: int | None) -> int | None:
            return index - offset if index is not None and index >= offset else None

        keys = [item.key for item in tray_perks(display)]
        if self.perk_popup_key is not None and self.perk_popup_key not in keys:
            self.close_perk_popup()
        open_index = keys.index(self.perk_popup_key) if self.perk_popup_key in keys else None
        self._tray = draw_perk_tray(
            surface, PERK_TRAY_RECT, display,
            focused=local(focus_index), hovered=local(hover_index), open_index=open_index,
        )
        return [
            Button(f"PERK {item.perk.name.upper()}", lambda key=item.key: self.toggle_perk_popup(key),
                   rect, variant=PERK_CHIP_VARIANT)
            for item, rect in self._tray
        ]

    def _draw_perk_overlays(
        self, surface: pygame.Surface, display: FootballMatchState, buttons: list[Button],
        focus_index: int, hover_index: int | None,
    ) -> None:
        """The tray's open rules popup, or its hover tooltip, just under the scoreboard."""
        self.perk_tip_rect = None
        self.perk_popup_rect = None
        if self.popup.open or not self._tray:
            self.perk_tip.reset()
            return
        by_key = {item.key: (item, rect) for item, rect in self._tray}
        if self.perk_popup_key is not None:
            self.perk_tip.reset()
            item, rect = by_key[self.perk_popup_key]
            self.perk_popup_rect = draw_perk_popup(
                surface, item, display, (rect.left - 12, PERK_OVERLAY_TOP),
            )
            return
        chip_keys = {
            index: item.key
            for index, (item, _rect) in enumerate(self._tray, start=self._tray_offset(buttons))
        }
        shown = self.perk_tip.update(
            chip_keys.get(hover_index) if hover_index is not None else None,
            chip_keys.get(focus_index),
        )
        self.perk_tip.shown_key = shown
        if shown is None:
            return
        item, rect = by_key[shown]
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
        targets = self.hand.tooltip_targets or {}

        def key(index: int | None):
            target = targets.get(index) if index is not None else None
            return target[0] if target is not None else None

        shown = self.card_tip.update(key(hover_index), key(focus_index))
        self.card_tip.shown_key = shown
        if shown is None:
            return
        copy_id, card_id, anchor = next(
            target for target in targets.values() if target[0] == shown
        )
        lines = self.hand.card_tooltip(display, card_id, copy_id)
        if not lines:
            return
        definition = OFFENSIVE_PLAY_CATALOG[card_id]
        effect = effect_text(definition)  # a plan step 22D card's effect, one sentence
        copy = self.hand.hand_copy(display, copy_id)
        # Plan step 22G: one sentence for each of the copy's card upgrades.
        body = " ".join((definition.description, *((effect,) if effect else ()),
                         *upgrade_sentences(copy.upgrades if copy is not None else ())))
        self.card_tip_rect = draw_card_tooltip(
            surface, lines, anchor, right_limit=surface.get_width() - 8,
            title=card_title(definition), body=body,
        )
