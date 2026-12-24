"""The game name, the main menu's focus look, the Settings error gap, and the drive
chart's possession-change row."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from pathlib import Path

import pygame
import pytest

from src.ui import main_menu, screens
from src.ui.football_match_lines import PlayLine, PlayLineKind, PlaySegment
from src.ui.football_match_field import (
    CHART_BOTTOM_CLEAR, chart_rows, draw_drive_chart, field_geometry,
)
from src.ui.football_match_layout import FIELD_RECT
from src.ui.football_tips import TIP_OFFENSE, TIP_TEXT
from src.ui.screens import GAME_NAME, Screen
from src.ui.theme import Theme

from test_football_desktop import _new_desktop, _surface
from test_settings_screen import _open_settings


def _menu_records(desktop):
    from src.ui.football_ui_kit import text_audit

    with text_audit() as records:
        desktop.router.draw(_surface())
    return list(records)


def test_main_menu_title_is_the_game_name_and_fits_its_corner(tmp_path: Path) -> None:
    """DRAFT DRIVE / FOOTBALL and its tagline, whole, clear of the side panel and the
    YOUR PROGRAM badge (a fixed pixel size: nothing to step down or clip)."""
    desktop = _new_desktop(tmp_path)
    assert desktop.router.current_id == "main_menu"
    records = _menu_records(desktop)
    texts = [text for text, _rect, _box in records]
    assert " ".join(main_menu.TITLE_LINES) == "DRAFT DRIVE FOOTBALL" and "COLLEGE FOOTBALL" not in texts
    assert list(main_menu.TITLE_LINES) == texts[:2]
    assert main_menu.TAGLINE == "BUILD YOUR PROGRAM  /  CALL THE GAME" and main_menu.TAGLINE in texts
    corner = pygame.Rect(0, 0, main_menu.BADGE.left - 8, main_menu.SIDE_PANEL.top)
    for text, rect, _box in records:
        if text in (*main_menu.TITLE_LINES, main_menu.TAGLINE):
            assert corner.contains(rect), (text, rect)


def test_main_menu_focus_shows_no_focus_label(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    menu = desktop.router.current
    menu.keyboard_focus = True
    texts = [text for text, _rect, _box in _menu_records(desktop)]
    assert "FOCUS" not in texts
    # Keyboard navigation still moves focus between the menu buttons.
    before = menu.focus_index
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_DOWN}))
    desktop.router.draw(_surface())
    assert menu.focus_index != before


def test_window_caption_is_the_game_name(tmp_path: Path, monkeypatch) -> None:
    captions: list[str] = []
    monkeypatch.setattr(pygame.display, "set_caption", lambda text, *_args: captions.append(text))
    desktop = _new_desktop(tmp_path)
    desktop.run(event_source=lambda: [pygame.event.Event(pygame.QUIT)])
    assert captions == ["Draft Drive Football"] and GAME_NAME == "Draft Drive Football"


def test_fallback_header_names_the_game(monkeypatch) -> None:
    pygame.font.init()
    seen: list[str] = []
    original = screens.draw_text
    monkeypatch.setattr(
        screens, "draw_text",
        lambda surface, text, *args, **kwargs: (seen.append(text), original(surface, text, *args, **kwargs))[1],
    )
    screen = Screen(Theme.from_profile(None), lambda _route: None, lambda: None)
    screen._header(pygame.Surface((1280, 720)), "TITLE", "EYEBROW", "Owls")
    assert "DRAFT DRIVE FOOTBALL" in seen and "COLLEGE FOOTBALL" not in seen


def test_offense_tip_says_the_scheme_is_hidden() -> None:
    assert TIP_TEXT[TIP_OFFENSE] == (
        "Play a card. Their scheme is hidden; learn what works from your yards. "
        "A gold title means its lead's perk is on.")


@pytest.mark.parametrize("size", [(1280, 720), (1024, 600)])
def test_settings_error_banner_keeps_a_gap_above_the_footer(tmp_path: Path, size) -> None:
    desktop = _open_settings(tmp_path)
    screen = desktop.profile_screen
    screen.error = (
        "Team name contains profanity. This local filter checks a small list of terms "
        "and may not catch every variation."
    )
    screen.draw(pygame.Surface(size))
    footer = [b.rect for b in screen.buttons if b.label in ("CANCEL", "SAVE PROFILE")]
    assert footer and all(rect.top - screen.error_rect.bottom >= 12 for rect in footer)
    assert screen.error_rect.height >= 40


def _line(start: float, end: float, *, ret: float | None = None) -> PlayLine:
    segments = (PlaySegment(PlayLineKind.PASS, start, end),)
    if ret is not None:
        segments += (PlaySegment(PlayLineKind.OTHER, end, ret),)
    return PlayLine(segments=segments)


@pytest.mark.parametrize("drive_rows", [2, 9, 30])
def test_possession_change_gets_its_own_row_below_the_drive(drive_rows) -> None:
    pygame.font.init()
    geometry = field_geometry(FIELD_RECT)
    rows, spacing = chart_rows(geometry, drive_rows + 1)
    # Its own row, below the last drive row, and clear of the down tag along the bottom.
    assert rows[-1] > rows[-2]
    assert rows[-1] <= geometry.turf.bottom - CHART_BOTTOM_CLEAR
    # Drawing it: the kickoff (with its return lane) never touches the row above.
    surface = pygame.Surface(FIELD_RECT.size)
    drive = tuple(_line(70.0, 60.0) for _ in range(drive_rows))
    kickoff = _line(35.0, 100.0, ret=80.0)
    shifted = field_geometry(pygame.Rect((0, 0), FIELD_RECT.size))
    surface.fill((0, 0, 0))
    draw_drive_chart(surface, shifted, drive, None, 1.0, slots=drive_rows + 1)
    held, _ = chart_rows(shifted, drive_rows + 1)
    # The reserved row stays empty while the possession change is held.
    x = shifted.x_for(90.0)
    assert surface.get_at((x, held[-1]))[:3] == (0, 0, 0)
    surface.fill((0, 0, 0))
    draw_drive_chart(surface, shifted, drive, kickoff, 1.0, slots=drive_rows + 1)
    painted = [y for y in range(shifted.turf.top, shifted.turf.bottom)
               if surface.get_at((x, y))[:3] != (0, 0, 0)]
    assert painted and min(painted) > held[-2]
