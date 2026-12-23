"""The main menu's stadium: team colors in the scene, the big screen's legs, and the
small movement of the crowd and ribbons (and nothing else)."""

from pathlib import Path

import pygame
import pytest

from src.profile import COLOR_CHOICES
from src.ui import frame_clock, main_menu, main_menu_art as art
from src.ui.layout import LOGICAL_SIZE
from src.ui.style import INK, MENU_SEATS, MENU_STEEL, TURF_BACK

from test_football_desktop import _new_desktop
from test_idle_frames import TICK_MS, _click, _run

DOT = art.DOT
PAIRS = {  # dark, light, green, yellow, nearly identical
    "dark": ("navy", "indigo"), "light": ("silver", "purple"), "green": ("green", "yellow"),
    "emerald": ("emerald", "olive"), "yellow": ("yellow", "gold"), "gold": ("gold", "navy"),
    "reds": ("crimson", "scarlet"), "same": ("navy", "navy"),
}
COLORS = {color.id: pygame.Color(color.hex_value) for color in COLOR_CHOICES}
STEPS = range(art.MOTION_STEPS)


def _scene(first: str, second: str, step: int | None = None) -> pygame.Surface:
    surface = pygame.Surface(LOGICAL_SIZE)
    draw = COLORS[first], COLORS[second], "T"
    art.draw_menu_field(surface, *draw)
    if step is not None:
        art.draw_menu_motion(surface, *draw, step)
    return surface


def _dot(surface: pygame.Surface, x: int, y: int) -> pygame.Color:
    return surface.get_at((x * DOT, y * DOT))


def _apart(first, second) -> int:
    return sum(abs(a - b) for a, b in zip(first[:3], second[:3]))


@pytest.mark.parametrize("pair", PAIRS)
def test_the_scene_wears_both_team_colors_and_reads_for_every_pair(pair: str) -> None:
    primary, secondary = (COLORS[name] for name in PAIRS[pair])
    first, second = art.crowd_colors(primary, secondary)
    # The crowd: both colors show against the dark seats and apart from each other.
    assert min(_apart(first, MENU_SEATS), _apart(second, MENU_SEATS)) > 120
    assert _apart(first, second) > 60
    scene = _scene(*PAIRS[pair])
    seats = [tuple(_dot(scene, x, y))[:3] for x in range(380, 640) for y in range(132, 185)]
    assert min(seats.count(tuple(color)[:3]) for color in (first, second)) > 400
    assert tuple(_dot(scene, 300, art.WALL_TOP + 3)) == tuple(first)
    assert tuple(_dot(scene, 300, art.WALL_TOP + 7)) == tuple(second)
    # The end zone: two shades of the main color, clear of the green field.
    zone, stripe = art.end_zone_colors(primary)
    row = {tuple(_dot(scene, x, art.END_ZONE.centery)) for x in range(280, 430)}
    assert {tuple(zone), tuple(stripe)} <= row
    assert min(_apart(zone, turf) for turf in TURF_BACK) > 100 and zone != stripe


@pytest.mark.parametrize("color", COLORS)
def test_every_main_color_keeps_the_end_zone_and_goalposts_clear(color: str) -> None:
    zone, stripe = art.end_zone_colors(COLORS[color])
    post = art.goalpost_color(COLORS[color])
    for shade in (zone, stripe):
        assert min(_apart(shade, turf) for turf in TURF_BACK) > 90
        assert _apart(shade, post) > 120
    assert _apart(art.crowd_colors(COLORS[color], COLORS["navy"])[0], post) > 120


@pytest.mark.parametrize("pair", ["gold", "yellow", "green", "light"])
def test_the_goalposts_are_whole_and_outlined(pair: str) -> None:
    scene = _scene(*PAIRS[pair])
    post = art.goalpost_color(COLORS[PAIRS[pair][0]])
    upright = art.GOALPOSTS[0]
    for y in range(upright.top + 1, upright.bottom - 4):
        assert _dot(scene, upright.centerx, y) == post
        assert _dot(scene, upright.left - 1, y) == pygame.Color(INK)


