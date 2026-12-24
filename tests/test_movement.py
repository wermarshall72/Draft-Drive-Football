"""Movement (plan step 22L): the SHOP sign's ball, the cards' ripple and lift, the shop's
opening, and the titles that flip in. Exact moments on a fake clock
(motion.py, football_shop_sign.py, football_shop_opening.py)."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.engine.football_playoffs import FootballPlayoffRound
from src.engine.football_run_state import (
    FootballRunPhase,
    FootballSeasonGame,
    FootballSeasonOutcome,
)
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui import football_shop_sign, frame_clock, motion
from src.ui.football_match_popups import DEPTH
from src.ui.football_shop_card_paint import RAISE
from src.ui.football_shop_header import OPENING_AREA, RIVAL_RECT, SEASON_RECT, SUBLINE_RECT, draw_shop_header
from src.ui.football_shop_opening import OpeningStep, opening_step
from src.ui.football_shop_sign import BALL_AREA, FLIGHT_MS, SIGN_RECT, spiral_ball
from src.ui.football_ui_kit import text_audit
from src.ui.layout import LOGICAL_SIZE
from src.ui.motion import CardMotion, MotionClock, TitleFlip, TitleWaves
from src.ui.scaling import SharpScaler, sharp_scale
from src.ui.style import (
    BALL_EVERY_MS,
    BALL_FLIGHT_MS,
    CARD_LIFT_MS,
    MOTION_FRAME_MS,
    OPENING_BLINK_MS,
    OPENING_DOT_MS,
    OPENING_HELMET_MS,
    OPENING_MS,
    OPENING_NAME_MS,
    OPENING_SLIDE_MS,
    RIPPLE_CARD_MS,
    RIPPLE_EVERY_MS,
    RIPPLE_FIRST_MS,
    RIPPLE_HEIGHT,
    RIPPLE_HEIGHT_SMALL,
    SIGN_BULB_HOT,
    TITLE_FLIP_MS,
)

from test_football_desktop import _activate, _draft_to_shop, _new_desktop, _start_match, _start_run
from test_football_result_screen import _bracket
from tests.football_run_driver import settle_desktop_toss

pytestmark = pytest.mark.usefixtures("tips_seen")
START = 1_000_000
WIN, LOSS, BYE = FootballSeasonOutcome.WIN, FootballSeasonOutcome.LOSS, FootballSeasonOutcome.BYE


@pytest.fixture
def now(monkeypatch) -> list[int]:
    """The time every clock of the app reads, in a window that shows."""
    pygame.init()
    time = [START]
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: time[0])
    monkeypatch.setattr(frame_clock, "visible", lambda: True)
    return time


def _frame(desktop) -> pygame.Surface:
    """A whole frame, as after input."""
    canvas = pygame.Surface(LOGICAL_SIZE)
    frame_clock.begin_frame()
    desktop.router.draw(canvas)
    return canvas


def _wakes_in(now: list[int], limit: int = 20_000) -> int | None:
    """How long the last frame lets the loop sleep."""
    return next((ms for ms in range(limit) if frame_clock.due(now[0] + ms)), None)


def _same(first: pygame.Surface, second: pygame.Surface, area: pygame.Rect | None = None) -> bool:
    area = area or first.get_rect()
    return pygame.image.tobytes(first.subsurface(area), "RGB") == pygame.image.tobytes(
        second.subsurface(area), "RGB")


def _changed(first: pygame.Surface, second: pygame.Surface) -> pygame.Rect:
    """The box around every pixel that differs."""
    mask = pygame.mask.from_threshold(first, (0, 0, 0, 255), (1, 1, 1, 255), second)
    mask.invert()
    boxes = mask.get_bounding_rects()
    return boxes[0].unionall(boxes[1:]) if boxes else pygame.Rect(0, 0, 0, 0)


def _key(desktop, key: int) -> None:
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": 0, "unicode": ""}))


def _press(desktop, pos, button: int = 1) -> None:
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        desktop.router.handle_event(pygame.event.Event(kind, {"pos": pos, "button": button}))


def _hover(desktop, pos) -> None:
    desktop.router.handle_event(pygame.event.Event(
        pygame.MOUSEMOTION, {"pos": pos, "rel": (0, 0), "buttons": (0, 0, 0)}))


def _button(desktop, label: str):
    return next(b for b in desktop.router.current.buttons if b.label == label)


def _cost(button) -> int:
    return int(button.label.split()[0])


def _shop(tmp_path: Path):
    """A desktop that has just arrived at week 1's shop."""
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    return desktop


