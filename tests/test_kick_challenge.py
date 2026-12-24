"""Challenge on the human's own failed kicks: missed or blocked field goals and blocked
punts (fourth-down and early kicks), restored to the moment before the kick."""

import json
import random
from dataclasses import replace

import pytest

from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_enums import (
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballTeamSide,
)
from src.engine.football_controller import FootballGameController
from src.engine.football_run_state import FootballHumanDecision
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_simulator import FootballMatchSimulator

from football_run_driver import new_controller, step
from test_football_simulator import SequenceRNG, _match_state

A = FootballTeamSide.TEAM_A
B = FootballTeamSide.TEAM_B
PUNT = FootballFourthDownAction.PUNT
FG = FootballFourthDownAction.FIELD_GOAL
CHALLENGE = FootballCardCopy("test:challenge", FootballBonusCardAction.CHALLENGE.value)


def _with_challenge(deck: FootballDeckState) -> FootballDeckState:
    return replace(deck, owned=deck.owned + (CHALLENGE,), hand=deck.hand + (CHALLENGE,))


def _simulator(down: int, position: float, **overrides) -> FootballMatchSimulator:
    plays = tuple(FootballCardCopy(f"test:offense:{card_id}", card_id) for card_id in OFFENSIVE_PLAY_CATALOG)
    deck = FootballDeckState(plays + (CHALLENGE,), draw_pile=plays[3:], hand=plays[:3] + (CHALLENGE,))
    awaited = (FootballAwaitedAction.FOURTH_DOWN_DECISION if down == 4
               else FootballAwaitedAction.OFFENSIVE_PLAY)
    return FootballMatchSimulator(_match_state(
        down=down, yards_to_go=6.0, offense_field_position=position, awaited_action=awaited,
        team_a_offense_deck=deck, **overrides,
    ))


def _kick(simulator: FootballMatchSimulator, down: int, decision):
    if down == 4:
        return simulator.resolve_fourth_down(decision)
    return simulator.resolve_early_kick(decision)


def _football(state):
    return (state.possession, state.down, state.yards_to_go, state.offense_field_position,
            state.team_a_score, state.team_b_score, state.awaited_action, state.period,
            state.current_drive_defensive_scheme)


def _challenge_restores(simulator: FootballMatchSimulator, before, kick_clock: int) -> None:
    copy_id = simulator.available_challenge_copy_id
    assert copy_id == CHALLENGE.copy_id
    after_kick = simulator.state.game_clock_seconds
    state = simulator.resolve_bonus_card(copy_id)
    assert _football(state) == _football(before)
    assert state.game_clock_seconds == after_kick == before.game_clock_seconds - kick_clock
    event = state.match_events[-1]
    assert event.action is FootballBonusCardAction.CHALLENGE
    assert event.reverses_event_sequences  # the kick (and anything after it) is overturned
    assert CHALLENGE not in state.team_a_offense_deck.hand
    assert simulator.available_challenge_copy_id is None


def test_fourth_down_missed_field_goal_can_be_challenged() -> None:
    simulator = _simulator(4, 60.0)
    simulator.rng = SequenceRNG((0.99, 0.99))  # not blocked, then missed
    before = simulator.state
    state = simulator.resolve_fourth_down(FG)
    assert state.match_events[-1].points_scored == 0 and state.possession is B
    assert simulator.kick_challenge_pending
    _challenge_restores(simulator, before, 5)
    assert simulator.state.awaited_action is FootballAwaitedAction.FOURTH_DOWN_DECISION


def test_early_blocked_field_goal_can_be_challenged_and_you_choose_again() -> None:
    simulator = _simulator(2, 60.0)
    simulator.rng = SequenceRNG((0.0, 0.99), gauss_values=(4.0,))  # blocked, kickers recover
    before = simulator.state
    state = simulator.resolve_early_kick(FG)
    assert state.match_events[-1].blocked and state.match_events[-1].kick_down == 2
    _challenge_restores(simulator, before, 5)
    assert simulator.state.down == 2
    assert simulator.state.awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY


@pytest.mark.parametrize("down", (2, 4))
def test_blocked_punt_can_be_challenged(down) -> None:
    simulator = _simulator(down, 30.0)
    simulator.rng = SequenceRNG((0.0, 0.0), gauss_values=(5.0,))  # blocked, defense returns 5
    before = simulator.state
    state = _kick(simulator, down, PUNT)
    assert state.match_events[-1].blocked and state.possession is B
    _challenge_restores(simulator, before, 10)


