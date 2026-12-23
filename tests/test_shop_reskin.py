"""The retro shop (plan step 20): the first-visit tip in the bottom bar, the gold
whistle before every AP amount, gray price buttons on cards you can't afford, and the
raised, yellow-framed hovered or focused card with its still arrow."""

from __future__ import annotations

import os
import re
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.engine.football_enums import FootballPosition
from src.engine.football_shop_models import (
    FootballShopRarity,
    FootballShopSection,
    FootballUpgradeDuration,
    FootballUpgradeStat,
)
from src.ui import pixel
from src.ui.football_run_screen import SHOP_TIP_RECT
from src.ui.football_shop_card_paint import RAISE, ShopCardButton, price_rect
from src.ui.football_shop_view import NOTE_RECT, WALLET_RECT
from src.ui.football_tips import TIP_SHOP, TIP_TEXT
from src.ui.football_ui_kit import ap_audit, rarity_color, text_audit
from src.ui.style import BUTTON_OFF, BUTTON_ROLES, YELLOW

from test_football_desktop import _activate, _surface
from test_football_shop_screens import (
    _cards,
    _click,
    _draw,
    _every_kind,
    _key,
    _move,
    _player_card,
    _shop_desktop,
)

HINT = "12 AP SAVED FOR NEXT SHOP"
AMOUNT = re.compile(r"^\+?\d+ AP\b(?! SAVED)")  # the saving hint is a sentence: no whistle


def _records(desktop):
    with text_audit() as texts, ap_audit() as amounts:
        surface = _draw(desktop)
    return surface, list(texts), list(amounts)


# -- the tip in the bottom bar -------------------------------------------------------------

@pytest.mark.parametrize("how", ["got it", "esc"])
def test_the_tip_takes_the_hint_spot_and_the_hint_returns_once_dismissed(tmp_path: Path, how: str) -> None:
    desktop = _shop_desktop(tmp_path)
    screen = desktop.run_screen
    _draw(desktop)
    _surface_, texts, _amounts = _records(desktop)
    assert screen.tips.current == TIP_SHOP
    assert SHOP_TIP_RECT == NOTE_RECT and screen.tips.rect == NOTE_RECT
    shown = " ".join(text for text, _r, _c in texts)
    assert TIP_TEXT[TIP_SHOP].split()[0] in shown
    # The tip sits in the bottom bar between PLAYBOOK and FINISH SHOP, never the header.
    labels = {button.label: button.rect for button in screen.buttons}
    assert labels["PLAYBOOK"].right < NOTE_RECT.left and NOTE_RECT.right < labels["FINISH SHOP / START MATCH"].left
    assert NOTE_RECT.top > labels["DEPTH CHART"].bottom
    assert HINT not in [text for text, _r, _c in texts]

    if how == "got it":
        point = screen.tips.button_rect.center
        for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            desktop.router.handle_event(pygame.event.Event(kind, {"pos": point, "button": 1}))
    else:
        _key(desktop, pygame.K_ESCAPE)
    assert screen.tips.current is None and not screen.pause.is_open
    _draw(desktop)
    _surface_, texts, _amounts = _records(desktop)
    hint = [rect for text, rect, _c in texts if text == HINT]
    assert len(hint) == 1 and NOTE_RECT.contains(hint[0])
    assert abs(hint[0].centerx - NOTE_RECT.centerx) <= 1
    assert TIP_TEXT[TIP_SHOP].split()[0] not in " ".join(text for text, _r, _c in texts)


# -- the whistle -------------------------------------------------------------------------------

def _assert_whistles(texts, amounts) -> int:
    """Every AP amount drawn has the whistle just before it, on its line."""
    drawn = [(text, rect) for text, rect, _c in texts if AMOUNT.match(text)]
    whistled = {(text, tuple(rect)) for text, _mark, rect in amounts}
    for text, rect in drawn:
        assert (text, tuple(rect)) in whistled or any(
            text == other and rect.colliderect(area) for other, _mark, area in amounts), text
    for text, mark, rect in amounts:
        assert mark.right <= rect.left <= mark.right + 5 * pixel.DOT, (text, mark, rect)
        assert mark.top < rect.bottom and rect.top < mark.bottom, (text, mark, rect)
        assert mark.width > 0
    return len(drawn)


