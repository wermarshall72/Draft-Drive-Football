"""Big Play (plan step 29): the chance a lead's play breaks for a long gain, or that the lead
of a defense call wrecks a rival's play (docs/rules/plays.md). The draft's trade between the
three stats is here too (docs/rules/perks.md); measured in docs/big-play-balance.md."""

from __future__ import annotations

import random
from dataclasses import replace

import pytest

from src.engine.football_card_effects import OUTSIDE_RED_ZONE_BIG_PLAY, RED_ZONE_BIG_PLAY
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DEFENSIVE_LEADS,
    OFFENSIVE_LEADS,
    DefensiveSchemeAction as D,
    FootballAwaitedAction,
    FootballCardEffect as E,
    FootballCardFamily as F,
    FootballPlayerPerkKind as K,
    FootballPosition as Pos,
    FootballTeamSide,
    FootballTransferTier,
    OffensivePlayAction as P,
)
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
    open_big_play_chance,
)
from src.engine.football_match_save import match_state_from_save_data, match_state_to_save_data
from src.engine.football_player_catalog import (
    DRAFT_BASE_STATS,
    PLAYER_PERKS,
    DEFENSE_TRADE,
    OFFENSE_TRADE,
    TRANSFER_BASE_STATS,
    draft_offer,
    is_transfer_roll,
    roll_transfer,
    stat_leans,
    stat_split,
    stat_trade,
    stat_worth,
)
from src.engine.football_roster import MAX_BIG_PLAY, FootballPlayer
from src.engine.football_rules import (
    BIG_PLAY_LOSS_SHARE,
    BIG_PLAY_TURNOVER_SHARE,
    FAMILY_PROFILES,
    MAX_BREAKAWAY_PROBABILITY,
    MAX_LOSS_PROBABILITY,
    MAX_TURNOVER_PROBABILITY,
)
from src.engine.football_snap_roll import SnapKind, roll_snap
from src.ui.football_card_boxes import card_boxes
from src.ui.football_match_events import outcome
from src.ui.football_match_hand import tooltip_lines
from src.ui.football_match_plate import result_plate
from tests.test_football_match_presentation import _scheme, _snap
from tests.test_kick_challenge import _football, _simulator
from tests.test_four_plays import RESULTS, _call, _estimate, _with
from tests.test_football_simulator import SequenceRNG, _roster, _sim_with_scheme

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
PLAYS = {family: next(card for card in OFFENSIVE_PLAY_CATALOG.values()
                      if card.family is family and card.effect is None) for family in F}
AVERAGE = 0.06


def _lead(call: D) -> Pos:
    return DEFENSIVE_SCHEME_CATALOG[call.value].lead


# -- the offense's -------------------------------------------------------------------------


@pytest.mark.parametrize("family", tuple(F))
@pytest.mark.parametrize("result", RESULTS)
def test_the_leads_big_play_is_the_chance_of_a_long_gain(family, result) -> None:
    play = PLAYS[family]
    call = _call(play.action, result)
    today = FAMILY_PROFILES[family].breakaway[result.level]

    def chance(big_play: float, position: Pos = play.lead) -> float:
        home = _with(_roster("Home"), position, big_play=big_play)
        return _estimate(play.action, call, home=home).breakaway_probability

    assert chance(AVERAGE) == pytest.approx(today)
    assert chance(0.0) == 0.0 and chance(0.12) == pytest.approx(2 * today)
    if result is RESULTS[0] and family is not F.DEEP_PASS:
        assert chance(0.09) == pytest.approx(0.09)  # the number on the player
    for position in OFFENSIVE_LEADS:
        if position is not play.lead:
            assert chance(0.3, position) == pytest.approx(today)
    # Nothing else about the play moves.
    strong = _estimate(play.action, call, home=_with(_roster("Home"), play.lead, big_play=0.3))
    plain = _estimate(play.action, call)
    assert replace(strong, breakaway_probability=plain.breakaway_probability) == plain


