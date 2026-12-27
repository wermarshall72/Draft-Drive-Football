"""The twelve head coaches of plan step 28: each rule for both teams, how they stack, their
limits, what never counts, the hands and energy they change, the offer of three a side, and
how a rival plays with each."""

from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import replace

import pytest

from src.engine.football import FootballCardCopy
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_coaches import (
    DEFENSIVE_COACHES,
    HEAD_COACHES,
    OFFENSIVE_COACHES,
    SECRET_COACHES,
    coach_for_id,
    random_offer,
)
from src.engine.football_controller import FootballGameController
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    OFFENSIVE_PLAY_FAMILIES,
    PLAY_KEYS,
    RUN_FAMILIES,
    DefensiveSchemeAction as S,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballFourthDownAction,
    FootballPosition as Pos,
    OffensivePlayAction as P,
)
from src.engine.football_estimates import calculate_blind_play_estimate, calculate_match_play_estimate
from src.engine.football_fatigue import OFFENSE_BAR_COST, match_energy
from src.engine.football_head_coaches import offense_hand_size
from src.engine.football_kicking import FIELD_GOAL_MAX_DISTANCE, field_goal_success_probability_for_team
from src.engine.football_perk_context import opponent
from src.engine.football_simulator import FootballMatchSimulator
from src.engine.football_team_builder import FootballTeamBuilder
from tests.football_run_driver import hire, new_controller, step
from tests.perk_helpers import A, B, K, ScriptedRNG, deck, last_play, match, simulator, snap, with_hand
from tests.test_football_coaches import (
    SIDES, _attacks, _change, _defends, _drive, _hired, _value, _without_staff,
)

SMALL = {"offense": deck("s:o", ("inside_run_rb", "short_pass_wr", "deep_pass_qb", "outside_run_wr") * 2, 0),
         "defense": deck("s:d", ("stop_inside_run_dl", "stop_deep_pass_s") * 3, 0)}


def _on(sim, down: int, **changes):
    """Put the drive on ``down`` (a drive only starts on 1st)."""
    sim.state = replace(sim.state, down=down, **changes)
    return sim


# -- the offer --------------------------------------------------------------------------------


def test_a_run_offers_three_different_coaches_a_side_from_its_own_seed() -> None:
    offers = [FootballTeamBuilder("Owls", seed).coach_offer for seed in range(60)]
    assert offers == [FootballTeamBuilder("Owls", seed).coach_offer for seed in range(60)]
    seen = Counter()
    for offer in offers:
        assert len(set(offer.offense)) == len(set(offer.defense)) == 3
        assert set(offer.offense) <= set(OFFENSIVE_COACHES) and set(offer.defense) <= set(DEFENSIVE_COACHES)
        seen.update(offer.coaches)
    assert set(seen) == set(HEAD_COACHES)  # all 16 from the first run on
    spread = (60 * 3 / 8 * 5 / 8) ** 0.5
    assert all(abs(count - 60 * 3 / 8) < 4 * spread for count in seen.values())
    assert random_offer(random.Random(3)) == random_offer(random.Random(3))


def test_the_offer_leaves_the_draft_stream_alone(monkeypatch) -> None:
    from src.engine import football_team_builder

    before = FootballTeamBuilder("Owls", 8)._rng.getstate()
    monkeypatch.setattr(football_team_builder, "random_offer", lambda rng: (rng.random(), random_offer(rng))[1])
    assert FootballTeamBuilder("Owls", 8)._rng.getstate() == before


# -- offense coaches --------------------------------------------------------------------------


@SIDES
def test_pass_heavy_helps_every_pass(team) -> None:
    sim = _attacks(team, "pass_heavy")
    for play in P:
        works = OFFENSIVE_PLAY_FAMILIES[play] not in RUN_FAMILIES
        assert _change(sim.state, play) == ((_value("pass_heavy") if works else 0), 0), play


