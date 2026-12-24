"""Transfers (docs/transfers-proposal.md): catalog, shop, perks, saves, and the shop popup."""

from __future__ import annotations

import copy
import json
import random
from dataclasses import replace

import pygame
import pytest

from src.engine.football_rules import FAMILY_PROFILES
from src.engine.football_enums import FootballStopResult, FootballCardFamily
from src.engine.football import FootballPerkActivation
from src.engine.football_enums import (
    FootballAwaitedAction,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTransferTier,
    FootballTurnoverType,
    OffensivePlayAction,
)
from src.engine.football_roster import FootballPlayer
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_perk_context import scheme_keyed_defense
from src.engine.football_player_catalog import (
    PLAYER_TYPES_BY_ID,
    PLAYER_TYPES_BY_PERK,
    PLAYER_TYPES_BY_POSITION,
    TRANSFER_BASE_STATS,
    TRANSFER_PLAYER_TYPES,
    TRANSFER_TYPE_IDS,
    TRANSFER_TYPES_BY_POSITION,
    _transfer_base_from_rule,
    player_type_offer,
    roll_transfer_stats,
    transfer_player,
    transfer_stats_in_range,
)
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import PLAYER_UPGRADE_CATALOG, TRANSFER_CATALOG
from src.engine.football_shop_models import FootballShopRarity, FootballShopSection, FootballUpgradeDuration
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
)
from src.engine.save_data import UnsupportedSave
from src.ui.football_transfer_view import (
    POSITION_NAMES,
    confirm_detail,
    confirm_question,
    leaves_strip,
)
from perk_helpers import A, B, K, fired, last_play, simulator, snap

# Player perks are paused in the game until step 25; their code is kept working here.
pytestmark = pytest.mark.usefixtures("player_perks_on")

P = FootballPosition
RARE, VERY_RARE = FootballTransferTier.RARE, FootballTransferTier.VERY_RARE
PLAYERS = FootballShopSection.TEAM
VERY_RARE_PERKS = (
    K.SHORT_MEMORY, K.SECOND_GEAR, K.SPECTACULAR_GRAB, K.PUSH_THE_PILE,
    K.WRECKING_BALL, K.FILM_STUDY, K.HOUSE_CALL, K.ANGLE_TACKLE,
)


def _money_down(sim, down: int, to_go: float) -> None:
    """Set the next snap's down and distance (and await an offensive play)."""
    sim.state = replace(sim.state, down=down, yards_to_go=to_go,
                        awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY)


# Rare Transfers unlock at the shop before week 5, Very Rare ones at week 7.
ALL_TRANSFERS_GAME = 8  # past week 7, whose shop opens with the unlock popup


def _roster(seed: int = 3):
    return FootballAI(A, FootballAIDifficulty.STANDARD, seed, "Home").generate_opponent_roster()


def _transfer_shop(*, tier=None, game_number: int = ALL_TRANSFERS_GAME, roster=None):
    """A real shop (default catalogs) whose first visit offers a Transfer."""
    for seed in range(5000):
        shop = FootballShop(roster or _roster(), seed, game_number=game_number)
        for card in shop._offers[PLAYERS]:
            if card is not None and card.transfer is not None and (
                tier is None or card.transfer.tier is tier
            ):
                return shop, card
    raise AssertionError("No Transfer offer in 5000 seeds.")


# -- catalog -------------------------------------------------------------------------


def test_eight_transfer_only_types_one_per_position_never_drafted() -> None:
    assert len(TRANSFER_PLAYER_TYPES) == 8 and set(TRANSFER_TYPES_BY_POSITION) == set(P)
    for position, player_type in TRANSFER_TYPES_BY_POSITION.items():
        assert player_type.specialist and player_type.position is position
        assert player_type.perk.kind in VERY_RARE_PERKS
        assert PLAYER_TYPES_BY_ID[player_type.type_id] is player_type
        assert PLAYER_TYPES_BY_PERK[player_type.perk.kind] is player_type
        assert player_type not in PLAYER_TYPES_BY_POSITION[position]
    rng = random.Random(1)
    for _ in range(300):
        for position in P:
            assert not {item.type_id for item in player_type_offer(position, rng)} & TRANSFER_TYPE_IDS


def test_transfer_base_stats_follow_the_ten_and_twenty_percent_rule() -> None:
    assert TRANSFER_BASE_STATS[P.QB][RARE] == (58, 6, 57)
    assert TRANSFER_BASE_STATS[P.QB][VERY_RARE] == (64, 6, 62)
    assert TRANSFER_BASE_STATS[P.O_LINE][VERY_RARE] == (65, 8, 72)
    for position in P:
        for tier in FootballTransferTier:
            assert TRANSFER_BASE_STATS[position][tier] == _transfer_base_from_rule(position, tier)
        assert TRANSFER_TYPES_BY_POSITION[position].base_power == TRANSFER_BASE_STATS[position][VERY_RARE][0]