def test_home_run_adds_its_points_on_top_and_no_chance_passes_the_limit() -> None:
    state = _sim_with_scheme(scheme=D.STOP_DEEP_PASS_CB).state
    lead = state.team_a.players[Pos.RB]

    def chance(big_play: float, *perks) -> float:
        team = replace(state.team_a, players={
            **state.team_a.players, Pos.RB: replace(lead, big_play=big_play, perks=perks)})
        return calculate_match_play_estimate(replace(state, team_a=team), P.INSIDE_RUN_RB).breakaway_probability

    home_run = PLAYER_PERKS[K.HOME_RUN].values["chance"]
    assert home_run == 0.08
    for big_play in (0.0, AVERAGE, 0.2):
        assert chance(big_play, K.HOME_RUN) == pytest.approx(big_play + home_run)
    assert chance(MAX_BIG_PLAY, K.HOME_RUN) == pytest.approx(
        min(MAX_BREAKAWAY_PROBABILITY, MAX_BIG_PLAY + home_run))
    with pytest.raises(ValueError):
        replace(lead, big_play=MAX_BIG_PLAY + 0.01)
    with pytest.raises(ValueError):
        replace(lead, big_play=-0.01)


# -- the defense's -------------------------------------------------------------------------


@pytest.mark.parametrize("family", tuple(F))
@pytest.mark.parametrize("result", RESULTS)
def test_the_call_leads_big_play_moves_losses_most_and_turnovers_a_little(family, result) -> None:
    play = PLAYS[family].action
    call = _call(play, result)
    profile, level = FAMILY_PROFILES[family], result.level

    def estimate(big_play: float, position: Pos = _lead(call)):
        return _estimate(play, call, away=_with(_roster("Away"), position, big_play=big_play))

    even = estimate(AVERAGE)
    assert (even.loss_probability, even.turnover_probability) == pytest.approx(
        (profile.loss[level], profile.turnover[level]))
    assert even.big_play_loss == even.big_play_turnover == 0.0
    strong = estimate(AVERAGE + 0.10)
    assert strong.big_play_loss == pytest.approx(0.10 * BIG_PLAY_LOSS_SHARE)
    assert strong.loss_probability == pytest.approx(profile.loss[level] + strong.big_play_loss)
    assert strong.big_play_turnover == pytest.approx(0.10 * BIG_PLAY_TURNOVER_SHARE)
    assert strong.big_play_turnover <= strong.big_play_loss / 5
    weak = estimate(0.0)
    assert weak.loss_probability <= even.loss_probability
    assert weak.turnover_probability <= even.turnover_probability
    assert weak.big_play_loss == weak.big_play_turnover == 0.0
    for position in DEFENSIVE_LEADS:
        if position is not _lead(call):
            assert estimate(0.3, position) == even
    top = estimate(MAX_BIG_PLAY)
    assert 0 <= top.loss_probability <= MAX_LOSS_PROBABILITY
    assert 0 <= top.turnover_probability <= MAX_TURNOVER_PROBABILITY
    assert top.gain_probability > 0.15  # even the best wrecker into the riskiest play


def test_one_roll_still_decides_and_marks_what_big_play_added() -> None:
    call = D.STOP_SHORT_PASS_LB
    strong = _estimate(P.DEEP_PASS_QB, call, away=_with(_roster("Away"), Pos.LINEBACKERS, big_play=0.30))

    def roll(value: float):
        rng = SequenceRNG((value, 0.99), (3.0,))
        return roll_snap(rng, strong), rng

    turnover, loss = strong.turnover_probability, strong.loss_probability
    for value, kind, wrecked in (
        (0.0, SnapKind.TURNOVER, False),
        (turnover - strong.big_play_turnover / 2, SnapKind.TURNOVER, True),
        (turnover + 1e-6, SnapKind.LOSS, False),
        (turnover + loss - strong.big_play_loss / 2, SnapKind.LOSS, True),
        (turnover + loss + 1e-6, SnapKind.INCOMPLETE, False),
    ):
        snap, rng = roll(value)
        assert (snap.kind, snap.wrecked) == (kind, wrecked)
        assert rng.random_calls == 1  # the mark never takes a roll of its own
    average = _estimate(P.DEEP_PASS_QB, call)
    assert not any(roll_snap(SequenceRNG((value / 50, 0.99), (3.0,)), average).wrecked for value in range(50))


# -- cards, tries, energy -------------------------------------------------------------------


def _strong_teams(state, big_play: float = 0.25):
    return replace(state, **{team: replace(getattr(state, team), players={
        position: replace(player, big_play=big_play)
        for position, player in getattr(state, team).players.items()}) for team in ("team_a", "team_b")})


