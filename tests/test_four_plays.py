"""The four plays and four defense calls (plan step 24A; docs/rules/plays.md, defense.md)."""

from __future__ import annotations

import random
import re
from collections import Counter
from dataclasses import replace

import pygame
import pytest

from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    FOOTBALL_NAMES,
    OFFENSIVE_PLAY_CATALOG,
    STARTING_DEFENSIVE_ACTIONS,
    STARTING_OFFENSIVE_ACTIONS,
)
from src.engine.football_enums import (
    DEFENSIVE_LEADS,
    OFFENSIVE_LEADS,
    PASS_FAMILIES,
    RUN_FAMILIES,
    DefensiveSchemeAction as D,
    FootballAwaitedAction,
    FootballCardEffect,
    FootballCardFamily as F,
    FootballConversionAction,
    FootballPosition as Pos,
    FootballStopResult as R,
    FootballTeamSide,
    OffensivePlayAction as P,
    stop_result,
)
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
    calculate_play_estimate,
)
from src.engine.football_rules import FAMILY_PROFILES
from src.engine.football_simulator import FootballMatchSimulator
from src.engine.football_snap_roll import SnapKind, roll_snap

from src.ui.football_match_events import Outcome, outcome, why_line
from src.ui.football_match_lines import PlayLineKind
from src.ui.football_ui_kit import text_audit

from test_football_match_presentation import _scheme, _snap
from test_football_simulator import SequenceRNG, _match_state, _roster, _sim_with_scheme

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
PLAIN_PLAYS = [card for card in OFFENSIVE_PLAY_CATALOG.values() if card.effect is None]
PLAIN_CALLS = [card for card in DEFENSIVE_SCHEME_CATALOG.values() if card.effect is None]
RESULTS = (R.OPEN, R.SMALL_STOP, R.BIG_STOP)


def _call(play: P, result: R) -> D:
    """A plain call that gives ``play`` this result."""
    return next(card.action for card in PLAIN_CALLS if stop_result(card.action, play) is result)


def _estimate(play: P, call: D, **teams):
    home = teams.get("home") or _roster("Home")
    away = teams.get("away") or _roster("Away")
    return calculate_play_estimate(home, away, play, call)


def _with(roster, position: Pos, **stats):
    return replace(roster, players={
        **roster.players, position: replace(roster.players[position], **stats)})


# -- the cards ----------------------------------------------------------------------------


def test_every_play_and_call_has_one_plain_card_a_lead_and_every_special_version() -> None:
    assert len(PLAIN_PLAYS) == len(PLAIN_CALLS) == 16
    assert {(c.family, c.lead) for c in PLAIN_PLAYS} == {(f, lead) for f in F for lead in OFFENSIVE_LEADS}
    assert {(c.family, c.lead) for c in PLAIN_CALLS} == {(f, lead) for f in F for lead in DEFENSIVE_LEADS}
    for catalog, versions in ((OFFENSIVE_PLAY_CATALOG, 5), (DEFENSIVE_SCHEME_CATALOG, 6)):
        assert len(catalog) == 16 * (1 + versions)
        assert set(Counter((c.family, c.lead) for c in catalog.values()).values()) == {1 + versions}
        assert len({c.effect for c in catalog.values() if c.effect}) == versions
    assert {c.effect for c in (*OFFENSIVE_PLAY_CATALOG.values(), *DEFENSIVE_SCHEME_CATALOG.values())
            if c.effect} == set(FootballCardEffect)


def test_ids_are_readable_and_stable() -> None:
    """Saves store these ids: never change one."""
    leads = {Pos.QB: "qb", Pos.RB: "rb", Pos.WR: "wr", Pos.O_LINE: "ol", Pos.D_LINE: "dl",
             Pos.LINEBACKERS: "lb", Pos.CORNERBACKS: "cb", Pos.SAFETIES: "s"}
    plays = {F.INSIDE_RUN: "inside_run", F.OUTSIDE_RUN: "outside_run",
             F.SHORT_PASS: "short_pass", F.DEEP_PASS: "deep_pass"}
    versions = {None: "", "later_downs": "_later_downs", "two_minute": "_two_minute",
                "red_zone": "_red_zone", "comeback": "_comeback", "grows": "_grows",
                "strong_early": "_strong_early", "third_down": "_third_down",
                "punishes_repeats": "_punishes_repeats", "stays_up": "_stays_up",
                "first_downs": "_first_downs", "tires": "_tires"}
    for card in OFFENSIVE_PLAY_CATALOG.values():
        effect = card.effect.value if card.effect else None
        assert card.card_id == f"{plays[card.family]}_{leads[card.lead]}{versions[effect]}"
    for card in DEFENSIVE_SCHEME_CATALOG.values():
        effect = card.effect.value if card.effect else None
        assert card.card_id == f"stop_{plays[card.family]}_{leads[card.lead]}{versions[effect]}"
    assert not set(OFFENSIVE_PLAY_CATALOG) & set(DEFENSIVE_SCHEME_CATALOG)
    assert all(re.fullmatch("[a-z_]+", card_id) for card_id in OFFENSIVE_PLAY_CATALOG)


