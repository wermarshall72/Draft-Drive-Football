"""Idle frames are skipped, cached text follows its inputs, and nothing goes stale
(plan step 17 part B: frame_clock.py, font_cache.py)."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.engine.football_shop_models import FootballShopSection
from src.ui import font_cache, frame_clock
from src.ui.application import DesktopApplication
from src.ui.football_coin_toss import SPIN_MS
from src.ui.football_inspect import HOVER_DELAY_MS
from src.ui.football_pause_menu import QUIT_CONFIRM_MS
from src.ui.football_shop_sign import BALL_AREA, FLIGHT_MS
from src.ui.football_shop_view import PANELS
from src.ui.football_ui_kit import plain_font
from src.ui.layout import LOGICAL_SIZE
from src.ui.style import RIPPLE_FIRST_MS, TITLE_FLIP_MS

from test_football_desktop import _activate, _draft_to_shop, _new_desktop, _start_match, _start_run


TICK_MS = 20
FLIP_TICKS = TITLE_FLIP_MS // TICK_MS
TITLE_AREA = pygame.Rect(0, 0, LOGICAL_SIZE[0], 110)  # where every screen's title is
FLIGHT_TICKS = FLIGHT_MS // TICK_MS + 3
RIPPLE_TICK = RIPPLE_FIRST_MS // TICK_MS  # from when the cards come to rest


class _Loop:
    """What one run of the real loop showed: ``frames`` maps each drawn tick to its
    presented canvas, ``fresh`` is a full redraw of the final state."""

    def __init__(self) -> None:
        self.frames: dict[int, bytes] = {}
        self.areas: dict[int, pygame.Rect] = {}  # the frames that redrew only a movement
        self.fresh = b""

    @property
    def last(self) -> bytes:
        return self.frames[max(self.frames)]

    def drew_every_tick(self, first: int, last: int) -> bool:
        return all(tick in self.frames for tick in range(first, last + 1))

    def drew_none(self, first: int, last: int) -> bool:
        return not any(first <= tick <= last for tick in self.frames)

    def only_moved(self, first: int, last: int, *areas: pygame.Rect) -> bool:
        """Something moved between those ticks, and nothing outside ``areas`` was redrawn."""
        ticks = [tick for tick in self.frames if first <= tick <= last]
        return bool(ticks) and all(
            tick in self.areas and any(area.contains(self.areas[tick]) for area in areas) for tick in ticks)


def _run(desktop: DesktopApplication, script: dict, ticks: int, monkeypatch) -> _Loop:
    """Run ``DesktopApplication.run`` for ``ticks`` loop passes of ``TICK_MS`` each.

    ``script`` maps a pass to its events (or a callable returning them). Only
    pygame's own clock is replaced, so the app's clocks stay wired as shipped."""
    loop = _Loop()
    now, count = [pygame.time.get_ticks()], [0]

    class Clock:
        def tick(self, _fps: int) -> int:
            return TICK_MS

    def present(canvas, window, *, area=None):
        loop.frames[count[0]] = pygame.image.tobytes(canvas, "RGB")
        if area is not None:
            loop.areas[count[0]] = pygame.Rect(area)

    def source():
        count[0] += 1
        if count[0] > ticks:
            fresh = pygame.Surface(LOGICAL_SIZE)
            for _ in range(2):  # twice: the first draw may settle focus
                desktop.router.draw(fresh)
            loop.fresh = pygame.image.tobytes(fresh, "RGB")
            return [pygame.event.Event(pygame.QUIT)]
        now[0] += TICK_MS
        events = script.get(count[0], [])
        return events() if callable(events) else events

    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now[0])
    monkeypatch.setattr(pygame.time, "Clock", Clock)
    monkeypatch.setattr(DesktopApplication, "_present", staticmethod(present))
    desktop.run(event_source=source)
    pygame.init()  # run() quits pygame on the way out
    return loop


def _click(desktop: DesktopApplication, label: str):
    """A script entry: click the button that has ``label`` by then."""
    def events() -> list[pygame.event.Event]:
        button = next(b for b in desktop.router.current.buttons if b.label == label)
        pos = button.hit_rect.center
        return [_motion(pos)] + [
            pygame.event.Event(kind, {"pos": pos, "button": 1})
            for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)
        ]
    return events


def _key(key: int) -> list[pygame.event.Event]:
    return [pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": 0, "unicode": ""})]


def _motion(pos) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEMOTION, {"pos": pos, "rel": (0, 0), "buttons": (0, 0, 0)})


def test_an_idle_screen_stops_drawing_and_input_draws_again(tmp_path: Path, monkeypatch) -> None:
    pygame.init()
    desktop = _new_desktop(tmp_path)
    desktop.navigate("how_to_play")  # the main menu's crowd moves (test_menu_scene.py)
    loop = _run(desktop, {60: [_motion((5, 5))]}, 90, monkeypatch)
    # The first frame, its settle frame, and the title's flip, then nothing until the
    # mouse moves: again a frame and its settle frame, then quiet.
    assert [tick for tick in loop.frames if tick not in loop.areas] == [1, 2, 60, 61]
    assert max(loop.areas) <= 2 + FLIP_TICKS and loop.only_moved(3, 59, TITLE_AREA)
    assert loop.last == loop.fresh


@pytest.mark.slow
def test_the_last_presented_frame_always_matches_a_fresh_draw(tmp_path: Path, monkeypatch) -> None:
    pygame.init()
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    desktop.router.draw(pygame.Surface(LOGICAL_SIZE))
    offer = next(b for b in desktop.run_screen.buttons if b.variant == "shop-card")
    # Idle in the shop, buy an offer (a state change under the idle screen; the click also
    # ends the opening), idle again.
    loop = _run(desktop, {8: _click(desktop, offer.label)}, 260, monkeypatch)
    assert "PURCHASED" in [b.label for b in desktop.run_screen.buttons]
    assert loop.last == loop.fresh
    cards = PANELS[FootballShopSection.TEAM].union(PANELS[FootballShopSection.PLAYBOOK])
    assert loop.only_moved(10, 8 + FLIGHT_TICKS, BALL_AREA, cards)  # the ball (and the raised card)
    assert loop.drew_none(9 + FLIGHT_TICKS, 7 + RIPPLE_TICK)  # a long sleep
    assert loop.only_moved(8 + RIPPLE_TICK, 230, cards)  # the ripple
    assert loop.drew_none(231, 260)


@pytest.mark.slow
@pytest.mark.parametrize("clicks", [("OFFENSE DRAW",), ("PAUSE", "PLAY LOG")])
def test_a_match_popup_opened_by_mouse_shows_its_focus_ring(
    tmp_path: Path, monkeypatch, clicks,
) -> None:
    pygame.init()
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    script = {100 + 20 * step: _click(desktop, label) for step, label in enumerate(clicks)}
    loop = _run(desktop, script, 160, monkeypatch)
    assert desktop.run_screen.match_screen.popup.open
    assert [b.label for b in desktop.run_screen.buttons if b.focused] == ["CLOSE [ESC]"]
    opened = max(script)
    if clicks == ("OFFENSE DRAW",):
        assert loop.frames[opened] == loop.last  # a pile opens on CLOSE, with its ring
    else:
        assert loop.frames[opened] != loop.frames[opened + 1]  # the settle frame adds the ring
    assert loop.last == loop.fresh
    assert loop.drew_none(opened + 2, 160)


@pytest.mark.slow
@pytest.mark.parametrize("where", ["shop", "match"])
def test_confirm_quit_counts_down_expires_and_goes_idle(
    tmp_path: Path, monkeypatch, where,
) -> None:
    pygame.init()
    desktop = _new_desktop(tmp_path)
    if where == "match":
        _start_match(desktop)
    else:
        _start_run(desktop)
        _draft_to_shop(desktop)
    expires = 120 + QUIT_CONFIRM_MS // TICK_MS
    armed: list[bool] = []

    def check() -> list:
        armed.append("CONFIRM QUIT" in [b.label for b in desktop.router.current.buttons])
        return []

    loop = _run(desktop, {
        100: _click(desktop, "PAUSE"), 120: _click(desktop, "QUIT RUN"), expires - 1: check,
    }, expires + 60, monkeypatch)
    assert loop.drew_none(103, 119)  # an idle pause menu draws nothing
    assert loop.drew_every_tick(120, expires)
    assert loop.frames[121] != loop.frames[expires - 1]  # the bar moves
    assert armed == [True]
    labels = [b.label for b in desktop.router.current.buttons]
    assert "QUIT RUN" in labels and "CONFIRM QUIT" not in labels
    assert loop.last == loop.fresh
    assert loop.drew_none(expires + 3, expires + 60)


@pytest.mark.slow
def test_the_champion_celebration_keeps_drawing(tmp_path: Path, monkeypatch) -> None:
    from test_champion_screen import _champion_desktop

    pygame.init()
    desktop = _champion_desktop(tmp_path, monkeypatch)
    loop = _run(desktop, {10: _click(desktop, "CONTINUE")}, 60, monkeypatch)
    assert desktop.run_screen.celebration_open
    assert loop.drew_every_tick(10, 60)
    assert len({loop.frames[tick] for tick in range(11, 61)}) == 50  # the confetti falls


@pytest.mark.slow
def test_a_coin_spin_that_ends_under_a_popup_gets_its_final_frame(
    tmp_path: Path, monkeypatch,
) -> None:
    pygame.init()
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    _activate(desktop, "START MATCH")
    lands = 100 + SPIN_MS // TICK_MS
    loop = _run(desktop, {
        100: _click(desktop, "HEADS"), 110: _key(pygame.K_ESCAPE),
    }, lands + 40, monkeypatch)
    screen = desktop.run_screen.match_screen
    assert screen.popup.open
    assert screen.toss_spin is None  # it landed under the pause menu
    assert loop.drew_every_tick(110, lands)
    assert loop.last == loop.fresh
    assert loop.drew_none(lands + 3, lands + 40)


def test_hover_delay_asks_for_one_frame_when_the_panel_opens(tmp_path: Path, monkeypatch) -> None:
    # Only the delay: movement (the card easing up) asks for nothing in a hidden window.
    monkeypatch.setattr(frame_clock, "visible", lambda: False)
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    canvas = pygame.Surface(LOGICAL_SIZE)
    desktop.router.draw(canvas)
    offer = next(b for b in desktop.run_screen.buttons if b.variant == "shop-card")
    desktop.router.handle_event(_motion(offer.hit_rect.center))
    frame_clock.begin_frame()
    desktop.router.draw(canvas)
    now = frame_clock.now()  # read after the draw: the delay started during it
    assert not frame_clock.due(now)
    assert frame_clock.due(now + HOVER_DELAY_MS)


def test_animations_keep_frames_coming_and_a_settled_match_does_not(tmp_path: Path, monkeypatch) -> None:
    from test_football_desktop import _skip_match_playback

    monkeypatch.setattr(frame_clock, "visible", lambda: True)  # no window here

    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    _activate(desktop, "START MATCH")
    canvas = pygame.Surface(LOGICAL_SIZE)
    screen = desktop.run_screen.match_screen
    start = [1_000_000]
    screen.clock = lambda: start[0]
    desktop.router.draw(canvas)
    heads = next(b for b in screen.toss_buttons if b.label == "HEADS")
    heads.action()
    frame_clock.begin_frame()
    desktop.router.draw(canvas)
    assert frame_clock.due(0)  # the coin is spinning
    screen.skip_toss_spin()
    for button in list(screen.toss_buttons):
        if button.label in ("RECEIVE", "CONTINUE"):
            button.action()
    _skip_match_playback(desktop)
    start[0] += 60_000
    frame_clock.begin_frame()
    desktop.router.draw(canvas)
    # Nothing moves under COIN TOSS (test_movement.py checks the hand's ripple after it).
    assert not frame_clock.due(start[0] + 60_000)


def test_cached_text_follows_text_color_and_style() -> None:
    pygame.font.init()
    font = plain_font(18)
    first = font.render("WEEK 01", True, (255, 255, 255))
    assert font.render("WEEK 01", True, (255, 255, 255)) is first  # cached
    red = font.render("WEEK 01", True, (255, 0, 0))
    assert pygame.image.tobytes(red, "RGB") != pygame.image.tobytes(first, "RGB")
    assert font.render("WEEK 02", True, (255, 255, 255)) is not first
    raw = pygame.font.Font(None, 20)
    wrapped = font_cache.CachedFont(raw)
    plain = wrapped.render("Owls", True, "white")
    width = wrapped.size("Owls")[0]
    raw.set_bold(True)
    try:
        assert wrapped.render("Owls", True, "white") is not plain
        assert wrapped.size("Owls")[0] == raw.size("Owls")[0] != width
    finally:
        raw.set_bold(False)


@pytest.mark.slow
def test_coach_pick_and_draft_go_idle_with_a_raised_card(tmp_path: Path, monkeypatch) -> None:
    """A selected (raised) pair or candidate card is still: no frames once settled."""
    pygame.init()
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    desktop.router.draw(pygame.Surface(LOGICAL_SIZE))
    card = desktop.run_screen.coach_inspection.card_rects[2]
    hover_ms = HOVER_DELAY_MS // TICK_MS + 4  # the keyboard-focus panel's delay
    loop = _run(desktop, {5: [_motion((card.centerx, card.top + 20))]}, 40 + hover_ms, monkeypatch)
    assert desktop.run_screen.coach_inspection.active_index(desktop.run_screen.focus_index) == 2
    assert loop.last == loop.fresh
    assert loop.drew_none(max(10 + hover_ms, 3 + FLIP_TICKS), 40 + hover_ms)
    _activate(desktop, "CHOOSE STAFF 01")
    desktop.router.draw(pygame.Surface(LOGICAL_SIZE))
    card = desktop.run_screen.player_inspection.card_rects[1]
    loop = _run(desktop, {5: [_motion((card.centerx, card.top + 120))]}, 40, monkeypatch)
    inspection = desktop.run_screen.player_inspection
    assert inspection.active_index(desktop.run_screen.focus_index) == 1 and 5 in loop.frames
    assert loop.last == loop.fresh
    assert loop.drew_none(3 + FLIP_TICKS, 40)  # the title has flipped in, the card is up


@pytest.mark.parametrize("route", ["settings", "how_to_play"])
def test_settings_and_how_to_play_go_idle(tmp_path: Path, monkeypatch, route: str) -> None:
    pygame.init()
    desktop = _new_desktop(tmp_path)
    desktop.navigate(route)
    # Settings opens on the name field, whose caret blinks: Tab moves off it first.
    loop = _run(desktop, {3: _key(pygame.K_TAB)} if route == "settings" else {}, 40, monkeypatch)
    assert loop.last == loop.fresh
    assert loop.only_moved(5, 2 + FLIP_TICKS, TITLE_AREA)  # the title flips in once
    assert loop.drew_none(3 + FLIP_TICKS, 40)


def test_the_settings_name_caret_only_wakes_to_blink(tmp_path: Path, monkeypatch) -> None:
    pygame.init()
    desktop = _new_desktop(tmp_path)
    desktop.navigate("settings")
    loop = _run(desktop, {}, 106, monkeypatch)  # 2120 ms: four or five 530 ms blinks
    assert loop.areas and max(loop.areas) <= 2 + FLIP_TICKS  # the title's flip comes first
    ticks = [tick for tick in sorted(loop.frames) if tick not in loop.areas]
    assert len(ticks) <= 2 + 2 * 5, ticks  # a frame and its settle per blink
    # Between blinks it draws nothing: after the opening frame, wakes come in pairs at
    # least ~530 ms apart.
    wakes = [tick for tick in ticks if tick - 1 not in ticks][1:]
    assert all(later - earlier >= 530 // TICK_MS - 1 for earlier, later in zip(wakes, wakes[1:])), ticks


@pytest.mark.slow
def test_the_result_and_bracket_go_idle_after_the_count_up(tmp_path: Path, monkeypatch) -> None:
    from src.engine.football_enums import FootballTeamSide
    from test_football_desktop import _force_result, _play_first_match_card, _win_to_the_playoffs

    pygame.init()
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    _force_result(monkeypatch, FootballTeamSide.TEAM_A)
    _play_first_match_card(desktop)
    desktop.router.draw(pygame.Surface(LOGICAL_SIZE))
    assert "OPEN NEXT WEEK SHOP" in [b.label for b in desktop.router.current.buttons]
    loop = _run(desktop, {}, 90, monkeypatch)  # the scores count up for 700 ms
    assert loop.last == loop.fresh
    assert loop.drew_none(45, 90)

    desktop = _new_desktop(tmp_path / "playoffs")
    _win_to_the_playoffs(desktop, monkeypatch)
    _activate(desktop, "VIEW PLAYOFF BRACKET")
    loop = _run(desktop, {}, 40, monkeypatch)
    assert "OPEN QUARTERFINAL SHOP" in [b.label for b in desktop.router.current.buttons]
    assert loop.last == loop.fresh
    assert loop.only_moved(3, 2 + FLIP_TICKS, TITLE_AREA)
    assert loop.drew_none(3 + FLIP_TICKS, 40)