def test_rolls_stay_inside_the_draft_spread() -> None:
    rng = random.Random(7)
    seen = set()
    for _ in range(400):
        stats = roll_transfer_stats(P.QB, RARE, rng)
        seen.add(stats)
        assert transfer_stats_in_range(P.QB, RARE, stats)
        assert 56 <= stats[0] <= 60 and 5 <= stats[1] <= 7 and 54 <= stats[2] <= 60
    assert len(seen) > 30
    assert not transfer_stats_in_range(P.QB, RARE, (61, 6, 57))
    assert not transfer_stats_in_range(P.QB, RARE, (58.0, 6, 57))


def test_transfer_players_validate_their_tier_and_type() -> None:
    rare = transfer_player(P.QB, RARE, "qb_oline_pocket_anchor", (59, 6, 55))
    assert (rare.power, rare.volatility, rare.stamina) == (59.0, 0.06, 0.55)
    assert rare.transfer is RARE and rare.name == "Pocket Anchor"
    very_rare = transfer_player(P.QB, VERY_RARE, None, (64, 6, 62))
    assert very_rare.player_type_id == "transfer_qb_gunslinger"
    with pytest.raises(ValueError):
        transfer_player(P.QB, RARE, "basic_qb", (58, 6, 57))  # Basic is never a Transfer
    with pytest.raises(ValueError):
        transfer_player(P.QB, RARE, "transfer_qb_gunslinger", (58, 6, 57))
    with pytest.raises(ValueError):
        transfer_player(P.RB, RARE, "qb_oline_pocket_anchor", (61, 9, 57))
    with pytest.raises(ValueError):  # a transfer-only type must carry the Very Rare flag
        replace(very_rare, transfer=None)
    with pytest.raises(ValueError):
        replace(rare, transfer=VERY_RARE)


def test_transfer_players_round_trip_through_save_data() -> None:
    player = transfer_player(P.CORNERBACKS, VERY_RARE, None, (62, 6, 67))
    data = player.to_save_data()
    assert data["transfer"] == "very_rare"
    assert FootballPlayer.from_save_data(data) == player
    plain = _roster().players[P.QB]
    assert "transfer" not in plain.to_save_data()
    with pytest.raises(UnsupportedSave):
        FootballPlayer.from_save_data({**data, "transfer": "legendary"})
    with pytest.raises(UnsupportedSave):
        FootballPlayer.from_save_data({**data, "transfer": "rare"})


# -- shop ----------------------------------------------------------------------------


def test_transfer_catalog_has_48_rare_and_8_very_rare_cards() -> None:
    rare = [card for card in TRANSFER_CATALOG if card.transfer.tier is RARE]
    very_rare = [card for card in TRANSFER_CATALOG if card.transfer.tier is VERY_RARE]
    assert len(rare) == 48 and len(very_rare) == 8
    assert all(card.cost == 4 and card.rarity.value == "rare" for card in rare)
    assert all(card.cost == 6 and card.rarity.value == "very_rare" for card in very_rare)
    assert len({card.card_id for card in TRANSFER_CATALOG}) == 56
    assert not set(TRANSFER_CATALOG) & set(PLAYER_UPGRADE_CATALOG)
    # Rare Transfers are exactly the drafted specialists (never a Basic); card IDs unchanged.
    specialists = {t.type_id for t in PLAYER_TYPES_BY_ID.values()
                   if t.specialist and t.type_id not in TRANSFER_TYPE_IDS}
    assert {card.transfer.type_id for card in rare} == specialists


def test_rare_transfer_needs_a_drafted_specialist_and_never_a_basic() -> None:
    from src.engine.football_player_catalog import BASIC_PLAYER_TYPES, transfer_player_type

    for basic in BASIC_PLAYER_TYPES:
        with pytest.raises(ValueError, match="drafted specialist"):
            transfer_player_type(basic.position, RARE, basic.type_id)
        with pytest.raises(ValueError, match="drafted specialist"):
            FootballPlayer(basic.name, basic.position, 60.0, 0.1, 0.5, basic.type_id, transfer=RARE)
    for position in P:
        for player_type in PLAYER_TYPES_BY_POSITION[position]:
            if player_type.specialist:
                assert transfer_player_type(position, RARE, player_type.type_id) is player_type
        very_rare = TRANSFER_TYPES_BY_POSITION[position]
        with pytest.raises(ValueError, match="drafted specialist"):
            transfer_player_type(position, RARE, very_rare.type_id)