@pytest.mark.parametrize("name", ["Owls", "The Extraordinarily Long Named Northern State University Fighting Owls"])
def test_the_big_screens_legs_meet_the_program_box(tmp_path: Path, name: str) -> None:
    desktop = _new_desktop(tmp_path, team_name=name)
    canvas = pygame.Surface(LOGICAL_SIZE)
    drawn = []
    original = main_menu.draw_title_panel
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(main_menu, "draw_title_panel",
                      lambda surface, rect, title, **kw: (drawn.append((title, pygame.Rect(rect))),
                                                          original(surface, rect, title, **kw))[1])
        desktop.router.draw(canvas)
    box = next(rect for title, rect in drawn if title == main_menu.PROGRAM_LABEL)
    for leg in art.SCREEN_LEGS:
        x = (leg + art.SCREEN_LEG_WIDTH // 2) * DOT
        assert box.left + 12 < x < box.right - 12
        # From the box (and its small shadow) to the stands, steel all the way.
        column = [canvas.get_at((x, y)) for y in range(box.bottom, art.STANDS_TOP * DOT)]
        shadow = next(i for i, color in enumerate(column) if color == MENU_STEEL)
        assert shadow <= 6 and all(color == pygame.Color(INK) for color in column[:shadow])
        assert all(color == MENU_STEEL for color in column[shadow:])


def test_only_the_crowd_and_ribbons_move(tmp_path: Path, monkeypatch) -> None:
    desktop = _new_desktop(tmp_path)
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now[0])
    now, frames = [0], []
    for step in range(art.MOTION_STEPS + 1):
        now[0] = step * art.STEP_MS
        canvas = pygame.Surface(LOGICAL_SIZE)
        desktop.router.draw(canvas)
        frames.append(canvas)
    assert pygame.image.tobytes(frames[0], "RGB") == pygame.image.tobytes(frames[-1], "RGB")  # it repeats
    moved = []
    for before, after in zip(frames, frames[1:]):
        mask = pygame.mask.from_threshold(after, (0, 0, 0), (1, 1, 1, 255), before)
        mask.invert()
        boxes = mask.get_bounding_rects()
        assert boxes  # every step shows something new
        moved += boxes
    stands = pygame.Rect(0, art.STANDS_TOP * DOT, 1280, (art.WALL_TOP - art.STANDS_TOP) * DOT)
    ribbons = [pygame.Rect(x * DOT, (y - 1) * DOT, 8 * DOT, 5 * DOT) for x, y in art.RIBBONS]
    assert all(stands.contains(box) or any(r.contains(box) for r in ribbons) for box in moved)
    assert {i for box in moved for i, r in enumerate(ribbons) if r.contains(box)} == {0, 1}
    fans = [box for box in moved if stands.contains(box)]
    assert len(fans) > 100
    panel = pygame.Rect(main_menu.SIDE_PANEL.topleft, (main_menu.SIDE_PANEL.width, 330))
    assert not any(panel.colliderect(box) for box in moved)


def test_fans_never_bob_over_the_goalposts_or_helmet() -> None:
    still = _scene("navy", "gold")
    for step in STEPS:
        moved = _scene("navy", "gold", step)
        for piece in art.GOALPOSTS:
            box = piece.inflate(2, 2)
            area = pygame.Rect(box.x * DOT, box.y * DOT, box.w * DOT, box.h * DOT)
            assert (pygame.image.tobytes(still.subsurface(area), "RGB")
                    == pygame.image.tobytes(moved.subsurface(area), "RGB"))


@pytest.mark.slow
def test_the_menu_wakes_a_few_times_a_second_and_other_screens_never(tmp_path: Path, monkeypatch) -> None:
    pygame.init()
    desktop = _new_desktop(tmp_path)
    loop = _run(desktop, {150: _click(desktop, "HOW TO PLAY")}, 300, monkeypatch)
    second = 1000 // TICK_MS
    on_menu = [tick for tick in loop.frames if second < tick <= 2 * second]
    # One frame at each step, each a new picture, and nothing between.
    assert 4 <= len(on_menu) <= 6
    assert len({loop.frames[tick] for tick in on_menu}) == len(on_menu)
    assert desktop.router.current_id == "how_to_play"
    assert loop.drew_none(200, 300)


def test_a_minimized_menu_asks_for_no_frames(tmp_path: Path, monkeypatch) -> None:
    desktop = _new_desktop(tmp_path)
    canvas = pygame.Surface(LOGICAL_SIZE)
    for active in (True, False):
        monkeypatch.setattr(pygame.display, "get_active", lambda: active)
        frame_clock.begin_frame()
        desktop.router.draw(canvas)
        assert frame_clock.due(pygame.time.get_ticks() + 60_000) is active
    frame_clock.begin_frame()


def test_the_still_scene_and_crowd_are_cached() -> None:
    _scene("navy", "gold", 0)
    before = art._menu_field.cache_info().misses, art._crowd_groups.cache_info().misses
    for step in STEPS:
        _scene("navy", "gold", step)
    assert (art._menu_field.cache_info().misses, art._crowd_groups.cache_info().misses) == before
