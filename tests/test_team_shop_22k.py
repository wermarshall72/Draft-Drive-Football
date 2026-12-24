"""Plan step 22K's rules: the new coaches, five coach spots, selling, Sponsors, Payday
cards, Bye Week as a one-time card, and how rivals use them. The odds are in
``test_shop_odds.py``, the saves in ``test_run_save.py``, the screen in
``test_team_shop_screen.py``."""

from __future__ import annotations

import json
import random
from dataclasses import replace

import pytest

from football_run_driver import new_controller, step
from perk_helpers import A, B, deck, ensure_in_hand, match, roster, simulator, snap, with_hand
from rival_cache import shares_week13_rivals, week13_rival
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import FootballAIShopPolicy, _TeamValues
from src.engine.football_ai_teams import AI_TEAM_CATALOG
from src.engine.football_coach_effects import (
    coach_flat_power,
    coach_play_yards,
    drive_first_downs,
    match_start_power,
)
from src.engine.football_controller import FootballGameController
from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    FootballCardCopy,
)
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballConversionAction,
    FootballPosition,
    OffensivePlayAction,
)
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
)
from src.engine.football_matchup import calculate_matchup_power
from src.engine.football_playoffs import FINAL_GAME_NUMBER
from src.engine.football_run_state import (
    FootballRunPhase,
    FootballSeasonGame,
    FootballSeasonOutcome,
    win_streak,
)
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import (
    BYE_WEEK_CARD,
    COACH_UPGRADE_CATALOG,
    SPONSOR_CATALOG,
    TRANSFER_CATALOG,
    _play_scheme_catalog,
)
from src.engine.football_shop_models import (
    MAX_OWNED_COACHES,
    FootballByeWeek,
    FootballPayday,
    FootballShopSection,
    coach_sale_price,
    payday_payout,
)
from src.engine.football_simulator import FootballMatchSimulator

COACHES = {card.card_id: card for card in COACH_UPGRADE_CATALOG}
SPONSORS = {card.sponsor: card for card in SPONSOR_CATALOG}
PAYDAYS = {card.payday: card for card in _play_scheme_catalog() if card.payday is not None}
T, P = FootballShopSection.TEAM, FootballShopSection.PLAYBOOK
QB = FootballPosition.QB
FIVE = ("war_chest", "two_minute_drill", "iron_lungs", "small_playbook", "special_teams_coach")
W, L, BYE = FootballSeasonOutcome.WIN, FootballSeasonOutcome.LOSS, FootballSeasonOutcome.BYE


def _fx(*ids):
    return tuple(COACHES[card_id].coach_upgrade_effect for card_id in ids)


def _shop(*coaches, week=7, ap=40, seed=1) -> FootballShop:
    shop = FootballShop(roster("Shop"), seed=seed, game_number=week)
    shop._remaining_ap = ap
    shop._owned_coach_upgrades = [COACHES[card_id] for card_id in coaches]
    shop._offers[T] = [None] * 4
    shop._offers[P] = [None] * 4
    shop._transfer_offer_stats = {}
    return shop


def _offer(shop, card, section=T, index=0):
    shop._offers[section][index] = card
    shop._note_new_offer(card)
    return card


def _copies(*card_ids, prefix="x"):
    return tuple(FootballCardCopy(f"{prefix}:{i}", card_id) for i, card_id in enumerate(card_ids))


def _coach_yards(sim, play) -> float:
    return coach_play_yards(sim.state, OffensivePlayAction(play), sim.state.possession)


def _estimate(state, play, side=A):
    return calculate_match_play_estimate(state, OffensivePlayAction(play), offense_side=side)


# -- coaches on a drive -------------------------------------------------------------------

def test_balanced_attack_pays_only_when_the_kind_of_play_switches() -> None:
    sim = simulator(team_a_coach_upgrades=_fx("balanced_attack"))
    assert _coach_yards(sim, "inside_run_rb") == _coach_yards(sim, "deep_pass_qb") == 0  # a drive's first play
    snap(sim, "inside_run_rb", yards=3)
    assert _coach_yards(sim, "outside_run_qb") == 0
    assert _coach_yards(sim, "short_pass_wr") == 2
    snap(sim, "short_pass_wr", yards=3)
    assert _coach_yards(sim, "deep_pass_qb") == 0
    assert _coach_yards(sim, "inside_run_rb") == 2


