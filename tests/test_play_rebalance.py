"""The play-family rebalance (docs/play-rebalance-proposal.md): three runs and three
passes, tackles for loss, breakaways, the Option's harsh stop, and save format 7."""

from __future__ import annotations

import copy
import json
import random

import pytest

from src.engine.football_enums import (
    DefensiveSchemeAction,
    FOOTBALL_PLAY_MATCHUPS,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballConversionAction,
    FootballTeamSide,
    OffensivePlayAction,
    PASS_FAMILIES,
    RUN_FAMILIES,
)
from src.engine.football_controller import FootballGameController
from src.engine.football_decks import (
    OFFENSIVE_PLAY_CATALOG,
    STARTING_DEFENSIVE_ACTIONS,
    STARTING_OFFENSIVE_ACTIONS,
)
from src.engine.football_estimates import calculate_match_play_estimate
from src.engine.football_rules import FAMILY_PROFILES, MAX_PLAY_YARDAGE
from src.engine.football_simulator import FootballMatchSimulator
from src.persistence.migrations import CURRENT_SCHEMA_VERSION, migrate_payload
from src.ui.football_match_events import outcome

from football_run_driver import new_controller, step
from test_football_match_presentation import _scheme, _snap
from test_football_simulator import SequenceRNG, _match_state, _sim_with_scheme

A = FootballTeamSide.TEAM_A


# -- the six families ------------------------------------------------------------------


def test_three_runs_and_three_passes_with_the_decided_pairs() -> None:
    assert RUN_FAMILIES == {
        FootballCardFamily.TOSS_RUN, FootballCardFamily.OPTION, FootballCardFamily.INSIDE_RUN,
    }
    assert PASS_FAMILIES == {
        FootballCardFamily.SCREEN_PASS, FootballCardFamily.PA_PASS, FootballCardFamily.DEEP_PASS,
    }
    assert set(FAMILY_PROFILES) == set(FootballCardFamily)
    for family in RUN_FAMILIES:
        assert FAMILY_PROFILES[family].incomplete == 0.0 and FAMILY_PROFILES[family].fumble > 0
    for family in PASS_FAMILIES:
        assert FAMILY_PROFILES[family].loss_chance == 0.0
    # Deep Pass breaks away most often and farthest.
    deep = FAMILY_PROFILES[FootballCardFamily.DEEP_PASS]
    assert all(
        deep.breakaway_chance > profile.breakaway_chance
        and deep.breakaway_yards[1] > profile.breakaway_yards[1]
        for family, profile in FAMILY_PROFILES.items() if family is not FootballCardFamily.DEEP_PASS
    )
    assert deep.breakaway_yards[0] >= MAX_PLAY_YARDAGE
    assert FOOTBALL_PLAY_MATCHUPS[FootballCardFamily.TOSS_RUN][0] == (
        OFFENSIVE_PLAY_CATALOG["toss_run"].contributors
    )


def test_starter_decks_hold_one_basic_card_per_family() -> None:
    families = [OFFENSIVE_PLAY_CATALOG[action.value].family for action in STARTING_OFFENSIVE_ACTIONS]
    assert sorted(families) == sorted(FootballCardFamily)
    assert {action.value for action in STARTING_DEFENSIVE_ACTIONS} == {
        "rb_run", "screen_pass", "pa_pass", "short_pass", "medium_pass", "deep_pass",
    }


def test_every_card_of_a_family_has_its_plain_cards_yards_and_clock() -> None:
    plain = {"toss_run": (6.7, 22), "read_option": (6.8, 22), "rb_run": (6.2, 21),
             "screen_pass": (6.2, 23), "pa_pass": (8.0, 30), "deep_pass": (12.2, 32)}
    by_family = {OFFENSIVE_PLAY_CATALOG[card_id].family: numbers for card_id, numbers in plain.items()}
    for definition in OFFENSIVE_PLAY_CATALOG.values():
        assert (definition.base_yards, definition.clock_seconds) == by_family[definition.family]


# -- the big-play roll -----------------------------------------------------------------


def test_a_low_big_play_roll_is_a_tackle_for_loss_on_a_run() -> None:
    # Rolls: fumble (no), big play (0.0 is under the loss chance); the loss uniform is
    # the scripted midpoint of 1-4 yards.
    sim = _sim_with_scheme(scheme=DefensiveSchemeAction.DEEP_PASS, rng=SequenceRNG((0.99, 0.0), (0.0,)))
    state = sim.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    result = state.match_events[-1].play_result
    assert result.yards_gained == pytest.approx(-2.5)
    assert not result.breakaway and not result.turnover


