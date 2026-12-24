"""Plan step 29, part 2: the 17 strategy coaches and the 8 card versions. Each rule for both
teams, how they stack, their limits, what never counts, and what stays secret."""

from __future__ import annotations

import json
import random
from dataclasses import replace

import pytest

from src.engine.football import FootballCardCopy, FootballMatchState
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import FootballAIShopPolicy, _TeamValues
from src.engine.football_coach_effects import SECRET_COACH_KINDS, coach_upgrades
from src.engine.football_controller import FootballGameController
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    OFFENSIVE_PLAY_FAMILIES,
    PASS_FAMILIES,
    RUN_FAMILIES,
    DefensiveSchemeAction as S,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCardEffect as E,
    FootballPosition as Pos,
    FootballTeamSide,
    OffensivePlayAction as P,
)
from src.engine.football_estimates import calculate_blind_play_estimate, calculate_match_play_estimate
from src.engine.football_fatigue import OFFENSE_BAR_COST, team_energy
from src.engine.football_perk_context import opponent
from src.engine.football_roster import MAX_BIG_PLAY
from src.engine.football_rules import (
    MAX_ALLOWED_FIRST_DOWN_YARDS,
    MAX_CALL_STREAK_YARDS,
    MAX_CALL_VARIETY_YARDS,
    MAX_HAND_COUNT_YARDS,
    MAX_RUN_STREAK_YARDS,
)
from src.engine.football_rules import MIN_PLAY_YARDAGE
from src.engine.football_run_state import FootballHumanDecision
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG
from src.engine.football_shop_models import FootballShopSection
from tests.football_run_driver import new_controller, step
from tests.perk_helpers import (
    A, B, K, ScriptedRNG, ensure_in_hand, last_play, result_roll, roster, simulator, snap, with_hand,
)
from tests.test_football_coaches import _drive, _hired

COACHES = {card.card_id: card for card in COACH_UPGRADE_CATALOG}
NEW_COACHES = [card.card_id for card in COACH_UPGRADE_CATALOG][21:]
OFFENSE, DEFENSE = NEW_COACHES[:7], NEW_COACHES[7:]
SECRET = ("film_loop", "disguise")
SIDES = pytest.mark.parametrize("team", (A, B), ids=("home", "away"))
PLAIN = [play for play in P if OFFENSIVE_PLAY_CATALOG[play.value].effect is None]
RUNS = [play for play in PLAIN if OFFENSIVE_PLAY_FAMILIES[play] in RUN_FAMILIES]
PASSES = [play for play in PLAIN if OFFENSIVE_PLAY_FAMILIES[play] in PASS_FAMILIES]


def _own(sim, team, *ids: str):
    """Give ``team`` these assistant coaches."""
    sim.state = replace(sim.state, **{f"{team.value}_coach_upgrades": tuple(
        COACHES[card_id].coach_upgrade_effect for card_id in ids)})
    return sim


def _attack(team, *ids, scheme="stop_deep_pass_s", **overrides):
    return _own(simulator(offense=team, scheme=scheme, **overrides), team, *ids)


def _defend(team, *ids, scheme="stop_deep_pass_dl", **overrides):
    return _own(simulator(offense=opponent(team), scheme=scheme, **overrides), team, *ids)


def size(card_id: str) -> float:
    """A coach's magnitude, tuned in docs/shop-build-balance.md."""
    return COACHES[card_id].coach_upgrade_effect.magnitude


def _bare(state: FootballMatchState) -> FootballMatchState:
    return replace(state, team_a_coach_upgrades=(), team_b_coach_upgrades=())


def _yards(state, play, **options) -> float:
    """The yards the coaches add to a gain of the real play."""
    real = calculate_match_play_estimate(state, P(play), **options)
    return round(real.yards_on_success - calculate_match_play_estimate(
        _bare(state), P(play), **options).yards_on_success, 6)


def _everything(estimate) -> tuple:
    return tuple(round(value, 9) for value in (
        estimate.yards_on_success, estimate.turnover_probability, estimate.loss_probability,
        estimate.incomplete_probability, estimate.breakaway_probability, estimate.expected_yards))


def _again(sim, play, **changes):
    """Play ``play`` for a small gain from a fresh down, staying on the same drive."""
    snap(sim, play, yards=2.0)
    sim.state = replace(sim.state, down=1, yards_to_go=10.0, **changes)


# -- the catalogs -----------------------------------------------------------------------------


def test_seventeen_coaches_and_eight_versions() -> None:
    assert len(OFFENSE) == 7 and len(DEFENSE) == 10
    assert {COACHES[card_id].coach_upgrade_effect.kind for card_id in SECRET} == SECRET_COACH_KINDS
    for effect in (E.COPIES, E.NEW_PLAY, E.SAME_LEAD, E.DRAWS):
        assert sum(item.effect is effect for item in OFFENSIVE_PLAY_CATALOG.values()) == 16
    for effect in (E.BALL_HUNTER, E.SAME_CALL, E.NEW_CALL, E.GOAL_LINE):
        assert sum(item.effect is effect for item in DEFENSIVE_SCHEME_CATALOG.values()) == 16


# -- the offense's coaches --------------------------------------------------------------------


