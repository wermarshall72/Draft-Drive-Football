"""Strategy build step 1 (docs/strategy-proposal.md §3-§4): bigger stop penalties,
the open-play bonus, sacks on stopped passes, and the WHY line."""

from __future__ import annotations

from dataclasses import replace

import pygame
import pytest

from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballConversionAction,
    FootballTeamSide,
    OffensivePlayAction,
    RUN_FAMILIES,
)
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
)
from src.engine.football_rules import FAMILY_PROFILES
from src.engine.football_simulator import FootballMatchSimulator
from src.ui.football_match_events import Outcome, outcome, why_line
from src.ui.football_match_lines import PlayLineKind

from test_football_simulator import SequenceRNG, _match_state, _roster, _sim_with_scheme

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
F = FootballCardFamily
D = DefensiveSchemeAction
P = OffensivePlayAction


# -- the numbers (§4.1) -------------------------------------------------------------------

EXPECTED = {
    # family: (open yards, stopped yards, stopped loss, stopped turnover,
    #          stopped incompletion, stopped breakaway x, stopped sack, largest sack)
    F.TOSS_RUN: (0.5, 2.0, 0.17, 0.015, 0.04, 0.4, 0.0, 0.0),
    F.OPTION: (0.5, 3.0, 0.24, 0.035, 0.04, 0.25, 0.0, 0.0),
    F.INSIDE_RUN: (0.25, 1.5, 0.12, 0.01, 0.04, 0.5, 0.0, 0.0),
    F.SCREEN_PASS: (0.5, 2.0, 0.0, 0.015, 0.06, 0.4, 0.16, 5.0),
    F.PA_PASS: (0.5, 1.5, 0.0, 0.02, 0.08, 0.4, 0.09, 7.0),
    F.DEEP_PASS: (0.75, 2.0, 0.0, 0.03, 0.08, 0.3, 0.05, 8.0),
}


@pytest.mark.parametrize("family", tuple(F))
def test_family_profiles_hold_the_approved_swings(family: F) -> None:
    profile = FAMILY_PROFILES[family]
    assert (
        profile.open_yards, profile.stopped_yards, profile.stopped_loss,
        profile.stopped_turnover, profile.stopped_incomplete, profile.stopped_breakaway,
        profile.stopped_sack, profile.max_sack,
    ) == pytest.approx(EXPECTED[family])
    # Runs lose yards to tackles; passes to sacks before the throw.
    if family in RUN_FAMILIES:
        assert profile.stopped_sack == 0.0
    else:
        assert profile.stopped_loss == 0.0 and profile.stopped_sack > 0.0


def _stopping(play: P) -> D:
    family = OFFENSIVE_PLAY_CATALOG[play.value].family
    return {
        F.TOSS_RUN: D.SHORT_PASS, F.OPTION: D.MEDIUM_PASS, F.INSIDE_RUN: D.RB_RUN,
        F.SCREEN_PASS: D.SCREEN_PASS, F.PA_PASS: D.PA_PASS, F.DEEP_PASS: D.DEEP_PASS,
    }[family]


def _open(play: P) -> D:
    family = OFFENSIVE_PLAY_CATALOG[play.value].family
    return D.DEEP_PASS if family is not F.DEEP_PASS else D.RB_RUN


@pytest.mark.parametrize(
    "play", (P.TOSS_RUN, P.READ_OPTION, P.RB_RUN, P.SCREEN_PASS, P.PA_PASS, P.DEEP_PASS),
)
def test_the_open_bonus_and_the_stop_penalty_move_the_normal_gain(play: P) -> None:
    profile = FAMILY_PROFILES[OFFENSIVE_PLAY_CATALOG[play.value].family]
    base = OFFENSIVE_PLAY_CATALOG[play.value].base_yards
    open_estimate = calculate_match_play_estimate(_sim_with_scheme(scheme=_open(play)).state, play)
    stopped = calculate_match_play_estimate(_sim_with_scheme(scheme=_stopping(play)).state, play)
    assert not open_estimate.matchup.scheme_matches_play
    assert stopped.matchup.scheme_matches_play
    # Equal players: the open gain is base + bonus; a stop also shifts the power edge.
    assert open_estimate.yards_on_success == pytest.approx(base + profile.open_yards)
    edge = (stopped.matchup.offense - stopped.matchup.defense) * 0.16
    assert stopped.yards_on_success == pytest.approx(base - profile.stopped_yards + edge)
    assert open_estimate.sack_probability == 0.0
    assert stopped.sack_probability == profile.stopped_sack
    # Guessing right or wrong swings the expected yards by 3+ even with weak players
    # (the stop's power penalty grows with player power; §4.2 has 50-power numbers).
    assert open_estimate.expected_yards - stopped.expected_yards > 3.0