@pytest.mark.parametrize("play", [card.action for card in OFFENSIVE_PLAY_CATALOG.values() if card.effect is E.RED_ZONE])
def test_red_zone_cards_break_more_near_the_goal_line_and_a_little_less_elsewhere(play) -> None:
    state = _sim_with_scheme(scheme=D.STOP_DEEP_PASS_CB).state
    profile = FAMILY_PROFILES[OFFENSIVE_PLAY_CATALOG[play.value].family]

    def chance(position: float) -> float:
        return open_big_play_chance(replace(state, offense_field_position=position), play, A)

    top = profile.breakaway[0]
    scale = top / AVERAGE
    assert chance(80.0) == chance(97.0) == pytest.approx((AVERAGE + RED_ZONE_BIG_PLAY) * scale)
    assert chance(79.9) == chance(20.0) == pytest.approx((AVERAGE + OUTSIDE_RED_ZONE_BIG_PLAY) * scale)
    assert OUTSIDE_RED_ZONE_BIG_PLAY < 0 < RED_ZONE_BIG_PLAY
    weak = replace(state, team_a=replace(state.team_a, players={
        position: replace(player, big_play=0.0) for position, player in state.team_a.players.items()}))
    assert open_big_play_chance(replace(weak, offense_field_position=20.0), play, A) == 0.0


def test_a_two_point_try_ignores_both_leads_big_play() -> None:
    state = replace(
        _sim_with_scheme(scheme=D.STOP_SHORT_PASS_LB).state, conversion_team=A, down=1, yards_to_go=2.0,
        offense_field_position=98.0, awaited_action=FootballAwaitedAction.CONVERSION)
    for play in (P.INSIDE_RUN_RB, P.DEEP_PASS_QB, P.INSIDE_RUN_RB_RED_ZONE):
        plain, strong = (calculate_match_play_estimate(teams, play, is_conversion=True)
                         for teams in (state, _strong_teams(state)))
        assert plain == strong
        assert calculate_blind_play_estimate(state, play, offense_side=A, is_conversion=True) == (
            calculate_blind_play_estimate(_strong_teams(state), play, offense_side=A, is_conversion=True))


def test_a_tired_lead_keeps_their_big_play() -> None:
    sim = _sim_with_scheme(scheme=D.STOP_DEEP_PASS_CB)
    fresh = calculate_match_play_estimate(sim.state, P.INSIDE_RUN_RB)
    for _ in range(3):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=20.0)
        sim.rng = SequenceRNG((0.99, 0.99), (0.0,))
        sim.resolve_offensive_play(P.INSIDE_RUN_RB)
    tired = calculate_match_play_estimate(replace(
        sim.state, offense_field_position=20.0, current_drive_defensive_scheme=D.STOP_DEEP_PASS_CB), P.INSIDE_RUN_RB)
    assert tired.matchup.offense < fresh.matchup.offense
    assert tired.breakaway_probability == fresh.breakaway_probability


# -- what each side may know ----------------------------------------------------------------


@pytest.mark.parametrize("side", (A, B))
def test_no_blind_estimate_reads_a_defenders_big_play(side) -> None:
    state = _sim_with_scheme(scheme=D.STOP_SHORT_PASS_LB).state
    if side is B:
        state = replace(state, possession=B)
    defense = "team_b" if side is A else "team_a"

    def seen(big_play: float):
        team = getattr(state, defense)
        changed = replace(state, **{defense: replace(team, players={
            position: replace(player, big_play=big_play) if position in DEFENSIVE_LEADS else player
            for position, player in team.players.items()})})
        return changed, [(calculate_blind_play_estimate(changed, play.action, offense_side=side),
                          open_big_play_chance(changed, play.action, side)) for play in PLAYS.values()]

    (weak, first), (strong, second) = seen(0.0), seen(MAX_BIG_PLAY)
    assert first == second
    # The real play does read it.
    real = [calculate_match_play_estimate(state, P.DEEP_PASS_QB).loss_probability for state in (weak, strong)]
    assert real[0] < real[1]


def test_the_preview_and_the_real_play_agree_on_an_average_defender() -> None:
    state = _sim_with_scheme(scheme=D.STOP_DEEP_PASS_CB).state
    state = replace(state, team_a=replace(state.team_a, players={
        **state.team_a.players,
        Pos.RB: replace(state.team_a.players[Pos.RB], big_play=0.13, perks=(K.HOME_RUN,))}))
    real = calculate_match_play_estimate(state, P.INSIDE_RUN_RB)
    assert open_big_play_chance(state, P.INSIDE_RUN_RB, A) == real.breakaway_probability == pytest.approx(0.21)
    blind = calculate_blind_play_estimate(state, P.INSIDE_RUN_RB, offense_side=A)
    assert any(part.breakaway_probability == real.breakaway_probability
               and part.loss_probability == real.loss_probability for _weight, part in blind.components)


