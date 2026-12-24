"""The first four head coaches (plan step 26; the other twelve: test_football_new_coaches.py): each rule, whoever leads the card, for both teams; how
they stack; what never counts; and what a rival's coach must never give away."""

from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import replace

import pytest

from src.engine.football import FootballCardCopy
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import build_rival, rival_staff
from src.engine.football_coaches import (
    COACHES_BY_ID,
    DEFENSIVE_COACHES,
    HEAD_COACHES,
    OFFENSIVE_COACHES,
    FootballCoachKind,
    FootballCoachSide,
    coach_for_id,
    coaches_for_assignment,
)
from src.engine.football_controller import FootballGameController
from src.engine.football_enums import (
    CALL_KEYS,
    DEFENSIVE_SCHEME_FAMILIES,
    OFFENSIVE_PLAY_FAMILIES,
    PLAY_KEYS,
    RUN_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballPosition,
    OffensivePlayAction,
)
from src.engine.football_estimates import calculate_blind_play_estimate, calculate_match_play_estimate
from src.engine.football_head_coaches import MAX_TAKEAWAY_BONUS, add_head_coaches, head_coaches
from src.engine.football_perk_context import estimate_perk_inputs, opponent, perk_history
from src.engine.football_player_catalog import PLAYER_PERKS
from src.engine.football_roster import FootballCoachAssignment
from tests.football_run_driver import hire, new_controller, step
from tests.perk_helpers import A, B, K, ScriptedRNG, ensure_in_hand, last_play, simulator, snap

P, S, Pos = OffensivePlayAction, DefensiveSchemeAction, FootballPosition
RUN, MANY, TAKE, SAME = "run_heavy", "many_plays", "takeaways", "same_call"
SIDES = pytest.mark.parametrize("team", (A, B))


def _value(coach_id: str) -> float:
    return coach_for_id(coach_id).value


def _hired(sim, team, offense: str | None = None, defense: str | None = None):
    """Give ``team`` these head coaches; a coach the rule under test doesn't need stands in
    for a missing one and is chosen so it can't touch the numbers checked."""
    field = "team_a" if team is A else "team_b"
    staff = FootballCoachAssignment(offense or RUN, defense or TAKE) if offense or defense else None
    sim.state = replace(sim.state, **{field: replace(getattr(sim.state, field), coach_assignment=staff)})
    return sim


def _attacks(team, coach: str, *perks, scheme="stop_deep_pass_s", **overrides):
    return _hired(simulator(perks if team is A else (), perks if team is B else (), offense=team,
                            scheme=scheme, **overrides), team, offense=coach)


def _defends(team, coach: str, *perks, scheme="stop_deep_pass_dl", **overrides):
    return _hired(simulator(perks if team is A else (), perks if team is B else (), offense=opponent(team),
                            scheme=scheme, **overrides), team, defense=coach)


def _without_staff(state):
    return replace(state, team_a=replace(state.team_a, coach_assignment=None),
                   team_b=replace(state.team_b, coach_assignment=None))


def _change(state, play, **options):
    """(yards on a gain, turnover chance) the head coaches add to the real play."""
    real = calculate_match_play_estimate(state, P(play), **options)
    plain = calculate_match_play_estimate(_without_staff(state), P(play), **options)
    return (round(real.yards_on_success - plain.yards_on_success, 6),
            round(real.turnover_probability - plain.turnover_probability, 6))


def _drive(sim, defense, *calls: str) -> None:
    """Start one drive against ``defense`` for each of its ``calls``."""
    for call in calls:
        sim.state = replace(sim.state, possession=opponent(defense), current_drive_defensive_scheme=None,
                            awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME, down=1, yards_to_go=10.0)
        ensure_in_hand(sim, defense, call, offensive=False)
        sim.select_defensive_scheme(S(call))


# -- the catalog ----------------------------------------------------------------------------