@pytest.mark.slow
def test_offer_rate_matches_one_entry_per_position() -> None:
    slots = transfers = very_rare = 0
    for seed in range(3000):
        shop = FootballShop(_roster(), seed, game_number=7)
        for card in shop._offers[PLAYERS]:
            slots += 1
            if card is not None and card.transfer is not None:
                transfers += 1
                very_rare += card.transfer.tier is VERY_RARE
        positions = [card.transfer.position for card in shop._offers[PLAYERS]
                     if card is not None and card.transfer is not None]
        assert len(positions) == len(set(positions))  # one visible Transfer per position
    # Plan step 22H: every item equally likely, and one position's Transfers of one
    # rarity are one item, so 8 Rare (when the drafted player is a specialist) and 8
    # Very Rare entries stand beside the player upgrades.
    shop = FootballShop(_roster(), 1, game_number=7)
    eligible = [card for card in shop._catalogs[PLAYERS] if shop._card_is_available(card)]
    entries = {(card.transfer.position, card.rarity) for card in eligible if card.transfer is not None}
    upgrades = sum(card.transfer is None for card in eligible)
    expected = len(entries) / (len(entries) + upgrades)
    assert transfers / slots == pytest.approx(expected, abs=0.012)  # over 4 sd
    share = sum(rarity is FootballShopRarity.VERY_RARE for _position, rarity in entries) / len(entries)
    assert very_rare / transfers == pytest.approx(share, abs=0.08)


@pytest.mark.slow
def test_buying_a_transfer_replaces_the_player_and_drops_their_upgrades() -> None:
    shop, card = _transfer_shop(tier=RARE)
    position = card.transfer.position
    permanent = next(c for c in PLAYER_UPGRADE_CATALOG if c.upgrade.position is position
                     and c.upgrade.duration is FootballUpgradeDuration.PERMANENT)
    temporary = next(c for c in PLAYER_UPGRADE_CATALOG if c.upgrade.position is position
                     and c.upgrade.duration is FootballUpgradeDuration.TEMPORARY)
    other = next(c for c in PLAYER_UPGRADE_CATALOG if c.upgrade.position is not position)
    shop._run_purchased_upgrades = [permanent.upgrade, temporary.upgrade, other.upgrade]
    shop._pending_player_upgrades = [temporary.upgrade]
    loss = shop.state.transfer_loss(position)
    assert loss.permanent_upgrades == (permanent.upgrade,) and loss.pending_upgrades == (temporary.upgrade,)
    stats = shop.state.transfer_stats(card)
    state = shop.buy_card(PLAYERS, card.card_id)
    player = state.roster.players[position]
    assert player.transfer is RARE and player.player_type_id == card.transfer.type_id
    assert (player.power, round(player.volatility * 100), round(player.stamina * 100)) == stats
    assert state.run_purchased_upgrades == (other.upgrade,)
    assert state.pending_player_upgrades == ()
    assert state.remaining_ap == 12 - 4
    slot = next(s for s in state.section(PLAYERS).slots if s.card is card)
    assert slot.purchased
    with pytest.raises(ValueError):
        shop.buy_card(PLAYERS, card.card_id)
    # That position is never offered another Transfer, at either tier.
    shop._remaining_ap = 300 * 301 // 2  # Next Day costs 1, 2, 3, ...
    for _ in range(300):
        shop.move_to_next_day()
        for offered in shop._offers[PLAYERS]:
            assert offered is None or offered.transfer is None or offered.transfer.position is not position


@pytest.mark.slow
def test_every_position_filled_leaves_only_stat_cards() -> None:
    roster = _roster()
    players = {position: transfer_player(position, VERY_RARE, None, TRANSFER_BASE_STATS[position][VERY_RARE])
               for position in P}
    roster = replace(roster, players=players)
    for seed in range(400):
        shop = FootballShop(roster, seed, game_number=6)
        assert all(card is not None and card.transfer is None for card in shop._offers[PLAYERS])


def test_next_day_rerolls_stats_and_a_pending_removal_blocks_the_buy() -> None:
    shop, card = _transfer_shop()
    shop._pending_removal = next(c for c in shop._catalogs[FootballShopSection.PLAYBOOK] if c.is_removal)
    with pytest.raises(ValueError):
        shop.buy_card(PLAYERS, card.card_id)
    shop._pending_removal = None
    shop.move_to_next_day()
    assert set(shop.state.transfer_offer_stats) == {
        c.card_id for c in shop._offers[PLAYERS] if c is not None and c.transfer is not None
    }


def test_shop_save_keeps_offer_stats_and_continues_identically() -> None:
    shop, card = _transfer_shop()
    data = json.loads(json.dumps(shop.to_save_data()))
    assert data["transfer_offer_stats"][card.card_id] == list(shop.state.transfer_stats(card))
    restored = FootballShop.from_save_data(data)
    assert restored.state.transfer_offer_stats == shop.state.transfer_offer_stats
    restored.move_to_next_day()
    shop.move_to_next_day()
    assert restored.to_save_data() == shop.to_save_data()
    broken = copy.deepcopy(data)
    broken["transfer_offer_stats"][card.card_id] = [99, 1, 99]
    with pytest.raises(UnsupportedSave):
        FootballShop.from_save_data(broken)
    missing = copy.deepcopy(data)
    missing["transfer_offer_stats"] = {}
    with pytest.raises(UnsupportedSave):
        FootballShop.from_save_data(missing)
    old = copy.deepcopy(data)
    old.pop("transfer_offer_stats")
    old["offers"][PLAYERS.value] = [c.card_id for c in PLAYER_UPGRADE_CATALOG[:4]]
    assert FootballShop.from_save_data(old).state.transfer_offer_stats == {}