@SIDES
def test_ground_game_counts_the_runs_just_before_this_one(team) -> None:
    sim = _attack(team, "ground_game")
    assert _yards(sim.state, "inside_run_rb") == 0
    for index, play in enumerate(("inside_run_rb", "outside_run_wr", "inside_run_ol", "inside_run_qb")):
        _again(sim, play)
        assert _yards(sim.state, "outside_run_rb") == min(MAX_RUN_STREAK_YARDS, size("ground_game") * (index + 1))
        assert _yards(sim.state, "deep_pass_wr") == 0
    _again(sim, "short_pass_wr")
    assert _yards(sim.state, "inside_run_rb") == 0  # the pass broke the row


@SIDES
def test_air_show_needs_a_completed_pass_just_before(team) -> None:
    sim = _attack(team, "air_show")
    assert _yards(sim.state, "short_pass_wr") == 0
    _again(sim, "deep_pass_qb")
    assert (_yards(sim.state, "short_pass_wr"), _yards(sim.state, "inside_run_rb")) == (size("air_show"), 0)
    _again(sim, "inside_run_rb")
    assert _yards(sim.state, "short_pass_wr") == 0
    for miss in ("incomplete", "loss"):  # a sack is no completed pass either
        sim = _attack(team, "air_show", offense_field_position=50.0)
        snap(sim, "deep_pass_wr", randoms=(miss,))
        assert _yards(sim.state, "short_pass_wr") == 0, miss


@SIDES
@pytest.mark.parametrize(("coach", "plays", "others"), (("open_field", RUNS, PASSES), ("bombs_away", PASSES, RUNS)))
def test_big_play_coaches_work_like_a_higher_stat(team, coach, plays, others) -> None:
    sim = _attack(team, coach)
    bare = _bare(sim.state)
    lead = {team.value: replace(getattr(bare, team.value), players={
        position: replace(player, big_play=player.big_play + size(coach))
        for position, player in getattr(bare, team.value).players.items()})}
    better = replace(bare, **lead)
    for play in plays:
        assert calculate_match_play_estimate(sim.state, play) == calculate_match_play_estimate(better, play)
        assert calculate_match_play_estimate(sim.state, play) != calculate_match_play_estimate(bare, play)
    for play in others:
        assert calculate_match_play_estimate(sim.state, play) == calculate_match_play_estimate(bare, play)
    # The stat's own limit holds: at the top it adds nothing.
    top = replace(sim.state, **{team.value: replace(getattr(bare, team.value), players={
        position: replace(player, big_play=MAX_BIG_PLAY)
        for position, player in getattr(bare, team.value).players.items()})})
    assert calculate_match_play_estimate(top, plays[0]) == calculate_match_play_estimate(_bare(top), plays[0])


@SIDES
def test_run_it_back_makes_a_repeat_free_whoever_leads_it(team) -> None:
    sim = _attack(team, "run_it_back")
    for play, lead, cost in (("inside_run_rb", Pos.RB, OFFENSE_BAR_COST), ("inside_run_wr", Pos.WR, 0),
                             ("outside_run_wr", Pos.WR, OFFENSE_BAR_COST), ("outside_run_wr", Pos.WR, 0)):
        before = team_energy(sim.state, team)[lead]
        snap(sim, play, yards=1.0)
        sim.state = replace(sim.state, down=2)
        after = team_energy(sim.state, team)[lead]
        plain = team_energy(_bare(sim.state), team)[lead]
        assert after >= plain and (before - after <= 0) is (cost == 0), play
    # The next drive starts over, and the other team's plays still cost.
    other = simulator(offense=opponent(team), scheme="stop_deep_pass_s")
    _own(other, team, "run_it_back")
    snap(other, "inside_run_rb", yards=1.0)
    snap(other, "inside_run_rb", yards=1.0)
    assert team_energy(other.state, opponent(team)) == team_energy(_bare(other.state), opponent(team))


@SIDES
def test_run_it_back_beats_what_wears_a_lead_down(team) -> None:
    sim = _hired(_attack(team, "run_it_back"), opponent(team), defense="wear_down")
    snap(sim, "inside_run_rb", yards=1.0)
    tired = team_energy(sim.state, team)[Pos.RB]
    snap(sim, "inside_run_rb", yards=1.0)
    assert team_energy(sim.state, team)[Pos.RB] >= tired


@SIDES
def test_star_treatment_needs_five_owned_cards_of_one_lead(team) -> None:
    for count, power in ((4, 0), (5, 5), (6, 5)):
        sim = _attack(team, "star_treatment")
        field = f"{team.value}_offense_deck"
        cards = ("inside_run_rb", "short_pass_rb_red_zone", "deep_pass_rb", "outside_run_rb", "inside_run_rb_copies",
                 "inside_run_rb")[:count]
        with_hand(sim, team, (*cards, "deep_pass_wr"))
        now = getattr(sim.state, field)
        sim.state = replace(sim.state, **{field: replace(now, owned=now.hand, draw_pile=(), discard_pile=())})
        real, plain = (calculate_match_play_estimate(state, P("inside_run_rb")).matchup.offense
                       for state in (sim.state, _bare(sim.state)))
        assert real - plain == pytest.approx(power)
        real, plain = (calculate_match_play_estimate(state, P("deep_pass_wr")).matchup.offense
                       for state in (sim.state, _bare(sim.state)))
        assert real == plain


