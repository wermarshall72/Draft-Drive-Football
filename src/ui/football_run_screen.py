from collections.abc import Callable

import pygame

from src.ui.style import (
    RIPPLE_HEIGHT_SMALL,
    RUN_SCREEN_CANVAS,
)
from src.ui import frame_clock, pixel
from src.engine.football_controller import FootballGameController
from src.engine.football_run_state import (
    FootballGameControllerState,
    FootballHumanDecision,
    FootballRunPhase,
)
from src.engine.football_playoffs import game_label
from src.engine.football_shop_models import FootballShopSection
from src import playtest_recorder as playtest
from src.ui.collection_items import owned_marks
from src.ui.football_champion import FootballChampionView
from src.ui.football_playoff_bracket import FootballPlayoffBracketView
from src.ui.football_result import FootballResultView
from src.ui.football_review_view import FootballReviewView
from src.ui.football_shop_header import PAUSE_RECT as SHOP_PAUSE_RECT, paint_pause
from src.ui.football_shop_view import NOTE_RECT as SHOP_NOTE_RECT, FootballShopView
from src.ui.football_player_draft_view import FootballPlayerDraftView
from src.ui.football_coach_view import CARD_VARIANT, HIRE_VARIANT, RAISE, FootballCoachView
from src.ui.football_match_screen import FootballMatchScreen
from src.ui.football_draft_interaction import PlayerInspection, StaffPicks
from src.ui.football_shop_review import ShopReviewInteraction
from src.ui.football_pause_menu import (
    PauseMenu, draw_pause_audio, draw_pause_button, draw_pause_menu,
)
from src.ui.football_tips import (
    TIP_SHOP, TipState,
)
from src.ui.motion import CardMotion, MotionClock, TitleFlip
from src.ui.football_ui_kit import PaintedButton, draw_message_banner, turf_field
from src.ui.layout import Layout
from src.ui.run_tracker import TRACKER_SIZE, draw_run_tracker
from src.ui.screens import Navigate, Quit, Screen
from src.ui.theme import Theme
from src.ui.widgets import Button, draw_text
from src.ui.football_run_match import RunMatchMixin

RESULT_PHASES = frozenset({
    FootballRunPhase.READY_FOR_NEXT_GAME,
    FootballRunPhase.FIRED,
    FootballRunPhase.ELIMINATED,
    FootballRunPhase.CHAMPION,
})
# A run in one of these phases is over: it cannot be paused or resumed.
ENDED_PHASES = frozenset({
    FootballRunPhase.FIRED, FootballRunPhase.ELIMINATED, FootballRunPhase.CHAMPION,
})
PAUSE_LABEL = "PAUSE"
RUN_PAUSE_VARIANT = "run-pause"
# Coach selection and the player draft show choice errors in the header, between the
# title and PAUSE.
COACH_ERROR_RECT = pygame.Rect(640, 18, 484, 52)
# A failed save shows this small banner at the top of the run for a few seconds.
SAVE_NOTICE_RECT = pygame.Rect(430, 4, 480, 30)
SAVE_NOTICE_MS = 6000
# One-time tips: the shop's header message spot, and the left of the match strip.
TRACKER_POS = (1120 - TRACKER_SIZE[0], 14)  # left of the PAUSE button
SHOP_TIP_RECT = SHOP_NOTE_RECT  # the bottom bar's hint spot