def test_controller_records_the_signed_transfer_as_the_starting_player(tmp_path) -> None:
    from src.engine.football_controller import FootballGameController
    from src.engine.football_team_builder import PLAYER_DRAFT_ORDER

    controller = FootballGameController(
        "Human Team", difficulty=FootballAIDifficulty.STANDARD,
        builder_seed=1, shop_seed=2, ai_seed=3, match_seed=4,
    )
    controller.choose_coach(0)
    for position in PLAYER_DRAFT_ORDER:
        controller.choose_player(position, 0)
    shop = controller._shop
    shop._game_number = ALL_TRANSFERS_GAME
    card = next(c for c in TRANSFER_CATALOG if c.transfer.tier is VERY_RARE and c.transfer.position is P.WR)
    shop._offers[PLAYERS][0] = card
    shop._transfer_offer_stats[card.card_id] = TRANSFER_BASE_STATS[P.WR][VERY_RARE]
    controller.buy_shop_card(PLAYERS, card.card_id)
    starting = controller.state.drafted_players[P.WR]
    assert starting.transfer is VERY_RARE and starting == controller.state.shop.roster.players[P.WR]
    restored = FootballGameController.from_save_data(json.loads(json.dumps(controller.to_save_data())))
    assert restored.state.drafted_players[P.WR] == starting


# -- the eight Very Rare perks ---------------------------------------------------------


def test_no_very_rare_perk_depends_on_the_secret_call() -> None:
    for kind in VERY_RARE_PERKS:
        for team in (A, B):
            for applied in (False, True):
                assert scheme_keyed_defense(FootballPerkActivation(kind, team, 0.0, applied)) is None


def test_short_memory_erases_the_first_qb_interception_or_fumble() -> None:
    sim = simulator((K.SHORT_MEMORY,), scheme="stop_inside_run_dl")
    state = snap(sim, "deep_pass_qb", randoms=("turnover",))  # interception band
    result = last_play(state).play_result
    assert result.incomplete and not result.turnover and state.possession is A and state.down == 2
    assert fired(last_play(state), K.SHORT_MEMORY, A)
    assert last_play(snap(sim, "deep_pass_qb", randoms=("turnover",))).play_result.turnover  # 1/game
    run = simulator((K.SHORT_MEMORY,), scheme="stop_deep_pass_s")
    state = snap(run, "outside_run_qb", randoms=("turnover",))  # the fumble roll
    result = last_play(state).play_result
    assert not result.turnover and result.yards_gained == 0.0 and state.possession is A
    assert fired(last_play(state), K.SHORT_MEMORY, A)
    no_qb = simulator((K.SHORT_MEMORY,), scheme="stop_deep_pass_s")
    assert last_play(snap(no_qb, "inside_run_rb", randoms=("turnover",))).play_result.turnover


def test_pass_pro_goes_first_and_saves_short_memory() -> None:
    sim = simulator((K.PASS_PRO, K.SHORT_MEMORY), scheme="stop_inside_run_dl")
    first = last_play(snap(sim, "deep_pass_qb", randoms=("turnover",)))
    assert fired(first, K.PASS_PRO) and not fired(first, K.SHORT_MEMORY)
    second = last_play(snap(sim, "deep_pass_qb", randoms=("turnover",)))
    assert fired(second, K.SHORT_MEMORY) and second.play_result.incomplete


def test_second_gear_turns_one_long_run_into_a_breakaway() -> None:
    sim = simulator((K.SECOND_GEAR,), scheme="stop_deep_pass_s", offense_field_position=20.0)
    state = snap(sim, "inside_run_rb", yards=9.0)
    result = last_play(state).play_result
    assert result.breakaway and result.yards_gained == pytest.approx(28.5)  # mid of 15-42
    assert fired(last_play(state), K.SECOND_GEAR, A)[0].value == pytest.approx(19.5)
    assert last_play(snap(sim, "inside_run_rb", yards=9.0)).play_result.yards_gained == pytest.approx(9.0)
    short = simulator((K.SECOND_GEAR,), scheme="stop_deep_pass_s")
    assert not fired(last_play(snap(short, "inside_run_rb", yards=7.0)), K.SECOND_GEAR)
    passing = simulator((K.SECOND_GEAR,), scheme="stop_deep_pass_s")
    assert not fired(last_play(snap(passing, "short_pass_wr", yards=9.0)), K.SECOND_GEAR)


