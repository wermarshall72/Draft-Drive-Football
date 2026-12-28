"""Plan step 15: the COIN TOSS popup, overtime presentation, and their wording."""

from __future__ import annotations

import json
import random
from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football_enums import (
    FootballAwaitedAction,
    FootballCoinTossAction as C,
    FootballMatchStatus,
    FootballTeamSide,
)
from src.engine.football_controller import FootballGameController
from src.engine.football_run_state import FootballHumanDecision
from src.ui.football_coin_toss import (
    CONTINUE_LABEL,
    KICKOFF_LABEL,
    RETURN_LABEL,
    HEADS_LABEL,
    KICK_OFF_LABEL,
    RECEIVE_LABEL,
    SPIN_MS,
    TAILS_LABEL,
    TossPhase,
    pending_toss,
)
from src.ui.football_match_events import clock_note, outcome
from src.ui.football_match_replay import log_period_label, period_banner, period_label
from src.ui.football_ui_kit import text_audit
from src.ui.football_match_screen import FootballMatchScreen
from tests.overtime_helpers import settle_toss
from tests.test_coin_toss_overtime import _ot_sim, _punt, _toss_sim
from tests.test_football_desktop import (
    _activate,
    _assert_text_fits,
    _draft_to_shop,
    _new_desktop,
    _recording_actions,
    _start_run,
    _surface,
)

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B


def _desktop_at_toss(tmp_path: Path, team_name: str = "Test Owls"):
    desktop = _new_desktop(tmp_path, team_name=team_name)
    _start_run(desktop)
    _draft_to_shop(desktop)
    _activate(desktop, "START MATCH")
    assert desktop.football_controller.state.human_decision is FootballHumanDecision.COIN_TOSS
    now = [1_000]
    screen = desktop.run_screen.match_screen
    screen.clock = lambda: now[0]
    desktop.router.draw(_surface())
    return desktop, screen, now


def _coin(desktop) -> str:
    """The coin the pending call will flip (read from a copy of the toss stream)."""
    rng = random.Random()
    rng.setstate(desktop.football_controller._simulator._toss_rng.getstate())
    return "heads" if rng.random() < 0.5 else "tails"


def _key(desktop, key) -> None:
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": 0, "unicode": ""}))
    desktop.router.draw(_surface())


def _click(desktop, pos) -> None:
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        desktop.router.handle_event(pygame.event.Event(kind, {"pos": pos, "button": 1}))
    desktop.router.draw(_surface())


def _labels(screen) -> list[str]:
    return [button.label for button in screen.toss_buttons]


def test_keys_call_spin_skip_and_choose(tmp_path: Path) -> None:
    desktop, screen, now = _desktop_at_toss(tmp_path)
    assert screen.toss.phase is TossPhase.CALL and _labels(screen) == [HEADS_LABEL, TAILS_LABEL]
    _key(desktop, pygame.K_1)  # number keys and other keys do nothing
    assert desktop.football_controller.state.human_decision is FootballHumanDecision.COIN_TOSS
    won = _coin(desktop) == "heads"
    _key(desktop, pygame.K_h)
    assert screen.toss.phase is TossPhase.SPIN and _labels(screen) == []
    now[0] += SPIN_MS // 2
    desktop.router.draw(_surface())
    assert screen.toss.phase is TossPhase.SPIN
    _key(desktop, pygame.K_RETURN)  # Enter skips the spin
    state = desktop.football_controller.state
    if won:
        assert screen.toss.phase is TossPhase.CHOICE
        assert _labels(screen) == [RECEIVE_LABEL, KICK_OFF_LABEL]
        _key(desktop, pygame.K_RIGHT)
        assert screen.toss_focus == 1
        _key(desktop, pygame.K_RETURN)
        assert desktop.football_controller.state.match.opening_possession is B
        assert screen.toss is None
    else:
        assert screen.toss.phase is TossPhase.RIVAL and _labels(screen) == [
            KICKOFF_LABEL if screen.toss.rival_choice is C.RECEIVE else RETURN_LABEL]
        assert state.human_decision is not FootballHumanDecision.TOSS_CHOICE
        _key(desktop, pygame.K_SPACE)
        assert screen.toss is None


