"""Plan step 13: a hand of only playable bonus cards must play one.

The basic fallback run is allowed at an offensive play decision only when the
hand holds no play card and no playable bonus card (in hand, not already played
this half, not Challenge). Two-point tries keep the fallback; the AI plays a
bonus card first, whatever its usual holds.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest

from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballConversionAction,
    FootballMatchStatus,
    OffensivePlayAction,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_decks import BONUS_CARD_CATALOG, starting_defensive_deck
from src.engine.football_bonus_cards import bonus_card_required, playable_bonus_copy_ids
from src.engine.football_simulator import FootballMatchSimulator

from perk_helpers import A, B, match
from test_bonus_card_half_limit import _plays

RUN = OffensivePlayAction.INSIDE_RUN_RB


def _bonus(side: str, card_id: str, index: int = 0) -> FootballCardCopy:
    return FootballCardCopy(f"{side}:bonus:{index}:{card_id}", card_id)


def _offense(side: str, hand_ids, *, draw_ids=(), plays: bool = True) -> FootballDeckState:
    """A hand of the given bonus cards; the draw pile holds ``draw_ids`` then plays."""
    hand = tuple(_bonus(side, card_id, index) for index, card_id in enumerate(hand_ids))
    draw = tuple(_bonus(side, card_id, 10 + index) for index, card_id in enumerate(draw_ids))
    draw += _plays(side) if plays else ()
    return FootballDeckState(hand + draw, draw_pile=draw, hand=hand)


def _defense(side: str) -> FootballDeckState:
    cards = starting_defensive_deck(side)
    return FootballDeckState(cards, cards[2:], cards[:2])


def _sim(hand_ids, *, side=A, draw_ids=(), plays=True, **overrides) -> FootballMatchSimulator:
    prefix = "human" if side is A else "ai:t"
    other = "ai:t" if side is A else "human"
    offense = _offense(prefix, hand_ids, draw_ids=draw_ids, plays=plays)
    decks = {"offense": offense, "defense": _defense(prefix)}
    rest = {"offense": _offense(other, ()), "defense": _defense(other)}
    state = match(
        possession=side,
        a_decks=decks if side is A else rest,
        b_decks=rest if side is A else decks,
        **overrides,
    )
    sim = FootballMatchSimulator(state)
    sim.select_defensive_scheme(DefensiveSchemeAction.STOP_INSIDE_RUN_DL)
    return sim


def test_a_bonus_only_hand_has_no_fallback_and_must_play_a_bonus_card() -> None:
    sim = _sim(["offensive_draw", "breather"])
    assert bonus_card_required(sim.state)
    assert playable_bonus_copy_ids(sim.state, A) == (
        "human:bonus:0:offensive_draw", "human:bonus:1:breather",
    )
    for selection in (None, RUN):
        with pytest.raises(ValueError, match="playable bonus card"):
            sim.resolve_offensive_play(selection)
    sim.resolve_offensive_play("human:bonus:0:offensive_draw")
    # It replaced itself (plus its extra draw) with plays: the rule no longer applies.
    assert not bonus_card_required(sim.state)


def test_challenge_or_used_copies_alone_keep_the_fallback() -> None:
    challenge = _sim(["challenge"])
    assert not bonus_card_required(challenge.state)
    assert playable_bonus_copy_ids(challenge.state, A) == ()
    challenge.resolve_offensive_play(None)
    assert challenge.state.match_events[-1].card_copy_id is None

    used = _sim(["breather", "challenge"], plays=False)
    copy = used.state.team_a_offense_deck.hand[0]
    used.resolve_bonus_card(copy.copy_id)
    # Force the used copy back into the hand (normally it stays in the discard pile).
    deck = used.state.team_a_offense_deck
    used.state = replace(used.state, team_a_offense_deck=replace(
        deck, hand=deck.hand + (copy,),
        discard_pile=tuple(card for card in deck.discard_pile if card != copy),
    ))
    assert copy.copy_id in used.used_bonus_copy_ids(A)
    assert not bonus_card_required(used.state)
    used.resolve_offensive_play(None)  # the fallback is legal


def test_a_bonus_card_drawing_another_keeps_the_rule_until_nothing_is_left() -> None:
    sim = _sim(["offensive_draw"], draw_ids=["breather"], plays=False)
    sim.resolve_offensive_play("human:bonus:0:offensive_draw")
    hand = sim.state.team_a_offense_deck.hand
    assert [card.card_id for card in hand] == ["breather"]  # the extra draw was a no-op
    assert bonus_card_required(sim.state)
    with pytest.raises(ValueError, match="playable bonus card"):
        sim.resolve_offensive_play(None)
    sim.resolve_offensive_play(hand[0].copy_id)
    # Every copy is used and nothing is drawable: the hand is effectively empty.
    assert sim.state.team_a_offense_deck.hand == ()
    assert not bonus_card_required(sim.state)
    sim.resolve_offensive_play(None)
    assert sim.state.match_events[-1].action is RUN


def test_the_bonus_card_still_costs_10_s_and_may_run_out_the_half() -> None:
    sim = _sim(["opponent_discard"], period=1, game_clock_seconds=8)
    assert bonus_card_required(sim.state)
    sim.resolve_offensive_play("human:bonus:0:opponent_discard")
    assert sim.state.period == 2  # it ran out the half; no exception for the clock


def test_bonus_cards_are_never_required_on_a_two_point_try_or_fourth_down() -> None:
    sim = _sim(["offensive_draw"])
    sim.state = replace(
        sim.state, awaited_action=FootballAwaitedAction.CONVERSION, conversion_team=A,
        offense_field_position=98.0, yards_to_go=2.0,
    )
    assert not bonus_card_required(sim.state)
    sim.resolve_conversion(FootballConversionAction.TWO_POINT, None)  # the fallback try
    assert any(
        event.action is FootballConversionAction.TWO_POINT and event.card_copy_id is None
        for event in sim.state.match_events
    )

    fourth = _sim(["offensive_draw"])
    fourth.state = replace(
        fourth.state, down=4, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION,
    )
    assert not bonus_card_required(fourth.state)  # bonus cards are not legal here
    from src.engine.football_enums import FootballFourthDownAction

    fourth.resolve_fourth_down(FootballFourthDownAction.GO_FOR_IT)
    assert bonus_card_required(fourth.state)  # GO FOR IT's play decision: the rule applies


@pytest.mark.parametrize("hand", [["offensive_draw"], ["breather"], ["defensive_draw"]])
def test_the_ai_plays_a_bonus_card_trailing_late_with_10_s_left_or_first_snap(hand) -> None:
    sim = _sim(hand, side=B, period=2, game_clock_seconds=8, team_a_score=14)
    ai = FootballAI(B, FootballAIDifficulty.HARD, 3)
    assert ai.choose_bonus_card(sim.state) == f"ai:t:bonus:0:{hand[0]}"
    # Its usual holds still apply when the hand holds a play.
    with_play = _sim(hand, side=B, period=2, game_clock_seconds=8, team_a_score=14)
    deck = with_play.state.team_b_offense_deck
    play = deck.draw_pile[-1]
    with_play.state = replace(with_play.state, team_b_offense_deck=replace(
        deck, hand=deck.hand + (play,), draw_pile=deck.draw_pile[:-1],
    ))
    assert ai.choose_bonus_card(with_play.state) is None


def test_the_ai_forced_pick_follows_its_priority_order() -> None:
    ai = FootballAI(B, FootballAIDifficulty.STANDARD, 3)
    hand = ["offensive_draw", "breather", "opponent_discard", "water_break", "defensive_draw"]
    sim = _sim(hand, side=B)
    assert ai.choose_bonus_card(sim.state) == "ai:t:bonus:2:opponent_discard"
    defense = sim.state.team_a_defense_deck
    empty = replace(defense, hand=(), discard_pile=defense.discard_pile + defense.hand)
    sim.state = replace(sim.state, team_a_defense_deck=empty)
    assert ai.choose_bonus_card(sim.state) == "ai:t:bonus:3:water_break"


def test_the_ai_kicks_its_end_of_half_field_goal_before_any_bonus_card() -> None:
    sim = _sim(["offensive_draw"], side=B, game_clock_seconds=15, offense_field_position=75.0)
    sim.state = replace(sim.state, down=3)
    ai = FootballAI(B, FootballAIDifficulty.STANDARD, 3)
    assert ai.choose_bonus_card(sim.state) is None
    assert ai.choose_action(sim.state).value == "field_goal"


def test_the_controller_rejects_the_human_fallback_with_a_bonus_only_hand() -> None:
    from tests.football_run_driver import new_controller, step
    import random

    controller = new_controller(3)
    rng = random.Random(3)
    from src.engine.football_run_state import FootballHumanDecision

    for _ in range(400):
        if controller.state.human_decision is FootballHumanDecision.OFFENSIVE_PLAY:
            break
        step(controller, rng)
    simulator = controller._simulator
    deck = simulator.state.team_a_offense_deck
    bonus = FootballCardCopy("human:test:draw", "offensive_draw")
    simulator.state = replace(simulator.state, team_a_offense_deck=FootballDeckState(
        deck.owned + (bonus,), draw_pile=deck.draw_pile + deck.hand, hand=(bonus,),
        discard_pile=deck.discard_pile,
    ))
    with pytest.raises(ValueError, match="playable bonus card"):
        controller.choose_offensive_play(None)
    controller.choose_offensive_play(bonus.copy_id)


def _bonus_heavy_deck(side: str) -> FootballDeckState:
    """Few plays, many bonus cards: bonus-only hands come up often."""
    plays = _plays(side, 3)
    bonus = tuple(
        _bonus(side, card_id, index)
        for index, card_id in enumerate(
            [card_id for card_id in BONUS_CARD_CATALOG if card_id != "challenge"] * 2
        )
    )
    cards = plays + bonus
    return FootballDeckState(cards, draw_pile=cards[3:], hand=cards[:3])


@pytest.mark.slow
@pytest.mark.parametrize("difficulty", list(FootballAIDifficulty))
def test_full_ai_vs_ai_games_with_bonus_heavy_decks_never_get_stuck(difficulty, monkeypatch) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from measure_football_balance import _play_out

    forced = []
    real = FootballMatchSimulator.resolve_bonus_card

    def counting(self, copy_id):
        forced.append(bonus_card_required(self.state))
        return real(self, copy_id)

    monkeypatch.setattr(FootballMatchSimulator, "resolve_bonus_card", counting)
    for seed in (1, 2):
        state = match(
            random_seed=seed, game_clock_seconds=720,
            a_decks={"offense": _bonus_heavy_deck("human"), "defense": _defense("human")},
            b_decks={"offense": _bonus_heavy_deck("ai:t"), "defense": _defense("ai:t")},
        )
        ais = (FootballAI(A, difficulty, seed), FootballAI(B, difficulty, seed + 1))
        final = _play_out(state, ais)  # raises past 1,500 actions or on an illegal fallback
        assert final.status is FootballMatchStatus.COMPLETED
    assert sum(forced) >= 10  # many bonus-only hands came up and were played through