def test_blocked_field_goal_returned_for_a_touchdown_loses_its_points_on_challenge() -> None:
    simulator = _simulator(4, 70.0)
    simulator.rng = SequenceRNG((0.0, 0.0), gauss_values=(100.0,))  # blocked, defense returns it
    before = simulator.state
    state = simulator.resolve_fourth_down(FG)
    assert state.team_b_score == 6
    assert state.awaited_action is FootballAwaitedAction.CONVERSION and state.possession is B
    _challenge_restores(simulator, before, 5)
    assert simulator.state.team_b_score == 0


@pytest.mark.parametrize("down", (2, 4))
def test_made_field_goals_and_normal_punts_cannot_be_challenged(down) -> None:
    made = _simulator(down, 80.0)
    made.rng = SequenceRNG((0.99, 0.0))  # not blocked, made
    state = _kick(made, down, FG)
    assert state.team_a_score == 3
    assert made.available_challenge_copy_id is None and not made.kick_challenge_pending
    punt = _simulator(down, 30.0)
    punt.rng = SequenceRNG((0.99, 0.99), gauss_values=(40.0, 8.0))
    _kick(punt, down, PUNT)
    assert punt.available_challenge_copy_id is None and not punt.kick_challenge_pending


def test_rival_kicks_are_never_challengeable() -> None:
    simulator = _simulator(4, 60.0, possession=B)
    simulator.state = replace(
        simulator.state,
        team_b_offense_deck=_with_challenge(simulator.state.team_b_offense_deck),
    )
    simulator.rng = SequenceRNG((0.99, 0.99))
    simulator.resolve_fourth_down(FG)
    assert simulator.available_challenge_copy_id is None


def test_a_failed_kick_that_ends_the_half_cannot_be_challenged() -> None:
    simulator = _simulator(4, 60.0, game_clock_seconds=4)
    simulator.rng = SequenceRNG((0.99, 0.99))
    simulator.resolve_fourth_down(FG)
    assert simulator.state.period == 2
    assert simulator.available_challenge_copy_id is None


# -- the controller's prompt, and saving in the middle of it ----------------------------


def _human_kick_spot(seed: int) -> tuple[FootballGameController, random.Random]:
    """A run at the human's 1st-3rd down play call, deep in its own end, Challenge in hand."""
    controller = new_controller(seed)
    rng = random.Random(seed)
    while True:
        state = controller.state
        if (state.human_decision is FootballHumanDecision.OFFENSIVE_PLAY
                and state.match.down in (1, 2, 3) and state.match.game_clock_seconds > 60):
            break
        if not step(controller, rng):
            pytest.fail("The run ended before the human had the ball.")
    simulator = controller._simulator
    simulator.state = replace(
        simulator.state, offense_field_position=15.0,  # a 102-yard try: 0% to make
        team_a_offense_deck=_with_challenge(simulator.state.team_a_offense_deck),
    )
    return controller, rng


def test_controller_prompts_after_a_failed_early_field_goal_and_restores_it() -> None:
    controller, _ = _human_kick_spot(3)
    before = controller.state.match
    controller.choose_early_kick(FG)
    state = controller.state
    assert state.human_decision is FootballHumanDecision.CHALLENGE
    kick = state.match.match_events[-1]
    assert kick.action is FG and kick.points_scored == 0
    controller.respond_to_challenge(True)
    after = controller.state
    assert after.human_decision is FootballHumanDecision.OFFENSIVE_PLAY
    assert _football(after.match) == _football(before)
    assert after.match.game_clock_seconds == before.game_clock_seconds - 5


def test_declining_a_kick_challenge_plays_on() -> None:
    controller, _ = _human_kick_spot(3)
    controller.choose_early_kick(FG)
    controller.respond_to_challenge(False)
    state = controller.state
    assert state.human_decision is not FootballHumanDecision.CHALLENGE
    assert state.match.possession is B or state.match.status is FootballMatchStatus.COMPLETED


def test_no_prompt_without_a_challenge_card() -> None:
    controller = new_controller(3)
    rng = random.Random(3)
    while not (controller.state.human_decision is FootballHumanDecision.OFFENSIVE_PLAY
               and controller.state.match.down in (1, 2, 3)):
        assert step(controller, rng)
    deck = controller.state.match.team_a_offense_deck
    assert not any(card.card_id == CHALLENGE.card_id for card in deck.hand)
    controller._simulator.state = replace(controller._simulator.state, offense_field_position=15.0)
    controller.choose_early_kick(FG)
    assert controller.state.human_decision is not FootballHumanDecision.CHALLENGE


