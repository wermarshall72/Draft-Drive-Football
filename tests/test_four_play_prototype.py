"""Plan step 23: the four-play fairness simulation (scripts/prototype_four_plays.py)."""

from __future__ import annotations

import random
from collections import Counter

import pytest

from scripts import prototype_four_plays as sim
from scripts.prototype_four_plays import BIG_STOP, DEEP, INSIDE, OPEN, OUTSIDE, SHORT, SMALL_STOP
from src.engine import football_fatigue


def test_same_seed_gives_the_same_games_however_they_are_split():
    match = sim.Match("All runs", defense="strong")
    whole = sim.play_games(match, 0, 20, 5, sim.SETTINGS)
    assert whole == sim.play_games(match, 0, 20, 5, sim.SETTINGS)
    halves = sim.play_games(match, 0, 9, 5, sim.SETTINGS)
    halves.add(sim.play_games(match, 9, 20, 5, sim.SETTINGS))
    assert (halves.wins, halves.points, halves.snaps) == (whole.wins, whole.points, whole.snaps)
    assert whole.points != sim.play_games(match, 0, 20, 6, sim.SETTINGS).points


@pytest.mark.parametrize("deck", [sim.STARTING_OFFENSE, sim.STARTING_DEFENSE])
def test_starting_decks_are_even(deck):
    assert len(set(deck)) == 8
    assert Counter(play for play, _ in deck) == dict.fromkeys(range(4), 2)
    leads = Counter((lead, play in sim.RUNS) for play, lead in deck)
    assert leads == {(lead, run): 1 for lead in range(4) for run in (True, False)}


def test_every_tested_deck_has_eight_cards_with_leads_spread_evenly():
    for name, deck in sim.DECKS.items():
        assert len(deck) == 8
        leads = Counter(lead for _, lead in deck)
        assert sorted(leads.values()) == ([8] if name == sim.STAR_DECK else [2, 2, 2, 2])


def test_the_three_stop_results():
    expected = {
        INSIDE: (BIG_STOP, SMALL_STOP, OPEN, OPEN),
        OUTSIDE: (SMALL_STOP, BIG_STOP, OPEN, OPEN),
        SHORT: (OPEN, OPEN, BIG_STOP, SMALL_STOP),
        DEEP: (OPEN, OPEN, SMALL_STOP, BIG_STOP),
    }
    for play, results in expected.items():
        assert tuple(sim.stop_result(play, call) for call in range(4)) == results


def test_only_the_lead_tires_and_the_others_recover():
    energy = [4.0, 2.0, 3.8, 1.0]
    sim.tire(energy, 0, football_fatigue.OFFENSE_BAR_COST)
    assert energy == [3.0, 2.5, 4.0, 1.5]
    energy = [4.0, 4.0, 4.0, 1.2]
    sim.tire(energy, 3, football_fatigue.OFFENSE_BAR_COST)
    assert energy == [4.0, 4.0, 4.0, 1.0]  # never below the last bar


def test_tired_power_matches_the_game():
    for bars in (4.0, 3.5, 2.0, 1.0):
        assert sim.power_kept(bars, 0.5) == football_fatigue.power_kept(bars, 0.5)


def test_a_played_card_is_replaced_and_no_card_is_lost():
    hand = sim.Hand(sim.STARTING_OFFENSE, sim.OFFENSE_HAND, random.Random(1))
    for _ in range(30):
        hand.play(0)
        assert len(hand.cards) == 3
        assert sorted(hand.cards + hand.pile + hand.discard) == sorted(sim.STARTING_OFFENSE)


def test_a_learning_defense_reads_only_past_plays():
    likes = sim.call_weights([INSIDE] * 6, 1.0, 0.5)
    assert likes[INSIDE] > likes[OUTSIDE] > likes[SHORT] == likes[DEEP]
    assert sim.call_weights([], 1.0, 0.5) == pytest.approx([0.25] * 4)
    assert sim.call_weights([INSIDE] * 6, 0.0, 0.5) == pytest.approx([0.25] * 4)


def test_risky_plays_swing_more_than_safe_ones():
    inside, outside, short, deep = (sim.play_facts(play, 8000, 1) for play in range(4))
    assert min(outside.swing, deep.swing) > 1.25 * max(inside.swing, short.swing)
    for facts in (inside, outside, short, deep):
        opened, small, big = facts.by_result
        assert opened > small > big


@pytest.mark.slow
@pytest.mark.parametrize("deck", ["Only Inside Run", "Only Deep Pass", "All safe plays",
                                  "All risky plays"])
def test_extreme_decks_stay_fair(deck):
    # 2,000 games: one standard deviation is 1.1 points. The real rates are at most 2.5 points
    # from 50, so 7 leaves about 4 of them. Equal average yards (60% / 39%) would fail.
    totals = sim.play_games(sim.Match(deck), 0, 2000, 23, sim.SETTINGS)
    assert abs(totals.win_rate - 50.0) < 7.0
