"""Every specialist perk: trigger, limit, exact effect, caps, both teams (no partner rule)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballPosition,
    FootballTurnoverType,
    OffensivePlayAction,
)
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_perk_context import perk_history
from src.engine.football_fatigue import player_power_kept, team_energy
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
    calculate_play_estimate,
)
from src.engine.football_kicking import (
    field_goal_success_probability,
    field_goal_success_probability_for_team,
)
from tests.perk_helpers import (
    A, B, K, ScriptedRNG, ensure_in_hand, fired, last_play, match, simulator, snap,
)

P = OffensivePlayAction
S = DefensiveSchemeAction
RUN_SECONDS = OFFENSIVE_PLAY_CATALOG["inside_run_rb"].clock_seconds
PA_SECONDS = OFFENSIVE_PLAY_CATALOG["deep_pass_ol"].clock_seconds
DEEP_SECONDS = OFFENSIVE_PLAY_CATALOG["deep_pass_qb"].clock_seconds


def _energy_left(sim, side, position) -> float:
    """The share of power a player keeps at their energy right now."""
    return player_power_kept(sim.state, side, position)


def _estimate(sim, play: str):
    return calculate_match_play_estimate(sim.state, P(play))


def _no_perk_estimate(sim, play: str):
    """The same snap with every player perk ignored."""
    state = sim.state
    offense = state.team_a if state.possession is A else state.team_b
    defense = state.team_b if state.possession is A else state.team_a
    defending = B if state.possession is A else A
    return calculate_play_estimate(
        offense, defense, P(play), state.current_drive_defensive_scheme,
        offense_energy=team_energy(state, state.possession),
        defense_energy=team_energy(state, defending),
        down=state.down,
    )


# -- estimate perks: power ---------------------------------------------------------------


@pytest.mark.parametrize("offense", (A, B))
def test_motion_jump_adds_eight_wr_power_on_the_first_wr_play_of_each_drive(offense) -> None:
    sim = simulator((K.MOTION_JUMP,) if offense is A else (), (K.MOTION_JUMP,) if offense is B else (),
                    offense=offense, scheme="stop_deep_pass_s")
    with_perk, without = _estimate(sim, "deep_pass_wr"), _no_perk_estimate(sim, "deep_pass_wr")
    # The lead's flat bump is all that changes (no partnership bonus).
    assert with_perk.matchup.offense - without.matchup.offense == pytest.approx(8.0)
    assert [(a.kind, a.team) for a in with_perk.player_perks] == [(K.MOTION_JUMP, offense)]
    # A play another player leads: no bump and the use is not spent.
    assert not _estimate(sim, "inside_run_rb").player_perks
    snap(sim, "deep_pass_wr", yards=3)
    assert fired(sim.state, K.MOTION_JUMP, offense)
    assert not _estimate(sim, "short_pass_wr").player_perks  # once per drive


def test_pocket_presence_starts_on_the_fifth_snap_of_a_drive() -> None:
    sim = simulator((K.POCKET_PRESENCE,), scheme="stop_inside_run_dl", offense_field_position=10.0)
    for _ in range(4):
        assert not _estimate(sim, "outside_run_qb").player_perks
        snap(sim, "outside_run_qb", yards=11)
    estimate = _estimate(sim, "outside_run_qb")
    assert [(a.kind, a.value) for a in estimate.player_perks] == [(K.POCKET_PRESENCE, 5.0)]
    # Only the flat bump after energy (no partnership bonus).
    assert estimate.matchup.offense - _no_perk_estimate(sim, "outside_run_qb").matchup.offense == pytest.approx(
        5.0 * _energy_left(sim, A, FootballPosition.QB), rel=1e-6
    )
    assert not _estimate(sim, "inside_run_rb").player_perks  # the RB leads it


@pytest.mark.parametrize(("down", "to_go", "fires"), ((3, 3.0, True), (4, 1.0, True), (3, 3.5, False), (2, 1.0, False)))
def test_pull_lead_on_short_yardage_money_downs(down, to_go, fires) -> None:
    sim = simulator((K.PULL_LEAD,), scheme="stop_deep_pass_s")
    sim.state = replace(sim.state, down=down, yards_to_go=to_go)
    estimate = _estimate(sim, "inside_run_ol")
    assert bool(estimate.player_perks) is fires
    if fires:
        # Just the flat +10 (no partnership bonus).
        assert estimate.matchup.offense - _no_perk_estimate(sim, "inside_run_ol").matchup.offense == pytest.approx(10.0)
    assert not _estimate(sim, "deep_pass_qb").player_perks  # the QB leads it


def test_edge_set_wins_the_first_rival_snap_only_when_the_dline_contributes() -> None:
    sim = simulator((), (K.EDGE_SET,), scheme="stop_inside_run_dl")
    estimate = _estimate(sim, "inside_run_rb")
    assert [(a.kind, a.team) for a in estimate.player_perks] == [(K.EDGE_SET, B)]
    assert estimate.matchup.defense - _no_perk_estimate(sim, "inside_run_rb").matchup.defense == pytest.approx(
        8.0
    )
    snap(sim, "inside_run_rb", yards=2)
    assert not _estimate(sim, "inside_run_rb").player_perks
    deep = simulator((), (K.EDGE_SET,), scheme="stop_deep_pass_s")  # the safeties lead it
    assert not _estimate(deep, "inside_run_rb").player_perks


def test_captains_adjustment_powers_linebackers_after_a_rival_run_first_down() -> None:
    sim = simulator((), (K.CAPTAINS_ADJUSTMENT,), scheme="stop_short_pass_lb")
    assert not _estimate(sim, "outside_run_qb").player_perks
    state = snap(sim, "inside_run_rb", yards=11)
    assert fired(state, K.CAPTAINS_ADJUSTMENT, B, applied=False)
    later = _estimate(sim, "outside_run_qb")
    assert [(a.kind, a.applied) for a in later.player_perks] == [(K.CAPTAINS_ADJUSTMENT, True)]
    assert later.matchup.defense - _no_perk_estimate(sim, "outside_run_qb").matchup.defense == pytest.approx(
        8.0 * _energy_left(sim, B, FootballPosition.LINEBACKERS)
    )
    snap(sim, "outside_run_qb", yards=3)
    snap(sim, "outside_run_qb", yards=3)
    assert len(fired(last_play(sim.state), K.CAPTAINS_ADJUSTMENT, B)) == 1  # applied, never re-triggered


@pytest.mark.parametrize(("down", "fires"), ((3, True), (2, False), (4, False)))
def test_nickel_lock_on_third_down(down, fires) -> None:
    sim = simulator((), (K.NICKEL_LOCK,), scheme="stop_outside_run_cb")
    sim.state = replace(sim.state, down=down, yards_to_go=4.0)
    estimate = _estimate(sim, "deep_pass_qb")
    assert bool(estimate.player_perks) is fires
    if fires:
        assert estimate.matchup.defense - _no_perk_estimate(sim, "deep_pass_qb").matchup.defense == pytest.approx(8.0)


def test_downhill_fill_powers_safeties_against_runs_in_safety_schemes() -> None:
    sim = simulator((), (K.DOWNHILL_FILL,), scheme="stop_deep_pass_s")
    estimate = _estimate(sim, "inside_run_rb")
    assert estimate.matchup.defense - _no_perk_estimate(sim, "inside_run_rb").matchup.defense == pytest.approx(10.0)
    assert not _estimate(sim, "short_pass_wr").player_perks
    assert not _estimate(simulator((), (K.DOWNHILL_FILL,), scheme="stop_inside_run_dl"), "inside_run_rb").player_perks


def test_screen_wall_debuffs_the_rival_dline_for_the_rest_of_the_drive() -> None:
    sim = simulator((K.SCREEN_WALL,), scheme="stop_inside_run_dl")
    assert not _estimate(sim, "inside_run_rb").player_perks
    snap(sim, "deep_pass_ol", yards=4)
    assert fired(sim.state, K.SCREEN_WALL, A, applied=False)
    estimate = _estimate(sim, "inside_run_rb")
    assert [(a.kind, a.applied) for a in estimate.player_perks] == [(K.SCREEN_WALL, True)]
    assert _no_perk_estimate(sim, "inside_run_rb").matchup.defense - estimate.matchup.defense == pytest.approx(
        8.0 * _energy_left(sim, B, FootballPosition.D_LINE)
    )
    # An incomplete pass does not trigger it.
    other = simulator((K.SCREEN_WALL,), scheme="stop_inside_run_dl")
    snap(other, "deep_pass_ol", randoms=("incomplete",))
    assert not fired(other.state, K.SCREEN_WALL)


# -- estimate perks: counters, yards, and odds -------------------------------------------


def test_checkdown_adds_two_yards_to_the_next_rb_play_after_a_qb_incompletion() -> None:
    sim = simulator((K.CHECKDOWN,), scheme="stop_inside_run_dl")
    snap(sim, "deep_pass_qb", randoms=("incomplete",))
    estimate = _estimate(sim, "short_pass_rb")
    assert estimate.yards_on_success - _no_perk_estimate(sim, "short_pass_rb").yards_on_success == pytest.approx(2.0)
    assert not _estimate(sim, "deep_pass_ol").player_perks  # the O-line leads it
    state = snap(sim, "short_pass_rb", yards=6.0)
    assert last_play(state).play_result.yards_gained == pytest.approx(6.0)
    assert fired(state, K.CHECKDOWN, A)[0].value == 2.0
    assert not _estimate(sim, "short_pass_rb").player_perks  # next snap only


def test_checkdown_follows_any_incompletion_and_pays_nothing_on_a_turnover() -> None:
    sim = simulator((K.CHECKDOWN,), scheme="stop_deep_pass_s")
    snap(sim, "deep_pass_ol", randoms=("incomplete",))  # any incompletion arms it, not only a QB pass
    assert [a.kind for a in _estimate(sim, "inside_run_rb").player_perks] == [K.CHECKDOWN]
    assert not _estimate(sim, "outside_run_wr").player_perks  # the WR leads it
    state = snap(sim, "inside_run_rb", randoms=("turnover",))  # fumble
    assert last_play(state).play_result.turnover and not fired(last_play(state), K.CHECKDOWN)


def test_downhill_rewards_runs_after_rb_plays() -> None:
    sim = simulator((K.DOWNHILL,), scheme="stop_deep_pass_s")
    assert not _estimate(sim, "inside_run_rb").player_perks
    snap(sim, "short_pass_rb", yards=3)
    assert _estimate(sim, "inside_run_rb").player_perks[0].value == 1.0
    snap(sim, "inside_run_rb", yards=3)
    assert _estimate(sim, "inside_run_rb").player_perks[0].value == 2.0
    snap(sim, "deep_pass_qb", yards=1)  # led by the QB
    assert not _estimate(sim, "inside_run_rb").player_perks


def test_safety_blitz_trades_incompletions_for_yards_on_second_and_third_down() -> None:
    sim = simulator((), (K.SAFETY_BLITZ,), scheme="stop_outside_run_dl")
    sim.state = replace(sim.state, down=2, yards_to_go=6.0)
    estimate, plain = _estimate(sim, "deep_pass_qb"), _no_perk_estimate(sim, "deep_pass_qb")
    assert estimate.incomplete_probability == pytest.approx(plain.incomplete_probability + 0.10)
    assert estimate.yards_on_success == pytest.approx(plain.yards_on_success + 2.0)
    assert not _estimate(sim, "inside_run_rb").player_perks
    sim.state = replace(sim.state, down=1)
    assert not _estimate(sim, "deep_pass_qb").player_perks


# -- estimate / resolution / AI parity ----------------------------------------------------


def test_resolution_uses_the_estimate_and_records_its_perks() -> None:
    sim = simulator((K.MOTION_JUMP,), (K.NICKEL_LOCK,), scheme="stop_outside_run_cb")
    sim.state = replace(sim.state, down=3, yards_to_go=2.0)
    estimate = _estimate(sim, "deep_pass_wr")
    state = snap(sim, "deep_pass_wr", yards=4)
    result = last_play(state).play_result
    assert result.offense_power == pytest.approx(estimate.matchup.offense)
    assert result.defense_power == pytest.approx(estimate.matchup.defense)
    kinds = [a.kind for a in result.perk_activations]
    assert kinds[:2] == [K.MOTION_JUMP, K.NICKEL_LOCK]


def test_hard_ai_scores_plays_with_the_same_perk_estimate() -> None:
    from src.engine.football_ai import FootballAI
    from src.engine.football_ai_settings import FootballAIDifficulty

    sim = simulator((), (K.CHECKDOWN,), offense=B, scheme="stop_inside_run_dl")
    snap(sim, "deep_pass_qb", randoms=("incomplete",))
    ai = FootballAI(B, FootballAIDifficulty.HARD, 3)
    score = ai._hard_play_score(sim.state, P.SHORT_PASS_RB)
    # AI offense is blind to the rival's call: the deck-weighted estimate, perks included.
    estimate = calculate_blind_play_estimate(sim.state, P.SHORT_PASS_RB, offense_side=B)
    assert K.CHECKDOWN in [a.kind for a in estimate.player_perks]
    expected = (
        ai._situational_play_score(sim.state, P.SHORT_PASS_RB)
        + 1.2 * estimate.expected_yards
        + 8.0 * estimate.first_down_probability(sim.state.yards_to_go)
        - 12.0 * estimate.turnover_probability
    )
    assert score == pytest.approx(expected)


# -- resolution perks: reroll and result swaps (§2 steps 3-4) ----------------------------


def test_contested_catch_rerolls_one_failed_deep_pass_per_game() -> None:
    sim = simulator((K.CONTESTED_CATCH,), scheme="stop_inside_run_dl")
    state = snap(sim, "deep_pass_qb", randoms=("incomplete", 0.99), yards=8.0)
    result = last_play(state).play_result
    assert not result.incomplete and result.yards_gained == pytest.approx(8.0)
    assert fired(last_play(state), K.CONTESTED_CATCH, A)[0].value == 1.0
    state = snap(sim, "deep_pass_qb", randoms=("incomplete", 0.99))
    assert last_play(state).play_result.incomplete  # once per game
    other = simulator((K.CONTESTED_CATCH,), scheme="stop_inside_run_dl")
    assert last_play(snap(other, "short_pass_qb", randoms=("incomplete", 0.99))).play_result.incomplete


def test_contested_catch_second_roll_stands() -> None:
    sim = simulator((K.CONTESTED_CATCH,), scheme="stop_inside_run_dl")
    state = snap(sim, "deep_pass_qb", randoms=("incomplete", "incomplete"))
    assert last_play(state).play_result.incomplete
    assert fired(last_play(state), K.CONTESTED_CATCH, A)[0].value == 0.0


def test_pass_pro_erases_the_first_interception_on_any_pass() -> None:
    sim = simulator((K.PASS_PRO,), scheme="stop_inside_run_dl")
    state = snap(sim, "deep_pass_qb", randoms=("turnover",))  # interception band
    result = last_play(state).play_result
    assert result.incomplete and not result.turnover and result.clock_seconds_used == 5
    assert state.down == 2 and state.possession is A
    assert fired(last_play(state), K.PASS_PRO, A)
    state = snap(sim, "deep_pass_qb", randoms=("turnover",))
    assert last_play(state).play_result.turnover  # once per game
    play_action = simulator((K.PASS_PRO,), scheme="stop_inside_run_dl")
    result = last_play(snap(play_action, "deep_pass_ol", randoms=("turnover",))).play_result
    assert result.incomplete and not result.turnover  # any lead


def test_tip_drill_turns_a_money_down_incompletion_into_an_interception() -> None:
    sim = simulator((), (K.TIP_DRILL,), scheme="stop_deep_pass_s")
    sim.state = replace(sim.state, down=3, yards_to_go=7.0)
    state = snap(sim, "deep_pass_qb", randoms=("incomplete",))
    result = last_play(state).play_result
    assert result.turnover and result.turnover_type is FootballTurnoverType.INTERCEPTION
    assert state.possession is B and state.offense_field_position == pytest.approx(60.0)
    assert fired(last_play(state), K.TIP_DRILL, B)
    second_down = simulator((), (K.TIP_DRILL,), scheme="stop_deep_pass_s")
    second_down.state = replace(second_down.state, down=2)
    assert last_play(snap(second_down, "deep_pass_qb", randoms=("incomplete",))).play_result.incomplete
    no_safeties = simulator((), (K.TIP_DRILL,), scheme="stop_inside_run_dl")
    no_safeties.state = replace(no_safeties.state, down=3)
    assert last_play(snap(no_safeties, "deep_pass_qb", randoms=("incomplete",))).play_result.incomplete


def test_stunt_sack_turns_a_qb_incompletion_into_a_five_yard_sack() -> None:
    sim = simulator((), (K.STUNT_SACK,), scheme="stop_inside_run_dl")
    state = snap(sim, "deep_pass_ol", randoms=("incomplete",))
    result = last_play(state).play_result
    assert not result.incomplete and result.yards_gained == pytest.approx(-5.0)
    assert result.clock_seconds_used == PA_SECONDS and state.down == 2 and state.yards_to_go == pytest.approx(15.0)
    assert fired(last_play(state), K.STUNT_SACK, B)[0].value == 5.0
    assert last_play(snap(sim, "deep_pass_ol", randoms=("incomplete",))).play_result.incomplete  # 1/drive
    deep_call = simulator((), (K.STUNT_SACK,), scheme="stop_deep_pass_s")
    assert last_play(snap(deep_call, "deep_pass_ol", randoms=("incomplete",))).play_result.incomplete  # no D-line


def test_stunt_sack_into_the_end_zone_is_a_safety() -> None:
    sim = simulator((), (K.STUNT_SACK,), scheme="stop_inside_run_dl", offense_field_position=3.0)
    state = snap(sim, "deep_pass_ol", randoms=("incomplete",))
    assert last_play(state).points_scored == 2 and state.team_b_score == 2


def test_a_result_is_swapped_at_most_once_offense_first() -> None:
    sim = simulator((K.PASS_PRO,), (K.TIP_DRILL, K.STUNT_SACK), scheme="stop_outside_run_s")
    sim.state = replace(sim.state, down=3, yards_to_go=8.0)
    state = snap(sim, "deep_pass_qb", randoms=("turnover",))  # an interception
    result = last_play(state).play_result
    assert result.incomplete and not result.turnover
    kinds = [a.kind for a in last_play(state).perk_activations]
    assert K.PASS_PRO in kinds and K.TIP_DRILL not in kinds and K.STUNT_SACK not in kinds


def test_tip_drill_comes_before_stunt_sack() -> None:
    sim = simulator((), (K.TIP_DRILL, K.STUNT_SACK), scheme="stop_outside_run_s")
    sim.state = replace(sim.state, down=3, yards_to_go=8.0)
    state = snap(sim, "deep_pass_ol", randoms=("incomplete",))
    kinds = [a.kind for a in last_play(state).perk_activations]
    assert last_play(state).play_result.turnover and K.TIP_DRILL in kinds and K.STUNT_SACK not in kinds


# -- resolution perks: yards (step 5) -------------------------------------------------------


def test_orbit_breakaway_rolls_for_eight_more_yards_once_per_half_when_it_hits() -> None:
    sim = simulator((K.ORBIT_BREAKAWAY,), scheme="stop_inside_run_dl", offense_field_position=20.0)
    # Rolls: the snap (a catch), the big-play roll (no breakaway), then Orbit's own roll.
    state = snap(sim, "short_pass_wr", randoms=(0.99, 0.99, 0.5), yards=4.0)  # roll misses
    assert last_play(state).play_result.yards_gained == pytest.approx(4.0)
    assert not fired(last_play(state), K.ORBIT_BREAKAWAY)
    state = snap(sim, "short_pass_wr", randoms=(0.99, 0.99, 0.1), yards=20.0)  # hits, past 25
    assert last_play(state).play_result.yards_gained == pytest.approx(28.0)
    assert fired(last_play(state), K.ORBIT_BREAKAWAY, A)[0].value == 8.0
    state = snap(sim, "short_pass_wr", randoms=(0.99, 0.99, 0.1), yards=4.0)
    assert last_play(state).play_result.yards_gained == pytest.approx(4.0)  # spent this half


def test_orbit_breakaway_never_adds_to_a_breakaway() -> None:
    sim = simulator((K.ORBIT_BREAKAWAY,), scheme="stop_inside_run_dl", offense_field_position=20.0)
    state = snap(sim, "short_pass_wr", randoms=(0.99, 0.0, 0.0), yards=4.0)
    result = last_play(state).play_result
    assert result.breakaway and not fired(last_play(state), K.ORBIT_BREAKAWAY)


def test_fall_forward_floors_one_run_per_drive_and_prevents_a_safety() -> None:
    sim = simulator((K.FALL_FORWARD,), scheme="stop_deep_pass_s", offense_field_position=0.5)
    state = snap(sim, "inside_run_rb", yards=-2.0)
    assert last_play(state).play_result.yards_gained == pytest.approx(1.0) and not last_play(state).points_scored
    assert fired(last_play(state), K.FALL_FORWARD, A)
    state = snap(sim, "inside_run_rb", yards=-0.5)
    assert last_play(state).play_result.yards_gained == pytest.approx(0.0)  # 1/drive
    assert not fired(last_play(snap(simulator((K.FALL_FORWARD,), scheme="stop_inside_run_dl"), "inside_run_rb", yards=2.0)),
                     K.FALL_FORWARD)


def test_contain_caps_screens_when_the_dline_contributes() -> None:
    sim = simulator((), (K.CONTAIN,), scheme="stop_inside_run_dl")
    state = snap(sim, "short_pass_wr", yards=12.0)
    assert last_play(state).play_result.yards_gained == pytest.approx(6.0)
    assert fired(last_play(state), K.CONTAIN, B)[0].value == 6.0
    no_dline = simulator((), (K.CONTAIN,), scheme="stop_deep_pass_s")
    assert last_play(snap(no_dline, "short_pass_wr", yards=12.0)).play_result.yards_gained == pytest.approx(12.0)


def test_contain_caps_a_screen_breakaway_and_hides_it() -> None:
    sim = simulator((), (K.CONTAIN,), scheme="stop_inside_run_dl")
    state = snap(sim, "short_pass_wr", randoms=(0.99, 0.0), yards=5.0)  # the big-play roll breaks away
    result = last_play(state).play_result
    assert result.yards_gained == pytest.approx(6.0)
    assert not result.breakaway  # a capped breakaway reads as an ordinary play


def test_deep_lock_caps_completions_after_offensive_bonuses() -> None:
    sim = simulator((K.ORBIT_BREAKAWAY,), (K.DEEP_LOCK,), scheme="stop_deep_pass_cb", offense_field_position=20.0)
    state = snap(sim, "short_pass_wr", randoms=(0.99, 0.99, 0.0), yards=7.0)
    assert last_play(state).play_result.yards_gained == pytest.approx(8.0)
    kinds = [a.kind for a in last_play(state).perk_activations]
    assert kinds.index(K.ORBIT_BREAKAWAY) < kinds.index(K.DEEP_LOCK)
    other = simulator((), (K.DEEP_LOCK,), scheme="stop_outside_run_s")
    assert last_play(snap(other, "deep_pass_qb", yards=14.0)).play_result.yards_gained == pytest.approx(14.0)
    breakaway = simulator((), (K.DEEP_LOCK,), scheme="stop_deep_pass_cb", offense_field_position=20.0)
    # A stopped Deep Pass: no sack, a catch, then the big-play roll breaks away.
    result = last_play(snap(breakaway, "deep_pass_qb", randoms=(0.99, 0.99, 0.0), yards=9.0)).play_result
    assert result.yards_gained == pytest.approx(8.0) and not result.breakaway


# -- resolution perks: spot (step 6), defense has the last word ---------------------------


def test_move_the_sticks_reaches_the_line_on_a_short_catch() -> None:
    sim = simulator((K.MOVE_THE_STICKS,), scheme="stop_inside_run_dl")
    state = snap(sim, "short_pass_wr", yards=8.0)
    assert state.down == 1 and last_play(state).play_result.yards_gained == pytest.approx(10.0)
    assert fired(last_play(state), K.MOVE_THE_STICKS, A)
    state = snap(sim, "short_pass_wr", yards=8.0)
    assert state.down == 2  # once per half
    far = simulator((K.MOVE_THE_STICKS,), scheme="stop_inside_run_dl")
    assert snap(far, "short_pass_wr", yards=7.9).down == 2  # more than 2 yards short
    goal = simulator((K.MOVE_THE_STICKS,), scheme="stop_inside_run_dl", offense_field_position=95.0)
    goal.state = replace(goal.state, yards_to_go=5.0)
    assert not fired(last_play(snap(goal, "short_pass_wr", yards=4.0)), K.MOVE_THE_STICKS)  # goal to go


def test_hold_the_line_stops_a_narrow_money_down_conversion() -> None:
    sim = simulator((), (K.HOLD_THE_LINE,), scheme="stop_deep_pass_s")
    sim.state = replace(sim.state, down=3, yards_to_go=4.0)
    state = snap(sim, "inside_run_rb", yards=5.5)
    assert state.down == 4 and state.yards_to_go == pytest.approx(0.5)
    assert last_play(state).play_result.yards_gained == pytest.approx(3.5)
    assert fired(last_play(state), K.HOLD_THE_LINE, B)
    wide = simulator((), (K.HOLD_THE_LINE,), scheme="stop_deep_pass_s")
    wide.state = replace(wide.state, down=3, yards_to_go=4.0)
    assert snap(wide, "inside_run_rb", yards=6.0).down == 1  # converted by 2
    early = simulator((), (K.HOLD_THE_LINE,), scheme="stop_deep_pass_s")
    early.state = replace(early.state, down=2, yards_to_go=4.0)
    assert snap(early, "inside_run_rb", yards=4.5).down == 1


def test_defense_spot_perk_overrides_move_the_sticks() -> None:
    sim = simulator((K.MOVE_THE_STICKS,), (K.HOLD_THE_LINE,), scheme="stop_inside_run_dl")
    sim.state = replace(sim.state, down=3, yards_to_go=10.0)
    state = snap(sim, "short_pass_wr", yards=8.5)
    kinds = [a.kind for a in last_play(state).perk_activations]
    assert kinds.index(K.MOVE_THE_STICKS) < kinds.index(K.HOLD_THE_LINE)
    assert state.down == 4 and state.yards_to_go == pytest.approx(0.5)


def test_pylon_reach_scores_a_wr_catch_that_ends_inside_the_five() -> None:
    sim = simulator((K.PYLON_REACH,), scheme="stop_inside_run_dl", offense_field_position=85.0)
    state = snap(sim, "short_pass_wr", yards=12.0)
    assert last_play(state).points_scored == 6 and fired(last_play(state), K.PYLON_REACH, A)
    run = simulator((K.PYLON_REACH,), scheme="stop_deep_pass_s", offense_field_position=85.0)
    assert not last_play(snap(run, "inside_run_rb", yards=12.0)).points_scored  # no WR
    short = simulator((K.PYLON_REACH,), scheme="stop_inside_run_dl", offense_field_position=80.0)
    assert not last_play(snap(short, "short_pass_wr", yards=12.0)).points_scored  # ends at the 8


def test_last_line_stops_a_long_touchdown_at_the_one() -> None:
    sim = simulator((), (K.LAST_LINE,), scheme="stop_deep_pass_s", offense_field_position=80.0)
    state = snap(sim, "inside_run_rb", yards=25.0)
    assert not last_play(state).points_scored
    assert state.offense_field_position == pytest.approx(99.0) and state.down == 1
    assert fired(last_play(state), K.LAST_LINE, B)
    goal = simulator((), (K.LAST_LINE,), scheme="stop_deep_pass_s", offense_field_position=90.0)
    state = snap(goal, "short_pass_wr", yards=12.0)
    assert state.offense_field_position == pytest.approx(99.0) and state.down == 2
    close = simulator((), (K.LAST_LINE,), scheme="stop_deep_pass_s", offense_field_position=96.0)
    assert last_play(snap(close, "short_pass_wr", yards=6.0)).points_scored == 6  # from inside the 5


def test_last_line_has_the_last_word_over_pylon_reach() -> None:
    sim = simulator((K.PYLON_REACH,), (K.LAST_LINE,), scheme="stop_inside_run_dl", offense_field_position=85.0)
    state = snap(sim, "short_pass_wr", yards=12.0)
    kinds = [a.kind for a in last_play(state).perk_activations]
    assert kinds.index(K.PYLON_REACH) < kinds.index(K.LAST_LINE)
    assert not last_play(state).points_scored and state.offense_field_position == pytest.approx(99.0)


# -- resolution perks: clock (step 7) -------------------------------------------------------


def test_hurry_up_captain_caps_late_completions_at_eight_seconds() -> None:
    sim = simulator((K.HURRY_UP_CAPTAIN,), scheme="stop_inside_run_dl", game_clock_seconds=180)
    state = snap(sim, "deep_pass_qb", yards=4.0)
    assert last_play(state).play_result.clock_seconds_used == 8
    assert fired(last_play(state), K.HURRY_UP_CAPTAIN, A)[0].value == 8
    early = simulator((K.HURRY_UP_CAPTAIN,), scheme="stop_inside_run_dl", game_clock_seconds=181)
    assert last_play(snap(early, "deep_pass_qb", yards=4.0)).play_result.clock_seconds_used == DEEP_SECONDS
    play_action = simulator((K.HURRY_UP_CAPTAIN,), scheme="stop_inside_run_dl", game_clock_seconds=100)
    assert last_play(snap(play_action, "deep_pass_ol", yards=4.0)).play_result.clock_seconds_used == 8  # any pass
    run = simulator((K.HURRY_UP_CAPTAIN,), scheme="stop_deep_pass_s", game_clock_seconds=100)
    assert last_play(snap(run, "inside_run_rb", yards=4.0)).play_result.clock_seconds_used == RUN_SECONDS
    # Overtime has no clock: nothing is used and Hurry-Up Captain does not fire.
    overtime = simulator((K.HURRY_UP_CAPTAIN,), scheme="stop_inside_run_dl", game_clock_seconds=100, period=3)
    overtime_snap = last_play(snap(overtime, "deep_pass_qb", yards=4.0))
    assert overtime_snap.play_result.clock_seconds_used == 0
    assert not fired(overtime_snap, K.HURRY_UP_CAPTAIN)


def test_four_minute_drill_and_keep_it_inbounds_add_clock_for_the_leader() -> None:
    offense = simulator((K.FOUR_MINUTE_DRILL,), scheme="stop_deep_pass_s", period=2, team_a_score=7)
    base = RUN_SECONDS
    assert last_play(snap(offense, "inside_run_rb", yards=3.0)).play_result.clock_seconds_used == base + 10
    trailing = simulator((K.FOUR_MINUTE_DRILL,), scheme="stop_deep_pass_s", period=2, team_b_score=7)
    assert last_play(snap(trailing, "inside_run_rb", yards=3.0)).play_result.clock_seconds_used == base
    defense = simulator((), (K.KEEP_IT_INBOUNDS,), scheme="stop_inside_run_dl", period=2, team_b_score=3)
    state = snap(defense, "deep_pass_ol", yards=4.0)
    assert last_play(state).play_result.clock_seconds_used == PA_SECONDS + 6
    assert fired(last_play(state), K.KEEP_IT_INBOUNDS, B)
    first_half = simulator((), (K.KEEP_IT_INBOUNDS,), scheme="stop_inside_run_dl", team_b_score=3)
    assert last_play(snap(first_half, "deep_pass_ol", yards=4.0)).play_result.clock_seconds_used == PA_SECONDS


def test_hurry_up_and_keep_it_inbounds_stack_in_order() -> None:
    sim = simulator((K.HURRY_UP_CAPTAIN,), (K.KEEP_IT_INBOUNDS,), scheme="stop_inside_run_dl",
                    period=2, game_clock_seconds=120, team_b_score=3)
    assert last_play(snap(sim, "deep_pass_ol", yards=4.0)).play_result.clock_seconds_used == 14


# -- kick perks ----------------------------------------------------------------------------


def test_kick_rush_adds_block_chance_to_rival_punts_and_extra_points() -> None:
    sim = simulator((), (K.KICK_RUSH,), scheme="stop_inside_run_dl")
    sim.state = replace(sim.state, down=4, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
    sim.rng = ScriptedRNG(randoms=(0.05, 0.99))
    state = sim.resolve_fourth_down(FootballFourthDownAction.PUNT)
    punt = next(event for event in state.match_events if event.action is FootballFourthDownAction.PUNT)
    assert punt.blocked and fired(punt, K.KICK_RUSH, B)
    plain = simulator(scheme="stop_inside_run_dl")
    plain.state = replace(plain.state, down=4, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
    plain.rng = ScriptedRNG(randoms=(0.05, 0.99))
    assert not plain.resolve_fourth_down(FootballFourthDownAction.PUNT).match_events[-1].blocked

    pat = simulator((), (K.KICK_RUSH,), scheme=None, team_a_score=6, offense_field_position=98.0,
                    yards_to_go=2.0, awaited_action=FootballAwaitedAction.CONVERSION,
                    conversion_team=A, current_drive_defensive_scheme=S.STOP_INSIDE_RUN_DL)
    pat.rng = ScriptedRNG(randoms=(0.05, 0.99, 0.99))
    state = pat.resolve_conversion(FootballConversionAction.EXTRA_POINT)
    event = next(event for event in state.match_events if event.action is FootballConversionAction.EXTRA_POINT)
    assert event.blocked and fired(event, K.KICK_RUSH, B)


def test_range_denial_makes_rival_field_goals_seven_yards_longer() -> None:
    state = match((), (K.RANGE_DENIAL,), down=4, offense_field_position=73.0,
                  awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION,
                  current_drive_defensive_scheme=S.STOP_INSIDE_RUN_DL)
    assert field_goal_success_probability_for_team(state, A, 37.0) == pytest.approx(
        field_goal_success_probability(44.0)
    )
    assert field_goal_success_probability_for_team(state, B, 37.0) == pytest.approx(
        field_goal_success_probability(37.0)
    )
    sim = simulator((), (K.RANGE_DENIAL,), scheme="stop_inside_run_dl", offense_field_position=73.0)
    sim.state = replace(sim.state, down=4, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
    sim.rng = ScriptedRNG(randoms=(0.99, 0.70))  # 70%: good from 37, no good from 44
    kick = sim.resolve_fourth_down(FootballFourthDownAction.FIELD_GOAL)
    event = next(event for event in kick.match_events if event.action is FootballFourthDownAction.FIELD_GOAL)
    assert event.field_goal_distance == pytest.approx(37.0) and not event.points_scored
    assert fired(event, K.RANGE_DENIAL, B)[0].value == 7.0


# -- card perks (step 8) ------------------------------------------------------------------


def _hand(state, side, offensive=True):
    return getattr(state, f"{side.value}_{'offense' if offensive else 'defense'}_deck").hand


def _ids(cards):
    return [card.card_id for card in cards]


def _hot_hand_td(sim, play: str):
    """Put team A on the 5 and score with ``play``; then kick the extra point."""
    sim.state = replace(
        sim.state, possession=A, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
        offense_field_position=95.0, down=1, yards_to_go=5.0,
        current_drive_defensive_scheme=S.STOP_INSIDE_RUN_DL,
    )
    state = snap(sim, play, yards=6.0)
    assert state.awaited_action is FootballAwaitedAction.CONVERSION
    return state


def test_hot_hand_gives_the_qb_two_power_per_touchdown_he_was_in_on() -> None:
    from src.ui.football_match_perks import hot_hand_bonus

    sim = simulator((K.HOT_HAND,), scheme="stop_inside_run_dl")
    assert hot_hand_bonus(sim.state, A) == 0.0 and hot_hand_bonus(sim.state, B) is None
    assert not _inputs(sim, "deep_pass_qb").activations
    _hot_hand_td(sim, "deep_pass_qb")  # the QB led it: counts
    assert hot_hand_bonus(sim.state, A) == 2.0
    _hot_hand_td(sim, "deep_pass_ol")  # the O-line led it
    _hot_hand_td(sim, "inside_run_rb")
    assert hot_hand_bonus(sim.state, A) == 2.0
    for _ in range(4):  # no cap
        _hot_hand_td(sim, "outside_run_qb")
    assert hot_hand_bonus(sim.state, A) == 10.0
    inputs = _inputs(sim, "short_pass_wr")
    assert not inputs.activations  # the WR leads it
    inputs = _inputs(sim, "deep_pass_qb")
    assert inputs.power_delta("offense", QB) == 10.0
    assert [(a.kind, a.team, a.value) for a in inputs.activations] == [(K.HOT_HAND, A, 10.0)]


def test_hot_hand_estimate_matches_resolution_and_resets_each_game() -> None:
    sim = simulator((K.HOT_HAND,), scheme="stop_inside_run_dl")
    _hot_hand_td(sim, "deep_pass_qb")
    sim.state = replace(
        sim.state, possession=A, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
        offense_field_position=30.0, down=1, yards_to_go=10.0,
        current_drive_defensive_scheme=S.STOP_INSIDE_RUN_DL,
    )
    blind = calculate_blind_play_estimate(sim.state, P.DEEP_PASS_QB)
    real = calculate_match_play_estimate(sim.state, P.DEEP_PASS_QB)
    # The blind estimate's component against the real call matches resolution.
    assert any(estimate.matchup.offense == pytest.approx(real.matchup.offense)
               for _, estimate in blind.components)
    assert (K.HOT_HAND, A, 2.0) in [(a.kind, a.team, a.value) for a in real.player_perks]
    assert (K.HOT_HAND, A, 2.0) in [(a.kind, a.team, a.value) for a in blind.player_perks]
    state = snap(sim, "deep_pass_qb", yards=3.0)
    assert fired(last_play(state), K.HOT_HAND, A)[0].value == 2.0
    # A new game starts with no touchdowns: nothing carries over.
    fresh = simulator((K.HOT_HAND,), scheme="stop_inside_run_dl")
    assert not _inputs(fresh, "deep_pass_qb").activations
    # The rival's touchdowns never count for this QB.
    rival = simulator((), (K.HOT_HAND,), offense=B, scheme="stop_inside_run_dl",
                      offense_field_position=95.0, down=1, yards_to_go=5.0)
    snap(rival, "deep_pass_qb", yards=6.0)
    from src.ui.football_match_perks import hot_hand_bonus

    assert hot_hand_bonus(rival.state, B) == 2.0 and hot_hand_bonus(rival.state, A) is None


def test_option_ledger_draws_two_on_the_fourth_family_of_a_drive_once_per_game() -> None:
    sim = simulator((K.OPTION_LEDGER,), scheme="stop_deep_pass_s", offense_field_position=10.0)
    for play in ("inside_run_rb", "deep_pass_ol", "short_pass_wr"):
        assert not fired(last_play(snap(sim, play, yards=11.0)), K.OPTION_LEDGER)
    before = len(_hand(sim.state, A))
    state = snap(sim, "inside_run_rb", yards=11.0)  # a repeat family
    assert not fired(last_play(state), K.OPTION_LEDGER)
    state = snap(sim, "outside_run_wr", yards=11.0)
    assert fired(last_play(state), K.OPTION_LEDGER, A)[0].value == 2
    assert len(_hand(state, A)) == before + 2
    assert not fired(last_play(snap(sim, "outside_run_qb", yards=11.0)), K.OPTION_LEDGER)


def test_outlet_repeat_keeps_a_short_pass_that_moves_the_chains() -> None:
    sim = simulator((K.OUTLET_REPEAT,), scheme="stop_inside_run_dl")
    card = next(card for card in _hand(sim.state, A) if card.card_id == "short_pass_wr")
    state = snap(sim, "short_pass_wr", yards=11.0)
    assert card in _hand(state, A) and card not in state.team_a_offense_deck.discard_pile
    assert fired(last_play(state), K.OUTLET_REPEAT, A)
    state = snap(sim, "short_pass_wr", yards=11.0)
    assert card in state.team_a_offense_deck.discard_pile  # once per drive
    short = simulator((K.OUTLET_REPEAT,), scheme="stop_inside_run_dl")
    assert not fired(last_play(snap(short, "short_pass_wr", yards=4.0)), K.OUTLET_REPEAT)


def test_release_read_churns_a_random_rival_scheme_after_a_long_screen() -> None:
    sim = simulator((K.RELEASE_READ,), scheme="stop_deep_pass_s")
    rival = _hand(sim.state, B, offensive=False)
    state = snap(sim, "deep_pass_ol", yards=9.0, choices=(1,))
    assert fired(last_play(state), K.RELEASE_READ, A)
    assert rival[1] in state.team_b_defense_deck.discard_pile
    assert len(_hand(state, B, offensive=False)) == len(rival)
    assert state.current_drive_defensive_scheme is S.STOP_DEEP_PASS_S
    short = simulator((K.RELEASE_READ,), scheme="stop_deep_pass_s")
    assert not fired(last_play(snap(short, "deep_pass_ol", yards=7.0)), K.RELEASE_READ)


def test_tempo_read_draws_after_a_medium_first_down() -> None:
    sim = simulator((K.TEMPO_READ,), scheme="stop_inside_run_dl")
    before = len(_hand(sim.state, A))
    state = snap(sim, "outside_run_wr", yards=11.0)
    assert fired(last_play(state), K.TEMPO_READ, A) and len(_hand(state, A)) == before + 1
    assert not fired(last_play(snap(sim, "outside_run_wr", yards=11.0)), K.TEMPO_READ)


def test_collapse_churns_a_rival_play_after_a_third_down_stop() -> None:
    sim = simulator((), (K.COLLAPSE,), scheme="stop_deep_pass_s")
    sim.state = replace(sim.state, down=3, yards_to_go=8.0)
    state = snap(sim, "inside_run_rb", yards=2.0, choices=(0,))
    assert fired(last_play(state), K.COLLAPSE, B) and state.down == 4
    converted = simulator((), (K.COLLAPSE,), scheme="stop_deep_pass_s")
    converted.state = replace(converted.state, down=3, yards_to_go=1.0)
    assert not fired(last_play(snap(converted, "inside_run_rb", yards=2.0)), K.COLLAPSE)


def test_bracket_discards_a_rival_play_without_replacement_once_per_game() -> None:
    sim = simulator((), (K.BRACKET,), scheme="stop_outside_run_cb")
    before = len(_hand(sim.state, A))
    state = snap(sim, "short_pass_wr", randoms=("incomplete",))
    # The played card cycled with a replacement; Bracket's discard was not replaced.
    assert fired(last_play(state), K.BRACKET, B) and len(_hand(state, A)) == before - 1
    state = snap(sim, "short_pass_wr", randoms=("incomplete",))
    assert not fired(last_play(state), K.BRACKET)
    no_corners = simulator((), (K.BRACKET,), scheme="stop_inside_run_dl")
    assert not fired(last_play(snap(no_corners, "short_pass_wr", randoms=("incomplete",))), K.BRACKET)


def test_fit_and_shed_draws_a_scheme_after_a_short_rival_gain() -> None:
    sim = simulator((), (K.FIT_AND_SHED,), scheme="stop_inside_run_lb")
    before = len(_hand(sim.state, B, offensive=False))
    state = snap(sim, "inside_run_rb", yards=2.0)
    assert fired(last_play(state), K.FIT_AND_SHED, B)
    assert len(_hand(state, B, offensive=False)) == before + 1
    assert not fired(last_play(snap(sim, "inside_run_rb", yards=1.0)), K.FIT_AND_SHED)
    long = simulator((), (K.FIT_AND_SHED,), scheme="stop_inside_run_lb")
    assert not fired(last_play(snap(long, "inside_run_rb", yards=2.5)), K.FIT_AND_SHED)
    no_lbs = simulator((), (K.FIT_AND_SHED,), scheme="stop_deep_pass_s")
    assert not fired(last_play(snap(no_lbs, "deep_pass_qb", randoms=("incomplete",))), K.FIT_AND_SHED)


def test_sudden_change_feeds_the_defense_a_play_card_on_each_takeaway() -> None:
    sim = simulator((), (K.SUDDEN_CHANGE,), scheme="stop_inside_run_dl")
    before = len(_hand(sim.state, B))
    state = snap(sim, "deep_pass_qb", randoms=("turnover",))  # interception
    assert fired(last_play(state), K.SUDDEN_CHANGE, B)
    assert len(_hand(state, B)) == before + 1  # the offense-hand card survives the trim
    downs = simulator((), (K.SUDDEN_CHANGE,), scheme="stop_deep_pass_s")
    downs.state = replace(downs.state, down=4, yards_to_go=5.0)
    assert fired(last_play(snap(downs, "inside_run_rb", yards=1.0)), K.SUDDEN_CHANGE, B)


# -- drive-start field position ------------------------------------------------------------


def test_breathing_room_moves_a_backed_up_drive_five_yards() -> None:
    sim = simulator((K.BREATHING_ROOM,), scheme=None, offense_field_position=18.0)
    state = sim.select_defensive_scheme(S.STOP_INSIDE_RUN_DL)
    assert state.offense_field_position == pytest.approx(23.0) and state.yards_to_go == 10.0
    assert fired(state.match_events[-1], K.BREATHING_ROOM, A)[0].value == 5.0
    roomy = simulator((K.BREATHING_ROOM,), scheme=None, offense_field_position=21.0)
    assert roomy.select_defensive_scheme(S.STOP_INSIDE_RUN_DL).offense_field_position == pytest.approx(21.0)
    overtime = simulator((K.BREATHING_ROOM,), scheme=None, offense_field_position=18.0, period=3,
                         game_clock_seconds=300)
    assert overtime.select_defensive_scheme(S.STOP_INSIDE_RUN_DL).offense_field_position == pytest.approx(18.0)


def test_short_field_follows_a_rival_punt_or_turnover_on_downs() -> None:
    sim = simulator((), (K.SHORT_FIELD,), scheme="stop_inside_run_dl")
    sim.state = replace(sim.state, down=4, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
    sim.rng = ScriptedRNG(randoms=(0.99, 0.99))  # no block, no return
    after_punt = sim.resolve_fourth_down(FootballFourthDownAction.PUNT)
    start = after_punt.offense_field_position
    state = sim.select_defensive_scheme(S.STOP_INSIDE_RUN_DL)
    assert state.possession is B and state.offense_field_position == pytest.approx(start + 5.0)
    assert fired(state.match_events[-1], K.SHORT_FIELD, B)
    downs = simulator((), (K.SHORT_FIELD,), scheme="stop_deep_pass_s")
    downs.state = replace(downs.state, down=4, yards_to_go=5.0)
    snap(downs, "inside_run_rb", yards=1.0)
    start = downs.state.offense_field_position
    assert downs.select_defensive_scheme(S.STOP_INSIDE_RUN_DL).offense_field_position == pytest.approx(start + 5.0)
    turnover = simulator((), (K.SHORT_FIELD,), scheme="stop_inside_run_dl")
    snap(turnover, "deep_pass_qb", randoms=("turnover",))
    start = turnover.state.offense_field_position
    assert turnover.select_defensive_scheme(S.STOP_INSIDE_RUN_DL).offense_field_position == pytest.approx(start)


# -- end-of-drive hand reset ---------------------------------------------------------------


def test_drive_end_trims_oversized_hands_at_random_into_the_discard() -> None:
    sim = simulator(scheme="stop_inside_run_dl")
    offense_before = _hand(sim.state, A)
    defense_before = _hand(sim.state, B, offensive=False)
    assert len(offense_before) == 6 and len(defense_before) == 6
    state = snap(sim, "deep_pass_qb", randoms=("turnover",))  # interception ends Team A's drive
    offense, defense = state.team_a_offense_deck, state.team_b_defense_deck
    assert len(offense.hand) == 3 and len(defense.hand) == 2
    # Six cards (the played one was replaced) trimmed to three: three go to the discard.
    trimmed = offense.discard_pile[1:]
    assert offense.discard_pile[0].card_id == "deep_pass_qb" and len(trimmed) == 3
    # Untouched hands (Team A defense, Team B offense) keep their size.
    assert len(state.team_a_defense_deck.hand) == 6 and len(state.team_b_offense_deck.hand) == 6
    again = simulator(scheme="stop_inside_run_dl")
    assert snap(again, "deep_pass_qb", randoms=("turnover",)).team_a_offense_deck == offense  # seeded


def test_drive_end_never_tops_up_a_short_hand() -> None:
    from tests.perk_helpers import deck

    tiny = deck("a:o", ("inside_run_rb", "deep_pass_qb", "short_pass_wr"), 1)
    sim = simulator(scheme="stop_inside_run_dl", a_decks={"offense": tiny, "defense": deck("a:d", ("stop_inside_run_dl",), 1)})
    state = snap(sim, "inside_run_rb", randoms=("turnover",))  # fumble
    # The played card replaced itself; the short hand is trimmed only, never refilled.
    assert len(state.team_a_offense_deck.hand) == 1 and len(state.team_a_offense_deck.draw_pile) == 1


def test_conversion_ends_the_scoring_drive_and_normalizes_both_hands() -> None:
    sim = simulator(scheme="stop_inside_run_dl", offense_field_position=90.0)
    state = snap(sim, "short_pass_wr", yards=12.0)
    assert state.awaited_action is FootballAwaitedAction.CONVERSION
    assert len(_hand(state, A)) == 6  # the try still belongs to the drive
    sim.rng = ScriptedRNG()
    state = sim.resolve_conversion(FootballConversionAction.EXTRA_POINT)
    assert len(_hand(state, A)) == 3 and len(_hand(state, B, offensive=False)) == 2


def test_draw_bonus_cards_and_kept_cards_only_last_for_the_drive() -> None:
    from src.engine.football_enums import FootballBonusCardAction
    from src.engine.football import FootballCardCopy

    sim = simulator((K.OUTLET_REPEAT,), scheme="stop_inside_run_dl")
    draw = FootballCardCopy("bonus:draw", FootballBonusCardAction.OFFENSIVE_DRAW.value)
    deck = sim.state.team_a_offense_deck
    sim.state = replace(sim.state, team_a_offense_deck=replace(
        deck, owned=deck.owned + (draw,), hand=deck.hand + (draw,)))
    sim.rng = ScriptedRNG()
    state = sim.resolve_bonus_card(draw.copy_id)
    assert len(_hand(state, A)) == 8  # replaced itself plus one extra
    state = snap(sim, "short_pass_wr", yards=11.0)  # kept by Outlet Repeat
    assert len(_hand(state, A)) == 8
    state = snap(sim, "deep_pass_qb", randoms=("turnover",))  # the drive ends
    assert len(_hand(state, A)) == 3


# -- halftime: the drive ends and the second half opens with a kickoff -----------------------


def test_halftime_ends_the_drive_redeals_and_refreshes_half_limits() -> None:
    sim = simulator((K.MOVE_THE_STICKS,), (K.HOLD_THE_LINE,), scheme="stop_inside_run_dl", game_clock_seconds=40)
    state = snap(sim, "short_pass_wr", yards=8.0)  # Move the Sticks, once this half
    assert fired(last_play(state), K.MOVE_THE_STICKS)
    state = snap(sim, "short_pass_wr", yards=3.0)  # the clock runs out
    kickoff = state.match_events[-1]
    assert state.period == 2 and kickoff.action.value == "kickoff"
    # Team A had the opening possession, so it kicks; Team B receives.
    assert kickoff.possession is B and state.possession is B
    assert state.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME
    assert state.current_drive_defensive_scheme is None
    assert len(_hand(state, A)) == 3 and len(_hand(state, B, offensive=False)) == 2
    assert not perk_history(state).used(K.MOVE_THE_STICKS, A, "half")
    assert perk_history(state).used(K.MOVE_THE_STICKS, A, "game")


def test_the_team_that_did_not_receive_the_opening_kickoff_gets_the_second_half_ball() -> None:
    sim = simulator(scheme="stop_inside_run_dl", offense=B, game_clock_seconds=20, opening_possession=B)
    snap(sim, "inside_run_rb", yards=1.0)
    assert sim.state.period == 2 and sim.state.possession is A


def test_a_conversion_pending_at_the_end_of_the_half_still_resolves_first() -> None:
    sim = simulator(scheme="stop_inside_run_dl", offense_field_position=95.0, game_clock_seconds=10)
    state = snap(sim, "short_pass_wr", yards=12.0)
    assert state.period == 1 and state.awaited_action is FootballAwaitedAction.CONVERSION
    sim.rng = ScriptedRNG()
    state = sim.resolve_conversion(FootballConversionAction.EXTRA_POINT)
    actions = [event.action.value for event in state.match_events[-2:]]
    assert actions == ["extra_point", "kickoff"]
    # Only the halftime kickoff: Team A (the opening receiver) kicks to Team B.
    assert sum(event.action.value == "kickoff" for event in state.match_events) == 1
    assert state.period == 2 and state.possession is B


# -- Read Keys (L4) -------------------------------------------------------


def _ai(side, difficulty):
    from src.engine.football_ai import FootballAI
    from src.engine.football_ai_settings import FootballAIDifficulty

    return FootballAI(side, FootballAIDifficulty(difficulty), 5)


def test_read_keys_reveals_the_rival_hand_only_to_its_owner() -> None:
    state = match((), (K.READ_KEYS,))
    owner, other = _ai(B, "standard"), _ai(A, "standard")
    assert owner.revealed_rival_plays(state) == tuple(P(card.card_id) for card in state.team_a_offense_deck.hand)
    assert other.revealed_rival_plays(state) is None
    sim = simulator((), (K.READ_KEYS,), scheme="stop_inside_run_dl")
    assert fired(sim.state.match_events[-1], K.READ_KEYS, B)


@pytest.mark.parametrize("difficulty", ("standard", "hard"))
def test_standard_and_hard_read_keys_pick_a_scheme_that_counters_the_revealed_hand(difficulty) -> None:
    from tests.perk_helpers import deck

    state = match((), (K.READ_KEYS,), a_decks={
        "offense": deck("a:o", ("deep_pass_qb", "deep_pass_qb", "deep_pass_qb"), 3),
        "defense": deck("a:d", ("stop_inside_run_dl", "stop_deep_pass_s"), 2),
    }, b_decks={
        "offense": deck("b:o", ("inside_run_rb",), 1),
        "defense": deck("b:d", ("stop_inside_run_dl", "stop_deep_pass_s", "stop_short_pass_lb"), 3),
    })
    assert _ai(B, difficulty).choose_action(state) is S.STOP_DEEP_PASS_S


def test_easy_ignores_read_keys() -> None:
    from tests.perk_helpers import deck

    choices = set()
    for seed in range(12):
        from src.engine.football_ai import FootballAI
        from src.engine.football_ai_settings import FootballAIDifficulty

        ai = FootballAI(B, FootballAIDifficulty.EASY, seed)
        state = match((), (K.READ_KEYS,), a_decks={
            "offense": deck("a:o", ("deep_pass_qb",) * 3, 3), "defense": deck("a:d", ("stop_inside_run_dl",), 1),
        }, b_decks={
            "offense": deck("b:o", ("inside_run_rb",), 1),
            "defense": deck("b:d", ("stop_inside_run_dl", "stop_deep_pass_s", "stop_short_pass_lb"), 3),
        })
        choices.add(ai.choose_action(state))
    assert len(choices) > 1


# -- AI: drafting -----------------------------------------------------------------------------


def test_ai_drafting_is_seeded_varied_and_rarely_basic() -> None:
    """Perks are paused, so no specialist fits a coach better than another; Basics stay
    the least likely pick."""
    from src.engine import football_ai_draft as ai_draft
    from src.engine.football_ai import FootballAI
    from src.engine.football_ai_draft import draft_weight
    from src.engine.football_ai_settings import FootballAIDifficulty
    from src.engine.football_player_catalog import PLAYER_TYPES, PLAYER_TYPES_BY_ID

    for player_type in PLAYER_TYPES:
        assert draft_weight(player_type) == (
            ai_draft.DRAFT_BASE_WEIGHT if player_type.specialist else ai_draft.DRAFT_BASIC_WEIGHT)
    assert ai_draft.DRAFT_BASIC_WEIGHT < ai_draft.DRAFT_BASE_WEIGHT

    for difficulty in FootballAIDifficulty:
        rosters = [FootballAI(B, difficulty, seed).generate_opponent_roster() for seed in range(40)]
        again = [FootballAI(B, difficulty, seed).generate_opponent_roster() for seed in range(40)]
        assert rosters == again  # seeded
        types = {tuple(p.player_type_id for p in roster.players.values()) for roster in rosters}
        assert len(types) > 30  # still varied
        players = [player for roster in rosters for player in roster.players.values()]
        basics = sum(not PLAYER_TYPES_BY_ID[player.player_type_id].specialist for player in players)
        # Basic is 1 of 7 types; at weight 0.6 against 1 it is drafted well under 1 in 7.
        assert basics / len(players) < 1 / 7


# -- both teams: deck-side card perks work for whichever team owns them ----------------------


def _flip(side):
    return B if side is A else A


@pytest.mark.parametrize("offense", (A, B))
@pytest.mark.parametrize(("kind", "owner_is_offense", "play", "scheme", "yards", "randoms", "check"), (
    (K.TEMPO_READ, True, "outside_run_wr", "stop_inside_run_dl", 11.0, (), lambda before, after, o: len(after(o, True)) == len(before(o, True)) + 1),
    (K.OUTLET_REPEAT, True, "short_pass_wr", "stop_inside_run_dl", 11.0, (), lambda before, after, o: len(after(o, True)) == len(before(o, True))),
    (K.FIT_AND_SHED, False, "inside_run_rb", "stop_inside_run_lb", 1.0, (), lambda before, after, o: len(after(_flip(o), False)) == len(before(_flip(o), False)) + 1),
    (K.BRACKET, False, "short_pass_wr", "stop_outside_run_cb", None, ("incomplete",), lambda before, after, o: len(after(o, True)) == len(before(o, True)) - 1),
    (K.RELEASE_READ, True, "deep_pass_ol", "stop_deep_pass_s", 9.0, (), lambda before, after, o: len(after(_flip(o), False)) == len(before(_flip(o), False))),
    (K.SUDDEN_CHANGE, False, "deep_pass_qb", "stop_inside_run_dl", None, ("turnover",), lambda before, after, o: len(after(_flip(o), True)) == len(before(_flip(o), True)) + 1),
))
def test_card_perks_work_for_either_team(offense, kind, owner_is_offense, play, scheme, yards, randoms, check) -> None:
    owner = offense if owner_is_offense else _flip(offense)
    sim = simulator((kind,) if owner is A else (), (kind,) if owner is B else (), offense=offense, scheme=scheme)
    before_state = sim.state

    def hand_of(state):
        return lambda side, offensive: _hand(state, side, offensive)

    state = snap(sim, play, yards=yards, randoms=randoms)
    assert fired(last_play(state), kind, owner)
    assert check(hand_of(before_state), hand_of(state), offense)


# -- plan step 22B: the perks that once named a partner are always on ------------------
# (19 then; plan step 22C replaced Shot Setup, Keep Read, Hold the Front, and Force & Fold;
# 22G replaced Mesh Read.)

# The first seed whose all-Basic game fires the perk (seeds_first style; each game is cheap).
FORMER_PARTNER_PERK_SEEDS = {
    K.CHECKDOWN: 0, K.ORBIT_BREAKAWAY: 4,
    K.OUTLET_REPEAT: 0, K.DOWNHILL: 0, K.FALL_FORWARD: 1, K.CONTESTED_CATCH: 0,
    K.MOVE_THE_STICKS: 1, K.RELEASE_READ: 0, K.PASS_PRO: 4, K.TEMPO_READ: 0,
    K.FOUR_MINUTE_DRILL: 2, K.SCREEN_WALL: 0, K.DEEP_LOCK: 0, K.SAFETY_BLITZ: 3,
}
# Their values after step 22B (the measured fire rates did not change; see FUTURE_WORK.md).
FORMER_PARTNER_PERK_VALUES = {
    K.CHECKDOWN: {"yards": 2}, K.ORBIT_BREAKAWAY: {"chance": 0.25, "yards": 8},
    K.OUTLET_REPEAT: {}, K.DOWNHILL: {"yards": 1, "run_yards": 2}, K.FALL_FORWARD: {"yards": 1},
    K.CONTESTED_CATCH: {}, K.MOVE_THE_STICKS: {"yards": 2}, K.RELEASE_READ: {"yards": 8},
    K.PASS_PRO: {}, K.TEMPO_READ: {"cards": 1}, K.FOUR_MINUTE_DRILL: {"seconds": 10},
    K.SCREEN_WALL: {"power": 8}, K.DEEP_LOCK: {"cap": 8}, K.SAFETY_BLITZ: {"incompletion": 0.10, "yards": 2},
}
_PERK_CALLS = {K.DEEP_LOCK: "stop_deep_pass_cb", K.SAFETY_BLITZ: "stop_outside_run_dl"}
_OLD_PARTNER = {  # the position each perk's owner used to partner with
    K.CHECKDOWN: "QB",
    K.ORBIT_BREAKAWAY: "WR", K.OUTLET_REPEAT: "WR", K.DOWNHILL: "O_LINE", K.FALL_FORWARD: "O_LINE",
    K.CONTESTED_CATCH: "QB", K.MOVE_THE_STICKS: "RB", K.RELEASE_READ: "O_LINE", K.PASS_PRO: "QB",
    K.TEMPO_READ: "QB", K.FOUR_MINUTE_DRILL: "RB", K.SCREEN_WALL: "WR",
    K.DEEP_LOCK: "SAFETIES", K.SAFETY_BLITZ: "D_LINE",
}


def test_former_partner_perks_keep_their_values_and_limits() -> None:
    from src.engine.football_player_catalog import player_perk

    assert set(FORMER_PARTNER_PERK_VALUES) == set(FORMER_PARTNER_PERK_SEEDS) == set(_OLD_PARTNER)
    assert len(FORMER_PARTNER_PERK_VALUES) == 14
    for kind, values in FORMER_PARTNER_PERK_VALUES.items():
        assert dict(player_perk(kind).values) == pytest.approx(values), kind


@pytest.mark.parametrize("kind", tuple(FORMER_PARTNER_PERK_SEEDS), ids=lambda kind: kind.value)
def test_former_partner_perk_fires_with_its_old_partner_a_basic(kind) -> None:
    """A whole AI-vs-AI game where the owner's teammates are all Basic players (so its
    old partner is not there): the perk still fires for its owner."""
    import sys
    from pathlib import Path

    from src.engine.football_ai import FootballAI
    from src.engine.football_ai_settings import FootballAIDifficulty
    from src.engine.football_decks import starting_defensive_deck, starting_offensive_deck
    from src.engine.football_player_catalog import player_type_for_id
    from tests.perk_helpers import deck, roster

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from measure_football_balance import _new_match, _play_out

    seed = FORMER_PARTNER_PERK_SEEDS[kind]
    home = roster("Home", kind)
    partner = home.players[FootballPosition[_OLD_PARTNER[kind]]]
    assert not player_type_for_id(partner.player_type_id).specialist  # the old partner is absent
    state = _new_match(
        home, roster("Away"), seed,
        a_decks=(starting_offensive_deck("a"), starting_defensive_deck("a")),
        b_decks=(starting_offensive_deck("b"), starting_defensive_deck("b")),
    )
    call = _PERK_CALLS.get(kind)
    if call is not None:  # a starting deck has no call its owner can use it on
        calls = deck("a:d", (call,) * 6, 2)
        state = replace(state, team_a_defense_deck=calls)
    ais = (FootballAI(A, FootballAIDifficulty.STANDARD, seed),
           FootballAI(B, FootballAIDifficulty.STANDARD, seed + 100))
    final = _play_out(state, ais)
    assert any(
        activation.kind is kind and activation.team is A and not activation.applied
        for event in final.match_events for activation in event.perk_activations
    )


# -- plan step 22C: the seven power perks ------------------------------------------------

from src.engine.football_perk_context import estimate_perk_inputs  # noqa: E402

# Player perks are paused in the game until step 25; their code is kept working here.
pytestmark = pytest.mark.usefixtures("player_perks_on")

QB, RB, WR, OL = FootballPosition.QB, FootballPosition.RB, FootballPosition.WR, FootballPosition.O_LINE
DL, LB, CB, SAF = (
    FootballPosition.D_LINE, FootballPosition.LINEBACKERS, FootballPosition.CORNERBACKS,
    FootballPosition.SAFETIES,
)


def _inputs(sim, play: str, *, conversion: bool = False):
    state = sim.state
    return estimate_perk_inputs(
        state, state.possession, P(play), state.current_drive_defensive_scheme,
        is_conversion=conversion,
    )


def _power(sim, play: str, side: str, position: FootballPosition) -> float:
    return _inputs(sim, play).power_delta(side, position)


@pytest.mark.parametrize(("period", "clock", "fires"), (
    (1, 121, False), (1, 120, True), (1, 30, True), (2, 121, False), (2, 120, True),
    (2, 5, True), (3, 100, False), (4, 60, False),
))
@pytest.mark.parametrize("offense", (A, B))
def test_closer_powers_the_qb_in_the_last_two_minutes_of_each_half(period, clock, fires, offense) -> None:
    owner = (K.CLOSER,)
    sim = simulator(owner if offense is A else (), owner if offense is B else (), offense=offense,
                    scheme="stop_inside_run_dl", period=period, game_clock_seconds=clock)
    assert _power(sim, "deep_pass_qb", "offense", QB) == (5.0 if fires else 0.0)
    assert _power(sim, "outside_run_qb", "offense", QB) == (5.0 if fires else 0.0)
    assert not _inputs(sim, "inside_run_rb").activations  # the QB is not in an Inside Run
    assert not _inputs(sim, "deep_pass_qb", conversion=True).activations  # never on a 2-pt try
    if fires:
        estimate, plain = _estimate(sim, "deep_pass_qb"), _no_perk_estimate(sim, "deep_pass_qb")
        assert estimate.matchup.offense > plain.matchup.offense
        assert [a.kind for a in estimate.player_perks] == [K.CLOSER]
        state = snap(sim, "deep_pass_qb", yards=6.0)
        assert fired(last_play(state), K.CLOSER, offense)[0].value == 5.0


def test_closer_switches_on_at_the_two_minute_warning() -> None:
    sim = simulator((K.CLOSER,), scheme="stop_inside_run_dl", period=2, game_clock_seconds=130)
    assert not _inputs(sim, "deep_pass_qb").activations
    snap(sim, "inside_run_rb", yards=3.0)  # the clock stops at 2:00
    assert sim.state.game_clock_seconds == 120 and sim.state.period == 2
    assert _power(sim, "deep_pass_qb", "offense", QB) == 5.0


@pytest.mark.parametrize(("period", "amount"), ((1, -3.0), (2, 5.0), (3, 5.0), (5, 5.0)))
@pytest.mark.parametrize("offense", (A, B))
def test_wakes_up_late_is_minus_three_in_the_first_half_then_plus_five(period, amount, offense) -> None:
    owner = (K.WAKES_UP_LATE,)
    sim = simulator(owner if offense is A else (), owner if offense is B else (), offense=offense,
                    scheme="stop_inside_run_dl", period=period, game_clock_seconds=240 if period >= 3 else 600)
    assert _power(sim, "outside_run_qb", "offense", QB) == amount
    assert [a.value for a in _inputs(sim, "deep_pass_qb").activations] == [amount]
    assert not _inputs(sim, "short_pass_wr").activations and not _inputs(sim, "inside_run_rb").activations
    assert not _inputs(sim, "deep_pass_qb", conversion=True).activations
    estimate, plain = _estimate(sim, "deep_pass_qb"), _no_perk_estimate(sim, "deep_pass_qb")
    assert (estimate.matchup.offense > plain.matchup.offense) is (amount > 0)


def test_wakes_up_late_turns_on_with_the_second_half_kickoff() -> None:
    sim = simulator((K.WAKES_UP_LATE,), scheme="stop_inside_run_dl", game_clock_seconds=20, opening_possession=B)
    assert _power(sim, "deep_pass_qb", "offense", QB) == -3.0
    snap(sim, "inside_run_rb", yards=1.0)  # the half ends; Team A receives the kickoff
    assert sim.state.period == 2 and sim.state.possession is A
    ensure_in_hand(sim, B, "stop_inside_run_dl", offensive=False)
    sim.select_defensive_scheme(S.STOP_INSIDE_RUN_DL)
    assert _power(sim, "deep_pass_qb", "offense", QB) == 5.0


def _momentum(sim) -> float:
    return _power(sim, "outside_run_rb", "offense", RB)


@pytest.mark.parametrize("offense", (A, B))
def test_momentum_grows_with_each_rb_first_down_up_to_five(offense) -> None:
    owner = (K.MOMENTUM,)
    sim = simulator(owner if offense is A else (), owner if offense is B else (), offense=offense,
                    scheme="stop_deep_pass_s", offense_field_position=10.0)
    assert _momentum(sim) == 0.0 and not _inputs(sim, "outside_run_rb").activations
    snap(sim, "deep_pass_qb", yards=12.0)  # a first down without the RB: no growth
    assert _momentum(sim) == 0.0
    snap(sim, "inside_run_rb", yards=4.0)  # an RB play short of the line: no growth
    assert _momentum(sim) == 0.0
    for expected, play in ((1.0, "short_pass_rb"), (2.0, "outside_run_rb"), (3.0, "inside_run_rb"),
                           (4.0, "short_pass_rb"), (5.0, "outside_run_rb"), (5.0, "inside_run_rb")):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=30.0)
        snap(sim, play, yards=11.0)
        assert _momentum(sim) == expected  # the cap holds at +5
    activation = _inputs(sim, "short_pass_rb").activations[0]
    assert activation.kind is K.MOMENTUM and activation.team is offense and activation.value == 5.0
    assert not _inputs(sim, "deep_pass_qb").activations  # only on plays the RB leads
    assert _power(sim, "short_pass_rb", "offense", RB) == 5.0
    assert not _inputs(sim, "outside_run_rb", conversion=True).activations


def test_momentum_counts_a_touchdown_but_not_a_two_point_try_or_a_challenged_play() -> None:
    from src.engine.football import FootballCardCopy
    from src.engine.football_enums import FootballBonusCardAction

    sim = simulator((K.MOMENTUM,), scheme="stop_deep_pass_s", offense_field_position=95.0, down=1,
                    yards_to_go=5.0)
    state = snap(sim, "inside_run_rb", yards=6.0)  # a touchdown run
    assert state.awaited_action is FootballAwaitedAction.CONVERSION
    assert perk_history(state).first_downs(A, RB) == 1
    ensure_in_hand(sim, A, "outside_run_rb")
    sim.rng = ScriptedRNG()
    sim.resolve_conversion(FootballConversionAction.TWO_POINT, P.OUTSIDE_RUN_RB)  # 2 points
    from src.ui.football_match_perks import momentum_bonus

    assert momentum_bonus(sim.state, A) == 1.0  # the try does not count
    # A challenged first down is taken back, so it never counts.
    again = simulator((K.MOMENTUM,), scheme="stop_deep_pass_s")
    challenge = FootballCardCopy("bonus:challenge", FootballBonusCardAction.CHALLENGE.value)
    deck_state = again.state.team_a_offense_deck
    again.state = replace(again.state, team_a_offense_deck=replace(
        deck_state, owned=deck_state.owned + (challenge,), hand=deck_state.hand + (challenge,)))
    snap(again, "short_pass_rb", yards=12.0)
    assert momentum_bonus(again.state, A) == 1.0
    again.resolve_bonus_card(challenge.copy_id)  # the Challenge reverses that snap
    assert momentum_bonus(again.state, A) == 0.0
    assert momentum_bonus(again.state, B) is None


@pytest.mark.parametrize("offense", (A, B))
def test_decoy_fires_on_wr_plays_but_has_no_one_to_help(offense) -> None:
    """Decoy powers the other player on a WR play. Cards have one lead now, so it adds
    nothing until step 25 replaces it."""
    owner = (K.DECOY,)
    sim = simulator(owner if offense is A else (), owner if offense is B else (), offense=offense,
                    scheme="stop_inside_run_dl")
    inputs = _inputs(sim, "short_pass_wr")
    assert not inputs.power and [(a.kind, a.team) for a in inputs.activations] == [(K.DECOY, offense)]
    for play in ("outside_run_qb", "short_pass_rb", "inside_run_ol"):
        assert not _inputs(sim, play).activations
    assert not _inputs(sim, "deep_pass_wr", conversion=True).activations


def _bars(monkeypatch, side, position, bars) -> None:
    """Pin one player's energy for the perk checks (everyone else fresh)."""
    import src.engine.football_fatigue as fatigue

    energy = {(team, slot): 4.0 for team in (A, B) for slot in FootballPosition}
    energy[(side, position)] = bars
    monkeypatch.setattr(fatigue, "match_energy", lambda _state: energy)