def test_keep_the_chains_adds_a_yard_per_first_down_up_to_three() -> None:
    sim = simulator(team_a_coach_upgrades=_fx("keep_the_chains"), offense_field_position=10.0)
    seen = [_coach_yards(sim, "inside_run_rb")]
    for play in ("inside_run_rb", "deep_pass_qb", "outside_run_qb", "short_pass_wr"):
        snap(sim, play, yards=12)
        seen.append(_coach_yards(sim, "inside_run_rb"))
    assert seen == [0, 1, 2, 3, 3]
    assert drive_first_downs(sim.state, A) == 4
    snap(sim, "inside_run_rb", yards=1)  # no first down: nothing more, nothing lost
    assert _coach_yards(sim, "inside_run_rb") == 3


@pytest.mark.parametrize("coach", ("balanced_attack", "keep_the_chains"))
def test_the_drive_coaches_start_over_on_the_next_drive(coach) -> None:
    sim = simulator(team_a_coach_upgrades=_fx(coach), offense_field_position=10.0)
    snap(sim, "inside_run_rb", yards=12)
    assert _coach_yards(sim, "deep_pass_qb") > 0
    snap(sim, "inside_run_rb", yards=80)  # a touchdown ends the drive
    assert sim.state.awaited_action is FootballAwaitedAction.CONVERSION
    sim.resolve_conversion(FootballConversionAction.EXTRA_POINT)
    # The rival's drive ends in a score, then A has the ball again.
    sim.state = replace(sim.state, team_b_coach_upgrades=_fx(coach))
    if sim.state.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
        sim.select_defensive_scheme(DefensiveSchemeAction.STOP_INSIDE_RUN_DL)
    assert sim.state.possession is B
    assert _coach_yards(sim, "deep_pass_qb") == _coach_yards(sim, "inside_run_rb") == 0


def test_overturned_snaps_and_tries_do_not_count() -> None:
    sim = simulator(team_a_coach_upgrades=_fx("balanced_attack", "keep_the_chains"),
                    offense_field_position=50.0)
    snap(sim, "inside_run_rb", yards=12)
    snap(sim, "deep_pass_qb", yards=12)
    assert (_coach_yards(sim, "inside_run_rb"), _coach_yards(sim, "deep_pass_qb")) == (4, 2)
    with_hand(sim, A, ["challenge"])
    copy_id = next(c.copy_id for c in sim.state.team_a_offense_deck.hand if c.card_id == "challenge")
    sim.resolve_bonus_card(copy_id)  # overturns the deep pass: the run is the last play again
    assert sim.state.match_events[-1].reverses_event_sequences
    assert (_coach_yards(sim, "inside_run_rb"), _coach_yards(sim, "deep_pass_qb")) == (1, 3)
    snap(sim, "inside_run_rb", yards=60)  # a touchdown, then a two-point pass
    before = drive_first_downs(sim.state, A)
    ensure_in_hand(sim, A, "deep_pass_qb")
    sim.resolve_conversion(FootballConversionAction.TWO_POINT, OffensivePlayAction.DEEP_PASS_QB)
    assert drive_first_downs(sim.state, A) <= before


@pytest.mark.parametrize(("cards", "on"), ((8, True), (9, False)))
def test_small_playbook_counts_every_owned_offensive_card(cards, on) -> None:
    plays = ["inside_run_rb", "deep_pass_qb", "outside_run_qb", "short_pass_wr", "deep_pass_ol", "outside_run_wr"]
    plays += ["offensive_draw", "breather", "breather"][: cards - 6]  # bonus and energy cards count
    state = match(team_a_offense_deck=deck("a:o", plays, 6), team_a_coach_upgrades=_fx("small_playbook"))
    sim = FootballMatchSimulator(state)
    assert len(sim.state.team_a_offense_deck.owned) == cards
    assert _coach_yards(sim, "inside_run_rb") == (2 if on else 0)


# -- coaches fixed at the start of a match --------------------------------------------------

