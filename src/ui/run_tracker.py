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
    BUTTON_ROLES,
    DIM,
    GREEN,
    INK,
    MUTED,
    PANEL_EDGE,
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
        skipped = week in state.skipped_games or (state.bye_week_pending and week == here)
        status = BYE if skipped else words.get(outcomes.get(week), FUTURE)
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
    step, gap = TRACKER_STEP, TRACKER_GROUP_GAP
    centers, x = [], step // 2
    for index in range(1 + WEEKS + len(FootballPlayoffRound)):
        if index in (1, 1 + WEEKS):
            x += gap
        centers.append(x)
        x += step
    return centers


TRACKER_SIZE = (_centers()[-1] + TRACKER_STEP // 2, 42)


def draw_run_tracker(surface: pygame.Surface, state: FootballGameControllerState,
                     topleft: tuple[int, int]) -> pygame.Rect:
    """Draw the dots and the current stop's label under its dot; returns the area."""
    area = pygame.Rect(topleft, TRACKER_SIZE)
    middle = area.top + 12
    centers = [area.left + x for x in _centers()]
    dot = TRACKER_DOT
    pygame.draw.rect(surface, DIM, (centers[0], middle - 1, centers[-1] - centers[0], 2))
    for stop, x in zip(run_stops(state), centers):
        title = stop.label == TITLE_LABEL
        size = dot + 4 if title else dot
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


SEASON_STEP = 35  # between two dots of the shop's season box


def draw_season_dots(surface: pygame.Surface, state: FootballGameControllerState,
                     left: int, middle: int, *, slide: float = 1.0,
                     last_known: bool = True) -> tuple[pygame.Rect, ...]:
    """The shop's row: the ten weeks and three playoff rounds from ``left``. This week is
    the big yellow one (gray with a Bye Week pending), the one before it is ringed in
    white, and stops still to come are dark. While a new week's shop opens the yellow
    marker ``slide``s here from the stop before (0 to 1), whose dot has its color once
    its result is ``last_known``."""
    stops = run_stops(state)[1:]
    here = next((index for index, stop in enumerate(stops) if stop.current), 0)
    xs = [left + index * SEASON_STEP + (10 if index >= WEEKS else 0) for index in range(len(stops))]
    for first, second in zip(xs, xs[1:]):
        surface.fill(PANEL_EDGE, (first + 5, middle - 1, second - first - 10, 2))
    rects = []
    moving = slide < 1
    if moving:
        start = xs[here - 1] if here else xs[0] - SEASON_STEP
        marker = pygame.Rect(0, 0, 22, 22)
        marker.center = (round(start + (xs[here] - start) * slide), middle)
    for index, (stop, x) in enumerate(zip(stops, xs)):
        box = pygame.Rect(0, 0, *((22, 22) if index == here else (14, 14)))
        box.center = (x, middle)
        color = {WIN: BUTTON_ROLES["go"], LOSS: RED, BYE: MUTED}.get(stop.status, BG1)
        rects.append(box)
        if moving and index == here:
            pygame.draw.rect(surface, BG1, box.inflate(-8, -8))
            continue
        if index == here and stop.status != BYE:
            color = YELLOW
        if index == here - 1:
            if moving and not last_known:
                color = BG1
            elif not moving:
                pygame.draw.rect(surface, WHITE, box.inflate(6, 6), 2)
        pygame.draw.rect(surface, color, box)
    if moving:
        pygame.draw.rect(surface, YELLOW, marker)
        if here and last_known:  # the result shows on the marker until it leaves
            color = {WIN: BUTTON_ROLES["go"], LOSS: RED, BYE: MUTED}.get(stops[here - 1].status, BG1)
            pygame.draw.rect(surface, color, rects[here - 1])
    return tuple(rects)


__all__ = ["Stop", "TRACKER_SIZE", "draw_run_tracker", "draw_season_dots", "run_stops"]
