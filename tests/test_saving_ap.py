"""Plan step 22I: unspent AP carries over, Next Day costs 1, 2, 3, ... AP a shop."""

from __future__ import annotations

import gzip
import json
import os
import random
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.engine import football_ai_shop
from src.engine.football_ai_draft import draft_roster
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import (
    HARD_SAVE_VALUE,
    LAST_RIVAL_SHOP_WEEK,
    FootballAIShopPolicy,
    build_rival,
)
from src.engine.football_ai_teams import AI_TEAM_CATALOG
from src.engine.football_controller import FootballGameController
from src.engine.football_enums import FootballPosition
from src.engine.football_playoffs import FINAL_GAME_NUMBER
from src.engine.football_run_state import FootballRunPhase
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import BYE_WEEK_CARD
from src.engine.football_shop_models import FootballShopSection, next_day_price
from src.persistence.migrations import CURRENT_SCHEMA_VERSION, migrate_payload
from src.persistence.playtest_log import PlaytestLogFile
from src.playtest_recorder import SHOP, PlaytestRecorder
from src.ui.football_shop_roster import POWER_FLASH_MS
from src.ui.football_shop_view import (
    LAST_SHOP_HINT,
    NEXT_DAY_RECT,
    NOTE_RECT,
    SAVED_NOTE_MS,
)
from src.ui.football_shop_header import WALLET_RECT
from src.ui.football_tips import TIP_SHOP
from src.ui.football_ui_kit import ap_audit

from football_run_driver import new_controller, step
from test_football_desktop import _activate, _assert_text_fits
from test_football_shop_screens import _draw, _key, _shop_desktop, _texts
from test_idle_frames import TICK_MS, _motion, _run
from test_idle_frames import _click as _loop_click
from tests.rival_cache import shares_week13_rivals, week13_rival

D = FootballAIDifficulty
FIXTURES = Path(__file__).parent / "fixtures"


def _shop(week: int = 1, ap: int | None = None) -> FootballShop:
    shop = FootballShop(draft_roster(random.Random(1), "Owls"), seed=3, game_number=week)
    if ap is not None:
        shop._remaining_ap = ap
    return shop


# -- the engine ----------------------------------------------------------------------------

def test_unspent_ap_carries_over_every_shop_without_limit_or_interest() -> None:
    shop = _shop()
    expected = 12
    for week in range(2, FINAL_GAME_NUMBER + 1):  # the regular season and the playoffs
        assert shop.finish().remaining_ap == expected
        expected += 12
        assert shop.open_next_visit(week).remaining_ap == expected
    assert expected == 12 * 13 and shop.state.is_last_shop


def test_sponsors_add_to_the_new_ap_beside_the_saved_ap() -> None:
    shop = _shop(5, ap=20)
    shop._sponsors = [FootballPosition.QB, FootballPosition.RB]
    shop.finish()
    assert shop.open_next_visit(6).remaining_ap == 20 + 12 + 2


def test_next_day_costs_one_more_each_day_and_starts_over_each_shop() -> None:
    shop = _shop()
    left = 12
    for price in (1, 2, 3, 4):
        assert shop.next_day_price == shop.state.next_day_price == next_day_price(shop.state.day) == price
        left -= price
        assert shop.move_to_next_day().remaining_ap == left
    before, stream = shop.state, shop._rng.getstate()
    with pytest.raises(ValueError, match="requires 5 AP"):
        shop.move_to_next_day()
    assert shop.state == before and shop._rng.getstate() == stream  # refused: nothing changed
    shop.finish()
    opened = shop.open_next_visit(2)
    assert opened.next_day_price == 1 and opened.remaining_ap == left + 12
    assert shop.move_to_next_day().remaining_ap == left + 11


