"""The opt-in playtest log: setting, active-time clock, events, resume, privacy, safety.

Temp folders only (tests/conftest.py points the app-data folder at one).
"""

from __future__ import annotations

import getpass
import importlib.util
import io
import json
import os
import random
import socket
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.profile import ProfileController
from src.audio_settings import AudioSettings, load_audio_settings, save_audio_settings
from src.engine.football_enums import FootballTeamSide
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_run_state import FootballHumanDecision, FootballRunPhase
from src.engine.football_match_stats import match_team_stats
from src.persistence.playtest_log import (
    PLAYTEST_DIR_NAME, PlaytestLogFile, find_run_log, log_file_name, playtest_dir, read_events,
)
from src.persistence.run_save import RUN_FILE_NAME, RunSaveStore
from src.playtest_recorder import (
    IDLE_SECONDS, OFFENSE_CALL, PAUSED, RESULT_SCREEN, SHOP, ActiveClock, PlaytestRecorder,
)
from src.playtest_settings import (
    PLAYTEST_LOG_KEY, load_playtest_log_enabled, save_playtest_log_enabled,
)
from src.ui.application import DesktopApplication
from src.ui.football_result_stats import match_team_stats as result_screen_stats
from src.ui.layout import LOGICAL_SIZE
from src.ui.profile_screen import PLAYTEST_NOTE, PLAYTEST_OFF, PLAYTEST_ON
from tests.football_run_driver import new_controller, step

TEAM_NAME = "Zanzibar Quokkas"
FIXED_SAVE_TIME = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
SUMMARY_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "summarize_playtest_log.py"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _desktop(data_dir: Path, clock: FakeClock | None = None, seed: int = 11,
             *, playtest: bool | None = None) -> DesktopApplication:
    data_dir.mkdir(parents=True, exist_ok=True)
    controller = ProfileController(data_dir / "profile.json")
    if controller.load_profile() is None:
        controller.create_profile(TEAM_NAME, "navy", "gold")
    if playtest is not None:
        save_playtest_log_enabled(playtest, data_dir / "settings.json")
    seeds = random.Random(seed)
    return DesktopApplication(
        controller,
        seed_factory=lambda: seeds.getrandbits(64),
        run_store=RunSaveStore(data_dir, clock=lambda: FIXED_SAVE_TIME),
        playtest_clock=clock,
    )


def _frame(desktop: DesktopApplication, clock: FakeClock | None, seconds: float = 3.0) -> None:
    """Draw a frame, let ``seconds`` pass with fresh input, and let the recorder look."""
    desktop.router.draw(pygame.Surface(LOGICAL_SIZE))
    desktop.playtest_frame()
    if clock is not None:
        clock.now += seconds
        if desktop.playtest is not None:
            desktop.playtest.note_input()
    desktop.playtest_frame()


def _settle_replays(desktop: DesktopApplication) -> None:
    screen = desktop.run_screen.match_screen
    for _ in range(200):
        if screen.playback.box_open:
            screen.close_drive_box()
        elif screen.playback.warning_reached:
            screen.close_warning()  # the 2:00 WARNING popup's OK
        elif screen.playback.blocking():
            screen.playback.skip()
        else:
            return
        desktop.router.draw(pygame.Surface(LOGICAL_SIZE))


def _ui_step(desktop: DesktopApplication, rng: random.Random,
             clock: FakeClock | None = None) -> bool:
    _frame(desktop, clock)  # any replay plays out
    _settle_replays(desktop)
    _frame(desktop, clock)  # the decision (or result screen) shows
    outcome: list[bool] = []
    controller = desktop.run_screen.controller
    desktop.run_screen._submit(lambda: outcome.append(step(controller, rng)))
    return outcome[0]


def _play_until(desktop, rng, predicate, clock=None, limit: int = 4000) -> None:
    for _ in range(limit):
        if predicate(desktop.run_screen.controller):
            _frame(desktop, clock)
            return
        assert _ui_step(desktop, rng, clock)
    pytest.fail("The run never reached the requested point.")


def _in_second_shop(controller) -> bool:
    state = controller.state
    return state.phase is FootballRunPhase.PRE_MATCH_SHOP and state.game_number == 2