def test_a_breakaway_passes_the_25_yard_cap_and_stops_at_the_goal_line() -> None:
    sim = _sim_with_scheme(scheme=DefensiveSchemeAction.RB_RUN, rng=SequenceRNG((0.99, 0.0), (0.0, 61.0)))
    state = sim.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)
    result = state.match_events[-1].play_result
    assert result.yards_gained == pytest.approx(61.0)
    assert result.breakaway and state.offense_field_position == pytest.approx(86.0)

    scoring = _sim_with_scheme(
        scheme=DefensiveSchemeAction.RB_RUN, rng=SequenceRNG((0.99, 0.0), (0.0, 70.0)),
        offense_field_position=40.0,
    )
    state = scoring.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)
    result = state.match_events[-1].play_result
    assert result.breakaway and result.points_scored == 6
    assert result.yards_gained == pytest.approx(60.0)


def test_a_breakaway_keeps_the_larger_of_the_normal_gain_and_its_roll() -> None:
    sim = _sim_with_scheme(scheme=DefensiveSchemeAction.RB_RUN, rng=SequenceRNG((0.99, 0.0), (5.0, 10.0)))
    state = sim.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)
    assert state.match_events[-1].play_result.yards_gained == pytest.approx(17.95)  # 12.2 + 0.75 open + 5


def test_a_high_roll_leaves_the_normal_gain() -> None:
    sim = _sim_with_scheme(scheme=DefensiveSchemeAction.RB_RUN, rng=SequenceRNG((0.99, 0.99), (0.0,)))
    result = sim.resolve_offensive_play(OffensivePlayAction.DEEP_PASS).match_events[-1].play_result
    assert result.yards_gained == pytest.approx(12.95) and not result.breakaway  # 12.2 + 0.75 open


def test_incompletions_and_fumbles_take_no_big_play_roll() -> None:
    sim = _sim_with_scheme(scheme=DefensiveSchemeAction.RB_RUN, rng=SequenceRNG((0.0,), (0.0,)))
    sim.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)
    assert sim.rng.random_calls == 1


def test_two_point_tries_take_no_big_play_roll() -> None:
    sim = FootballMatchSimulator(_match_state(awaited_action=FootballAwaitedAction.CONVERSION))
    # After the fumble roll, a big-play roll of 0.0 would be a tackle for loss.
    sim.rng = SequenceRNG((0.99, 0.0, 0.0), (0.0,))
    state = sim.resolve_conversion(FootballConversionAction.TWO_POINT, OffensivePlayAction.TOSS_RUN)
    assert state.team_a_score == 2


def test_the_option_is_big_when_open_and_bad_when_stopped() -> None:
    open_sim = _sim_with_scheme(scheme=DefensiveSchemeAction.RB_RUN)
    stopped_sim = _sim_with_scheme(scheme=DefensiveSchemeAction.MEDIUM_PASS)  # QB Spy
    play = OffensivePlayAction.READ_OPTION
    open_estimate = calculate_match_play_estimate(open_sim.state, play)
    stopped = calculate_match_play_estimate(stopped_sim.state, play)
    assert not open_estimate.matchup.scheme_matches_play and stopped.matchup.scheme_matches_play
    assert open_estimate.big_play_chances() == pytest.approx((0.08, 0.04))
    assert stopped.big_play_chances() == pytest.approx((0.32, 0.01))  # 8% + 24 pp; 4% x 0.25
    assert stopped.turnover_probability >= open_estimate.turnover_probability + 0.03
    assert open_estimate.yards_on_success - stopped.yards_on_success > 2.5
    assert open_estimate.expected_yards > 6.0 and stopped.expected_yards < 2.5
    # The inside run is steadier when stopped.
    inside = calculate_match_play_estimate(
        _sim_with_scheme(scheme=DefensiveSchemeAction.RB_RUN).state, OffensivePlayAction.RB_RUN,
    )
    assert inside.big_play_chances()[0] < stopped.big_play_chances()[0]


@pytest.mark.slow
@pytest.mark.parametrize("play", (OffensivePlayAction.READ_OPTION, OffensivePlayAction.DEEP_PASS))
def test_the_estimate_matches_sampled_results(play) -> None:
    sim = _sim_with_scheme(scheme=DefensiveSchemeAction.RB_RUN)
    expected = calculate_match_play_estimate(sim.state, play).expected_yards
    start = sim.state
    rng = random.Random(5)
    total = 0.0
    samples = 4000
    for _ in range(samples):
        sim.state = start
        sim.rng = random.Random(rng.random())
        total += sim.resolve_offensive_play(play).match_events[-1].play_result.yards_gained
    assert total / samples == pytest.approx(expected, abs=0.5)