@SIDES
def test_card_counter_counts_the_hand_with_the_play_in_it(team) -> None:
    for cards, extra in ((1, 0), (3, 0), (4, 1), (5, 2), (6, 3), (8, 3)):
        sim = _attack(team, "card_counter")
        with_hand(sim, team, (["inside_run_rb", "deep_pass_wr", "short_pass_wr", "bonus:breather"][:min(4, cards)]
                              + ["outside_run_wr"] * (cards - 4)))
        assert _yards(sim.state, "inside_run_rb") == min(MAX_HAND_COUNT_YARDS, size("card_counter") * extra), cards


# -- the defense's coaches ---------------------------------------------------------------------


@SIDES
@pytest.mark.parametrize(("coach", "plays", "field"), (
    ("run_stuffers", RUNS, "loss_probability"), ("pass_blanket", PASSES, "incomplete_probability")))
def test_run_stuffers_and_pass_blanket_add_their_points(team, coach, plays, field) -> None:
    sim = _defend(team, coach)
    step_size = COACHES[coach].coach_upgrade_effect.magnitude
    for play in PLAIN:
        real, plain = (calculate_match_play_estimate(state, play) for state in (sim.state, _bare(sim.state)))
        assert getattr(real, field) - getattr(plain, field) == pytest.approx(step_size if play in plays else 0)
        assert real.turnover_probability == plain.turnover_probability


@SIDES
@pytest.mark.parametrize(("coach", "plays"), (("run_blitz", RUNS), ("pass_rush", PASSES)))
def test_run_blitz_and_pass_rush_wreck_more_plays(team, coach, plays) -> None:
    sim = _defend(team, coach)
    for play in PLAIN:
        real, plain = (calculate_match_play_estimate(state, play) for state in (sim.state, _bare(sim.state)))
        if play in plays:
            assert real.loss_probability > plain.loss_probability
            assert real.turnover_probability > plain.turnover_probability
            assert real.loss_probability - plain.loss_probability > (
                real.turnover_probability - plain.turnover_probability)
        else:
            assert real == plain


@SIDES
def test_film_loop_counts_the_same_call_in_a_row(team) -> None:
    sim = _defend(team, "film_loop", scheme=None)
    size = COACHES["film_loop"].coach_upgrade_effect.magnitude
    for index in range(5):
        _drive(sim, team, "stop_deep_pass_s" if index % 2 else "stop_deep_pass_dl")  # any lead
        assert _yards(sim.state, "inside_run_rb") == -min(MAX_CALL_STREAK_YARDS, size * index)
    _drive(sim, team, "stop_inside_run_dl")
    assert _yards(sim.state, "inside_run_rb") == 0
    _drive(sim, team, "stop_deep_pass_dl")
    assert _yards(sim.state, "inside_run_rb") == 0  # the row was broken


@SIDES
def test_disguise_counts_different_plays_stopped_before_this_drive(team) -> None:
    sim = _defend(team, "disguise", scheme=None)
    size = COACHES["disguise"].coach_upgrade_effect.magnitude
    for call, seen in (("stop_deep_pass_dl", 0), ("stop_deep_pass_s", 1), ("stop_inside_run_dl", 1),
                       ("stop_short_pass_lb", 2), ("stop_outside_run_cb", 3), ("stop_outside_run_s", 4)):
        _drive(sim, team, call)
        assert _yards(sim.state, "inside_run_rb") == pytest.approx(-min(MAX_CALL_VARIETY_YARDS, size * seen)), call


@SIDES
def test_hards_change_of_call_replaces_the_drives_call(team) -> None:
    sim = _own(simulator(offense=opponent(team), scheme=None), team, "film_loop")
    size = COACHES["film_loop"].coach_upgrade_effect.magnitude
    _drive(sim, team, "stop_deep_pass_dl", "stop_inside_run_dl")
    ensure_in_hand(sim, team, "stop_deep_pass_s", offensive=False)
    sim.state = replace(sim.state, yards_to_go=1.0)
    snap(sim, "inside_run_rb", yards=4.0)  # a first down
    assert _yards(sim.state, "inside_run_rb") == 0
    hand = getattr(sim.state, f"{team.value}_defense_deck").hand
    sim.reset_defense(next(card.copy_id for card in hand if card.card_id == "stop_deep_pass_s"))
    assert _yards(sim.state, "inside_run_rb") == -size  # the drive before stopped a deep pass
    _drive(sim, team, "stop_deep_pass_dl")
    assert _yards(sim.state, "inside_run_rb") == -2 * size


@SIDES
def test_takeaway_spark_lasts_the_drive_a_takeaway_starts(team) -> None:
    sim = _defend(team, "takeaway_spark")
    snap(sim, "deep_pass_wr", randoms=("turnover",))
    assert sim.state.possession is team
    ensure_in_hand(sim, opponent(team), "stop_deep_pass_dl", offensive=False)
    sim.select_defensive_scheme(S.STOP_DEEP_PASS_DL)
    for _ in range(2):
        assert _yards(sim.state, "short_pass_wr") == _yards(sim.state, "inside_run_rb") == size("takeaway_spark")
        _again(sim, "inside_run_rb")
    _drive(sim, team, "stop_deep_pass_dl")  # the rival's drive, then an ordinary one of its own
    assert _yards(sim.state, "short_pass_wr") == 0
    _drive(sim, opponent(team), "stop_deep_pass_dl")
    assert _yards(sim.state, "short_pass_wr") == 0