class FootballRunScreen(RunMatchMixin, Screen):
    """Render the current immutable controller state and submit human choices."""

    def __init__(
        self,
        theme: Theme,
        team_name: str,
        navigate: Navigate,
        quit_application: Quit,
        *,
        clock: Callable[[], int] = frame_clock.now,
        on_run_discarded: Callable[[], None] = lambda: None,
        on_save_point: Callable[[], None] = lambda: None,
        on_decision: Callable[
            [FootballGameControllerState, FootballGameControllerState], None
        ] = lambda _old, _new: None,
        tips: TipState | None = None,
    ) -> None:
        super().__init__(theme, navigate, quit_application)
        # One-time tips; the application loads and saves which ones were seen.
        self.tips = tips or TipState()
        self.team_name = team_name
        self.controller: FootballGameController | None = None
        self.state: FootballGameControllerState | None = None
        self.last_error: str | None = None
        self.on_run_discarded = on_run_discarded
        # Called after every successful decision and when leaving for the menu.
        self.on_save_point = on_save_point
        # Called with (state before, state after) after every successful decision;
        # the opt-in playtest log reads it (it never changes the run).
        self.on_decision = on_decision
        self.save_notice: str | None = None
        self._save_notice_until = 0
        self.pause = PauseMenu(clock)
        self._clock = clock
        self.motion = MotionClock(lambda: self._clock())
        self.title_flip = TitleFlip(self.motion)
        self.card_motion = CardMotion(self.motion, RIPPLE_HEIGHT_SMALL, RAISE)  # both drafts'
        self._resume_focus: int | None = None
        self._kick_saved_focus = 0
        self.match_screen = FootballMatchScreen(
            theme, self._small_font, self._label_font, pause_menu=self.pause,
        )
        self.staff_picks = StaffPicks()
        self._staff_card = 0  # the staff card keyboard focus last left
        self.player_inspection = PlayerInspection()
        self.shop_review = ShopReviewInteraction()
        self._shop_view_instance: FootballShopView | None = None
        self._result_view = FootballResultView(
            self._open_next_shop, self._quit_run, self._open_pause,
            open_bracket=self._open_bracket,
            open_celebration=self._open_celebration,
        )
        self._bracket_view = FootballPlayoffBracketView()
        self._champion_view = FootballChampionView(self._quit_run, self._open_bracket, clock=clock)
        # The playoff bracket is a UI step between a result and the next playoff
        # shop (or, once the run has ended, a look back from the final result).
        self.bracket_open = False
        # The national-championship celebration, reached from the title result
        # (presentation only; the run has ended and leaving it discards the run).
        self.celebration_open = False

    def begin(self, controller: FootballGameController) -> None:
        self.controller = controller
        self.state = controller.state
        self.last_error = None
        self._resume_focus = None
        self.match_screen.reset()
        self.staff_picks = StaffPicks()
        self._staff_card = 0  # the staff card keyboard focus last left
        self.player_inspection = PlayerInspection()
        self.buttons = []
        self.focus_index = 0
        self.hover_index = None
        self.pressed_index = None
        self.shop_review = ShopReviewInteraction()
        self._shop_view_instance = None
        self.bracket_open = False
        self.celebration_open = False

    def restore(self, controller: FootballGameController) -> None:
        """Start the UI on a run loaded from disk, settled on its saved decision."""
        self.begin(controller)
        shop = self.state.shop if self.state is not None else None
        if (
            self.state is not None
            and self.state.phase is FootballRunPhase.PRE_MATCH_SHOP
            and shop is not None
            and shop.pending_removal is not None
        ):
            # A pending removal is chosen in the Playbook, as when it was bought.
            self.shop_review.open_playbook()

    def show_save_notice(self, message: str) -> None:
        """Show a short, non-blocking banner (e.g. a save that failed)."""
        self.save_notice = message
        self._save_notice_until = self._clock() + SAVE_NOTICE_MS

    def resume(self) -> None:
        """Return to a remembered run exactly where it was left; never resets it."""
        controller = self._require_controller()
        self.state = controller.state
        # Rebuild cached views so a profile edit's theme colors apply.
        self._shop_view_instance = None
        self._resume_focus = self.pause.hide()
        self.buttons = []
        self.hover_index = None
        self.pressed_index = None

    def on_enter(self) -> None:
        super().on_enter()
        if self._resume_focus is not None:
            self.focus_index = self._resume_focus
            self._resume_focus = None

    def wait_for_curtain(self, ms: int) -> None:
        super().wait_for_curtain(ms)
        self.match_screen.motion.wait(ms)
        if self._shop_landing():
            self._shop_view().motion.wait(ms)

    def _shop_landing(self) -> bool:
        """The shop itself is the screen, not its Playbook or Depth Chart."""
        return (self.state is not None and self.state.phase is FootballRunPhase.PRE_MATCH_SHOP
                and self.shop_review.mode is None)

    def _title_visit(self, state: FootballGameControllerState) -> tuple:
        """The screen whose title shows: another one flips its title in."""
        if self._match_screen_active(state):
            return ("match",)
        if state.phase in RESULT_PHASES:
            return ("bracket",) if self.bracket_open else ("result", state.game_number)
        return state.phase, self.shop_review.mode

    @property
    def resumable(self) -> bool:
        return self.controller is not None and self.controller.state.phase not in ENDED_PHASES

    @property
    def pause_open(self) -> bool:
        """True while any pause menu covers the run (outside or inside a match)."""
        return self.pause.is_open or self.match_screen.popup.kind == "pause"

    def handle_event(self, event: pygame.event.Event) -> None:
        if self._collection_open():
            self.pause.collection.handle_event(event)
            self._apply_focus_request()
            return
        if self.pause.audio_open and self.pause_open:
            # The pause AUDIO view: the sliders take drags and Left/Right/Home/End first.
            index = self.pause.slider_input.handle_event(event, self.buttons, self.focus_index)
            if index is not None:
                self._focus(index)
                return
        self._handle_event(event)
        self._apply_focus_request()

    def _collection_open(self) -> bool:
        """The Collection, opened from the pause menu, covers the whole screen."""
        return self.pause.collection_open and self.pause_open

    def _apply_focus_request(self) -> None:
        request = self.pause.take_focus_request()
        if self._shop_view_instance is not None:
            shop_request = self._shop_view_instance.take_focus_request()
            request = shop_request if shop_request is not None else request
        if request is not None:
            self.focus_index = request
            self.buttons = []
            self.hover_index = None
            self.pressed_index = None

    def _handle_event(self, event: pygame.event.Event) -> None:
        state = self._current_state()
        if self._shop_view_instance is not None and self._shop_landing():
            self._shop_view_instance.skip_opening(event)
        escape = event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
        if self.pause.is_open:
            if escape:
                if self.pause.audio_open:
                    self.pause.close_audio()
                elif not self.pause.cancel_quit():
                    self._keep_playing()
                return
            super().handle_event(event)
            return
        if escape and self._shop_view_instance is not None and self._shop_view_instance.sale_open:
            self._shop_view_instance.cancel_sale()  # Esc only cancels the sale: no pause menu
            return
        if not self.match_screen.popup.open and self.tips.handle_event(event):
            return  # GOT IT or Esc dismissed a tip; every other event passes through
        if self._match_screen_active(state):
            self._handle_match_event(event)
            return
        if (
            state.phase is FootballRunPhase.PRE_MATCH_SHOP
            and self.shop_review.mode is None
        ):
            if self._shop_view().handle_event(event):
                self.hover_index = None if event.type != pygame.MOUSEMOTION else self.hover_index
                return
        if (
            state.phase is FootballRunPhase.PRE_MATCH_SHOP
            and self.shop_review.mode is not None
        ):
            if (
                self.shop_review.mode == "playbook"
                and self.shop_review.inspect.handle_event(event)
            ):
                return
            if escape:
                if self.shop_review.team_popup:
                    self.shop_review.close_team_upgrades()
                    self.buttons = []
                    return
                if state.shop is not None and state.shop.pending_removal is not None:
                    # Esc cancels a pending removal (and its Playbook) before pausing.
                    self._leave_shop_review()
                    return
            if self.shop_review.handle_scroll(event):
                return
        if self._current_state().phase is FootballRunPhase.PLAYER_DRAFT and self._pick_key(event):
            return
        if self._current_state().phase is FootballRunPhase.COACH_DRAFT:
            if self._staff_key(event):
                return
            if not self.pause.is_open:
                self.staff_picks.handle_event(event)
            if event.type == pygame.WINDOWLEAVE:
                self.hover_index = None
                self.pressed_index = None
        if self._current_state().phase is FootballRunPhase.PLAYER_DRAFT:
            self.player_inspection.handle_event(event)
            if event.type == pygame.WINDOWLEAVE:
                self.hover_index = None
                self.pressed_index = None
        if escape:
            if self._current_state().phase not in ENDED_PHASES:
                self._open_pause()
            elif self.bracket_open:
                self._close_bracket()  # back to the result, or to the celebration
            elif self.celebration_open:
                self._quit_run()  # leaving the celebration goes to the menu
            return
        previous_focus = self.focus_index
        super().handle_event(event)
        if self.state is None:  # the action discarded the run
            return
        if (
            self._current_state().phase is FootballRunPhase.PLAYER_DRAFT
            and not self.pause.is_open
            and event.type == pygame.MOUSEMOTION
        ):
            # The hovered card is the selected one; pointing elsewhere keeps the focus.
            hovered = self.player_inspection.hover_index
            if hovered is not None and hovered < len(self.buttons):
                self._focus(hovered)
            elif self.focus_index != previous_focus:
                self._focus(previous_focus)

    def _pick_key(self, event: pygame.event.Event) -> bool:
        """Arrow and Tab keys on the draft move from the card drawn
        selected: arrows wrap round the cards, Tab goes on to PAUSE after the last one,
        and Shift+Tab or Left from the first goes to the last. True when handled."""
        if self.pause.is_open or event.type != pygame.KEYDOWN or event.key not in (
            pygame.K_TAB, pygame.K_RIGHT, pygame.K_DOWN, pygame.K_LEFT, pygame.K_UP,
        ):
            return False
        inspection = self.player_inspection
        cards = [index for index, button in enumerate(self.buttons) if button.variant == "draft-select"]
        if not cards:
            return False
        shown = inspection.active_index(self.focus_index)
        back = event.key in (pygame.K_LEFT, pygame.K_UP) or (
            event.key == pygame.K_TAB and getattr(event, "mod", 0) & pygame.KMOD_SHIFT)
        pause = next((index for index, button in enumerate(self.buttons)
                      if button.variant == RUN_PAUSE_VARIANT), None)
        if shown is None or shown >= len(cards):
            target = cards[-1] if back else cards[0]
        elif back:
            target = cards[shown - 1] if shown > 0 else cards[-1]
        elif shown + 1 < len(cards):
            target = cards[shown + 1]
        else:
            target = pause if event.key == pygame.K_TAB and pause is not None else cards[0]
        inspection.handle_event(event)  # hands the highlight to the keyboard
        self._focus(target)
        return True

    def _staff_key(self, event: pygame.event.Event) -> bool:
        """Keys on the staff screen. Left and Right go round the coach cards; Down goes to
        HIRE STAFF once it is on, Up to PAUSE, and either comes back to the last card; Tab
        visits everything; Enter or Space picks the highlighted coach. The first key only
        shows the highlight, so nothing is picked by surprise. True when handled."""
        if self.pause.is_open or event.type != pygame.KEYDOWN or not self.buttons or event.key not in (
            pygame.K_TAB, pygame.K_RIGHT, pygame.K_DOWN, pygame.K_LEFT, pygame.K_UP,
            pygame.K_RETURN, pygame.K_SPACE,
        ):
            return False
        picks = self.staff_picks
        cards = [index for index, button in enumerate(self.buttons) if button.variant == CARD_VARIANT]
        hire = next(index for index, button in enumerate(self.buttons) if button.variant == HIRE_VARIANT)
        pause = next(index for index, button in enumerate(self.buttons) if button.variant == RUN_PAUSE_VARIANT)
        at = self.focus_index if picks.keyboard else picks.hover_index
        back = event.key in (pygame.K_LEFT, pygame.K_UP) or (
            event.key == pygame.K_TAB and bool(getattr(event, "mod", 0) & pygame.KMOD_SHIFT))
        picks.handle_event(event)  # hands the highlight to the keyboard
        if at in cards:
            self._staff_card = at
        if at is None:
            self._focus(cards[-1] if back else cards[0])
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self._focus(at)
            return False  # the focused button acts
        elif event.key == pygame.K_TAB:
            stops = [index for index in (*cards, hire, pause) if self.buttons[index].enabled]
            self._focus(stops[(stops.index(at) + (-1 if back else 1)) % len(stops)])
        elif at not in cards:
            if (event.key == pygame.K_UP) is (at == hire) or event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                self._focus(self._staff_card)
        elif event.key == pygame.K_UP:
            self._focus(pause)
        elif event.key == pygame.K_DOWN:
            if self.buttons[hire].enabled:
                self._focus(hire)
        else:
            self._focus(cards[(at + (-1 if back else 1)) % len(cards)])
        return True

    def draw(self, surface: pygame.Surface) -> None:
        self._draw_run(surface)
        if self.save_notice is not None:
            if self._clock() >= self._save_notice_until:
                self.save_notice = None
            else:
                frame_clock.wake_at(self._save_notice_until)  # the banner goes then
                draw_message_banner(surface, SAVE_NOTICE_RECT, self.save_notice, danger=True)

    def _draw_run(self, surface: pygame.Surface) -> None:
        self.tips.begin_frame()
        if self._collection_open():
            # The run underneath stays exactly as the pause menu left it.
            self.pause.collection.draw(surface, self.theme, owned_marks(self.state))
            self.buttons = list(self.pause.collection.buttons)
            return
        if not self.pause.is_open:
            self._draw_screen(surface)
            return
        # Draw the screen underneath as it was left, then the menu on top.
        menu_focus, menu_hover, menu_pressed = self.focus_index, self.hover_index, self.pressed_index
        self.focus_index, self.hover_index, self.pressed_index = self.pause.saved_focus, None, None
        self._draw_screen(surface)
        self.focus_index, self.hover_index, self.pressed_index = menu_focus, menu_hover, menu_pressed
        entries = self.pause.entries(
            keep_playing=self._keep_playing,
            return_to_menu=self._return_to_menu,
            quit_run=self._quit_run,
        )
        if self.pause.audio_open:
            buttons = draw_pause_audio(
                surface, self.pause, focus_index=self.focus_index,
                hover_index=self.hover_index, pressed_index=self.pressed_index,
            )
        else:
            buttons = draw_pause_menu(
                surface, self.pause, entries, focus_index=self.focus_index,
                hover_index=self.hover_index, pressed_index=self.pressed_index,
            )
        self._set_buttons(buttons)

    def _draw_screen(self, surface: pygame.Surface) -> None:
        state = self._current_state()
        paused = self.pause.is_open
        self.motion.hold("pause", paused)
        self.motion.hold("popup", self.shop_review.team_popup)
        self.title_flip.visit(self._title_visit(state))
        if self._shop_view_instance is not None:
            self._shop_view_instance.motion.hold("away", paused or not self._shop_landing())
        if self._match_screen_active(state):
            self._draw_match_screen(surface, state)
            return
        if state.phase in RESULT_PHASES:
            self._draw_result_screen(surface, state)
            return

        titles = {
            FootballRunPhase.COACH_DRAFT: ("Choose your staff", "RUN SETUP / COACHES"),
            FootballRunPhase.PLAYER_DRAFT: (
                "Build your roster",
                "DRAFT / POSITION ORDER",
            ),
            FootballRunPhase.PRE_MATCH_SHOP: (
                "Coaching shop",
                (
                    f"{game_label(state.game_number)} / "
                    f"SHOP DAY {state.shop.day:02d}"
                    if state.shop is not None
                    else f"{game_label(state.game_number)} / PRE-GAME SHOP"
                ),
            ),
        }
        title, eyebrow = titles[state.phase]
        if state.phase is FootballRunPhase.PRE_MATCH_SHOP and self.shop_review.mode == "depth":
            title, eyebrow = "Depth chart", "CURRENT RUN / READ ONLY"
        depth_review = (
            state.phase is FootballRunPhase.PRE_MATCH_SHOP
            and self.shop_review.mode == "depth"
        )
        playbook_review = (
            state.phase is FootballRunPhase.PRE_MATCH_SHOP
            and self.shop_review.mode == "playbook"
        )
        if depth_review or playbook_review:
            layout = Layout.from_surface(surface)
            surface.blit(turf_field(surface.get_size()), (0, 0))
            content = pygame.Rect(20, 15, surface.get_width() - 40, surface.get_height() - 30)
        elif state.phase in (FootballRunPhase.COACH_DRAFT, FootballRunPhase.PLAYER_DRAFT):
            layout = Layout.from_surface(surface)
            if state.phase is FootballRunPhase.COACH_DRAFT:
                self._coach_view().draw_backdrop(surface)
                content = pygame.Rect(38, 122, 1204, 558)
            else:
                self._player_draft_view().draw_backdrop(surface, state)
                content = pygame.Rect(38, 122, 1204, 558)
        elif state.phase is FootballRunPhase.PRE_MATCH_SHOP and self.shop_review.mode is None:
            layout = Layout.from_surface(surface)
            surface.fill(RUN_SCREEN_CANVAS)
            content = pygame.Rect(20, 16, surface.get_width() - 40, surface.get_height() - 32)
        else:
            layout = self._header(surface, title, eyebrow, self.team_name)
            content = pygame.Rect(
                layout.content.left,
                layout.content.top + 34,
                layout.content.width,
                layout.content.height - 34,
            )
        if state.phase is FootballRunPhase.COACH_DRAFT:
            self.buttons = self._coach_view().draw(surface, state)
        elif state.phase is FootballRunPhase.PLAYER_DRAFT:
            self.buttons = self._player_draft_view().draw(surface, content, state)
        elif state.phase is FootballRunPhase.PRE_MATCH_SHOP:
            if self.shop_review.mode is not None:
                review = FootballReviewView(
                    self.theme, self._small_font, self._label_font, self.shop_review,
                    self._leave_shop_review,
                    lambda copy_id: self._submit(
                        lambda: self._require_controller().pick_owned_card(copy_id)
                    ),
                    error=self.last_error, flip=self.title_flip,
                )
                if self.shop_review.mode == "depth":
                    buttons = review.draw_depth_chart(surface, content, state)
                else:
                    buttons = review.draw_playbook(
                        surface, content, state.shop, appearances=state.player_appearances,
                        hover_key=getattr(self._button_at(self.hover_index), "inspect_key", None),
                        focus_key=getattr(self._button_at(self.focus_index), "inspect_key", None),
                    )
                self.buttons = buttons
            else:
                shop_view = self._shop_view()
                hovered = self._button_at(self.hover_index)
                focused = self._button_at(self.focus_index)
                shop_buttons = shop_view.draw(
                    surface,
                    content,
                    state.shop,
                    f"CHECK: {self.last_error}" if self.last_error else state.transition_message,
                    state,
                    self.team_name,
                    hover_key=getattr(hovered, "inspect_key", None),
                    focus_key=getattr(focused, "inspect_key", None),
                    error=self.last_error is not None,
                    tip_showing=self.tips.current == TIP_SHOP,
                )
                self.buttons = shop_buttons

        if state.phase in (FootballRunPhase.COACH_DRAFT, FootballRunPhase.PLAYER_DRAFT):
            draw_run_tracker(surface, state, TRACKER_POS)

        pause_rect = (
            pygame.Rect(1140, 20, 120, 36)
            if state.phase in (FootballRunPhase.COACH_DRAFT, FootballRunPhase.PLAYER_DRAFT)
            else pygame.Rect(content.right - 120, content.top, 120, 36)
            if depth_review or playbook_review
            else pygame.Rect(SHOP_PAUSE_RECT)
            if state.phase is FootballRunPhase.PRE_MATCH_SHOP and self.shop_review.mode is None
            else pygame.Rect(layout.content.right - 118, layout.content.top, 118, 30)
        )
        shop_landing = (
            state.phase is FootballRunPhase.PRE_MATCH_SHOP and self.shop_review.mode is None
        )
        shop_popup = (
            shop_landing and self._shop_view_instance is not None
            and self._shop_view_instance.popup_open
        )
        if not (depth_review and self.shop_review.team_popup) and not shop_popup:
            self.buttons.append(PaintedButton(
                PAUSE_LABEL, self._open_pause, pause_rect, variant=RUN_PAUSE_VARIANT, painter=paint_pause,
            ) if shop_landing else Button(PAUSE_LABEL, self._open_pause, pause_rect, variant=RUN_PAUSE_VARIANT))
        self._set_buttons(self.buttons)
        self._draw_buttons(surface)
        self._draw_shop_tip(surface, state, shop_landing and not shop_popup)
        if shop_landing and not self.pause.is_open:
            self._shop_view().draw_overlay(surface)
        if playbook_review and not self.pause.is_open:
            self.shop_review.inspect.paint(surface)
        if self.last_error is not None and state.phase in (
            FootballRunPhase.COACH_DRAFT, FootballRunPhase.PLAYER_DRAFT,
        ):
            draw_message_banner(surface, COACH_ERROR_RECT, f"CHECK: {self.last_error}", danger=True)
        elif self.last_error is not None and state.phase is not FootballRunPhase.PRE_MATCH_SHOP:
            error_rect = pygame.Rect(
                layout.margin,
                layout.height - 49,
                layout.width - layout.margin * 2,
                18,
            )
            draw_text(
                surface,
                f"CHECK: {self.last_error}",
                error_rect.topleft,
                self._small_font,
                self.theme.danger,
            )

    def _draw_shop_tip(
        self, surface: pygame.Surface, state: FootballGameControllerState, shop_landing: bool,
    ) -> None:
        """The first shop visit's tip, in the bottom bar's hint spot (the hint returns
        once it is dismissed)."""
        if state.phase is not FootballRunPhase.PRE_MATCH_SHOP or state.shop is None:
            self.tips.update(None)
            return
        if self.pause.is_open:
            self.tips.update(None, hold=True)
            return
        message = self.last_error or state.transition_message
        offered = TIP_SHOP if shop_landing and not message else None
        key = (state.game_number, state.shop.day, state.shop.remaining_ap)
        if self.tips.update(offered, key) is not None:
            self.tips.draw(surface, SHOP_TIP_RECT)

    def _draw_result_screen(
        self,
        surface: pygame.Surface,
        state: FootballGameControllerState,
    ) -> None:
        """Full-screen result: the view owns the backdrop, header, and every button."""
        if self.bracket_open and state.playoffs is not None:
            ended = state.phase in ENDED_PHASES
            buttons = self._bracket_view.draw(
                surface, state.playoffs, self.theme,
                record=f"{state.wins}-{state.losses}",
                primary=self._quit_run if ended else self._open_next_shop,
                request_exit=None if ended else self._open_pause, flip=self.title_flip,
            )
            draw_run_tracker(surface, state, TRACKER_POS)
            self._set_buttons(buttons)
            self._draw_buttons(surface)
            return
        if self.celebration_open and state.phase is FootballRunPhase.CHAMPION:
            buttons = self._champion_view.draw(surface, state, self.theme)
            self._set_buttons(buttons)
            self._draw_buttons(surface)
            return
        buttons = self._result_view.draw(surface, state, self.theme, error=self.last_error,
                                         flip=self.title_flip)
        draw_run_tracker(surface, state, TRACKER_POS)
        self._set_buttons(buttons)
        self._draw_buttons(surface)

    def _draw_buttons(self, surface: pygame.Surface) -> None:
        for index, button in enumerate(self.buttons):
            # A movement's frame redraws only its area: skip what lies outside it.
            if not pixel.touches(surface, button.rect.inflate(40, 80)):
                continue
            if button.variant == RUN_PAUSE_VARIANT and not isinstance(button, PaintedButton):
                draw_pause_button(
                    surface, button, focused=button.focused,
                    hovered=self.hover_index == index, pressed=self.pressed_index == index,
                )
                continue
            if button.variant in (CARD_VARIANT, HIRE_VARIANT):
                self._coach_view().draw_button(
                    surface, button, hovered=self.hover_index == index, pressed=self.pressed_index == index,
                )
                continue
            if button.variant != "draft-select":
                button.draw(
                    surface,
                    self._main_font,
                    self.theme,
                    hovered=self.hover_index == index, pressed=self.pressed_index == index,
                )
                continue
            if button.variant == "draft-select":
                self._player_draft_view().draw_button(
                    surface, button, index, pressed=self.pressed_index == index,
                )
                continue

    def _coach_view(self) -> FootballCoachView:
        return FootballCoachView(
            self.theme, self.staff_picks, self.focus_index,
            self._hire_staff, title_flip=self.title_flip, card_motion=self.card_motion,
        )

    def _hire_staff(self, offense_id: str, defense_id: str) -> None:
        self._submit(lambda: self._require_controller().hire_staff(offense_id, defense_id))
        self.focus_index = 0  # the draft starts on its first card

    def _player_draft_view(self) -> FootballPlayerDraftView:
        return FootballPlayerDraftView(
            self.theme, self.player_inspection, self.focus_index,
            self._choose_player,
            self.team_name, title_flip=self.title_flip, card_motion=self.card_motion,
        )

    def _choose_player(self, position, choice, appearance) -> None:
        self._submit(lambda: self._require_controller().choose_player(position, choice, appearance=appearance))
        # Each new offer starts on its first card, as the draft opens.
        self.focus_index = 0
        self.player_inspection.hover_index = None
        self.player_inspection.keyboard = False

    def _leave_shop_review(self) -> None:
        if (
            self._current_state().shop is not None
            and self._current_state().shop.pending_removal is not None
        ):
            self._submit(self._require_controller().cancel_card_removal)
        self.shop_review.close()
        self.buttons = []
        self.focus_index = 0
        self.hover_index = None
        self.pressed_index = None

    def _open_depth_chart(self) -> None:
        self.shop_review.open_depth_chart()
        self.buttons = []
        self.focus_index = 0
        self.hover_index = None
        self.pressed_index = None

    def _shop_view(self) -> FootballShopView:
        if self._shop_view_instance is None:
            self._shop_view_instance = FootballShopView(
                self.theme, self._small_font, self._label_font,
                self._move_to_next_day, self._open_depth_chart,
                self._open_playbook,
                lambda: self._submit(self._require_controller().finish_shop),
                lambda section, number: self._submit(
                    lambda: self._require_controller().unlock_shop_slot(
                        section, number
                    )
                ),
                self._purchase_shop_card,
                lambda card_id: self._submit(lambda: self._require_controller().sell_coach(card_id)),
            )
        return self._shop_view_instance

    def _open_playbook(self) -> None:
        self.shop_review.open_playbook()
        self.buttons = []
        self.focus_index = 0
        self.hover_index = None
        self.pressed_index = None

    def _button_at(self, index: int | None) -> Button | None:
        if index is None or not 0 <= index < len(self.buttons):
            return None
        return self.buttons[index]

    def _purchase_shop_card(
        self, section: FootballShopSection, card_id: str | int, is_card_pick: bool,
    ) -> None:
        self._submit(lambda: self._require_controller().buy_shop_card(section, card_id))
        shop = self._current_state().shop
        # Remove One Card or a card upgrade: pick the copy in the Playbook.
        if is_card_pick and shop is not None and shop.pending_removal is not None:
            self.shop_review.open_playbook()

    def _submit(self, action: Callable[[], object]) -> None:
        self.last_error = None
        old_state = self._current_state()
        succeeded = False
        try:
            action()
            succeeded = True
        except ValueError as error:
            self.last_error = str(error)
        finally:
            self.state = self._require_controller().state
            if self.state.phase is not old_state.phase:
                self.buttons = []
                self.focus_index = 0
                self.hover_index = None
                self.pressed_index = None
            elif (
                old_state.phase is FootballRunPhase.PRE_MATCH_SHOP
                and self.state.shop != old_state.shop
            ):
                # Drop stale controls but keep keyboard focus on the same slot.
                self.buttons = []
                self.hover_index = None
                self.pressed_index = None
        if succeeded:
            if self.state.phase is not old_state.phase:
                self.card_motion.rest()
                if self.state.phase is FootballRunPhase.PRE_MATCH_SHOP:
                    self._shop_view().open_week()
            self.on_decision(old_state, self.state)
            self.on_save_point()

    def _open_next_shop(self) -> None:
        old = self._current_state()
        self._submit(self._require_controller().enter_next_shop)
        if (
            old.shop is not None and self._current_state().shop is not None
            and self._current_state().shop.game_number > old.shop.game_number
        ):
            self._shop_view().opened_with_saved_ap(self._current_state().shop, old.shop.remaining_ap)
        if self._current_state().phase is not FootballRunPhase.READY_FOR_NEXT_GAME:
            self.bracket_open = False

    def _open_bracket(self) -> None:
        if self._current_state().playoffs is None:
            return
        self.bracket_open = True
        self._reset_controls()

    def _open_celebration(self) -> None:
        if self._current_state().phase is not FootballRunPhase.CHAMPION:
            return
        self.celebration_open = True
        self._champion_view.reset()
        self._reset_controls()

    def _close_bracket(self) -> None:
        self.bracket_open = False
        self._reset_controls()

    def _reset_controls(self) -> None:
        self.buttons = []
        self.focus_index = 0
        self.hover_index = None
        self.pressed_index = None

    def _move_to_next_day(self) -> None:
        self._submit(self._require_controller().move_to_next_day)

    # -- pause menu and leaving the run ----------------------------------------------

    def _open_pause(self) -> None:
        state = self._current_state()
        if state.phase in ENDED_PHASES and not self._match_screen_active(state):
            return
        if self._match_screen_active(state):
            popup_before = self.match_screen.popup.kind
            self.match_screen.open_pause()
            self._sync_match_pause_focus(popup_before)
            return
        if state.phase is FootballRunPhase.PRE_MATCH_SHOP:
            self._shop_view().inspect.reset()
            self.shop_review.inspect.reset()
        self.staff_picks.clear_highlight()
        self.pause.show(self.focus_index)
        self.buttons = []
        self.focus_index = 0
        self.hover_index = None
        self.pressed_index = None

    def _keep_playing(self) -> None:
        self.focus_index = self.pause.hide()
        self.buttons = []
        self.hover_index = None
        self.pressed_index = None

    def _return_to_menu(self) -> None:
        """Leave for the main menu, remembering the run unless it has ended."""
        if self._require_controller().state.phase in ENDED_PHASES:
            self._quit_run()
            return
        focus = self.pause.saved_focus
        self.pause.hide()
        self.match_screen.settle()
        self.state = self._require_controller().state
        self.pause.saved_focus = focus
        self.on_save_point()
        self.navigate("main_menu")

    def _quit_run(self) -> None:
        """QUIT RUN, or leaving a run that has ended: forget it and show the menu."""
        self._discard_run()
        self.navigate("main_menu")

    def _discard_run(self) -> None:
        self.pause.reset()
        self.match_screen.reset()
        self.controller = None
        self.state = None
        self._resume_focus = None
        self.buttons = []
        self.on_run_discarded()

    def playtest_activity(self) -> str:
        """What the player is doing this frame, for the playtest log's active-time split."""
        state = self.state
        if state is None:
            return playtest.OUTSIDE
        if self.pause_open:
            return playtest.PAUSED
        if self._match_screen_active(state):
            playback = self.match_screen.playback
            if playback.box_open:
                return playtest.RESULT_BOX
            if playback.blocking() or state.phase is not FootballRunPhase.MATCH:
                return playtest.REPLAY
            return {
                FootballHumanDecision.OFFENSIVE_PLAY: playtest.OFFENSE_CALL,
                FootballHumanDecision.DEFENSIVE_SCHEME: playtest.DEFENSE_CALL,
            }.get(state.human_decision, playtest.OTHER_DECISION)
        if state.phase in RESULT_PHASES:
            return playtest.RESULT_SCREEN
        if state.phase is FootballRunPhase.PRE_MATCH_SHOP:
            return playtest.SHOP
        return playtest.DRAFT

    def _current_state(self) -> FootballGameControllerState:
        if self.state is None:
            raise RuntimeError("A football run has not been started.")
        return self.state

    def _require_controller(self) -> FootballGameController:
        if self.controller is None:
            raise RuntimeError("A football run has not been started.")
        return self.controller