def test_spectacular_grab_catches_a_money_down_miss_for_a_first_down() -> None:
    sim = simulator((K.SPECTACULAR_GRAB,), scheme="stop_inside_run_dl")
    _money_down(sim, 3, 7.0)
    state = snap(sim, "deep_pass_wr", randoms=("incomplete",), yards=3.0)
    result = last_play(state).play_result
    assert not result.incomplete and result.yards_gained == pytest.approx(
        FAMILY_PROFILES[FootballCardFamily.DEEP_PASS].gain[0]) and state.down == 1
    assert fired(last_play(state), K.SPECTACULAR_GRAB, A)
    second_down = simulator((K.SPECTACULAR_GRAB,), scheme="stop_inside_run_dl")
    second_down.state = replace(second_down.state, down=2)
    assert last_play(snap(second_down, "deep_pass_wr", randoms=("incomplete",))).play_result.incomplete
    goal = simulator((K.SPECTACULAR_GRAB,), scheme="stop_inside_run_dl", offense_field_position=95.0)
    goal.state = replace(goal.state, down=3, yards_to_go=5.0)
    assert last_play(snap(goal, "deep_pass_wr", randoms=("incomplete",))).play_result.incomplete
    tip = simulator((K.SPECTACULAR_GRAB,), (K.TIP_DRILL,), scheme="stop_deep_pass_dl")
    tip.state = replace(tip.state, down=3, yards_to_go=7.0)
    caught = last_play(snap(tip, "deep_pass_qb", randoms=("incomplete",)))
    assert not caught.play_result.turnover and not fired(caught, K.TIP_DRILL)


def test_push_the_pile_converts_short_yardage_once_per_half() -> None:
    sim = simulator((K.PUSH_THE_PILE,), scheme="stop_deep_pass_s")
    _money_down(sim, 3, 3.0)
    state = snap(sim, "inside_run_rb", yards=1.0)
    assert last_play(state).play_result.yards_gained == pytest.approx(3.0) and state.down == 1
    assert fired(last_play(state), K.PUSH_THE_PILE, A)[0].value == pytest.approx(2.0)
    _money_down(sim, 3, 2.0)
    assert last_play(snap(sim, "inside_run_rb", yards=1.0)).play_result.yards_gained == pytest.approx(1.0)
    goal = simulator((K.PUSH_THE_PILE,), scheme="stop_deep_pass_s", offense_field_position=98.0)
    goal.state = replace(goal.state, down=4, yards_to_go=2.0)
    assert last_play(snap(goal, "outside_run_rb", yards=1.0)).points_scored == 6
    quick_pass = simulator((K.PUSH_THE_PILE,), scheme="stop_inside_run_dl")
    quick_pass.state = replace(quick_pass.state, down=3, yards_to_go=4.0)
    assert fired(last_play(snap(quick_pass, "short_pass_ol", yards=2.0)), K.PUSH_THE_PILE)
    long = simulator((K.PUSH_THE_PILE,), scheme="stop_deep_pass_s")
    long.state = replace(long.state, down=3, yards_to_go=5.0)
    assert not fired(last_play(snap(long, "inside_run_rb", yards=1.0)), K.PUSH_THE_PILE)


def test_wrecking_ball_stuffs_the_first_money_down_run_and_wins() -> None:
    sim = simulator((K.PUSH_THE_PILE, K.FALL_FORWARD), (K.WRECKING_BALL,), scheme="stop_deep_pass_s")
    _money_down(sim, 3, 2.0)
    state = snap(sim, "inside_run_rb", yards=4.0)
    play = last_play(state)
    assert play.play_result.yards_gained == pytest.approx(-2.0)  # mid of a 1-3 yard loss
    assert fired(play, K.WRECKING_BALL, B)[0].value == pytest.approx(6.0)
    assert not fired(play, K.PUSH_THE_PILE) and not fired(play, K.FALL_FORWARD)
    _money_down(sim, 3, 2.0)
    assert last_play(snap(sim, "inside_run_rb", yards=4.0)).play_result.yards_gained > 0  # 1/game
    early = simulator((), (K.WRECKING_BALL,), scheme="stop_deep_pass_s")
    assert not fired(last_play(snap(early, "inside_run_rb", yards=4.0)), K.WRECKING_BALL)


