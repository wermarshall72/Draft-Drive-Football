"""Plan step 22H: every unlocked, eligible shop item is equally likely, from one
per-rarity weight table (``SHOP_ITEM_WEIGHTS``)."""

from __future__ import annotations

import random
from collections import Counter
from types import MappingProxyType

import pytest

from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine import football_shop_models
from src.engine.football_enums import FootballPosition
from src.engine.football_shop import FootballShop
from src.engine.football_shop_models import (
    PLAY_CALL_ITEMS,
    SHOP_ITEM_WEIGHTS,
    FootballShopRarity as R,
    FootballShopSection as S,
    play_call_item_weight,
    unlocked_rarities,
)
from src.engine.football_shop_offers import shop_item_key
from tests.test_card_effects import _roster

ALL_UNLOCKED = 13


class _Recorder(random.Random):
    """Records the weighted draw's items and weights."""

    def choices(self, population, weights=None, **kwargs):
        self.drawn = (list(population), list(weights))
        return super().choices(population, weights=weights, **kwargs)


def _shop(week: int = ALL_UNLOCKED, seed: int = 1) -> FootballShop:
    return FootballShop(_roster("Shop"), seed=seed, game_number=week)


def item_chances(shop: FootballShop, section: S, offer=(None,)) -> dict:
    """Each item's exact chance for the offer's next slot: card id -> chance, "sponsor"
    for the Sponsors, or (position, rarity) for one position's Transfers of one rarity."""
    rng, shop._rng = shop._rng, _Recorder(0)
    try:
        if shop._draw_card(section, list(offer)) is None:
            return {}
        items, weights = shop._rng.drawn
    finally:
        shop._rng = rng
    return {
        "sponsor" if cards[0].sponsor is not None
        else cards[0].card_id if cards[0].transfer is None
        else (cards[0].transfer.position, cards[0].rarity):
        weight / sum(weights)
        for cards, weight in zip(items, weights)
    }


def _rarity_of(shop: FootballShop, section: S, item) -> R:
    if isinstance(item, tuple):
        return item[1]
    if item == "sponsor":
        return R.RARE
    return next(card.rarity for card in shop._catalogs[section] if card.card_id == item)


def test_the_table_is_all_ones() -> None:
    assert dict(SHOP_ITEM_WEIGHTS) == {rarity: 1 for rarity in R}


@pytest.mark.parametrize("section", list(S))
@pytest.mark.parametrize("week", (1, 3, 5, 7, 13))
def test_every_eligible_item_has_its_weight(section: S, week: int) -> None:
    """Every item weighs the same, except that the plays and calls, plain ones included,
    share the weight they had before plan step 29's versions evenly."""
    shop = _shop(week)
    chances = item_chances(shop, section)
    weights = {item: play_call_item_weight(week) if str(item).startswith(("play:", "scheme:")) else 1 for item in chances}
    total = sum(weights.values())
    for item, chance in chances.items():
        assert chance == pytest.approx(weights[item] / total)
        assert item == "remove-one-card" or _rarity_of(shop, section, item) in unlocked_rarities(week)
    if section is S.PLAYBOOK:
        assert "remove-one-card" in chances  # it ignores the rarity lock
        assert ("payday:run" in chances) is (week >= 3)
    else:
        assert "two_minute_drill" in chances  # coaches from week 1
        assert ("sponsor" in chances) is (5 <= week < 13)
        assert ("bye_week" in chances) is (week == 7)


def test_the_play_and_call_counts_are_the_catalogs() -> None:
    items = {shop_item_key(card): card.rarity for card in _shop()._catalogs[S.PLAYBOOK] if card.football_card}
    assert dict(PLAY_CALL_ITEMS) == Counter(items.values())


@pytest.mark.parametrize(("week", "old_plays"), ((1, 12), (3, 12 + 30), (13, 78)))
def test_play_and_call_offers_keep_their_old_share(week: int, old_plays: int) -> None:
    """The share plays and calls had with six plays: ``old_plays`` equal items beside
    the same bonus cards, services, and Paydays (docs/rules/shop.md)."""
    chances = item_chances(_shop(week), S.PLAYBOOK)
    plays = [item for item in chances if item.startswith(("play:", "scheme:"))]
    others = len(chances) - len(plays)
    assert sum(chances[item] for item in plays) == pytest.approx(old_plays / (old_plays + others))


@pytest.mark.slow
def test_an_offers_lead_is_picked_evenly() -> None:
    """The play and version are drawn first, then one of its four leads."""
    shop, draws = _shop(), 6000
    leads: dict = {}
    for _ in range(draws):
        card = shop._draw_card(S.PLAYBOOK, [None]).football_card
        if card is not None:
            leads.setdefault(card.card_id in OFFENSIVE_PLAY_CATALOG, Counter())[card.lead] += 1
    assert set(leads) == {True, False}
    for counts in leads.values():
        total = sum(counts.values())
        assert len(counts) == 4
        assert all(abs(count / total - 0.25) < 0.04 for count in counts.values())


