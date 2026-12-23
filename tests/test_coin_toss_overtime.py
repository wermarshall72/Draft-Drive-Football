"""Plan step 15: the coin toss and college overtime (engine, controller, save)."""

from __future__ import annotations

import copy
import json
import random
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAutomaticAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCoinTossAction as C,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_controller import FootballGameController
from src.engine.football_run_state import FootballHumanDecision
from src.engine.football_perk_context import used_bonus_copies
from src.engine.football_match_flow import (
    overtime_possession_number,
    overtime_round_offense,
    toss_winner,
)
from src.engine.football_rules import OVERTIME_PERIOD_SECONDS
from src.engine.football_simulator import FootballMatchSimulator
from src.persistence.migrations import CURRENT_SCHEMA_VERSION, migrate_payload
from tests.football_run_driver import new_controller
from tests.overtime_helpers import settle_toss
from tests.test_football_simulator import SequenceRNG, _match_state

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B


# -- helpers -----------------------------------------------------------------------------


def _toss_sim(seed: int = 17, **fields) -> FootballMatchSimulator:
    values = dict(awaited_action=FootballAwaitedAction.COIN_TOSS, random_seed=seed)
    values.update(fields)
    return FootballMatchSimulator(_match_state(**values))


def _ot_sim(first: FootballTeamSide = A, **fields) -> FootballMatchSimulator:
    sim = _toss_sim(period=3, game_clock_seconds=OVERTIME_PERIOD_SECONDS,
                    offense_field_position=75.0, **fields)
    settle_toss(sim, first)
    return sim


def _defend(sim, scheme=None) -> None:
    """The defense's call: ``scheme`` when given, else its first hand card."""
    assert sim.state.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME
    if scheme is None:
        defense = "team_b" if sim.state.possession is A else "team_a"
        scheme = getattr(sim.state, f"{defense}_defense_deck").hand[0].copy_id
    sim.select_defensive_scheme(scheme)


def _fourth_down(sim) -> None:
    _defend(sim)
    sim.state = replace(sim.state, down=4, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)


def _punt(sim) -> None:
    _fourth_down(sim)
    sim.rng = SequenceRNG()  # no block, no return
    sim.resolve_fourth_down(FootballFourthDownAction.PUNT)


def _field_goal(sim, *, made: bool = True) -> None:
    _fourth_down(sim)
    sim.rng = SequenceRNG((0.99, 0.0 if made else 0.99))
    sim.resolve_fourth_down(FootballFourthDownAction.FIELD_GOAL)


def _touchdown(sim) -> None:
    _defend(sim, DefensiveSchemeAction.DEEP_PASS)
    sim.state = replace(sim.state, offense_field_position=97.0, yards_to_go=3.0)
    sim.rng = SequenceRNG((0.99,), (1.0,))
    sim.resolve_offensive_play(OffensivePlayAction.RB_RUN)


def _extra_point(sim, *, good: bool = True) -> None:
    assert sim.state.awaited_action is FootballAwaitedAction.CONVERSION
    sim.rng = SequenceRNG((0.99, 0.0 if good else 0.99))
    sim.resolve_conversion(FootballConversionAction.EXTRA_POINT)


def _assert_drive_start(sim, offense: FootballTeamSide, period: int) -> None:
    state = sim.state
    assert state.status is FootballMatchStatus.IN_PROGRESS
    assert (state.possession, state.period) == (offense, period)
    assert (state.down, state.yards_to_go, state.offense_field_position) == (1, 10.0, 75.0)
    assert state.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME
    assert state.game_clock_seconds == OVERTIME_PERIOD_SECONDS


# -- the opening toss ----------------------------------------------------------------------