def test_the_sixteen_coaches_eight_a_side() -> None:
    assert [coach.coach_id for coach in OFFENSIVE_COACHES] == [
        RUN, MANY, "pass_heavy", "same_play", "star_player", "big_hand", "big_saver", "fourth_down"]
    assert [coach.coach_id for coach in DEFENSIVE_COACHES] == [
        TAKE, SAME, "run_wall", "pass_wall", "many_calls", "hand_raid", "wear_down", "last_line"]
    assert [_value(coach) for coach in (RUN, MANY, TAKE, SAME)] == [2, 2, 0.01, 2]  # step 26's, unchanged
    assert {coach.coach_id for coach in HEAD_COACHES} == set(COACHES_BY_ID) == {k.value for k in FootballCoachKind}
    assert all(coach.side is FootballCoachSide.OFFENSE for coach in OFFENSIVE_COACHES)
    assert all(coach.side is FootballCoachSide.DEFENSE for coach in DEFENSIVE_COACHES)
    for retired in ("balanced_offense", "ground_and_pound", "coverage"):
        with pytest.raises(ValueError):
            coach_for_id(retired)
    with pytest.raises(ValueError):
        coaches_for_assignment(FootballCoachAssignment(TAKE, RUN))


# -- each rule ------------------------------------------------------------------------------


@SIDES
def test_run_heavy_helps_every_run_whoever_leads_it(team) -> None:
    sim = _attacks(team, RUN)
    for play in P:
        works = OFFENSIVE_PLAY_FAMILIES[play] in RUN_FAMILIES
        assert _change(sim.state, play) == ((_value(RUN) if works else 0), 0), play


@SIDES
def test_many_plays_helps_a_play_type_not_run_this_drive(team) -> None:
    sim = _attacks(team, MANY)
    assert all(_change(sim.state, play)[0] == _value(MANY) for play in P)  # a drive's first play
    snap(sim, "inside_run_rb", yards=3.0)
    snap(sim, "short_pass_wr", randoms=("incomplete",))  # run, though it gained nothing
    for play in P:
        used = OFFENSIVE_PLAY_FAMILIES[play].value in ("inside_run", "short_pass")
        assert _change(sim.state, play)[0] == (0 if used else _value(MANY)), play
    _drive(sim, opponent(team), "stop_deep_pass_s")  # a new drive: everything is new again
    assert all(_change(sim.state, play)[0] == _value(MANY) for play in P)


@SIDES
def test_takeaways_helps_on_every_play_whatever_the_call(team) -> None:
    for scheme in ("stop_inside_run_dl", "stop_short_pass_lb"):
        sim = _defends(team, TAKE, scheme=scheme)
        assert all(_change(sim.state, play) == (0, pytest.approx(_value(TAKE))) for play in P)
        # The other team's own plays are safe from it.
        assert _change(replace(sim.state, possession=team), P.DEEP_PASS_QB)[1] == 0


@SIDES
def test_same_call_needs_the_same_play_as_your_last_defensive_drive(team) -> None:
    sim = _defends(team, SAME)
    assert _change(sim.state, P.INSIDE_RUN_RB) == (0, 0)  # no last drive yet
    for last in ("stop_deep_pass_cb", "stop_deep_pass_s", "stop_short_pass_dl", "stop_inside_run_dl"):
        sim = _defends(team, SAME)
        _drive(sim, team, last, "stop_deep_pass_dl")
        works = DEFENSIVE_SCHEME_FAMILIES[S(last)] is DEFENSIVE_SCHEME_FAMILIES[S.STOP_DEEP_PASS_DL]
        assert all(_change(sim.state, play) == ((-_value(SAME) if works else 0), 0) for play in P), last
    # It is the last drive that counts, not any earlier one; and never the rival's calls.
    sim = _defends(team, SAME)
    _drive(sim, team, "stop_deep_pass_cb", "stop_short_pass_dl")
    _drive(sim, opponent(team), "stop_deep_pass_s")
    _drive(sim, team, "stop_deep_pass_dl")
    assert _change(sim.state, P.INSIDE_RUN_RB) == (0, 0)


# -- stacking and caps ----------------------------------------------------------------------


def test_coaches_stack_with_player_perks_and_each_other() -> None:
    sim = _attacks(A, RUN, (Pos.RB, K.BULLDOZER))
    scheme = simulator(((Pos.RB, K.BULLDOZER),), scheme="stop_deep_pass_s").state
    perk = calculate_match_play_estimate(scheme, P.INSIDE_RUN_RB).yards_on_success
    assert calculate_match_play_estimate(sim.state, P.INSIDE_RUN_RB).yards_on_success == pytest.approx(
        perk + _value(RUN))
    # Both teams' coaches at once: my run coach, their repeated call.
    sim = _hired(_attacks(A, RUN), B, defense=SAME)
    _drive(sim, B, "stop_deep_pass_s", "stop_deep_pass_dl")
    assert _change(sim.state, P.INSIDE_RUN_RB)[0] == _value(RUN) - _value(SAME)


