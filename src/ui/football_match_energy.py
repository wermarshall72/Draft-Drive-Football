"""Your players' energy in the match UI (docs/card-energy-redesign-proposal.md §2).

Only the human's own players are shown: the rival's energy never appears on a
card or in the Depth Chart (its defenders' energy would reveal its past calls).
Cards draw each player's 4-segment bar (``football_card_faces``); this module
gives the hand tooltip's line and the in-match Depth Chart row.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Iterable

import pygame

from src.engine.football import FootballMatchState
from src.engine.football_enums import FootballBonusCardAction, FootballPosition, FootballTeamSide
from src.engine.football_fatigue import (
    bars_text,
    energy_label,
    is_fresh,
    player_power_kept,
    team_energy,
)
from src.ui.football_card_faces import draw_energy_bar
from src.ui.style import (
    FRESH_GREEN,
    TIRED_ORANGE,
    TEXT_11,
)
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.football_ui_kit import blit_text, plain_font

HUMAN_SIDE = FootballTeamSide.TEAM_A
LABEL_COLORS = {"FRESH": FRESH_GREEN, "TIRED": TIRED_ORANGE}


def human_energy(match: FootballMatchState) -> dict[FootballPosition, float]:
    return team_energy(match, HUMAN_SIDE)


def refill_flash_start(match: FootballMatchState) -> dict[FootballPosition, float]:
    """When the newest event is a bonus card (either team's: every bonus card
    gives both teams a bar), each of the human's positions it gave bars back,
    with its bars before; else empty."""
    events = match.match_events
    if not events:
        return {}
    last = events[-1]
    if not isinstance(last.action, FootballBonusCardAction):
        return {}
    before = team_energy(replace(match, match_events=events[:-1]), HUMAN_SIDE)
    after = human_energy(match)
    return {position: before[position] for position in after if after[position] > before[position]}


def tooltip_energy_line(match: FootballMatchState, positions: Iterable[FootballPosition]) -> str | None:
    """'QB 2 bars: 50% power' for the contributor keeping the least power, when
    anyone has lost energy; None when both are fresh."""
    ordered = tuple(positions)
    energy = human_energy(match)
    if all(is_fresh(energy[position]) for position in ordered):
        return None
    position = min(
        ordered,
        key=lambda item: (player_power_kept(match, HUMAN_SIDE, item), ordered.index(item)),
    )
    kept = round(player_power_kept(match, HUMAN_SIDE, position) * 100)
    return f"{POSITION_SHORT[position]} {bars_text(energy[position])}: {kept}% power"


def draw_energy_row(surface: pygame.Surface, row: pygame.Rect, bars: float) -> None:
    """The in-match Depth Chart's right-aligned bar, with FRESH or TIRED beside it."""
    label = energy_label(bars)
    right = row.right
    if label:
        text = blit_text(surface, plain_font(TEXT_11), label, LABEL_COLORS[label], row,
                         midright=(row.right, row.centery))
        right = text.left - 6
    draw_energy_bar(surface, pygame.Rect(right - 44, row.centery - 4, 44, 8), bars)