# -- a whole match: both teams, overtime, saving ---------------------------------------------


@pytest.mark.parametrize("team", ("team_a", "team_b"))
@pytest.mark.parametrize("period", (1, 3))
def test_either_team_breaks_and_wrecks_plays_in_regulation_and_overtime(team, period) -> None:
    offense = A if team == "team_a" else B
    sim = _sim_with_scheme(scheme=D.STOP_DEEP_PASS_CB)
    state = _strong_teams(sim.state, 0.30)
    clock = {} if period == 1 else {"game_clock_seconds": 300}
    base = replace(state, possession=offense, period=period, **clock, down=1, yards_to_go=10.0,
                   offense_field_position=30.0 if period == 1 else 76.0)
    estimate = calculate_match_play_estimate(base, P.INSIDE_RUN_RB)
    wreck = estimate.turnover_probability + estimate.loss_probability - estimate.big_play_loss / 2
    for rolls, broke, wrecked in (((0.99, 0.29), True, False), ((0.99, 0.31), False, False), ((wreck,), False, True)):
        sim.state, sim.rng = base, SequenceRNG(rolls, (2.0, 24.0))
        result = sim.resolve_offensive_play(P.INSIDE_RUN_RB).match_events[-1].play_result
        assert (result.breakaway, result.wrecked) == (broke, wrecked)
        assert (result.yards_gained < 0) is wrecked


def test_a_challenge_takes_back_a_wrecked_play() -> None:
    sim = _simulator(1, 30.0, current_drive_defensive_scheme=D.STOP_DEEP_PASS_CB)
    sim.state = before = _strong_teams(sim.state, 0.30)
    estimate = calculate_match_play_estimate(before, P.INSIDE_RUN_RB)
    sim.rng = SequenceRNG((estimate.turnover_probability + estimate.loss_probability - 1e-6,), (2.0,))
    assert sim.resolve_offensive_play(P.INSIDE_RUN_RB).match_events[-1].play_result.wrecked
    state = sim.resolve_bonus_card(sim.available_challenge_copy_id)
    assert _football(state) == _football(before)
    again = calculate_match_play_estimate(state, P.INSIDE_RUN_RB)
    assert again.breakaway_probability == pytest.approx(0.30)
    assert again.loss_probability == pytest.approx(estimate.loss_probability)


def test_a_wrecked_play_survives_saving_mid_drive() -> None:
    sim = _sim_with_scheme(scheme=D.STOP_DEEP_PASS_CB)
    sim.state = _strong_teams(sim.state, 0.30)
    estimate = calculate_match_play_estimate(sim.state, P.INSIDE_RUN_RB)
    sim.rng = SequenceRNG((estimate.turnover_probability + estimate.loss_probability - 1e-6,), (2.0,))
    state = sim.resolve_offensive_play(P.INSIDE_RUN_RB)
    assert state.match_events[-1].play_result.wrecked
    again = match_state_from_save_data(match_state_to_save_data(state))
    assert again == state and again.match_events[-1].play_result.wrecked
    assert calculate_match_play_estimate(again, P.INSIDE_RUN_RB) == calculate_match_play_estimate(state, P.INSIDE_RUN_RB)


# -- on the field and in the hover boxes ------------------------------------------------------


def _told(offense, card: str, **changes):
    """(outcome, plate) of one snap of ``offense``'s, against a cornerbacks' call."""
    before = _scheme(1, offense, 30.0)
    yards = changes.pop("yards", 47.0)
    event = _snap(2, P(card), offense, 30.0 + yards, yards)
    event = replace(event, play_result=replace(
        event.play_result, defensive_scheme=D.STOP_DEEP_PASS_CB, **changes))
    told = outcome(event, before, "Home", "Away")
    return told, result_plate(told, 60.0, wrecker="No-Fly CB")


def test_the_plate_says_big_play_for_the_humans_own_only() -> None:
    told, plate = _told(A, "deep_pass_qb", breakaway=True)
    assert plate.text == "+47" and plate.perk == ("BIG PLAY",)
    assert "BIG PLAY!" not in told.notes  # said once, on the plate
    rival, rival_plate = _told(B, "deep_pass_qb", breakaway=True)
    assert rival_plate.perk is None and "BIG PLAY!" in rival.notes
    assert _told(A, "deep_pass_qb")[1].perk is None


