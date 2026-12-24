"""Plan step 22F's coaches: Halftime Adjustments, Go-For-It Coach, Next Man Up, Deep
Rotation, Multiple Looks, Identity Offense, and Identity Defense."""

from __future__ import annotations

import random
from dataclasses import replace
from pathlib import Path

import pytest

from perk_helpers import A, B, deck, simulator, snap, with_hand
from rival_cache import shares_week13_rivals, week13_rival
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import _TeamValues
from src.engine.football_coach_effects import (
    coach_play_yards,
    drive_families_run,
    halftime_power,
)
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballPosition,
    OffensivePlayAction,
)
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
)
from src.engine.football_fatigue import (
    FULL_BARS,
    MIN_POWER_KEPT,
    match_energy,
    player_power_kept,
    power_kept,
)
from src.engine.football_matchup import calculate_matchup_power
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG

CARDS = {card.card_id: card for card in COACH_UPGRADE_CATALOG}
NEW = ("halftime_adjustments", "go_for_it_coach", "next_man_up", "deep_rotation",
       "multiple_looks", "identity_offense", "identity_defense")
RB, QB, OL, WR = (FootballPosition.RB, FootballPosition.QB, FootballPosition.O_LINE,
                  FootballPosition.WR)
RUNS = ("outside_run_qb", "outside_run_wr", "inside_run_rb")
PASSES = ("short_pass_wr", "deep_pass_ol", "deep_pass_qb")


def _fx(*ids):
    return tuple(CARDS[i].coach_upgrade_effect for i in ids)


def _yards(state, play, side=None, **kwargs) -> float:
    return calculate_match_play_estimate(state, OffensivePlayAction(play), offense_side=side,
                                         **kwargs).yards_on_success


# -- the catalog -------------------------------------------------------------------------


def test_no_coach_text_shows_a_code_word() -> None:
    assert all(i in CARDS for i in NEW)
    for card in COACH_UPGRADE_CATALOG:
        text = card.description.lower()
        assert "counter" not in text and "scheme" not in text


# -- Halftime Adjustments ----------------------------------------------------------------


def _at_halftime(a_score: int, b_score: int, owner=A):
    """A snap that ends the 1st half at ``a_score``-``b_score``; ``owner`` has the upgrade."""
    field = "team_a_coach_upgrades" if owner is A else "team_b_coach_upgrades"
    sim = simulator(team_a_score=a_score, team_b_score=b_score, game_clock_seconds=5,
                    **{field: _fx("halftime_adjustments")})
    state = snap(sim, "inside_run_rb", yards=3)
    assert state.period == 2
    return state


@pytest.mark.parametrize(("a_score", "b_score", "on"), ((0, 7, True), (7, 7, False), (10, 7, False)))
def test_halftime_adjustments_turns_on_only_for_a_team_trailing_at_the_half(a_score, b_score, on) -> None:
    state = _at_halftime(a_score, b_score)
    assert halftime_power(state, A) == (5.0 if on else 0.0)
    assert halftime_power(state, B) == 0.0  # B doesn't own it


def test_halftime_adjustments_stays_on_after_taking_the_lead_and_into_overtime() -> None:
    state = _at_halftime(0, 7)
    ahead = replace(state, team_a_score=21)
    assert halftime_power(ahead, A) == 5.0
    assert halftime_power(replace(ahead, period=3, game_clock_seconds=240), A) == 5.0
    # Not in the 1st half, even when trailing.
    first_half = simulator(team_a_score=0, team_b_score=14,
                           team_a_coach_upgrades=_fx("halftime_adjustments")).state
    assert halftime_power(first_half, A) == 0.0


