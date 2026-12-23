import os
import random
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.profile import ProfileController
from src.engine.football_ai_settings import FootballAIDifficulty
from src.ui.application import DesktopApplication
from src.ui.layout import LOGICAL_SIZE
from src.ui import main_menu, main_menu_art
from src.ui.main_menu_art import draw_menu_field
from src.ui.football_ui_kit import text_audit
from src.ui.style import TURF_BACK

MENU_CONTROLS = pygame.Rect(0, 0, 576, 720)  # left of the helmet
HELMET_POINT = (950, 480)  # on the helmet's shell, clear of every control
from src.ui.theme import readable_ink, relative_luminance


def _desktop(tmp_path: Path, *, profile: bool = True) -> DesktopApplication:
    controller = ProfileController(tmp_path / "team.json")
    if profile:
        controller.create_profile("Mountain State University", "navy", "gold")
    return DesktopApplication(controller, seed_factory=lambda: 42)


def _draw(desktop: DesktopApplication) -> pygame.Surface:
    surface = pygame.Surface(LOGICAL_SIZE)
    desktop.router.draw(surface)
    return surface


def _button(desktop: DesktopApplication, label: str):
    return next(button for button in desktop.menu_screen.buttons if button.label == label)


def _click(desktop: DesktopApplication, label: str) -> None:
    button = _button(desktop, label)
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        desktop.router.handle_event(pygame.event.Event(kind, pos=button.rect.center, button=1))


@pytest.mark.parametrize("difficulty", list(FootballAIDifficulty))
def test_difficulty_selection_survives_redraw_and_reaches_controller(
    tmp_path: Path, difficulty: FootballAIDifficulty
) -> None:
    desktop = _desktop(tmp_path)
    _draw(desktop)
    assert desktop.menu_screen.difficulty is FootballAIDifficulty.STANDARD
    _click(desktop, difficulty.value.upper())
    _draw(desktop)
    assert desktop.menu_screen.difficulty is difficulty
    assert _button(desktop, difficulty.value.upper()).variant == "toggle-on"
    assert sum(button.variant == "toggle-on" for button in desktop.menu_screen.buttons) == 1
    _click(desktop, "START RUN")
    assert desktop.football_controller is not None
    assert desktop.football_controller.state.opponent_difficulty is difficulty


def test_keyboard_and_mouse_press_release_leave_and_redraw(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    desktop = _desktop(tmp_path)
    _draw(desktop)
    menu = desktop.menu_screen
    settings = _button(desktop, "SETTINGS")
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=settings.rect.center))
    assert menu.hover_index == menu.focus_index == 4
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=settings.rect.center, button=1))
    _draw(desktop)
    desktop.router.handle_event(pygame.event.Event(pygame.WINDOWLEAVE))
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=settings.rect.center, button=1))
    assert desktop.router.current_id == "main_menu"
    assert menu.hover_index is None and menu.pressed_index is None
    active_labels = []
    original = menu._draw_button

    def record(surface, button, selected, pressed, **options):
        if selected:
            active_labels.append(button.label)
        original(surface, button, selected, pressed, **options)

    monkeypatch.setattr(menu, "_draw_button", record)
    _draw(desktop)
    assert not active_labels
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB))
    assert menu.focus_index == 5 and menu.buttons[5].label == "HOW TO PLAY"
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB))
    assert menu.focus_index == 6 and menu.buttons[6].label == "COLLECTION"
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB))
    assert menu.focus_index == 7 and menu.buttons[7].label == "QUIT"
    desktop.running = True
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert not desktop.running


def test_scaled_input_and_multiple_events_before_redraw(tmp_path: Path) -> None:
    desktop = _desktop(tmp_path)
    desktop.window_size = (1600, 1000)
    _draw(desktop)
    hard = _button(desktop, "HARD")
    start = _button(desktop, "START RUN")

    def physical(pos: tuple[int, int]) -> tuple[int, int]:
        return (round(pos[0] * 1.25), round(pos[1] * 1.25 + 50))

    for button in (hard, start):
        for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            event = pygame.event.Event(kind, pos=physical(button.rect.center), button=1)
            desktop.router.handle_event(desktop._logical_event(event))
    assert desktop.football_controller is not None
    assert desktop.football_controller.state.opponent_difficulty is FootballAIDifficulty.HARD