def test_coaches_stack_with_assistant_coaches() -> None:
    from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG

    ground = next(card.coach_upgrade_effect for card in COACH_UPGRADE_CATALOG if card.card_id == "balanced_attack")
    sim = _attacks(A, RUN, team_a_coach_upgrades=(ground,))
    snap(sim, "deep_pass_qb", yards=3.0)  # then a run is a switch
    with_both = calculate_match_play_estimate(sim.state, P.INSIDE_RUN_RB).yards_on_success
    alone = calculate_match_play_estimate(
        replace(sim.state, team_a_coach_upgrades=()), P.INSIDE_RUN_RB).yards_on_success
    assert with_both > alone
    assert _change(sim.state, P.INSIDE_RUN_RB)[0] == _value(RUN)


@SIDES
def test_takeaways_and_ball_hawk_share_one_cap(team, monkeypatch) -> None:
    hawk = PLAYER_PERKS[K.BALL_HAWK].value("chance")
    sim = _defends(team, TAKE, K.BALL_HAWK)
    plain = _defends(team, SAME)

    def bonus() -> float:
        return (calculate_match_play_estimate(sim.state, P.DEEP_PASS_QB).turnover_probability
                - calculate_match_play_estimate(plain.state, P.DEEP_PASS_QB).turnover_probability)

    assert bonus() == pytest.approx(min(MAX_TAKEAWAY_BONUS, hawk + _value(TAKE)))
    big = replace(coach_for_id(TAKE), value=0.05)
    monkeypatch.setattr("src.engine.football_head_coaches.coaches_for_assignment",
                        lambda staff: (None, big if staff is not None else None))
    inputs = add_head_coaches(estimate_perk_inputs(sim.state, opponent(team), P.DEEP_PASS_QB, S.STOP_DEEP_PASS_DL),
                              sim.state, opponent(team), P.DEEP_PASS_QB, S.STOP_DEEP_PASS_DL)
    assert inputs.turnover == MAX_TAKEAWAY_BONUS == 0.06


# -- what counts and what doesn't -------------------------------------------------------------


@SIDES
def test_yards_count_on_a_gain_only_and_the_real_play_uses_them(team) -> None:
    sims = {coach: _attacks(team, coach) for coach in (RUN, MANY)}
    plain = simulator(offense=team, scheme="stop_deep_pass_s")
    for sim in (plain, *sims.values()):
        ensure_in_hand(sim, team, "inside_run_rb")
        sim.rng = ScriptedRNG()
        sim.resolve_offensive_play(P.INSIDE_RUN_RB)
    gained = {coach: last_play(sim.state).play_result.yards_gained for coach, sim in sims.items()}
    base = last_play(plain.state).play_result.yards_gained
    assert gained == {coach: pytest.approx(base + _value(coach)) for coach in (RUN, MANY)}
    for roll in ("turnover", "incomplete"):
        play = "deep_pass_qb"
        with_coach, without = _attacks(team, MANY), simulator(offense=team, scheme="stop_deep_pass_s")
        results = [last_play(snap(sim, play, randoms=(roll,))).play_result for sim in (with_coach, without)]
        assert results[0].yards_gained == results[1].yards_gained <= 0


@SIDES
def test_takeaways_turns_a_real_play_over(team) -> None:
    """A roll just past the plain chance is a turnover only with the coach."""
    plain, sim = _defends(team, SAME), _defends(team, TAKE)
    chance = calculate_match_play_estimate(plain.state, P.DEEP_PASS_QB).turnover_probability
    lost = [last_play(snap(s, "deep_pass_qb", randoms=(chance + _value(TAKE) / 2,))).play_result.turnover
            for s in (plain, sim)]
    assert lost == [False, True]


def test_no_coach_works_on_a_two_point_try() -> None:
    sim = _hired(_attacks(A, MANY), B, defense=TAKE)
    for defense in (TAKE, SAME):
        _hired(sim, B, defense=defense)
        _drive(sim, B, "stop_deep_pass_s", "stop_deep_pass_dl")
        for play in (P.INSIDE_RUN_RB, P.DEEP_PASS_QB):
            for offense in (RUN, MANY):
                _hired(sim, A, offense=offense)
                assert _change(sim.state, play, is_conversion=True) == (0, 0)