@SIDES
def test_takeaway_spark_needs_a_takeaway(team) -> None:
    sim = _defend(team, "takeaway_spark")
    sim.state = replace(sim.state, down=4, yards_to_go=9.0)
    snap(sim, "inside_run_rb", yards=1.0)  # over on downs
    assert sim.state.possession is team
    ensure_in_hand(sim, opponent(team), "stop_deep_pass_dl", offensive=False)
    sim.select_defensive_scheme(S.STOP_DEEP_PASS_DL)
    assert _yards(sim.state, "short_pass_wr") == 0


@SIDES
def test_empty_hands_counts_the_cards_below_three(team) -> None:
    for size in range(1, 5):
        sim = _defend(team, "empty_hands")
        with_hand(sim, opponent(team), ["inside_run_rb", "deep_pass_wr", "short_pass_wr", "deep_pass_qb"][:size])
        each = COACHES["empty_hands"].coach_upgrade_effect.magnitude
        assert _yards(sim.state, "inside_run_rb") == -each * max(0, 3 - size)


@SIDES
def test_heavy_legs_needs_a_tired_lead(team) -> None:
    sim = _defend(team, "heavy_legs")
    size = COACHES["heavy_legs"].coach_upgrade_effect.magnitude
    assert _yards(sim.state, "inside_run_rb") == 0
    for _ in range(3):
        _again(sim, "inside_run_rb")
    assert (_yards(sim.state, "inside_run_rb"), _yards(sim.state, "inside_run_wr")) == (-size, 0)


@SIDES
def test_bend_dont_break_counts_this_drives_first_downs(team) -> None:
    sim = _defend(team, "bend_dont_break", offense_field_position=10.0)
    for index in range(5):
        assert _yards(sim.state, "short_pass_wr") == -min(MAX_ALLOWED_FIRST_DOWN_YARDS, size("bend_dont_break") * index)
        snap(sim, "inside_run_rb", yards=11.0)
    _drive(sim, team, "stop_deep_pass_dl")
    assert _yards(sim.state, "short_pass_wr") == 0


# -- the versions -----------------------------------------------------------------------------


def _version(sim, play: str, side_card: str) -> tuple:
    """What a version adds to its plain card: (yards, turnover chance)."""
    real, plain = (calculate_match_play_estimate(sim.state, P(card)) for card in (side_card, play))
    return round(real.yards_on_success - plain.yards_on_success, 6)


@SIDES
def test_copies_counts_every_owned_card_of_the_play(team) -> None:
    for count, yards in ((0, 0), (2, 0), (3, 1), (6, 1), (7, 2), (11, 3), (15, 3)):
        sim = _attack(team)
        with_hand(sim, team, ["deep_pass_wr_copies", *["deep_pass_rb_red_zone"] * count, "inside_run_rb"])
        field = f"{team.value}_offense_deck"
        now = getattr(sim.state, field)
        sim.state = replace(sim.state, **{field: replace(now, owned=now.hand, draw_pile=(), discard_pile=())})
        assert _version(sim, "deep_pass_wr", "deep_pass_wr_copies") == yards, count


@SIDES
def test_new_play_and_same_lead_look_at_this_drive(team) -> None:
    sim = _attack(team)
    assert _version(sim, "inside_run_rb", "inside_run_rb_new_play") == 3
    assert _version(sim, "inside_run_rb", "inside_run_rb_same_lead") == 0
    _again(sim, "inside_run_wr")
    assert _version(sim, "inside_run_rb", "inside_run_rb_new_play") == 0
    assert _version(sim, "deep_pass_rb", "deep_pass_rb_new_play") == 3
    assert _version(sim, "deep_pass_wr", "deep_pass_wr_same_lead") == 3
    assert _version(sim, "deep_pass_rb", "deep_pass_rb_same_lead") == 0
    _again(sim, "short_pass_rb")
    assert _version(sim, "deep_pass_wr", "deep_pass_wr_same_lead") == 0  # only the last play
    _drive(sim, opponent(team), "stop_deep_pass_dl")
    assert _version(sim, "inside_run_rb", "inside_run_rb_new_play") == 3
    assert _version(sim, "deep_pass_rb", "deep_pass_rb_same_lead") == 0


@SIDES
def test_draws_draws_for_a_first_down_but_not_a_touchdown(team) -> None:
    for perks, gain, spot, drawn in (((), 11.0, 40.0, 1), ((), 3.0, 40.0, 0), ((), 60.0, 95.0, 0),
                                     (((Pos.RB, K.SPARK_PLUG),), 11.0, 40.0, 2)):
        hands = []
        for card in ("inside_run_rb", "inside_run_rb_draws"):
            sim = simulator(perks if team is A else (), perks if team is B else (), offense=team,
                            scheme="stop_deep_pass_s", offense_field_position=spot)
            with_hand(sim, team, (card, "deep_pass_wr"))
            snap(sim, card, yards=gain)
            hands.append(len(getattr(sim.state, f"{team.value}_offense_deck").hand))
        extra = drawn - (1 if perks else 0)
        assert hands[1] - hands[0] == extra, (perks, gain)