def test_the_toss_is_drawn_from_its_own_saved_stream_and_restores_mid_toss() -> None:
    first, second = _toss_sim(seed=5), _toss_sim(seed=5)
    play_rng = first.rng.getstate()
    first.resolve_coin_toss(C.CALL_HEADS)
    assert first.rng.getstate() == play_rng  # the play RNG never moves
    event = first.state.match_events[-1]
    assert event.action is C.CALL_HEADS and event.toss_result in ("heads", "tails")
    assert event.toss_winner is (A if event.toss_result == "heads" else B)
    assert first.state.awaited_action is FootballAwaitedAction.TOSS_CHOICE
    # Saved before the call, the restored match flips the same coin.
    restored = FootballMatchSimulator.from_save_data(json.loads(json.dumps(second.to_save_data())))
    restored.resolve_coin_toss(C.CALL_HEADS)
    assert restored.state.match_events[-1] == event
    # Saved mid-toss (awaiting the choice), it continues identically.
    mid = FootballMatchSimulator.from_save_data(json.loads(json.dumps(first.to_save_data())))
    assert toss_winner(mid.state) is event.toss_winner
    choice = C.RECEIVE
    for sim in (first, mid):
        sim.resolve_toss_choice(choice)
    assert mid.to_save_data() == first.to_save_data()
    # Different seeds give both faces.
    faces = set()
    for seed in range(20):
        sim = _toss_sim(seed=seed)
        sim.resolve_coin_toss(C.CALL_TAILS)
        faces.add(sim.state.match_events[-1].toss_result)
    assert faces == {"heads", "tails"}


@pytest.mark.parametrize(("choice", "receiver"), [(C.RECEIVE, A), (C.KICK, B)])
def test_the_winners_choice_sets_the_opening_possession(choice, receiver) -> None:
    for seed in range(30):
        sim = _toss_sim(seed=seed)
        sim.resolve_coin_toss(C.CALL_HEADS)
        if toss_winner(sim.state) is A:
            break
    with pytest.raises(ValueError):
        sim.resolve_toss_choice(C.OFFENSE_FIRST)  # an overtime choice
    sim.resolve_toss_choice(choice)
    state = sim.state
    assert state.possession is receiver and state.opening_possession is receiver
    assert state.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME
    assert state.offense_field_position == 25.0
    assert state.match_events[-1].toss_winner is A


def test_the_second_half_kickoff_follows_the_toss() -> None:
    sim = _toss_sim()
    settle_toss(sim, B)  # the rival receives the opening kickoff
    assert sim.state.opening_possession is B
    _defend(sim)
    sim.state = replace(sim.state, game_clock_seconds=1)
    sim.rng = SequenceRNG((0.99,), (0.0,))
    sim.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    kickoff = next(e for e in sim.state.match_events if e.action is FootballAutomaticAction.KICKOFF)
    assert kickoff.period == 2
    assert kickoff.possession is A  # the opening receiver (B) kicks to start the 2nd half


def test_the_ai_chooses_50_50_on_its_own_stream_and_defense_first_in_overtime() -> None:
    choices = set()
    for seed in range(16):
        ai = FootballAI(B, FootballAIDifficulty.STANDARD, seed)
        sim = _toss_sim()
        sim.state = replace(sim.state, awaited_action=FootballAwaitedAction.TOSS_CHOICE)
        before = ai._rng.getstate()
        choices.add(ai.choose_toss_choice(sim.state))
        assert ai._rng.getstate() != before  # its own decision stream
    assert choices == {C.RECEIVE, C.KICK}
    ai = FootballAI(B, FootballAIDifficulty.HARD, 3)
    overtime = replace(_toss_sim(period=3).state, awaited_action=FootballAwaitedAction.TOSS_CHOICE)
    assert ai.choose_toss_choice(overtime) is C.DEFENSE_FIRST


def _controller_at_toss(seed: int) -> FootballGameController:
    controller = new_controller(seed)
    controller.choose_coach(0)
    while controller.state.human_decision is FootballHumanDecision.DRAFT_PLAYER:
        controller.choose_player(controller.state.team_builder.required_position, 0)
    controller.finish_shop()
    assert controller.state.human_decision is FootballHumanDecision.COIN_TOSS
    return controller


def test_the_controller_lets_the_human_call_and_choose_or_the_rival_choose() -> None:
    controller = _controller_at_toss(1)
    match_rng = controller._simulator.rng.getstate()
    with pytest.raises(ValueError):
        controller.choose_toss(C.RECEIVE)  # call first
    controller.call_coin_toss(C.CALL_HEADS)
    events = controller.state.match.match_events
    if events[0].toss_winner is A:
        assert controller.state.human_decision is FootballHumanDecision.TOSS_CHOICE
        controller.choose_toss(C.KICK)
        assert controller.state.match.opening_possession is B
    else:
        # The rival chose at once; the human now defends or receives.
        assert isinstance(events[1].action, C) and events[1].toss_winner is B
        assert controller.state.human_decision in (
            FootballHumanDecision.DEFENSIVE_SCHEME, FootballHumanDecision.OFFENSIVE_PLAY,
        )
    assert controller._simulator.rng.getstate() == match_rng  # no play RNG used
    # The same seeds and calls give the same toss after a save and restore.
    replay = _controller_at_toss(1)
    data = json.loads(json.dumps(replay.to_save_data()))
    restored = FootballGameController.from_save_data(data)
    restored.call_coin_toss(C.CALL_HEADS)
    assert restored.state.match.match_events[0] == events[0]