def test_plays_and_schemes_shares_with_everything_unlocked() -> None:
    shop = _shop()
    kinds = Counter()
    for item, chance in item_chances(shop, S.PLAYBOOK).items():
        card = next(c for c in shop._catalogs[S.PLAYBOOK] if c.card_id == item)
        kinds["bonus" if card.bonus_card else "service" if card.is_card_pick
              else "payday" if card.payday
              else "special" if card.football_card.effect else "plain"] += chance
    # 84 plays and calls (8 plain) share 78; 9 bonus cards, 3 services, and 4 Paydays.
    assert kinds == pytest.approx({"plain": 78 * 8 / 84 / 94, "special": 78 * 76 / 84 / 94, "bonus": 9 / 94,
                                   "service": 3 / 94, "payday": 4 / 94})


@pytest.mark.parametrize("section", (S.TEAM, S.PLAYBOOK))
def test_changing_only_the_table_changes_the_odds(section: S, monkeypatch) -> None:
    """Very Rare at 0.5 makes each Very Rare item half as likely as it was."""
    before = item_chances(_shop(), section)
    monkeypatch.setattr(football_shop_models, "SHOP_ITEM_WEIGHTS",
                        MappingProxyType({**SHOP_ITEM_WEIGHTS, R.VERY_RARE: 0.5}))
    shop = _shop()
    chances = item_chances(shop, section)
    halved = {item: chance * (0.5 if _rarity_of(shop, section, item) is R.VERY_RARE else 1.0)
              for item, chance in before.items()}
    assert set(chances) == set(before) and sum(halved.values()) < 1.0
    for item, chance in chances.items():
        assert chance == pytest.approx(halved[item] / sum(halved.values()))


@pytest.mark.slow
def test_real_draws_follow_the_table(monkeypatch) -> None:
    """The same edit measured on seeded draws (bounds are over 4 standard deviations)."""
    draws = 12000
    monkeypatch.setattr(football_shop_models, "SHOP_ITEM_WEIGHTS",
                        MappingProxyType({**SHOP_ITEM_WEIGHTS, R.VERY_RARE: 0.5}))
    shop = _shop()
    counts = Counter(shop._draw_card(S.PLAYBOOK, [None]).rarity for _ in range(draws))
    expected_shares = Counter()
    for item, chance in item_chances(shop, S.PLAYBOOK).items():
        expected_shares[_rarity_of(shop, S.PLAYBOOK, item)] += chance
    for rarity, expected in expected_shares.items():
        assert abs(counts[rarity] / draws - expected) < 0.02, rarity


def test_transfers_are_one_item_per_position_and_rarity_with_an_even_type() -> None:
    shop = _shop()
    chances = item_chances(shop, S.TEAM)
    transfers = {item for item in chances if isinstance(item, tuple)}
    assert transfers == {(card.transfer.position, card.rarity)
                         for card in shop._catalogs[S.TEAM] if card.transfer is not None}
    # The drawn item is the whole group; its type is then an even pick.
    rng, shop._rng = shop._rng, _Recorder(0)
    shop._draw_card(S.TEAM, [None])
    groups = {(cards[0].transfer.position, cards[0].rarity): cards
              for cards in shop._rng.drawn[0] if cards[0].transfer is not None}
    shop._rng = rng
    for card in shop._catalogs[S.TEAM]:
        if card.transfer is not None:
            assert card in groups[(card.transfer.position, card.rarity)]


def test_at_most_one_visible_transfer_per_position() -> None:
    shop = _shop()
    shown = next(card for card in shop._catalogs[S.TEAM]
                 if card.transfer is not None and card.transfer.position is FootballPosition.QB)
    chances = item_chances(shop, S.TEAM, [shown, None])
    positions = {item[0] for item in chances if isinstance(item, tuple)}
    assert positions == set(FootballPosition) - {FootballPosition.QB}


def test_services_keep_their_limits_and_never_fill_two_slots() -> None:
    shop = _shop()
    services = [card for card in shop._catalogs[S.PLAYBOOK] if card.is_card_pick]
    assert {card.card_id for card in services} == {"remove-one-card", "power-upgrade", "no-tire-upgrade"}
    chances = item_chances(shop, S.PLAYBOOK, [*services, None])
    assert not {card.card_id for card in services} & set(chances)
    for card in services:
        shop._purchased[(S.PLAYBOOK, card.card_id)] = card
    assert not {card.card_id for card in services} & set(item_chances(shop, S.PLAYBOOK))