def test_ap_left_when_a_bye_week_is_skipped_carries_over() -> None:
    controller = _controller_in_shop(5)
    shop = controller._shop
    section = FootballShopSection.TEAM
    shop._offers[section][0] = BYE_WEEK_CARD
    controller.buy_shop_card(section, "bye_week")
    controller.finish_shop()
    assert controller.state.skipped_games == (1,)
    assert controller.enter_next_shop().shop.remaining_ap == 12 - 6 + 12


# -- saves ---------------------------------------------------------------------------------

def _controller_in_shop(seed: int) -> FootballGameController:
    controller, rng = new_controller(seed), random.Random(seed)
    while controller.state.phase is not FootballRunPhase.PRE_MATCH_SHOP:
        assert step(controller, rng)
    return controller


def _restored(controller: FootballGameController) -> FootballGameController:
    return FootballGameController.from_save_data(json.loads(json.dumps(controller.to_save_data())))


def _pre_22i(name: str) -> dict:
    """A real version 15 ``run`` payload, written by the build before plan step 22I."""
    return migrate_payload(json.loads(gzip.decompress(
        (FIXTURES / f"pre_22i_{name}_payload.json.gz").read_bytes())), 15)["run"]


def test_carried_ap_and_the_price_survive_a_save() -> None:
    controller = _controller_in_shop(4)
    controller._shop.finish()
    controller._shop.open_next_visit(2)
    controller._game_number = 2
    controller.move_to_next_day()
    controller.move_to_next_day()
    restored = _restored(controller)
    assert restored.state.shop == controller.state.shop
    assert restored.state.shop.remaining_ap == 24 - 3 and restored.state.shop.next_day_price == 3
    assert restored.move_to_next_day() == controller.move_to_next_day()


def test_an_older_mid_shop_save_pays_its_days_price() -> None:
    assert CURRENT_SCHEMA_VERSION == 16
    controller = FootballGameController.from_save_data(_pre_22i("shop"))
    assert (controller.state.shop.day, controller.state.shop.remaining_ap) == (3, 10)
    assert controller.state.shop.next_day_price == 3
    assert controller.move_to_next_day().shop.remaining_ap == 7


@pytest.mark.slow
def test_an_older_mid_match_save_carries_its_finished_shops_ap() -> None:
    controller = FootballGameController.from_save_data(_pre_22i("match"))
    assert controller.state.phase is FootballRunPhase.MATCH and controller.state.shop.remaining_ap == 10
    rng = random.Random(1)
    while controller.state.phase is FootballRunPhase.MATCH:
        assert step(controller, rng)
    shop = controller.enter_next_shop().shop
    assert shop.remaining_ap == 10 + 12 and shop.next_day_price == 1


# -- rivals --------------------------------------------------------------------------------

@pytest.mark.slow
@pytest.mark.parametrize("difficulty", list(D))
def test_a_rivals_books_balance_under_the_human_rules(difficulty, monkeypatch) -> None:
    """Every shop starts with what the last one left plus 12 and the Sponsors' AP."""
    opened: list[int] = []
    real = FootballAIShopPolicy.shop_visit

    def visit(self, shop):
        saved = self.saved_ap[-1] if self.saved_ap else 0
        assert shop.remaining_ap == saved + 12 + shop.state.future_shop_ap_bonus
        assert shop.next_day_price == 1
        opened.append(shop.remaining_ap)
        real(self, shop)

    monkeypatch.setattr(FootballAIShopPolicy, "shop_visit", visit)
    rival = build_rival(3, AI_TEAM_CATALOG[2].team_id, 13, difficulty)
    assert len(opened) == len(rival.saved_ap) == rival.shops == 12
    if difficulty is D.EASY:
        assert rival.next_days == 0


@pytest.mark.slow
@pytest.mark.parametrize("seed", (5, 6))
def test_a_savers_first_shops_are_the_same_in_every_rebuild(seed) -> None:
    team = AI_TEAM_CATALOG[seed].team_id
    last = build_rival(seed, team, 13, D.HARD)
    for week in (3, 5, 7, 12):
        earlier = build_rival(seed, team, week, D.HARD)
        assert earlier.saved_ap == last.saved_ap[:week - 1]
        assert earlier.purchases == last.purchases[:len(earlier.purchases)]