def _arrive(desktop, week: int) -> None:
    """Arrive at ``week``'s shop from the last result."""
    controller, screen = desktop.football_controller, desktop.run_screen
    controller._shop._game_number, controller._shop._finished = week - 1, True
    controller._game_number, controller._phase = week - 1, FootballRunPhase.READY_FOR_NEXT_GAME
    controller._season_history = [FootballSeasonGame(week - 1, WIN, 21, 14)]
    screen.state = controller.state
    screen._open_next_shop()


def _rest(desktop, now: list[int]) -> None:
    """The opening is over and the first ball gone: the shop is still."""
    desktop.run_screen._shop_view().opening.finish()
    _frame(desktop)
    now[0] += FLIGHT_MS + MOTION_FRAME_MS


# -- the clock ---------------------------------------------------------------------------

def test_the_motion_clock_stops_under_a_hold_and_waits_for_the_curtain() -> None:
    time = [100]
    clock = MotionClock(lambda: time[0])
    clock.hold("popup", True)
    time[0] = 500
    clock.hold("away", True)
    clock.hold("popup", False)
    assert clock() == 100 and clock.held
    clock.hold("away", False)
    assert clock() == 100 and not clock.held
    time[0] = 530
    assert clock() == 130
    clock.wait(260)
    time[0] += 200
    assert clock() == 130
    time[0] += 100
    assert clock() == 170


def test_nothing_asks_for_frames_while_the_window_is_hidden(tmp_path: Path, now, monkeypatch) -> None:
    desktop = _shop(tmp_path)
    monkeypatch.setattr(frame_clock, "visible", lambda: False)
    _frame(desktop)
    assert _wakes_in(now) is None


# -- the ball ----------------------------------------------------------------------------

def _sign(elapsed: int | None) -> pygame.Surface:
    canvas = pygame.Surface(LOGICAL_SIZE)
    canvas.fill("darkgreen")
    football_shop_sign.draw_sign(canvas, elapsed)
    return canvas


def test_the_ball_crosses_the_sign_and_leaves_it_as_it_was() -> None:
    pygame.init()
    still = _sign(None)
    lefts = []
    for elapsed in range(0, BALL_FLIGHT_MS, 50):
        canvas = _sign(elapsed)
        # The season box, drawn later, hides what is past the sign's right end.
        assert BALL_AREA.union(SEASON_RECT).contains(_changed(still, canvas)) or _same(still, canvas)
        lefts.append(football_shop_sign.ball_center(elapsed))
    xs, ys = zip(*lefts)
    assert list(xs) == sorted(xs) and xs[0] < -SIGN_RECT.left and xs[-1] > SIGN_RECT.width
    assert max(ys) - min(ys) > 20  # an arc
    assert _same(still, _sign(FLIGHT_MS))  # its glow is gone too