def test_expected_yards_count_the_sack() -> None:
    stopped = calculate_match_play_estimate(_sim_with_scheme(scheme=D.PA_PASS).state, P.PA_PASS)
    no_sack = replace(stopped, sack_probability=0.0)
    sack = stopped.sack_probability
    assert stopped.expected_yards == pytest.approx(
        (1 - sack) * no_sack.expected_yards + sack * -(1 + 7.0) / 2
    )
    assert stopped.first_down_probability(10.0) == pytest.approx(
        (1 - sack) * no_sack.first_down_probability(10.0)
    )


def test_the_blind_estimate_averages_the_sack_chance() -> None:
    state = _sim_with_scheme(scheme=D.RB_RUN).state
    blind = calculate_blind_play_estimate(state, P.DEEP_PASS)
    assert blind.sack_probability == pytest.approx(
        sum(weight * estimate.sack_probability for weight, estimate in blind.components)
    )
    assert 0.0 < blind.sack_probability < FAMILY_PROFILES[F.DEEP_PASS].stopped_sack


# -- sacks before the throw ----------------------------------------------------------------


def test_a_stopped_pass_can_be_sacked_before_the_throw() -> None:
    sim = _sim_with_scheme(scheme=D.SCREEN_PASS, rng=SequenceRNG((0.0,), (0.0, 3.0)))
    state = sim.resolve_offensive_play(P.SCREEN_PASS)
    result = state.match_events[-1].play_result
    assert result.yards_gained == pytest.approx(-3.0)
    assert not result.incomplete and not result.turnover and not result.breakaway
    assert result.clock_seconds_used == OFFENSIVE_PLAY_CATALOG["screen_pass"].clock_seconds
    assert sim.rng.random_calls == 1  # no catch roll, no big-play roll
    assert state.down == 2 and state.yards_to_go == pytest.approx(13.0)


def test_a_sack_respects_its_family_range() -> None:
    sim = _sim_with_scheme(scheme=D.DEEP_PASS, rng=SequenceRNG((0.0,), (0.0,)))
    result = sim.resolve_offensive_play(P.DEEP_PASS).match_events[-1].play_result
    # SequenceRNG's default uniform is the middle of the range: 1 to 8 yards.
    assert result.yards_gained == pytest.approx(-4.5)


def test_an_open_pass_takes_no_sack_roll() -> None:
    sim = _sim_with_scheme(scheme=D.RB_RUN, rng=SequenceRNG((0.0,), (0.0,)))
    result = sim.resolve_offensive_play(P.SCREEN_PASS).match_events[-1].play_result
    assert result.incomplete  # the first roll went to the catch
    assert sim.rng.random_calls == 1


def test_a_two_point_try_is_never_sacked() -> None:
    state = _match_state(
        awaited_action=FootballAwaitedAction.CONVERSION,
        current_drive_defensive_scheme=D.SCREEN_PASS,
        conversion_team=A, offense_field_position=98.0, yards_to_go=2.0,
    )
    estimate = calculate_match_play_estimate(state, P.SCREEN_PASS, is_conversion=True)
    assert estimate.matchup.scheme_matches_play and estimate.sack_probability == 0.0
    sim = FootballMatchSimulator(state)
    sim.rng = SequenceRNG((0.99,), (0.0,))
    after = sim.resolve_conversion(FootballConversionAction.TWO_POINT, P.SCREEN_PASS)
    assert after.team_a_score == 2  # one roll only: no sack, and the stopped gain still scores