@pytest.mark.parametrize(("ap", "power"), ((0, 0), (4, 0), (5, 1), (9, 1), (24, 4), (25, 5), (99, 5)))
def test_war_chest_gives_a_point_per_five_ap(ap, power) -> None:
    assert match_start_power(_fx("war_chest"), saved_ap=ap) == power


@pytest.mark.parametrize(("streak", "power"), ((0, 0), (1, 1), (5, 5), (9, 5)))
def test_win_streak_gives_a_point_per_win(streak, power) -> None:
    assert match_start_power(_fx("win_streak"), saved_ap=0, win_streak=streak) == power


def test_coach_of_the_year_counts_the_other_coaches() -> None:
    other = ("war_chest", "iron_lungs", "small_playbook", "special_teams_coach")
    for count in range(5):
        effects = _fx("coach_of_the_year", *other[:count])
        assert match_start_power(effects, saved_ap=0) == 2 * count


def _history(*outcomes):
    return tuple(FootballSeasonGame(week, outcome) if outcome is BYE else
                 FootballSeasonGame(week, outcome, 7, 3) for week, outcome in enumerate(outcomes, 1))


@pytest.mark.parametrize(("outcomes", "week", "streak"), (
    ((), 1, 0),
    ((W, W, W), 4, 3),
    ((W, W, L), 4, 0),       # a loss resets it
    ((W, L, W, W), 5, 2),
    ((W, W, BYE, W), 5, 3),  # a Bye Week neither adds nor breaks
    ((W, W, BYE), 4, 2),
    ((L, *[W] * 9), 11, 9),
    ((L, *[W] * 9), 13, 11),  # both playoff wins count
))
def test_the_wins_in_a_row_before_a_match(outcomes, week, streak) -> None:
    assert win_streak(_history(*outcomes), week) == streak


def _to_shop(seed=4) -> FootballGameController:
    controller, rng = new_controller(seed), random.Random(seed)
    while controller.state.phase is not FootballRunPhase.PRE_MATCH_SHOP:
        assert step(controller, rng)
    return controller


def test_the_match_fixes_the_power_and_saves_it() -> None:
    controller = _to_shop()
    shop = controller._shop
    shop._remaining_ap = 11
    shop._owned_coach_upgrades = [COACHES[i] for i in ("war_chest", "coach_of_the_year", "win_streak")]
    match = controller.finish_shop().match
    assert match.team_a_coach_power == 2 + 4 + 0  # 11 AP, two other coaches, no wins yet
    assert coach_flat_power(match, A) == 6
    restored = FootballGameController.from_save_data(json.loads(json.dumps(controller.to_save_data())))
    assert restored.state.match.team_a_coach_power == 6
    assert restored.to_save_data() == controller.to_save_data()


@pytest.mark.parametrize("side", (A, B))
def test_fixed_power_is_added_before_energy_and_shows_in_the_blind_estimate(side) -> None:
    sim = simulator()
    boosted = replace(sim.state, **{f"{side.value}_coach_power": 5.0})
    play = OffensivePlayAction.INSIDE_RUN_RB
    plain = calculate_match_play_estimate(sim.state, play, offense_side=A)
    with_power = calculate_match_play_estimate(boosted, play, offense_side=A)
    assert (with_power.matchup.offense > plain.matchup.offense) is (side is A)
    assert (with_power.matchup.defense > plain.matchup.defense) is (side is B)
    # A tired player keeps the same share of it as of his own power.
    flat = dict(offense_card_power=5.0) if side is A else dict(defense_card_power=5.0)
    expected = calculate_matchup_power(sim.state.team_a, sim.state.team_b, play,
                                       DefensiveSchemeAction.STOP_INSIDE_RUN_DL, **flat)
    assert (with_power.matchup.offense, with_power.matchup.defense) == pytest.approx(
        (expected.offense, expected.defense))
    blind, blind_power = (calculate_blind_play_estimate(state, play, offense_side=A).yards_on_success
                          for state in (sim.state, boosted))
    assert (blind_power > blind) is (side is A) and blind_power != blind


