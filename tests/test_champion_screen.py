"""The national-championship celebration reached from the title result."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football_enums import FootballTeamSide
from src.engine.football_run_state import FootballRunPhase
from src.profile import new_team_profile
from src.ui.application import DesktopApplication
from src.ui.football_champion import (
    RETURN_TO_MENU, TITLE, VIEW_BRACKET, FootballChampionView, playoff_path,
)
from src.ui.football_result import ResultVariant
from src.ui.football_ui_kit import text_audit
from src.ui.theme import Theme

from test_football_desktop import _activate, _force_result, _new_desktop, _play_first_match_card, _surface
from test_football_result_screen import _variants, finished  # noqa: F401  (fixture)


@pytest.fixture(scope="module", autouse=True)
def _pygame():
    pygame.init()
    yield


def _theme(primary="navy", secondary="gold") -> Theme:
    return Theme.from_profile(new_team_profile("Test Owls", primary, secondary))


def _draw(state, *, clock=None, theme=None, surface=None):
    calls: list[str] = []
    view = FootballChampionView(lambda: calls.append("menu"), lambda: calls.append("bracket"),
                                clock=clock)
    surface = surface or pygame.Surface((1280, 720))
    with text_audit() as records:
        buttons = view.draw(surface, state, theme or _theme())
    return buttons, records, calls, surface


def test_the_celebration_shows_title_team_record_seed_and_playoff_path(finished) -> None:
    state = _variants(finished)[ResultVariant.CHAMPION]
    buttons, records, calls, _surface_ = _draw(state)
    texts = [text for text, _rect, _container in records]
    assert TITLE in texts
    assert "TEST OWLS" in texts
    assert "8-2" in texts and "#3" in texts and "3-0" in texts
    assert [row.label for row in playoff_path(state.playoffs)] == ["QUARTERFINAL", "SEMIFINAL", "FINAL"]
    assert ["31-17", "24-21", "31-17"] == [row.score for row in playoff_path(state.playoffs)]
    for row in playoff_path(state.playoffs):
        assert f"VS {row.opponent}" in texts and row.won
    assert [button.label for button in buttons] == [RETURN_TO_MENU, VIEW_BRACKET]
    assert buttons[0].variant == "kit-primary"
    buttons[0].action()
    buttons[1].action()
    assert calls == ["menu", "bracket"]


@pytest.mark.parametrize("variant", [v for v in ResultVariant if v is not ResultVariant.CHAMPION])
def test_the_celebration_is_only_for_champions(finished, variant) -> None:
    state = _variants(finished)[variant]
    with pytest.raises(RuntimeError):
        _draw(state)


@pytest.mark.parametrize(("primary", "secondary"), [("navy", "gold"), ("gold", "navy"), ("silver", "crimson")])
def test_every_line_fits_and_the_confetti_moves(finished, primary, secondary) -> None:
    state = _variants(finished)[ResultVariant.CHAMPION]
    long_name = replace(state, match=replace(state.match, team_a=replace(
        state.match.team_a, team_name="Mississippi Valley Thunderhawks")))
    ticks = [0]
    for current in (state, long_name):
        _buttons, records, _calls, first = _draw(current, clock=lambda: ticks[0],
                                                 theme=_theme(primary, secondary))
        for text, rect, container in records:
            assert container.contains(rect), (text, rect, container)
    view = FootballChampionView(lambda: None, lambda: None, clock=lambda: ticks[0])
    frames = []
    for ticks[0] in (0, 1500):
        surface = pygame.Surface((1280, 720))
        view.draw(surface, state, _theme(primary, secondary))
        frames.append(pygame.image.tobytes(surface, "RGB"))
    assert frames[0] != frames[1]  # the confetti and streamers animate


@pytest.mark.parametrize("window", [(1280, 720), (1600, 900), (1920, 1080), (1024, 576), (1440, 900)])
def test_it_renders_at_supported_window_sizes(finished, window) -> None:
    state = _variants(finished)[ResultVariant.CHAMPION]
    _buttons, _records, _calls, canvas = _draw(state)
    target = pygame.Surface(window)
    pygame.display.set_mode((1, 1))
    try:
        original = pygame.display.flip
        pygame.display.flip = lambda: None
        DesktopApplication._present(canvas, target)
    finally:
        pygame.display.flip = original
    # The scaled picture fills the window's width or height (letterboxed, never cropped).
    bounds = target.get_bounding_rect()
    assert bounds.width == target.get_width() or bounds.height == target.get_height()


def _champion_desktop(tmp_path: Path, monkeypatch) -> DesktopApplication:
    desktop = _new_desktop(tmp_path)
    from test_football_desktop import _win_to_the_playoffs

    _win_to_the_playoffs(desktop, monkeypatch)
    for shop_label in ("OPEN QUARTERFINAL SHOP", "OPEN SEMIFINAL SHOP", "OPEN CHAMPIONSHIP SHOP"):
        _activate(desktop, "VIEW PLAYOFF BRACKET")
        _activate(desktop, shop_label)
        _activate(desktop, "FINISH SHOP / START MATCH")
        _play_first_match_card(desktop)
    assert desktop.football_controller.state.phase is FootballRunPhase.CHAMPION
    return desktop


@pytest.mark.slow
def test_desktop_continue_opens_the_celebration_and_escape_goes_to_the_menu(
    tmp_path: Path, monkeypatch,
) -> None:
    desktop = _champion_desktop(tmp_path, monkeypatch)
    screen = desktop.run_screen
    assert not screen.celebration_open
    _activate(desktop, "CONTINUE", keyboard=True)
    assert screen.celebration_open
    desktop.router.draw(_surface())
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_ESCAPE}))
    assert desktop.router.current is not screen
    assert desktop.football_controller is None  # the ended run is discarded as before


@pytest.mark.slow
def test_the_celebration_cannot_open_before_the_title(tmp_path: Path, monkeypatch) -> None:
    desktop = _new_desktop(tmp_path)
    from test_football_desktop import _start_match

    _start_match(desktop)
    _force_result(monkeypatch, FootballTeamSide.TEAM_B)
    _play_first_match_card(desktop)
    screen = desktop.run_screen
    screen._open_celebration()
    assert not screen.celebration_open
    desktop.router.draw(_surface())
    assert "CONTINUE" not in [button.label for button in screen.buttons]