def test_film_study_stops_the_first_third_down_whatever_the_call() -> None:
    sim = simulator((), (K.FILM_STUDY,), scheme="stop_deep_pass_s")
    rb_run = OffensivePlayAction("inside_run_rb")
    assert not calculate_match_play_estimate(sim.state, rb_run).matchup.result is FootballStopResult.BIG_STOP
    _money_down(sim, 3, 6.0)
    estimate = calculate_match_play_estimate(sim.state, rb_run)
    assert estimate.matchup.result is FootballStopResult.BIG_STOP
    blind = calculate_blind_play_estimate(sim.state, rb_run)
    assert all(component.matchup.result is FootballStopResult.BIG_STOP for _weight, component in blind.components)
    assert any(activation.kind is K.FILM_STUDY for activation in blind.player_perks)
    assert not calculate_match_play_estimate(sim.state, rb_run, is_conversion=True).player_perks
    state = snap(sim, "inside_run_rb", yards=2.0)
    assert fired(last_play(state), K.FILM_STUDY, B)
    _money_down(sim, 3, 6.0)
    assert not calculate_match_play_estimate(sim.state, rb_run).matchup.result is FootballStopResult.BIG_STOP  # 1/game


def test_film_study_is_spent_on_a_stopped_play() -> None:
    sim = simulator((), (K.FILM_STUDY,), scheme="stop_inside_run_dl")  # rb_run is stopped
    _money_down(sim, 3, 6.0)
    assert fired(last_play(snap(sim, "inside_run_rb", yards=2.0)), K.FILM_STUDY, B)
    _money_down(sim, 3, 6.0)
    assert not fired(last_play(snap(sim, "inside_run_rb", yards=2.0)), K.FILM_STUDY)  # spent


def test_house_call_returns_the_first_interception_for_a_touchdown() -> None:
    sim = simulator((), (K.HOUSE_CALL,), scheme="stop_inside_run_dl")
    state = snap(sim, "deep_pass_qb", randoms=("turnover",))
    play = last_play(state)
    assert play.play_result.turnover_type is FootballTurnoverType.INTERCEPTION
    assert play.points_scored == 6 and play.scoring_team is B and fired(play, K.HOUSE_CALL, B)
    # Once per game: the next interception (same game, history kept) is an ordinary one.
    sim.state = replace(sim.state, possession=A, down=1, yards_to_go=10.0,
                        offense_field_position=40.0,
                        awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY)
    second = last_play(snap(sim, "deep_pass_qb", randoms=("turnover",)))
    assert second.play_result.turnover and not second.points_scored
    assert not fired(second, K.HOUSE_CALL)
    erased = simulator((K.PASS_PRO,), (K.HOUSE_CALL,), scheme="stop_inside_run_dl")
    assert not fired(last_play(snap(erased, "deep_pass_qb", randoms=("turnover",))), K.HOUSE_CALL)


def test_angle_tackle_catches_a_breakaway_after_ten_yards() -> None:
    sim = simulator((), (K.ANGLE_TACKLE,), scheme="stop_inside_run_dl", offense_field_position=20.0)
    state = snap(sim, "deep_pass_qb", randoms=(0.99, 0.0), yards=9.0)  # the big-play roll breaks away
    result = last_play(state).play_result
    assert result.yards_gained == pytest.approx(10.0) and not result.breakaway
    assert fired(last_play(state), K.ANGLE_TACKLE, B)[0].value == pytest.approx(40.0)
    again = last_play(snap(sim, "deep_pass_qb", randoms=(0.99, 0.0), yards=9.0)).play_result
    assert again.breakaway  # 1/half
    goal = simulator((), (K.ANGLE_TACKLE,), scheme="stop_inside_run_dl", offense_field_position=92.0)
    near = last_play(snap(goal, "deep_pass_qb", randoms=(0.99, 0.0), yards=3.0))
    assert near.play_result.yards_gained == pytest.approx(7.0) and not near.points_scored
    lock = simulator((), (K.DEEP_LOCK, K.ANGLE_TACKLE), scheme="stop_deep_pass_cb", offense_field_position=20.0)
    # Stopped by the Deep call: no sack, a catch, then the breakaway roll.
    capped = last_play(snap(lock, "deep_pass_qb", randoms=(0.99, 0.0), yards=9.0))
    assert capped.play_result.yards_gained == pytest.approx(8.0) and not fired(capped, K.ANGLE_TACKLE)
    gear = simulator((K.SECOND_GEAR,), (K.ANGLE_TACKLE,), scheme="stop_deep_pass_s", offense_field_position=20.0)
    both = last_play(snap(gear, "inside_run_rb", yards=9.0))
    assert both.play_result.yards_gained == pytest.approx(10.0)
    assert fired(both, K.SECOND_GEAR) and fired(both, K.ANGLE_TACKLE)


def test_angle_tackle_refreshes_at_halftime() -> None:
    sim = simulator((), (K.ANGLE_TACKLE,), scheme="stop_inside_run_dl", offense_field_position=20.0)
    snap(sim, "deep_pass_qb", randoms=(0.99, 0.0), yards=9.0)
    sim.state = replace(sim.state, period=2, offense_field_position=20.0)
    result = last_play(snap(sim, "deep_pass_qb", randoms=(0.99, 0.0), yards=9.0)).play_result
    assert result.yards_gained == pytest.approx(10.0)


# -- popup wording and the shop flow -----------------------------------------------------


