"""Plan step 22K's shop screen: selling with two presses, five coach spots, Sponsor
badges, Payday payouts, hover boxes with current values, and the AP box."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.engine.football_enums import FootballPosition
from src.engine.football_shop_catalog import (
    BYE_WEEK_CARD,
    COACH_UPGRADE_CATALOG,
    SPONSOR_CATALOG,
    TRANSFER_CATALOG,
    _play_scheme_catalog,
)
from src.engine.football_shop_models import FootballShopSection
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui import football_depth_chart, football_player_popup, football_shop_roster
from src.ui.coach_upgrade_art import upgrade_picture
from src.ui.football_inspect import HOVER_DELAY_MS
from src.ui.football_shop_header import WALLET_RECT, draw_ap_box
from src.ui.football_shop_roster import SELL_ASK, CoachTileButton, sell_rect
from src.ui.football_shop_sign import BALL_AREA
from src.ui.football_shop_view import FIRST_TILE, PANELS
from src.ui.football_ui_kit import text_audit
from src.ui.style import YELLOW

from test_football_desktop import _assert_text_fits
from test_football_shop_screens import _cards, _click, _clock, _draw, _key, _move, _shop_desktop, _texts
from test_idle_frames import FLIGHT_TICKS, RIPPLE_TICK, _motion, _run

pytestmark = pytest.mark.usefixtures("tips_seen")

COACHES = {card.card_id: card for card in COACH_UPGRADE_CATALOG}
T, P = FootballShopSection.TEAM, FootballShopSection.PLAYBOOK
FIVE = ("war_chest", "win_streak", "coach_of_the_year", "small_playbook", "special_teams_coach")
QB = FootballPosition.QB


def _set(desktop, *coaches, ap=23, week=8, sponsors=(), team=(), plays=()):
    controller = desktop.football_controller
    shop = controller._shop
    controller._game_number = shop._game_number = week
    shop._remaining_ap = ap
    shop._owned_coach_upgrades = [COACHES[card_id] for card_id in coaches]
    shop._sponsors = list(sponsors)
    shop._transfer_offer_stats = {}
    shop._offers[T] = [*team, *[None] * (4 - len(team))]
    shop._offers[P] = [*plays, *[None] * (4 - len(plays))]
    for card in team:
        shop._note_new_offer(card)
    desktop.run_screen._shop_view()._unlock_closed_week = week
    desktop.run_screen.state = controller.state
    return shop


def _coach_tiles(desktop) -> list[CoachTileButton]:
    _draw(desktop)
    return [b for b in desktop.run_screen.buttons if isinstance(b, CoachTileButton)]


def _words(desktop) -> list[str]:
    records = _texts(desktop)
    _assert_text_fits(records)
    return [text for text, _r, _c in records]


def _owned(desktop) -> list[str]:
    return [card.card_id for card in desktop.football_controller.state.shop.owned_coach_upgrades]


# -- selling -------------------------------------------------------------------------------

def test_selling_takes_two_clicks_on_the_sell_button(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _set(desktop, "war_chest", "iron_lungs", ap=10)
    first, second = _coach_tiles(desktop)
    assert "2 / 5" in _words(desktop)
    _click(desktop, (first.rect.left + 12, first.rect.top + 12))  # the tile, not its SELL button
    assert SELL_ASK not in _words(desktop) and len(_owned(desktop)) == 2
    _click(desktop, sell_rect(first.rect).center)
    assert SELL_ASK in _words(desktop) and len(_owned(desktop)) == 2
    _click(desktop, sell_rect(second.rect).center)  # another coach's: that one asks now
    assert _words(desktop).count(SELL_ASK) == 1 and len(_owned(desktop)) == 2
    _click(desktop, sell_rect(second.rect).center)
    assert _owned(desktop) == ["war_chest"]
    assert desktop.football_controller.state.shop.remaining_ap == 11
    assert SELL_ASK not in _words(desktop)


@pytest.mark.parametrize("how", ("click", "tab", "escape", "next day"))
def test_anything_else_cancels_a_sale(tmp_path: Path, how: str) -> None:
    desktop = _shop_desktop(tmp_path)
    _set(desktop, "war_chest", ap=10)
    tile, = _coach_tiles(desktop)
    _click(desktop, sell_rect(tile.rect).center)
    assert SELL_ASK in _words(desktop)
    if how == "click":
        _click(desktop, (640, 6))
    elif how == "tab":
        _key(desktop, pygame.K_TAB)
    elif how == "escape":
        _key(desktop, pygame.K_ESCAPE)
        assert not desktop.run_screen.pause.is_open  # it only cancels the sale
    else:
        _click(desktop, next(b for b in desktop.run_screen.buttons if b.label.startswith("NEXT DAY")).rect.center)
        assert desktop.football_controller.state.shop.day == 2  # the click still does its job
    assert SELL_ASK not in _words(desktop)
    assert _owned(desktop) == ["war_chest"]
    if how == "escape":
        _key(desktop, pygame.K_ESCAPE)
        assert desktop.run_screen.pause.is_open


def test_selling_by_keyboard(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _set(desktop, "war_chest", "coach_of_the_year", ap=0)
    screen = desktop.run_screen
    target = _coach_tiles(desktop)[1]
    index = screen.buttons.index(target)
    assert index == FIRST_TILE + 8 + 1  # after the offers, the players, and the first coach
    while screen.focus_index != index:
        _key(desktop, pygame.K_TAB)
        _draw(desktop)
    _key(desktop, pygame.K_RETURN)
    assert SELL_ASK in _words(desktop) and len(_owned(desktop)) == 2
    _key(desktop, pygame.K_RETURN)
    assert _owned(desktop) == ["war_chest"]
    assert desktop.football_controller.state.shop.remaining_ap == 3


# -- five spots ----------------------------------------------------------------------------

def test_a_full_staff_grays_coach_offers_until_one_is_sold(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _set(desktop, *FIVE, team=(COACHES["identity_offense"], BYE_WEEK_CARD))
    words = _words(desktop)
    assert {"5 / 5", "SELL A COACH FIRST"} <= set(words) and "OPEN SPOT" not in words
    offer, bye = _cards(desktop, T)
    assert not offer.purchasable and offer.enabled and bye.purchasable
    offer.action()
    assert _owned(desktop) == list(FIVE)
    desktop.football_controller.sell_coach("win_streak")
    desktop.run_screen.state = desktop.football_controller.state
    words = _words(desktop)
    assert "4 / 5" in words and words.count("OPEN SPOT") == 1 and "SELL A COACH FIRST" not in words
    assert _cards(desktop, T)[0].purchasable


# -- hover boxes ---------------------------------------------------------------------------

def _hover(desktop, button) -> str:
    now = _clock(desktop)
    _move(desktop, (640, 6))
    _draw(desktop)
    _move(desktop, (button.rect.centerx, button.rect.top + 20))
    _draw(desktop)
    now[0] += HOVER_DELAY_MS + 1
    with text_audit() as records:
        _draw(desktop)
    _assert_text_fits(records)
    assert desktop.run_screen._shop_view().inspect_open
    return " ".join(text for text, _r, _c in records)


def test_an_owned_coachs_box_has_its_rule_and_what_it_is_worth_now(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _set(desktop, *FIVE, ap=23)
    expected = {"war_chest": "+4 power: 23 AP on hand.", "win_streak": "+0 power: 0 wins in a row.",
                "coach_of_the_year": "+8 power: 4 other coaches.",
                "small_playbook": "ON: your offensive playbook has 8 cards.",
                "special_teams_coach": "25% fewer blocked kicks"}
    for tile in _coach_tiles(desktop):
        assert "".join(expected[tile.card_id].split()) in "".join(_hover(desktop, tile).split()), tile.card_id


def test_an_offers_box_shows_its_value_too(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _set(desktop, "war_chest", team=[COACHES[i] for i in ("coach_of_the_year", "identity_offense",
                                                        "identity_defense")])
    texts = {button.card_id: "".join(_hover(desktop, button).split()) for button in _cards(desktop, T)}
    assert "+2power:1othercoach." in texts["coach_of_the_year"]
    assert "OFF:youown4runplaysand4passplays." in texts["identity_offense"]
    assert "OFF:youown4rundefensesand4passdefenses." in texts["identity_defense"]


# -- Sponsors and Payday cards -----------------------------------------------------------------

def test_the_sponsor_badge_is_on_the_tile_popup_and_depth_chart(tmp_path: Path, monkeypatch) -> None:
    drawn = []
    for module in (football_shop_roster, football_player_popup, football_depth_chart):
        original = module.draw_gold_disc
        monkeypatch.setattr(module, "draw_gold_disc", lambda *args, _o=original, _m=module.__name__, **kw:
                            drawn.append((_m.rsplit(".", 1)[1], args[-1])) or _o(*args, **kw))
    desktop = _shop_desktop(tmp_path)
    _set(desktop, sponsors=(QB,))
    _draw(desktop)
    assert drawn == [("football_shop_roster", "+1")]
    desktop.run_screen._shop_view().open_player_popup(QB)
    drawn.clear()
    _draw(desktop)
    assert ("football_player_popup", "+1") in drawn
    desktop.run_screen._shop_view().open_player_popup(FootballPosition.RB)
    drawn.clear()
    _draw(desktop)
    assert not any(name == "football_player_popup" for name, _label in drawn)
    desktop.run_screen._shop_view().close_player_popup()
    desktop.run_screen.shop_review.open_depth_chart()
    drawn.clear()
    _draw(desktop)
    assert drawn == [("football_depth_chart", "+1")]


def test_the_sponsor_offer_shows_its_player_and_a_transfer_warns_it_ends(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    sponsor = next(card for card in SPONSOR_CATALOG if card.sponsor is FootballPosition.WR)
    transfer = next(card for card in TRANSFER_CATALOG if card.transfer.position is QB)
    _set(desktop, sponsors=(QB,), team=(sponsor, transfer))
    assert any("WR" in text for text in _words(desktop))
    _cards(desktop, T)[1].action()
    assert desktop.run_screen._shop_view().confirm_open
    assert "Sponsor" in " ".join(_words(desktop))


def test_a_payday_card_shows_what_it_pays_as_the_deck_changes(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    catalog = {card.card_id: card for card in _play_scheme_catalog()}
    _set(desktop, plays=(catalog["payday:run"], catalog["play:inside_run_rb"]))
    assert any("Pays 2 AP" in text for text in _words(desktop))  # 4 runs
    _click(desktop, _cards(desktop, P)[1].hit_rect.center)
    assert any("Pays 2 AP" in text for text in _words(desktop))  # 5 runs
    _click(desktop, _cards(desktop, P)[0].hit_rect.center)
    assert desktop.football_controller.state.shop.remaining_ap == 23 - catalog["play:inside_run_rb"].cost - 2 + 2


# -- the AP box, pictures, and stillness ---------------------------------------------------------

@pytest.mark.parametrize("amount", (0, 7, 45, 111, 188, 888, 999))
def test_the_ap_box_holds_everything_clear_of_its_frame(amount: int) -> None:
    pygame.init()
    for bonus in range(9):
        surface = pygame.Surface((1280, 720))
        with text_audit() as records:
            area = draw_ap_box(surface, WALLET_RECT, amount, bonus)
        _assert_text_fits(records)
        assert WALLET_RECT.inflate(-10, -6).contains(area), (amount, bonus, area)
        words = [text for text, _r, _c in records]
        assert str(amount) in words and any(f"+{bonus}" in text for text in words) is (bonus > 0)
        rects = [rect for _t, rect, _c in records]
        assert not any(a.colliderect(b) for i, a in enumerate(rects) for b in rects[i + 1:])


@pytest.mark.slow
def test_every_coach_and_bye_week_has_its_own_cached_picture() -> None:
    pygame.init()
    ids = [*COACHES, "bye_week"]
    pictures = {card_id: upgrade_picture(card_id, 78) for card_id in ids}
    assert len({pygame.image.tobytes(picture, "RGBA") for picture in pictures.values()}) == len(ids) == 39
    assert all(picture.get_size() == (78, 78) for picture in pictures.values())
    assert upgrade_picture("war_chest", 78) is pictures["war_chest"]


@pytest.mark.slow
def test_a_full_shop_draws_only_its_movement_while_idle(tmp_path: Path, monkeypatch) -> None:
    pygame.init()
    desktop = _shop_desktop(tmp_path)
    _set(desktop, *FIVE, sponsors=PLAYER_DRAFT_ORDER, team=(COACHES["identity_offense"], BYE_WEEK_CARD))
    tile = _coach_tiles(desktop)[0]
    ask = [_motion(sell_rect(tile.rect).center)] + [
        pygame.event.Event(kind, {"pos": sell_rect(tile.rect).center, "button": 1})
        for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)]
    desktop.run_screen._shop_view().opening.finish()
    loop = _run(desktop, {120: ask}, 260, monkeypatch)
    # Between the first ball flight and the first ripple nothing is drawn, and "SURE?"
    # holds still too.
    assert loop.only_moved(3, 2 + FLIGHT_TICKS, BALL_AREA)
    assert loop.drew_none(3 + FLIGHT_TICKS, 119)
    assert loop.drew_none(122, 142) and loop.drew_none(145, RIPPLE_TICK)  # (the tooltip opens between)
    assert loop.only_moved(RIPPLE_TICK + 1, 225, PANELS[T].union(PANELS[P]))
    assert loop.drew_none(226, 260)
    assert YELLOW and loop.last == loop.fresh