def _hard_visit(week: int, ap: int, values, monkeypatch) -> FootballShop:
    """One Hard visit where every offer is worth ``values`` (yards per AP)."""
    shop = _shop(week, ap)
    monkeypatch.setattr(football_ai_shop._TeamValues, "card_value",
                        lambda self, card: None if card.is_card_pick else values * card.cost)
    monkeypatch.setattr(football_ai_shop, "UNLOCK_VALUE_PER_SHOP", {})
    FootballAIShopPolicy(D.HARD, random.Random(1)).shop_visit(shop)
    return shop


def test_hard_passes_on_weak_offers_and_spends_on_strong_ones(monkeypatch) -> None:
    week, reserve = max(HARD_SAVE_VALUE.items(), key=lambda item: item[1])
    weak = _hard_visit(week, 12, reserve - 0.5, monkeypatch)
    assert not weak.state.purchased_cards and weak.remaining_ap > 0
    strong = _hard_visit(week, 12, reserve + 1.0, monkeypatch)
    assert strong.state.purchased_cards


@pytest.mark.parametrize("week", (LAST_RIVAL_SHOP_WEEK, FINAL_GAME_NUMBER))
def test_hard_never_saves_on_purpose_in_its_last_shop_or_week_13(week, monkeypatch) -> None:
    assert week not in HARD_SAVE_VALUE
    shop = _hard_visit(week, 12, 0.1, monkeypatch)  # poor offers, but nothing to save for
    assert shop.state.purchased_cards


def test_hard_does_not_hoard_past_its_limit(monkeypatch) -> None:
    week = max(HARD_SAVE_VALUE, key=HARD_SAVE_VALUE.get)
    shop = _hard_visit(week, 40, 0.1, monkeypatch)
    assert shop.state.purchased_cards


@pytest.mark.slow
@shares_week13_rivals
def test_hard_really_saves_and_later_spends() -> None:
    rivals = [week13_rival(seed, AI_TEAM_CATALOG[3].team_id, D.HARD) for seed in range(12)]
    # Somebody carries a purchase's worth of AP, and spends it down again later.
    big = [(rival, index) for rival in rivals for index, ap in enumerate(rival.saved_ap) if ap >= 3]
    assert big
    assert all(min(rival.saved_ap[index:]) < rival.saved_ap[index] for rival, index in big
               if index < len(rival.saved_ap) - 1)
    assert sum(rival.saved_ap[-1] for rival in rivals) / len(rivals) < 3  # little left at the end


# -- the screen ----------------------------------------------------------------------------

def _set_shop(desktop, *, week: int | None = None, ap: int | None = None) -> None:
    controller = desktop.football_controller
    if week is not None:
        controller._game_number = controller._shop._game_number = week
    if ap is not None:
        controller._shop._remaining_ap = ap
    desktop.run_screen.state = controller.state


def _words(desktop) -> list[str]:
    return [text for text, _r, _c in _texts(desktop)]


def _button(desktop, start: str):
    return next(b for b in desktop.run_screen.buttons if b.label.startswith(start))


