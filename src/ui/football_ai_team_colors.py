"""Display colors for a local AI team, from its catalog color ids.

Without a team (a legacy state or a test fixture) the AI keeps the neutral
steel uniform. ``accent`` is the primary nudged to stay visible on the navy
panels (rails, markers, swatch edges); ``primary`` tints the helmet and fills
the end zone; ``dark`` fills card backs.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from src.ui import pixel
from src.ui.style import (
    OPPONENT_DARK,
    OPPONENT_TEAM_CHIP,
    RADIUS_3,
    STROKE_1,
    MATCH_OPPONENT,
    MATCH_OPPONENT_DARK,
)
from src.engine.football_ai_teams import FootballAITeam
from src.profile import COLOR_BY_ID
from src.ui.football_ui_kit import mix, team_accent


@dataclass(frozen=True)
class OpponentColors:
    primary: pygame.Color
    secondary: pygame.Color
    accent: pygame.Color
    dark: pygame.Color


NEUTRAL_OPPONENT = OpponentColors(
    primary=pygame.Color(MATCH_OPPONENT),
    secondary=pygame.Color(MATCH_OPPONENT_DARK),
    accent=pygame.Color(MATCH_OPPONENT),
    dark=pygame.Color(MATCH_OPPONENT_DARK),
)


def opponent_colors(team: FootballAITeam | None) -> OpponentColors:
    if team is None:
        return NEUTRAL_OPPONENT
    primary = pygame.Color(COLOR_BY_ID[team.primary_color_id].hex_value)
    secondary = pygame.Color(COLOR_BY_ID[team.secondary_color_id].hex_value)
    return OpponentColors(
        primary=primary,
        secondary=secondary,
        accent=team_accent(primary),
        dark=mix(primary, pygame.Color(OPPONENT_DARK), 0.55),
    )


def draw_team_chip(
    surface: pygame.Surface, rect: pygame.Rect, colors: OpponentColors
) -> None:
    """A small two-color swatch: primary on the left half, secondary on the right."""
    pixel.rect(surface, colors.primary, rect, border_radius=RADIUS_3)
    half = pygame.Rect(rect.centerx, rect.top, rect.right - rect.centerx, rect.height)
    pixel.rect(surface, colors.secondary, half,
                     border_top_right_radius=RADIUS_3, border_bottom_right_radius=RADIUS_3)
    pixel.rect(surface, mix(colors.accent, pygame.Color(OPPONENT_TEAM_CHIP), 0.4), rect, STROKE_1,
                     border_radius=RADIUS_3)