# -- college overtime ------------------------------------------------------------------------


def test_a_tied_regulation_starts_overtime_with_its_own_toss() -> None:
    sim = FootballMatchSimulator(_match_state(
        period=2, game_clock_seconds=4, down=4,
        awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION,
    ))
    sim.rng = SequenceRNG()
    sim.resolve_fourth_down(FootballFourthDownAction.PUNT)
    assert sim.state.period == 3 and sim.state.awaited_action is FootballAwaitedAction.COIN_TOSS
    assert overtime_round_offense(sim.state) is None
    settle_toss(sim, B)
    assert sim.state.match_events[-1].action in (C.OFFENSE_FIRST, C.DEFENSE_FIRST)
    _assert_drive_start(sim, B, 3)
    assert overtime_possession_number(sim.state) == 1


def test_overtime_drives_start_at_the_25_with_no_clock_and_the_order_alternates() -> None:
    sim = _ot_sim(A)
    order = []
    for _drive in range(6):
        order.append((sim.state.period, sim.state.possession))
        _assert_drive_start(sim, sim.state.possession, sim.state.period)
        _defend(sim)
        sim.rng = SequenceRNG((0.99,), (0.0,))
        offense = "team_a" if sim.state.possession is A else "team_b"
        play = next(card.copy_id for card in getattr(sim.state, f"{offense}_offense_deck").hand
                    if card.card_id in OFFENSIVE_PLAY_CATALOG)
        sim.resolve_offensive_play(play)  # a snap uses no clock
        assert sim.state.match_events[-1].clock_seconds_used == 0
        assert sim.state.game_clock_seconds == OVERTIME_PERIOD_SECONDS
        sim.state = replace(sim.state, down=4, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
        sim.rng = SequenceRNG()
        sim.resolve_fourth_down(FootballFourthDownAction.PUNT)  # a punt only ends the drive
        assert sim.state.match_events[-1].clock_seconds_used == 0
        assert (sim.state.team_a_score, sim.state.team_b_score) == (0, 0)
    assert order == [(3, A), (3, B), (4, B), (4, A), (5, A), (5, B)]


def test_the_second_team_wins_by_scoring_after_a_failed_first_drive() -> None:
    sim = _ot_sim(A)
    _field_goal(sim, made=False)
    _assert_drive_start(sim, B, 3)
    assert overtime_possession_number(sim.state) == 2
    _field_goal(sim)
    assert sim.state.status is FootballMatchStatus.COMPLETED
    assert sim.state.final_result.winner is B and sim.state.team_b_score == 3


def test_a_go_ahead_touchdown_by_the_second_team_ends_the_game_with_no_try() -> None:
    sim = _ot_sim(A)
    _field_goal(sim)
    assert sim.state.status is FootballMatchStatus.IN_PROGRESS  # B still gets its drive
    _assert_drive_start(sim, B, 3)
    _touchdown(sim)
    state = sim.state
    assert state.status is FootballMatchStatus.COMPLETED and state.final_result.winner is B
    assert (state.team_a_score, state.team_b_score) == (3, 6)
    assert state.awaited_action is None and state.conversion_team is None
    assert isinstance(state.match_events[-1].action, OffensivePlayAction)


def test_the_human_always_gets_their_drive_after_a_rival_touchdown() -> None:
    sim = _ot_sim(B)
    _touchdown(sim)
    assert sim.state.awaited_action is FootballAwaitedAction.CONVERSION
    _extra_point(sim)
    _assert_drive_start(sim, A, 3)
    assert (sim.state.team_a_score, sim.state.team_b_score) == (0, 7)
    # The human answers: touchdown and a good kick tie it, so round 2 starts.
    _touchdown(sim)
    assert sim.state.status is FootballMatchStatus.IN_PROGRESS  # 6-7: the try still comes
    _extra_point(sim)
    _assert_drive_start(sim, A, 4)  # round 2, the order reversed (A first)
    # A missed kick after a tying touchdown loses.
    other = _ot_sim(B)
    _touchdown(other)
    _extra_point(other)
    _touchdown(other)
    _extra_point(other, good=False)
    assert other.state.status is FootballMatchStatus.COMPLETED
    assert other.state.final_result.winner is B


def test_a_defensive_score_ends_the_game_even_on_the_first_drive() -> None:
    # A blocked field goal returned all the way: the defense (B) wins at once.
    sim = _ot_sim(A)
    _fourth_down(sim)
    sim.state = replace(sim.state, offense_field_position=95.0, yards_to_go=5.0)
    sim.rng = SequenceRNG((0.0, 0.0), gauss_values=(200.0,))
    sim.resolve_fourth_down(FootballFourthDownAction.FIELD_GOAL)
    assert sim.state.status is FootballMatchStatus.COMPLETED
    assert sim.state.final_result.winner is B and sim.state.team_b_score == 6
    assert sim.state.match_events[-1].blocked
    # A safety on the first drive also ends it.
    safety = _ot_sim(A)
    _defend(safety, DefensiveSchemeAction.RB_RUN)
    safety.state = replace(safety.state, offense_field_position=2.0)
    safety.rng = SequenceRNG((0.99,), (-10.0,))
    safety.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    assert safety.state.status is FootballMatchStatus.COMPLETED
    assert safety.state.final_result.winner is B and safety.state.team_b_score == 2


def test_a_tied_round_redeals_and_refreshes_bonus_cards_and_per_half_perks() -> None:
    bonus = FootballCardCopy("human:bonus:defensive_draw:1", FootballBonusCardAction.DEFENSIVE_DRAW.value)
    sim = _ot_sim(A)
    deck = sim.state.team_a_offense_deck
    sim.state = replace(sim.state, team_a_offense_deck=FootballDeckState(
        deck.owned + (bonus,), deck.draw_pile, deck.hand + (bonus,), deck.discard_pile,
    ))
    _defend(sim)
    sim.resolve_bonus_card(bonus.copy_id)
    assert sim.state.match_events[-1].clock_seconds_used == 0
    assert used_bonus_copies(sim.state, A) == {bonus.copy_id}
    sim.state = replace(sim.state, down=4, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
    sim.rng = SequenceRNG()
    sim.resolve_fourth_down(FootballFourthDownAction.PUNT)
    _punt(sim)
    assert sim.state.period == 4
    assert used_bonus_copies(sim.state, A) == frozenset()  # a new half
    for side in ("team_a", "team_b"):
        offense = getattr(sim.state, f"{side}_offense_deck")
        defense = getattr(sim.state, f"{side}_defense_deck")
        assert len(offense.hand) == 3 and not offense.discard_pile
        assert len(defense.hand) == 2 and not defense.discard_pile


def test_the_ai_never_punts_or_kicks_early_in_overtime() -> None:
    for difficulty in FootballAIDifficulty:
        ai = FootballAI(B, difficulty, 4)
        sim = _ot_sim(B)
        _fourth_down(sim)
        sim.state = replace(sim.state, offense_field_position=30.0, yards_to_go=12.0)
        assert ai.choose_action(sim.state) is not FootballFourthDownAction.PUNT
        sim.state = replace(sim.state, down=3, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
                            offense_field_position=80.0)
        assert not ai.wants_early_field_goal(sim.state)


@pytest.mark.slow
def test_ai_vs_ai_games_through_overtime_always_finish() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from measure_football_balance import _play_out

    rounds = []
    for seed in range(12):
        ais = (FootballAI(A, FootballAIDifficulty.STANDARD, seed),
               FootballAI(B, FootballAIDifficulty.HARD, seed + 100))
        # Tied with one snap left in regulation: every game reaches the overtime toss.
        state = _match_state(period=2, game_clock_seconds=1, random_seed=seed)
        final = _play_out(state, ais)
        assert final.status is FootballMatchStatus.COMPLETED
        assert final.final_result.winner is not None and final.period >= 3
        assert any(e.action in (C.CALL_HEADS, C.CALL_TAILS) for e in final.match_events)
        rounds.append(final.period - 2)
    assert min(rounds) >= 1  # (multi-round order: the deterministic tests above)


# -- saves ------------------------------------------------------------------------------------


def _as_version_10(run: dict) -> dict:
    old = copy.deepcopy(run)
    old["simulator"].pop("toss_rng")
    return old


def test_version_10_saves_migrate_regulation_unchanged_and_old_overtime_to_a_fresh_one() -> None:
    assert CURRENT_SCHEMA_VERSION == 15
    controller = _controller_at_toss(2)
    controller.call_coin_toss(C.CALL_TAILS)
    if controller.state.human_decision is FootballHumanDecision.TOSS_CHOICE:
        controller.choose_toss(C.RECEIVE)
    run = json.loads(json.dumps(controller.to_save_data()))
    # Regulation: the toss already happened; only the toss stream is added.
    old = _as_version_10(run)
    migrated = migrate_payload({"run": old}, 10)["run"]
    assert migrated["simulator"]["state"] == run["simulator"]["state"]
    restored = FootballGameController.from_save_data(migrated)
    assert restored.state.match.opening_possession is controller.state.match.opening_possession
    assert restored.state.human_decision is controller.state.human_decision
    # The old sudden death: period 4 mid-drive, tied, with a Challenge pending.
    old = _as_version_10(run)
    state = old["simulator"]["state"]
    state.update(period=4, game_clock_seconds=130,
                 possession="team_b", offense_field_position=40.0, down=2, yards_to_go=6.0,
                 awaited_action="offensive_play", current_drive_defensive_scheme="rb_run")
    old["challenge_prompt"] = True
    migrated = migrate_payload({"run": old}, 10)["run"]
    fresh = migrated["simulator"]["state"]
    assert (fresh["period"], fresh["awaited_action"], fresh["possession"]) == (3, "coin_toss", "team_a")
    assert (fresh["team_a_score"], fresh["team_b_score"]) == (
        state["team_a_score"], state["team_b_score"])
    assert fresh["offense_field_position"] == 75.0 and fresh["game_clock_seconds"] == 240
    assert migrated["simulator"]["challenge_snapshot"] is None and not migrated["challenge_prompt"]
    restored = FootballGameController.from_save_data(migrated)
    assert restored.state.human_decision is FootballHumanDecision.COIN_TOSS
    restored.call_coin_toss(C.CALL_HEADS)
    if restored.state.human_decision is FootballHumanDecision.TOSS_CHOICE:
        restored.choose_toss(C.OFFENSE_FIRST)
    match = restored.state.match
    assert match.period == 3 and match.status is FootballMatchStatus.IN_PROGRESS
    assert match.offense_field_position == 75.0


def test_a_restored_overtime_continues_exactly_like_an_uninterrupted_one() -> None:
    def play(sim, rng):
        ais = (FootballAI(A, FootballAIDifficulty.STANDARD, 1), FootballAI(B, FootballAIDifficulty.EASY, 2))
        for _ in range(12):
            state = sim.state
            if state.status is FootballMatchStatus.COMPLETED:
                return
            awaited = state.awaited_action
            if awaited is FootballAwaitedAction.COIN_TOSS:
                sim.resolve_coin_toss(rng.choice((C.CALL_HEADS, C.CALL_TAILS)))
            elif awaited is FootballAwaitedAction.TOSS_CHOICE:
                sim.resolve_toss_choice(rng.choice((C.OFFENSE_FIRST, C.DEFENSE_FIRST)))
            elif awaited is FootballAwaitedAction.DEFENSIVE_SCHEME:
                defender = ais[1] if state.possession is A else ais[0]
                sim.select_defensive_scheme(defender.choose_action(state))
            elif awaited is FootballAwaitedAction.OFFENSIVE_PLAY:
                sim.resolve_offensive_play(OffensivePlayAction.RB_RUN)
            elif awaited is FootballAwaitedAction.FOURTH_DOWN_DECISION:
                sim.resolve_fourth_down(FootballFourthDownAction.FIELD_GOAL)
            else:
                sim.resolve_conversion(FootballConversionAction.EXTRA_POINT)

    sim = _toss_sim(period=3, game_clock_seconds=OVERTIME_PERIOD_SECONDS, offense_field_position=75.0)
    copy_sim = FootballMatchSimulator.from_save_data(json.loads(json.dumps(sim.to_save_data())))
    play(sim, random.Random(3))
    play(copy_sim, random.Random(3))
    assert copy_sim.to_save_data() == sim.to_save_data()
    assert len(sim.state.match_events) > 2