def test_the_starting_decks_are_the_prototypes_eight_cards() -> None:
    for actions, catalog in ((STARTING_OFFENSIVE_ACTIONS, OFFENSIVE_PLAY_CATALOG),
                             (STARTING_DEFENSIVE_ACTIONS, DEFENSIVE_SCHEME_CATALOG)):
        cards = [catalog[action.value] for action in actions]
        assert len(cards) == 8 and all(card.effect is None for card in cards)
        assert set(Counter(card.family for card in cards).values()) == {2}  # two of each play
        assert set(Counter(card.lead for card in cards).values()) == {2}  # and of each lead


def test_football_names_are_all_different() -> None:
    names = [name for family in F for name in FOOTBALL_NAMES[family]]
    assert len(set(names)) == 16
    assert OFFENSIVE_PLAY_CATALOG["inside_run_qb"].football_name == "QB Sneak"
    assert OFFENSIVE_PLAY_CATALOG["outside_run_rb"].football_name == "Toss Run"


# -- the three results ----------------------------------------------------------------------


@pytest.mark.parametrize("play", PLAIN_PLAYS, ids=lambda card: card.card_id)
def test_exact_is_a_big_stop_same_type_a_small_stop_and_the_other_type_is_open(play) -> None:
    for call in DEFENSIVE_SCHEME_CATALOG.values():
        expected = (
            R.BIG_STOP if call.family is play.family
            else R.SMALL_STOP if call.family.is_run is play.family.is_run
            else R.OPEN
        )
        assert stop_result(call.action, play.action) is expected
        assert calculate_match_play_estimate(
            _sim_with_scheme(scheme=call.action).state, play.action).matchup.result is expected


@pytest.mark.parametrize("family", tuple(F))
def test_each_step_of_a_stop_is_worse_for_the_offense(family: F) -> None:
    profile = FAMILY_PROFILES[family]
    assert list(profile.gain) == sorted(profile.gain, reverse=True)
    assert list(profile.breakaway) == sorted(profile.breakaway, reverse=True)
    for odds in (profile.turnover, profile.loss):
        assert list(odds) == sorted(odds) and odds[0] > 0
    assert (profile.incomplete == (0.0, 0.0, 0.0)) == (family in RUN_FAMILIES)
    play = next(card.action for card in PLAIN_PLAYS if card.family is family)
    yards = [_estimate(play, _call(play, result)).expected_yards for result in RESULTS]
    assert yards == sorted(yards, reverse=True) and yards[0] - yards[2] > 3.0


def test_the_safe_plays_are_steadier_than_the_risky_ones() -> None:
    for safe, risky in ((F.INSIDE_RUN, F.OUTSIDE_RUN), (F.SHORT_PASS, F.DEEP_PASS)):
        calm, wild = FAMILY_PROFILES[safe], FAMILY_PROFILES[risky]
        assert calm.spread < wild.spread and calm.gain[0] < wild.gain[0]
        assert all(a < b for a, b in zip(calm.turnover, wild.turnover))
        assert all(a < b for a, b in zip(calm.loss, wild.loss))
    assert all(a < b for a, b in zip(FAMILY_PROFILES[F.SHORT_PASS].incomplete,
                                     FAMILY_PROFILES[F.DEEP_PASS].incomplete))


# -- only the leads count -------------------------------------------------------------------


@pytest.mark.parametrize("play", (P.INSIDE_RUN_QB, P.OUTSIDE_RUN_RB, P.SHORT_PASS_WR, P.DEEP_PASS_OL))
def test_only_the_two_leads_power_counts(play: P) -> None:
    call = D.STOP_INSIDE_RUN_LB
    lead = OFFENSIVE_PLAY_CATALOG[play.value].lead
    base = _estimate(play, call)
    for position in OFFENSIVE_LEADS:
        stronger = _estimate(play, call, home=_with(_roster("Home"), position, power=20.0))
        assert (stronger.expected_yards > base.expected_yards) is (position is lead)
    for position in DEFENSIVE_LEADS:
        tougher = _estimate(play, call, away=_with(_roster("Away"), position, power=20.0))
        assert (tougher.expected_yards < base.expected_yards) is (position is Pos.LINEBACKERS)