def test_missing_and_corrupt_profiles_disable_start_and_preserve_file(tmp_path: Path) -> None:
    desktop = _desktop(tmp_path, profile=False)
    _draw(desktop)
    assert not _button(desktop, "START RUN").enabled
    assert _button(desktop, "CREATE PROFILE").enabled
    _click(desktop, "START RUN")
    assert desktop.router.current_id == "main_menu"
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert desktop.router.current_id == "settings"

    path = tmp_path / "team.json"
    path.write_text("{", encoding="utf-8")
    corrupt = _desktop(tmp_path, profile=False)
    _draw(corrupt)
    assert corrupt.menu_screen.profile_error is not None
    assert not _button(corrupt, "CREATE PROFILE").enabled
    assert not _button(corrupt, "START RUN").enabled
    assert _button(corrupt, "QUIT").focused
    assert path.read_text(encoding="utf-8") == "{"


def test_profile_edit_updates_badge_and_helmet(tmp_path: Path) -> None:
    desktop = _desktop(tmp_path)
    old = _draw(desktop)
    desktop.save_profile("Northern Prairie University", "gold", "blue")
    with text_audit() as records:
        new = _draw(desktop)
    assert "NORTHERN PRAIRIE UNIVERSITY" in [text for text, _rect, _box in records]
    assert desktop.menu_screen.theme.primary == pygame.Color("#ffd700")
    assert desktop.menu_screen.theme.secondary == pygame.Color("#0000ff")
    assert old.get_at(HELMET_POINT) != new.get_at(HELMET_POINT)


def test_error_and_color_warning_are_persistent(tmp_path: Path) -> None:
    desktop = _desktop(tmp_path)
    desktop.menu_screen.theme = replace(desktop.theme, warning="Color warning detail")
    with text_audit() as records:
        _draw(desktop)
    texts = " ".join(text for text, _rect, _box in records)
    assert "COLOR FALLBACK" in texts and "Color warning detail" in texts
    desktop.menu_screen.profile_error = "Profile error detail"
    with text_audit() as records:
        _draw(desktop)
    texts = " ".join(text for text, _rect, _box in records)
    assert "PROFILE COULD NOT LOAD" in texts and "Profile error detail" in texts


@pytest.mark.parametrize("primary,secondary", [("#00005f", "#0000ff"), ("#ffff00", "#ffd700")])
def test_art_color_contrast_and_bounds_without_randomness(primary: str, secondary: str) -> None:
    primary_color = pygame.Color(primary)
    ink = readable_ink(primary_color)
    luminances = sorted((relative_luminance(primary_color), relative_luminance(ink)))
    assert (luminances[1] + 0.05) / (luminances[0] + 0.05) >= 4.5
    surface = pygame.Surface(LOGICAL_SIZE)
    state = random.getstate()
    draw_menu_field(surface, primary_color, pygame.Color(secondary))
    assert random.getstate() == state
    sprite = main_menu_art._tinted_helmet(tuple(primary_color[:3]))
    _, shell = main_menu_art._helmet_layers()
    colors = {tuple(sprite.get_at((x, y))) for y in range(shell.get_height())
              for x in range(shell.get_width()) if shell.get_at((x, y)).a}
    assert len(colors) > 10


def test_menu_field_and_team_colors_are_independent() -> None:
    primary = pygame.Color("#8700ff")
    secondary = pygame.Color("#ffd700")
    base = pygame.Surface(LOGICAL_SIZE)
    changed_primary = pygame.Surface(LOGICAL_SIZE)
    changed_secondary = pygame.Surface(LOGICAL_SIZE)
    draw_menu_field(base, primary, secondary, "T")
    draw_menu_field(changed_primary, pygame.Color("#00d700"), secondary, "T")
    draw_menu_field(changed_secondary, primary, pygame.Color("#0000ff"), "T")
    assert base.get_at(HELMET_POINT) != changed_primary.get_at(HELMET_POINT)
    assert base.get_at(HELMET_POINT) == changed_secondary.get_at(HELMET_POINT)
    # The secondary color is on the helmet's initial, the wall's stripe, and the crowd;
    # the sky and the field keep no team color.
    assert pygame.image.tobytes(base, "RGB") != pygame.image.tobytes(changed_secondary, "RGB")
    wall = (700, (main_menu_art.WALL_TOP + 7) * main_menu_art.DOT)
    assert base.get_at(wall) == changed_primary.get_at(wall) != changed_secondary.get_at(wall)
    for point in ((600, 100), (40, 700), (700, 600)):
        assert base.get_at(point) == changed_primary.get_at(point) == changed_secondary.get_at(point)
    assert base.get_at((700, 600)) in TURF_BACK
    letter = pygame.Surface(LOGICAL_SIZE)
    draw_menu_field(letter, primary, secondary, "")
    assert pygame.image.tobytes(letter, "RGB") != pygame.image.tobytes(base, "RGB")