def test_clicks_call_and_a_click_skips_the_spin(tmp_path: Path) -> None:
    desktop, screen, now = _desktop_at_toss(tmp_path)
    won = _coin(desktop) == "tails"
    tails = next(button for button in screen.toss_buttons if button.label == TAILS_LABEL)
    _click(desktop, tails.rect.center)
    assert desktop.football_controller.state.match.match_events[0].action is C.CALL_TAILS
    assert screen.toss.phase is TossPhase.SPIN
    _click(desktop, (5, 5))  # anywhere skips the spin
    assert screen.toss.phase is (TossPhase.CHOICE if won else TossPhase.RIVAL)
    if won:
        receive = next(button for button in screen.toss_buttons if button.label == RECEIVE_LABEL)
        _click(desktop, receive.rect.center)
        assert desktop.football_controller.state.match.opening_possession is A
    else:
        _click(desktop, screen.toss_buttons[0].rect.center)  # KICKOFF or RETURN
    assert screen.toss is None


def test_the_spin_ends_by_itself_and_esc_opens_the_pause_menu(tmp_path: Path) -> None:
    desktop, screen, now = _desktop_at_toss(tmp_path)
    _key(desktop, pygame.K_ESCAPE)
    assert screen.popup.kind == "pause"
    screen.close_popups()
    desktop.router.draw(_surface())
    assert screen.toss.phase is TossPhase.CALL
    _key(desktop, pygame.K_t)
    now[0] += SPIN_MS + 1
    desktop.router.draw(_surface())
    assert screen.toss.phase in (TossPhase.CHOICE, TossPhase.RIVAL)


def test_a_run_saved_mid_toss_shows_the_same_result_again(tmp_path: Path) -> None:
    desktop, screen, now = _desktop_at_toss(tmp_path)
    _key(desktop, pygame.K_h)
    controller = desktop.football_controller
    call = controller.state.match.match_events[0]
    restored = FootballGameController.from_save_data(json.loads(json.dumps(controller.to_save_data())))
    fresh = FootballMatchScreen(desktop.run_screen.theme, desktop.run_screen._small_font,
                                desktop.run_screen._label_font, clock=lambda: 0)
    fresh.draw(_surface(), restored.state, _recording_actions(), focus_index=0,
               hover_index=None, pressed_index=None, error=None)
    view = fresh.toss
    assert view is not None and view.coin == call.toss_result  # no spin on a restore
    assert view.phase is (TossPhase.CHOICE if call.toss_winner is A else TossPhase.RIVAL)
    if view.phase is TossPhase.RIVAL:
        fresh.close_toss()
        fresh.draw(_surface(), restored.state, _recording_actions(), focus_index=0,
                   hover_index=None, pressed_index=None, error=None)
        assert fresh.toss is None
        assert pending_toss(restored.state.match.match_events) == 0