@pytest.mark.parametrize("family", tuple(F))
def test_average_players_swing_as_much_as_the_prototype_and_volatility_moves_it(family: F) -> None:
    prototype = {F.INSIDE_RUN: 3.5, F.OUTSIDE_RUN: 8.0, F.SHORT_PASS: 4.0, F.DEEP_PASS: 4.5}
    play = next(card for card in PLAIN_PLAYS if card.family is family)
    call = D.STOP_DEEP_PASS_CB

    def spread(offense: float, defense: float) -> float:
        home = _with(_roster("Home"), play.lead, volatility=offense)
        away = _with(_roster("Away"), Pos.CORNERBACKS, volatility=defense)
        return _estimate(play.action, call, home=home, away=away).yardage_spread

    assert spread(0.10, 0.10) == pytest.approx(prototype[family])
    assert spread(0.05, 0.10) < spread(0.10, 0.10) < spread(0.10, 0.20)
    # Nobody else's volatility matters.
    others = _roster("Home")
    for position in OFFENSIVE_LEADS:
        if position is not play.lead:
            others = _with(others, position, volatility=0.5)
    others = _with(others, play.lead, volatility=0.10)
    away = _with(_roster("Away"), Pos.CORNERBACKS, volatility=0.10)
    assert _estimate(play.action, call, home=others, away=away).yardage_spread == pytest.approx(
        prototype[family])


# -- the one roll ----------------------------------------------------------------------------


def test_one_roll_picks_the_result_in_order() -> None:
    estimate = _estimate(P.DEEP_PASS_QB, D.STOP_DEEP_PASS_S)
    turnover, loss, incomplete = (
        estimate.turnover_probability, estimate.loss_probability, estimate.incomplete_probability)

    def kind(roll: float) -> SnapKind:
        return roll_snap(SequenceRNG((roll, 0.99), (0.0,)), estimate).kind

    edge = 1e-6
    assert kind(turnover - edge) is SnapKind.TURNOVER
    assert kind(turnover + edge) is kind(turnover + loss - edge) is SnapKind.LOSS
    assert kind(turnover + loss + edge) is SnapKind.INCOMPLETE
    assert kind(turnover + loss + incomplete - edge) is SnapKind.INCOMPLETE
    assert kind(turnover + loss + incomplete + edge) is kind(0.999) is SnapKind.GAIN


@pytest.mark.slow
@pytest.mark.parametrize("result", RESULTS)
@pytest.mark.parametrize("family", tuple(F))
def test_the_estimate_matches_sampled_results(family: F, result: R) -> None:
    play = next(card.action for card in PLAIN_PLAYS if card.family is family)
    estimate = _estimate(play, _call(play, result))
    rng, samples = random.Random(5), 20_000
    rolls = [roll_snap(rng, estimate) for _ in range(samples)]
    assert sum(roll.yards for roll in rolls) / samples == pytest.approx(estimate.expected_yards, abs=0.3)
    kinds = Counter(roll.kind for roll in rolls)
    for kind, chance in ((SnapKind.TURNOVER, estimate.turnover_probability),
                         (SnapKind.LOSS, estimate.loss_probability),
                         (SnapKind.INCOMPLETE, estimate.incomplete_probability)):
        assert kinds[kind] / samples == pytest.approx(chance, abs=0.015)
    ten = sum(roll.yards >= 10.0 for roll in rolls) / samples
    assert ten == pytest.approx(estimate.first_down_probability(10.0), abs=0.015)


# -- nothing carries over between plays --------------------------------------------------------


def test_the_last_play_changes_nothing_but_energy() -> None:
    """No setups and no penalty for repeating: the next play's estimate is the same
    after any play once its lead is rested."""
    def after(first: P, then: P) -> float:
        sim = _sim_with_scheme(team_a=_roster("Home", stamina=1.0), team_b=_roster("Away", stamina=1.0))
        sim.rng = SequenceRNG((0.99,) * 4, (0.0,) * 4)
        sim.resolve_offensive_play(first)
        return calculate_blind_play_estimate(sim.state, then).expected_yards

    firsts = [card.action for card in PLAIN_PLAYS]
    for then in (P.INSIDE_RUN_RB, P.OUTSIDE_RUN_QB, P.SHORT_PASS_WR, P.DEEP_PASS_OL):
        assert len({round(after(first, then), 9) for first in firsts}) == 1