@pytest.mark.parametrize("owner_offense", (True, False))
def test_halftime_power_is_flat_per_player_before_energy_on_either_side(owner_offense) -> None:
    state = _at_halftime(0, 7)
    state = replace(state, possession=A if owner_offense else B,
                    awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
                    current_drive_defensive_scheme=DefensiveSchemeAction.STOP_DEEP_PASS_S)
    without = replace(state, team_a_coach_upgrades=())
    play = OffensivePlayAction.INSIDE_RUN_RB
    side = A if owner_offense else B
    on = calculate_match_play_estimate(state, play, offense_side=side).matchup
    off = calculate_match_play_estimate(without, play, offense_side=side).matchup
    offense, defense = (state.team_a, state.team_b) if owner_offense else (state.team_b, state.team_a)
    flat = dict(offense_card_power=5.0) if owner_offense else dict(defense_card_power=5.0)
    expected = calculate_matchup_power(offense, defense, play, DefensiveSchemeAction.STOP_DEEP_PASS_S, **flat)
    plain = calculate_matchup_power(offense, defense, play, DefensiveSchemeAction.STOP_DEEP_PASS_S)
    if owner_offense:
        assert on.offense - off.offense == pytest.approx(expected.offense - plain.offense)
        assert on.offense > off.offense and on.defense == off.defense
    else:
        assert on.defense - off.defense == pytest.approx(expected.defense - plain.defense)
        assert on.defense > off.defense and on.offense == off.offense


# -- Go-For-It Coach ---------------------------------------------------------------------