@pytest.mark.parametrize("coaches", (
    ("balanced_attack",), ("keep_the_chains",), ("small_playbook",),
    ("balanced_attack", "keep_the_chains", "vertical_threat"),
))
def test_the_estimate_is_what_a_play_gains(coaches) -> None:
    sim = simulator(team_a_coach_upgrades=_fx(*coaches), offense_field_position=10.0)
    for play in ("inside_run_rb", "deep_pass_qb", "outside_run_qb", "deep_pass_qb"):
        expected = _estimate(sim.state, play).yards_on_success
        blind = calculate_blind_play_estimate(sim.state, OffensivePlayAction(play), offense_side=A)
        # The blind estimate holds the same coach yards whatever the rival called.
        for scheme in DefensiveSchemeAction:
            other = replace(sim.state, current_drive_defensive_scheme=scheme)
            assert calculate_blind_play_estimate(other, OffensivePlayAction(play), offense_side=A) == blind
        before = len(sim.state.match_events)
        state = snap(sim, play)  # the middle of its range
        gained = next(e for e in state.match_events[before:] if e.play_result).play_result.yards_gained
        assert gained == pytest.approx(expected)
        if state.possession is not A:
            break


# -- five coaches, and selling ----------------------------------------------------------------

def test_a_sixth_coach_is_offered_but_refused_until_one_is_sold() -> None:
    shop = _shop(*FIVE)
    card = _offer(shop, COACHES["identity_offense"])
    slot = shop.state.section(T).slots[0]
    assert slot.card is card and slot.disabled_reason == "Sell a coach first."
    assert shop.state.coaches_full
    before = shop.state
    with pytest.raises(ValueError, match="Sell one first"):
        shop.buy_card(T, 0)
    assert shop.state == before
    shop.sell_coach("iron_lungs")
    assert shop.state.section(T).slots[0].disabled_reason is None
    shop.buy_card(T, 0)
    assert len(shop.state.owned_coach_upgrades) == MAX_OWNED_COACHES


@pytest.mark.parametrize(("price", "back"), ((3, 1), (4, 2), (6, 3)))
def test_a_sale_pays_half_the_price_rounded_down(price, back) -> None:
    assert coach_sale_price(price) == back
    card = next(card for card in COACH_UPGRADE_CATALOG if card.cost == price)
    shop = _shop(card.card_id, ap=0)
    assert shop.sell_coach(card.card_id).remaining_ap == back
    assert shop.state.owned_coach_upgrades == ()
    with pytest.raises(ValueError):
        shop.sell_coach(card.card_id)


def test_a_sold_coach_can_come_back_from_the_next_draw_only() -> None:
    card = COACHES["two_minute_drill"]
    shop = FootballShop(roster("Shop"), seed=1, catalogs={T: (card,)}, game_number=1)
    shop.buy_card(T, card.card_id)
    shop.move_to_next_day()
    assert all(slot.card is None for slot in shop.state.section(T).slots)  # owned: not offered
    shop.sell_coach(card.card_id)
    assert all(slot.card is None for slot in shop.state.section(T).slots)  # not by itself
    shop.move_to_next_day()
    assert shop.state.section(T).slots[0].card is card
    shop.buy_card(T, card.card_id)
    assert shop.state.owned_coach_upgrades == (card,)


def test_a_coach_bought_and_sold_the_same_day_leaves_an_empty_slot() -> None:
    shop = _shop()
    _offer(shop, COACHES["two_minute_drill"])
    shop.buy_card(T, 0)
    shop.sell_coach("two_minute_drill")
    assert shop.state.section(T).slots[0].card is None
    restored = FootballShop.from_save_data(json.loads(json.dumps(shop.to_save_data())))
    assert restored.state == shop.state


def test_no_sale_while_a_card_pick_waits_or_after_the_shop_closes() -> None:
    shop = _shop("war_chest")
    removal = next(card for card in shop._catalogs[P] if card.is_removal)
    shop._offensive_deck += _copies("inside_run_rb")
    _offer(shop, removal, P)
    shop.buy_card(P, 0)
    with pytest.raises(ValueError):
        shop.sell_coach("war_chest")
    shop.cancel_card_removal()
    shop.finish()
    with pytest.raises(ValueError):
        shop.sell_coach("war_chest")
    assert [card.card_id for card in shop.state.owned_coach_upgrades] == ["war_chest"]