# -- two-point tries ---------------------------------------------------------------------------


@pytest.mark.parametrize("play", (P.INSIDE_RUN_RB, P.OUTSIDE_RUN_WR, P.SHORT_PASS_QB, P.DEEP_PASS_OL))
def test_two_point_tries_use_the_same_plays_leads_and_results(play: P) -> None:
    for result in RESULTS:
        state = _match_state(
            awaited_action=FootballAwaitedAction.CONVERSION, conversion_team=A,
            current_drive_defensive_scheme=_call(play, result),
            offense_field_position=98.0, yards_to_go=2.0,
        )
        estimate = calculate_match_play_estimate(state, play, is_conversion=True)
        normal = _estimate(play, _call(play, result), home=state.team_a, away=state.team_b)
        assert estimate.matchup.result is result
        assert (estimate.turnover_probability, estimate.loss_probability,
                estimate.incomplete_probability, estimate.yards_on_success) == pytest.approx((
                    normal.turnover_probability, normal.loss_probability,
                    normal.incomplete_probability, normal.yards_on_success))
        for kind, roll in (("loss", estimate.turnover_probability + estimate.loss_probability / 2),
                           ("gain", 0.99)):
            sim = FootballMatchSimulator(state)
            sim.rng = SequenceRNG((roll, 0.99), (3.0,) if kind == "loss" else (estimate.yardage_spread,))
            after = sim.resolve_conversion(FootballConversionAction.TWO_POINT, play)
            assert after.team_a_score == (2 if kind == "gain" else 0), (result, kind)


def test_runs_and_passes_are_two_plays_each() -> None:
    assert RUN_FAMILIES == {F.INSIDE_RUN, F.OUTSIDE_RUN} and PASS_FAMILIES == {F.SHORT_PASS, F.DEEP_PASS}
    assert set(FAMILY_PROFILES) == set(F)


# -- breakaways, losses, and what resolution does with a roll -----------------------------------


def test_a_breakaway_passes_the_25_yard_cap_and_stops_at_the_goal_line() -> None:
    sim = _sim_with_scheme(scheme=D.STOP_INSIDE_RUN_DL, rng=SequenceRNG((0.99, 0.0), (0.0, 61.0)))
    state = sim.resolve_offensive_play(P.DEEP_PASS_QB)
    result = state.match_events[-1].play_result
    assert result.yards_gained == pytest.approx(61.0)
    assert result.breakaway and state.offense_field_position == pytest.approx(86.0)

    scoring = _sim_with_scheme(
        scheme=D.STOP_INSIDE_RUN_DL, rng=SequenceRNG((0.99, 0.0), (0.0, 70.0)), offense_field_position=40.0,
    )
    result = scoring.resolve_offensive_play(P.DEEP_PASS_QB).match_events[-1].play_result
    assert result.breakaway and result.points_scored == 6
    assert result.yards_gained == pytest.approx(60.0)


def test_a_breakaway_keeps_the_larger_of_the_normal_gain_and_its_roll() -> None:
    sim = _sim_with_scheme(scheme=D.STOP_INSIDE_RUN_DL, rng=SequenceRNG((0.99, 0.0), (3.0, 10.0)))
    result = sim.resolve_offensive_play(P.DEEP_PASS_QB).match_events[-1].play_result
    assert result.breakaway
    assert result.yards_gained == pytest.approx(FAMILY_PROFILES[F.DEEP_PASS].gain[0] + 3.0)


def test_a_high_roll_leaves_the_normal_gain() -> None:
    sim = _sim_with_scheme(scheme=D.STOP_INSIDE_RUN_DL, rng=SequenceRNG((0.99, 0.99), (0.0,)))
    result = sim.resolve_offensive_play(P.DEEP_PASS_QB).match_events[-1].play_result
    assert result.yards_gained == pytest.approx(FAMILY_PROFILES[F.DEEP_PASS].gain[0]) and not result.breakaway


def test_a_sack_and_a_stuffed_run_lose_yards_and_use_the_clock_with_one_roll() -> None:
    for play, call in ((P.SHORT_PASS_WR, D.STOP_SHORT_PASS_LB), (P.OUTSIDE_RUN_RB, D.STOP_OUTSIDE_RUN_CB)):
        sim = _sim_with_scheme(scheme=call)
        estimate = calculate_match_play_estimate(sim.state, play)
        sim.rng = SequenceRNG((estimate.turnover_probability + estimate.loss_probability / 2,), (3.0,))
        state = sim.resolve_offensive_play(play)
        result = state.match_events[-1].play_result
        assert result.yards_gained == pytest.approx(-3.0)
        assert not result.incomplete and not result.turnover and not result.breakaway
        assert result.clock_seconds_used == OFFENSIVE_PLAY_CATALOG[play.value].clock_seconds
        assert sim.rng.random_calls == 1
        assert state.down == 2 and state.yards_to_go == pytest.approx(13.0)