def _fourth(down=4, upgrades=("go_for_it_coach",), offense=A, **kwargs):
    """A drive in progress on ``down`` (and 2 to go)."""
    field = "team_a_coach_upgrades" if offense is A else "team_b_coach_upgrades"
    sim = simulator(offense=offense, **{field: _fx(*upgrades)}, **kwargs)
    if down == 4:  # the real flow: 4th down, then GO FOR IT
        sim.state = replace(sim.state, down=4, yards_to_go=2.0,
                            awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
        sim.resolve_fourth_down(FootballFourthDownAction.GO_FOR_IT)
    else:
        sim.state = replace(sim.state, down=down, yards_to_go=2.0)
    return sim


def test_go_for_it_adds_two_yards_on_fourth_down_only() -> None:
    for down in (1, 2, 3, 4):
        with_coach = _yards(_fourth(down).state, "inside_run_rb")
        without = _yards(_fourth(down, ()).state, "inside_run_rb")
        assert with_coach - without == pytest.approx(2.0 if down == 4 else 0.0)
    # Not on a try (a conversion), even from a 4th-down snapshot.
    state = _fourth().state
    assert coach_play_yards(state, OffensivePlayAction.INSIDE_RUN_RB, A, is_conversion=True) == 0.0


def test_go_for_it_resolution_matches_its_estimate_and_its_players_lose_no_bars() -> None:
    for upgrades in ((), ("go_for_it_coach",)):
        sim = _fourth(upgrades=upgrades)
        estimate = calculate_match_play_estimate(sim.state, OffensivePlayAction.INSIDE_RUN_RB)
        sim.rng.uniform = lambda low, high: (low + high) / 2
        state = sim.resolve_offensive_play(OffensivePlayAction.INSIDE_RUN_RB)
        result = state.match_events[-1].play_result
        assert result.yards_gained == pytest.approx(estimate.yards_on_success)
        energy = match_energy(state)
        lost = 0.0 if upgrades else 1.0
        assert energy[(A, RB)] == FULL_BARS - lost
        assert energy[(A, OL)] == energy[(A, QB)] == FULL_BARS  # they rest: only the lead plays
    # The rival's 4th-down play still costs its players (only the owner's are free).
    sim = _fourth(offense=B, upgrades=())
    sim.state = replace(sim.state, team_a_coach_upgrades=_fx("go_for_it_coach"))
    state = snap(sim, "inside_run_rb", yards=3)
    assert match_energy(state)[(B, RB)] == FULL_BARS - 1


def test_go_for_it_leaves_punts_and_field_goals_unchanged() -> None:
    """Same rolls, same kick result, with or without the upgrade."""
    for kick in (FootballFourthDownAction.PUNT, FootballFourthDownAction.FIELD_GOAL):
        results = []
        for upgrades in ((), ("go_for_it_coach",)):
            sim = _fourth(down=3, upgrades=upgrades, offense_field_position=70.0)
            sim.state = replace(sim.state, down=4,
                                awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
            sim.rng = random.Random(5)
            after = sim.resolve_fourth_down(kick)
            event = after.match_events[-1]
            results.append((event.points_scored, event.gross_yards, after.offense_field_position,
                            dict(match_energy(after))))
        assert results[0] == results[1]


def test_go_for_it_rebuilt_energy_survives_a_restore() -> None:
    from src.engine.football_match_save import match_state_from_save_data, match_state_to_save_data

    sim = _fourth()
    state = snap(sim, "inside_run_rb", yards=3)
    restored = match_state_from_save_data(match_state_to_save_data(state))
    assert dict(match_energy(restored)) == dict(match_energy(state))


# -- Next Man Up / Deep Rotation ----------------------------------------------------------


def test_power_floor_keeps_the_higher_of_floor_and_stamina() -> None:
    assert power_kept(1.0, 0.0) == pytest.approx(MIN_POWER_KEPT)
    assert power_kept(1.0, 0.0, 0.75) == pytest.approx(0.75)
    assert power_kept(2.0, 0.5, 0.75) == pytest.approx(0.75)  # 0.5 without
    assert power_kept(1.0, 0.9, 0.75) == pytest.approx(0.85)  # stamina already higher
    assert power_kept(4.0, 0.0, 0.75) == 1.0


@pytest.mark.parametrize(("upgrade", "offense"), (("next_man_up", True), ("deep_rotation", False)))
def test_the_floor_applies_to_its_own_side_only_with_and_without_a_stamina_upgrade(upgrade, offense) -> None:
    sim = simulator(scheme=None, offense_field_position=10.0)
    with_hand(sim, B, ["stop_outside_run_cb"], offensive=False)  # ¼ bar a snap for its defenders
    sim.select_defensive_scheme(DefensiveSchemeAction("stop_outside_run_cb"))
    for _ in range(7):
        snap(sim, "inside_run_rb", yards=11)  # the RB at 1 bar, the call's defenders at 2¼
    stamina_upgrade = "fourth_quarter_conditioning" if offense else "iron_lungs"
    base = sim.state
    defender = (DEFENSIVE_SCHEME_CATALOG["stop_outside_run_cb"].lead,)[0]
    tired = (A, RB) if offense else (B, defender)
    assert match_energy(base)[tired] < 2.5
    other = (B, defender) if offense else (A, RB)
    for extra in ((), (stamina_upgrade,)):
        plain = replace(base, team_a_coach_upgrades=_fx(*extra) if offense else (),
                        team_b_coach_upgrades=() if offense else _fx(*extra))
        floored = replace(base, team_a_coach_upgrades=_fx(upgrade, *extra) if offense else (),
                          team_b_coach_upgrades=() if offense else _fx(upgrade, *extra))
        kept = player_power_kept(plain, *tired)
        assert player_power_kept(floored, *tired) == pytest.approx(max(0.75, kept))
        assert player_power_kept(floored, *other) == player_power_kept(plain, *other)
    # In the matchup: the floor lifts the tired side's power, nothing else.
    play = OffensivePlayAction.INSIDE_RUN_RB
    plain_est = calculate_match_play_estimate(base, play)
    floor_fx = dict(team_a_coach_upgrades=_fx(upgrade)) if offense else dict(team_b_coach_upgrades=_fx(upgrade))
    floored_est = calculate_match_play_estimate(replace(base, **floor_fx), play)
    if offense:
        assert floored_est.matchup.offense > plain_est.matchup.offense
        assert floored_est.matchup.defense == plain_est.matchup.defense
    else:
        assert floored_est.matchup.defense > plain_est.matchup.defense
        assert floored_est.matchup.offense == plain_est.matchup.offense


# -- Multiple Looks ----------------------------------------------------------------------


def _looks(**kwargs):
    return simulator(team_a_coach_upgrades=_fx("multiple_looks"), **kwargs)


def _looks_bonus(state, play="inside_run_rb", **kwargs) -> float:
    return coach_play_yards(state, OffensivePlayAction(play), A, **kwargs)


def test_multiple_looks_counts_distinct_plays_this_drive_up_to_all_four() -> None:
    sim = _looks(offense_field_position=10.0)
    assert _looks_bonus(sim.state) == 0.0
    expected = []
    for play in ("inside_run_rb", "inside_run_rb", "outside_run_qb", "deep_pass_qb", "outside_run_wr", "short_pass_wr", "deep_pass_ol",
                 "inside_run_rb"):  # another lead of a play is not another play
        snap(sim, play, yards=11)  # always a first down, never a touchdown
        expected.append(min(5.0, drive_families_run(sim.state, A)))
        assert _looks_bonus(sim.state) == expected[-1]
    assert expected == [1, 1, 2, 3, 3, 4, 4, 4]
    assert drive_families_run(sim.state, A) == 4
    # In the estimate and the resolution alike.
    without = replace(sim.state, team_a_coach_upgrades=())
    assert _yards(sim.state, "inside_run_rb") - _yards(without, "inside_run_rb") == pytest.approx(4.0)


def test_multiple_looks_resets_each_drive_and_skips_overturned_snaps_and_tries() -> None:
    sim = _looks()
    snap(sim, "inside_run_rb", yards=3)
    snap(sim, "deep_pass_qb", yards=4)
    assert _looks_bonus(sim.state) == 2.0
    with_hand(sim, A, ["challenge"])
    copy_id = next(c.copy_id for c in sim.state.team_a_offense_deck.hand if c.card_id == "challenge")
    sim.resolve_bonus_card(copy_id)  # overturns the deep pass
    assert sim.state.match_events[-1].reverses_event_sequences
    assert _looks_bonus(sim.state) == 1.0
    # A touchdown, then a two-point try: the try gets the drive's bonus but adds no family.
    sim = _looks(offense_field_position=90.0)
    snap(sim, "inside_run_rb", yards=3)
    snap(sim, "inside_run_rb", yards=15)  # touchdown
    assert sim.state.awaited_action is FootballAwaitedAction.CONVERSION
    assert _looks_bonus(sim.state, "deep_pass_qb", is_conversion=True) == 1.0
    sim.rng.uniform = lambda low, high: (low + high) / 2
    sim.resolve_conversion(FootballConversionAction.TWO_POINT, OffensivePlayAction.DEEP_PASS_QB)
    assert drive_families_run(sim.state, A) <= 1
    # A new drive starts at 0.
    sim = _looks()
    snap(sim, "inside_run_rb", yards=3)
    sim.state = replace(sim.state, awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
                        down=1, yards_to_go=10.0, current_drive_defensive_scheme=None)
    sim.select_defensive_scheme(DefensiveSchemeAction.STOP_INSIDE_RUN_DL)
    assert _looks_bonus(sim.state) == 0.0


# -- Identity Offense / Defense ----------------------------------------------------------


def _decks(runs: int, passes: int, prefix: str):
    cards = [RUNS[i % 3] for i in range(runs)] + [PASSES[i % 3] for i in range(passes)]
    return deck(prefix, cards + ["breather", "challenge"], 3)


def _identity_state(off_runs, off_passes, def_runs=0, def_passes=0):
    from perk_helpers import full_decks, match

    calls_run = ("stop_inside_run_dl",) * def_runs
    calls_pass = ("stop_deep_pass_s",) * def_passes
    b = full_decks("b")
    b["defense"] = deck("b:d", calls_run + calls_pass or ("stop_outside_run_cb",), 2)
    a = full_decks("a")
    a["offense"] = _decks(off_runs, off_passes, "a:o")
    return match(a_decks=a, b_decks=b, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
                 current_drive_defensive_scheme=DefensiveSchemeAction.STOP_OUTSIDE_RUN_CB,
                 team_a_coach_upgrades=_fx("identity_offense"),
                 team_b_coach_upgrades=_fx("identity_defense"))


@pytest.mark.parametrize(("runs", "passes", "run_bonus", "pass_bonus"), (
    (5, 5, 0, 0), (6, 5, 2, 0), (5, 6, 0, 2), (6, 6, 2, 2), (3, 3, 0, 0),
))
def test_identity_offense_switches_on_at_six_copies_of_a_kind(runs, passes, run_bonus, pass_bonus) -> None:
    state = _identity_state(runs, passes)  # no Identity Defense half on (0 calls)
    for play, bonus in (("inside_run_rb", run_bonus), ("outside_run_qb", run_bonus), ("outside_run_wr", run_bonus),
                        ("short_pass_wr", pass_bonus), ("deep_pass_ol", pass_bonus), ("deep_pass_qb", pass_bonus)):
        assert coach_play_yards(state, OffensivePlayAction(play), A) == bonus
        assert coach_play_yards(state, OffensivePlayAction(play), A, is_conversion=True) == bonus


@pytest.mark.parametrize(("runs", "passes", "run_cut", "pass_cut"), (
    (5, 5, 0, 0), (6, 5, 2, 0), (5, 6, 0, 2), (6, 6, 2, 2),
))
def test_identity_defense_switches_on_at_six_calls_and_ignores_the_current_call(
        runs, passes, run_cut, pass_cut) -> None:
    state = replace(_identity_state(3, 3, runs, passes), team_a_coach_upgrades=())
    for call in (DefensiveSchemeAction.STOP_OUTSIDE_RUN_CB, DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
                 DefensiveSchemeAction.STOP_DEEP_PASS_S):
        current = replace(state, current_drive_defensive_scheme=call)
        assert coach_play_yards(current, OffensivePlayAction.INSIDE_RUN_RB, A) == -run_cut
        assert coach_play_yards(current, OffensivePlayAction.DEEP_PASS_QB, A) == -pass_cut


def test_identity_counts_every_owned_copy_not_the_hand() -> None:
    state = _identity_state(6, 0)
    deck_state = state.team_a_offense_deck
    moved = replace(deck_state, hand=(), draw_pile=(), discard_pile=deck_state.owned)
    assert coach_play_yards(replace(state, team_a_offense_deck=moved), OffensivePlayAction.INSIDE_RUN_RB, A) == 2


# -- estimates, secrecy, and resolution --------------------------------------------------


def _everything_state():
    state = _identity_state(6, 6, 6, 6)
    every = _fx(*NEW)
    return replace(state, team_a_coach_upgrades=every, team_b_coach_upgrades=every, down=4,
                   yards_to_go=3.0)


def test_the_blind_estimate_includes_them_and_never_depends_on_the_call() -> None:
    state = _everything_state()
    for play in OffensivePlayAction:
        if play.value not in RUNS + PASSES:
            continue
        values = {
            round(calculate_blind_play_estimate(
                replace(state, current_drive_defensive_scheme=call), play).expected_yards, 9)
            for call in (DefensiveSchemeAction.STOP_INSIDE_RUN_DL, DefensiveSchemeAction.STOP_DEEP_PASS_S,
                         DefensiveSchemeAction.STOP_OUTSIDE_RUN_CB)
        }
        assert len(values) == 1, play
    # Every blind component carries the same coach yards as the real-call estimate
    # for that call: 4th down +2, Identity Offense +2, Identity Defense -2.
    play = OffensivePlayAction.INSIDE_RUN_RB
    assert coach_play_yards(state, play, A) == 2.0
    plain = replace(state, team_a_coach_upgrades=(), team_b_coach_upgrades=())
    blind = calculate_blind_play_estimate(state, play)
    blind_plain = calculate_blind_play_estimate(plain, play)
    for (_w, component), (_p, base) in zip(blind.components, blind_plain.components):
        assert component.yards_on_success - base.yards_on_success == pytest.approx(2.0)
    real = calculate_match_play_estimate(state, play)
    real_plain = calculate_match_play_estimate(plain, play)
    assert real.yards_on_success - real_plain.yards_on_success == pytest.approx(2.0)


def test_resolution_uses_the_same_coach_yards_as_the_estimate() -> None:
    sim = simulator(team_a_coach_upgrades=_fx("go_for_it_coach", "multiple_looks"))
    snap(sim, "outside_run_qb", yards=2)
    sim.state = replace(sim.state, down=4)
    estimate = calculate_match_play_estimate(sim.state, OffensivePlayAction.INSIDE_RUN_RB)
    sim.rng.uniform = lambda low, high: (low + high) / 2
    result = sim.resolve_offensive_play(OffensivePlayAction.INSIDE_RUN_RB).match_events[-1].play_result
    assert result.yards_gained == pytest.approx(estimate.yards_on_success)


def test_no_new_code_reads_the_opposing_call() -> None:
    root = Path(__file__).resolve().parents[1] / "src" / "engine"
    assert "current_drive_defensive_scheme" not in (root / "football_coach_effects.py").read_text()
    assert "current_drive_defensive_scheme" not in (root / "football_fatigue.py").read_text()


# -- rivals buy them ---------------------------------------------------------------------


def _values(offense_ids, defense_ids, difficulty=FootballAIDifficulty.HARD):
    from src.engine.football import FootballCardCopy
    from tests.test_football_coach_upgrades import _roster

    shop = FootballShop(_roster("Rival", stamina=0.3), 3, game_number=6)
    shop._offensive_deck = tuple(FootballCardCopy(f"o{i}", c) for i, c in enumerate(offense_ids))
    shop._defensive_deck = tuple(FootballCardCopy(f"d{i}", c) for i, c in enumerate(defense_ids))
    return _TeamValues(shop, difficulty)


def test_rival_values_tell_a_good_buy_from_a_bad_one() -> None:
    balanced = _values(RUNS + PASSES, ("stop_inside_run_dl", "stop_deep_pass_s") * 3)
    run_heavy = _values(RUNS * 2 + PASSES, ("stop_inside_run_dl",) * 6 + ("stop_deep_pass_s",))
    one_family = _values(("inside_run_rb",) * 8, ("stop_inside_run_dl",) * 6)
    value = lambda values, i: values.coach_value(CARDS[i].coach_upgrade_effect)  # noqa: E731
    assert value(balanced, "identity_offense") == 0.0
    assert value(run_heavy, "identity_offense") > 0.0
    assert value(balanced, "identity_defense") == 0.0
    assert value(run_heavy, "identity_defense") > 0.0
    assert value(balanced, "multiple_looks") > value(one_family, "multiple_looks") > 0.0
    for upgrade in ("halftime_adjustments", "go_for_it_coach", "next_man_up", "deep_rotation"):
        assert value(balanced, upgrade) > 0.0
    # A fresh-legged roster gains nothing from the power floor.
    fresh = _values(RUNS + PASSES, ("stop_inside_run_dl",) * 6)
    from tests.test_football_coach_upgrades import _roster

    fresh.roster = _roster("Iron", stamina=1.0)
    assert value(fresh, "next_man_up") == 0.0


@shares_week13_rivals
@pytest.mark.slow
def test_rivals_buy_the_new_upgrades_in_their_simulated_shopping() -> None:
    from src.engine.football_ai_teams import AI_TEAM_CATALOG

    bought: dict[str, int] = {}
    for difficulty in (FootballAIDifficulty.STANDARD, FootballAIDifficulty.HARD):
        for seed in range(4):
            rival = week13_rival(seed, AI_TEAM_CATALOG[seed].team_id, difficulty)
            for effect in rival.coach_upgrades:
                bought[effect.upgrade_id] = bought.get(effect.upgrade_id, 0) + 1
            assert not {"huddle_up", "pattern_match"} & set(bought)
    assert set(bought) & set(NEW), bought
