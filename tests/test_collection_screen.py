"""The Collection screen: opening and closing it, its input, its text, and that it
changes nothing (plan step 22N)."""

from __future__ import annotations

import os
import random
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.engine.football_effect_lines import EffectLine
from src.ui.collection_items import COACHES, PLAYERS, PLAYS, TABS, UPGRADES, Owned, tab_items
from src.ui.collection_view import (
    DETAILS,
    GRID,
    ITEM_VARIANT,
    PAGE_VARIANT,
    TAB_VARIANT,
    CollectionView,
    tab_pages,
    tile_rects,
)
from src.ui.football_ui_kit import text_audit
from src.ui.layout import LOGICAL_SIZE
from src.ui.main_menu import HELP_BAR, MenuSaveNotice
from src.ui.theme import Theme

from test_football_desktop import (
    _activate,
    _assert_text_fits,
    _draft_to_shop,
    _new_desktop,
    _start_match,
    _start_run,
)
from test_idle_frames import FLIP_TICKS, TITLE_AREA, _run
from test_idle_frames import _key as _key_events

pytestmark = pytest.mark.usefixtures("tips_seen")

LONGEST_OWNED = Owned("YOU HAVE: QB x2, RB x2, WR x2, OL x2, DL x2, LB x2, CB x2, S x2", "16")
from tests.effect_words import tells


def _draw(desktop) -> bytes:
    surface = pygame.Surface(LOGICAL_SIZE)
    desktop.router.draw(surface)
    return pygame.image.tobytes(surface, "RGB")


def _key(desktop, key) -> None:
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": key}))
    _draw(desktop)


def _click(desktop, label: str) -> None:
    _draw(desktop)
    button = next(button for button in desktop.router.current.buttons if button.label == label)
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        desktop.router.handle_event(pygame.event.Event(kind, pos=button.rect.center, button=1))
    _draw(desktop)


def _focused(desktop) -> str:
    _draw(desktop)
    return next(button.label for button in desktop.router.current.buttons if button.focused)


PAGES = [(tab, page) for tab in TABS for page in tab_pages(tab)]


def _view(tab: str = PLAYS, page: str | None = None) -> CollectionView:
    view = CollectionView(lambda: None)
    view._show_tab(tab)
    if page is not None:
        view._show_page(page)
    return view


def _press(view: CollectionView, *keys: int, mod: int = 0) -> None:
    for key in keys:
        view.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=mod))


def _center(view: CollectionView, variant: str, key: str) -> tuple[int, int]:
    return next(button.rect.center for button in view.buttons if button.spot == (variant, key))


def _click_view(view: CollectionView, variant: str, key: str) -> None:
    pos = _center(view, variant, key)
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        view.handle_event(pygame.event.Event(kind, pos=pos, button=1))


# -- where it opens -----------------------------------------------------------------------


@pytest.mark.parametrize("keyboard", [False, True])
def test_the_home_screen_opens_it_with_no_saved_run(tmp_path: Path, keyboard: bool) -> None:
    desktop = _new_desktop(tmp_path)
    if keyboard:
        while _focused(desktop) != "COLLECTION":
            _key(desktop, pygame.K_DOWN)
        _key(desktop, pygame.K_RETURN)
        assert desktop.router.current_id == "collection"
        _key(desktop, pygame.K_ESCAPE)
    else:
        _click(desktop, "COLLECTION")
        assert desktop.router.current_id == "collection"
        _click(desktop, "BACK [ESC]")
    assert desktop.router.current_id == "main_menu"
    assert desktop.football_controller is None


