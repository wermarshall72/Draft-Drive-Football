"""The run tracker: a row of dots for the whole run, with the current stop labeled.

Draft, ten weeks, and three playoff rounds (the last is the title game). It reads
only the controller's state: wins are green, losses red, a skipped Bye Week a gray
dash, and stops still to come are hollow.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from src.engine.football_playoffs import FootballPlayoffRound, game_label
from src.engine.football_run_state import (
    FootballGameControllerState,
    FootballRunPhase,
    FootballSeasonOutcome,
)
from src.ui import pixel
from src.ui.football_ui_kit import blit_text, plain_font
from src.ui.style import (
    BG1,
    DIM,
    GREEN,
    INK,
    MUTED,
    RED,
    TEXT_12,
    TRACKER_DOT,
    TRACKER_GROUP_GAP,
    TRACKER_STEP,
    WHITE,
    YELLOW,
)

WEEKS = 10
DONE, WIN, LOSS, BYE, FUTURE = "done", "win", "loss", "bye", "future"
DRAFT_LABEL = "DRAFT"
TITLE_LABEL = FootballPlayoffRound.CHAMPIONSHIP.name


@dataclass(frozen=True)
class Stop:
    label: str
    status: str
    current: bool


def run_stops(state: FootballGameControllerState) -> tuple[Stop, ...]:
    """The run's fourteen stops in order, as the state stands now."""
    drafting = state.phase in (FootballRunPhase.COACH_DRAFT, FootballRunPhase.PLAYER_DRAFT)
    here = 0 if drafting else state.game_number
    outcomes = {game.game_number: game.outcome for game in state.season_history}
    words = {FootballSeasonOutcome.WIN: WIN, FootballSeasonOutcome.LOSS: LOSS,
             FootballSeasonOutcome.BYE: BYE}
    stops = [Stop(DRAFT_LABEL, FUTURE if drafting else DONE, here == 0)]
    for week in range(1, WEEKS + 1):
        status = BYE if week in state.skipped_games else words.get(outcomes.get(week), FUTURE)
        stops.append(Stop(f"WK {week}", status, here == week))
    for index, playoff_round in enumerate(FootballPlayoffRound, start=WEEKS + 1):
        status = FUTURE
        game = state.playoffs.human_game(playoff_round) if state.playoffs is not None else None
        if game is not None and game.decided:
            status = WIN if game.winner_seed == state.playoffs.human_seed else LOSS
        stops.append(Stop(game_label(index), status, here == index))
    return tuple(stops)


def _centers() -> list[int]:
    """Each dot's center, from the tracker's left edge; a gap splits its three parts."""
    centers, x = [], TRACKER_STEP // 2
    for index in range(1 + WEEKS + len(FootballPlayoffRound)):
        if index in (1, 1 + WEEKS):
            x += TRACKER_GROUP_GAP
        centers.append(x)
        x += TRACKER_STEP
    return centers


TRACKER_SIZE = (_centers()[-1] + TRACKER_STEP // 2, 42)


def draw_run_tracker(surface: pygame.Surface, state: FootballGameControllerState,
                     topleft: tuple[int, int]) -> pygame.Rect:
    """Draw the dots and the current stop's label under its dot; returns the area."""
    area = pygame.Rect(topleft, TRACKER_SIZE)
    middle = area.top + 12
    centers = [area.left + x for x in _centers()]
    pygame.draw.rect(surface, DIM, (centers[0], middle - 1, centers[-1] - centers[0], 2))
    for stop, x in zip(run_stops(state), centers):
        title = stop.label == TITLE_LABEL
        size = TRACKER_DOT + 4 if title else TRACKER_DOT
        box = pygame.Rect(0, 0, size, size)
        box.center = (x, middle)
        if stop.current:
            pixel.rect(surface, INK, box.inflate(12, 12))
            pixel.rect(surface, YELLOW, box.inflate(8, 8), 2)
        else:
            pygame.draw.rect(surface, INK, box.inflate(4, 4))
        if stop.status == FUTURE:
            pygame.draw.rect(surface, BG1, box)
            pygame.draw.rect(surface, WHITE if stop.current else YELLOW if title else DIM, box, 2)
        elif stop.status == BYE:
            pygame.draw.rect(surface, BG1, box)
            pygame.draw.rect(surface, MUTED, (box.left, box.centery - 2, box.width, 4))
        else:
            color = {WIN: GREEN, LOSS: RED}.get(stop.status, MUTED)
            pygame.draw.rect(surface, color, box)
        if stop.current:
            font = plain_font(TEXT_12)
            width = font.size(stop.label)[0]
            left = max(area.left, min(x - width // 2, area.right - width))
            blit_text(surface, font, stop.label, YELLOW, area, topleft=(left, middle + 12))
    return area


__all__ = ["Stop", "TRACKER_SIZE", "draw_run_tracker", "run_stops"]