def _call_effect(team, card: str, *before, spot: float = 40.0, state=None) -> tuple:
    """What a call's version changes: (yards, turnover chance), against its plain call."""
    told = []
    for call in (card, "_".join(card.split("_")[:4])):
        sim = _defend(team, scheme=None, offense_field_position=spot)
        _drive(sim, team, *before, call)
        sim.state = replace(sim.state, offense_field_position=spot)
        estimate = calculate_match_play_estimate(sim.state, P("inside_run_rb"))
        told.append((estimate.yards_on_success, estimate.turnover_probability))
    return tuple(round(a - b, 6) for a, b in zip(*told))


@SIDES
def test_the_four_new_calls(team) -> None:
    assert _call_effect(team, "stop_deep_pass_dl_ball_hunter") == (0, 0.01)
    same, new = "stop_deep_pass_dl_same_call", "stop_deep_pass_dl_new_call"
    assert _call_effect(team, same) == _call_effect(team, new) == (0, 0)  # the first drive
    for before, repeats in ((("stop_deep_pass_s",), True), (("stop_inside_run_dl",), False),
                            (("stop_deep_pass_s", "stop_inside_run_dl"), False)):
        assert _call_effect(team, same, *before)[0] == (-2 if repeats else 0)
        assert _call_effect(team, new, *before)[0] == (0 if repeats else -1.5)
    for spot, yards in ((69.9, 0), (70.0, -3), (95.0, -3)):
        assert _call_effect(team, "stop_deep_pass_dl_goal_line", spot=spot)[0] == yards


@SIDES
def test_ball_hunter_shares_the_takeaway_limit(team, monkeypatch) -> None:
    """Takeaways (1 point), Ball Hawk (3), and Ball Hunter (1) have one limit together."""
    from src.engine import football_head_coaches

    perks = ((Pos.D_LINE, K.BALL_HAWK),)
    chances = []
    for call, staffed in (("stop_deep_pass_dl", False), ("stop_deep_pass_dl_ball_hunter", True)):
        sim = simulator(perks if staffed and team is A else (), perks if staffed and team is B else (),
                        offense=opponent(team), scheme=call)
        if staffed:
            _hired(sim, team, defense="takeaways")
        chances.append(calculate_match_play_estimate(sim.state, P("deep_pass_wr")).turnover_probability)
        if staffed:
            monkeypatch.setattr(football_head_coaches, "MAX_TAKEAWAY_BONUS", 0.045)
            chances.append(calculate_match_play_estimate(sim.state, P("deep_pass_wr")).turnover_probability)
    assert [chance - chances[0] for chance in chances] == pytest.approx([0, 0.05, 0.045])


# -- together, limits, and what never counts ----------------------------------------------------


@SIDES
def test_everything_adds_up_with_perks_head_coaches_and_versions(team) -> None:
    perks = ((Pos.RB, K.BROKEN_RECORD),)
    sim = _hired(simulator(perks if team is A else (), perks if team is B else (), offense=team,
                           scheme="stop_deep_pass_s"), team, offense="run_heavy")
    _own(sim, team, "ground_game", "card_counter")
    _again(sim, "inside_run_rb")
    with_hand(sim, team, ("inside_run_rb_same_lead", "inside_run_rb", "deep_pass_wr", "short_pass_wr", "deep_pass_qb"))
    together = calculate_match_play_estimate(sim.state, P("inside_run_rb_same_lead")).yards_on_success
    alone = calculate_match_play_estimate(_bare(sim.state), P("inside_run_rb")).yards_on_success
    assert together - alone == pytest.approx(size("ground_game") + 2 * size("card_counter") + 3)


@SIDES
def test_the_yard_limits_still_hold(team) -> None:
    """Every defense bonus at once still stops at the engine's own floor."""
    sim = _hired(_defend(team, "film_loop", "bend_dont_break", "heavy_legs", "empty_hands", "disguise",
                         scheme=None), team, defense="run_wall")
    _drive(sim, team, *["stop_inside_run_dl"] * 4, "stop_inside_run_dl_goal_line")
    with_hand(sim, opponent(team), ("inside_run_rb",))
    sim.state = replace(sim.state, offense_field_position=80.0)
    estimate = calculate_match_play_estimate(sim.state, P("inside_run_rb"))
    assert estimate.yards_on_success == MIN_PLAY_YARDAGE == -5
    sim.rng = ScriptedRNG()
    sim.resolve_offensive_play(P("inside_run_rb"))
    assert last_play(sim.state).play_result.yards_gained == 0  # a stopped gain, never a loss


@SIDES
def test_the_real_play_gains_what_the_estimate_says_and_only_on_a_gain(team) -> None:
    for build, coach, play, changes in (
        (_attack, "ground_game", "inside_run_rb", ("inside_run_wr",)),
        (_attack, "air_show", "short_pass_rb", ("short_pass_wr",)),
        (_defend, "bend_dont_break", "short_pass_rb", ()),
    ):
        for roll in (None, "turnover", "incomplete") if "pass" in play else (None,):
            yards, sign = [], 0
            for own in (True, False):
                sim = build(team, coach, offense_field_position=30.0)
                for earlier in changes:
                    _again(sim, earlier)
                if not changes:
                    snap(sim, "inside_run_wr", yards=11.0)
                sign = _yards(sim.state, play) or sign
                if not own:
                    sim.state = _bare(sim.state)
                with_hand(sim, sim.state.possession, (play,))
                if roll is None:
                    sim.rng = ScriptedRNG()
                    sim.resolve_offensive_play(P(play))
                else:
                    snap(sim, play, randoms=(roll,))
                yards.append(last_play(sim.state).play_result.yards_gained)
            assert sign and yards[0] - yards[1] == pytest.approx(sign if roll is None else 0), (coach, roll)