# -- the WHY line (§3; the stop on your own snap stays secret) -------------------------------


def _human_snap(scheme: D, play: P, *, home_power: float = 10.0, away_power: float = 10.0):
    sim = _sim_with_scheme(
        scheme=scheme, rng=SequenceRNG((0.99, 0.99), (0.0,)),
        team_a=_roster("Home", power=home_power), team_b=_roster("Away", power=away_power),
    )
    state = sim.resolve_offensive_play(play)
    return state, len(state.match_events) - 1


def test_your_snaps_get_no_reason_whatever_the_call_or_edge() -> None:
    # The game never judges matchups for you, and a stop on your snap stays secret.
    for scheme in D:
        for home, away in ((15.0, 10.0), (10.0, 15.0), (10.0, 10.0)):
            state, index = _human_snap(scheme, P.RB_RUN, home_power=home, away_power=away)
            assert why_line(state, index) == ""


def _rival_snap(scheme: D, play: P, *, away_power: float = 10.0):
    sim = _sim_with_scheme(
        scheme=scheme, rng=SequenceRNG((0.99, 0.99), (0.0,)), possession=B,
        team_b=_roster("Away", power=away_power),
    )
    state = sim.resolve_offensive_play(play)
    return state, len(state.match_events) - 1


def test_rival_snaps_name_only_your_stop() -> None:
    state, index = _rival_snap(D.RB_RUN, P.RB_RUN)
    assert why_line(state, index) == "RAN INTO YOUR CALL"
    for away in (15.0, 6.0, 10.0):  # no matchup judgement either way
        state, index = _rival_snap(D.DEEP_PASS, P.RB_RUN, away_power=away)
        assert why_line(state, index) == ""


def test_non_snaps_and_two_point_tries_get_no_reason() -> None:
    state, index = _rival_snap(D.RB_RUN, P.RB_RUN)
    scheme_index = next(
        i for i, event in enumerate(state.match_events) if isinstance(event.action, D)
    )
    assert why_line(state, scheme_index) == ""
    assert why_line(state, len(state.match_events)) == ""
    conversion = _match_state(
        awaited_action=FootballAwaitedAction.CONVERSION, current_drive_defensive_scheme=D.DEEP_PASS,
        conversion_team=A, offense_field_position=98.0, yards_to_go=2.0,
        team_a=_roster("Home", power=15.0),
    )
    sim = FootballMatchSimulator(conversion)
    sim.rng = SequenceRNG((0.99,), (0.0,))
    after = sim.resolve_conversion(FootballConversionAction.TWO_POINT, P.RB_RUN)
    assert all(why_line(after, i) == "" for i in range(len(after.match_events)))


def test_outcome_carries_the_why_line() -> None:
    state, index = _rival_snap(D.RB_RUN, P.RB_RUN)
    events = state.match_events
    shown = outcome(events[index], events[index - 1], "Home", "Away", why=why_line(state, index))
    assert shown.why == "RAN INTO YOUR CALL"
    assert outcome(events[index], events[index - 1], "Home", "Away").why == ""


def test_the_strip_and_play_log_draw_the_why_line() -> None:
    from src.ui.football_match_outcome import draw_outcome_strip
    from src.ui.football_match_popups import PopupState, draw_log_popup

    pygame.font.init()
    surface = pygame.Surface((1280, 720))
    rect = pygame.Rect(0, 0, 900, 70)
    long_detail = "INSIDE RUN · A VERY LONG TEAM NAME THAT FILLS THE ROW " * 3
    for detail in ("INSIDE RUN · HOME", long_detail):
        shown = Outcome("+2 YARDS", detail, PlayLineKind.RUN, why="RAN INTO YOUR CALL")
        draw_outcome_strip(surface, rect, shown, prompt="", actions=[], playback_label=None,
                           elapsed_ms=0, sub_lines=(), reserve_right=0)
    state, _ = _rival_snap(D.RB_RUN, P.RB_RUN)
    draw_log_popup(surface, state, PopupState(), lambda: None)