@pytest.mark.parametrize(("bars", "fires"), ((4.0, True), (3.0, True), (2.5, False), (1.0, False)))
@pytest.mark.parametrize("defense", (A, B))
def test_fresh_legs_powers_the_dline_at_three_or_more_bars(bars, fires, defense, monkeypatch) -> None:
    owner = (K.FRESH_LEGS,)
    offense = B if defense is A else A
    sim = simulator(owner if defense is A else (), owner if defense is B else (), offense=offense,
                    scheme="stop_inside_run_dl")
    _bars(monkeypatch, defense, DL, bars)
    assert _power(sim, "outside_run_qb", "defense", DL) == (5.0 if fires else 0.0)
    assert bool(_inputs(sim, "outside_run_qb").activations) is fires
    deep = simulator(owner if defense is A else (), owner if defense is B else (), offense=offense,
                     scheme="stop_deep_pass_s")  # the safeties lead it
    assert not _inputs(deep, "outside_run_qb").activations


def test_fresh_legs_follows_the_real_energy_of_the_dline() -> None:
    """A D-line call costs a quarter bar a snap: 4 down to 3 bars still fire; 2.75 does not."""
    from tests.perk_helpers import deck

    sim = simulator((), (K.FRESH_LEGS,), scheme=None,
                    b_decks={"offense": deck("bo", ("inside_run_rb",) * 6, 3),
                             "defense": deck("bd", ("stop_inside_run_dl",) * 4, 2)})
    sim.select_defensive_scheme(S.STOP_INSIDE_RUN_DL)
    seen = []
    for _ in range(5):
        bars = team_energy(sim.state, B)[DL]
        seen.append((bars, bool(_inputs(sim, "deep_pass_ol").activations)))
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=40.0)
        snap(sim, "deep_pass_ol", yards=3.0)
    bars = team_energy(sim.state, B)[DL]
    seen.append((bars, bool(_inputs(sim, "deep_pass_ol").activations)))
    assert seen == [(4.0, True), (3.75, True), (3.5, True), (3.25, True), (3.0, True), (2.75, False)]