@pytest.mark.usefixtures("tips_seen")
def test_the_whistle_comes_before_every_ap_amount(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    shop = _every_kind(desktop, ap=12)
    screen = desktop.run_screen
    screen.state = replace(screen.state, shop=replace(shop, future_shop_ap_bonus=2))
    surface, texts, amounts = _records(desktop)
    # Wallet, NEXT DAY, every price button and unlock price, and the next-shop bonus.
    labels = {text for text, _mark, _rect in amounts}
    assert {"12 AP", "1 AP", "+2 AP NEXT SHOP"} <= labels
    for text, mark, rect in amounts:
        if text in ("12 AP", "+2 AP NEXT SHOP"):
            assert WALLET_RECT.contains(mark) and WALLET_RECT.contains(rect), text
    prices = [button for button in _cards(desktop) if not button.label == "PURCHASED"]
    for button in prices:
        assert any(price_rect(button.card_rect).contains(rect) and text == button.label
                   for text, _m, rect in amounts), button.label
    for slot_price in ("4 AP", "6 AP", "5 AP"):  # the locked slots' unlock prices
        assert slot_price in labels
    assert _assert_whistles(texts, amounts) >= 10
    # The whistle is gold.
    text, mark, _rect = next(record for record in amounts if record[0] == "12 AP")
    assert YELLOW[:3] in {tuple(surface.get_at((x, y)))[:3] for x in range(mark.left, mark.right)
                          for y in range(mark.top, mark.bottom)}
    # No whistle on the saving hint.
    hint = next(rect for text, rect, _c in texts if text == HINT)
    assert not any(mark.colliderect(hint.inflate(40, 0)) for _t, mark, _r in amounts)


@pytest.mark.usefixtures("tips_seen")
def test_the_inspect_panel_price_has_the_whistle(tmp_path: Path) -> None:
    from src.ui.football_inspect import draw_inspect_panel

    desktop = _shop_desktop(tmp_path)
    _every_kind(desktop)
    view = desktop.run_screen._shop_view()
    _draw(desktop)
    for key, (content, anchor) in view._inspect_contents.items():
        if isinstance(content, tuple):
            continue  # a card's hover boxes: its price is on its button
        with text_audit() as texts, ap_audit() as amounts:
            draw_inspect_panel(_surface(), anchor, content, pygame.Rect(12, 12, 1256, 696))
        assert f"{content.cost} AP" in {text for text, _m, _r in amounts}, key
        _assert_whistles(texts, amounts)


# -- price buttons -------------------------------------------------------------------------------

def _face_color(surface: pygame.Surface, button: ShopCardButton) -> tuple[int, int, int]:
    price = price_rect(button.card_rect)
    return tuple(surface.get_at((price.left + 4, price.top + 8)))[:3]


@pytest.mark.usefixtures("tips_seen")
def test_unaffordable_price_buttons_are_gray_and_the_card_stays_whole(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _every_kind(desktop, ap=2)
    _move(desktop, (5, 700))  # nothing hovered
    surface, texts, _amounts = _records(desktop)
    cards = {button.card_id: button for button in desktop.run_screen.buttons
             if isinstance(button, ShopCardButton) and button.card_id is not None}
    affordable = cards[_player_card(FootballPosition.SAFETIES, FootballUpgradeStat.STAMINA,
                                    FootballShopRarity.UNCOMMON, FootballUpgradeDuration.TEMPORARY).card_id]
    expensive = cards[_player_card(FootballPosition.LINEBACKERS, FootballUpgradeStat.VOLATILITY,
                                   FootballShopRarity.RARE).card_id]
    coach = cards["vertical_threat"]
    assert affordable.purchasable and _face_color(surface, affordable) == BUTTON_ROLES["spend"][:3]
    for button in (expensive, coach):
        assert not button.purchasable
        assert _face_color(surface, button) == BUTTON_OFF[:3]  # gray, like a locked slot's
        # The card keeps its full art and text.
        inside = [text for text, rect, _c in texts if button.card_rect.contains(rect)]
        assert len(inside) >= 2, inside
    locked = next(button for button in desktop.run_screen.buttons
                  if isinstance(button, ShopCardButton) and button.card_id is None and not button.enabled)
    assert _face_color(surface, locked) == BUTTON_OFF[:3]
    assert "LINEBACKERS" in [text for text, rect, _c in texts if expensive.card_rect.contains(rect)]
    # Hover details still work on a card you can't afford.
    view = desktop.run_screen._shop_view()
    assert (expensive.section.value, expensive.slot_number) in view._inspect_contents


# -- the selected card --------------------------------------------------------------------------

def _frame_pixel(surface, card: pygame.Rect, raised: bool) -> tuple[int, int, int]:
    """The frame color on the card's left edge (inside the ink outline)."""
    y = card.centery - (RAISE if raised else 0)
    return tuple(surface.get_at((card.left + pixel.DOT, y)))[:3]


def _arrow_pixels(surface, card: pygame.Rect) -> set[tuple[int, int, int]]:
    top = card.top - RAISE
    return {tuple(surface.get_at((card.centerx, y)))[:3] for y in range(top - 16, top - 2)}


@pytest.mark.usefixtures("tips_seen")
def test_the_focused_or_hovered_card_is_raised_with_the_yellow_frame_and_arrow(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _every_kind(desktop)
    screen = desktop.run_screen
    _move(desktop, (5, 700))
    _draw(desktop)
    first = next(index for index, button in enumerate(screen.buttons)
                 if isinstance(button, ShopCardButton) and button.card_id is not None and button.purchasable)
    while screen.focus_index != first:
        _key(desktop, pygame.K_TAB)
    surface = _draw(desktop)
    focused = screen.buttons[first]
    others = [button for button in screen.buttons if isinstance(button, ShopCardButton)
              and button.card_id is not None and button is not focused and not button.label == "PURCHASED"]
    assert _frame_pixel(surface, focused.card_rect, raised=True) == YELLOW[:3]
    assert YELLOW[:3] in _arrow_pixels(surface, focused.card_rect)
    for button in others:
        assert _frame_pixel(surface, button.card_rect, raised=False) == rarity_color(
            screen.state.shop.section(button.section).slots[button.slot_number - 1].card.rarity)[:3]
        assert YELLOW[:3] not in _arrow_pixels(surface, button.card_rect)
    # The pointer area covers the card raised or not, so it never flickers.
    assert focused.rect.top == focused.card_rect.top - RAISE and focused.rect.bottom == focused.card_rect.bottom


@pytest.mark.usefixtures("tips_seen")
def test_the_raised_card_still_buys_by_keyboard_and_by_its_raised_price(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    controller = desktop.football_controller
    screen = desktop.run_screen
    card = _cards(desktop, FootballShopSection.PLAYER_UPGRADES)[0]
    _move(desktop, card.card_rect.center)
    surface = _draw(desktop)
    assert _frame_pixel(surface, card.card_rect, raised=True) == YELLOW[:3]
    assert YELLOW[:3] in _arrow_pixels(surface, card.card_rect)
    raised_price = price_rect(card.card_rect).move(0, -RAISE)
    assert card.hit_rect.contains(raised_price)
    _click(desktop, (raised_price.centerx, raised_price.top + 2))
    assert len(controller.state.shop.purchased_upgrades) == 1

    second = _cards(desktop, FootballShopSection.PLAYER_UPGRADES)[1]
    _move(desktop, (5, 700))
    target = screen.buttons.index(second)
    while screen.focus_index != target:
        _key(desktop, pygame.K_TAB)
    surface = _draw(desktop)
    assert _frame_pixel(surface, second.card_rect, raised=True) == YELLOW[:3]
    _key(desktop, pygame.K_RETURN)
    assert len(controller.state.shop.purchased_upgrades) == 2


@pytest.mark.usefixtures("tips_seen")
def test_pause_is_top_right_and_the_bottom_bar_matches_the_mockup(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    _draw(desktop)
    buttons = {button.label: button for button in desktop.run_screen.buttons}
    pause = buttons["PAUSE"].rect
    assert pause.top < 40 and pause.right == 1260
    assert pause.left > WALLET_RECT.right
    bar = [buttons[label].rect for label in ("NEXT DAY · 1 AP", "PLAYBOOK", "FINISH SHOP / START MATCH")]
    assert len({rect.top for rect in bar}) == 1 and bar[0].left < bar[1].left < bar[2].left
    assert buttons["FINISH SHOP / START MATCH"].variant == "kit-primary"
    _activate(desktop, "FINISH SHOP / START MATCH")
    assert desktop.football_controller.state.match is not None