def test_a_wrecked_play_names_only_the_humans_own_defender() -> None:
    told, plate = _told(B, "inside_run_rb", yards=-4.0, wrecked=True)
    assert told.wrecker is Pos.CORNERBACKS and plate.perk == ("NO-FLY CB", "WRECKED IT")
    assert _told(B, "inside_run_rb", yards=-4.0)[1].perk is None
    # A rival defender's looks exactly like any other loss.
    assert _told(A, "inside_run_rb", yards=-4.0, wrecked=True) == _told(A, "inside_run_rb", yards=-4.0)


def test_a_play_box_says_its_chance_and_a_defense_card_its_leads() -> None:
    lead = replace(_roster("Home").players[Pos.LINEBACKERS], big_play=0.09)
    box = card_boxes(DEFENSIVE_SCHEME_CATALOG["stop_inside_run_lb"], lead=lead)[0]
    assert "Led by your LB · Big Play 9%" in box.text
    assert "Big Play" not in card_boxes(OFFENSIVE_PLAY_CATALOG["inside_run_rb"])[0].text
    state = _sim_with_scheme(scheme=D.STOP_DEEP_PASS_CB).state
    estimate = calculate_blind_play_estimate(state, P.INSIDE_RUN_RB, offense_side=A)
    lines = tooltip_lines(state, estimate, 25, big_play=0.14)
    assert "14% big play if open" in lines and len(lines) == 5
    assert not any("big play" in line for line in tooltip_lines(state, estimate, None))  # a try


# -- the draft's trade ----------------------------------------------------------------------


def _total(player: FootballPlayer) -> float:
    return sum(stat_worth(player))


@pytest.mark.parametrize("position", (Pos.WR, Pos.D_LINE))
def test_drafted_players_are_worth_the_same_split_differently(position) -> None:
    rng = random.Random(4)
    totals, tops, trade = [], [], stat_trade(position)
    for _ in range(400):
        offer = draft_offer(position, rng)
        for player in offer:
            leans = stat_leans(player)
            assert 1 in leans and -1 in leans  # a strong stat and a weak one, always
            totals.append(_total(player))
        worth = [[a - b for a, b in zip(stat_worth(player), (
            DRAFT_BASE_STATS[0], DRAFT_BASE_STATS[1] / trade.big_play, DRAFT_BASE_STATS[2] / trade.stamina))]
            for player in offer]
        # Each choice is the best of the three at something the others aren't.
        best = [max(range(3), key=lambda index: player[index]) for player in worth]
        tops.append(len({tuple(player) for player in worth}) == 3 and len(set(best)))
        for stat in range(3):
            values = [player[stat] for player in worth]
            assert max(values) - min(values) >= 2.5
    assert max(totals) - min(totals) <= 1.5  # whole points of stamina either way
    assert tops.count(3) / len(tops) > 0.8


def test_a_split_has_nothing_to_do_with_the_perk_or_position() -> None:
    offers = {position: draft_offer(position, random.Random(9)) for position in Pos}
    assert draft_offer(Pos.QB, random.Random(9)) == offers[Pos.QB]
    for side in (OFFENSIVE_LEADS, DEFENSIVE_LEADS):
        stats = {tuple((p.power, p.big_play, p.stamina) for p in offers[position]) for position in side}
        assert len(stats) == 1  # the same rolls give the same splits at every position of a side
    for trade in (OFFENSE_TRADE, DEFENSE_TRADE):
        for stat, turn in enumerate((0, 1 / 3, 2 / 3)):
            split = stat_split(DRAFT_BASE_STATS, turn, trade.size[1], trade)
            assert [value > base for value, base in zip(split, DRAFT_BASE_STATS)] == [i == stat for i in range(3)]
            assert min(split) >= 1


@pytest.mark.parametrize("tier", tuple(FootballTransferTier))
def test_transfers_trade_the_same_way_around_a_higher_total(tier) -> None:
    rng = random.Random(6)
    base = TRANSFER_BASE_STATS[tier]
    for _ in range(200):
        player = roll_transfer(Pos.CORNERBACKS, tier, rng)
        assert is_transfer_roll(player, Pos.CORNERBACKS, tier)
        assert 1 in stat_leans(player) and -1 in stat_leans(player)
    assert all(more > less for more, less in zip(base, DRAFT_BASE_STATS))
