"""The in-match screen: composes scoreboard, field, outcome strip, hands, piles, popups.

Rules stay in the controller. This module only reads controller state, replays
recorded events, and forwards the human's choices through ``MatchActions``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import pygame

from src.ui import pixel
from src.ui import frame_clock
from src.engine.football import FootballMatchState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballTeamSide,
)
from src.engine.football_run_state import (
    FootballGameControllerState,
    FootballRunPhase,
    FootballHumanDecision,
)
from src.ui.football_match_events import (
    Outcome, OutcomeEmphasis, bonus_owner, clock_note, offense_side, offensive_lead,
    outcome, why_line,
)
from src.ui.football_match_lines import latest_play_line
from src.ui.football_match_replay import (
    drive_chart_lines,
    kickoff_pending,
    period_banner,
    human_decided,
    replay_label,
    snapshot_state,
)
from src.ui.football_match_badges import (
    PERK_BADGE_VARIANT, Badge, BadgeTurns, perk_badges,
)
from src.ui.football_match_drive import (
    BOX_BUTTON_VARIANT, PAUSED_LABEL, READING_LABEL, REPLAY_PAUSE_LABEL, REPLAY_PAUSE_VARIANT,
    REPLAY_PLAY_LABEL, SKIP_DRIVE_LABEL, SKIP_FONT_SIZE, SKIP_LABEL, SKIP_VARIANT, ScoreSide,
    box_button_rect, draw_drive_box, draw_replay_pause, pause_button_rect, skip_button_rect,
)
from src.ui.football_match_field import FieldOverlay, draw_match_field
from src.ui.football_inspect import InspectState
from src.ui.football_lead_scene import rival_looks, team_looks
from src.ui.football_coin_toss import (
    TossPhase,
    TossView,
)
from src.ui.football_match_hand import RAISE, HandView
from src.ui.football_match_interaction import HandEvent, HandEventKind, MatchInteraction
from src.ui.football_match_outcome import (
    StripAction,
    StripCallbacks,
    decision_actions,
    draw_outcome_strip,
    draw_strip_button,
    prompt_lines,
    status_prompt,
)
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.football_ui_kit import draw_kit_button, match_font
from src.ui.style import (
    MATCH_CANVAS,
    MATCH_DANGER,
    MATCH_INK,
    RADIUS_8,
    RIPPLE_HEIGHT_SMALL,
    TEXT_14,
)
from src.ui.football_match_kick import (
    KICK_LABEL, KICK_POPUPS, KICK_VARIANT, draw_kick_button, kick_button_rect, kick_ready,
)
from src.ui.football_match_perks import (
    TrayPerk, draw_read_keys_panel, has_read_keys,
)
from src.ui.football_match_piles import draw_pile_panel
from src.ui.football_match_plate import moving_spans, result_plate
from src.ui.football_match_playback import EVENT_DURATION_MS, LINE_DRAW_MS, RESULT_SHOWN_MS, MatchPlayback
from src.ui.football_match_popups import (
    PopupState,
)
from src.ui.football_pause_menu import (
    PauseMenu, draw_pause_button,
)
from src.ui.football_match_scoreboard import draw_scoreboard
from src.ui.text import fit_text
from src.ui.football_ai_team_colors import opponent_colors
from src.ui.motion import CardMotion, MotionClock, TitleFlip
from src.ui.theme import Theme, readable_ink
from src.ui.widgets import Button
from src.ui.football_match_alerts import MatchAlertsMixin
from src.ui.football_match_layout import (
    FIELD_RECT,
    HAND_RECT,
    LEFT_PILES_RECT,
    MatchActions,
    PAUSE_RECT,
    RIGHT_PILES_RECT,
    SCOREBOARD_RECT,
    STRIP_RECT,
)
from src.ui.football_match_overlays import MatchOverlaysMixin




class FootballMatchScreen(MatchAlertsMixin, MatchOverlaysMixin):
    """Owns transient match UI state; recreated (via ``reset``) for each run."""

    def __init__(
        self,
        theme: Theme,
        small_font: pygame.font.Font,
        label_font: pygame.font.Font,
        clock: Callable[[], int] = frame_clock.now,
        pause_menu: PauseMenu | None = None,
    ) -> None:
        self.theme = theme
        self._small_font = small_font
        self._label_font = label_font
        self.clock = clock
        self.pause_menu = pause_menu or PauseMenu(clock)
        self.reset()

    def reset(self) -> None:
        self.playback = MatchPlayback()
        self.interaction = MatchInteraction()
        self.popup = PopupState()
        self.motion = MotionClock(lambda: self.clock())  # the hand's: a popup stops it
        self.title_flip = TitleFlip(MotionClock(lambda: self.clock()))  # the Depth Chart popup's
        self.hand = HandView(motion=CardMotion(self.motion, RIPPLE_HEIGHT_SMALL, RAISE))
        # Hover/focus tooltip for offense cards, after the shop's inspect delay.
        self.card_tip = InspectState(lambda: self.clock())
        self.card_tip_rect: pygame.Rect | None = None
        # The perk tray: hover tooltip (same delay) and the click/Enter rules popup.
        self.perk_tip = InspectState(lambda: self.clock())
        self.perk_tip_rect: pygame.Rect | None = None
        self.perk_popup_key: tuple[str, ...] | None = None
        self.perk_popup_rect: pygame.Rect | None = None
        self._tray: list[tuple[TrayPerk, pygame.Rect]] = []
        # This frame's perk badges, their time, and in how many turns they come.
        self._badges: list[tuple[Badge, pygame.Rect]] = []
        self.badge_turns = BadgeTurns()
        self._shown_state: tuple | None = None
        # What holds the replay still ("popup", the human's own "pause", or "perk" while a
        # perk's rules are open), and when it stopped.
        self._holds: set[str] = set()
        self._frozen_at: int | None = None
        self.read_keys_hidden = False
        self._popup_from_pause = False
        self._selectable_cards: list[Button] = []
        self.buttons: list[Button] = []
        self._match_events: tuple = ()
        # The KICK menu: shown this frame, the option picked for the YES/NO popup,
        # the open dropdown or popup panel (clicks outside it close it), and a
        # mouse-up to swallow after such an outside click.
        self.kick_shown = False
        self.kick_choice: FootballFourthDownAction | None = None
        self.kick_panel_rect: pygame.Rect | None = None
        self._swallow_mouse_up = False
        self.warning_rect: pygame.Rect | None = None
        # The COIN TOSS popup: the call whose spin is running (event index, start
        # time), rival-won results already closed (call indices), its own focus
        # and hover, the buttons drawn last frame, and the actions to call.
        self.toss_spin: tuple[int, int] | None = None
        self.toss_closed: set[int] = set()
        self.toss_focus = 0
        self.toss_hover: int | None = None
        self.toss_buttons: list[Button] = []
        self.toss: TossView | None = None
        self._toss_actions: MatchActions | None = None
        self._toss_match_key: tuple | None = None
        self.pause_menu.reset()

    def settle(self) -> None:
        """Leave the match for the menu: close popups and finish any replay."""
        self.close_perk_popup()
        self.close_popups()
        self.interaction.cancel_drag()
        self.pause_menu.reset()
        self._release_replay()
        if self.playback.blocking():
            # Any drive result box is skipped: resuming goes straight to the decision.
            self.playback.finish()
        self.badge_turns.restart()

    # -- state -------------------------------------------------------------------

    def holds_final_playback(self, state: FootballGameControllerState) -> bool:
        """Keep showing a finished match until its last events have replayed."""
        match = state.match
        if match is None or state.phase is FootballRunPhase.MATCH:
            return False
        if match.status is not FootballMatchStatus.COMPLETED:
            return False
        if self.playback.match_key != MatchPlayback._key(match):
            return False
        if not self.popup.open:
            self.playback.sync(match, self.play_time(), force_replay=True)
        return self.playback.blocking() or self.playback.target < len(match.match_events)

    def sync_playback(self, match: FootballMatchState) -> int:
        """Start or advance this frame's replay; returns the (frozen) time used.

        Idempotent within a frame, so callers can sync before drawing (one-time
        tips must know whether a replay is about to block input).
        """
        if not self.popup.open:
            if self.playback.match_key != MatchPlayback._key(match):
                self._release_replay()  # another match: nothing of this one's is paused
            self.playback.sync(
                match, self.play_time(), force_replay=match.status is FootballMatchStatus.COMPLETED
            )
            if self._holds and not self.playback.replaying:
                self._release_replay()  # nothing left to pause
        return self.play_time()

    def input_blocked(self) -> bool:
        return self.playback.blocking()

    def close_drive_box(self) -> None:
        """The result box's button: play the held possession change."""
        self.playback.release(self.clock(), self._match_events)

    def display_match(self, match: FootballMatchState) -> FootballMatchState:
        if self.playback.shown <= 0 or self.playback.match_key != MatchPlayback._key(match):
            return match
        return snapshot_state(match, self.playback.shown)

    # -- popups ------------------------------------------------------------------

    def play_time(self) -> int:
        """The time the plays follow: it stands still while anything holds the replay."""
        return self.clock() if self._frozen_at is None else self._frozen_at

    def _freeze(self, reason: str, at: int | None = None) -> None:
        """Hold the replay for ``reason``, from ``at`` (now by default)."""
        self._holds.add(reason)
        if self._frozen_at is None:
            self._frozen_at = self.clock() if at is None else at

    def _thaw(self, reason: str) -> None:
        """Stop holding it for ``reason``. Once nothing does, it goes on from the exact
        moment it stopped."""
        self._holds.discard(reason)
        if not self._holds and self._frozen_at is not None:
            self.playback.step_started += self.clock() - self._frozen_at
            self._frozen_at = None

    @property
    def replay_paused(self) -> bool:
        """The human paused the replay (the P key, or PAUSE on the field)."""
        return "pause" in self._holds

    def _this_play(self) -> int:
        """Now, but never past the play on screen: a hold must not let the next one in."""
        return min(self.clock(), self.playback.step_started + self.playback.step_ms - 1)

    def toggle_replay_pause(self) -> None:
        """Freeze the replay on the play on screen, or play on from that moment."""
        if self.replay_paused:
            self._thaw("pause")
        elif self.playback.replaying:
            self._freeze("pause", self._this_play())

    def _release_replay(self) -> None:
        self._thaw("pause")
        self._thaw("perk")

    def skip_replay(self) -> None:
        """SKIP, which ends a pause too."""
        self._release_replay()
        self.playback.skip()
        self.badge_turns.restart()

    def _hold_for_perk(self) -> None:
        """A perk's open rules hold the replay behind them; closing them lets it go on."""
        reading = self.perk_popup_key is not None or self.reading_badge
        if reading and self.playback.replaying and not self.popup.open:
            self._freeze("perk", self._this_play())
        elif not reading:
            self._thaw("perk")

    @property
    def reading_badge(self) -> bool:
        """The hovered (or keyboard-focused) badge's rules show."""
        return self.perk_tip_rect is not None and self.perk_tip.shown_key in {
            badge.key for badge, _rect in self._badges}

    # -- the perk tray's rules popup ----------------------------------------------

    # -- input -------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> HandEvent:
        if event.type == pygame.MOUSEMOTION:
            self.pointer = event.pos
        elif event.type == pygame.WINDOWLEAVE:
            self.pointer = None
        escape = event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
        perk_popup = self._handle_perk_popup_event(event)
        if perk_popup is not None:
            return perk_popup
        if not self.popup.open and self.perk_tip.handle_event(event):
            return HandEvent(HandEventKind.HANDLED)  # Esc hid a visible perk tooltip
        if not self.popup.open and self.card_tip.handle_event(event):
            return HandEvent(HandEventKind.HANDLED)  # Esc hid a visible card tooltip
        if self.popup.kind in KICK_POPUPS:
            kick = self._handle_kick_event(event)
            if kick is not None:
                return kick
        elif self._swallow_mouse_up and event.type == pygame.MOUSEBUTTONUP:
            self._swallow_mouse_up = False
            return HandEvent(HandEventKind.HANDLED)
        if self.popup.open:
            if escape:
                self.back_from_popup()
                return HandEvent(HandEventKind.HANDLED)
            if self.popup.handle_scroll(event):
                return HandEvent(HandEventKind.HANDLED)
            return HandEvent(HandEventKind.IGNORED)
        if self.playback.warning_open(self.clock()):
            warning = self._handle_warning_event(event)
            if warning is not None:
                return warning
        if self.toss is not None and not self.playback.blocking():
            return self._handle_toss_event(event)
        if escape:
            self.open_pause()
            return HandEvent(HandEventKind.HANDLED)
        if self.playback.box_open:
            if event.type == pygame.KEYDOWN and event.key in (
                pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE,
            ):
                self.close_drive_box()
                return HandEvent(HandEventKind.HANDLED)
        if self.playback.blocking():
            if event.type == pygame.KEYDOWN and event.key == pygame.K_s:
                if self.playback.replaying:
                    self.skip_replay()
                return HandEvent(HandEventKind.HANDLED)
            if event.type == pygame.KEYDOWN and event.key == pygame.K_p:
                self.toggle_replay_pause()
                return HandEvent(HandEventKind.HANDLED)
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                return HandEvent(HandEventKind.HANDLED)
            if event.type == pygame.MOUSEMOTION:
                self.interaction.pointer = event.pos
            return HandEvent(HandEventKind.IGNORED)
        if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
            self.read_keys_hidden = not self.read_keys_hidden  # show or hide Read Keys
            return HandEvent(HandEventKind.HANDLED)
        if event.type == pygame.KEYDOWN and event.key == pygame.K_k and self.kick_shown:
            self.open_kick_menu()
            return HandEvent(HandEventKind.HANDLED)
        if event.type == pygame.KEYDOWN and pygame.K_1 <= event.key <= pygame.K_9:
            index = event.key - pygame.K_1
            targets = self.shortcut_targets()
            if index < len(targets):
                targets[index].action()
                return HandEvent(HandEventKind.HANDLED)
        return self.interaction.handle_event(event)

    def shortcut_targets(self) -> list[Button]:
        """Number keys 1-9: outcome-strip buttons first, then playable cards and fallbacks."""
        strip = [button for button in self.buttons if button.variant.startswith("strip")]
        cards = [button for button in self._selectable_cards if button.enabled]
        return strip + cards

    # -- drawing -----------------------------------------------------------------

    def draw(
        self,
        surface: pygame.Surface,
        state: FootballGameControllerState,
        actions: MatchActions,
        *,
        focus_index: int,
        hover_index: int | None,
        pressed_index: int | None,
        error: str | None,
    ) -> list[Button]:
        match = state.match
        if match is None:
            raise RuntimeError("The controller did not provide an active match state.")
        now = self.sync_playback(match)
        self._match_events = match.match_events
        self._toss_actions = actions
        self.update_toss(state)
        playback = self.playback
        box_open = playback.box_open
        display = self.display_match(match)
        if self.toss is not None and self.toss.phase is TossPhase.SPIN:
            # The coin is still in the air: show the field as it was before the
            # toss, so nothing (who has the ball) gives the result away.
            display = replace(
                display, possession=FootballTeamSide.TEAM_A, down=1, yards_to_go=10.0,
                offense_field_position=75.0 if display.period >= 3 else 25.0,
                awaited_action=FootballAwaitedAction.COIN_TOSS,
                current_drive_defensive_scheme=None, conversion_team=None,
            )
        kicking_next = (
            kickoff_pending(match, self.playback.shown)
            if self.playback.match_key == MatchPlayback._key(match)
            and display.conversion_team is None
            else None
        )
        blocked = self.playback.blocking()
        if blocked or self.popup.open:
            self.interaction.cancel_drag()

        surface.fill(MATCH_CANVAS)  # plain gray: the field is the only green
        opponent = opponent_colors(state.opponent_team)
        own = team_looks(match.team_a.players, state.player_appearances)
        rival = rival_looks(match.team_b.players, opponent)
        opponent_hand_rect = draw_scoreboard(
            surface, SCOREBOARD_RECT, display, self.theme,
            game_number=state.game_number, wins=state.wins, losses=state.losses,
            kickoff_next=kicking_next is not None, opponent=opponent,
        )

        events = display.match_events
        latest = latest_play_line(events)
        line = latest[1] if latest is not None else None
        plate = None
        if latest is not None:
            index = latest[0]
            told = self._told(match, index)
            lead = offensive_lead(events[index], told)
            offense = offense_side(events[index], events[index - 1] if index else None)
            looks = own if offense is FootballTeamSide.TEAM_A else rival
            plate = result_plate(told, latest[1].tip, POSITION_SHORT[lead] if lead else None, looks.get(lead))
        line_is_current = latest is not None and latest[0] >= playback.current_step_start()
        if plate is not None and line_is_current:
            # A replayed play never ends with its banner half closed.
            plate = replace(plate, stay_ms=max(plate.stay_ms, playback.step_ms - LINE_DRAW_MS))
        chart: tuple = ()
        chart_slots = 0
        chart_mode = playback.chart_visible and playback.match_key == MatchPlayback._key(match)
        if chart_mode:
            # The drive chart: every play of the rival's drive, then the released
            # possession change joining its bottom while it animates.
            assert playback.drive is not None
            start, end = playback.chart_range()
            chart = drive_chart_lines(match.match_events, start, end)
            drive = playback.drive
            # The held possession change keeps a row of its own below the drive.
            held = drive_chart_lines(match.match_events, drive.hold, drive.end)[:1]
            chart_slots = len(drive_chart_lines(match.match_events, start, drive.hold)) + len(held)
            joins = (
                playback.released and latest is not None and latest[0] >= playback.drive.hold
                and line_is_current
            )
            if not joins:
                line, line_is_current, plate = None, False, None  # the old rows have no plate
            elif not line.drawn:
                line = None  # no gain: a plate, and no row
            elif chart:
                chart, line = chart[:-1], chart[-1]
        elapsed = max(0, now - self.playback.step_started)
        self._match_flash = line_is_current and line is not None and line.flash_end_zone is not None
        banner = None
        if events and elapsed < playback.step_ms + self.BANNER_EXTRA_MS and not self.toss_showing():
            banner = period_banner(events[-1], events[-2] if len(events) > 1 else None)
            if banner is None and len(events) > 1 and isinstance(
                events[-1].action, DefensiveSchemeAction
            ):
                # A rival defense call that follows an overtime round's start (or
                # the toss choice) at once: the round's banner still shows.
                banner = period_banner(events[-2], events[-3] if len(events) > 2 else None)
            if banner == "FINAL" and match.status is not FootballMatchStatus.COMPLETED:
                banner = None
        skip_label = SKIP_DRIVE_LABEL if playback.rival_drive_replay else SKIP_LABEL
        skip_rect = skip_button_rect(FIELD_RECT, skip_label)
        pause_rect = pause_button_rect(FIELD_RECT, skip_label)
        overlay = FieldOverlay(
            line=line,
            line_progress=self.playback.line_progress(now) if line_is_current else 1.0,
            flash_elapsed_ms=elapsed if line_is_current else None,
            banner=banner,
            drop_hint=self.interaction.dragging and not blocked,
            chart=chart,
            chart_mode=chart_mode,
            chart_slots=chart_slots,
            plate=plate,
            plate_elapsed_ms=elapsed if line_is_current else None,
            # On the drive chart the plate keeps clear of them even once they are gone.
            buttons=(skip_rect, pause_rect) if playback.replaying or chart_mode else (),
        )
        if pixel.touches(surface, FIELD_RECT):  # not when only the hand ripples
            draw_match_field(
                surface, FIELD_RECT, display, self.theme.primary, overlay,
                human_scheme_highlight=True, kickoff_pending=kicking_next is not None,
                opponent=opponent,
                opponent_short=(
                    state.opponent_team.abbreviation if state.opponent_team is not None else None
                ),
            )
        decision = state.human_decision
        if not blocked and not self.popup.open:
            if (
                decision is FootballHumanDecision.DEFENSIVE_SCHEME
                and has_read_keys(match)
                and not self.read_keys_hidden
            ):
                draw_read_keys_panel(surface, FIELD_RECT, match, rival)

        callbacks = StripCallbacks(
            actions.fourth_down, actions.conversion, actions.challenge, actions.challenge_touchdown,
        )
        if self.popup.kind in KICK_POPUPS and (blocked or not kick_ready(state)):
            self.close_popups()  # the decision moved on (or a replay started)
        self.kick_shown = (
            not blocked and kick_ready(state)
            and (not self.popup.open or self.popup.kind in KICK_POPUPS)
        )
        if blocked:
            prompt = ""
            strip_actions: list[StripAction] = []
            playback_label = replay_label(
                match.match_events, self.playback.shown
            ) if playback.replaying and playback.step_first is None else None
            if self.replay_paused:
                playback_label = PAUSED_LABEL
            elif "perk" in self._holds:
                playback_label = READING_LABEL
        else:
            prompt, strip_actions = decision_actions(state, callbacks)
            prompt = prompt or status_prompt(state)
            if self.toss is not None and self.toss.phase is TossPhase.SPIN:
                prompt = ""  # the prompt would give the result away mid-spin
            playback_label = None
        sub_lines = () if blocked else prompt_lines(state)
        # A released possession change names itself while it animates, not the
        # scheme call recorded after it.
        told = (
            playback.step_first
            if playback.replaying and playback.step_first is not None else len(events) - 1
        )
        spinning = self.toss is not None and self.toss.phase is TossPhase.SPIN
        current_outcome = None if spinning or not events else self._told(match, told)
        # The drive result box hides the badges of the drive's last play.
        badges = () if box_open else perk_badges(
            current_outcome, match, state.player_appearances, opponent)
        if badges:
            self.badge_turns.update(
                (playback.match_key, told), elapsed, self.clock(),
                quick=playback.replaying or not human_decided(events, told),
                length=playback.step_ms if playback.replaying else 0,
                paused=self.replay_paused,
                running=self._holds <= {"pause"} and not self._badge_open(),
            )
        kick_rect = kick_button_rect(STRIP_RECT)
        reserve = STRIP_RECT.right - kick_rect.left - 10 if self.kick_shown else 0
        # An open one-time tip takes the headline's place; the strip sets where it ends.
        self.strip_tip_rect = (
            pygame.Rect(STRIP_RECT.left + 8, STRIP_RECT.top + 4, 0, STRIP_RECT.height - 8)
            if self.suppress_card_tip and not self.popup.open and not self.toss_showing() else None
        )
        strip = draw_outcome_strip(
            surface, STRIP_RECT, current_outcome, prompt=prompt, actions=strip_actions,
            playback_label=playback_label, elapsed_ms=elapsed, sub_lines=sub_lines,
            reserve_right=reserve, tip=self.strip_tip_rect, badges=badges,
            badge_turns=self.badge_turns,
            paused=bool(self._holds & {"pause", "perk"}),
        )
        self._badges = strip.badges
        buttons: list[Button] = [
            Button(action.label, action.callback, rect, enabled=action.enabled, variant=action.variant)
            for action, rect in zip(strip_actions, strip.buttons)
        ]
        if playback.replaying:
            buttons.append(Button(skip_label, self.skip_replay, skip_rect, variant=SKIP_VARIANT))
            buttons.append(Button(
                REPLAY_PLAY_LABEL if self.replay_paused else REPLAY_PAUSE_LABEL,
                self.toggle_replay_pause, pause_rect, variant=REPLAY_PAUSE_VARIANT,
                role="go" if self.replay_paused else "back"))
        if box_open:
            assert playback.drive is not None
            # The box's button and PAUSE are the only actions while it shows.
            buttons.append(Button(playback.drive.button, self.close_drive_box,
                                  box_button_rect(FIELD_RECT), variant=BOX_BUTTON_VARIANT))
        under_focus = -1 if box_open else focus_index
        under_hover = None if box_open else hover_index
        under_pressed = None if box_open else pressed_index
        live_offset = len(buttons)

        self.interaction.play_areas = (FIELD_RECT, STRIP_RECT)
        self.motion.hold("popup", self.popup.open or self.perk_popup_key is not None)
        self.hand.looks = own
        hand_buttons = self.hand.draw(
            surface, HAND_RECT, state, display, self.interaction,
            input_blocked=blocked,
            focus_index=under_focus, hover_index=under_hover, pressed_index=under_pressed,
            button_offset=len(buttons),
            choose_card=actions.play_card,
            choose_fallback=actions.fallback,
            now=self.clock(),
            # The ripple runs only while the game waits for a card.
            ripple=self.toss is None and not playback.warning_open(now),
            hover_point=self.pointer if not self.popup.open else None,
        )
        self._selectable_cards = [
            button for button in hand_buttons if button.variant in ("hand-card", "hand-fallback")
        ]
        buttons.extend(hand_buttons)
        buttons.extend(self._draw_tray(surface, display, len(buttons), under_focus, under_hover))
        if self.kick_shown:
            # After the cards, so default focus and Enter still go to the hand.
            buttons.append(Button(KICK_LABEL, self.toggle_kick_menu, kick_rect, variant=KICK_VARIANT))

        offense_deck, defense_deck = match.team_a_offense_deck, match.team_a_defense_deck
        assert offense_deck is not None and defense_deck is not None
        initial = (match.team_a.team_name.strip()[:1] or "?").upper()
        for rect, deck, offensive in (
            (LEFT_PILES_RECT, offense_deck, True),
            (RIGHT_PILES_RECT, defense_deck, False),
        ):
            buttons.extend(
                draw_pile_panel(
                    surface, rect, deck, offensive=offensive,
                    back_color=self.theme.primary, back_ink=readable_ink(self.theme.primary),
                    initial=initial, focus_index=under_focus, hover_index=under_hover,
                    button_offset=len(buttons), open_pile=self.open_pile, enabled=not box_open,
                    looks=own,
                )
            )
        if box_open:
            buttons = buttons[:live_offset]
        buttons.append(Button("PAUSE", self.open_pause, PAUSE_RECT, variant="match-pause"))
        buttons.extend(self._badge_buttons())  # last: they come and go with their turns

        for index, button in enumerate(buttons):
            if button.variant.startswith("strip"):
                shortcut = index + 1 if not blocked else None
                draw_strip_button(
                    surface, button, shortcut=shortcut, focused=focus_index == index,
                    hovered=hover_index == index, pressed=pressed_index == index,
                )
            elif button.variant == "match-pause":
                draw_pause_button(
                    surface, button, focused=focus_index == index,
                    hovered=hover_index == index, pressed=pressed_index == index,
                )
            elif button.variant == KICK_VARIANT:
                draw_kick_button(
                    surface, button, focused=focus_index == index and not self.popup.open,
                    hovered=hover_index == index and not self.popup.open,
                    pressed=pressed_index == index and not self.popup.open,
                    open_=self.popup.kind in KICK_POPUPS,
                )
            elif button.variant == SKIP_VARIANT:
                draw_kit_button(
                    surface, button, focused=focus_index == index, hovered=hover_index == index,
                    pressed=pressed_index == index, font_size=SKIP_FONT_SIZE,
                )
            elif button.variant == REPLAY_PAUSE_VARIANT:
                draw_replay_pause(
                    surface, button, focused=focus_index == index, hovered=hover_index == index,
                    pressed=pressed_index == index,
                )
            elif button.variant == PERK_BADGE_VARIANT and focus_index == index:
                pixel.focus_ring(surface, button.rect)
            elif button.variant == BOX_BUTTON_VARIANT:
                assert playback.drive is not None
                draw_drive_box(
                    surface, FIELD_RECT, playback.drive,
                    ScoreSide(match.team_a.team_name, display.team_a_score,
                              self.theme.primary, self.theme.secondary),
                    ScoreSide(match.team_b.team_name, display.team_b_score,
                              opponent.primary, opponent.secondary),
                    focused=focus_index == index, hovered=hover_index == index,
                    pressed=pressed_index == index,
                )
        if blocked:
            self._dim_hands_and_piles(surface, opponent_hand_rect)
        if error:
            self._draw_error(surface, error)
        self.card_tip_rect = None
        self.card_tip_rects = ()
        if not box_open and not self.popup.open and not self.suppress_card_tip:
            self._draw_card_tooltip(surface, display, buttons, focus_index, hover_index)
        else:
            self.card_tip.reset()
        if box_open:
            self.perk_tip.reset()
        else:
            self._draw_perk_overlays(surface, display, buttons, focus_index, hover_index)

        self._hold_for_perk()
        self.warning_rect = None
        self.title_flip.visit(self.popup.kind)
        if self.popup.open:
            buttons = self._draw_popup(surface, state, display, focus_index, hover_index, pressed_index, actions)
        elif playback.warning_open(now) and playback.match_key == MatchPlayback._key(match):
            buttons = self._draw_warning(surface, match, hover_index, pressed_index)
        elif self.toss is not None and not blocked:
            buttons = self._draw_toss(surface, state)
        self.buttons = buttons
        self._request_frames(now, current_outcome, plate if line_is_current else None,
                             line_is_current, banner, strip.turns if badges else 0)
        return buttons

    def shown_state(self, state: FootballGameControllerState,
                    display: FootballMatchState) -> FootballGameControllerState:
        """``state`` as far as the replay has shown it (the Depth Chart's energy would
        otherwise tell how long the rival's drive is)."""
        if display is state.match or not self.playback.blocking():
            return state
        key = (state, self.playback.shown)
        if self._shown_state is None or self._shown_state[0][0] is not state \
                or self._shown_state[0][1] != key[1]:
            self._shown_state = (key, replace(state, match=display))
        return self._shown_state[1]

    @staticmethod
    def _told(match: FootballMatchState, index: int) -> Outcome:
        """What the field and the box say about ``match_events[index]``."""
        events = match.match_events
        return outcome(events[index], events[index - 1] if index > 0 else None,
                       match.team_a.team_name, match.team_b.team_name,
                       why=why_line(match, index), clock=clock_note(match, index),
                       owner=bonus_owner(match, index))

    def _badge_open(self) -> bool:
        """A badge's rules are open: the badges stand still, so it can be read."""
        keys = {badge.key for badge, _rect in self._badges}
        return self.perk_popup_key in keys or self.reading_badge

    BANNER_EXTRA_MS = 300  # a period's banner outlasts its play by this

    def _request_frames(self, now: int, told: Outcome | None, plate, line_moves: bool,
                        banner: str | None, turns: int) -> None:
        """Ask the run loop for more frames only while something here moves, and only over
        the area that does (frame_clock.py); a settled or paused match draws nothing."""
        if self.toss is not None and self.toss.phase is TossPhase.SPIN:
            frame_clock.keep_drawing()  # the coin spins on under a popup, too
        if self.popup.open:
            return  # the replay clock is frozen under a popup
        if turns and not self._badge_open() and self._holds <= {"pause"}:
            change = self.badge_turns.next_change(turns)
            if change is not None:
                self._wake_for(change, STRIP_RECT)
        if self._holds:
            return
        playback = self.playback
        elapsed = max(0, now - playback.step_started)
        # The next step, or the 2:00 popup, changes the whole screen.
        if playback.replaying:
            frame_clock.wake_in(playback.step_ms - elapsed)
        elif playback.warning_reached and elapsed < RESULT_SHOWN_MS:
            frame_clock.wake_in(RESULT_SHOWN_MS - elapsed)
        field: list[tuple[int, int]] = []
        strip: list[tuple[int, int]] = []
        if line_moves:
            field.append((0, LINE_DRAW_MS))
            field.extend(moving_spans(plate) if plate is not None else ())
            if self._match_flash:
                field.append((LINE_DRAW_MS, EVENT_DURATION_MS))
        if banner is not None:
            ends = playback.step_ms + self.BANNER_EXTRA_MS
            field.append((ends, ends))
        if told is not None and told.emphasis is not OutcomeEmphasis.NORMAL:
            strip.append((0, EVENT_DURATION_MS))
        for spans, area in ((field, FIELD_RECT), (strip, STRIP_RECT)):
            waits = [max(0, start - elapsed) for start, end in spans if elapsed < max(end, start)]
            if waits:
                self._wake_for(min(waits), area)

    @staticmethod
    def _wake_for(ms: int, area: pygame.Rect) -> None:
        if frame_clock.visible():
            frame_clock.wake_at(frame_clock.now() + ms, settle=False, area=area)

    _match_flash = False  # this frame's play lights up an end zone
    pointer: tuple[int, int] | None = None  # the mouse, for cards that aren't buttons
    card_tip_rects: tuple[pygame.Rect, ...] = ()  # this frame's hover boxes
    suppress_card_tip = False  # set while a one-time tip occupies the strip
    strip_tip_rect: pygame.Rect | None = None  # this frame's place for that tip

    @staticmethod
    def _dim_hands_and_piles(surface: pygame.Surface, opponent_hand: pygame.Rect) -> None:
        """Events carry no deck snapshots, so mid-replay hands, piles, and opponent
        counts already show the post-replay state; dim them until the replay ends."""
        for area, alpha in (
            (HAND_RECT, 120), (LEFT_PILES_RECT, 110), (RIGHT_PILES_RECT, 110),
            (opponent_hand.inflate(6, 6), 130),
        ):
            veil = pygame.Surface(area.size, pygame.SRCALPHA)
            veil.fill((*MATCH_CANVAS[:3], alpha))
            surface.blit(veil, area.topleft)

    @staticmethod
    def _draw_error(surface: pygame.Surface, message: str) -> None:
        font = match_font(TEXT_14)
        text = fit_text(f"CHECK: {message}", font, HAND_RECT.width - 40)
        rendered = font.render(text, True, MATCH_INK)
        plate = rendered.get_rect().inflate(24, 10)
        plate.midtop = (HAND_RECT.centerx, STRIP_RECT.bottom - 4)
        pixel.rect(surface, MATCH_DANGER, plate, border_radius=RADIUS_8)
        surface.blit(rendered, rendered.get_rect(center=plate.center))