def _mid_match(controller) -> bool:
    state = controller.state
    return (state.human_decision is FootballHumanDecision.OFFENSIVE_PLAY
            and state.match is not None and len(state.match.match_events) > 20)


def _log_files(data_dir: Path) -> list[Path]:
    folder = data_dir / PLAYTEST_DIR_NAME
    return sorted(folder.glob("*.jsonl")) if folder.exists() else []


# -- the setting ---------------------------------------------------------------------


def test_setting_is_off_by_default_and_bad_values_mean_off(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    assert load_playtest_log_enabled(path) is False
    for text in ("{not json", "[]", json.dumps({PLAYTEST_LOG_KEY: "true"}),
                 json.dumps({PLAYTEST_LOG_KEY: 1}), json.dumps({PLAYTEST_LOG_KEY: None})):
        path.write_text(text, encoding="utf-8")
        assert load_playtest_log_enabled(path) is False
        assert path.exists()  # never deleted
    path.write_text(json.dumps({PLAYTEST_LOG_KEY: True}), encoding="utf-8")
    assert load_playtest_log_enabled(path) is True


def test_setting_and_volumes_share_settings_json_without_dropping_keys(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    save_audio_settings(AudioSettings(music_volume=35, effects_volume=60), path)
    save_playtest_log_enabled(True, path)
    assert load_audio_settings(path) == AudioSettings(35, 60)
    save_audio_settings(AudioSettings(music_volume=50, effects_volume=60), path)
    assert load_playtest_log_enabled(path) is True
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data[PLAYTEST_LOG_KEY] is True and data["music_volume"] == 50


def test_settings_row_toggles_and_saves_at_once(tmp_path: Path) -> None:
    desktop = _desktop(tmp_path)
    desktop.navigate("settings")
    surface = pygame.Surface(LOGICAL_SIZE)
    desktop.router.draw(surface)
    screen = desktop.profile_screen
    toggle = next(b for b in screen.buttons if b.label == PLAYTEST_OFF)
    toggle.action()
    assert desktop.playtest_enabled
    assert load_playtest_log_enabled(desktop.settings_path) is True
    desktop.router.draw(surface)
    toggle = next(b for b in screen.buttons if b.label == PLAYTEST_ON)
    assert toggle.variant == "kit-toggle-on"
    # The folder note is relative and fits beside the button.
    from src.ui.football_ui_kit import match_font, plain_font
    note = PLAYTEST_NOTE.format(folder=f"{PLAYTEST_DIR_NAME}/")
    assert note == "Saved in the game's data folder: playtest/"
    card_room = 542 - 22 * 2 - toggle.rect.width - 12
    assert match_font(13, False).size(note)[0] <= card_room
    assert plain_font(16).size("RECORD PLAYTEST LOG")[0] <= card_room
    toggle.action()
    assert load_playtest_log_enabled(desktop.settings_path) is False


def test_log_folder_resolves_when_used(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DDF_DATA_DIR", str(tmp_path / "elsewhere"))
    assert playtest_dir() == tmp_path / "elsewhere" / PLAYTEST_DIR_NAME
    assert playtest_dir(tmp_path) == tmp_path / PLAYTEST_DIR_NAME


# -- off writes nothing; on writes a well-formed file ----------------------------------


@pytest.mark.slow
def test_off_by_default_writes_nothing(tmp_path: Path) -> None:
    clock = FakeClock()
    desktop = _desktop(tmp_path, clock)
    assert desktop.playtest_enabled is False
    desktop.start_new_run(FootballAIDifficulty.STANDARD)
    _play_until(desktop, random.Random(3), _mid_match, clock)  # draft, shop, and a match
    desktop.run_screen._quit_run()
    desktop.quit()
    assert desktop.playtest is None
    assert not (tmp_path / PLAYTEST_DIR_NAME).exists()


@pytest.mark.slow
def test_on_writes_one_well_formed_file_per_run(tmp_path: Path) -> None:
    clock = FakeClock()
    desktop = _desktop(tmp_path, clock, playtest=True)
    desktop.start_new_run(FootballAIDifficulty.STANDARD)
    _play_until(desktop, random.Random(3), _in_second_shop, clock)
    desktop.run_screen._quit_run()

    files = _log_files(tmp_path)
    assert len(files) == 1
    run_id = files[0].name.split("_run-")[1][: -len(".jsonl")]
    assert files[0].name == log_file_name(run_id, datetime.now(timezone.utc))
    lines = files[0].read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in lines]  # every line is one JSON object
    kinds = [event["event"] for event in events]
    assert kinds[0] == "run_start" and kinds[-1] == "run_end"
    assert kinds[1:4] == ["draft", "shop", "match"]
    assert all(event["utc"].endswith("Z") for event in events)

    start = events[0]
    assert start["difficulty"] == "standard" and start["resumed"] is False
    assert start["app_version"] and start["format"] == 1
    draft = events[1]
    assert draft["active_seconds"] > 0 and len(draft["coach_pair"]) == 2
    assert draft["decisions"]["draft_player"] == 8
    shop = events[2]
    assert shop["week"] == 1 and shop["ap_start"] == 12
    assert shop["ap_spent"] + shop["ap_saved"] == shop["ap_start"] and shop["ap_wasted"] == 0
    assert {"purchases", "next_days", "unlocks", "removals", "transfers"} <= set(shop)

    match = events[3]
    assert match["week"] == 1 and match["complete"] is True
    assert match["result"] in ("W", "L") and match["rival"] and match["difficulty"] == "standard"
    assert match["playoff_round"] is None
    assert set(match["time"]) <= {"offense_call", "defense_call", "other_decision", "replay",
                                  "result_box", "result_screen"}
    assert match["time"]["offense_call"] > 0 and match["time"]["result_screen"] > 0
    assert match["decisions"]["offensive_play"] > 10
    human = match["teams"]["human"]
    assert sum(human["gains"].values()) == human["snaps"]
    assert human["drives"] >= human["scoring_drives"]
    assert match["score"][0] >= 0

    end = events[-1]
    assert end["outcome"] == "quit"
    assert end["active_minutes"] == pytest.approx(
        sum(e["active_seconds"] for e in events if e["event"] in ("draft", "shop", "match"))
        / 60, abs=0.02)
    assert end["wall_minutes"] >= end["active_minutes"]


def test_match_stats_agree_with_the_result_screen() -> None:
    controller = new_controller(5)
    rng = random.Random(1)
    while controller.state.phase is not FootballRunPhase.READY_FOR_NEXT_GAME:
        assert step(controller, rng)
        assert controller.state.phase is not FootballRunPhase.FIRED
    match = controller.state.match
    stats = match_team_stats(match.match_events)
    screen = result_screen_stats(match.match_events)
    for side in FootballTeamSide:
        assert stats[side].snaps == screen.side(side).plays
        assert abs(stats[side].yards - screen.side(side).total_yards) <= 1  # rounded per kind
    drives = stats[FootballTeamSide.TEAM_A].drives + stats[FootballTeamSide.TEAM_B].drives
    assert drives == sum(type(e.action).__name__ == "DefensiveSchemeAction"
                         for e in match.match_events)


# -- active time -----------------------------------------------------------------------


def test_active_clock_excludes_pause_unfocused_and_idle_time() -> None:
    clock = FakeClock()
    active = ActiveClock(clock)
    clock.now += 10
    assert active.advance(True) == (10, 10)
    clock.now += 7  # paused
    assert active.advance(False) == (0, 7)
    active.set_focused(False)
    clock.now += 30  # unfocused or minimized
    assert active.advance(True) == (0, 30)
    active.set_focused(True)
    active.note_input()
    clock.now += IDLE_SECONDS + 80  # no input: only the first 120 s count
    assert active.advance(True) == (IDLE_SECONDS, IDLE_SECONDS + 80)
    clock.now += 50  # still idle
    assert active.advance(True) == (0, 50)
    active.note_input()  # the next input resumes it
    clock.now += 4
    assert active.advance(True) == (4, 4)


def test_recorder_splits_time_and_ignores_pause(tmp_path: Path) -> None:
    clock = FakeClock()
    controller = new_controller(9)
    rng = random.Random(2)
    while controller.state.phase is not FootballRunPhase.PRE_MATCH_SHOP:
        step(controller, rng)
    log = PlaytestLogFile(tmp_path / "log.jsonl")
    recorder = PlaytestRecorder.start(log, False, controller.run_id, controller.state,
                                      source="new", now=clock)
    state = controller.state
    for activity, seconds in ((SHOP, 20), (PAUSED, 300), (SHOP, 5)):
        recorder.observe(state, activity)
        clock.now += seconds
        recorder.note_input() if activity != PAUSED else None
    recorder.observe(state, SHOP)
    old = controller.state
    controller.finish_shop()
    recorder.decision(old, controller.state)
    clock.now += 6
    recorder.note_input()
    recorder.observe(controller.state, OFFENSE_CALL)  # the match segment opens
    shop = next(e for e in log.events() if e["event"] == "shop")
    # 20 s shopping, 300 s paused (wall only), 5 s shopping, then the 6 s until
    # the match frame showed (still the shop on screen).
    assert shop["active_seconds"] == 31
    assert shop["wall_seconds"] == 331
    assert shop["decisions"] == {"finish_shop": 1}


def test_bye_week_purchase_and_skip_are_logged(tmp_path: Path) -> None:
    """Buying Bye Week is a shop purchase; Finish Shop closes the visit and the BYE
    WEEK screen is its own "bye" segment."""
    from src.engine.football_shop_models import FootballShopSection

    clock = FakeClock()
    controller = new_controller(9)
    rng = random.Random(2)
    while controller.state.phase is not FootballRunPhase.PRE_MATCH_SHOP:
        step(controller, rng)
    log = PlaytestLogFile(tmp_path / "log.jsonl")
    recorder = PlaytestRecorder.start(log, False, controller.run_id, controller.state,
                                      source="new", now=clock)
    shop = controller._shop
    section = FootballShopSection.COACH_UPGRADES
    card = next(c for c in shop._catalogs[section] if c.card_id == "bye_week")
    shop._unlocked_slots[section] = 1  # placed directly: coach slots open after week 3
    shop._offers[section][:1] = [card]
    recorder.observe(controller.state, SHOP)
    for action in (lambda: controller.buy_shop_card(section, card.card_id),
                   controller.move_to_next_day, controller.finish_shop):
        old = controller.state
        action()
        recorder.decision(old, controller.state)
        clock.now += 2
        recorder.note_input()
        recorder.observe(controller.state, SHOP if controller.state.shop.finished is False
                         else RESULT_SCREEN)
    assert controller.state.skipped_games == (1,)
    old = controller.state
    controller.enter_next_shop()
    recorder.decision(old, controller.state)
    recorder.observe(controller.state, SHOP)
    events = log.events()
    visit = next(e for e in events if e["event"] == "shop")
    assert visit["week"] == 1 and visit["finished"]
    assert visit["coach_upgrades"] == ["bye_week"]
    assert {"card_id": "bye_week", "section": "coach_upgrades", "cost": 6,
            "rarity": "very_rare"} in visit["purchases"]
    assert visit["decisions"] == {"buy": 1, "next_day": 1, "finish_shop": 1}
    assert visit["ap_spent"] == 7 and visit["ap_saved"] == visit["ap_left"] == 5
    assert visit["ap_wasted"] == 0  # it carries over the Bye Week
    bye = next(e for e in events if e["event"] == "bye")
    assert bye["week"] == 1 and bye["label"] == "WEEK 01"
    assert bye["decisions"] == {"open_next_shop": 1}


# -- resume, failures, privacy, and gameplay identity -----------------------------------


@pytest.mark.slow
def test_resume_appends_to_the_same_file_and_keeps_the_open_segment(tmp_path: Path) -> None:
    clock = FakeClock()
    first = _desktop(tmp_path, clock, playtest=True)
    first.start_new_run(FootballAIDifficulty.STANDARD)
    rng = random.Random(4)
    _play_until(first, rng, _mid_match, clock)
    first.quit()  # saves the run and records the open match
    files = _log_files(tmp_path)
    assert len(files) == 1
    before = files[0].read_text(encoding="utf-8")
    assert json.loads(before.splitlines()[-1])["event"] == "session_end"
    first_part = json.loads(before.splitlines()[-1])["open_segment"]
    assert first_part["kind"] == "match" and sum(first_part["time"].values()) > 0

    second = _desktop(tmp_path, clock)
    assert second.playtest is not None
    second.continue_run()  # menu time before CONTINUE RUN is not run time
    _play_until(second, rng, _in_second_shop, clock)
    second.run_screen._quit_run()
    assert _log_files(tmp_path) == files
    text = files[0].read_text(encoding="utf-8")
    assert text.startswith(before)
    events = list(read_events(files[0]))
    kinds = [event["event"] for event in events]
    assert kinds.count("run_start") == 1 and kinds.count("resumed") == 1
    resumed = next(event for event in events if event["event"] == "resumed")
    assert resumed["source"] == "save"
    match = next(event for event in events if event["event"] == "match")
    assert match["partial"] is False
    assert match["active_seconds"] > sum(first_part["time"].values())


@pytest.mark.slow
def test_write_errors_are_swallowed(tmp_path: Path) -> None:
    (tmp_path / PLAYTEST_DIR_NAME).write_text("not a folder", encoding="utf-8")
    clock = FakeClock()
    desktop = _desktop(tmp_path, clock, playtest=True)
    desktop.start_new_run(FootballAIDifficulty.STANDARD)
    _play_until(desktop, random.Random(3), _mid_match, clock)
    assert desktop.playtest is not None and desktop.playtest.log.failed
    desktop.run_screen._quit_run()
    desktop.quit()
    assert PlaytestLogFile(tmp_path / "missing" / "\0bad").append({"event": "x"}) is False


@pytest.mark.slow
def test_a_recorder_failure_stops_only_the_log(tmp_path: Path, monkeypatch) -> None:
    clock = FakeClock()
    desktop = _desktop(tmp_path, clock, playtest=True)
    desktop.start_new_run(FootballAIDifficulty.STANDARD)

    def broken(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(desktop.playtest, "observe", broken)
    _ui_step(desktop, random.Random(3), clock)
    assert desktop.playtest is None
    _play_until(desktop, random.Random(3), _mid_match, clock)  # the run plays on


@pytest.mark.slow
def test_the_file_holds_no_typed_names_paths_or_machine_details(tmp_path: Path) -> None:
    clock = FakeClock()
    desktop = _desktop(tmp_path, clock, playtest=True)
    desktop.start_new_run(FootballAIDifficulty.STANDARD)
    rng = random.Random(4)
    _play_until(desktop, rng, _mid_match, clock)
    desktop.quit()
    resumed = _desktop(tmp_path, clock)
    resumed.continue_run()
    _play_until(resumed, rng, _in_second_shop, clock)
    resumed.run_screen._quit_run()
    text = _log_files(tmp_path)[0].read_text(encoding="utf-8")
    forbidden = [TEAM_NAME, TEAM_NAME.upper(), str(tmp_path), str(Path.home()),
                 os.sep + "Users" + os.sep, getpass.getuser(), socket.gethostname()]
    for value in forbidden:
        assert value not in text, value
    # Timestamps are UTC only.
    assert all(json.loads(line)["utc"].endswith("Z") for line in text.splitlines())


@pytest.mark.slow
def test_gameplay_and_save_are_identical_with_the_log_on_or_off(tmp_path: Path) -> None:
    results = []
    for enabled in (False, True):
        folder = tmp_path / ("on" if enabled else "off")
        clock = FakeClock()
        desktop = _desktop(folder, clock, seed=21, playtest=enabled)
        desktop.start_new_run(FootballAIDifficulty.STANDARD)
        rng = random.Random(8)
        _play_until(desktop, rng, _mid_match, clock)
        desktop.quit()
        controller = desktop.run_screen.controller
        results.append(((folder / RUN_FILE_NAME).read_bytes(),
                        json.dumps(controller.to_save_data(), sort_keys=True),
                        controller._match_seed_rng.getstate()))
        assert bool(_log_files(folder)) is enabled
    assert results[0] == results[1]


def test_find_run_log_matches_only_its_run(tmp_path: Path) -> None:
    (tmp_path / "2026-01-01_run-abcdef12.jsonl").write_text("", encoding="utf-8")
    assert find_run_log(tmp_path, "abcdef12").name == "2026-01-01_run-abcdef12.jsonl"
    assert find_run_log(tmp_path, "00000000") is None
    assert find_run_log(tmp_path, "../x") is None


# -- the summary script ----------------------------------------------------------------

SAMPLE_LOG = [
    {"event": "run_start", "utc": "2026-11-29T10:00:00Z", "format": 1, "run_id": "abc12345",
     "difficulty": "standard", "app_version": "0.1.0", "commit": None, "resumed": False},
    {"event": "draft", "utc": "2026-11-29T10:01:30Z", "active_seconds": 90, "wall_seconds": 95,
     "time": {"draft": 90}, "decisions": {"draft_player": 8}, "coach_pair": ["air_raid", "run_stop"]},
    {"event": "shop", "utc": "2026-11-29T10:03:00Z", "week": 1, "active_seconds": 60,
     "wall_seconds": 70, "ap_start": 12, "ap_spent": 10, "ap_wasted": 2,
     "purchases": [{"card_id": "x", "cost": 4}], "next_days": 1, "unlocks": [], "removals": [],
     "transfers": [], "coach_upgrades": []},
    {"event": "match", "utc": "2026-11-29T10:12:00Z", "week": 1, "active_seconds": 540,
     "wall_seconds": 600, "rival": "Cobras", "difficulty": "standard", "score": [28, 10],
     "result": "W", "overtime": False, "complete": True,
     "time": {"offense_call": 240, "defense_call": 30, "other_decision": 20, "replay": 180,
              "result_box": 30, "result_screen": 40},
     "decisions": {"offensive_play": 34, "defense_call": 6, "open_next_shop": 1},
     "teams": {"human": {"snaps": 34, "yards": 270, "yards_per_snap": 7.94,
                         "gains": {"loss": 2, "0-5": 10, "6-14": 18, "15-19": 2, "20+": 2},
                         "breakaways": 1, "turnovers": 0, "drives": 6, "scoring_drives": 4,
                         "drive_points": 28, "points_per_drive": 4.67, "three_and_outs": 1},
               "rival": {"snaps": 36, "yards": 180, "yards_per_snap": 5.0,
                         "gains": {"loss": 4, "0-5": 20, "6-14": 10, "15-19": 1, "20+": 1},
                         "breakaways": 0, "turnovers": 1, "drives": 6, "scoring_drives": 2,
                         "drive_points": 10, "points_per_drive": 1.67, "three_and_outs": 2}}},
    {"event": "shop", "utc": "2026-11-29T10:13:00Z", "week": 2, "active_seconds": 45,
     "wall_seconds": 45, "ap_start": 12, "ap_spent": 12, "ap_wasted": 0, "purchases": [],
     "next_days": 0, "unlocks": [], "removals": [],
     "transfers": [{"position": "qb", "tier": "rare", "type_id": "mesh_reader", "cost": 4}],
     "coach_upgrades": ["film_room"]},
    "this line was cut short by a crash {",
    {"event": "run_end", "utc": "2026-11-29T10:14:00Z", "outcome": "quit", "record": "1-0",
     "weeks_reached": 2, "active_minutes": 12.25},
]


def _load_summary_script():
    spec = importlib.util.spec_from_file_location("summarize_playtest_log", SUMMARY_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_summary_script_reports_a_sample_log(tmp_path: Path) -> None:
    log = tmp_path / "2026-11-29_run-abc12345.jsonl"
    log.write_text("\n".join(line if isinstance(line, str) else json.dumps(line)
                             for line in SAMPLE_LOG) + "\n", encoding="utf-8")
    module = _load_summary_script()
    for target in (log, tmp_path):
        output = io.StringIO()
        with redirect_stdout(output):
            assert module.main([str(target)]) == 0
        report = output.getvalue()
        assert "Active 12.2 min" in report or "Active 12.3 min" in report
        assert "under the 15-30 minute goal" in report
        assert "Choosing plays 4.0 (44%)" in report
        assert "Replays 3.0 (33%)" in report
        assert "Cobras (S)" in report and "28-10" in report and "7.94" in report
        assert "67%" in report  # 4 of 6 drives scored
        assert "AP wasted per visit: 1.0" in report
        assert "wk2 qb rare (mesh_reader)" in report and "wk2 film_room" in report
        assert "Replays 2x faster: saves 1.5 min" in report
        assert "12-minute halves" in report
        assert "open next shop" not in report


def test_summary_script_handles_a_missing_path(tmp_path: Path) -> None:
    module = _load_summary_script()
    assert module.main([str(tmp_path / "nothing")]) == 1
