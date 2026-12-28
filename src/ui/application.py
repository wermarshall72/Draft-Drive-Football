from collections.abc import Callable, Iterable
from dataclasses import replace
from pathlib import Path
import logging
import secrets

import pygame

from src.ui.style import (
    WINDOW_LETTERBOX,
    STROKE_1,
    STROKE_4,
)
from src.audio_settings import (
    SETTINGS_FILE_NAME, AudioSettings, load_audio_settings, save_audio_settings,
)
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_controller import FootballGameController
from src.persistence.playtest_log import PLAYTEST_DIR_NAME, open_run_log
from src.persistence.run_save import LoadResult, LoadStatus, RunSaveStore, SaveBlocked
from src.playtest_recorder import PlaytestRecorder
from src.playtest_settings import load_playtest_log_enabled, save_playtest_log_enabled
from src.practice_settings import load_practice_intro_seen, save_practice_intro_seen
from src.profile import ProfileController, ProfileError, TeamProfile, validate_team_name
from src.ui.collection_view import CollectionScreen
from src.ui.football_run_screen import ENDED_PHASES, FootballRunScreen
from src.ui.football_ui_kit import match_font, plain_font
from src.ui.football_run_summary import replace_run_summary, run_summary
from src.ui.football_tips import TipState
from src.ui.how_to_play import HowToPlayScreen
from src.ui import font_cache, frame_clock
from src.ui.layout import LOGICAL_SIZE
from src.ui.main_menu import FootballMainMenuScreen, MenuSaveNotice
from src.ui.navigation import ScreenManager
from src.ui.practice_screen import PracticeMatchScreen
from src.ui.profile_screen import ProfileScreen, PlaytestBinding
from src.ui.scaling import SharpScaler
from src.ui.screens import GAME_NAME
from src.ui.surfaces import opaque_surface
from src.ui.team_colors import use_team_color
from src.ui.theme import Theme
from src.ui.volume_slider import AudioBinding

EventSource = Callable[[], Iterable[pygame.event.Event]]
LOGGER = logging.getLogger(__name__)

SAVE_FAILED_NOTICE = "Couldn't save your run. Play on; the game will try again."
RESTORED_NOTICE = MenuSaveNotice(
    "SAVE RESTORED",
    "Your latest save was damaged, so the previous save was restored.",
)
DAMAGED_NOTICE = MenuSaveNotice(
    "SAVED RUN DAMAGED",
    "Your saved run was damaged and could not be loaded. The files were set aside.",
)
OLD_RULES_NOTICE = MenuSaveNotice(
    "YOUR OLD RUN WAS SET ASIDE",
    "The rules are new, so it can't continue fairly. The file and your record are safe.",
)
NEWER_VERSION_NOTICE = MenuSaveNotice(
    "SAVED BY A NEWER VERSION",
    "Update the game to continue this run, or abandon it to start over.",
    abandonable=True,
)