@SIDES
def test_two_point_tries_ignore_all_but_star_treatments_power(team) -> None:
    # Run It Back only leaves its lead fresher for the try.
    attack, defend = [c for c in OFFENSE if c not in ("star_treatment", "run_it_back")], DEFENSE
    for build, ids in ((_attack, attack), (_defend, defend)):
        sim = build(team, *ids, scheme=None)
        defense = opponent(team) if build is _attack else team
        _drive(sim, defense, "stop_inside_run_dl", "stop_deep_pass_dl", "stop_deep_pass_dl")
        for _ in range(3):
            _again(sim, "inside_run_rb")
        with_hand(sim, sim.state.possession, ("inside_run_rb",) * (6 if build is _attack else 1))
        assert _yards(sim.state, "inside_run_rb") != 0
        for play in PLAIN:
            real, plain = (calculate_match_play_estimate(state, play, is_conversion=True)
                           for state in (sim.state, _bare(sim.state)))
            assert _everything(real) == _everything(plain), play
    for card in ("inside_run_rb_copies", "inside_run_rb_new_play", "inside_run_rb_same_lead"):
        sim = _attack(team)
        _again(sim, "inside_run_rb")
        assert _everything(calculate_match_play_estimate(sim.state, P(card), is_conversion=True)) == _everything(
            calculate_match_play_estimate(sim.state, P("inside_run_rb"), is_conversion=True))
    for call in ("stop_deep_pass_dl_same_call", "stop_deep_pass_dl_ball_hunter", "stop_deep_pass_dl_goal_line"):
        told = []
        for card in (call, "stop_deep_pass_dl"):
            sim = _defend(team, scheme=None)
            _drive(sim, team, "stop_deep_pass_s", card)
            sim.state = replace(sim.state, offense_field_position=97.0)
            told.append(_everything(calculate_match_play_estimate(sim.state, P("deep_pass_wr"), is_conversion=True)))
        assert told[0] == told[1], call


def test_a_play_a_challenge_reverses_never_happened() -> None:
    for coach, play in (("ground_game", "inside_run_rb"), ("run_it_back", "inside_run_rb"),
                        ("takeaway_spark", "inside_run_rb")):
        sim = _own(_attack(A, coach if coach != "takeaway_spark" else "ground_game"), B, "takeaway_spark")
        card = FootballCardCopy("bonus:challenge", FootballBonusCardAction.CHALLENGE.value)
        cards = sim.state.team_a_offense_deck
        sim.state = replace(sim.state, team_a_offense_deck=replace(
            cards, owned=cards.owned + (card,), hand=cards.hand + (card,)))
        snap(sim, play, randoms=("turnover",))
        assert sim.state.possession is B
        sim.rng = ScriptedRNG()
        sim.resolve_bonus_card(card.copy_id)
        assert sim.state.possession is A
        assert _yards(sim.state, "inside_run_rb") == 0
        assert _version(sim, "deep_pass_rb", "deep_pass_rb_same_lead") == 0
        assert _version(sim, "inside_run_rb", "inside_run_rb_new_play") == 3
        # The takeaway was taken back too: B's next drive is an ordinary one.
        _drive(sim, A, "stop_deep_pass_dl")
        assert _yards(sim.state, "short_pass_wr") == 0


@SIDES
@pytest.mark.parametrize("period", (2, 3))
def test_after_halftime_and_in_overtime(team, period) -> None:
    clock = 900 if period == 2 else 1
    later = {"period": period, "game_clock_seconds": clock}
    sim = _defend(team, "film_loop", "disguise", scheme=None)
    _drive(sim, team, "stop_deep_pass_dl")
    sim.state = replace(sim.state, **later)
    _drive(sim, team, "stop_deep_pass_s")  # the game's calls are remembered through both
    sizes = [COACHES[card_id].coach_upgrade_effect.magnitude for card_id in SECRET]
    assert _yards(sim.state, "inside_run_rb") == pytest.approx(-sum(sizes))
    sim = _attack(team, "ground_game", "card_counter", **({"offense_field_position": 75.0} if period == 3 else {}))
    sim.state = replace(sim.state, **later)
    snap(sim, "inside_run_rb", yards=2.0)
    with_hand(sim, team, ("inside_run_rb",) * 4)
    assert _yards(sim.state, "inside_run_rb") == size("ground_game") + size("card_counter")
    # A takeaway as the half ends starts no drive: the next one begins with a kickoff.
    sim = _defend(team, "takeaway_spark", game_clock_seconds=5)
    snap(sim, "deep_pass_wr", randoms=("turnover",))
    assert sim.state.period == 2 or sim.state.awaited_action is not FootballAwaitedAction.DEFENSIVE_SCHEME
    _drive(sim, opponent(team), "stop_deep_pass_dl")
    assert _yards(sim.state, "short_pass_wr") == 0