def test_popup_wording_names_the_position_and_current_type() -> None:
    roster = _roster()
    for position in P:
        question = confirm_question(position, roster.players[position])
        assert question.startswith(f"Are you sure you want to replace your {POSITION_NAMES[position]} - ")
        assert question.endswith("?")
    basic = next(t for t in PLAYER_TYPES_BY_POSITION[P.O_LINE] if not t.specialist)
    from src.engine.football_player_catalog import player_from_type

    assert confirm_question(P.O_LINE, player_from_type(basic)) == (
        "Are you sure you want to replace your O-Line - Basic O-Line?")
    shop, card = _transfer_shop()
    loss = shop.state.transfer_loss(card.transfer.position)
    incoming = shop.state.transfer_player(card)
    assert confirm_detail(incoming, loss).endswith("leaves with no upgrades.")
    assert leaves_strip(loss).startswith("LEAVES: ")


def _shop_with_transfer(desktop, tier=VERY_RARE, position=P.QB):
    shop = desktop.football_controller._shop
    shop._game_number = ALL_TRANSFERS_GAME
    card = next(c for c in TRANSFER_CATALOG if c.transfer.tier is tier and c.transfer.position is position)
    shop._offers[PLAYERS][0] = card
    shop._transfer_offer_stats = {card.card_id: TRANSFER_BASE_STATS[position][tier]}
    desktop.run_screen.state = desktop.football_controller.state
    return card


def _price_point(desktop, card_id):
    from test_football_shop_screens import _cards

    button = next(b for b in _cards(desktop, PLAYERS) if b.card_id == card_id)
    return button.click_rect.center


@pytest.mark.usefixtures("tips_seen")
def test_shop_popup_yes_buys_and_no_esc_or_outside_spend_nothing(tmp_path) -> None:
    from test_football_desktop import _assert_text_fits
    from test_football_shop_screens import _click, _draw, _key, _shop_desktop
    from src.ui.football_ui_kit import text_audit

    desktop = _shop_desktop(tmp_path)
    card = _shop_with_transfer(desktop)
    view = desktop.run_screen._shop_view()
    with text_audit() as records:
        _draw(desktop)
    _assert_text_fits(records)
    for close in ("no", "esc", "outside"):
        _click(desktop, _price_point(desktop, card.card_id))
        assert view.confirm_open
        with text_audit() as records:
            _draw(desktop)
        _assert_text_fits(records)
        texts = [text for text, *_ in records]
        assert "Are you sure you want to replace your QB - " in " ".join(texts)  # over two lines
        labels = [button.label for button in desktop.run_screen.buttons]
        assert labels == ["YES", "NO"] and desktop.run_screen.focus_index == 0
        if close == "no":
            _click(desktop, desktop.run_screen.buttons[1].rect.center)
        elif close == "esc":
            _key(desktop, pygame.K_ESCAPE)
        else:
            _click(desktop, (5, 5))
        _draw(desktop)
        assert not view.confirm_open and not desktop.run_screen.pause_open
        assert desktop.football_controller.state.shop.remaining_ap == 12
        assert desktop.football_controller.state.shop.roster.players[P.QB].transfer is None
    _click(desktop, _price_point(desktop, card.card_id))
    _draw(desktop)
    _click(desktop, desktop.run_screen.buttons[0].rect.center)
    state = desktop.football_controller.state
    assert state.shop.roster.players[P.QB].player_type_id == "transfer_qb_gunslinger"
    assert state.shop.remaining_ap == 12 - 6
    with text_audit() as records:
        _draw(desktop)
    _assert_text_fits(records)
    from test_football_desktop import _activate

    _activate(desktop, "DEPTH CHART")
    with text_audit() as records:
        _draw(desktop)
    _assert_text_fits(records)
    assert any("VERY RARE TRANSFER" in text or text == "GUNSLINGER" for text, *_ in records)


@pytest.mark.slow
@pytest.mark.usefixtures("tips_seen")
def test_every_transfer_card_and_inspect_panel_fits(tmp_path) -> None:
    from test_football_desktop import _assert_text_fits
    from test_football_shop_screens import _draw, _shop_desktop
    from src.ui.football_inspect import draw_inspect_panel
    from src.ui.football_ui_kit import text_audit

    desktop = _shop_desktop(tmp_path)
    view = desktop.run_screen._shop_view()
    for card in TRANSFER_CATALOG:
        _shop_with_transfer(desktop, card.transfer.tier, card.transfer.position)
        shop = desktop.football_controller._shop
        shop._offers[PLAYERS][0] = card
        shop._transfer_offer_stats = {card.card_id: TRANSFER_BASE_STATS[card.transfer.position][card.transfer.tier]}
        desktop.run_screen.state = desktop.football_controller.state
        with text_audit() as records:
            _draw(desktop)
            content, anchor = view._inspect_contents[(PLAYERS.value, 1)]
            draw_inspect_panel(pygame.Surface((1280, 720)), anchor, content,
                               pygame.Rect(12, 12, 1256, 696))
        _assert_text_fits(records)