@pytest.mark.parametrize("defense", (A, B))
def test_inspire_gives_every_other_lead_two_power_while_the_cb_is_fresh(defense, monkeypatch) -> None:
    owner = (K.INSPIRE,)
    offense = B if defense is A else A

    def sim_for(scheme):
        return simulator(owner if defense is A else (), owner if defense is B else (),
                         offense=offense, scheme=scheme)

    for scheme, lead in (("stop_inside_run_dl", DL), ("stop_short_pass_lb", LB), ("stop_deep_pass_s", SAF)):
        inputs = _inputs(sim_for(scheme), "outside_run_qb")
        assert inputs.power_delta("defense", lead) == 2.0
        assert [(a.kind, a.team) for a in inputs.activations] == [(K.INSPIRE, defense)]
    assert not _inputs(sim_for("stop_outside_run_cb"), "outside_run_qb").power  # its own CB leads
    _bars(monkeypatch, defense, CB, 3.0)
    assert _inputs(sim_for("stop_inside_run_dl"), "outside_run_qb").power_delta("defense", DL) == 2.0
    _bars(monkeypatch, defense, CB, 2.5)
    assert not _inputs(sim_for("stop_inside_run_dl"), "outside_run_qb").activations


@pytest.mark.parametrize("defense", (A, B))
def test_sideline_help_powers_the_lead_on_calls_not_led_by_its_cb(defense) -> None:
    owner = (K.SIDELINE_HELP,)
    offense = B if defense is A else A
    for scheme, lead in (("stop_inside_run_dl", DL), ("stop_short_pass_lb", LB), ("stop_outside_run_s", SAF)):
        sim = simulator(owner if defense is A else (), owner if defense is B else (),
                        offense=offense, scheme=scheme)
        inputs = _inputs(sim, "short_pass_wr")
        assert inputs.power_delta("defense", lead) == 3.0
        assert [(a.kind, a.team, a.value) for a in inputs.activations] == [(K.SIDELINE_HELP, defense, 3.0)]
    for scheme in ("stop_deep_pass_cb", "stop_short_pass_cb", "stop_outside_run_cb"):  # the CB leads these
        sim = simulator(owner if defense is A else (), owner if defense is B else (),
                        offense=offense, scheme=scheme)
        assert not _inputs(sim, "short_pass_wr").activations
    sim = simulator(owner if defense is A else (), owner if defense is B else (),
                    offense=offense, scheme="stop_inside_run_dl")
    estimate, plain = _estimate(sim, "short_pass_wr"), _no_perk_estimate(sim, "short_pass_wr")
    assert estimate.matchup.defense > plain.matchup.defense
    state = snap(sim, "short_pass_wr", yards=5.0)
    assert last_play(state).play_result.defense_power == pytest.approx(estimate.matchup.defense)
    assert fired(last_play(state), K.SIDELINE_HELP, defense)


def test_sideline_corner_has_about_six_less_power_and_basic_stays_weakest() -> None:
    from src.engine.football_player_catalog import (
        PLAYER_TYPES_BY_ID, player_types_for_position, prospect_score_range,
    )

    sideline = PLAYER_TYPES_BY_ID["cb_dline_force_corner"]
    others = [item.base_power for item in player_types_for_position(CB)
              if item.specialist and item is not sideline]
    assert 5 <= sum(others) / len(others) - sideline.base_power <= 7
    basic = next(item for item in player_types_for_position(CB) if not item.specialist)
    assert prospect_score_range(sideline)[0] > prospect_score_range(basic)[1]
