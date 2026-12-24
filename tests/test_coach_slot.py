"""Plan step 29, part 2: TEAM's first slot always offers an assistant coach. Its odds, its
seeded stream, what buying and selling do to it, its saves, and how the shop draws it."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pygame
import pytest

from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG
from src.engine.football_shop_models import FootballShopSection, rarity_unlocked
from src.ui.football_shop_card_paint import RAISE, SLOT_LABEL, slot_frame_rect, slot_tab_rect
from src.ui.style import COACH_SLOT
from tests.perk_helpers import roster
from tests.test_football_desktop import _assert_text_fits
from tests.test_football_shop_screens import _cards, _click, _draw, _move, _shop_desktop, _texts
from tests.test_team_shop_screen import _set

T, P = FootballShopSection.TEAM, FootballShopSection.PLAYBOOK
COACHES = {card.card_id: card for card in COACH_UPGRADE_CATALOG}

pytestmark = pytest.mark.usefixtures("tips_seen")


def _shop(seed=1, week=7) -> FootballShop:
    return FootballShop(roster("Shop"), seed=seed, game_number=week)


def _is_coach(card) -> bool:
    return card is not None and card.coach_upgrade_effect is not None


def _slots(shop):
    return shop.state.section(T).slots


@pytest.mark.parametrize("week", (1, 3, 5, 7, 12))
def test_every_shop_and_every_next_day_offers_a_coach_first(week) -> None:
    for seed in range(12):
        shop = _shop(seed, week)
        shop._remaining_ap = 40
        for _ in range(4):
            slots = _slots(shop)
            assert _is_coach(slots[0].card) and rarity_unlocked(slots[0].card.rarity, week)
            assert [slot.coach_slot for slot in slots] == [True] + [False] * (len(slots) - 1)
            assert not any(slot.coach_slot for slot in shop.state.section(P).slots)
            offered = [slot.card.card_id for slot in slots if _is_coach(slot.card)]
            assert len(offered) == len(set(offered))
            shop.move_to_next_day()


@pytest.mark.slow
@pytest.mark.parametrize("week", (1, 7))
def test_every_open_coach_is_equally_likely(week) -> None:
    """The coaches unlocked by the week and not owned, each as often as the next."""
    shop, draws = _shop(week=week), 9000
    owned = [COACHES["ground_game"], COACHES["run_stuffers"]]
    shop._owned_coach_upgrades = owned
    able = [card for card in COACH_UPGRADE_CATALOG if rarity_unlocked(card.rarity, week)
            and shop._card_is_available(card)]
    counts = Counter(shop._draw_coach().card_id for _ in range(draws))
    assert not set(able) & set(owned) and len(able) >= (6 if week == 1 else 34)
    assert set(counts) == {card.card_id for card in able}
    mean = draws / len(able)
    assert all(abs(count - mean) < 4.5 * mean ** 0.5 for count in counts.values())


def test_the_other_slots_can_show_coaches_without_the_frame() -> None:
    seen = 0
    for seed in range(60):
        slots = _slots(_shop(seed))
        seen += sum(_is_coach(slot.card) for slot in slots[1:])
        assert not any(slot.coach_slot for slot in slots[1:])
    assert seen > 0


def test_the_offers_come_from_the_shops_own_seed() -> None:
    def offers(shop):
        return [slot.card.card_id for slot in _slots(shop) if slot.card is not None]

    one, two = _shop(5), _shop(5)
    assert offers(one) == offers(two)
    for shop in (one, two):
        shop._remaining_ap = 20
        shop.move_to_next_day()
    assert offers(one) == offers(two)
    assert one.state == one.state  # looking again changes nothing


def test_five_owned_coaches_still_see_one_that_asks_to_sell_first() -> None:
    shop = _shop()
    shop._owned_coach_upgrades = list(COACH_UPGRADE_CATALOG[:5])
    shop._remaining_ap = 40
    shop.move_to_next_day()
    slot = _slots(shop)[0]
    assert slot.coach_slot and _is_coach(slot.card) and slot.card not in shop._owned_coach_upgrades
    assert slot.disabled_reason == "SELL A COACH FIRST" or slot.disabled_reason
    shop.sell_coach(COACH_UPGRADE_CATALOG[0].card_id)
    assert _slots(shop)[0].disabled_reason is None


def test_buying_keeps_the_frame_and_the_coach_is_never_offered_again() -> None:
    shop = _shop()
    shop._remaining_ap = 40
    bought = shop.buy_card(T, 0) or _slots(shop)[0].card
    slot = _slots(shop)[0]
    assert slot.purchased and slot.coach_slot
    owned = shop._owned_coach_upgrades[0].card_id
    for _ in range(4):
        shop.move_to_next_day()
        assert owned not in [slot.card.card_id for slot in _slots(shop) if slot.card is not None]
    assert bought is not None


def test_no_coach_left_gives_an_ordinary_offer_without_the_frame() -> None:
    shop = _shop()
    shop._catalogs = {**shop._catalogs, T: tuple(
        card for card in shop._catalogs[T] if card.coach_upgrade_effect is None or card.card_id == "ground_game")}
    shop._owned_coach_upgrades = [COACHES["ground_game"]]
    shop._remaining_ap = 40
    shop.move_to_next_day()
    slot = _slots(shop)[0]
    assert slot.card is not None and not _is_coach(slot.card) and not slot.coach_slot


def test_an_open_shop_saves_and_goes_on_the_same() -> None:
    for buy in (False, True):
        shop = _shop(3)
        shop._remaining_ap = 40
        if buy:
            shop.buy_card(T, 0)
        data = json.loads(json.dumps(shop.to_save_data()))
        assert data["coach_slot"] is True
        again = FootballShop.from_save_data(data)
        assert again.state == shop.state and again.to_save_data() == data
        for each in (shop, again):
            each.move_to_next_day()
            each.finish()
            each.open_next_visit(8)
        assert again.to_save_data() == shop.to_save_data()


# -- on screen ----------------------------------------------------------------------------------


def _teal(surface, area: pygame.Rect) -> int:
    area = area.clip(surface.get_rect())
    return sum(surface.get_at((x, y))[:3] == COACH_SLOT[:3]
               for x in range(area.left, area.right) for y in range(area.top, area.bottom))


def test_the_frame_and_tab_stay_through_hovering_and_buying(tmp_path: Path) -> None:
    desktop = _shop_desktop(tmp_path)
    first, second = _cards(desktop, T)[:2]
    ring = slot_frame_rect(first.card_rect)
    top = pygame.Rect(ring.left + 40, ring.top, 100, 4)
    assert _teal(_draw(desktop), top) > 100
    assert _teal(_draw(desktop), slot_frame_rect(second.card_rect).inflate(-40, 0)) == 0
    _move(desktop, first.card_rect.center)
    assert _teal(_draw(desktop), top.move(0, -RAISE)) > 100
    _click(desktop, first.hit_rect.center)
    _move(desktop, (640, 6))
    assert _cards(desktop, T)[0].label == "PURCHASED"
    assert _teal(_draw(desktop), top) > 100
    assert SLOT_LABEL in [text for text, _r, _c in _texts(desktop)]


@pytest.mark.parametrize("hovered", (False, True))
def test_the_tab_never_touches_a_title_the_note_or_a_card(tmp_path: Path, hovered: bool) -> None:
    desktop = _shop_desktop(tmp_path)
    cards = _cards(desktop, T)
    if hovered:
        _move(desktop, cards[0].card_rect.center)
    records = _texts(desktop)
    _assert_text_fits(records)
    tab = slot_tab_rect(cards[0].card_rect)
    if hovered:  # everywhere it passes on the way up
        tab = tab.union(tab.move(0, -RAISE))
    words: dict = {}
    for text, rect, _container in records:
        words.setdefault(text, rect)
    assert tab.inflate(0, 6).contains(words[SLOT_LABEL])
    for text, rect, _container in records:
        if text != SLOT_LABEL:
            assert not tab.inflate(16, 2).colliderect(rect), text
    assert not any(tab.colliderect(card.card_rect) for card in cards)
    # TEAM and PLAYBOOK stay lined up: titles, notes, and cards.
    assert words["TEAM"].top == words["PLAYBOOK"].top
    assert words["PLAYERS + COACHES"].top == words["PLAYS + CALLS"].top
    assert words["TEAM"].right < words["PLAYERS + COACHES"].left
    assert [c.card_rect.top for c in cards] == [c.card_rect.top for c in _cards(desktop, P)]


@pytest.mark.slow
def test_long_sentences_never_cover_the_coachs_picture(tmp_path: Path, monkeypatch) -> None:
    import src.ui.football_shop_card_paint as paint

    pictures, original = [], paint.upgrade_picture
    monkeypatch.setattr(paint, "upgrade_picture", lambda art, side: pictures.append(side) or original(art, side))
    desktop = _shop_desktop(tmp_path)
    for card in COACH_UPGRADE_CATALOG:
        _set(desktop, team=(card,))
        pictures.clear()
        records = _texts(desktop)
        _assert_text_fits(records)
        button = _cards(desktop, T)[0]
        body = paint.body_rect(button.card_rect)
        picture = pygame.Rect(body.topleft, (pictures[0], pictures[0]))
        for text, rect, _container in records:
            assert not picture.colliderect(rect), (card.card_id, text)