@pytest.mark.parametrize("rival_wins", [False, True])
def test_every_toss_line_fits_with_long_names(tmp_path: Path, rival_wins: bool) -> None:
    desktop, screen, now = _desktop_at_toss(
        tmp_path, team_name="Northern Plains Agricultural Owls",
    )
    controller = desktop.football_controller
    controller._simulator.state = replace(
        controller._simulator.state,
        team_b=replace(controller._simulator.state.team_b,
                       team_name="Mountaineering Thunderhawks"),
    )
    desktop.run_screen.state = controller.state
    with text_audit() as records:
        desktop.router.draw(_surface())
    _assert_text_fits(records)
    face = _coin(desktop)
    call = {"heads": pygame.K_t, "tails": pygame.K_h}[face] if rival_wins else (
        {"heads": pygame.K_h, "tails": pygame.K_t}[face])
    _key(desktop, call)
    for step in (SPIN_MS // 3, SPIN_MS):
        now[0] += step
        with text_audit() as records:
            desktop.router.draw(_surface())
        _assert_text_fits(records)
    assert screen.toss.phase is (TossPhase.RIVAL if rival_wins else TossPhase.CHOICE)


# -- wording, banners, scoreboard ---------------------------------------------------------


def test_toss_and_overtime_wording() -> None:
    sim = _toss_sim()
    settle_toss(sim, B)
    call, choice = sim.state.match_events[:2]
    line = outcome(call, None, "Owls", "Hawks")
    assert line.headline == f"COIN TOSS · {call.toss_result.upper()}"
    assert line.detail.startswith("OWLS CALLED HEADS · ")
    text = outcome(choice, call, "Owls", "Hawks")
    assert text.headline in ("OWLS WILL KICK OFF", "HAWKS WILL RECEIVE")
    assert period_label(3) == "OT1" and period_label(4) == "OT2"
    assert log_period_label(4) == "OVERTIME · ROUND 2" and log_period_label(1) == "1ST HALF"

    ot = _ot_sim(B)
    choice = ot.state.match_events[-1]
    assert period_banner(choice, ot.state.match_events[-2]) == (
        "OVERTIME · ROUND 1 · YOU'RE ON DEFENSE FIRST"
    )
    _punt(ot)
    _punt(ot)  # a scoreless round: round 2, the human on offense first
    events = ot.state.match_events
    round_start = next(i for i, e in enumerate(events) if e.period == 4)
    assert period_banner(events[round_start], events[round_start - 1]) == (
        "OVERTIME · ROUND 2 · YOU'RE ON OFFENSE FIRST"
    )
    # Nothing about the clock in overtime.
    assert all(clock_note(ot.state, index) == "" for index in range(len(events)))
    assert "CLOCK" not in outcome(events[-1], events[-2], "Owls", "Hawks").detail


def test_the_overtime_scoreboard_shows_the_round_and_possession(tmp_path: Path) -> None:
    desktop, screen, now = _desktop_at_toss(tmp_path)
    controller = desktop.football_controller
    simulator = controller._simulator
    settle_toss(simulator, A)
    simulator.state = replace(
        simulator.state, period=3, game_clock_seconds=240,
        awaited_action=FootballAwaitedAction.COIN_TOSS,
        offense_field_position=75.0, possession=A, current_drive_defensive_scheme=None,
    )
    desktop.run_screen.state = controller.state
    screen.reset()
    screen.clock = lambda: now[0]
    with text_audit() as records:
        desktop.router.draw(_surface())
    texts = [text for text, _rect, _box in records]
    assert "OT1" in texts and any("COIN TOSS" in text for text in texts)
    assert not [text for text in texts if ":" in text and text[:1].isdigit()]  # no clock
    settle_toss(simulator, A)
    desktop.run_screen.state = controller.state
    screen.toss_closed.update(range(len(simulator.state.match_events)))
    with text_audit() as records:
        desktop.router.draw(_surface())
    _assert_text_fits(records)
    texts = [text for text, _rect, _box in records]
    assert any(text.startswith("1ST POSSESSION") for text in texts)
    # (The round banner itself is checked in test_toss_and_overtime_wording.)
    assert "—" in texts  # hand cards show no clock


def test_the_rival_drive_box_says_continue_in_overtime() -> None:
    from src.ui.football_match_replay import CONTINUE_BUTTON, rival_drive_end

    sim = _ot_sim(B)
    start = len(sim.state.match_events)
    _punt(sim)
    drive = rival_drive_end(sim.state.match_events, start, "Hawks")
    assert drive is not None and drive.headline == "HAWKS PUNT"
    assert drive.button == CONTINUE_BUTTON
    assert sim.state.status is FootballMatchStatus.IN_PROGRESS


@pytest.mark.parametrize("choice, overtime, label", [
    (C.RECEIVE, False, KICKOFF_LABEL), (C.KICK, False, RETURN_LABEL), (C.DEFENSE_FIRST, True, CONTINUE_LABEL)])
def test_the_rivals_choice_names_what_happens_next(choice, overtime, label) -> None:
    from src.ui.football_coin_toss import TossView, button_labels

    assert button_labels(TossView(TossPhase.RIVAL, overtime, rival_choice=choice)) == (label,)
