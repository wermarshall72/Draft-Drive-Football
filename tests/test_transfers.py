"""Transfers: the shop's offers, players with one or two perks, saves, and the shop popup."""

from __future__ import annotations

import copy
import json
import random
from dataclasses import replace

import pygame
import pytest

from src.engine.football_enums import (
    FootballPlayerPerkKind as K,
    FootballPosition,
    FootballTeamSide,
    FootballTransferTier,
)
from src.engine.football_roster import FootballPlayer
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_player_catalog import (
    DRAFT_BASE_STATS,
    TRANSFER_BASE_STATS,
    TRANSFER_PERKS,
    is_transfer_roll,
    perks_for_position,
    player_name,
    roll_transfer,
)
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import PLAYER_UPGRADE_CATALOG, TRANSFER_CATALOG
from src.engine.football_shop_models import FootballShopRarity, FootballShopSection, FootballUpgradeDuration
from src.engine.save_data import UnsupportedSave
from src.ui.football_transfer_view import confirm_detail, confirm_question, leaves_strip, perk_lines
from tests.football_run_driver import hire

A = FootballTeamSide.TEAM_A
P = FootballPosition
RARE, VERY_RARE = FootballTransferTier.RARE, FootballTransferTier.VERY_RARE
PLAYERS = FootballShopSection.TEAM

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


# -- the players ---------------------------------------------------------------------


@pytest.mark.parametrize("tier", list(FootballTransferTier))
def test_a_transfer_rolls_better_stats_and_its_number_of_perks(tier) -> None:
    rng = random.Random(7)
    seen: set = set()
    for index in range(400):
        position = list(P)[index % 8]
        player = roll_transfer(position, tier, rng)
        assert is_transfer_roll(player, position, tier)
        assert len(set(player.perks)) == TRANSFER_PERKS[tier] == (1 if tier is RARE else 2)
        assert set(player.perks) <= {perk.kind for perk in perks_for_position(position)}
        seen.update(player.perks)
    assert seen == set(K)
    # About 10% (Rare) and 20% (Very Rare) better than a drafted player.
    better = 1.1 if tier is RARE else 1.2
    power, big_play, stamina = TRANSFER_BASE_STATS[tier]
    assert power == pytest.approx(DRAFT_BASE_STATS[0] * better, abs=0.7)
    assert big_play == pytest.approx(DRAFT_BASE_STATS[1] * better, abs=0.9)
    assert stamina == pytest.approx(DRAFT_BASE_STATS[2] * better, abs=0.7)
    assert not is_transfer_roll(replace(player, power=99.0), position, tier)


def test_transfer_players_round_trip_through_save_data() -> None:
    player = roll_transfer(P.CORNERBACKS, VERY_RARE, random.Random(2))
    data = player.to_save_data()
    assert data["transfer"] == "very_rare" and data["perks"] == [kind.value for kind in player.perks]
    assert FootballPlayer.from_save_data(data) == player
    assert "transfer" not in _roster().players[P.QB].to_save_data()
    for broken in ({"transfer": "legendary"}, {"transfer": "rare"}, {"perks": ["clutch", "brick_wall"]}):
        with pytest.raises(UnsupportedSave):
            FootballPlayer.from_save_data({**data, **broken})


# -- shop ----------------------------------------------------------------------------


def test_the_catalog_has_a_rare_and_a_very_rare_card_for_each_position() -> None:
    cards = {(card.transfer.position, card.transfer.tier): card for card in TRANSFER_CATALOG}
    assert len(cards) == len(TRANSFER_CATALOG) == len({card.card_id for card in TRANSFER_CATALOG}) == 16
    for (_position, tier), card in cards.items():
        assert (card.cost, card.rarity.value) == ((4, "rare") if tier is RARE else (6, "very_rare"))
    assert not set(TRANSFER_CATALOG) & set(PLAYER_UPGRADE_CATALOG)


@pytest.mark.slow
def test_offer_rate_matches_one_entry_per_position() -> None:
    slots = transfers = very_rare = 0
    for seed in range(4000):
        shop = FootballShop(_roster(), seed, game_number=7)
        for card in shop._offers[PLAYERS][1:]:  # the first slot is always a coach
            slots += 1
            if card is not None and card.transfer is not None:
                transfers += 1
                very_rare += card.transfer.tier is VERY_RARE
        positions = [card.transfer.position for card in shop._offers[PLAYERS]
                     if card is not None and card.transfer is not None]
        assert len(positions) == len(set(positions))  # one visible Transfer per position
    # Plan step 22H: every item equally likely, and one position's Transfers of one
    # rarity are one item, so 8 Rare and 8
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
    offered = shop.state.transfer_player(card)
    state = shop.buy_card(PLAYERS, card.card_id)
    player = state.roster.players[position]
    assert player == offered and player.transfer is RARE  # the old player and their perk are gone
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
    players = {position: roll_transfer(position, VERY_RARE, random.Random(1)) for position in P}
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
    assert set(shop.state.transfer_offers) == {
        c.card_id for c in shop._offers[PLAYERS] if c is not None and c.transfer is not None
    }