def test_a_try_is_no_play_of_the_drive() -> None:
    """The scoring drive's history never includes the try, so nothing leaks into it."""
    sim = _attacks(A, MANY, offense_field_position=97.0, yards_to_go=3.0)
    snap(sim, "inside_run_rb", yards=9.0)
    assert sim.state.awaited_action is FootballAwaitedAction.CONVERSION
    before = perk_history(sim.state).snaps
    assert len(before) == 1


def test_a_play_a_challenge_reverses_was_never_run() -> None:
    sim = _attacks(A, MANY)
    card = FootballCardCopy("bonus:challenge", FootballBonusCardAction.CHALLENGE.value)
    deck = sim.state.team_a_offense_deck
    sim.state = replace(sim.state, team_a_offense_deck=replace(
        deck, owned=deck.owned + (card,), hand=deck.hand + (card,)))
    snap(sim, "inside_run_rb", randoms=("turnover",))
    sim.rng = ScriptedRNG()
    sim.resolve_bonus_card(card.copy_id)
    assert sim.state.possession is A
    assert _change(sim.state, P.INSIDE_RUN_WR)[0] == _value(MANY)


@SIDES
@pytest.mark.parametrize("period", (2, 3))
def test_a_last_call_carries_through_halftime_and_into_overtime(team, period) -> None:
    sim = _defends(team, SAME)
    _drive(sim, team, "stop_deep_pass_cb")
    sim.state = replace(sim.state, period=period, game_clock_seconds=900 if period == 2 else 1)
    _drive(sim, team, "stop_deep_pass_dl")
    assert _change(sim.state, P.INSIDE_RUN_RB)[0] == -_value(SAME)


@SIDES
def test_offense_coaches_and_takeaways_work_in_overtime(team) -> None:
    for coach, play in ((RUN, P.INSIDE_RUN_RB), (MANY, P.DEEP_PASS_QB)):
        sim = _attacks(team, coach)
        sim.state = replace(sim.state, period=3, game_clock_seconds=1)
        assert _change(sim.state, play)[0] == _value(coach)
    sim = _defends(team, TAKE)
    sim.state = replace(sim.state, period=3, game_clock_seconds=1)
    assert _change(sim.state, P.DEEP_PASS_QB)[1] == pytest.approx(_value(TAKE))


def test_halftime_starts_a_new_drive_for_many_plays() -> None:
    sim = _hired(_attacks(A, MANY, game_clock_seconds=30), B, offense=MANY)
    snap(sim, "inside_run_rb", yards=1.0)
    snap(sim, "inside_run_rb", yards=1.0)
    assert sim.state.period == 2
    _drive(sim, opponent(sim.state.possession), "stop_deep_pass_dl")
    assert all(_change(sim.state, play)[0] == _value(MANY) for play in P)


# -- secrecy ----------------------------------------------------------------------------------


def _rival_defends(coach: str, *calls: str):
    sim = _hired(simulator(scheme="stop_deep_pass_s"), B, defense=coach)
    _drive(sim, B, *calls)
    return sim


def test_the_blind_estimate_has_your_coach_and_takeaways_but_never_same_call() -> None:
    repeats, fresh = (_rival_defends(SAME, first, "stop_deep_pass_dl")
                      for first in ("stop_deep_pass_s", "stop_inside_run_s"))
    for play in P:
        for sim in (repeats, fresh):
            plain = calculate_blind_play_estimate(_without_staff(sim.state), play)
            assert calculate_blind_play_estimate(sim.state, play) == plain
        assert _change(repeats.state, play)[0] == -_value(SAME)  # the real play does use it
        take = calculate_blind_play_estimate(_hired(fresh, B, defense=TAKE).state, play)
        _hired(fresh, B, defense=SAME)
        assert take.turnover_probability == pytest.approx(plain.turnover_probability + _value(TAKE))
        mine = calculate_blind_play_estimate(_hired(fresh, A, offense=MANY).state, play)
        _hired(fresh, A)
        assert mine.yards_on_success == pytest.approx(plain.yards_on_success + _value(MANY))