@pytest.mark.parametrize("keyboard", [False, True])
@pytest.mark.slow
@pytest.mark.parametrize("place", ["shop", "match"])
def test_the_pause_menu_opens_it_and_nothing_changes(tmp_path: Path, place: str, keyboard: bool) -> None:
    desktop = _new_desktop(tmp_path)
    if place == "match":
        _start_match(desktop)
    else:
        _start_run(desktop)
        _draft_to_shop(desktop)
    screen, controller = desktop.run_screen, desktop.football_controller
    _draw(desktop)
    _key(desktop, pygame.K_ESCAPE)
    paused = _draw(desktop)
    state, saved, stream = controller.state, controller.to_save_data(), random.getstate()
    files = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}

    if keyboard:
        while _focused(desktop) != "COLLECTION":
            _key(desktop, pygame.K_DOWN)
        _key(desktop, pygame.K_RETURN)
    else:
        _click(desktop, "COLLECTION")
    view = screen.pause.collection
    assert screen.pause.collection_open and screen.pause_open
    for tab in TABS:  # look around
        _click_view(view, TAB_VARIANT, tab)
        _key(desktop, pygame.K_DOWN)
        _key(desktop, pygame.K_RIGHT)
    if keyboard:
        _key(desktop, pygame.K_ESCAPE)
    else:
        _click(desktop, "BACK [ESC]")

    assert screen.pause_open and not screen.pause.collection_open
    assert _focused(desktop) == "COLLECTION"
    while _focused(desktop) != "KEEP PLAYING":
        _key(desktop, pygame.K_UP)
    assert _draw(desktop) == paused
    assert controller.state == state and controller.to_save_data() == saved
    assert random.getstate() == stream
    assert files == {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    _key(desktop, pygame.K_ESCAPE)
    assert not screen.pause_open


def test_leaving_the_pause_menu_drops_it_and_it_reopens_afresh(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    pause = desktop.run_screen.pause
    _key(desktop, pygame.K_ESCAPE)
    _click(desktop, "COLLECTION")
    pause.collection._show_tab(COACHES)
    _key(desktop, pygame.K_ESCAPE)
    _click(desktop, "COLLECTION")
    assert pause.collection.tab == PLAYS and pause.collection.chosen == tab_items(PLAYS)[0].key
    pause.hide()
    assert not pause.collection_open


def test_marks_show_in_a_run_and_never_from_the_home_screen(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    _key(desktop, pygame.K_ESCAPE)
    _click(desktop, "COLLECTION")
    with text_audit() as records:
        _draw(desktop)
    assert any(text.startswith("IN YOUR PLAYBOOK:") for text, _rect, _box in records)
    _key(desktop, pygame.K_ESCAPE)
    _activate(desktop, "RETURN TO MENU")
    _click(desktop, "COLLECTION")
    with text_audit() as records:
        _draw(desktop)
    assert desktop.router.current_id == "collection" and desktop.football_controller is not None
    assert not any("YOUR PLAYBOOK" in text for text, _rect, _box in records)


# -- input ---------------------------------------------------------------------------------


def test_pointing_shows_an_item_and_clicking_keeps_it() -> None:
    view = _view()
    first, second, third = (item.key for item in tab_items(PLAYS)[:3])
    assert view.shown.key == first
    view.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=_center(view, ITEM_VARIANT, second)))
    assert view.shown.key == second and view.chosen == first
    view.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(2, 2)))
    assert view.shown.key == first
    _click_view(view, ITEM_VARIANT, third)
    view.handle_event(pygame.event.Event(pygame.WINDOWLEAVE))
    assert view.shown.key == view.chosen == third


def test_each_tab_starts_on_its_first_item() -> None:
    view = _view()
    for tab in TABS:
        _click_view(view, TAB_VARIANT, tab)
        assert view.tab == tab and view.shown is view.tiles[0][0]
    _click_view(view, TAB_VARIANT, PLAYERS)
    assert len(view.tiles) == 20  # every perk at once


def test_the_keyboard_reaches_every_control_of_every_tab() -> None:
    for tab, page in PAGES:
        view = _view(tab, page)
        everything = {button.spot for button in view.buttons}
        seen = set()
        for _ in view.buttons:
            _press(view, pygame.K_TAB)
            seen.add(view.focus)
        assert seen == everything
        # The arrows alone reach everything too.
        reached, waiting = {view.focus}, [view.focus]
        while waiting:
            spot = waiting.pop()
            for key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
                view.focus = spot
                _press(view, key)
                if view.focus not in reached:
                    reached.add(view.focus)
                    waiting.append(view.focus)
        assert reached == everything, tab


def test_a_tabs_pages_hold_all_its_items_and_turn_by_key_and_click() -> None:
    for tab in TABS:
        shown = [item for page in tab_pages(tab) for item, _rect, _index in tile_rects(tab, page)]
        assert sorted(item.key for item in shown) == sorted(item.key for item in tab_items(tab))
    view = _view(COACHES)
    heads, shop = tab_pages(COACHES)
    _press(view, pygame.K_PAGEDOWN)
    assert view.page == shop and view.focus == (ITEM_VARIANT, view.chosen) and view.chosen == view.tiles[0][0].key
    _press(view, pygame.K_PAGEDOWN)
    assert view.page == shop  # the last one
    _press(view, pygame.K_PAGEUP)
    assert view.page == heads
    _click_view(view, PAGE_VARIANT, shop)
    assert view.page == shop
    _press(view, pygame.K_RETURN)
    assert view.page == shop


def test_keyboard_moves_choose_items_and_enter_switches_tabs() -> None:
    closed = []
    view = CollectionView(lambda: closed.append(True))
    _press(view, pygame.K_RIGHT)
    assert view.chosen == tab_items(PLAYS)[1].key
    _press(view, pygame.K_UP)
    assert view.focus == (PAGE_VARIANT, tab_pages(PLAYS)[0])
    _press(view, pygame.K_UP)
    assert view.focus == (TAB_VARIANT, PLAYS) and view.chosen == tab_items(PLAYS)[1].key
    _press(view, pygame.K_RIGHT, pygame.K_RETURN)
    assert view.tab == TABS[1] and view.focus == (TAB_VARIANT, TABS[1])
    _press(view, pygame.K_DOWN)
    assert view.focus[0] == ITEM_VARIANT and view.chosen == view.focus[1]
    _press(view, pygame.K_ESCAPE)
    assert closed == [True]


# -- layout and text -------------------------------------------------------------------------