def test_shop_save_keeps_the_offered_players_and_continues_identically() -> None:
    shop, card = _transfer_shop()
    data = json.loads(json.dumps(shop.to_save_data()))
    assert data["transfer_offers"][card.card_id] == shop.state.transfer_player(card).to_save_data()
    restored = FootballShop.from_save_data(data)
    assert restored.state.transfer_offers == shop.state.transfer_offers
    restored.move_to_next_day()
    shop.move_to_next_day()
    assert restored.to_save_data() == shop.to_save_data()
    broken = copy.deepcopy(data)
    broken["transfer_offers"][card.card_id]["power"] = 99.0
    with pytest.raises(UnsupportedSave):
        FootballShop.from_save_data(broken)
    missing = copy.deepcopy(data)
    missing["transfer_offers"] = {}
    with pytest.raises(UnsupportedSave):
        FootballShop.from_save_data(missing)


def test_controller_records_the_signed_transfer_as_the_starting_player(tmp_path) -> None:
    from src.engine.football_controller import FootballGameController
    from src.engine.football_team_builder import PLAYER_DRAFT_ORDER

    controller = FootballGameController(
        "Human Team", difficulty=FootballAIDifficulty.STANDARD,
        builder_seed=1, shop_seed=2, ai_seed=3, match_seed=4,
    )
    hire(controller)
    for position in PLAYER_DRAFT_ORDER:
        controller.choose_player(position, 0)
    shop = controller._shop
    shop._game_number = ALL_TRANSFERS_GAME
    card = next(c for c in TRANSFER_CATALOG if c.transfer.tier is VERY_RARE and c.transfer.position is P.WR)
    shop._offers[PLAYERS][0] = card
    shop._transfer_offers[card.card_id] = _two_perks(P.WR)
    controller.buy_shop_card(PLAYERS, card.card_id)
    starting = controller.state.drafted_players[P.WR]
    assert starting.transfer is VERY_RARE and starting == controller.state.shop.roster.players[P.WR]
    restored = FootballGameController.from_save_data(json.loads(json.dumps(controller.to_save_data())))
    assert restored.state.drafted_players[P.WR] == starting


# -- popup wording and the shop flow -----------------------------------------------------


def _two_perks(position, tier=VERY_RARE) -> FootballPlayer:
    """The offered player with the longest perk names and sentences of their side."""
    perks = sorted(perks_for_position(position), key=lambda perk: -len(perk.name))
    kinds = tuple(perk.kind for perk in perks[:TRANSFER_PERKS[tier]])
    return replace(roll_transfer(position, tier, random.Random(1)), perks=kinds, name=player_name(position, kinds))


def test_popup_wording_names_both_players_and_all_perks() -> None:
    drafted = _roster().players[P.RB]
    drafted = replace(drafted, perks=(K.BULLDOZER,), name="Bulldozer RB")
    assert confirm_question(drafted) == "Are you sure you want to replace your Bulldozer RB?"
    two = replace(_two_perks(P.RB), perks=(K.CLUTCH, K.HOME_RUN))
    assert two.name == "Dual-Threat RB"
    shop, card = _transfer_shop()
    loss = shop.state.transfer_loss(card.transfer.position)
    detail = confirm_detail(two, loss)
    assert detail.startswith("Dual-Threat RB (Clutch + Home Run) joins.")
    assert detail.endswith("leaves with no upgrades.")
    assert perk_lines(two) == ("Clutch: Gains more yards on 4th down.",
                               "Home Run: Big plays are more likely when they lead.")
    assert leaves_strip(loss).startswith("LEAVES: ")


def test_a_transfer_may_repeat_a_teammates_perk() -> None:
    shop, card = _transfer_shop(tier=RARE)
    position = card.transfer.position
    mate = next(p for p in P if p is not position and perks_for_position(p) == perks_for_position(position))
    repeated = shop.roster.players[mate].perks
    shop._transfer_offers[card.card_id] = replace(
        shop._transfer_offers[card.card_id], perks=repeated, name=player_name(position, repeated))
    players = shop.buy_card(PLAYERS, card.card_id).roster.players
    assert players[position].perks == players[mate].perks == repeated


def _shop_with_transfer(desktop, tier=VERY_RARE, position=P.QB):
    shop = desktop.football_controller._shop
    shop._game_number = ALL_TRANSFERS_GAME
    card = next(c for c in TRANSFER_CATALOG if c.transfer.tier is tier and c.transfer.position is position)
    shop._offers[PLAYERS][0] = card
    shop._transfer_offers = {card.card_id: _two_perks(position, tier)}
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
        assert "replace your " in " ".join(texts)
        joined = " ".join(texts)  # both perks, with their sentences
        assert all(line in joined for line in perk_lines(_two_perks(P.QB)))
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
    assert state.shop.roster.players[P.QB] == _two_perks(P.QB)
    assert state.shop.remaining_ap == 12 - 6
    with text_audit() as records:
        _draw(desktop)
    _assert_text_fits(records)
    from test_football_desktop import _activate

    _activate(desktop, "DEPTH CHART")
    with text_audit() as records:
        _draw(desktop)
    _assert_text_fits(records)
    assert "DUAL-THREAT QB" in {text.upper() for text, *_ in records}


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
        shop._transfer_offers = {card.card_id: _two_perks(card.transfer.position, card.transfer.tier)}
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
    assert any("WR joined for the rest of the run" in body for _heading, body, *_ in content.sections)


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