@pytest.mark.slow
def test_a_run_saved_at_the_kick_challenge_prompt_resumes_identically() -> None:
    controller, _ = _human_kick_spot(5)
    controller.choose_early_kick(FG)
    assert controller.state.human_decision is FootballHumanDecision.CHALLENGE
    data = json.loads(json.dumps(controller.to_save_data()))
    restored = FootballGameController.from_save_data(data)
    assert restored.state.human_decision is FootballHumanDecision.CHALLENGE
    assert restored.to_save_data() == controller.to_save_data()
    controller.respond_to_challenge(True)
    restored.respond_to_challenge(True)
    assert restored.to_save_data() == controller.to_save_data()
    rng_a, rng_b = random.Random(50), random.Random(50)
    for _ in range(300):
        moved_a, moved_b = step(controller, rng_a), step(restored, rng_b)
        assert moved_a == moved_b
        if not moved_a:
            break
    assert restored.to_save_data() == controller.to_save_data()


def test_fourth_down_go_for_it_never_opens_a_kick_prompt() -> None:
    controller = new_controller(4)
    rng = random.Random(4)
    while controller.state.human_decision is not FootballHumanDecision.FOURTH_DOWN:
        assert step(controller, rng)
    simulator = controller._simulator
    simulator.state = replace(
        simulator.state, team_a_offense_deck=_with_challenge(simulator.state.team_a_offense_deck),
    )
    controller.choose_fourth_down(FootballFourthDownAction.GO_FOR_IT)
    assert controller.state.human_decision is FootballHumanDecision.OFFENSIVE_PLAY


def test_challenge_card_text_names_kicks() -> None:
    from src.engine.football_decks import BONUS_CARD_CATALOG

    text = BONUS_CARD_CATALOG[FootballBonusCardAction.CHALLENGE.value].description
    assert "field goal" in text and "blocked punt" in text


# -- the end-of-drive trim never eats a Challenge the human could use -------------------


class _TurnoverRng(random.Random):
    def random(self) -> float:
        super().random()
        return 0.0

    def uniform(self, low: float, high: float) -> float:
        return (low + high) / 2


def _big_hand(seed: int, down: int, position: float, **overrides) -> FootballMatchSimulator:
    """Six plays plus Challenge in hand, so a drive's end must trim four cards."""
    plays = tuple(FootballCardCopy(f"test:offense:{card_id}", card_id) for card_id in OFFENSIVE_PLAY_CATALOG)
    deck = FootballDeckState(plays + (CHALLENGE,), draw_pile=plays[6:], hand=plays[:6] + (CHALLENGE,))
    awaited = (FootballAwaitedAction.FOURTH_DOWN_DECISION if down == 4
               else FootballAwaitedAction.OFFENSIVE_PLAY)
    return FootballMatchSimulator(_match_state(
        random_seed=seed, down=down, yards_to_go=6.0, offense_field_position=position,
        awaited_action=awaited, team_a_offense_deck=deck, **overrides,
    ))


@pytest.mark.parametrize("seed", range(20))
def test_the_trim_keeps_a_challenge_after_a_failed_kick(seed) -> None:
    simulator = _big_hand(seed, 4, 60.0)
    simulator.rng = SequenceRNG((0.99, 0.99))  # not blocked, then missed
    simulator.resolve_fourth_down(FG)
    hand = simulator.state.team_a_offense_deck.hand
    assert len(hand) == 3 and CHALLENGE in hand
    assert simulator.kick_challenge_pending


@pytest.mark.parametrize("seed", range(20))
def test_the_trim_keeps_a_challenge_after_a_turnover(seed) -> None:
    from src.engine.football_enums import DefensiveSchemeAction

    simulator = _big_hand(seed, 2, 40.0, current_drive_defensive_scheme=DefensiveSchemeAction.STOP_DEEP_PASS_S)
    simulator.rng = _TurnoverRng(seed)
    state = simulator.resolve_offensive_play(simulator.state.team_a_offense_deck.hand[0].copy_id)
    assert state.match_events[-1].play_result.turnover and state.possession is B
    hand = state.team_a_offense_deck.hand
    assert len(hand) == 3 and CHALLENGE in hand
    assert simulator.available_challenge_copy_id == CHALLENGE.copy_id


def test_other_drive_end_trims_stay_random() -> None:
    # A normal punt cannot be challenged, so its trim may still discard Challenge.
    trimmed = 0
    for seed in range(20):
        simulator = _big_hand(seed, 4, 30.0)
        simulator.rng = SequenceRNG((0.99, 0.99, 0.99))
        simulator.resolve_fourth_down(PUNT)
        trimmed += CHALLENGE not in simulator.state.team_a_offense_deck.hand
    assert 0 < trimmed < 20
