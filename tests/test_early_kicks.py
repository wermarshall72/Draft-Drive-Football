"""Early kicks: punts and field goals on downs 1-3 (KICK menu, AI end-of-half field goal),
plus the long-field-goal odds that fall to 0% at 77 yards."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import copy
import json
import random
from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football_enums import (
    FootballAutomaticAction,
    FootballAwaitedAction,
    FootballFourthDownAction,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_controller import FootballGameController
from src.engine.football_run_state import FootballHumanDecision
from src.engine.football_kicking import (
    _FIELD_GOAL_DISTANCE_RATES,
    field_goal_distance_for_position,
    FIELD_GOAL_MAX_DISTANCE,
    field_goal_success_probability,
)
from src.engine.football_rules import FIELD_GOAL_CLOCK_SECONDS, PUNT_CLOCK_SECONDS
from src.engine.football_simulator import FootballMatchSimulator
from src.persistence.migrations import CURRENT_SCHEMA_VERSION, migrate_payload
from src.ui.football_match_events import outcome
from src.ui.football_match_kick import (
    KICK_CONFIRM, KICK_LABEL, KICK_MENU, NO_LABEL, PUNT_DETAIL, PUNT_OPTION, YES_LABEL,
    field_goal_odds, kick_button_rect,
)
from src.ui.football_ui_kit import text_audit
from src.ui.football_match_layout import STRIP_RECT

from football_run_driver import new_controller, step
from test_football_desktop import _new_desktop, _play_human_decision, _start_match, _surface
from test_football_simulator import SequenceRNG, _match_state

A = FootballTeamSide.TEAM_A
B = FootballTeamSide.TEAM_B
PUNT = FootballFourthDownAction.PUNT
FG = FootballFourthDownAction.FIELD_GOAL


# -- long field goals ---------------------------------------------------------------


def test_field_goal_odds_are_unchanged_through_67_yards() -> None:
    for distance, rate in _FIELD_GOAL_DISTANCE_RATES[1:]:  # 17 yds and shorter: 97%
        assert field_goal_success_probability(distance) == pytest.approx(rate)
    # Between table points the old linear interpolation still holds.
    assert field_goal_success_probability(64.5) == pytest.approx((0.385 + 0.10) / 2)
    assert field_goal_success_probability(10.0) == pytest.approx(0.97)


def test_field_goal_odds_fall_linearly_to_zero_at_77_yards_and_stay_zero() -> None:
    assert FIELD_GOAL_MAX_DISTANCE == 77.0
    assert field_goal_success_probability(69.5) == pytest.approx(0.075)
    assert field_goal_success_probability(72.0) == pytest.approx(0.05)
    assert field_goal_success_probability(77.0) == pytest.approx(0.0)
    for distance in (77.5, 80.0, 100.0, 117.0):
        assert field_goal_success_probability(distance) == 0.0
        assert field_goal_success_probability(distance, 0.5) == 0.0  # bonuses can't reach
    # Bonuses still add inside the range.
    assert field_goal_success_probability(72.0, 0.05) == pytest.approx(0.10)


# -- engine -------------------------------------------------------------------------


def _kick_simulator(down: int, position: float, seed: int, **overrides) -> FootballMatchSimulator:
    awaited = (FootballAwaitedAction.FOURTH_DOWN_DECISION if down == 4
               else FootballAwaitedAction.OFFENSIVE_PLAY)
    return FootballMatchSimulator(_match_state(
        down=down, yards_to_go=7.0, offense_field_position=position, random_seed=seed,
        awaited_action=awaited, **overrides,
    ))


def _kick(simulator: FootballMatchSimulator, down: int, decision):
    if down == 4:
        return simulator.resolve_fourth_down(decision)
    return simulator.resolve_early_kick(decision)


@pytest.mark.parametrize("decision", (PUNT, FG))
@pytest.mark.parametrize("down", (1, 2, 3))
def test_early_kicks_resolve_exactly_like_fourth_down_kicks(decision, down) -> None:
    outcomes = set()
    for seed in range(60):
        position = 45.0 if decision is PUNT else 55.0 + seed % 30
        fourth = _kick_simulator(4, position, seed)
        early = _kick_simulator(down, position, seed)
        fourth_state = _kick(fourth, 4, decision)
        early_state = _kick(early, down, decision)
        kick_index = next(i for i, event in enumerate(early_state.match_events)
                          if event.action is decision)
        early_event = early_state.match_events[kick_index]
        assert early_event.kick_down == down
        assert early_event.card_id is None  # no card is played
        events = list(early_state.match_events)
        events[kick_index] = replace(early_event, kick_down=None)
        # Same odds, blocks, returns, clock, score, kickoff, hands, and RNG states.
        assert tuple(events) == fourth_state.match_events
        assert replace(early_state, match_events=()) == replace(fourth_state, match_events=())
        assert early.rng.getstate() == fourth.rng.getstate()
        outcomes.add((early_event.points_scored, early_event.blocked))
    if decision is FG:
        assert {(3, False), (0, False)} <= outcomes  # both makes and misses were compared


@pytest.mark.parametrize(
    "state",
    [
        dict(down=4, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY),
        dict(down=4, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION),
        dict(down=1, awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME),
        dict(down=1, awaited_action=FootballAwaitedAction.CONVERSION),
    ],
)
def test_early_kicks_are_rejected_outside_downs_1_to_3_of_a_play_call(state) -> None:
    simulator = FootballMatchSimulator(_match_state(**state))
    before, rng = simulator.state, simulator.rng.getstate()
    for decision in (PUNT, FG):
        with pytest.raises(ValueError):
            simulator.resolve_early_kick(decision)
    assert simulator.state == before and simulator.rng.getstate() == rng


def test_go_for_it_is_not_an_early_kick() -> None:
    simulator = _kick_simulator(2, 50.0, 3)
    with pytest.raises(ValueError, match="punt or a field goal"):
        simulator.resolve_early_kick(FootballFourthDownAction.GO_FOR_IT)


def test_early_punt_ends_the_drive_resets_hands_and_uses_ten_seconds() -> None:
    simulator = _kick_simulator(2, 30.0, 5)
    simulator.rng = SequenceRNG((0.99, 0.99), gauss_values=(40.0, 8.0))
    clock = simulator.state.game_clock_seconds
    state = simulator.resolve_early_kick(PUNT)
    event = state.match_events[-1]
    assert event.action is PUNT and event.kick_down == 2
    assert event.clock_seconds_used == PUNT_CLOCK_SECONDS == 10
    assert state.game_clock_seconds == clock - PUNT_CLOCK_SECONDS
    assert state.possession is B and state.down == 1
    assert state.offense_field_position == 30.0  # 100 - (30 + 40)
    assert state.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME
    assert state.current_drive_defensive_scheme is None
    # End of drive: the kicking offense back to three plays, the defense to two schemes.
    assert len(state.team_a_offense_deck.hand) == 3
    assert len(state.team_b_defense_deck.hand) == 2


def test_made_early_field_goal_scores_uses_five_seconds_and_kicks_off() -> None:
    simulator = _kick_simulator(3, 80.0, 5)
    simulator.rng = SequenceRNG((0.99, 0.0), gauss_values=(60.0, 0.0))
    clock = simulator.state.game_clock_seconds
    state = simulator.resolve_early_kick(FG)
    kick = next(event for event in state.match_events if event.action is FG)
    assert kick.points_scored == 3 and kick.kick_down == 3
    assert kick.field_goal_distance == field_goal_distance_for_position(80.0)
    assert kick.clock_seconds_used == FIELD_GOAL_CLOCK_SECONDS == 5
    assert state.team_a_score == 3
    assert state.match_events[-1].action is FootballAutomaticAction.KICKOFF
    assert state.possession is B
    assert state.game_clock_seconds <= clock - FIELD_GOAL_CLOCK_SECONDS


def test_field_goals_may_be_tried_from_any_distance() -> None:
    simulator = _kick_simulator(1, 5.0, 9)  # a 105-yard try: 0% to make
    state = simulator.resolve_early_kick(FG)
    kick = state.match_events[-1]
    assert kick.action is FG and kick.points_scored == 0 and kick.field_goal_distance == 105.0
    assert state.possession is B


@pytest.mark.parametrize("decision", (PUNT, FG))
def test_blocked_early_kick_recovered_by_the_kickers_goes_over_at_the_mirrored_spot(decision) -> None:
    simulator = _kick_simulator(2, 40.0, 5)
    # Blocked, then the kicking team recovers 6 yards behind the line.
    simulator.rng = SequenceRNG((0.0, 0.99), gauss_values=(6.0,))
    state = simulator.resolve_early_kick(decision)
    event = state.match_events[-1]
    assert event.blocked and event.kick_down == 2
    assert state.possession is B and state.down == 1
    assert state.offense_field_position == 100.0 - 34.0


def test_early_kick_events_say_their_down_on_the_strip_and_play_log() -> None:
    punt = _kick_simulator(2, 30.0, 5)
    punt.rng = SequenceRNG((0.99, 0.99), gauss_values=(41.0, 8.0))
    state = punt.resolve_early_kick(PUNT)
    told = outcome(state.match_events[-1], None, "Owls", "Hawks")
    assert told.headline == "PUNT ON 2ND DOWN · 41 YARDS"

    kick = _kick_simulator(3, 65.0, 5)
    kick.rng = SequenceRNG((0.99, 0.0))
    state = kick.resolve_early_kick(FG)
    event = next(event for event in state.match_events if event.action is FG)
    before = replace(event, possession=A, points_scored=0, scoring_team=None, team_a_score=0)
    told = outcome(event, before, "Owls", "Hawks")
    assert told.headline == "FIELD GOAL GOOD · 45 YDS"
    assert told.detail == "+3 · ON 3RD DOWN · OWLS"

    fourth = _kick_simulator(4, 30.0, 5)
    fourth.rng = SequenceRNG((0.99, 0.99), gauss_values=(41.0, 8.0))
    state = fourth.resolve_fourth_down(PUNT)
    assert outcome(state.match_events[-1], None, "Owls", "Hawks").headline == "PUNT · 41 YARDS"


# -- controller and AI ----------------------------------------------------------------


def _human_offense(controller: FootballGameController, rng: random.Random, downs=(2,)):
    while True:
        state = controller.state
        if (state.human_decision is FootballHumanDecision.OFFENSIVE_PLAY
                and state.match.down in downs and state.match.game_clock_seconds > 30):
            return
        if not step(controller, rng):
            pytest.fail("The run ended before the human had the ball on the requested down.")


def test_controller_kicks_on_the_human_play_call_and_rejects_fourth_down() -> None:
    controller = new_controller(3)
    rng = random.Random(3)
    _human_offense(controller, rng)
    events = len(controller.state.match.match_events)
    controller.choose_early_kick(PUNT)
    kick = controller.state.match.match_events[events]
    assert kick.action is PUNT and kick.kick_down == 2
    with pytest.raises(ValueError):
        controller.choose_early_kick(FootballFourthDownAction.GO_FOR_IT)
    while controller.state.human_decision is not FootballHumanDecision.FOURTH_DOWN:
        if not step(controller, rng):
            pytest.fail("No fourth down was reached.")
    with pytest.raises(ValueError):
        controller.choose_early_kick(FG)


def _ai_state(*, down=3, clock=15, position=70.0, period=1, score=(0, 0), **overrides):
    return _match_state(
        possession=B, down=down, yards_to_go=6.0, offense_field_position=position,
        game_clock_seconds=clock, period=period, team_a_score=score[0], team_b_score=score[1],
        awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY, **overrides,
    )


@pytest.mark.parametrize("difficulty", list(FootballAIDifficulty))
def test_ai_kicks_an_end_of_half_field_goal_on_its_last_snap(difficulty) -> None:
    # The full rules are in test_ai_kicking.py (plan step 16).
    ai = FootballAI(B, difficulty, 11)
    for state in (
        _ai_state(),  # end of the first half, 40 yards
        _ai_state(down=1),  # any of downs 1-3
        _ai_state(period=2, score=(9, 6)),  # down 3: a make ties
        _ai_state(period=1, score=(30, 0)),  # any margin before halftime
    ):
        rng = ai._rng.getstate()
        assert ai.choose_action(state) is FG
        assert ai._rng.getstate() == rng  # no random draws


@pytest.mark.parametrize("difficulty", list(FootballAIDifficulty))
def test_ai_does_not_kick_early_otherwise(difficulty) -> None:
    ai = FootballAI(B, difficulty, 11)
    for state in (
        _ai_state(clock=200),  # time for more snaps
        _ai_state(clock=130),  # the next snap stops at 2:00
        _ai_state(position=30.0),  # an 80-yard try
        _ai_state(period=2, score=(10, 0)),  # down 10: still losing by 7
        _ai_state(period=2, clock=5, score=(13, 6)),  # down 7
        _ai_state(period=3, clock=10, score=(17, 17)),  # overtime: no clock rule
    ):
        assert isinstance(ai.choose_action(state), OffensivePlayAction)


@pytest.mark.slow
def test_ai_early_kicks_in_full_runs_are_only_last_snap_field_goals() -> None:
    # Every match of each run is checked (it was only each run's last match, over six runs).
    for seed in range(3):
        controller = new_controller(seed)
        rng = random.Random(seed)
        matches = {}
        while step(controller, rng):
            match = controller.state.match
            if match is not None:
                matches[controller.state.game_number] = match
        assert matches
        for match in matches.values():
            events = match.match_events
            for index, event in enumerate(events):
                if event.kick_down is None:
                    continue
                before = events[index - 1]
                assert before.possession is B  # the human never kicked early in the driver
                assert event.action is FG
                if event.period >= 3:  # overtime, second team, tied, 3rd down
                    assert event.kick_down == 3
                else:  # a snap of the AI's longest card could end the half
                    assert before.game_clock_seconds <= 35


@pytest.mark.slow
def test_ai_early_kick_is_deterministic_per_seed() -> None:
    def run(seed: int):
        controller = new_controller(seed)
        rng = random.Random(seed)
        while step(controller, rng):
            pass
        return controller.to_save_data()

    assert run(4) == run(4)


# -- saves ----------------------------------------------------------------------------


@pytest.mark.slow
def test_run_saved_right_after_an_early_kick_resumes_identically() -> None:
    controller = new_controller(8)
    rng = random.Random(8)
    _human_offense(controller, rng, downs=(1, 2, 3))
    controller.choose_early_kick(FG)
    assert any(event.kick_down for event in controller.state.match.match_events)
    data = json.loads(json.dumps(controller.to_save_data()))
    assert any("kick_down" in event for event in data["simulator"]["state"]["match_events"])
    restored = FootballGameController.from_save_data(data)
    assert restored.to_save_data() == controller.to_save_data()
    rng_a, rng_b = random.Random(80), random.Random(80)
    for _ in range(400):
        moved_a, moved_b = step(controller, rng_a), step(restored, rng_b)
        assert moved_a == moved_b
        if not moved_a:
            break
    assert restored.to_save_data() == controller.to_save_data()


def test_version_5_saves_migrate_to_version_6_unchanged() -> None:
    assert CURRENT_SCHEMA_VERSION >= 6
    controller = new_controller(8)
    rng = random.Random(8)
    _human_offense(controller, rng)
    payload = {"run": json.loads(json.dumps(controller.to_save_data()))}
    original = copy.deepcopy(payload)
    assert migrate_payload(payload, 5, to_version=6) == original
    assert payload == original


# -- the KICK menu --------------------------------------------------------------------


def _desktop_on_offense(tmp_path: Path, downs=(2,)):
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    for _ in range(400):
        state = desktop.football_controller.state
        if (state.human_decision is FootballHumanDecision.OFFENSIVE_PLAY
                and state.match.down in downs and state.match.game_clock_seconds > 30):
            _draw(desktop)
            return desktop
        _play_human_decision(desktop)
    pytest.fail("The human never had the ball on the requested down.")


def _draw(desktop):
    screen = desktop.run_screen
    desktop.router.draw(_surface())
    if screen.match_screen.playback.blocking():
        screen.match_screen.playback.finish()
        desktop.router.draw(_surface())
    return screen.buttons


def _key(desktop, key) -> None:
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": 0, "unicode": ""}))
    _draw(desktop)


def _click(desktop, pos) -> None:
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1}))
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": pos, "button": 1}))
    _draw(desktop)


def _labels(desktop) -> list[str]:
    return [button.label for button in desktop.run_screen.buttons]


@pytest.mark.slow
def test_kick_button_shows_only_on_downs_1_to_3_of_the_human_offense(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    shown = {True: 0, False: 0}
    for _ in range(600):
        buttons = _draw(desktop)
        state = desktop.football_controller.state
        if state.phase.value != "match":
            break
        expected = (state.human_decision is FootballHumanDecision.OFFENSIVE_PLAY
                    and 1 <= state.match.down <= 3)
        assert (KICK_LABEL in [b.label for b in buttons]) is expected
        shown[expected] += 1
        if state.human_decision is FootballHumanDecision.FOURTH_DOWN:
            assert {"PUNT", "GO FOR IT"} <= {b.label for b in buttons}
        _play_human_decision(desktop)
    assert shown[True] and shown[False]


def test_kick_button_hides_during_replays_and_other_popups(tmp_path: Path) -> None:
    desktop = _desktop_on_offense(tmp_path)
    screen = desktop.run_screen.match_screen
    screen.open_play_log()
    _draw(desktop)
    assert KICK_LABEL not in _labels(desktop)
    assert not screen.kick_shown
    screen.close_popups()
    assert KICK_LABEL in [b.label for b in _draw(desktop)]


def test_k_opens_the_dropdown_with_the_live_field_goal_odds(tmp_path: Path) -> None:
    desktop = _desktop_on_offense(tmp_path)
    match = desktop.football_controller.state.match
    _key(desktop, pygame.K_k)
    screen = desktop.run_screen.match_screen
    assert screen.popup.kind == KICK_MENU
    distance, chance = field_goal_odds(match)
    assert distance == round(field_goal_distance_for_position(match.offense_field_position))
    assert _labels(desktop) == [PUNT_OPTION, f"KICK FG · {distance} YDS · {chance}%"]
    assert desktop.run_screen.focus_index == 0
    _key(desktop, pygame.K_DOWN)
    assert desktop.run_screen.focus_index == 1
    _key(desktop, pygame.K_ESCAPE)
    assert screen.popup.kind is None
    _key(desktop, pygame.K_k)
    _key(desktop, pygame.K_k)  # K closes it again
    assert screen.popup.kind is None


@pytest.mark.parametrize(
    ("index", "question"),
    [(0, "Are you sure you want to Punt?"), (1, "Are you sure you want to Kick FG?")],
)
def test_choosing_an_option_asks_yes_or_no_inside_the_popup(tmp_path: Path, index, question) -> None:
    desktop = _desktop_on_offense(tmp_path)
    match = desktop.football_controller.state.match
    _key(desktop, pygame.K_k)
    for _ in range(index):
        _key(desktop, pygame.K_DOWN)
    with text_audit() as records:
        _key(desktop, pygame.K_RETURN)
    screen = desktop.run_screen.match_screen
    assert screen.popup.kind == KICK_CONFIRM
    texts = [text for text, _rect, _box in records]
    assert question in texts
    distance, chance = field_goal_odds(match)
    detail = PUNT_DETAIL if index == 0 else f"{distance}-yard field goal · {chance}% to make · ends your drive"
    assert detail in texts
    buttons = desktop.run_screen.buttons
    assert [b.label for b in buttons] == [YES_LABEL, NO_LABEL]
    assert buttons[0].variant == "popup-primary"
    panel = screen.kick_panel_rect
    assert all(panel.contains(button.rect) for button in buttons)
    for text, rect, box in records:
        if text in (question, detail):
            assert box.contains(rect), text


def _match_snapshot(desktop):
    return desktop.football_controller.to_save_data()


@pytest.mark.parametrize("close", ("no", "escape", "outside"))
def test_no_escape_or_an_outside_click_change_nothing(tmp_path: Path, tips_seen, close) -> None:
    desktop = _desktop_on_offense(tmp_path)
    before = _match_snapshot(desktop)
    hand = desktop.football_controller.state.match.team_a_offense_deck.hand
    _key(desktop, pygame.K_k)
    _key(desktop, pygame.K_DOWN)
    _key(desktop, pygame.K_RETURN)
    screen = desktop.run_screen.match_screen
    assert screen.popup.kind == KICK_CONFIRM
    if close == "no":
        no = next(b for b in desktop.run_screen.buttons if b.label == NO_LABEL)
        _click(desktop, no.rect.center)
    elif close == "escape":
        _key(desktop, pygame.K_ESCAPE)
    else:
        _click(desktop, (40, 40))
    assert screen.popup.kind is None
    assert _match_snapshot(desktop) == before
    assert desktop.football_controller.state.match.team_a_offense_deck.hand == hand
    assert KICK_LABEL in _labels(desktop)
    assert any(b.variant == "hand-card" for b in desktop.run_screen.buttons)


def test_outside_click_closes_the_dropdown_without_playing_a_card(tmp_path: Path) -> None:
    desktop = _desktop_on_offense(tmp_path)
    before = _match_snapshot(desktop)
    card = next(b for b in _draw(desktop) if b.variant == "hand-card" and b.enabled)
    _key(desktop, pygame.K_k)
    _click(desktop, card.rect.center)
    assert desktop.run_screen.match_screen.popup.kind is None
    assert _match_snapshot(desktop) == before


def test_cards_cannot_be_played_while_the_menu_or_popup_is_open(tmp_path: Path) -> None:
    desktop = _desktop_on_offense(tmp_path)
    before = _match_snapshot(desktop)
    for opener in ((pygame.K_k,), (pygame.K_k, pygame.K_RETURN)):
        for key in opener:
            _key(desktop, key)
        assert all(b.variant not in ("hand-card", "hand-fallback")
                   for b in desktop.run_screen.buttons)
        _key(desktop, pygame.K_1)  # number keys do nothing while it is open
        screen = desktop.run_screen.match_screen
        screen.interaction.pointer = (640, 600)
        assert not screen.interaction.dragging
        assert _match_snapshot(desktop) == before
        _key(desktop, pygame.K_ESCAPE)


@pytest.mark.parametrize("decision", (PUNT, FG))
def test_yes_kicks_through_the_controller(tmp_path: Path, decision) -> None:
    desktop = _desktop_on_offense(tmp_path)
    events = len(desktop.football_controller.state.match.match_events)
    down = desktop.football_controller.state.match.down
    kick = next(b for b in _draw(desktop) if b.label == KICK_LABEL)
    _click(desktop, kick.rect.center)
    option = desktop.run_screen.buttons[0 if decision is PUNT else 1]
    _click(desktop, option.rect.center)
    yes = next(b for b in desktop.run_screen.buttons if b.label == YES_LABEL)
    _click(desktop, yes.rect.center)
    match = desktop.football_controller.state.match
    event = match.match_events[events]
    assert event.action is decision and event.kick_down == down
    assert desktop.run_screen.match_screen.popup.kind is None


def test_strip_text_fits_with_the_kick_button(tmp_path: Path) -> None:
    desktop = _desktop_on_offense(tmp_path)
    with text_audit() as records:
        _draw(desktop)
    strip = [(text, rect, box) for text, rect, box in records if STRIP_RECT.contains(box)]
    assert any("YOUR BALL" in text for text, _r, _b in strip)
    kick = kick_button_rect(STRIP_RECT)
    for text, rect, box in strip:
        assert box.contains(rect), text
        if text != KICK_LABEL:
            assert not rect.colliderect(kick), text
    assert any(text == KICK_LABEL and kick.contains(rect) for text, rect, _b in records)