def test_bulbs_flash_white_as_the_ball_passes_and_fade_behind_it() -> None:
    pygame.init()
    lit = sorted({(x, y) for x, y, on in football_shop_sign._bulbs() if on})
    x, y = lit[len(lit) // 2]
    spot = SIGN_RECT.left + x, SIGN_RECT.top + y
    passes = next(ms for ms in range(BALL_FLIGHT_MS) if football_shop_sign.ball_center(ms)[0] >= x)
    before, after = _sign(passes - 200), _sign(passes + 220)
    assert before.get_at(spot) == _sign(None).get_at(spot)
    fading = after.get_at(spot)
    assert fading != before.get_at(spot) and fading != pygame.Color(SIGN_BULB_HOT)
    assert fading.b > before.get_at(spot).b


def test_the_balls_laces_turn_and_its_pictures_are_cached() -> None:
    pictures = [spiral_ball(step, 0) for step in range(football_shop_sign.SPIN_STEPS)]
    assert len({pygame.image.tobytes(picture, "RGBA") for picture in pictures}) > 6
    assert spiral_ball(3, 0) is pictures[3]
    assert all(picture.get_at((0, 0)).a == 0 for picture in pictures)  # not cut off


def test_the_ball_flies_when_the_shop_appears_then_every_eight_seconds(tmp_path: Path, now) -> None:
    desktop = _shop(tmp_path)
    view = desktop.run_screen._shop_view()
    view.opening.finish()
    start = now[0]
    _frame(desktop)
    assert _wakes_in(now) == MOTION_FRAME_MS  # about 30 frames a second
    now[0] = start + BALL_FLIGHT_MS // 2
    flying = _frame(desktop)
    now[0] = start + FLIGHT_MS + MOTION_FRAME_MS
    still = _frame(desktop)
    assert BALL_AREA.contains(_changed(still, flying)) and SIGN_RECT.colliderect(_changed(still, flying))
    # The week and day line and the season box are never covered.
    assert _same(still, flying, SUBLINE_RECT) and _same(still, flying, SEASON_RECT)
    asleep = _wakes_in(now)
    assert asleep > 1500  # until the first ripple
    # Asleep between flights: only the ripple asks for frames.
    view.card_motion.end = lambda: None
    _frame(desktop)
    assert start + BALL_EVERY_MS <= now[0] + _wakes_in(now) <= start + BALL_EVERY_MS + MOTION_FRAME_MS
    now[0] = start + BALL_EVERY_MS + BALL_FLIGHT_MS // 2
    assert _same(_frame(desktop), flying, BALL_AREA)


# -- the ripple and the lift ---------------------------------------------------------------

PLACES = [pygame.Rect(100 + 200 * index, 300, 180, 200) for index in range(4)]


def _rises(cards: CardMotion, active: int | None = None) -> list[int]:
    cards.row(PLACES, active)
    return [cards.rises[index] for index in range(len(PLACES))]


def test_a_wave_runs_across_the_cards_every_six_seconds() -> None:
    time = [0]
    cards = CardMotion(MotionClock(lambda: time[0]), RIPPLE_HEIGHT, RAISE)
    seen = []
    for time[0] in range(0, RIPPLE_FIRST_MS + 2 * RIPPLE_EVERY_MS, 10):
        seen.append(_rises(cards))
    assert not any(any(rises) for rises in seen[:RIPPLE_FIRST_MS // 10])
    wave = seen[RIPPLE_FIRST_MS // 10:][:RIPPLE_EVERY_MS // 10]
    assert wave == seen[(RIPPLE_FIRST_MS + RIPPLE_EVERY_MS) // 10:]  # a fixed pattern
    peaks = []
    for index in range(len(PLACES)):
        up = [step for step, rises in enumerate(wave) if rises[index]]
        assert max(rises[index] for rises in wave) == RIPPLE_HEIGHT  # no card stands out
        assert min(rises[index] for rises in wave) == 0
        assert (up[-1] - up[0]) * 10 <= RIPPLE_CARD_MS and up == list(range(up[0], up[-1] + 1))
        peaks.append((up[0] + up[-1]) / 2)
    assert peaks == sorted(peaks) and len(set(peaks)) == len(peaks)  # left to right


def test_the_selected_card_eases_up_and_down_and_skips_the_wave() -> None:
    time = [0]
    cards = CardMotion(MotionClock(lambda: time[0]), RIPPLE_HEIGHT, RAISE)
    assert _rises(cards, 0) == [RAISE, 0, 0, 0]  # already selected when the cards appear
    assert _rises(cards, 1) == [RAISE, 0, 0, 0]
    time[0] += CARD_LIFT_MS // 2
    assert _rises(cards, 1) == [round(RAISE / 2)] * 2 + [0, 0]
    time[0] += CARD_LIFT_MS // 2
    assert _rises(cards, 1) == [0, RAISE, 0, 0]
    raised = []
    for time[0] in range(RIPPLE_FIRST_MS, RIPPLE_FIRST_MS + 1200, 10):
        raised.append(_rises(cards, 1))
    assert {rises[1] for rises in raised} == {RAISE}
    assert max(rises[0] for rises in raised) == max(rises[2] for rises in raised) == RIPPLE_HEIGHT


def _step(desktop, canvas: pygame.Surface, now: list[int]) -> pygame.Rect | None:
    """One pass of the app's loop over ``canvas`` when nothing happened."""
    area = frame_clock.begin_motion(now[0])
    if area is not None:
        canvas.set_clip(area)
        desktop.router.draw(canvas)
        canvas.set_clip(None)
    elif frame_clock.due(now[0]):
        frame_clock.begin_frame()
        desktop.router.draw(canvas)
    return area


def _follow(desktop, now: list[int], steps: int, tick: int = MOTION_FRAME_MS) -> list[pygame.Rect]:
    """Run the loop's movement and check every frame against a whole redraw: nothing is
    cut off, left behind, or out of place."""
    canvas = _frame(desktop)
    areas = []
    for _ in range(steps):
        now[0] += tick
        area = _step(desktop, canvas, now)
        if area is not None:
            areas.append(area)
            fresh = pygame.Surface(LOGICAL_SIZE)
            desktop.router.draw(fresh)
            assert _same(canvas, fresh), (now[0], _changed(canvas, fresh))
    return areas


@pytest.fixture
def no_title_waves(monkeypatch) -> None:
    """Gold titles wave on their own clock (tests/test_football_perk_ui.py)."""
    monkeypatch.setattr(TitleWaves, "lifts", lambda *_args: ())


@pytest.mark.usefixtures("no_title_waves")
@pytest.mark.slow
@pytest.mark.parametrize("where", ["coach", "draft", "shop", "match"])
def test_the_ripple_moves_only_pictures(tmp_path: Path, now, where: str) -> None:
    desktop = _new_desktop(tmp_path)
    if where == "match":
        _start_match(desktop)
        now[0] += 60_000
        _frame(desktop)
    else:
        _start_run(desktop)
        if where == "draft":
            _activate(desktop, "CHOOSE STAFF 01")
        elif where == "shop":
            _draft_to_shop(desktop)
            _rest(desktop, now)
    screen = desktop.run_screen
    cards = (screen._shop_view().card_motion if where == "shop"
             else screen.match_screen.hand.motion if where == "match" else screen.card_motion)
    _frame(desktop)
    now[0] += TITLE_FLIP_MS  # the title has landed
    _frame(desktop)
    cards.rest()
    still = _frame(desktop)
    boxes = [(b.rect.copy(), b.hit_rect.copy(), b.label) for b in screen.buttons]
    focus = screen.focus_index
    now[0] += RIPPLE_FIRST_MS - MOTION_FRAME_MS
    highest: dict = {}
    canvas = _frame(desktop)
    for _ in range(45):
        now[0] += MOTION_FRAME_MS
        area = _step(desktop, canvas, now)
        if area is None:
            continue
        for key, rise in cards.rises.items():
            highest[key] = max(highest.get(key, 0), rise)
        assert [(b.rect, b.hit_rect, b.label) for b in screen.buttons] == boxes
        fresh = pygame.Surface(LOGICAL_SIZE)
        desktop.router.draw(fresh)
        assert _same(canvas, fresh), (now[0], _changed(canvas, fresh))
    height = RIPPLE_HEIGHT if where == "shop" else RIPPLE_HEIGHT_SMALL
    assert cards.height == height and len(highest) >= 3
    raised = [rise for rise in highest.values() if rise > height]
    assert len(raised) <= 1 and all(rise == cards.raised for rise in raised)  # the focused card
    assert all(rise >= height - 1 for rise in highest.values())  # every other card alike
    assert screen.focus_index == focus
    if where != "shop":
        assert _same(_frame(desktop), still)  # they settle exactly where they were
    assert _wakes_in(now) > 1000  # then a long sleep


@pytest.mark.slow
def test_a_click_at_a_cards_edge_lands_mid_ripple(tmp_path: Path, now) -> None:
    desktop = _shop(tmp_path)
    _rest(desktop, now)
    view = desktop.run_screen._shop_view()
    view.opening.finish()
    _frame(desktop)
    offers = [b for b in desktop.run_screen.buttons if b.variant == "shop-card"]
    card = offers[1]
    key = card.section, card.slot_number
    for _ in range(RIPPLE_EVERY_MS // 10):  # until this card is at its highest
        now[0] += 10
        _frame(desktop)
        if view.card_motion.rises[key] == RIPPLE_HEIGHT:
            break
    assert view.card_motion.rises[key] == RIPPLE_HEIGHT
    edge = card.card_rect.centerx, card.hit_rect.bottom - 1
    _hover(desktop, edge)
    index = desktop.run_screen.hover_index
    _frame(desktop)
    assert desktop.run_screen.buttons[index].slot_number == card.slot_number
    for _ in range(20):  # it stays the hovered card while it lifts
        now[0] += 20
        _frame(desktop)
        assert desktop.run_screen.hover_index == index
    assert view.card_motion.rises[key] == RAISE
    before = desktop.football_controller.state.shop.remaining_ap
    _press(desktop, edge)
    assert desktop.football_controller.state.shop.remaining_ap == before - _cost(card)


@pytest.mark.usefixtures("no_title_waves")
def test_the_hand_only_ripples_while_the_game_waits_for_a_card(tmp_path: Path, now) -> None:
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    _activate(desktop, "START MATCH")
    screen = desktop.run_screen.match_screen
    for _ in range(2):  # (the energy bars fill first)
        now[0] += 60_000
        _frame(desktop)
    assert screen.toss is not None and _wakes_in(now) is None  # COIN TOSS is up
    settle_desktop_toss(desktop)
    now[0] += 60_000
    _frame(desktop)
    screen.playback.finish()
    _frame(desktop)
    now[0] += 60_000
    _frame(desktop)
    assert 1000 < _wakes_in(now) <= RIPPLE_EVERY_MS  # asleep until the next ripple
    card = next(iter(screen.interaction.card_rects))
    screen.interaction.dragging_card_id = card
    _frame(desktop)
    assert screen.hand.motion._start is None  # a drag stops it
    screen.interaction.dragging_card_id = None
    _frame(desktop)
    screen.popup.kind = DEPTH
    now[0] += TITLE_FLIP_MS + 10
    _frame(desktop)
    now[0] += TITLE_FLIP_MS + 10
    _frame(desktop)
    assert screen.motion.held and _wakes_in(now) is None  # and so does a popup


# -- the opening -------------------------------------------------------------------------

def _header(state, step: OpeningStep | None):
    canvas = pygame.Surface(LOGICAL_SIZE)
    canvas.fill("darkgreen")
    with text_audit() as records:
        draw_shop_header(canvas, state.shop, state, opening=step)
    return canvas, [text for text, _r, _c in records]


def _case(state, week: int, outcome=None):
    history = () if outcome is None else (
        FootballSeasonGame(week - 1, outcome) if outcome is BYE else
        FootballSeasonGame(week - 1, outcome, 21, 14) if outcome is WIN else
        FootballSeasonGame(week - 1, outcome, 7, 14),)
    skipped = (week - 1,) if outcome is BYE else ()
    playoffs = None if week <= 10 else _bracket() if week == 11 else _bracket((FootballPlayoffRound.QUARTERFINAL, 31, 17))
    return replace(state, game_number=week, season_history=history, skipped_games=skipped, playoffs=playoffs)


@pytest.fixture(scope="module")
def shop_state(tmp_path_factory):
    return _shop(tmp_path_factory.mktemp("opening")).football_controller.state


@pytest.mark.slow
@pytest.mark.parametrize("week, outcome, words, label, before", [
    (1, None, "NEW SEASON", "WEEK 1", None),
    (2, WIN, "WON WEEK 1  21-14", "WEEK 2", "WEEK 1"),
    (5, LOSS, "LOST WEEK 4  7-14", "WEEK 5", "WEEK 4"),
    (8, BYE, "BYE WEEK 7", "WEEK 8", "WEEK 7"),
    (11, WIN, "WON WEEK 10  21-14", "QUARTERFINAL", "WEEK 10"),
    (12, None, "WON QUARTERFINAL  31-17", "SEMIFINAL", "QUARTERFINAL"),
])
def test_every_kind_of_week_opens_part_by_part(shop_state, week, outcome, words, label, before) -> None:
    state = _case(shop_state, week, outcome)
    done, finished = _header(state, None)
    rival = state.opponent_team.name.upper()
    assert words in finished and label in finished and rival in finished
    for elapsed in range(0, OPENING_MS, 20):
        canvas, texts = _header(state, opening_step(elapsed))
        assert OPENING_AREA.contains(_changed(done, canvas)) or _same(done, canvas)
        assert set(texts) <= set(finished)  # nothing the finished header doesn't show
        assert (label in texts) == (elapsed >= OPENING_SLIDE_MS[1])
        assert (rival in texts) == (elapsed > OPENING_NAME_MS[0])
        if elapsed <= OPENING_HELMET_MS[0]:
            empty = canvas.get_at(RIVAL_RECT.center)
            inside = canvas.subsurface(RIVAL_RECT.inflate(-12, -12))
            assert pygame.mask.from_threshold(inside, empty, (1, 1, 1, 255)).count() == inside.width * inside.height
        if elapsed >= OPENING_NAME_MS[1]:
            assert _same(done, canvas)
    shown = [words in _header(state, opening_step(ms))[1]
             for ms in range(OPENING_BLINK_MS // 2, OPENING_SLIDE_MS[0] + OPENING_BLINK_MS, OPENING_BLINK_MS)]
    assert shown == [False, True, False, True, False, True]  # it blinks, then stays
    # The marker starts on the last stop's dot, which gets its color, and slides on.
    if before is not None:
        assert [opening_step(ms).dot for ms in (OPENING_DOT_MS - 1, OPENING_DOT_MS)] == [False, True]
        early, late = (_header(state, OpeningStep(dot=dot))[0] for dot in (False, True))
        assert _changed(early, late).size == (14, 14)


def test_the_opening_plays_once_then_the_ball_flies(tmp_path: Path, now) -> None:
    desktop = _shop(tmp_path)
    view = desktop.run_screen._shop_view()
    first = _frame(desktop)
    assert view.opening.playing and view.ball._start is None
    now[0] += OPENING_MS // 2
    _frame(desktop)
    assert view.opening.playing
    now[0] += OPENING_MS // 2
    done = _frame(desktop)
    assert not view.opening.pending and view.ball._start == now[0]  # the first ball leaves now
    assert not _same(first, done, OPENING_AREA)
    # Nothing brings it back: Next Day, a purchase, the Playbook, the Depth Chart, the pause menu.
    for label in ("NEXT DAY · 1 AP", "PLAYBOOK", "BACK", "DEPTH CHART", "BACK", "PAUSE", "KEEP PLAYING"):
        button = next(b for b in desktop.run_screen.buttons if b.label.startswith(label))
        button.action()
        _frame(desktop)
        assert not view.opening.pending
    offer = next(b for b in desktop.run_screen.buttons if b.variant == "shop-card" and b.enabled)
    offer.action()
    _frame(desktop)
    assert desktop.run_screen._shop_view() is view and not view.opening.pending


@pytest.mark.parametrize("how", ["space", "card", "turf", "wheel", "mouse move"])
def test_a_click_or_key_during_the_opening_ends_it_and_does_its_job(tmp_path: Path, now, how: str) -> None:
    desktop = _shop(tmp_path)
    view = desktop.run_screen._shop_view()
    _frame(desktop)
    now[0] += OPENING_SLIDE_MS[0]
    _frame(desktop)
    shop = desktop.football_controller.state.shop
    card = next(b for b in desktop.run_screen.buttons if b.variant == "shop-card")
    if how == "space":
        _key(desktop, pygame.K_SPACE)
    elif how == "card":
        _press(desktop, card.hit_rect.center)
        assert desktop.football_controller.state.shop.remaining_ap == shop.remaining_ap - _cost(card)
    elif how == "turf":
        _press(desktop, (3, 700))
    elif how == "wheel":
        desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": (3, 700), "button": 4}))
    else:
        _hover(desktop, (3, 700))
    assert view.opening.pending == (how in ("wheel", "mouse move"))
    _frame(desktop)
    assert (view.ball._start == now[0]) == (how not in ("wheel", "mouse move"))


def test_a_rarity_unlock_popup_comes_before_the_opening(tmp_path: Path, now) -> None:
    desktop = _shop(tmp_path)
    _arrive(desktop, 3)
    view = desktop.run_screen._shop_view()
    _frame(desktop)
    assert view.unlock_open and view.opening.pending and not view.opening.playing
    now[0] += 10_000
    waiting = _frame(desktop)
    assert view.opening.pending and _wakes_in(now) is None
    _key(desktop, pygame.K_RETURN)  # closes the popup, and only that
    assert not view.unlock_open and view.opening.pending
    _frame(desktop)
    assert view.opening.playing
    now[0] += OPENING_MS
    finished = _frame(desktop)
    assert not view.opening.pending and not _same(waiting, finished, SEASON_RECT)


def test_a_continued_run_opens_with_everything_in_place(tmp_path: Path, now) -> None:
    desktop = _shop(tmp_path)
    controller = desktop.football_controller
    desktop.run_screen.restore(controller)
    view = desktop.run_screen._shop_view()
    _frame(desktop)
    assert not view.opening.pending
    desktop.run_screen.resume()
    _frame(desktop)
    assert not desktop.run_screen._shop_view().opening.pending


@pytest.mark.slow
def test_every_frame_of_the_opening_and_the_flight_matches_a_whole_redraw(tmp_path: Path, now) -> None:
    desktop = _shop(tmp_path)
    areas = _follow(desktop, now, (OPENING_MS + FLIGHT_MS) // MOTION_FRAME_MS + 6)
    assert OPENING_AREA in areas and BALL_AREA in areas


# -- titles ------------------------------------------------------------------------------

def _open(desktop, where: str) -> None:
    if where in ("how_to_play", "settings"):
        desktop.navigate(where)
        return
    _start_run(desktop)
    if where == "coach":
        return
    _activate(desktop, "CHOOSE STAFF 01")
    if where == "draft":
        return
    for position in PLAYER_DRAFT_ORDER:
        _activate(desktop, f"DRAFT {position.value}", keyboard=True)
    desktop.run_screen._shop_view().opening.finish()
    _activate(desktop, {"depth": "DEPTH CHART", "playbook": "PLAYBOOK"}[where])


@pytest.mark.slow
@pytest.mark.parametrize("where", ["how_to_play", "settings", "coach", "draft", "depth", "playbook"])
def test_a_screens_title_flips_in_once_and_ends_as_it_always_was(
    tmp_path: Path, now, monkeypatch, where: str,
) -> None:
    desktop = _new_desktop(tmp_path)
    _open(desktop, where)
    _frame(desktop)
    flip = desktop.router.current.title_flip
    assert flip._start == now[0]
    now[0] += TITLE_FLIP_MS // 2
    midway = _frame(desktop)
    now[0] += TITLE_FLIP_MS // 2
    landed = _frame(desktop)
    moved = _changed(midway, landed)
    assert moved.width > 20 and moved.height <= 60 and moved.bottom < 110  # only the title
    with monkeypatch.context() as patch:
        patch.setattr(TitleFlip, "scales", lambda *_args: None)  # drawn as before the flip existed
        assert _same(_frame(desktop), landed)
    # A redraw, hovering, and a key don't start it again.
    _hover(desktop, (640, 400))
    _key(desktop, pygame.K_TAB)
    _frame(desktop)
    assert flip.scales(0, 5, 5) is None


def test_a_title_flips_again_only_on_a_new_visit(tmp_path: Path, now) -> None:
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _activate(desktop, "CHOOSE STAFF 01")
    screen = desktop.run_screen
    _frame(desktop)
    started = screen.title_flip._start
    now[0] += TITLE_FLIP_MS
    _activate(desktop, "DRAFT QB", keyboard=True)  # a pick: the same screen
    _frame(desktop)
    assert screen.title_flip._start == started
    desktop.navigate("main_menu")
    desktop.navigate("how_to_play")
    _frame(desktop)
    guide = desktop.router.current
    first = guide.title_flip._start
    now[0] += TITLE_FLIP_MS
    _key(desktop, pygame.K_RIGHT)  # another page
    _frame(desktop)
    assert guide.title_flip._start == first
    desktop.navigate("main_menu")
    desktop.navigate("how_to_play")
    _frame(desktop)
    assert guide.title_flip._start == now[0]


def test_letters_land_one_after_another_in_half_a_second() -> None:
    time = [0]
    flip = TitleFlip(MotionClock(lambda: time[0]))
    assert flip.scales(0, 6, 6) == [0] * 6
    time[0] = TITLE_FLIP_MS // 2
    heights = flip.scales(0, 6, 6)
    assert heights == sorted(heights, reverse=True) and heights[0] == 1 and heights[-1] == 0
    time[0] = TITLE_FLIP_MS
    assert flip.scales(0, 6, 6) is None


# -- drawing only a part -------------------------------------------------------------------

@pytest.mark.parametrize("size", [(1920, 1080), (2240, 1260), (2560, 1440), (1000, 562)])
def test_a_part_scales_to_the_same_pixels_as_the_whole(size) -> None:
    pygame.init()
    canvas = pygame.Surface(LOGICAL_SIZE)
    for index in range(400):
        canvas.fill(((index * 37) % 256, (index * 91) % 256, (index * 53) % 256),
                    ((index * 71) % 1240, (index * 43) % 690, 37, 23))
    scaler = SharpScaler(canvas, size)
    scaler.scale(canvas)
    for area in (pygame.Rect(0, 10, 200, 66), pygame.Rect(333, 251, 517, 203), pygame.Rect(1200, 650, 80, 70)):
        canvas.fill("orange", area.inflate(-9, -7))
        shown = scaler.scale(canvas, area)
        assert scaler.result.get_rect().contains(shown)
        assert _same(scaler.result, sharp_scale(canvas, size)), area


def test_all_movement_is_a_fixed_pattern() -> None:
    for module in (motion, football_shop_sign):
        assert "import random" not in Path(module.__file__).read_text()