# -- Sponsors ---------------------------------------------------------------------------------

def test_a_sponsor_pays_every_later_shop_and_a_transfer_ends_it() -> None:
    shop = _shop(week=7, ap=4)
    _offer(shop, SPONSORS[QB])
    assert shop.buy_card(T, 0).remaining_ap == 0  # nothing now
    assert shop.state.sponsors == (QB,) and shop.state.future_shop_ap_bonus == 1
    shop.finish()
    assert shop.open_next_visit(8).remaining_ap == 13
    shop.finish()
    assert shop.open_next_visit(9).remaining_ap == 26
    other = next(card for card in TRANSFER_CATALOG if card.transfer.position is FootballPosition.RB)
    _offer(shop, other)
    assert not shop.state.transfer_loss(other.transfer.position).sponsor
    shop.buy_card(T, 0)
    assert shop.state.sponsors == (QB,)
    transfer = next(card for card in TRANSFER_CATALOG if card.transfer.position is QB)
    _offer(shop, transfer, index=1)
    assert shop.state.transfer_loss(QB).sponsor
    shop.buy_card(T, 1)
    assert shop.state.sponsors == () and shop.state.future_shop_ap_bonus == 0


def _sponsor_can_be_offered(shop) -> set[FootballPosition]:
    return {card.sponsor for card in SPONSOR_CATALOG if shop._card_is_available(card)}


def test_sponsors_go_to_players_without_one_and_stop_before_the_championship() -> None:
    shop = _shop()
    shop._sponsors = [QB]
    assert _sponsor_can_be_offered(shop) == set(FootballPosition) - {QB}
    shop._sponsors = list(FootballPosition)
    assert _sponsor_can_be_offered(shop) == set() and shop.state.future_shop_ap_bonus == 8
    shop._sponsors = []
    shop._game_number = FINAL_GAME_NUMBER
    assert _sponsor_can_be_offered(shop) == set()


# -- Payday cards -----------------------------------------------------------------------------

@pytest.mark.parametrize(("offense", "expected"), (
    (("inside_run_rb",), 0), (("inside_run_rb", "outside_run_qb"), 1), (("inside_run_rb",) * 3, 1), (("inside_run_rb",) * 9, 4),
    (("inside_run_rb", "outside_run_wr", "deep_pass_qb", "offensive_draw", "breather"), 1),  # only runs count
))
def test_run_payday_pays_an_ap_per_two_runs(offense, expected) -> None:
    assert payday_payout(FootballPayday.RUN, _copies(*offense), ()) == expected


def test_each_payday_counts_its_own_kind_and_special_versions() -> None:
    from src.engine.football_enums import RUN_FAMILIES

    plays = _copies(*OFFENSIVE_PLAY_CATALOG)
    calls = _copies(*DEFENSIVE_SCHEME_CATALOG)
    runs = sum(d.family in RUN_FAMILIES for d in OFFENSIVE_PLAY_CATALOG.values())
    run_stops = sum(d.family in RUN_FAMILIES for d in DEFENSIVE_SCHEME_CATALOG.values())
    assert payday_payout(FootballPayday.RUN, plays, calls) == runs // 2 > 3
    assert payday_payout(FootballPayday.PASS, plays, calls) == (len(plays) - runs) // 2 > 3
    assert payday_payout(FootballPayday.RUN_STOP, plays, calls) == run_stops // 2 > 3
    assert payday_payout(FootballPayday.PASS_STOP, plays, calls) == (len(calls) - run_stops) // 2 > 3


def test_a_payday_needs_its_full_price_pays_at_once_and_never_joins_the_deck() -> None:
    shop = _shop(ap=1)
    shop._offensive_deck = _copies(*["inside_run_rb"] * 8, "deep_pass_qb", prefix="human")
    card = _offer(shop, PAYDAYS[FootballPayday.RUN], P)
    assert (card.cost, card.rarity.value) == (2, "uncommon")
    assert shop.state.payday_payout(card) == 4
    with pytest.raises(ValueError, match="exceeds"):
        shop.buy_card(P, 0)
    shop._remaining_ap = 2
    decks = shop.offensive_deck, shop.defensive_deck
    assert shop.buy_card(P, 0).remaining_ap == 4
    assert (shop.offensive_deck, shop.defensive_deck) == decks
    assert shop.state.section(P).slots[0].purchased
    # Never again this visit, on any later draw.
    shop._remaining_ap = 200
    for _ in range(12):
        shop.move_to_next_day()
        assert card not in [slot.card for slot in shop.state.section(P).slots]
    shop.finish()
    shop.open_next_visit(8)
    # A new visit starts over: only the ones it shows are used up.
    assert shop._paydays_offered == {c.card_id for c in shop._offers[P] if c is not None and c.payday}