@pytest.mark.usefixtures("tips_seen")
def test_the_next_day_button_shows_and_needs_the_current_price(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _set_shop(desktop, ap=8)
    for price in (1, 2, 3):
        _draw(desktop)
        with ap_audit() as amounts:
            _draw(desktop)
        assert any(text == f"{price} AP" and NEXT_DAY_RECT.contains(rect) and NEXT_DAY_RECT.contains(mark)
                   for text, mark, rect in amounts)
        assert _button(desktop, "NEXT DAY").enabled
        _activate(desktop, f"NEXT DAY · {price} AP")
    _draw(desktop)
    button = _button(desktop, "NEXT DAY")  # 2 AP left, 4 needed
    assert button.label == "NEXT DAY · 4 AP" and not button.enabled


@pytest.mark.usefixtures("tips_seen")
def test_a_higher_price_flashes_briefly_and_a_new_shop_does_not(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    clock = [1000]
    view = desktop.run_screen._shop_view()
    view.clock = lambda: clock[0]
    _draw(desktop)
    assert view.price_flash.strength() == 0
    _activate(desktop, "NEXT DAY · 1 AP")
    _draw(desktop)
    assert view.price_flash.strength() == 1
    flashing = pygame.image.tobytes(_draw(desktop).subsurface(NEXT_DAY_RECT), "RGB")
    clock[0] += POWER_FLASH_MS
    assert view.price_flash.strength() == 0
    assert pygame.image.tobytes(_draw(desktop).subsurface(NEXT_DAY_RECT), "RGB") != flashing
    desktop.football_controller._shop.finish()
    desktop.football_controller._shop.open_next_visit(2)  # the price drops to 1
    _set_shop(desktop, week=2)
    _draw(desktop)
    assert view.price_flash.strength() == 0


@pytest.mark.usefixtures("tips_seen")
def test_the_hint_says_what_is_saved_nothing_at_zero_and_cannot_in_week_13(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _set_shop(desktop, ap=5)
    assert "5 AP saved for the next shop." in _words(desktop)
    _set_shop(desktop, ap=0)
    assert not any("saved" in text for text in _words(desktop))
    _set_shop(desktop, week=FINAL_GAME_NUMBER, ap=5)
    words = _words(desktop)
    assert LAST_SHOP_HINT in words and not any("saved for" in text for text in words)
    _set_shop(desktop, ap=0)
    assert LAST_SHOP_HINT not in _words(desktop)


@pytest.mark.usefixtures("tips_seen")
def test_a_shop_opened_with_saved_ap_says_where_it_came_from_for_a_moment(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    screen, controller = desktop.run_screen, desktop.football_controller
    clock = [1000]
    view = screen._shop_view()
    view.clock = lambda: clock[0]

    def open_with(saved: int, week: int = 2) -> None:
        shop = controller._shop
        shop._game_number, shop._remaining_ap, shop._finished = week - 1, saved, True
        controller._game_number = week - 1
        controller._phase = FootballRunPhase.READY_FOR_NEXT_GAME
        screen.state = controller.state
        screen._open_next_shop()

    open_with(5)
    assert "12 new AP + 5 saved." in _words(desktop)
    clock[0] += SAVED_NOTE_MS - 1
    assert "12 new AP + 5 saved." in _words(desktop)
    clock[0] += 1
    assert "17 AP saved for the next shop." in _words(desktop)

    open_with(5)
    assert "12 new AP + 5 saved." in _words(desktop)
    _activate(desktop, "NEXT DAY · 1 AP")  # the total changed: back to the hint
    assert "16 AP saved for the next shop." in _words(desktop)

    open_with(0)
    assert "12 AP saved for the next shop." in _words(desktop)

    open_with(5, week=3)  # the rarity unlock popup covers it: its time starts afterwards
    _draw(desktop)
    assert view.unlock_open
    clock[0] += SAVED_NOTE_MS * 2
    _draw(desktop)
    _key(desktop, pygame.K_RETURN)
    assert "12 new AP + 5 saved." in _words(desktop)

    open_with(5)
    screen.last_error = "No."  # an error comes first
    words = _words(desktop)
    assert any("CHECK" in text for text in words) and "12 new AP + 5 saved." not in words


@pytest.mark.slow
@pytest.mark.usefixtures("tips_seen")
def test_the_flash_and_the_note_redraw_themselves_then_go_idle(tmp_path: Path, monkeypatch) -> None:
    pygame.init()
    desktop = _shop_desktop(tmp_path)
    controller = desktop.football_controller
    flash, note = POWER_FLASH_MS // TICK_MS, SAVED_NOTE_MS // TICK_MS

    def saved_note():
        _set_shop(desktop, ap=17)
        desktop.run_screen._shop_view().opened_with_saved_ap(controller.state.shop, 5)
        return [_motion((640, 5))]

    desktop.run_screen._shop_view().opening.finish()
    loop = _run(desktop, {90: _loop_click(desktop, "NEXT DAY · 1 AP"), 240: saved_note},
                250 + note + 40, monkeypatch)
    assert loop.drew_every_tick(90, 90 + flash)
    assert loop.frames[91] != loop.frames[90 + flash - 2]  # the flash fades
    whole = {tick for tick in loop.frames if tick not in loop.areas}  # the rest is the ball and ripple
    assert not whole & set(range(95 + flash, 240))
    assert not whole & set(range(245, 236 + note))  # the note holds still...
    changed = [tick for tick in whole if tick > 235 + note]
    assert changed and loop.frames[max(changed)] != loop.frames[241]  # ...then the hint returns
    assert loop.last == loop.fresh


def test_the_first_visit_tip_comes_before_the_saved_ap_note(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _draw(desktop)
    assert desktop.run_screen.tips.current == TIP_SHOP
    desktop.run_screen._shop_view().opened_with_saved_ap(desktop.football_controller.state.shop, 5)
    assert not any("saved" in text and "new" in text for text in _words(desktop))


@pytest.mark.usefixtures("tips_seen")
@pytest.mark.parametrize("ap", (45, 188))
def test_large_ap_totals_and_prices_are_whole(tmp_path: Path, ap: int) -> None:
    desktop = _shop_desktop(tmp_path)
    _set_shop(desktop, ap=ap)
    desktop.football_controller._shop._day = 12
    desktop.run_screen.state = desktop.football_controller.state
    state = desktop.run_screen.state
    desktop.run_screen.state = replace(state, shop=replace(state.shop, sponsors=(FootballPosition.QB, FootballPosition.RB)))
    _draw(desktop)
    records = _texts(desktop)
    _assert_text_fits(records)
    assert f"{ap} AP saved for the next shop." in [text for text, _r, _c in records]
    with ap_audit() as amounts:
        _draw(desktop)
    for text, box in ((f"{ap} AP", WALLET_RECT), ("+2 NEXT SHOP", WALLET_RECT), ("12 AP", NEXT_DAY_RECT)):
        clear = box if text.startswith("+") else box.inflate(-12, 0)  # clear of the frame
        assert any(text == other and clear.contains(mark) and clear.contains(rect)
                   for other, mark, rect in amounts), text
    hint = next(rect for text, rect, _c in records if "saved" in text)
    assert NOTE_RECT.contains(hint)


# -- the playtest log ----------------------------------------------------------------------

@pytest.mark.parametrize("week", (1, FINAL_GAME_NUMBER))
def test_the_log_counts_rising_prices_and_saved_or_wasted_ap(tmp_path: Path, week: int) -> None:
    controller = _controller_in_shop(9)
    controller._game_number = controller._shop._game_number = week
    log = PlaytestLogFile(tmp_path / "log.jsonl")
    recorder = PlaytestRecorder.start(log, False, controller.run_id, controller.state,
                                      source="new", now=lambda: 0.0)
    recorder.observe(controller.state, SHOP)
    for action in (controller.move_to_next_day, controller.move_to_next_day, controller._shop.finish):
        old = controller.state
        action()
        recorder.decision(old, controller.state)
    recorder._close_segment()
    visit = next(event for event in log.events() if event["event"] == "shop")
    assert (visit["ap_start"], visit["ap_spent"], visit["next_days"], visit["next_day_ap"]) == (12, 3, 2, 3)
    last = week == FINAL_GAME_NUMBER
    assert (visit["ap_saved"], visit["ap_wasted"]) == ((0, 9) if last else (9, 0))