# -- secrecy ----------------------------------------------------------------------------------


@SIDES
def test_the_blind_estimate_has_every_public_coach_and_no_secret_one(team) -> None:
    """Every new defense coach but Film Loop and Disguise shows in the offense's estimate at its
    full worth; those two, and the four new calls, never move it at all."""
    for coach in DEFENSE:
        if coach == "takeaway_spark":
            continue  # its own offense's
        sim = _defend(team, coach, scheme=None)
        _drive(sim, team, "stop_deep_pass_s", "stop_inside_run_dl", "stop_inside_run_s")
        for _ in range(3):
            _again(sim, "inside_run_rb")
        snap(sim, "inside_run_rb", yards=11.0)
        with_hand(sim, opponent(team), ("inside_run_rb",))
        moved = False
        for play in ("inside_run_rb", "deep_pass_rb"):
            blind, plain = (_everything(calculate_blind_play_estimate(state, P(play)))
                            for state in (sim.state, _bare(sim.state)))
            assert _everything(calculate_match_play_estimate(sim.state, P(play))) != blind
            moved = moved or blind != plain
        assert moved is (coach not in SECRET), coach
    for call in ("ball_hunter", "same_call", "new_call", "goal_line"):
        told = []
        for card in (f"stop_deep_pass_dl_{call}", "stop_deep_pass_dl", "stop_inside_run_s"):
            sim = _defend(team, scheme=None)
            _drive(sim, team, "stop_deep_pass_s", card)
            sim.state = replace(sim.state, offense_field_position=80.0)
            # What it knows: the same decks, whatever card is in force.
            decks = _defend(team).state
            sim.state = replace(sim.state, team_a_defense_deck=decks.team_a_defense_deck,
                                team_b_defense_deck=decks.team_b_defense_deck)
            told.append(_everything(calculate_blind_play_estimate(sim.state, P("deep_pass_wr"))))
        assert len(set(told)) == 1, call


@SIDES
@pytest.mark.parametrize("coach", ("run_blitz", "pass_rush"))
def test_blitz_and_rush_sit_on_an_average_defender_in_a_preview(team, coach) -> None:
    sims = []
    for big_play in (0.0, 0.40):
        sim = _defend(team, coach)
        side = getattr(sim.state, team.value)
        sim.state = replace(sim.state, **{team.value: replace(side, players={
            position: replace(player, big_play=big_play) for position, player in side.players.items()})})
        sims.append(sim)
    for play in ("inside_run_rb", "deep_pass_wr"):
        weak, strong = (calculate_blind_play_estimate(sim.state, P(play)) for sim in sims)
        assert weak.loss_probability == strong.loss_probability
        assert weak.turnover_probability == strong.turnover_probability


@pytest.mark.slow
@pytest.mark.parametrize("difficulty", tuple(FootballAIDifficulty))
def test_no_rival_play_choice_reads_the_humans_secret_coaches_or_call(difficulty) -> None:
    def choices(coaches, first, call) -> list:
        sim = _own(simulator(offense=B, scheme=None), A, *coaches)
        _drive(sim, A, first, call)
        with_hand(sim, B, ("inside_run_rb", "short_pass_wr", "deep_pass_qb", "outside_run_wr"))
        decks = simulator().state
        sim.state = replace(sim.state, team_a_defense_deck=decks.team_a_defense_deck)
        return [FootballAI(B, difficulty, seed).choose_action(sim.state) for seed in range(25)]

    plain = choices((), "stop_deep_pass_dl", "stop_deep_pass_dl")
    for coaches in ((), SECRET):
        for first in ("stop_deep_pass_dl", "stop_inside_run_dl"):
            for call in ("stop_deep_pass_dl_same_call", "stop_deep_pass_dl_new_call", "stop_inside_run_dl_ball_hunter"):
                assert choices(coaches, first, call) == plain


# -- how a rival plays and shops with them --------------------------------------------------------


@pytest.mark.parametrize("difficulty", tuple(FootballAIDifficulty))
def test_a_rival_leans_to_the_calls_film_loop_and_disguise_reward(difficulty) -> None:
    def repeats(*coaches, cards=("stop_deep_pass_dl", "stop_inside_run_dl")) -> int:
        sim = _own(simulator(scheme=None), B, *coaches)
        _drive(sim, B, "stop_deep_pass_s")
        with_hand(sim, B, cards, offensive=False)
        sim.state = replace(sim.state, current_drive_defensive_scheme=None, possession=A,
                            awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME)
        return sum(DEFENSIVE_SCHEME_FAMILIES[FootballAI(B, difficulty, seed).choose_action(sim.state)]
                   is DEFENSIVE_SCHEME_FAMILIES[S.STOP_DEEP_PASS_DL] for seed in range(150))

    plain = repeats()
    assert 0 < repeats("disguise") < plain < repeats("film_loop") < 150
    assert plain < repeats(cards=("stop_deep_pass_dl_same_call", "stop_inside_run_dl")) < 150
    assert 0 < repeats(cards=("stop_deep_pass_dl", "stop_inside_run_dl_new_call")) < plain