class DesktopApplication:
    """Resizable, framework-isolated desktop shell around the application boundary."""

    TRANSITION_MS = 260
    def __init__(
        self,
        controller: ProfileController | None = None,
        *,
        window_size: tuple[int, int] = LOGICAL_SIZE,
        seed_factory: Callable[[], int] | None = None,
        run_store: RunSaveStore | None = None,
        playtest_clock: Callable[[], float] | None = None,
    ) -> None:
        self.controller = controller or ProfileController()
        # The single saved run, kept beside the profile (both in the app-data
        # folder by default); the disk copy is the source of truth across launches.
        self.run_store = run_store or RunSaveStore(Path(self.controller.profile_path).parent)
        self.save_notice: MenuSaveNotice | None = None
        self._save_failure_shown = False
        self.window_size = window_size
        self.seed_factory = seed_factory or (lambda: secrets.randbits(64))
        self.football_controller: FootballGameController | None = None
        self.running = False
        # Music/effects volumes from settings.json beside the profile and run save.
        # Nothing plays sound yet; future audio code reads audio_settings or the gains.
        self.audio_settings: AudioSettings = load_audio_settings(self.settings_path)
        self.audio_binding = AudioBinding(lambda: self.audio_settings, self.update_audio_settings)
        # The opt-in playtest log (Settings > RECORD PLAYTEST LOG, off by default):
        # one local file per run in <app-data>/playtest/, never part of the run save.
        self.playtest_enabled = load_playtest_log_enabled(self.settings_path)
        self.playtest: PlaytestRecorder | None = None
        self._playtest_controller: FootballGameController | None = None
        self._playtest_clock = playtest_clock
        self.playtest_binding = PlaytestBinding(
            lambda: self.playtest_enabled, self.set_playtest_log, f"{PLAYTEST_DIR_NAME}/",
        )
        self.profile: TeamProfile | None = None
        self.profile_error: str | None = None
        try:
            self.profile = self.controller.load_profile()
        except ProfileError as error:
            self.profile_error = str(error)

        self.menu_state = (
            self.controller.main_menu_state() if self.profile is not None else None
        )
        self.theme = Theme.from_profile(self.profile)
        use_team_color(self.theme.primary, self.theme.secondary)
        self.router = ScreenManager()
        self._transition_started: int | None = None
        team_name = self.profile.team_name if self.profile is not None else "NEW TEAM"
        navigate = self.navigate
        self.menu_screen = FootballMainMenuScreen(
            self.theme,
            self.menu_state,
            self.profile_error,
            navigate,
            self.quit,
            self.start_new_run,
            on_continue_run=self.continue_run,
            run_summary=self.remembered_run_summary,
            save_notice=lambda: self.save_notice,
            on_abandon_save=self.abandon_saved_run,
        )
        self.router.register("main_menu", self.menu_screen)
        self.profile_screen = ProfileScreen(
            self.theme, self.profile, navigate, self.quit, self.save_profile,
            reset_tips=self.reset_tips, audio=self.audio_binding,
            playtest=self.playtest_binding,
        )
        self.router.register("settings", self.profile_screen)
        self.router.register("how_to_play", HowToPlayScreen(self.theme, navigate, self.quit))
        self.collection_screen = CollectionScreen(self.theme, navigate, self.quit)
        self.router.register("collection", self.collection_screen)
        # The practice match: its own rules, never saved, and no part of the run.
        self.practice_intro_seen = load_practice_intro_seen(self.settings_path)
        self.practice_screen = PracticeMatchScreen(
            self.theme,
            lambda: self.profile.team_name if self.profile is not None else team_name,
            lambda: self.profile.primary_color_id if self.profile is not None else None,
            navigate, self.quit, seed=lambda: secrets.randbits(64),
            intro_seen=lambda: self.practice_intro_seen,
            on_intro_seen=lambda: self._set_practice_intro_seen(True),
        )
        self.router.register("practice", self.practice_screen)
        self.tips = TipState(
            self.profile.seen_tips if self.profile is not None else (), self._remember_tip,
        )
        self.run_screen = FootballRunScreen(
            self.theme,
            team_name,
            navigate,
            self.quit,
            on_run_discarded=self._forget_run,
            on_save_point=self.save_run,
            on_decision=self._playtest_decision,
            tips=self.tips,
        )
        self.run_screen.pause.audio = self.audio_binding
        self.router.register("football_run", self.run_screen)
        if self.profile is not None:
            self._load_saved_run()
        self.router.show("main_menu")

    def quit(self) -> None:
        """Window close or QUIT: save the run first so it resumes on this decision."""
        self.save_run()
        self._playtest_end_session()
        self.running = False

    # -- the playtest log (opt-in; never changes the run) ---------------------------

    def set_playtest_log(self, enabled: bool) -> None:
        """Settings' RECORD PLAYTEST LOG switch: saved at once to settings.json."""
        enabled = bool(enabled)
        if enabled == self.playtest_enabled:
            return
        self.playtest_enabled = enabled
        try:
            save_playtest_log_enabled(enabled, self.settings_path)
        except OSError as error:
            LOGGER.warning("Could not save the playtest log setting: %s", error)
        if not enabled:
            self._playtest_end_session()
        elif self.run_screen.resumable:
            self._playtest_begin(self.run_screen.controller, source="setting")

    def _playtest_guard(self, action: Callable[[PlaytestRecorder], None]) -> None:
        """Run one recorder call; any failure only stops the log for this run."""
        recorder = self.playtest
        if recorder is None:
            return
        try:
            action(recorder)
        except Exception as error:  # the log must never break the game
            LOGGER.warning("Playtest log stopped: %s", error)
            self.playtest = None

    def _playtest_begin(self, controller: FootballGameController, *, source: str) -> None:
        if self.playtest is not None and self._playtest_controller is not controller:
            # A new run replaces a remembered one that never ended.
            self._playtest_guard(lambda recorder: recorder.end_run("replaced"))
        self.playtest = None
        self._playtest_controller = controller
        if not self.playtest_enabled:
            return
        try:
            log, existed = open_run_log(controller.run_id, directory=self.run_store.directory)
            options = {} if self._playtest_clock is None else {"now": self._playtest_clock}
            self.playtest = PlaytestRecorder.start(
                log, existed, controller.run_id, controller.state, source=source, **options,
            )
        except Exception as error:
            LOGGER.warning("Could not start the playtest log: %s", error)
            self.playtest = None

    def playtest_frame(self) -> None:
        """Once a frame: give the recorder the run's state and what the player is doing."""
        if self.playtest is None:
            return
        screen = self.run_screen
        activity = (
            screen.playtest_activity() if self.router.current_id == "football_run"
            else "outside"
        )
        self._playtest_guard(lambda recorder: recorder.observe(screen.state, activity))

    def playtest_event(self, event: pygame.event.Event) -> None:
        """Window focus and player input, for the active-time clock."""
        if self.playtest is None:
            return
        focus = {
            pygame.WINDOWFOCUSLOST: False, pygame.WINDOWMINIMIZED: False,
            pygame.WINDOWHIDDEN: False, pygame.WINDOWFOCUSGAINED: True,
            pygame.WINDOWRESTORED: True,
        }.get(event.type)
        if focus is not None:
            self._playtest_guard(lambda recorder: recorder.set_focused(focus))
        elif event.type in (
            pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION, pygame.MOUSEWHEEL,
            pygame.TEXTINPUT,
        ):
            self._playtest_guard(lambda recorder: recorder.note_input())

    def _playtest_decision(self, old, new) -> None:
        self._playtest_guard(lambda recorder: recorder.decision(old, new))

    def _playtest_end_session(self) -> None:
        self._playtest_guard(lambda recorder: recorder.end_session())
        self.playtest = None
        self._playtest_controller = None

    # -- audio settings (settings.json) ----------------------------------------------

    @property
    def settings_path(self) -> Path:
        return self.run_store.directory / SETTINGS_FILE_NAME

    @property
    def music_gain(self) -> float:
        """Music volume as 0.0-1.0, for future audio playback."""
        return self.audio_settings.music_gain

    @property
    def effects_gain(self) -> float:
        """Sound-effects volume as 0.0-1.0, for future audio playback."""
        return self.audio_settings.effects_gain

    def update_audio_settings(self, settings: AudioSettings, commit: bool = True) -> None:
        """Settings and the pause AUDIO view: keep the value; ``commit`` also saves it."""
        self.audio_settings = settings
        if not commit:
            return
        try:
            save_audio_settings(settings, self.settings_path)
        except OSError as error:
            # Volumes are a convenience: keep the in-memory value and try again next change.
            LOGGER.warning("Could not save audio settings: %s", error)

    # -- the saved run ---------------------------------------------------------------

    def _load_saved_run(self) -> None:
        try:
            result = self.run_store.load()
        except OSError as error:  # e.g. the data folder itself is unreadable
            LOGGER.warning("Could not check for a saved run: %s", error)
            return
        self._apply_load_result(result)

    def _apply_load_result(self, result: LoadResult) -> None:
        if result.status in (LoadStatus.OK, LoadStatus.RESTORED_FROM_BACKUP):
            controller = result.controller
            assert controller is not None
            if controller.state.phase in ENDED_PHASES:
                self._delete_saved_run()
                return
            self.football_controller = controller
            self.run_screen.team_name = controller.team_name
            self.run_screen.restore(controller)
            self._playtest_begin(controller, source="save")
            if result.status is LoadStatus.RESTORED_FROM_BACKUP:
                self.save_notice = RESTORED_NOTICE
        elif result.status is LoadStatus.DAMAGED:
            self.save_notice = DAMAGED_NOTICE
        elif result.status is LoadStatus.OLD_RULES:
            self.save_notice = OLD_RULES_NOTICE
        elif result.status is LoadStatus.UNSUPPORTED_VERSION:
            self.save_notice = NEWER_VERSION_NOTICE
        elif result.status is LoadStatus.UNSUPPORTED:
            self.save_notice = MenuSaveNotice(
                "SAVED RUN CAN'T BE LOADED",
                f"This version can't continue it ({result.message}). Abandon it to start over.",
                abandonable=True,
            )

    def save_run(self) -> None:
        """Save the current run (or forget it once it has ended); never raises."""
        controller = self.run_screen.controller
        if controller is None:
            return
        if controller.state.phase in ENDED_PHASES:
            self._delete_saved_run()
            return
        try:
            self.run_store.save(controller)
        except (OSError, SaveBlocked, ValueError, TypeError) as error:
            LOGGER.error("Could not save the run: %s", error)
            if not self._save_failure_shown:
                self._save_failure_shown = True
                self.run_screen.show_save_notice(SAVE_FAILED_NOTICE)
            return
        self._save_failure_shown = False

    def _delete_saved_run(self) -> None:
        try:
            self.run_store.delete()
        except OSError as error:
            LOGGER.error("Could not delete the saved run: %s", error)

    def abandon_saved_run(self) -> None:
        """Set an unloadable save aside (the files are kept) so a new run can save."""
        try:
            self.run_store.abandon()
        except OSError as error:
            LOGGER.error("Could not set the saved run aside: %s", error)
            return
        self.save_notice = None

    def navigate(self, screen_id: str) -> None:
        if screen_id == self.router.current_id:
            return
        self.router.show(screen_id)
        if self.running and pygame.display.get_surface() is not None:
            self._transition_started = pygame.time.get_ticks()
            self.router.current.wait_for_curtain(self.TRANSITION_MS)

    def save_profile(self, name: str, primary: str, secondary: str) -> None:
        if self.profile is None:
            if Path(self.controller.profile_path).exists():
                raise ProfileError(
                    "A profile file already exists. Resolve it outside the game before saving."
                )
            profile = self.controller.create_profile(name, primary, secondary)
        else:
            profile = replace(
                self.profile,
                team_name=validate_team_name(name),
                primary_color_id=primary,
                secondary_color_id=secondary,
            )
            self.controller.save_profile(profile)

        self.profile = profile
        self.profile_error = None
        self.menu_state = self.controller.main_menu_state()
        self.theme = Theme.from_profile(profile)
        use_team_color(self.theme.primary, self.theme.secondary)
        self.menu_screen.menu_state = self.menu_state
        self.menu_screen.profile_error = None
        self.menu_screen.theme = self.theme
        self.profile_screen.profile = profile
        self.profile_screen.theme = self.theme
        self.collection_screen.theme = self.theme
        self.practice_screen.theme = self.theme
        if not self.run_screen.resumable:
            # A remembered run keeps its own team name; only the colors change.
            self.run_screen.team_name = profile.team_name
        self.run_screen.theme = self.theme
        self.run_screen.match_screen.theme = self.theme
        self.navigate("main_menu")

    # -- one-time tips (remembered in the profile's seen_tips) -----------------------

    def _remember_tip(self, tip_id: str) -> None:
        if self.profile is None or tip_id in self.profile.seen_tips:
            return
        self._store_seen_tips(self.profile.seen_tips + (tip_id,))

    def reset_tips(self) -> None:
        """Settings > SHOW TIPS AGAIN: forget every seen tip so each shows again."""
        self.tips.reset_seen()
        if self.practice_intro_seen:
            self._set_practice_intro_seen(False)
        if self.profile is not None:
            self._store_seen_tips(())

    def _set_practice_intro_seen(self, seen: bool) -> None:
        """The practice match's picture page shows once; kept in settings.json, not the profile."""
        self.practice_intro_seen = seen
        try:
            save_practice_intro_seen(seen, self.settings_path)
        except OSError as error:
            LOGGER.warning("Could not save the practice picture page: %s", error)

    def _store_seen_tips(self, seen: tuple[str, ...]) -> None:
        assert self.profile is not None
        profile = replace(self.profile, seen_tips=seen)
        try:
            self.controller.save_profile(profile)
        except (OSError, ProfileError) as error:
            # Tips are a convenience; a failed save only means a tip may show again.
            LOGGER.warning("Could not save seen tips: %s", error)
            return
        self.profile = profile
        self.profile_screen.profile = profile
        if self.menu_state is not None:
            self.menu_state = replace(self.menu_state, profile=profile)
            self.menu_screen.menu_state = self.menu_state

    def start_new_run(self, difficulty: FootballAIDifficulty) -> None:
        if self.menu_state is None:
            raise RuntimeError("A saved team profile is required to start a run.")
        builder_seed, shop_seed, ai_seed, match_seed = (
            self.seed_factory() for _ in range(4)
        )
        football_controller = FootballGameController(
            self.menu_state.profile.team_name,
            difficulty=difficulty,
            builder_seed=builder_seed,
            shop_seed=shop_seed,
            ai_seed=ai_seed,
            match_seed=match_seed,
            team_primary_color_id=self.menu_state.profile.primary_color_id,
        )
        if self.run_store.blocked:
            # The replace-run confirmation covered the unloadable save.
            self.abandon_saved_run()
        self.football_controller = football_controller
        self.save_notice = None
        self.run_screen.team_name = self.menu_state.profile.team_name
        self.run_screen.begin(football_controller)
        self._playtest_begin(football_controller, source="new")
        self.save_run()  # the new run replaces the saved one
        self.navigate("football_run")

    def remembered_run_summary(self) -> tuple[str, str] | None:
        """(menu summary, replace-warning summary) for a resumable run, else None."""
        if not self.run_screen.resumable:
            return None
        state = self.run_screen.controller.state
        return run_summary(state), replace_run_summary(state)

    def continue_run(self) -> None:
        if not self.run_screen.resumable:
            raise RuntimeError("There is no run to continue.")
        self.run_screen.resume()
        self.navigate("football_run")

    def _forget_run(self) -> None:
        """QUIT RUN or leaving an ended run: it is gone from memory and disk."""
        self._playtest_guard(lambda recorder: recorder.end_run())
        self.playtest = None
        self._playtest_controller = None
        self.football_controller = None
        self._delete_saved_run()

    def run(self, event_source: EventSource | None = None) -> None:
        pygame.init()
        try:
            pygame.display.set_caption(GAME_NAME)
            window = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
            pygame.key.start_text_input()
            canvas = opaque_surface(LOGICAL_SIZE)
            clock = pygame.time.Clock()
            self.running = True
            source = pygame.event.get if event_source is None else event_source
            self.router.draw(canvas)
            # Frames still owed. Input, or a frame the last one asked for, draws two:
            # drawing can itself settle focus and buttons (a popup's, say), and only
            # the second, "settle" frame shows them.
            frames_owed = 2
            while self.running:
                for event in source():
                    frames_owed = 2
                    self.playtest_event(event)
                    if event.type == pygame.QUIT:
                        self.quit()
                    elif event.type == pygame.VIDEORESIZE:
                        self.window_size = (max(1, event.w), max(1, event.h))
                        window = pygame.display.set_mode(
                            self.window_size, pygame.RESIZABLE
                        )
                    elif not self._transition_is_active(pygame.time.get_ticks()):
                        active_screen = self.router.current_id
                        self.router.handle_event(self._logical_event(event))
                        if self.router.current_id != active_screen:
                            self.router.draw(canvas)

                if not self.running:
                    break
                now = pygame.time.get_ticks()
                # A small movement on an otherwise idle screen: only its area is redrawn.
                area = None if frames_owed else frame_clock.begin_motion(now)
                if area is not None:
                    canvas.set_clip(area)
                    self.router.draw(canvas)
                    canvas.set_clip(None)
                    self.playtest_frame()
                    self._present(canvas, window, area=area)
                    clock.tick(60)
                    continue
                frames_owed = max(frames_owed, frame_clock.frames_due(now))
                if not frames_owed:
                    # Nothing changed since the last frame (frame_clock.py): skip it.
                    self.playtest_frame()
                    if self.football_controller is not None:
                        self.football_controller.prepare_rival()  # idle: no frame to slow
                    clock.tick(60)
                    continue
                frames_owed -= 1
                frame_clock.begin_frame()
                self.router.draw(canvas)
                self.playtest_frame()
                now = pygame.time.get_ticks()
                self._draw_transition(canvas, now)
                if self._transition_is_active(now):
                    frames_owed = 2
                self._present(canvas, window)
                clock.tick(60)
        finally:
            self.running = False
            # Cached fonts die with the font module; drop them so a later init rebuilds them.
            match_font.cache_clear()
            plain_font.cache_clear()
            font_cache.clear()
            pygame.quit()

    def _logical_event(self, event: pygame.event.Event) -> pygame.event.Event:
        if event.type not in (
            pygame.MOUSEMOTION,
            pygame.MOUSEBUTTONDOWN,
            pygame.MOUSEBUTTONUP,
        ):
            return event
        logical_width, logical_height = LOGICAL_SIZE
        window_width, window_height = self.window_size
        scale = min(window_width / logical_width, window_height / logical_height)
        rendered_width = round(logical_width * scale)
        rendered_height = round(logical_height * scale)
        offset_x = (window_width - rendered_width) // 2
        offset_y = (window_height - rendered_height) // 2
        physical_x, physical_y = event.pos
        position = (
            round((physical_x - offset_x) / scale),
            round((physical_y - offset_y) / scale),
        )
        return pygame.event.Event(event.type, {**event.dict, "pos": position})

    def _transition_is_active(self, now: int) -> bool:
        if self._transition_started is None:
            return False
        if now - self._transition_started >= self.TRANSITION_MS:
            self._transition_started = None
            return False
        return True

    def _draw_transition(self, canvas: pygame.Surface, now: int) -> None:
        if not self._transition_is_active(now):
            return

        assert self._transition_started is not None
        elapsed = (now - self._transition_started) / self.TRANSITION_MS
        progress = min(1.0, max(0.0, elapsed))
        eased = progress * progress * (3 - 2 * progress)
        width, height = canvas.get_size()
        cover_width = round(width * (1 - eased))
        if cover_width <= 0:
            return

        curtain = opaque_surface((cover_width, height))
        for y in range(0, height, 4):
            position = y / max(1, height - 1)
            if position < 0.5:
                color = _mix_color(
                    self.theme.canvas_lift,
                    self.theme.canvas,
                    position * 2,
                )
            else:
                color = _mix_color(
                    self.theme.canvas,
                    self.theme.canvas_lift,
                    (position - 0.5) * 2,
                )
            pygame.draw.line(curtain, color, (0, y), (cover_width, y), STROKE_4)

        fieldline_color = self.theme.border_soft
        for fraction in (0.23, 0.77):
            y = round(height * fraction)
            pygame.draw.line(
                curtain,
                (*fieldline_color[:3], 110),
                (0, y),
                (cover_width, y),
                STROKE_1,
            )
        for x_fraction in (0.2, 0.4, 0.6, 0.8):
            x = round(width * x_fraction)
            if x < cover_width:
                pygame.draw.line(
                    curtain,
                    fieldline_color,
                    (x, 0),
                    (x, height),
                    STROKE_1,
                )

        canvas.blit(curtain, (0, 0))
        edge = cover_width - 1
        for distance in range(min(10, cover_width)):
            alpha = round(50 * (1 - distance / 10))
            pygame.draw.line(
                canvas,
                (*self.theme.border[:3], alpha),
                (edge - distance, 0),
                (edge - distance, height),
                STROKE_1,
            )
        pygame.draw.line(
            canvas,
            self.theme.border,
            (edge, 0),
            (edge, height),
            STROKE_1,
        )

    @staticmethod
    def _present(canvas: pygame.Surface, window: pygame.Surface, *, area: pygame.Rect | None = None) -> None:
        """Show the canvas, or only its ``area`` when the rest is on screen already."""
        logical_width, logical_height = LOGICAL_SIZE
        window_width, window_height = window.get_size()
        scale = min(window_width / logical_width, window_height / logical_height)
        size = (
            max(1, round(logical_width * scale)),
            max(1, round(logical_height * scale)),
        )
        left, top = (window_width - size[0]) // 2, (window_height - size[1]) // 2
        if area is not None:
            part, shown = _scaled_area(canvas, size, area)
            pygame.display.update(window.blit(part, (left + shown.left, top + shown.top)))
            return
        scaled = _scaled(canvas, size)
        # Clearing a whole large window costs milliseconds, so paint only the bars.
        for bar in (
            (0, 0, window_width, top),
            (0, top + size[1], window_width, window_height),
            (0, 0, left, window_height),
            (left + size[0], 0, window_width, window_height),
        ):
            window.fill(WINDOW_LETTERBOX, bar)
        window.blit(scaled, (left, top))
        pygame.display.flip()