def test_the_breakaway_headline() -> None:
    before = _scheme(1, A, 30.0)
    event = _snap(2, P.DEEP_PASS_QB, A, 77.0, 47.0, breakaway=True)
    assert outcome(event, before, "Home", "Away").headline == "BREAKAWAY! +47 YARDS"
    plain = _snap(2, P.DEEP_PASS_QB, A, 42.0, 12.0)
    assert "BREAKAWAY" not in outcome(plain, before, "Home", "Away").headline


# -- the WHY line (the stop on your own snap stays secret) -----------------------------------------


def _snap_against(scheme: D, play: P, possession: FootballTeamSide, *, home=10.0, away=10.0):
    sim = _sim_with_scheme(
        scheme=scheme, rng=SequenceRNG((0.99, 0.99), (0.0,)), possession=possession,
        team_a=_roster("Home", power=home), team_b=_roster("Away", power=away),
    )
    state = sim.resolve_offensive_play(play)
    return state, len(state.match_events) - 1


def test_your_snaps_get_no_reason_whatever_the_call_or_edge() -> None:
    # The game never judges matchups for you, and a stop on your snap stays secret.
    for card in PLAIN_CALLS:
        for home, away in ((15.0, 10.0), (10.0, 15.0), (10.0, 10.0)):
            state, index = _snap_against(card.action, P.INSIDE_RUN_RB, A, home=home, away=away)
            assert why_line(state, index) == ""


def test_rival_snaps_name_your_big_and_small_stops_only() -> None:
    for scheme, words in ((D.STOP_INSIDE_RUN_DL, "STOPPED"), (D.STOP_OUTSIDE_RUN_CB, "SLOWED"),
                          (D.STOP_SHORT_PASS_LB, ""), (D.STOP_DEEP_PASS_S, "")):
        for away in (15.0, 6.0, 10.0):  # no matchup judgement either way
            state, index = _snap_against(scheme, P.INSIDE_RUN_RB, B, away=away)
            assert why_line(state, index) == words
            events = state.match_events
            shown = outcome(events[index], events[index - 1], "Home", "Away", why=why_line(state, index))
            assert shown.why == words


def test_non_snaps_and_two_point_tries_get_no_reason() -> None:
    state, _index = _snap_against(D.STOP_INSIDE_RUN_DL, P.INSIDE_RUN_RB, B)
    scheme_index = next(i for i, event in enumerate(state.match_events) if isinstance(event.action, D))
    assert why_line(state, scheme_index) == ""
    assert why_line(state, len(state.match_events)) == ""
    sim = FootballMatchSimulator(_match_state(
        awaited_action=FootballAwaitedAction.CONVERSION, current_drive_defensive_scheme=D.STOP_INSIDE_RUN_DL,
        conversion_team=A, offense_field_position=98.0, yards_to_go=2.0,
    ))
    sim.rng = SequenceRNG((0.99,), (0.0,))
    after = sim.resolve_conversion(FootballConversionAction.TWO_POINT, P.INSIDE_RUN_RB)
    assert all(why_line(after, i) == "" for i in range(len(after.match_events)))


def test_the_strip_and_play_log_draw_the_why_line() -> None:
    from src.ui.football_match_outcome import draw_outcome_strip
    from src.ui.football_match_popups import PopupState, draw_log_popup

    pygame.font.init()
    surface = pygame.Surface((1280, 720))
    rect = pygame.Rect(0, 0, 900, 70)
    long_detail = "INSIDE RUN · A VERY LONG TEAM NAME THAT FILLS THE ROW " * 3
    for detail in ("INSIDE RUN · HOME", long_detail):
        shown = Outcome("+2 YARDS", detail, PlayLineKind.RUN, why="STOPPED")
        with text_audit() as records:
            draw_outcome_strip(surface, rect, shown, prompt="", actions=[], playback_label=None,
                               elapsed_ms=0, sub_lines=(), reserve_right=0)
        assert "STOPPED" in " ".join(text for text, _rect, _box in records)
    state, _ = _snap_against(D.STOP_INSIDE_RUN_DL, P.INSIDE_RUN_RB, B)
    draw_log_popup(surface, state, PopupState(), lambda: None)