def _shop(cards=(), calls=(), staff=(None, None), *owned) -> FootballShop:
    sim = _hired(simulator(scheme=None), A, offense=staff[0], defense=staff[1]) if any(staff) else None
    shop = FootballShop(sim.state.team_a if sim else roster("Rival"), seed=2, game_number=7, deck_owner="ai:test")
    if cards:
        shop._offensive_deck = tuple(FootballCardCopy(f"o{i}", card) for i, card in enumerate(cards))
    if calls:
        shop._defensive_deck = tuple(FootballCardCopy(f"d{i}", card) for i, card in enumerate(calls))
    shop._owned_coach_upgrades = [COACHES[card_id] for card_id in owned]
    return shop


@pytest.mark.parametrize("difficulty", tuple(FootballAIDifficulty))
def test_a_rival_values_what_suits_its_deck(difficulty) -> None:
    def worth(card_id, *shop) -> float:
        return _TeamValues(_shop(*shop), difficulty).card_value(COACHES[card_id])

    runs, passes = ["inside_run_rb"] * 8, ["deep_pass_wr", "short_pass_qb"] * 4
    mixed = ["inside_run_rb", "outside_run_wr", "deep_pass_qb", "short_pass_ol"] * 2
    for coach, good, bad in (("ground_game", runs, passes), ("open_field", runs, passes),
                             ("air_show", passes, runs), ("bombs_away", passes, runs),
                             ("run_it_back", runs, mixed), ("star_treatment", runs, mixed)):
        assert worth(coach, good) > worth(coach, bad) >= 0, coach
    one, four = ["stop_deep_pass_s"] * 6, ["stop_deep_pass_s", "stop_inside_run_dl", "stop_short_pass_cb",
                                          "stop_outside_run_lb"]
    assert worth("film_loop", mixed, one) > worth("film_loop", mixed, four)
    assert worth("disguise", mixed, four) > worth("disguise", mixed, one)
    assert worth("card_counter", mixed, four, ("big_hand", None)) > worth("card_counter", mixed, four)
    assert worth("empty_hands", mixed, four, (None, "hand_raid")) > worth("empty_hands", mixed, four)
    assert worth("heavy_legs", mixed, four, (None, "wear_down")) > worth("heavy_legs", mixed, four)
    for coach in NEW_COACHES:
        assert worth(coach, mixed, four) >= 0


def test_a_rival_values_copies_and_repeats_with_its_deck() -> None:
    catalog = {card.card_id: card for card in _shop()._catalogs[FootballShopSection.PLAYBOOK]}

    def worth(card, *shop) -> float:
        return _TeamValues(_shop(*shop), FootballAIDifficulty.HARD).card_value(catalog[card])

    many = ["deep_pass_wr"] * 6 + ["inside_run_rb"] * 2
    few = ["deep_pass_wr"] + ["inside_run_rb"] * 7
    plain = [worth("play:deep_pass_wr", deck) for deck in (many, few)]
    assert (worth("play:deep_pass_wr_copies", many) - plain[0]) > (worth("play:deep_pass_wr_copies", few) - plain[1])


# -- whole seasons, saving, and speed ---------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize("difficulty", tuple(FootballAIDifficulty))
@pytest.mark.parametrize("part", range(4))
def test_seasons_with_the_new_items_reload_and_go_on_exactly(difficulty, part) -> None:
    """Both teams play with new coaches and versions. The run is saved and reloaded at points
    all along it, mid-drive and in open shops; every copy continues exactly like the run."""
    controller, rng = new_controller(910 + part, difficulty), random.Random(part)
    steps, copy, copy_rng, places = 0, None, random.Random(), set()
    while True:
        state = controller.state
        if steps % 45 == 0:
            data = json.loads(json.dumps(controller.to_save_data()))
            assert copy is None or json.loads(json.dumps(copy.to_save_data())) == data
            copy = FootballGameController.from_save_data(data)
            copy_rng.setstate(rng.getstate())
            places.add(state.human_decision is FootballHumanDecision.SHOP)
        for run in (controller, copy):
            shop = run._shop
            if (run.state.human_decision is FootballHumanDecision.SHOP and shop.game_number == 1
                    and not shop._owned_coach_upgrades):
                shop._owned_coach_upgrades = [COACHES[NEW_COACHES[(part * 5 + i) % 17]] for i in range(5)]
                shop._offensive_deck = tuple(
                    replace(card, card_id=f"{plain}{('_copies', '_new_play', '_same_lead', '_draws')[i % 4]}")
                    if (plain := card.card_id) in {p.value for p in PLAIN} else card
                    for i, card in enumerate(shop._offensive_deck))
                run._simulator = run._simulator
        going = step(controller, rng)
        assert step(copy, copy_rng) == going
        if not going:
            break
        steps += 1
    assert steps > 60 and controller.to_save_data() == copy.to_save_data()


def test_a_rival_shops_through_the_coach_slot() -> None:
    owned = 0
    for seed in range(6):
        shop = FootballShop(roster("Rival"), seed=seed, game_number=1, deck_owner="ai:test")
        policy = FootballAIShopPolicy(FootballAIDifficulty.HARD, random.Random(seed))
        for week in range(1, 8):
            shop._remaining_ap = 12
            assert shop._holds_coach_slot() or shop.state.coaches_full
            policy.shop_visit(shop)
            if week < 7:
                shop.finish() if not shop.finished else None
                shop.open_next_visit(week + 1)
        owned += len(shop._owned_coach_upgrades)
    assert owned >= 6