def test_the_backdrop_is_crisp_pixel_art_and_cached() -> None:
    """Every dot is a whole 2x2 block (no smoothing), and a second draw reuses it."""
    surface = pygame.Surface(LOGICAL_SIZE)
    draw_menu_field(surface, pygame.Color("#8700ff"), pygame.Color("#ffd700"), "T")
    for x, y in ((40, 40), (668, 150), (700, 400), (950, 480), (300, 600), (1100, 560)):
        x, y = x // 2 * 2, y // 2 * 2
        dot = surface.get_at((x, y))
        assert surface.get_at((x + 1, y)) == surface.get_at((x, y + 1)) == surface.get_at((x + 1, y + 1)) == dot
    hits = main_menu_art._menu_field.cache_info().hits
    draw_menu_field(surface, pygame.Color("#8700ff"), pygame.Color("#ffd700"), "T")
    assert main_menu_art._menu_field.cache_info().hits == hits + 1


def test_helmet_layers_recolor_only_shell_and_remove_green() -> None:
    base, shell = main_menu_art._helmet_layers()
    first = main_menu_art._tinted_helmet((0, 0, 95))
    second = main_menu_art._tinted_helmet((255, 215, 0))
    assert base.get_size() == shell.get_size() == (174, 130)
    shell_pixels = unchanged_pixels = transparent_pixels = 0
    for y in range(base.get_height()):
        for x in range(base.get_width()):
            b = base.get_at((x, y))
            m = shell.get_at((x, y))
            if m.a:
                shell_pixels += 1
                assert first.get_at((x, y)) != second.get_at((x, y))
            elif b.a:
                unchanged_pixels += 1
                assert first.get_at((x, y)) == second.get_at((x, y)) == b
                assert not (b.g > 65 and b.g > b.r * 1.4 and b.g > b.b * 1.4)
            else:
                transparent_pixels += 1
                assert first.get_at((x, y)).a == 0
    assert min(shell_pixels, unchanged_pixels, transparent_pixels) > 1000


def test_helmet_load_failure_logs_and_draws_fallback(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def fail(_primary):
        raise FileNotFoundError("missing helmet")

    monkeypatch.setattr(main_menu_art, "_tinted_helmet", fail)
    surface = pygame.Surface(main_menu_art.ART_SIZE)
    main_menu_art._helmet(surface, pygame.Color("red"), pygame.Color("blue"), "T")
    assert "Could not load menu helmet artwork" in caplog.text
    left, top = main_menu_art.HELMET_POS
    assert surface.get_at((left + 30, top + 90))[:3] == (255, 0, 0)


def test_long_names_show_whole_in_the_badge_and_controls_fit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    desktop = _desktop(tmp_path)
    name = "The Extraordinarily Long Named Northern State University Fighting Owls"
    desktop.save_profile(name, "crimson", "gold")
    with text_audit() as records:
        _draw(desktop)
    menu = desktop.menu_screen
    canvas = pygame.Rect((0, 0), LOGICAL_SIZE)
    assert all(canvas.contains(button.rect) for button in menu.buttons)
    assert all(MENU_CONTROLS.contains(button.rect.move(0, 2).inflate(8, 8))
               for button in menu.buttons)
    assert all(not first.rect.colliderect(second.rect)
               for i, first in enumerate(menu.buttons) for second in menu.buttons[i + 1:])
    # The badge shows the whole name (on two lines), never cut or scrolled.
    badge = [(text, rect) for text, rect, box in records if box.left == main_menu.BADGE.left]
    assert " ".join(text for text, _rect in badge[1:]) == name.upper()
    assert all(rect.right <= main_menu.BADGE.right for _text, rect in badge)
    # Long help and error lines still scroll inside their box.
    font = menu.detail_font
    rect = pygame.Rect(10, 10, 180, 30)
    assert font.size(name.upper())[0] > rect.width
    surface = pygame.Surface((220, 50))
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: 0)
    main_menu._marquee(surface, name.upper(), rect, font, pygame.Color("white"))
    assert surface.get_at((rect.right + 1, rect.centery)) == pygame.Color("black")


def test_resized_presentation_scales_the_menu_like_any_screen(tmp_path: Path, monkeypatch) -> None:
    from src.ui.application import _scaled

    desktop = _desktop(tmp_path)
    canvas = _draw(desktop)
    monkeypatch.setattr(pygame.display, "flip", lambda: None)
    window = pygame.Surface((960, 600))
    desktop._present(canvas, window)
    expected = _scaled(canvas, (960, 540))
    assert window.get_at((660, 405)) == expected.get_at((660, 375))
    assert window.get_at((0, 0)) == pygame.Color("black")
    # At twice the size every canvas pixel is a crisp 2x2 block.
    window = pygame.Surface((2560, 1440))
    desktop._present(canvas, window)
    x, y = HELMET_POINT
    assert all(window.get_at((2 * x + dx, 2 * y + dy))[:3] == canvas.get_at((x, y))[:3]
               for dx in (0, 1) for dy in (0, 1))
