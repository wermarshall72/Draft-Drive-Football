"""The shop's roster strip (DEPTH CHART + eight position tiles) and the player popup."""

import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.engine.football_enums import (
    FootballCoachUpgradeKind,
    FootballPosition,
    FootballTransferTier,
)
from src.engine.football_shop_catalog import (
    COACH_UPGRADE_CATALOG,
    PLAYER_UPGRADE_CATALOG,
    TRANSFER_CATALOG,
)
from src.engine.football_shop_models import (
    FootballShopRarity,
    FootballShopSection,
    FootballUpgradeDuration,
    FootballUpgradeStat,
)
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui import football_depth_chart as depth_module, football_player_popup as popup_module
from src.ui.football_shop_roster import (
    POWER_FLASH_MS,
    PositionTileButton,
    format_power,
)
from src.ui.football_shop_card_paint import ShopCardButton
from src.ui.football_shop_view import BODY_TOP, FOOTER_TOP
from src.ui.football_ui_kit import text_audit

from test_football_desktop import _assert_text_fits, _new_desktop, _start_run, _draft_to_shop, _surface

pytestmark = pytest.mark.usefixtures("tips_seen")

P, C, S = (FootballShopSection.PLAYER_UPGRADES, FootballShopSection.COACH_UPGRADES,
           FootballShopSection.PLAYS_SCHEMES)


def _shop_desktop(tmp_path: Path):
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    return desktop


def _draw(desktop):
    surface = _surface()
    desktop.router.draw(surface)
    return surface


def _click(desktop, point):
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        desktop.router.handle_event(pygame.event.Event(kind, {"pos": point, "button": 1}))


def _key(desktop, key):
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": 0}))


def _clock(desktop):
    now = [0]
    desktop.run_screen._shop_view().clock = lambda: now[0]
    return now


def _tiles(desktop):
    _draw(desktop)
    return [b for b in desktop.run_screen.buttons if isinstance(b, PositionTileButton)]


def _tile(desktop, position):
    return next(b for b in _tiles(desktop) if b.position is position)


def _upgrade(position, stat=FootballUpgradeStat.POWER, duration=FootballUpgradeDuration.PERMANENT):
    return next(card for card in PLAYER_UPGRADE_CATALOG
                if card.upgrade.position is position and card.upgrade.stat is stat
                and card.upgrade.duration is duration and card.rarity is FootballShopRarity.COMMON)


def _buy(desktop, section, card):
    """Put ``card`` in the section's first slot and buy it through the controller."""
    controller = desktop.football_controller
    shop = controller._require_shop()
    shop._remaining_ap = max(shop._remaining_ap, card.cost)
    if section is C:
        shop._unlocked_slots[C] = max(1, shop._unlocked_slots[C])
        shop._offers[C] = [card] + list(shop._offers[C][1:]) if shop._offers[C] else [card]
    else:
        shop._offers[section][0] = card
    shop._roll_transfer_stats(card)
    shop._player_offer_purchased.discard(card.card_id)
    controller.buy_shop_card(section, 0)
    desktop.run_screen.state = controller.state


def _popup(desktop):
    return desktop.run_screen._shop_view().player_popup


# -- the strip ---------------------------------------------------------------------