def test_same_call_leaves_no_trace_on_the_play_it_changed() -> None:
    """The event of a snap says nothing of a coach: only the yards differ."""
    results = []
    for coach in (SAME, TAKE):
        sim = _rival_defends(coach, "stop_deep_pass_s", "stop_deep_pass_dl")
        snap(sim, "inside_run_rb")
        results.append(last_play(sim.state))
    assert results[0].perk_activations == results[1].perk_activations == ()
    assert results[0].play_result.yards_gained == pytest.approx(
        results[1].play_result.yards_gained - _value(SAME))
    assert SAME not in repr(results[0]) and "coach" not in repr(results[0]).lower()


# -- rivals -----------------------------------------------------------------------------------


def test_every_rival_gets_a_seeded_coach_a_side() -> None:
    from src.engine.football_ai_teams import AI_TEAM_CATALOG

    offense, defense = Counter(), Counter()
    for team in AI_TEAM_CATALOG[:3]:
        built = [build_rival(5, team.team_id, week, FootballAIDifficulty.STANDARD).roster for week in (1, 1, 3)]
        assert {roster.coach_assignment for roster in built} == {rival_staff(5, team.team_id).assignment}
        assert not any(coach.name in built[0].coach.name for coach in HEAD_COACHES)
    for seed in range(20):
        for team in AI_TEAM_CATALOG:
            staff = rival_staff(seed, team.team_id)
            offense[staff.offense] += 1
            defense[staff.defense] += 1
    # Each of the eight about as often as the others (4 standard deviations of room).
    share = sum(offense.values()) / 8
    for counts in (offense, defense):
        assert len(counts) == 8 and all(abs(count - share) < 4 * share ** 0.5 for count in counts.values())


def test_the_rivals_staff_stream_leaves_its_players_alone(monkeypatch) -> None:
    from src.engine import football_ai_shop
    from src.engine.football_ai_teams import AI_TEAM_CATALOG

    team = AI_TEAM_CATALOG[0].team_id
    before = build_rival(9, team, 2, FootballAIDifficulty.STANDARD).roster
    real = football_ai_shop.random_staff
    monkeypatch.setattr(football_ai_shop, "random_staff", lambda rng: (rng.random(), real(rng))[1])
    assert dict(build_rival(9, team, 2, FootballAIDifficulty.STANDARD).roster.players) == dict(before.players)


# -- saving in the middle of a drive -----------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize("staff", (
    (MANY, SAME), ("pass_heavy", "run_wall"), ("same_play", "pass_wall"), ("star_player", "many_calls"),
    ("big_hand", "hand_raid"), ("big_saver", "wear_down"), ("fourth_down", "last_line"), (RUN, TAKE)))
def test_a_run_saved_mid_drive_continues_exactly(staff) -> None:
    controller, rng = new_controller(26), random.Random(26)
    hire(controller, *staff)
    saved = 0
    while saved < 4:
        assert step(controller, rng)
        match = controller.state.match
        if match is None or controller.state.phase.value != "match" or match.awaited_action not in (
                FootballAwaitedAction.OFFENSIVE_PLAY, FootballAwaitedAction.DEFENSIVE_SCHEME):
            continue
        if len(perk_history(match).drive_snaps(match.possession)) != 2 and saved % 2 == 0:
            continue
        saved += 1
        data = json.loads(json.dumps(controller.to_save_data()))
        copy, copy_rng = FootballGameController.from_save_data(data), random.Random()
        copy_rng.setstate(rng.getstate())
        assert tuple(c.coach_id for c in head_coaches(copy.state.match, A)) == staff
        for play in (P.INSIDE_RUN_RB, P.DEEP_PASS_QB):
            if match.current_drive_defensive_scheme is not None:
                assert (calculate_match_play_estimate(copy.state.match, play)
                        == calculate_match_play_estimate(match, play))
        for _ in range(12):
            assert step(controller, rng) == step(copy, copy_rng)
        assert copy.to_save_data() == controller.to_save_data()


def test_every_card_lead_exists_for_every_play_and_call() -> None:
    """The rules above looped over all leads of all four plays."""
    assert len({(key.family, key.lead) for key in PLAY_KEYS.values()}) == 16
    assert len({(key.family, key.lead) for key in CALL_KEYS.values()}) == 16