def test_tiles_stay_in_their_panel_and_never_overlap() -> None:
    for tab, page in PAGES:
        rects = [rect for _item, rect, _index in tile_rects(tab, page)]
        rects += [button.rect for button in _view(tab, page).buttons if button.variant == PAGE_VARIANT]
        assert all(GRID.contains(rect) for rect in rects)
        assert not any(a.colliderect(b) for i, a in enumerate(rects) for b in rects[:i])


@pytest.mark.slow
@pytest.mark.parametrize(("tab", "page"), PAGES)
def test_no_items_text_is_cut_off_or_overlaps(tab: str, page: str) -> None:
    surface = pygame.Surface(LOGICAL_SIZE)
    theme = Theme.from_profile(None)
    view = _view(tab, page)
    checked = 0
    for item, _rect, _index in view.tiles:
        view._choose(item.key)
        with text_audit() as records:
            view.draw(surface, theme, {item.key: LONGEST_OWNED})
        _assert_text_fits(records)
        assert not any("…" in text or "..." in text for text, _rect, _box in records), item.key
        panel = [(text, rect) for text, rect, _box in records
                 if rect.left >= DETAILS.left and rect.top >= DETAILS.top and text.strip()]
        shown = " ".join(text for text, _rect in panel)
        assert tells(shown, item.line) and tells(shown, EffectLine(None, LONGEST_OWNED.line)), item.key
        for index, (text, rect) in enumerate(panel):
            assert DETAILS.contains(rect), (item.key, text)
            for other, box in panel[:index]:
                assert not rect.inflate(-2, -6).colliderect(box.inflate(-2, -6)), (item.key, text, other)
        checked += 1
    assert checked == len(tile_rects(tab, page)) > 0


def test_the_home_buttons_fit_in_every_combination(tmp_path: Path) -> None:
    summary = ("WEEK 10 · SHOP DAY 3 · 7-2 · STANDARD", "Week 10, 7-2")
    notice = MenuSaveNotice("SAVE COULD NOT BE LOADED", "The saved run is damaged. Its file is kept.",
                            abandonable=True)
    desktop = _new_desktop(tmp_path)
    menu = desktop.menu_screen
    whole = menu.menu_state
    for state, error in ((whole, None), (None, None), (None, "The profile file is damaged.")):
        for saved in (None, summary):
            for message in (None, notice, replace(notice, abandonable=False)):
                if saved and message is notice:
                    continue  # a run that can be continued is never one to abandon
                menu.menu_state, menu.profile_error = state, error
                menu.run_summary, menu.save_notice = (lambda: saved), (lambda: message)
                menu.on_enter()
                with text_audit() as records:
                    _draw(desktop)
                _assert_text_fits(records)
                rects = [button.rect for button in menu.buttons]
                assert "COLLECTION" in [button.label for button in menu.buttons]
                assert max(rect.bottom for rect in rects) <= HELP_BAR.top
                assert not any(a.colliderect(b) for i, a in enumerate(rects) for b in rects[:i])
                column = [button.rect for button in menu.buttons
                          if button.label not in ("EASY", "STANDARD", "HARD", "ABANDON SAVE")]
                assert len({(rect.left, rect.width) for rect in column}) == 1
                labels = [button.label for button in menu.buttons]
                assert labels.index("COLLECTION") == labels.index("HOW TO PLAY") + 1


def test_it_uses_the_new_team_color(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    desktop.navigate("collection")
    desktop.collection_screen.view._show_tab(UPGRADES)
    before = _draw(desktop)
    desktop.save_profile("Test Owls", "crimson", "gold")
    desktop.navigate("collection")
    desktop.collection_screen.view._show_tab(UPGRADES)
    assert _draw(desktop) != before


@pytest.mark.slow
def test_every_players_name_sits_at_the_same_height() -> None:
    surface, theme, view = pygame.Surface(LOGICAL_SIZE), Theme.from_profile(None), _view(PLAYERS)
    tops = set()
    for item, _rect, _index in view.tiles:
        view._choose(item.key)
        for owned in ({}, {item.key: Owned("ON YOUR TEAM NOW, AS A TRANSFER")}):
            with text_audit() as records:
                view.draw(surface, theme, owned)
            tops.add(next(rect.top for text, rect, _box in records
                          if text == item.name.upper() and rect.left >= DETAILS.left))
    assert len(tops) == 1


# -- idle frames -------------------------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize("in_run", [False, True])
def test_an_idle_collection_stops_drawing(tmp_path: Path, monkeypatch, in_run: bool) -> None:
    desktop = _new_desktop(tmp_path)
    if in_run:
        _start_run(desktop)
        _draft_to_shop(desktop)
        _key(desktop, pygame.K_ESCAPE)
        desktop.run_screen.pause.open_collection()
    else:
        desktop.navigate("collection")
    loop = _run(desktop, {40: _key_events(pygame.K_RIGHT)}, 70, monkeypatch)
    assert loop.last == loop.fresh
    assert loop.only_moved(5, 2 + FLIP_TICKS, TITLE_AREA)  # the title flips in once
    assert loop.drew_none(3 + FLIP_TICKS, 39)
    assert 40 in loop.frames and loop.drew_none(43, 70)