_scaler: SharpScaler | None = None  # the window's, with the last frame it scaled


def _scaled(surface: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """``surface`` at ``size`` with crisp, even dots: enlarged by the next whole
    number with hard edges, then smoothed down to size, so every dot is the same
    size and only its edge softens (``scaling.py``). At its own size a plain copy,
    much cheaper. Shared: the next frame draws over it."""
    return _scaled_area(surface, size, surface.get_rect())[0]


def _scaled_area(surface: pygame.Surface, size: tuple[int, int],
                 area: pygame.Rect) -> tuple[pygame.Surface, pygame.Rect]:
    """``_scaled``'s picture of ``area``, and its place there. The rest of ``surface`` must
    be as it was the last time it was scaled."""
    global _scaler
    if surface.get_size() == size:
        shown = area.clip(surface.get_rect())
        part = surface.subsurface(shown).copy()
    else:
        if _scaler is None or _scaler.key != SharpScaler.key_for(surface, size):
            _scaler = SharpScaler(surface, size)
            area = surface.get_rect()
        shown = _scaler.scale(surface, area)
        part = _scaler.result.subsurface(shown)
    if not surface.get_flags() & pygame.SRCALPHA:
        # macOS gives an opaque Surface an alpha channel that blended drawing
        # leaves at 0, and copy() turns blending on: text would come out black.
        part.set_alpha(None)
    return part, shown


def _mix_color(
    first: pygame.Color, second: pygame.Color, amount: float
) -> pygame.Color:
    return pygame.Color(
        round(first.r + (second.r - first.r) * amount),
        round(first.g + (second.g - first.g) * amount),
        round(first.b + (second.b - first.b) * amount),
    )