# -- Bye Week ---------------------------------------------------------------------------------

def test_bye_week_is_a_card_once_a_run_not_a_coach() -> None:
    shop = _shop(*FIVE)
    _offer(shop, BYE_WEEK_CARD)
    state = shop.buy_card(T, 0)  # five coaches don't stop it
    assert state.bye_week is FootballByeWeek.PENDING and len(state.owned_coach_upgrades) == 5
    with pytest.raises(ValueError):
        shop.sell_coach("bye_week")
    assert not shop._card_is_available(BYE_WEEK_CARD)
    shop.use_bye_week()
    assert shop.state.bye_week is FootballByeWeek.USED
    assert not shop._card_is_available(BYE_WEEK_CARD)


# -- saves ------------------------------------------------------------------------------------

def test_a_shop_with_every_new_thing_round_trips_and_plays_on_the_same() -> None:
    shop = FootballShop(roster("Shop"), seed=6, game_number=8)
    shop._remaining_ap = 60
    for index, card in enumerate((COACHES["war_chest"], SPONSORS[QB], BYE_WEEK_CARD)):
        shop._offers[T] = [None if other is card else other for other in shop._offers[T]]
        _offer(shop, card, index=index)
        shop.buy_card(T, index)
    _offer(shop, PAYDAYS[FootballPayday.PASS_STOP], P)
    shop.buy_card(P, 0)
    shop.unlock_slot(T, 5)
    data = json.loads(json.dumps(shop.to_save_data()))
    restored = FootballShop.from_save_data(data)
    assert restored.state == shop.state and restored.to_save_data() == data
    for each in (shop, restored):
        each.move_to_next_day()
        each.sell_coach("war_chest")
        each.unlock_slot(T, 6)
        each.move_to_next_day()
        each.finish()
        each.open_next_visit(9)
    assert restored.to_save_data() == shop.to_save_data()


# -- rivals -----------------------------------------------------------------------------------

EASY, STANDARD, HARD = FootballAIDifficulty


def _rival_shop(*coaches, ap=20, week=8) -> FootballShop:
    shop = FootballShop(roster("Rival"), seed=2, game_number=week, deck_owner="ai:test")
    shop._owned_coach_upgrades = [COACHES[card_id] for card_id in coaches]
    shop._offers = {T: [None] * 4, P: [None] * 4}
    shop._remaining_ap = ap
    return shop


@pytest.mark.parametrize("difficulty", list(FootballAIDifficulty))
def test_rivals_never_want_a_win_streak_or_a_bye_week(difficulty) -> None:
    values = _TeamValues(_rival_shop(), difficulty)
    assert values.card_value(COACHES["win_streak"]) is None
    assert values.card_value(BYE_WEEK_CARD) is None
    for card in (*COACH_UPGRADE_CATALOG, *SPONSOR_CATALOG):
        if card.card_id != "win_streak":
            assert values.card_value(card) is not None, card.card_id
    # A Payday card is worth buying only when it pays more than its 2 AP.
    run_payday = PAYDAYS[FootballPayday.RUN]
    assert values.card_value(run_payday) is None
    values.shop._offensive_deck = _copies(*["inside_run_rb"] * 6)
    assert values.card_value(run_payday) > 0