def test_the_breakaway_headline() -> None:
    before = _scheme(1, A, 30.0)
    event = _snap(2, OffensivePlayAction.DEEP_PASS, A, 77.0, 47.0, breakaway=True)
    assert outcome(event, before, "Home", "Away").headline == "BREAKAWAY! +47 YARDS"
    plain = _snap(2, OffensivePlayAction.DEEP_PASS, A, 42.0, 12.0)
    assert "BREAKAWAY" not in outcome(plain, before, "Home", "Away").headline


# -- save format 7 ---------------------------------------------------------------------

# New id -> one retired id that converts to it (the v7 table's
# other targets became plain cards in version 15: the shop test below).
_OLD_FOR = {
    "toss_run": "short_pass", "read_option": "medium_pass",
}


def _old(card_id):
    return _OLD_FOR.get(card_id, card_id)


def _as_version_6(payload: dict) -> int:
    """Rewrite a version 7 payload's play ids to retired ones; returns how many."""
    changed = 0

    def deck(data):
        nonlocal changed
        owned = data.get("owned") if isinstance(data, dict) else data
        for card in owned or ():
            if card[1] in _OLD_FOR:
                card[1] = _old(card[1])
                changed += 1

    run = payload["run"]
    shop = run.get("shop")
    if shop:
        deck(shop["offensive_deck"])
        shop["offers"] = {
            section: [f"play:{_old(card[5:])}" if card and card.startswith("play:") else card for card in cards]
            for section, cards in shop["offers"].items()
        }
    simulator = run.get("simulator")
    for state in (simulator or {}).get("state"), (simulator or {}).get("challenge_snapshot"):
        if not state:
            continue
        for name in ("team_a_offense_deck", "team_b_offense_deck"):
            if state.get(name):
                deck(state[name])
        for event in state.get("match_events", ()):
            if event["action"][0] == "play" and event["action"][1] in _OLD_FOR:
                event["action"][1] = _old(event["action"][1])
                event["card_id"] = _old(event.get("card_id"))
                changed += 1
            if event.get("play_result"):
                event["play_result"]["offensive_play"] = _old(event["play_result"]["offensive_play"])
    return changed


def _mid_match_controller() -> FootballGameController:
    controller = new_controller(21)
    rng = random.Random(21)
    for _ in range(4000):
        match = controller.state.match
        if match is not None and len(match.match_events) > 40:
            return controller
        assert step(controller, rng)
    pytest.fail("No mid-match state reached.")


@pytest.mark.slow
def test_version_6_saves_convert_retired_plays_and_keep_playing() -> None:
    assert CURRENT_SCHEMA_VERSION == 16  # 7 -> 8 and 9 -> 10 rewrite nothing; 8 -> 9 adds rival_builder; 10 -> 11 keeps a saved toss_rng; 11 -> 12, 12 -> 13, 13 -> 14 and 14 -> 15 change nothing here
    controller = _mid_match_controller()
    current = {"run": json.loads(json.dumps(controller.to_save_data()))}
    old = copy.deepcopy(current)
    assert _as_version_6(old) > 0
    assert old != current
    frozen = copy.deepcopy(old)
    migrated = migrate_payload(old, 6, to_version=15)  # 15 -> 16 rebuilds the shop
    assert old == frozen  # the input is never modified
    assert migrated == current  # copy ids, scheme ids, hands, and piles unchanged
    restored = FootballGameController.from_save_data(migrated["run"])
    assert restored.to_save_data() == controller.to_save_data()
    rng_a, rng_b = random.Random(9), random.Random(9)
    for _ in range(60):
        moved = step(controller, rng_a)
        assert step(restored, rng_b) == moved
        if not moved:
            break
    assert restored.to_save_data() == controller.to_save_data()


def test_version_6_shop_purchases_and_offers_convert() -> None:
    payload = {"run": {
        "shop": {
            "offensive_deck": [["human:purchased:1", "seam_pass"], ["human:offense:short_pass:1", "short_pass"]],
            "offers": {"plays_schemes": ["play:quick_out", "scheme:short_pass", None]},
            "purchased": [["plays_schemes", "play:crossing_route"], ["plays_schemes", "play:deep_dig"]],
            "purchased_play_schemes_today": ["play:crossing_route", "play:deep_dig", "scheme:medium_pass"],
        },
        "simulator": None,
    }}
    shop = migrate_payload(payload, 6, to_version=15)["run"]["shop"]
    assert shop["offensive_deck"] == [
        ["human:purchased:1", "read_option"], ["human:offense:short_pass:1", "toss_run"],
    ]
    assert shop["offers"]["plays_schemes"] == ["play:screen_pass", "scheme:short_pass", None]
    assert shop["purchased"] == [["plays_schemes", "play:read_option"]]
    assert shop["purchased_play_schemes_today"] == ["play:read_option", "scheme:medium_pass"]