@pytest.mark.usefixtures("tips_seen")
@pytest.mark.parametrize("tier", list(FootballTransferTier))
def test_a_bought_transfer_card_says_signed_and_never_leaves(tmp_path, tier) -> None:
    from test_football_desktop import _assert_text_fits
    from test_football_shop_screens import _click, _draw, _shop_desktop
    from src.ui.football_inspect import draw_inspect_panel
    from src.ui.football_transfer_view import SIGNED_TEXT, transfer_signed
    from src.ui.football_ui_kit import text_audit

    desktop = _shop_desktop(tmp_path)
    card = _shop_with_transfer(desktop, tier, P.WR)
    view = desktop.run_screen._shop_view()
    _click(desktop, _price_point(desktop, card.card_id))
    _draw(desktop)
    _click(desktop, desktop.run_screen.buttons[0].rect.center)  # YES
    shop = desktop.football_controller.state.shop
    assert shop.roster.players[P.WR].transfer is tier
    assert transfer_signed(shop, card)  # signed even without the PURCHASED flag
    with text_audit() as records:
        _draw(desktop)
        content, anchor = view._inspect_contents[(PLAYERS.value, 1)]
        draw_inspect_panel(pygame.Surface((1280, 720)), anchor, content, pygame.Rect(12, 12, 1256, 696))
    _assert_text_fits(records)
    texts = [text for text, *_ in records]
    assert SIGNED_TEXT in texts
    assert not any(text.startswith("LEAVES:") for text in texts)
    assert not any("replacing" in text.lower() or "you will lose" in text.lower() for text in texts)
    assert not any(heading == "You will lose" for heading, *_ in content.sections)
    assert any("joined at WR for the rest of the run" in body for _heading, body, *_ in content.sections)


@pytest.mark.usefixtures("tips_seen")
def test_an_unbought_transfer_card_still_lists_who_leaves(tmp_path) -> None:
    from test_football_shop_screens import _draw, _shop_desktop
    from src.ui.football_ui_kit import text_audit

    desktop = _shop_desktop(tmp_path)
    _shop_with_transfer(desktop, RARE, P.CORNERBACKS)
    view = desktop.run_screen._shop_view()
    with text_audit() as records:
        _draw(desktop)
    texts = [text for text, *_ in records]
    assert any(text.startswith("LEAVES:") for text in texts) and "SIGNED" not in texts
    content, _anchor = view._inspect_contents[(PLAYERS.value, 1)]
    assert any(heading == "You will lose" for heading, *_ in content.sections)


def test_the_ribbon_sits_in_the_tiles_bottom_half_clear_of_the_helmet() -> None:
    from src.ui.football_transfer_view import draw_transfer_ribbon

    surface = pygame.Surface((300, 200))
    for tile in (pygame.Rect(10, 10, 122, 96), pygame.Rect(10, 10, 200, 100), pygame.Rect(10, 10, 200, 60)):
        ribbon = draw_transfer_ribbon(surface, tile, VERY_RARE)
        assert tile.contains(ribbon) and ribbon.top >= tile.centery
        assert ribbon.left <= tile.left + 6 and ribbon.bottom <= tile.bottom - 6  # above the accent bar


def test_rare_transfers_of_the_replaced_types_carry_the_new_perks() -> None:
    # Plan step 22C kept these type and card IDs but gave each a new perk and name.
    new = {
        "qb_oline_silent_count": ("Clutch Passer", FootballPlayerPerkKind.CLOSER),
        "qb_wr_vertical_architect": ("Slow Starter", FootballPlayerPerkKind.WAKES_UP_LATE),
        "rb_qb_option_keeper": ("Momentum Back", FootballPlayerPerkKind.MOMENTUM),
        "wr_qb_route_technician": ("Decoy Receiver", FootballPlayerPerkKind.DECOY),
        "dline_lb_a_gap_plug": ("Sprint Rusher", FootballPlayerPerkKind.FRESH_LEGS),
        "cb_s_trail_corner": ("Captain Corner", FootballPlayerPerkKind.INSPIRE),
        "cb_dline_force_corner": ("Coaching Corner", FootballPlayerPerkKind.SIDELINE_HELP),
    }
    cards = {card.transfer.type_id: card for card in TRANSFER_CATALOG
             if card.transfer.tier is RARE and card.transfer.type_id in new}
    assert set(cards) == set(new)
    for type_id, (name, kind) in new.items():
        player_type = PLAYER_TYPES_BY_ID[type_id]
        assert player_type.name == name and player_type.perk.kind is kind
        card = cards[type_id]
        assert card.name.endswith(f"Transfer: {name}")
        assert name in card.description and f"({player_type.perk.name})" not in card.description  # paused