@pytest.mark.parametrize("difficulty", list(FootballAIDifficulty))
def test_only_standard_and_hard_sell_a_weak_coach_for_a_better_one(difficulty) -> None:
    weak = ("tempo_install", "ball_security_clinic", "special_teams_coach", "iron_lungs",
            "fourth_quarter_conditioning")
    shop = _rival_shop(*weak)
    _offer(shop, COACHES["small_playbook"])  # 6 cards: +2 yards on every play
    policy = FootballAIShopPolicy(difficulty, random.Random(3))
    swaps = policy._coach_swaps(shop, _TeamValues(shop, difficulty))
    if difficulty is EASY:
        assert swaps == []
        return
    (_value, cost, action), = swaps
    assert action[4] == "tempo_install" and cost == 3 - 1  # after the sale's 1 AP
    # The same coach the other way round isn't worth it.
    shop = _rival_shop("small_playbook", "two_minute_drill", "front_seven_film", "keep_the_chains",
                       "balanced_attack")
    _offer(shop, COACHES["tempo_install"])
    assert policy._coach_swaps(shop, _TeamValues(shop, difficulty)) == []


@pytest.mark.slow
@shares_week13_rivals
def test_rivals_keep_to_the_rules_and_war_chest_reads_their_real_ap() -> None:
    bought: set[str] = set()
    for seed in range(8):
        for difficulty in FootballAIDifficulty:
            rival = week13_rival(seed, AI_TEAM_CATALOG[seed].team_id, difficulty)
            ids = [effect.upgrade_id for effect in rival.coach_upgrades]
            assert len(ids) == len(set(ids)) <= MAX_OWNED_COACHES
            assert "win_streak" not in ids
            names = [card_id for _week, card_id in rival.purchases]
            bought |= set(names)
            assert "bye_week" not in names and "win_streak" not in names
            assert rival.coach_power == match_start_power(rival.coach_upgrades, saved_ap=rival.saved_ap[-1])
            if difficulty is EASY:
                assert rival.coaches_sold == 0
    assert any(card_id.startswith("payday:") for card_id in bought)
    assert any(card_id.startswith("sponsor_") for card_id in bought)


# -- the playtest log ----------------------------------------------------------------------

def test_sales_paydays_and_sponsors_are_logged_without_names(tmp_path) -> None:
    from src.persistence.playtest_log import PlaytestLogFile
    from src.playtest_recorder import SHOP, PlaytestRecorder

    controller = _to_shop(9)
    shop = controller._shop
    shop._remaining_ap = 20
    shop._offers[T][0], shop._offers[T][1] = COACHES["two_minute_drill"], SPONSORS[QB]
    shop._offers[T][2:] = [None, None]
    shop._offers[P][0] = PAYDAYS[FootballPayday.RUN]
    log = PlaytestLogFile(tmp_path / "log.jsonl")
    recorder = PlaytestRecorder.start(log, False, controller.run_id, controller.state,
                                      source="new", now=lambda: 0.0)
    recorder.observe(controller.state, SHOP)
    for action in (lambda: controller.buy_shop_card(T, 0), lambda: controller.buy_shop_card(T, 1),
                   lambda: controller.buy_shop_card(P, 0), lambda: controller.sell_coach("two_minute_drill")):
        old = controller.state
        action()
        recorder.decision(old, controller.state)
    recorder._close_segment()
    events = {event["event"]: event for event in log.events()}
    payout = payday_payout(FootballPayday.RUN, shop.offensive_deck, shop.defensive_deck)
    assert (events["coach_sold"]["card_id"], events["coach_sold"]["ap"]) == ("two_minute_drill", 1)
    assert (events["payday"]["card_id"], events["payday"]["cost"], events["payday"]["ap"]) == (
        "payday:run", 2, payout)
    assert (events["sponsor"]["position"], events["sponsor"]["sponsors"]) == ("QB", 1)
    assert events["shop"]["ap_spent"] == 3 + 4 + 2
    text = json.dumps([events[name] for name in ("coach_sold", "payday", "sponsor")])
    names = [player.name for player in shop.roster.players.values()]
    assert not any(name in text for name in (*names, "Save Owls"))


def test_no_new_coach_text_hints_at_the_rivals_call() -> None:
    from src.ui.football_coach_upgrade_details import coach_upgrade_rows

    shop = _shop("war_chest").state
    for card in COACH_UPGRADE_CATALOG:
        text = " ".join(str(row[1]) for row in coach_upgrade_rows(card, shop, 3)).lower()
        assert "counter" not in text and "their call" not in text and "scheme" not in text
