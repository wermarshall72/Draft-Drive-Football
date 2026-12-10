"""Plan step 10: shop rarities unlock by week, and the shop's unlock popup."""

from __future__ import annotations

import os
import random
from collections import Counter
from functools import lru_cache
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.engine.football_enums import (
    FootballCoachUpgradeKind,
    FootballTeamSide,
    FootballTransferTier,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import build_rival
from src.engine.football_ai_teams import AI_TEAM_CATALOG
from src.engine.football_run_state import FootballRunPhase
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG, TRANSFER_CATALOG
from src.engine.football_shop_models import (
    FootballShopRarity,
    FootballShopSection,
    PLAY_SCHEME_RARITY_WEIGHTS,
    rarity_unlocking_at,
    RARITY_WEIGHTS,
    REMOVE_ONE_CARD_CHANCE,
    unlocked_rarities,
)
from src.ui.football_ui_kit import RARITY_COLORS
from tests.rival_cache import shares_week13_rivals, week13_rival

R = FootballShopRarity
S = FootballShopSection
PLAYERS, PLAYS, COACH = S.PLAYER_UPGRADES, S.PLAYS_SCHEMES, S.COACH_UPGRADES
ALL_SLOTS = {PLAYERS: 4, PLAYS: 6, COACH: 2}
EXPECTED = {
    1: {R.COMMON}, 2: {R.COMMON},
    3: {R.COMMON, R.UNCOMMON}, 4: {R.COMMON, R.UNCOMMON},
    5: {R.COMMON, R.UNCOMMON, R.RARE}, 6: {R.COMMON, R.UNCOMMON, R.RARE},
    **{week: set(R) for week in range(7, 14)},
}


@lru_cache(maxsize=None)
def _roster(seed: int = 3):
    return FootballAI(FootballTeamSide.TEAM_A, FootballAIDifficulty.STANDARD, seed, "Home").generate_opponent_roster()


def _shop(seed: int, week: int, roster=None) -> FootballShop:
    return FootballShop(roster or _roster(), seed, game_number=week, unlocked_slots=ALL_SLOTS)


def _visible(shop: FootballShop, section: S | None = None):
    sections = [section] if section else list(S)
    return [card for s in sections for card in shop._offers[s] if card is not None]


def _rarities_by_catalog() -> dict[str, R]:
    shop = _shop(0, 1)
    return {card.card_id: card.rarity for cards in shop._catalogs.values() for card in cards}


# -- the schedule -----------------------------------------------------------------


def test_unlock_schedule_by_week() -> None:
    for week, expected in EXPECTED.items():
        assert set(unlocked_rarities(week)) == expected
    assert [rarity_unlocking_at(week) for week in range(1, 14)] == [
        None, None, R.UNCOMMON, None, R.RARE, None, R.VERY_RARE, None, None, None, None, None, None,
    ]


# Weeks 8-10 and 12 unlock nothing new (the same rule as weeks 7, 11, and 13).
CHECKED_WEEKS = (1, 2, 3, 4, 5, 6, 7, 11, 13)


@pytest.mark.slow
def test_every_offer_and_reroll_shows_only_unlocked_rarities() -> None:
    seen: dict[int, set[R]] = {week: set() for week in CHECKED_WEEKS}
    for week in CHECKED_WEEKS:
        expected = EXPECTED[week]
        for seed in range(30):
            shop = _shop(seed, week)
            for _ in range(4):
                for card in _visible(shop):
                    if not card.is_removal:
                        assert card.rarity in expected, (week, card.card_id)
                        seen[week].add(card.rarity)
                shop._remaining_ap = 12
                shop.move_to_next_day()
    for week in CHECKED_WEEKS:
        assert seen[week] == EXPECTED[week]  # and every unlocked rarity does show up


def test_new_slot_unlocks_follow_the_schedule() -> None:
    for seed in range(200):
        shop = FootballShop(_roster(), seed, game_number=2)
        shop._remaining_ap = 100
        shop.unlock_slot(PLAYS, 5)
        shop.unlock_slot(PLAYERS, 4)
        for card in _visible(shop):
            assert card.is_removal or card.rarity is R.COMMON


@pytest.mark.slow
def test_early_plays_and_schemes_slots_are_never_empty() -> None:
    for week in (1, 2):
        for seed in range(100):
            shop = _shop(seed, week)
            for _ in range(2):
                assert all(card is not None for card in shop._offers[PLAYS])
                shop._remaining_ap = 12
                shop.move_to_next_day()


# -- proportions ------------------------------------------------------------------


@lru_cache(maxsize=None)
def _draw_counts(section: S, week: int, draws: int) -> Counter:
    """Rarity counts of ``draws`` seeded draws (cached: callers only read them)."""
    counts: Counter = Counter()
    shop = _shop(1, week)
    for _ in range(draws):
        card = shop._draw_card(section, [None])
        if card is not None:
            counts["remove" if card.is_removal else card.rarity] += 1
    return counts


@pytest.mark.slow
@pytest.mark.parametrize("week", [3, 5, 7])
def test_player_upgrade_rarity_shares_keep_rarity_weights(week) -> None:
    counts = _draw_counts(PLAYERS, week, 12000)
    unlocked = unlocked_rarities(week)
    total = sum(RARITY_WEIGHTS[r] for r in unlocked)
    for rarity in unlocked:
        share = counts[rarity] / sum(counts.values())
        assert abs(share - RARITY_WEIGHTS[rarity] / total) < 0.02, (week, rarity, share)


@pytest.mark.xdist_group("plays_draws")  # shares the cached draw counts
@pytest.mark.slow
@pytest.mark.parametrize("week", [1, 3, 5, 7])
def test_plays_and_schemes_rarity_shares_keep_their_weights(week) -> None:
    draws = 20000
    counts = _draw_counts(PLAYS, week, draws)
    remove_points = round(REMOVE_ONE_CARD_CHANCE * 100)
    weights = dict(PLAY_SCHEME_RARITY_WEIGHTS)
    weights[R.RARE] -= remove_points  # Remove One Card's own pre-roll
    unlocked = unlocked_rarities(week)
    total = sum(weights[r] for r in unlocked)
    rest = 1 - REMOVE_ONE_CARD_CHANCE
    for rarity in unlocked:
        assert abs(counts[rarity] / draws - rest * weights[rarity] / total) < 0.012, (week, rarity)
    if week >= 7:
        # With everything unlocked the shares are exactly today's 58/24/12/6,
        # Remove One Card counted as Rare.
        rare = (counts[R.RARE] + counts["remove"]) / draws
        assert abs(rare - PLAY_SCHEME_RARITY_WEIGHTS[R.RARE] / 100) < 0.01


@pytest.mark.xdist_group("plays_draws")  # shares the cached draw counts
@pytest.mark.slow
def test_remove_one_card_rate_is_the_same_before_and_after_rare_unlocks() -> None:
    # Each Plays & Schemes slot draws through _draw_card, so counting draws checks the
    # per-slot rate without building whole shops (2,500 shops a week before).
    draws = 20000
    rates = {week: _draw_counts(PLAYS, week, draws)["remove"] / draws for week in (1, 7)}
    for rate in rates.values():
        assert 0.034 < rate < 0.046  # 4% a slot (over 4 sd), as one of three Rare cards before
    assert abs(rates[1] - rates[7]) < 0.008


def test_remove_one_card_is_still_once_per_visit() -> None:
    for seed in range(500):
        shop = FootballShop(_roster(), seed, game_number=1)
        removal = next((i for i, c in enumerate(shop._offers[PLAYS]) if c is not None and c.is_removal), None)
        if removal is None:
            continue
        shop.buy_card(PLAYS, removal)
        shop.remove_owned_card(shop.offensive_deck[0].copy_id)
        shop._remaining_ap = 1000
        for _ in range(200):
            shop.move_to_next_day()
            assert not any(c is not None and c.is_removal for c in shop._offers[PLAYS])
        return
    pytest.fail("No week-1 shop offered Remove One Card.")


# -- knock-on effects ---------------------------------------------------------------


@pytest.mark.slow
def test_coach_upgrades_are_uncommon_only_at_week_four_and_bye_week_from_week_seven() -> None:
    assert sum(card.rarity is R.UNCOMMON for card in COACH_UPGRADE_CATALOG) == 7
    rarities: dict[int, set[R]] = {4: set(), 5: set(), 6: set(), 7: set()}
    bye = {week: False for week in range(4, 14)}
    for week in range(4, 14):
        for seed in range(50):
            shop = _shop(seed, week)
            for _ in range(3):
                for card in _visible(shop, COACH):
                    rarities.setdefault(week, set()).add(card.rarity)
                    if card.coach_upgrade_effect.kind is FootballCoachUpgradeKind.BYE_WEEK:
                        bye[week] = True
                shop._remaining_ap = 12
                shop.move_to_next_day()
    assert rarities[4] == {R.UNCOMMON}
    assert rarities[5] == rarities[6] == {R.UNCOMMON, R.RARE}
    assert rarities[7] == {R.UNCOMMON, R.RARE, R.VERY_RARE}
    assert not any(bye[week] for week in (4, 5, 6))
    assert any(bye[week] for week in range(7, 11))
    assert not any(bye[week] for week in (11, 12, 13))  # never in a playoff shop


@pytest.mark.slow
def test_transfer_tiers_unlock_at_weeks_five_and_seven() -> None:
    """Rare Transfers from the shop before week 5, Very Rare from week 7, through the
    playoffs (test_transfers.py checks each offer's rolled stats)."""
    tiers: dict[int, set] = {}
    for week in (1, 2, 3, 4, 5, 6, 7, 8, 11, 13):
        tiers[week] = set()
        for seed in range(150):
            shop = _shop(seed, week)
            for card in _visible(shop, PLAYERS):
                if card.transfer is not None:
                    tiers[week].add(card.transfer.tier)
                    assert shop.state.transfer_stats(card) is not None
    assert all(not tiers[week] for week in range(1, 5))
    assert tiers[5] == tiers[6] == {FootballTransferTier.RARE}
    assert tiers[7] == tiers[8] == tiers[11] == tiers[13] == set(FootballTransferTier)
    assert {card.rarity for card in TRANSFER_CATALOG} == {R.RARE, R.VERY_RARE}


# -- rivals -----------------------------------------------------------------------


@pytest.mark.slow
@shares_week13_rivals
def test_rival_purchases_follow_the_schedule_and_rebuild_identically() -> None:
    rarity = _rarities_by_catalog()
    bought: set[R] = set()
    for seed in range(3):  # every build buys all four rarities by week 13
        for difficulty in FootballAIDifficulty:
            team = AI_TEAM_CATALOG[seed % len(AI_TEAM_CATALOG)].team_id
            rival = week13_rival(seed, team, difficulty)
            for week, card_id in rival.purchases:
                if card_id == "remove-one-card":
                    continue
                assert rarity[card_id] in EXPECTED[week], (week, card_id)
                bought.add(rarity[card_id])
            again = build_rival(seed, team, 13, difficulty)
            assert again.purchases == rival.purchases
            assert again.roster == rival.roster
            assert again.offensive_deck == rival.offensive_deck
            assert again.defensive_deck == rival.defensive_deck
            # The first shops of a shorter rebuild are the same shops.
            early = build_rival(seed, team, 6, difficulty)
            assert early.purchases == tuple(p for p in rival.purchases if p[0] < 6)
    assert bought == set(R)


# -- saves ------------------------------------------------------------------------


def test_a_saved_visit_keeps_offers_even_from_a_locked_rarity() -> None:
    shop = _shop(5, 2)
    very_rare = next(c for c in shop._catalogs[PLAYS] if c.rarity is R.VERY_RARE)
    shop._offers[PLAYS][0] = very_rare
    data = shop.to_save_data()
    restored = FootballShop.from_save_data(data)
    assert restored._offers[PLAYS][0].card_id == very_rare.card_id
    assert [c.card_id if c else None for s in S for c in restored._offers[s]] == [
        c.card_id if c else None for s in S for c in shop._offers[s]
    ]


# -- the popup --------------------------------------------------------------------


def _desktop_at_week(tmp_path: Path, week: int):
    from test_football_shop_screens import _shop_desktop

    desktop = _shop_desktop(tmp_path)
    desktop.football_controller._shop._game_number = week
    desktop.run_screen.state = desktop.football_controller.state
    desktop.run_screen._shop_view_instance = None  # a fresh visit's view
    return desktop


def _draw_records(desktop):
    from test_football_shop_screens import _draw
    from src.ui.football_ui_kit import text_audit

    with text_audit() as records:
        surface = _draw(desktop)
    return surface, records


@pytest.mark.usefixtures("tips_seen")
@pytest.mark.parametrize("week, rarity", [(3, R.UNCOMMON), (5, R.RARE), (7, R.VERY_RARE)])
def test_unlock_popup_shows_in_the_rarity_color(tmp_path, week, rarity) -> None:
    from test_football_desktop import _assert_text_fits
    from src.ui.football_shop_unlock import unlock_popup_rect

    desktop = _desktop_at_week(tmp_path, week)
    surface, records = _draw_records(desktop)
    _assert_text_fits(records)
    view = desktop.run_screen._shop_view()
    assert view.unlock_open
    title = f"{rarity.value.replace('_', ' ').upper()} CARDS UNLOCKED"
    texts = [text for text, *_ in records]
    assert title in texts
    assert [button.label for button in desktop.run_screen.buttons] == ["OK"]
    rect = unlock_popup_rect(surface.get_size())
    color = RARITY_COLORS[rarity.value]
    # The border is the rarity color, and so is the title text.
    assert surface.get_at((rect.centerx, rect.top + 1))[:3] == color[:3]
    title_rect = next(r for text, r, _c in records if text == title)
    pixels = {
        surface.get_at((x, y))[:3]
        for x in range(title_rect.left, title_rect.right)
        for y in range(title_rect.top, title_rect.bottom)
    }
    assert color[:3] in pixels


@pytest.mark.usefixtures("tips_seen")
@pytest.mark.parametrize("week", [1, 2, 4, 6, 8, 10, 11, 13])
def test_no_unlock_popup_in_other_shops(tmp_path, week) -> None:
    desktop = _desktop_at_week(tmp_path, week)
    _draw_records(desktop)
    assert not desktop.run_screen._shop_view().unlock_open
    assert "OK" not in [button.label for button in desktop.run_screen.buttons]


@pytest.mark.usefixtures("tips_seen")
@pytest.mark.parametrize("close", ["ok", "enter", "esc", "outside"])
def test_unlock_popup_blocks_the_shop_until_closed(tmp_path, close) -> None:
    from test_football_shop_screens import _click, _draw, _key

    desktop = _desktop_at_week(tmp_path, 3)
    screen = desktop.run_screen
    view = screen._shop_view()
    _draw(desktop)
    assert view.unlock_open and screen.focus_index == 0
    shop = desktop.football_controller.state.shop
    # Shop buttons do nothing while it is open: only OK is a button.
    labels = [button.label for button in screen.buttons]
    assert labels == ["OK"] and "PAUSE" not in labels
    _key(desktop, pygame.K_n)
    _click(desktop, view._unlock_rect.move(0, 4).midtop)  # inside the panel, off OK
    _draw(desktop)
    assert view.unlock_open and desktop.football_controller.state.shop == shop
    if close == "ok":
        _click(desktop, screen.buttons[0].rect.center)
    elif close == "enter":
        _key(desktop, pygame.K_RETURN)
    elif close == "esc":
        _key(desktop, pygame.K_ESCAPE)
    else:
        _click(desktop, (5, 5))
    _draw(desktop)
    assert not view.unlock_open and not screen.pause_open
    assert desktop.football_controller.state.shop.remaining_ap == shop.remaining_ap
    assert "OK" not in [button.label for button in screen.buttons]


@pytest.mark.usefixtures("tips_seen")
def test_unlock_popup_not_again_after_the_depth_chart_or_playbook(tmp_path) -> None:
    from test_football_shop_screens import _draw, _key

    desktop = _desktop_at_week(tmp_path, 5)
    screen = desktop.run_screen
    _draw(desktop)
    _key(desktop, pygame.K_RETURN)
    for open_review in (screen._open_depth_chart, screen._open_playbook):
        open_review()
        _draw(desktop)
        screen._leave_shop_review()
        _draw(desktop)
        assert not screen._shop_view().unlock_open


@pytest.mark.usefixtures("tips_seen")
def test_unlock_popup_shows_again_on_continue_in_that_visit(tmp_path) -> None:
    from test_football_shop_screens import _draw, _key

    desktop = _desktop_at_week(tmp_path, 7)
    _draw(desktop)
    _key(desktop, pygame.K_ESCAPE)
    _draw(desktop)
    assert not desktop.run_screen._shop_view().unlock_open
    desktop.continue_run()  # Return to Menu, then Continue
    _draw(desktop)
    assert desktop.run_screen._shop_view().unlock_open


@pytest.mark.slow
def test_unlock_popup_shows_again_after_save_and_restart(tmp_path, monkeypatch) -> None:
    from src.persistence.run_save import RunSaveStore
    from test_run_save_desktop import _desktop, _draw
    from tests.football_run_driver import new_controller, step

    for seed in range(1, 30):
        controller = new_controller(seed)
        rng = random.Random(seed)
        while not (
            controller.state.phase is FootballRunPhase.PRE_MATCH_SHOP
            and controller.state.shop.game_number == 3
            and controller.state.shop.pending_removal is None
        ):
            if not step(controller, rng):
                break
        else:
            break
    else:
        pytest.fail("No seeded run reached the week-3 shop.")
    tmp_path.mkdir(exist_ok=True)
    RunSaveStore(tmp_path).save(controller)

    restarted = _desktop(tmp_path)
    restarted.continue_run()
    _draw(restarted)
    view = restarted.run_screen._shop_view()
    assert view.unlock_open and restarted.run_screen.state.shop.game_number == 3