@SIDES
def test_same_play_and_star_player_look_at_the_last_play_of_the_drive(team) -> None:
    for coach, matters in (("same_play", lambda key: key.family), ("star_player", lambda key: key.lead)):
        sim = _attacks(team, coach)
        assert all(_change(sim.state, play)[0] == 0 for play in P)  # a drive's first play has none
        snap(sim, "inside_run_rb", yards=3.0)
        snap(sim, "short_pass_wr", randoms=("incomplete",))  # the last play, though it gained nothing
        for play in P:
            works = matters(PLAY_KEYS[play]) is matters(PLAY_KEYS[P.SHORT_PASS_WR])
            assert _change(sim.state, play)[0] == (_value(coach) if works else 0), (coach, play)
        _drive(sim, opponent(team), "stop_deep_pass_s")  # a new drive
        assert all(_change(sim.state, play)[0] == 0 for play in P)


@SIDES
def test_big_saver_pays_for_every_six_ap_up_to_its_cap(team) -> None:
    field = "team_a_saved_ap" if team is A else "team_b_saved_ap"
    other = "team_b_saved_ap" if team is A else "team_a_saved_ap"
    coach = coach_for_id("big_saver")
    assert (coach.extra["step"], coach.value, coach.extra["cap"]) == (6, 1, 2)
    for saved in (0, 3, 5, 6, 11, 12, 40):
        sim = _attacks(team, "big_saver", **{field: saved, other: 30})
        worth = min(coach.extra["cap"], saved // coach.extra["step"] * coach.value)
        assert all(_change(sim.state, play) == (worth, 0) for play in P), saved


@SIDES
def test_fourth_down_helps_fourth_downs_and_kicks(team) -> None:
    coach = coach_for_id("fourth_down")
    for down in (1, 2, 3, 4):
        sim = _on(_attacks(team, "fourth_down"), down)
        assert all(_change(sim.state, play)[0] == (coach.value if down == 4 else 0) for play in P)
    sim = _on(_attacks(team, "fourth_down", offense_field_position=60.0), 4)
    plain = _without_staff(sim.state)
    for distance in (20.0, 45.0, FIELD_GOAL_MAX_DISTANCE):
        with_coach, without = (field_goal_success_probability_for_team(state, team, distance)
                               for state in (sim.state, plain))
        assert with_coach == pytest.approx(min(1.0, without + coach.extra["field_goal"]))
    # Never from farther than anyone may try, and never for the other team.
    assert field_goal_success_probability_for_team(sim.state, team, FIELD_GOAL_MAX_DISTANCE + 1) == 0
    assert field_goal_success_probability_for_team(sim.state, opponent(team), 45.0) == (
        field_goal_success_probability_for_team(plain, opponent(team), 45.0))


@SIDES
def test_fourth_down_punts_go_farther(team) -> None:
    spots = []
    for coach in ("fourth_down", "run_heavy"):
        sim = _on(_attacks(team, coach, offense_field_position=20.0), 4,
                  awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
        sim.rng = ScriptedRNG()
        sim.resolve_fourth_down(FootballFourthDownAction.PUNT)
        spots.append(sim.state.offense_field_position)
        assert sim.state.possession is opponent(team)
    assert spots[1] - spots[0] == pytest.approx(coach_for_id("fourth_down").extra["punt"])


# -- defense coaches --------------------------------------------------------------------------


@SIDES
def test_run_wall_and_pass_wall_work_whatever_the_call(team) -> None:
    for coach, run in (("run_wall", True), ("pass_wall", False)):
        for scheme in ("stop_inside_run_dl", "stop_deep_pass_s"):
            sim = _defends(team, coach, scheme=scheme)
            for play in P:
                works = (OFFENSIVE_PLAY_FAMILIES[play] in RUN_FAMILIES) is run
                assert _change(sim.state, play) == ((-_value(coach) if works else 0), 0)
            assert _change(replace(sim.state, possession=team), P.DEEP_PASS_QB)[0] == 0


@SIDES
def test_many_calls_needs_a_different_play_than_the_last_defensive_drive(team) -> None:
    sim = _defends(team, "many_calls")
    assert _change(sim.state, P.INSIDE_RUN_RB) == (0, 0)  # the first drive doesn't count
    for last in ("stop_deep_pass_cb", "stop_short_pass_dl", "stop_inside_run_dl"):
        sim = _defends(team, "many_calls")
        _drive(sim, team, last, "stop_deep_pass_dl")
        works = DEFENSIVE_SCHEME_FAMILIES[S(last)] is not DEFENSIVE_SCHEME_FAMILIES[S.STOP_DEEP_PASS_DL]
        assert all(_change(sim.state, play) == ((-_value("many_calls") if works else 0), 0) for play in P)


@SIDES
def test_last_line_works_inside_the_defenses_thirty(team) -> None:
    for spot, works in ((40.0, False), (69.9, False), (70.0, True), (95.0, True)):
        sim = _defends(team, "last_line", offense_field_position=spot)
        for play in P:
            assert _change(sim.state, play)[0] == pytest.approx(-_value("last_line") if works else 0), spot


@SIDES
def test_wear_down_costs_every_lead_a_full_bar_more(team) -> None:
    offense = opponent(team)

    def left(*perks, position=Pos.RB, play="inside_run_rb", scheme="stop_deep_pass_dl", coach="wear_down",
             mine=()) -> float:
        sim = simulator(perks if team is A else mine, mine if team is A else perks, offense=offense, scheme=scheme)
        _hired(sim, team, defense=coach)
        snap(sim, play, yards=2.0)
        return match_energy(sim.state)[offense, position]

    plain, extra = left(coach="takeaways"), _value("wear_down")
    assert left() == plain - extra
    assert left(position=Pos.WR, play="short_pass_wr") == plain - extra  # whoever leads
    bruiser = (Pos.D_LINE, K.BRUISER)
    assert left(bruiser) == left(bruiser, coach="takeaways") - extra < plain - extra  # it adds to Bruiser
    assert left(mine=((Pos.RB, K.IRON_MAN),)) == left(mine=((Pos.RB, K.IRON_MAN),), coach="takeaways")


def test_wear_down_never_touches_its_own_team_or_the_other_players() -> None:
    sim = _hired(simulator(scheme="stop_deep_pass_dl"), B, defense="wear_down")
    snap(sim, "inside_run_rb", yards=2.0)
    energy = match_energy(sim.state)
    plain = match_energy(_without_staff(sim.state))
    assert {key for key in energy if energy[key] != plain[key]} == {(A, Pos.RB)}
    assert plain[A, Pos.RB] - energy[A, Pos.RB] == _value("wear_down") and OFFENSE_BAR_COST == 1


# -- hands ------------------------------------------------------------------------------------


def _staffed(mine=("run_heavy", "takeaways"), rival=("run_heavy", "takeaways"), **overrides):
    state = match(a_decks=SMALL, b_decks=SMALL, **overrides)
    fresh = {f"team_{side}_{kind}_deck": type(state.team_a_offense_deck)(SMALL[kind].owned)
             for side in "ab" for kind in SMALL}
    for side, staff in (("a", mine), ("b", rival)):
        fresh[f"team_{side}"] = replace(getattr(state, f"team_{side}"),
                                        coach_assignment=type(_hired(simulator(), A, *staff).state.team_a.coach_assignment)(*staff))
    return FootballMatchSimulator(replace(state, **fresh))


def _hands(sim) -> tuple[int, int, int, int]:
    return tuple(len(getattr(sim.state, f"team_{side}_{kind}_deck").hand) for side in "ab"
                 for kind in ("offense", "defense"))


def test_big_hand_and_hand_raid_change_only_the_offense_hand_dealt() -> None:
    big, raid = ("big_hand", "takeaways"), ("run_heavy", "hand_raid")
    assert _hands(_staffed()) == (3, 2, 3, 2)
    assert _hands(_staffed(big)) == (4, 2, 3, 2)
    assert _hands(_staffed(rival=big)) == (3, 2, 4, 2)
    assert _hands(_staffed(raid)) == (3, 2, 2, 2)
    assert _hands(_staffed(rival=raid)) == (2, 2, 3, 2)
    assert _hands(_staffed(big, raid)) == (3, 2, 3, 2)  # they cancel out


@SIDES
def test_a_hand_is_dealt_and_trimmed_to_its_size_and_never_below_one(team, monkeypatch) -> None:
    for coaches, size in ((("big_hand", None), 4), ((None, "hand_raid"), 2)):
        mine, theirs = coaches
        staff = ((mine or "run_heavy"), "takeaways"), ("run_heavy", theirs or "takeaways")
        sim = _staffed(*(staff if team is A else staff[::-1]))
        assert offense_hand_size(sim.state, team) == size
        with_hand(sim, team, ("inside_run_rb",) * 6)
        sim._normalize_hand(team, offensive=True)
        field = f"{team.value}_offense_deck"
        assert len(getattr(sim.state, field).hand) == size
        sim._reset_all_decks()  # halftime and overtime
        assert len(getattr(sim.state, field).hand) == size
    raid = coach_for_id("hand_raid")
    monkeypatch.setattr("src.engine.football_head_coaches.coaches_for_assignment",
                        lambda _staff: (None, replace(raid, value=9)))
    assert offense_hand_size(sim.state, team) == 1


# -- what counts, and what doesn't --------------------------------------------------------------


@SIDES
def test_the_real_play_gains_what_the_estimate_says(team) -> None:
    """Completed plays only: nothing is added to an incompletion or a turnover."""
    cases = [(_attacks, coach, coach_play, {}) for coach, coach_play in (
        ("pass_heavy", "short_pass_wr"), ("big_saver", "short_pass_wr"))]
    cases += [(_attacks, "fourth_down", "short_pass_wr", {"down": 4})]
    cases += [(_defends, coach, play, extra) for coach, play, extra in (
        ("run_wall", "inside_run_rb", {}), ("pass_wall", "short_pass_wr", {}),
        ("last_line", "short_pass_wr", {"offense_field_position": 75.0}))]
    saved = {"team_a_saved_ap": 9, "team_b_saved_ap": 9}
    for build, coach, play, extra in cases:
        for roll in (None, "turnover", "incomplete") if "pass" in play else (None,):
            down = extra.get("down", 1)
            place = {name: value for name, value in extra.items() if name != "down"}
            sims = [_on(build(team, coach, **saved, **place), down) for _ in range(2)]
            sims[1].state = _without_staff(sims[1].state)
            sign = _change(sims[0].state, P(play))[0]
            assert sign != 0, coach
            yards = []
            for sim in sims:
                with_hand(sim, sim.state.possession, (play,))
                if roll is None:
                    sim.rng = ScriptedRNG()
                    sim.resolve_offensive_play(P(play))
                else:
                    snap(sim, play, randoms=(roll,))
                yards.append(last_play(sim.state).play_result.yards_gained)
            assert yards[0] - yards[1] == pytest.approx(sign if roll is None else 0), (coach, roll)


@SIDES
@pytest.mark.parametrize("coach", [c.coach_id for c in HEAD_COACHES])
def test_no_coach_changes_a_two_point_try(team, coach) -> None:
    offense = coach_for_id(coach) in OFFENSIVE_COACHES
    build = _attacks if offense else _defends
    sim = build(team, coach, offense_field_position=90.0, team_a_saved_ap=9, team_b_saved_ap=9)
    if not offense:
        for last in ("stop_deep_pass_s", "stop_inside_run_dl"):
            _drive(sim, team, last, "stop_deep_pass_dl")
            assert all(_change(sim.state, play, is_conversion=True) == (0, 0) for play in P)
    else:
        snap(sim, "inside_run_rb", yards=0.5)
        _on(sim, 4)
        for play in P:
            assert _change(replace(sim.state, possession=team), play, is_conversion=True) == (0, 0)


def test_a_play_a_challenge_reverses_was_never_the_last_play() -> None:
    for coach, repeat in (("same_play", P.INSIDE_RUN_WR), ("star_player", P.DEEP_PASS_RB)):
        sim = _attacks(A, coach)
        card = FootballCardCopy("bonus:challenge", FootballBonusCardAction.CHALLENGE.value)
        cards = sim.state.team_a_offense_deck
        sim.state = replace(sim.state, team_a_offense_deck=replace(
            cards, owned=cards.owned + (card,), hand=cards.hand + (card,)))
        snap(sim, "inside_run_rb", randoms=("turnover",))
        sim.rng = ScriptedRNG()
        sim.resolve_bonus_card(card.copy_id)
        assert sim.state.possession is A
        assert _change(sim.state, repeat)[0] == 0


@SIDES
@pytest.mark.parametrize("period", (2, 3))
def test_the_new_coaches_after_halftime_and_in_overtime(team, period) -> None:
    clock = 900 if period == 2 else 1
    sim = _defends(team, "many_calls")
    _drive(sim, team, "stop_inside_run_dl")
    sim.state = replace(sim.state, period=period, game_clock_seconds=clock)
    _drive(sim, team, "stop_deep_pass_dl")  # the last call is remembered through both
    assert _change(sim.state, P.INSIDE_RUN_RB)[0] == -_value("many_calls")
    for coach in ("same_play", "star_player"):
        sim = _attacks(team, coach)
        sim.state = replace(sim.state, period=period, game_clock_seconds=clock)
        snap(sim, "inside_run_rb", yards=2.0)
        assert _change(sim.state, P.INSIDE_RUN_RB)[0] == _value(coach)
    for coach, play in (("pass_heavy", P.DEEP_PASS_QB), ("run_wall", P.INSIDE_RUN_RB), ("pass_wall", P.DEEP_PASS_QB)):
        sim = (_attacks if coach == "pass_heavy" else _defends)(team, coach)
        sim.state = replace(sim.state, period=period, game_clock_seconds=clock)
        assert abs(_change(sim.state, play)[0]) == _value(coach)


def test_two_coaches_and_a_perk_add_up() -> None:
    sim = _hired(_attacks(A, "pass_heavy", (Pos.WR, K.SKY_HIGH), offense_field_position=75.0), B, defense="last_line")
    assert _change(sim.state, P.SHORT_PASS_WR)[0] == pytest.approx(_value("pass_heavy") - _value("last_line"))
    # Many small bonuses never lift a stopped play above the engine's own yardage limits.
    assert calculate_match_play_estimate(sim.state, P.SHORT_PASS_WR).yards_on_success >= 0


# -- secrecy ------------------------------------------------------------------------------------


@pytest.mark.slow
def test_only_the_two_secret_coaches_are_missing_from_the_blind_estimate() -> None:
    assert {kind.value for kind in SECRET_COACHES} == {"same_call", "many_calls"}
    for coach in DEFENSIVE_COACHES:
        for first in ("stop_deep_pass_s", "stop_inside_run_s"):
            sim = _hired(simulator(scheme="stop_deep_pass_s", offense_field_position=75.0), B, defense=coach.coach_id)
            _drive(sim, B, first, "stop_deep_pass_dl")
            for play in P:
                blind = calculate_blind_play_estimate(sim.state, play)
                plain = calculate_blind_play_estimate(_without_staff(sim.state), play)
                real = _change(sim.state, play)
                told = (round(blind.yards_on_success - plain.yards_on_success, 6),
                        round(blind.turnover_probability - plain.turnover_probability, 6))
                assert told == ((0, 0) if coach.secret else real), (coach.coach_id, play)


# -- how a rival plays with each coach -------------------------------------------------------------


def _ai(seed: int, difficulty=FootballAIDifficulty.HARD) -> FootballAI:
    return FootballAI(B, difficulty, seed)


@pytest.mark.parametrize("difficulty", tuple(FootballAIDifficulty))
def test_a_rival_leans_to_the_calls_its_secret_coach_rewards(difficulty) -> None:
    """More than with a coach that rewards none, and never always: it must not be readable."""
    def repeats(coach: str) -> int:
        sim = _hired(simulator(scheme=None), B, defense=coach)
        _drive(sim, B, "stop_deep_pass_s")
        with_hand(sim, B, ("stop_deep_pass_dl", "stop_inside_run_dl"), offensive=False)
        sim.state = replace(sim.state, current_drive_defensive_scheme=None, possession=A,
                            awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME)
        chosen = []
        for seed in range(150):
            chosen.append(_ai(seed, difficulty).choose_action(sim.state) is S.STOP_DEEP_PASS_DL)
        return sum(chosen)

    same, other, many = (repeats(coach) for coach in ("same_call", "takeaways", "many_calls"))
    assert many < other < same and 0 < many and same < 150


@pytest.mark.parametrize("difficulty", tuple(FootballAIDifficulty))
@pytest.mark.parametrize(("coach", "liked"), (
    ("run_heavy", "inside_run_wr"), ("pass_heavy", "short_pass_qb"),
    ("same_play", "inside_run_wr"), ("star_player", "short_pass_rb"),
))
def test_a_rival_leans_to_the_plays_its_offense_coach_rewards(difficulty, coach, liked) -> None:
    """After an inside run by its RB, from a hand with one play the coach rewards."""
    hand = {"run_heavy": ("inside_run_wr", "short_pass_qb"), "pass_heavy": ("inside_run_wr", "short_pass_qb"),
            "same_play": ("inside_run_wr", "outside_run_ol"), "star_player": ("short_pass_rb", "short_pass_qb")}[coach]

    def picked(staff) -> int:
        sim = _hired(simulator(offense=B, scheme="stop_deep_pass_s"), B, offense=staff)
        snap(sim, "inside_run_rb", yards=4.0)
        with_hand(sim, B, hand)
        return sum(_ai(seed, difficulty).choose_action(sim.state).value == liked for seed in range(60))

    assert picked(coach) > 0 and picked(coach) >= picked("big_hand")


@pytest.mark.parametrize("difficulty", (FootballAIDifficulty.STANDARD, FootballAIDifficulty.HARD))
def test_a_fourth_down_rival_goes_for_it_a_little_more(difficulty) -> None:
    def choice(coach, to_go, spot):
        sim = _hired(simulator(offense=B, scheme="stop_deep_pass_s", offense_field_position=spot), B, offense=coach)
        _on(sim, 4, yards_to_go=to_go, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
        return _ai(1, difficulty).choose_action(sim.state)

    go = FootballFourthDownAction.GO_FOR_IT
    assert choice("fourth_down", 4.0, 45.0) is go and choice("run_heavy", 4.0, 45.0) is not go
    assert choice("fourth_down", 9.0, 45.0) is not go and choice("fourth_down", 4.0, 20.0) is not go


@pytest.mark.parametrize("difficulty", tuple(FootballAIDifficulty))
@pytest.mark.parametrize("size", (1, 2, 4))
def test_a_rival_plays_any_size_of_hand(difficulty, size) -> None:
    hand = ("inside_run_rb", "short_pass_wr", "deep_pass_qb", "outside_run_wr")[:size]
    sim = simulator(offense=B, scheme="stop_deep_pass_s")
    with_hand(sim, B, hand)
    assert _ai(2, difficulty).choose_action(sim.state).value in hand


# -- whole seasons ----------------------------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize("difficulty", tuple(FootballAIDifficulty))
@pytest.mark.parametrize("part", range(4))
def test_seasons_with_every_coach_reload_and_go_on_exactly(difficulty, part) -> None:
    """Eight seasons on each difficulty hire all 16 coaches between them. Each run is saved and
    reloaded at points all along it; every copy continues exactly like the run itself."""
    for index in (part, part + 4):
        staff = OFFENSIVE_COACHES[index], DEFENSIVE_COACHES[(index * 3 + 1) % 8]
        controller, rng = new_controller(280 + index, difficulty), random.Random(index)
        hire(controller, *(coach.coach_id for coach in staff))
        steps, copy, copy_rng = 0, None, random.Random()
        while True:
            if steps % 60 == 0:  # the copy so far must match; then start another from a save
                data = json.loads(json.dumps(controller.to_save_data()))
                assert copy is None or json.loads(json.dumps(copy.to_save_data())) == data
                copy = FootballGameController.from_save_data(data)
                copy_rng.setstate(rng.getstate())
            going = step(controller, rng)
            assert step(copy, copy_rng) == going
            if not going:
                break
            steps += 1
        assert steps > 60 and controller.state.phase is copy.state.phase
        assert controller.state.selected_coach_pair.offense is staff[0]
        assert controller.to_save_data() == copy.to_save_data()


def test_the_seasons_above_hire_all_sixteen() -> None:
    assert {(index * 3 + 1) % 8 for index in range(8)} == set(range(8))
