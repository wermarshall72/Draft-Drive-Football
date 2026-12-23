"""The run tracker's dots: the whole run, read from the controller's state alone."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.engine.football_playoffs import FootballPlayoffRound
from src.engine.football_run_state import (
    FootballRunPhase, FootballSeasonGame, FootballSeasonOutcome,
)
from src.ui.football_run_screen import SHOP_TIP_RECT, TRACKER_POS
from src.ui.football_shop_header import SEASON_RECT
from src.ui.football_ui_kit import text_audit
from src.ui.run_tracker import BYE, DONE, FUTURE, LOSS, WIN, draw_run_tracker, run_stops
from src.ui.style import GREEN, MUTED, RED

from test_football_desktop import _draft_to_shop, _new_desktop, _start_run, _surface

W, L, B = FootballSeasonOutcome.WIN, FootballSeasonOutcome.LOSS, FootballSeasonOutcome.BYE


@pytest.fixture
def desktop(tmp_path: Path):
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    return desktop


def _labels(desktop) -> list[str]:
    stops = {stop.label for stop in run_stops(desktop.run_screen.state)}
    with text_audit() as records:
        desktop.router.draw(_surface())
    for text, rect, container in records:
        if text in stops:
            assert container.contains(rect)
    return [text for text, _rect, _container in records if text in stops]


def _with_history(state, outcomes, *, game, phase=FootballRunPhase.PRE_MATCH_SHOP, **changes):
    history = tuple(FootballSeasonGame(n, outcome) for n, outcome in enumerate(outcomes, 1))
    return replace(state, phase=phase, game_number=game, season_history=history, **changes)


def test_the_whole_run_is_fourteen_stops_ending_in_the_title_game(desktop) -> None:
    stops = run_stops(desktop.run_screen.state)
    assert [stop.label for stop in stops] == [
        "DRAFT", *(f"WK {week}" for week in range(1, 11)),
        "QUARTERFINAL", "SEMIFINAL", "CHAMPIONSHIP",
    ]
    assert [stop.label for stop in stops if stop.current] == ["DRAFT"]
    assert all(stop.status == FUTURE for stop in stops)


def test_wins_losses_and_a_bye_week_each_have_their_own_mark(desktop) -> None:
    state = _with_history(desktop.run_screen.state, (W, L, W), game=5, skipped_games=(4,))
    stops = run_stops(state)
    assert [stop.status for stop in stops[:6]] == [DONE, WIN, LOSS, WIN, BYE, FUTURE]
    assert [stop.label for stop in stops if stop.current] == ["WK 5"]
    surface = _surface()
    surface.fill("black")
    area = draw_run_tracker(surface, state, (100, 100))
    row = {tuple(surface.get_at((x, y))[:3]) for x in range(area.left, area.right) for y in
           range(area.top + 8, area.top + 17)}
    for color in (GREEN, RED, MUTED):
        assert tuple(color)[:3] in row


def test_a_pending_bye_week_marks_the_current_week_as_a_bye(desktop) -> None:
    state = _with_history(desktop.run_screen.state, (W, L, W), game=4)
    assert run_stops(state)[4].status == FUTURE
    stops = run_stops(replace(state, bye_week_pending=True))
    assert [stop.status for stop in stops[:6]] == [DONE, WIN, LOSS, WIN, BYE, FUTURE]
    assert stops[4].current and stops[4].label == "WK 4"


def test_playoff_rounds_read_the_bracket(desktop) -> None:
    class Game:
        def __init__(self, decided, winner):
            self.decided, self.winner_seed = decided, winner

    class Bracket:
        human_seed = 2

        def human_game(self, playoff_round):
            return {FootballPlayoffRound.QUARTERFINAL: Game(True, 2),
                    FootballPlayoffRound.SEMIFINAL: Game(True, 1)}.get(playoff_round)

    state = _with_history(desktop.run_screen.state, (W,) * 10, game=12,
                          phase=FootballRunPhase.ELIMINATED, playoffs=Bracket())
    stops = run_stops(state)
    assert [stop.status for stop in stops[-3:]] == [WIN, LOSS, FUTURE]
    assert [stop.label for stop in stops if stop.current] == ["SEMIFINAL"]


def test_every_between_games_screen_labels_only_the_current_stop(desktop) -> None:
    assert _labels(desktop) == ["DRAFT"]  # the coach pick
    _draft_to_shop(desktop)
    assert _labels(desktop) == []  # the shop's season box says WEEK 1 over its dots instead


@pytest.mark.parametrize("game", range(1, 14))
def test_the_tracker_fits_its_place_at_every_stop(desktop, game) -> None:
    state = _with_history(desktop.run_screen.state, (), game=game)
    with text_audit() as records:
        area = draw_run_tracker(_surface(), state, TRACKER_POS)
    assert pygame.Rect(0, 0, 1280, 720).contains(area)
    assert area.right < 1140  # clear of PAUSE
    (_text, rect, container), = records
    assert container.contains(rect)


def test_the_shop_season_box_is_clear_of_the_tip() -> None:
    assert not SEASON_RECT.colliderect(SHOP_TIP_RECT)