def test_strip_sits_under_the_title_in_focus_order(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _draw(desktop)
    buttons = desktop.run_screen.buttons
    assert buttons[0].label == "DEPTH CHART" and buttons[0].rect.bottom <= BODY_TOP
    assert buttons[0].rect.height > 60 and buttons[0].rect.width < 150  # tall and narrow
    tiles = buttons[1:9]
    assert [b.position for b in tiles] == list(PLAYER_DRAFT_ORDER)
    assert all(isinstance(b, PositionTileButton) and b.rect.bottom <= BODY_TOP for b in tiles)
    assert tiles[4].rect.left - tiles[3].rect.right > tiles[1].rect.left - tiles[0].rect.right  # offense | defense
    offers = [b for b in buttons if isinstance(b, ShopCardButton)]
    assert offers and buttons.index(offers[0]) == 9
    assert all(b.rect.top >= BODY_TOP and b.rect.bottom <= FOOTER_TOP for b in offers)
    footer = [b.label for b in buttons if b.rect.top >= FOOTER_TOP]
    assert "DEPTH CHART" not in footer and {"NEXT DAY · 1 AP", "PLAYBOOK", "FINISH SHOP / START MATCH"} <= set(footer)
    rects = [b.rect for b in buttons]
    assert all(pygame.Rect(0, 0, 1280, 720).contains(rect) for rect in rects)
    assert not any(a.colliderect(b) for i, a in enumerate(rects) for b in rects[i + 1:])
    # Tab walks DEPTH CHART, the eight tiles, then the offers.
    screen = desktop.run_screen
    screen._focus(0)
    seen = []
    for _ in range(9):
        _key(desktop, pygame.K_TAB)
        _draw(desktop)
        seen.append(screen.buttons[screen.focus_index])
    assert [getattr(b, "position", None) for b in seen[:8]] == list(PLAYER_DRAFT_ORDER)
    assert isinstance(seen[8], ShopCardButton)


def test_depth_chart_button_opens_the_depth_chart(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _draw(desktop)
    _click(desktop, desktop.run_screen.buttons[0].rect.center)
    assert desktop.run_screen.shop_review.mode == "depth"


def _tile_numbers(desktop):
    with text_audit() as records:
        _draw(desktop)
    tiles = {b.position: b.rect for b in desktop.run_screen.buttons if isinstance(b, PositionTileButton)}
    return {position: [text for text, rect, _c in records if rect.colliderect(tile)]
            for position, tile in tiles.items()}


def test_tile_power_matches_the_depth_chart(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)

    def check():
        numbers = _tile_numbers(desktop)
        for position in PLAYER_DRAFT_ORDER:
            power = depth_module.modified_player_stats(desktop.run_screen.state, position)[0]
            assert format_power(power) in numbers[position], (position, numbers[position])

    check()
    _buy(desktop, P, _upgrade(FootballPosition.QB))
    check()
    transfer = next(card for card in TRANSFER_CATALOG
                    if card.transfer.position is FootballPosition.CORNERBACKS
                    and card.transfer.tier is FootballTransferTier.RARE)
    _buy(desktop, P, transfer)
    check()
    coach = next(card for card in COACH_UPGRADE_CATALOG
                 if card.coach_upgrade_effect.kind is FootballCoachUpgradeKind.DEFENSE_POWER_BOOST)
    _buy(desktop, C, coach)
    check()


def test_format_power_is_one_decimal() -> None:
    assert format_power(66) == "66"
    assert format_power(52.25) == "52.2" or format_power(52.25) == "52.3"
    assert format_power(66.99) == "67"
    assert format_power(63.8) == "63.8"


# -- the flash ---------------------------------------------------------------------


def _flashing(desktop):
    _draw(desktop)
    view = desktop.run_screen._shop_view()
    return {position: flash[0] for position in PLAYER_DRAFT_ORDER
            if (flash := view.power_flash.flash(position)) is not None}


def test_a_power_buy_flashes_only_its_tile_and_fades(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    now = _clock(desktop)
    assert _flashing(desktop) == {}
    _buy(desktop, P, _upgrade(FootballPosition.LINEBACKERS))
    flashes = _flashing(desktop)
    assert set(flashes) == {FootballPosition.LINEBACKERS} and not flashes[FootballPosition.LINEBACKERS].pending
    assert flashes[FootballPosition.LINEBACKERS].label.startswith("+")
    now[0] = POWER_FLASH_MS - 1
    assert set(_flashing(desktop)) == {FootballPosition.LINEBACKERS}
    now[0] = POWER_FLASH_MS
    assert _flashing(desktop) == {}


def test_a_coach_power_upgrade_flashes_four_tiles(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _clock(desktop)
    _draw(desktop)
    coach = next(card for card in COACH_UPGRADE_CATALOG
                 if card.coach_upgrade_effect.kind is FootballCoachUpgradeKind.OFFENSE_POWER_BOOST)
    _buy(desktop, C, coach)
    assert set(_flashing(desktop)) == set(PLAYER_DRAFT_ORDER[:4])


def test_temporary_power_flashes_gold_and_other_actions_flash_nothing(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    now = _clock(desktop)
    _draw(desktop)
    _buy(desktop, P, _upgrade(FootballPosition.RB, duration=FootballUpgradeDuration.TEMPORARY))
    flashes = _flashing(desktop)
    assert set(flashes) == {FootballPosition.RB}
    assert flashes[FootballPosition.RB].pending and flashes[FootballPosition.RB].label.endswith("NEXT")
    now[0] += POWER_FLASH_MS
    _buy(desktop, P, _upgrade(FootballPosition.WR, stat=FootballUpgradeStat.STAMINA))
    assert _flashing(desktop) == {}
    desktop.football_controller.move_to_next_day()
    desktop.run_screen.state = desktop.football_controller.state
    assert _flashing(desktop) == {}
    desktop.run_screen._open_playbook()
    _draw(desktop)
    desktop.run_screen._leave_shop_review()
    assert _flashing(desktop) == {}


# -- the popup ---------------------------------------------------------------------


def test_clicking_a_tile_opens_the_popup_and_blocks_the_shop(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _click(desktop, _tile(desktop, FootballPosition.WR).rect.center)
    popup = _popup(desktop)
    assert popup.position is FootballPosition.WR
    _draw(desktop)
    labels = [b.label for b in desktop.run_screen.buttons]
    assert labels == ["PREVIOUS PLAYER", "NEXT PLAYER", "CLOSE"]  # no offers, footer, or PAUSE
    assert desktop.run_screen.buttons[desktop.run_screen.focus_index].label == "NEXT PLAYER"
    ap = desktop.football_controller.state.shop.remaining_ap
    _key(desktop, pygame.K_RETURN)  # steps, never buys
    assert popup.position is FootballPosition.O_LINE
    assert desktop.football_controller.state.shop.remaining_ap == ap


def test_enter_or_space_on_a_focused_tile_opens_it(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    for key, position in ((pygame.K_RETURN, FootballPosition.QB), (pygame.K_SPACE, FootballPosition.SAFETIES)):
        _draw(desktop)
        screen = desktop.run_screen
        screen._focus(next(i for i, b in enumerate(screen.buttons) if getattr(b, "position", None) is position))
        _key(desktop, key)
        assert _popup(desktop).position is position
        _key(desktop, pygame.K_ESCAPE)
        assert not _popup(desktop).is_open


def test_arrows_and_left_right_step_through_all_eight_and_wrap(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _click(desktop, _tile(desktop, FootballPosition.QB).rect.center)
    popup = _popup(desktop)
    order = list(PLAYER_DRAFT_ORDER)
    seen = []
    for _ in range(8):
        _key(desktop, pygame.K_RIGHT)
        seen.append(popup.position)
    assert seen == order[1:] + order[:1]
    _key(desktop, pygame.K_LEFT)
    assert popup.position is FootballPosition.SAFETIES
    _draw(desktop)
    previous, following = desktop.run_screen.buttons[:2]
    _click(desktop, following.rect.center)  # the arrows sit on the panel edge: clicking never closes
    assert popup.position is FootballPosition.QB
    _draw(desktop)
    _click(desktop, previous.rect.center)
    assert popup.position is FootballPosition.SAFETIES


@pytest.mark.parametrize("how", ["escape", "close", "outside"])
def test_popup_closes_and_focus_returns_to_the_tile(tmp_path: Path, how: str) -> None:
    desktop = _shop_desktop(tmp_path)
    _click(desktop, _tile(desktop, FootballPosition.RB).rect.center)
    _key(desktop, pygame.K_RIGHT)  # now on the WR
    _draw(desktop)
    if how == "escape":
        _key(desktop, pygame.K_ESCAPE)
    elif how == "close":
        _click(desktop, desktop.run_screen.buttons[2].rect.center)
    else:
        _click(desktop, (30, 700))
    assert not _popup(desktop).is_open
    assert not desktop.run_screen.pause_open
    _draw(desktop)
    focused = desktop.run_screen.buttons[desktop.run_screen.focus_index]
    assert getattr(focused, "position", None) is FootballPosition.WR
    assert desktop.football_controller.state.shop.remaining_ap == 12  # the outside click bought nothing


@pytest.mark.parametrize("window_size", [(1280, 720), (960, 540), (1024, 768)])
def test_scaled_click_on_a_tile_opens_the_popup(tmp_path: Path, window_size) -> None:
    desktop = _shop_desktop(tmp_path)
    desktop.window_size = window_size
    tile = _tile(desktop, FootballPosition.CORNERBACKS)
    scale = min(window_size[0] / 1280, window_size[1] / 720)
    offset = ((window_size[0] - round(1280 * scale)) // 2, (window_size[1] - round(720 * scale)) // 2)
    physical = tuple(round(offset[i] + tile.rect.center[i] * scale) for i in range(2))
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        desktop.router.handle_event(desktop._logical_event(
            pygame.event.Event(kind, {"pos": physical, "button": 1})))
    assert _popup(desktop).position is FootballPosition.CORNERBACKS


@pytest.mark.slow
def test_shop_and_popup_text_fits_for_every_player(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _buy(desktop, P, _upgrade(FootballPosition.QB))
    _buy(desktop, P, _upgrade(FootballPosition.QB, stat=FootballUpgradeStat.STAMINA,
                              duration=FootballUpgradeDuration.TEMPORARY))
    _buy(desktop, P, next(card for card in TRANSFER_CATALOG
                          if card.transfer.position is FootballPosition.WR
                          and card.transfer.tier is FootballTransferTier.VERY_RARE))
    with text_audit() as records:
        _draw(desktop)
    _assert_text_fits(records)
    _click(desktop, _tile(desktop, FootballPosition.QB).rect.center)
    for _ in range(8):
        with text_audit() as records:
            _draw(desktop)
        _assert_text_fits(records)
        _key(desktop, pygame.K_RIGHT)


def test_popup_scrolls_when_its_right_column_is_tall(tmp_path: Path, monkeypatch) -> None:
    desktop = _shop_desktop(tmp_path)
    long_rules = "A very long rule sentence that keeps going. " * 30
    monkeypatch.setattr(popup_module, "perk_rules", lambda perk: long_rules)
    _click(desktop, _tile(desktop, FootballPosition.QB).rect.center)
    _draw(desktop)
    popup = _popup(desktop)
    assert popup.max_scroll > 0 and popup.scroll == 0
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEWHEEL, {"x": 0, "y": -2}))
    assert popup.scroll > 0
    _key(desktop, pygame.K_END)
    assert popup.scroll == popup.max_scroll
    _key(desktop, pygame.K_HOME)
    assert popup.scroll == 0
    _key(desktop, pygame.K_RIGHT)
    assert popup.scroll == 0  # a new player starts at the top


def _popup_texts(desktop, position):
    popup = _popup(desktop)
    popup.open(position)
    with text_audit() as records:
        _draw(desktop)
    return [text for text, _r, _c in records]


def test_popup_content_coach_partner_transfer_and_pending(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _buy(desktop, P, _upgrade(FootballPosition.QB, stat=FootballUpgradeStat.STAMINA,
                              duration=FootballUpgradeDuration.TEMPORARY))
    _tiles(desktop)
    state = desktop.run_screen.state
    for position in PLAYER_DRAFT_ORDER:
        texts = _popup_texts(desktop, position)
        joined = " ".join(texts)
        coach, modifier, line, _owned = popup_module.coach_lines(state, position)
        assert coach is not None and coach.name.upper() in texts
        assert line in texts
        heading, active, detail = popup_module.partner_line(state, position)
        assert heading in texts
        assert ("ACTIVE" in texts) == bool(active) and ("NOT IN YOUR DECK" in texts) == (active is False)
        assert "TRANSFER" not in joined  # the tier line appears only for a signed Transfer
        if position is FootballPosition.QB:
            assert "NEXT MATCH" in texts
    # A signed Transfer shows the ribbon and its tier.
    _buy(desktop, P, next(card for card in TRANSFER_CATALOG
                          if card.transfer.position is FootballPosition.CORNERBACKS
                          and card.transfer.tier is FootballTransferTier.RARE))
    texts = _popup_texts(desktop, FootballPosition.CORNERBACKS)
    assert "RARE TRANSFER" in texts  # the TRANSFER ribbon is drawn beside it (not text-audited)


def test_partner_count_follows_the_decks(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    shop = desktop.football_controller.state.shop
    matched, total, families = popup_module.partner_cards(
        shop, FootballPosition.QB, FootballPosition.WR)
    from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
    expected = [copy for copy in shop.offensive_deck if copy.card_id in OFFENSIVE_PLAY_CATALOG
                and {FootballPosition.QB, FootballPosition.WR}
                <= set(OFFENSIVE_PLAY_CATALOG[copy.card_id].contributors)]
    assert matched == len(expected) and total == len(shop.offensive_deck)
    assert len(families) == len({OFFENSIVE_PLAY_CATALOG[c.card_id].family for c in expected})
