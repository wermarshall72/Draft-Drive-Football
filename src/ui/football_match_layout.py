"""Match-screen layout: the fixed rectangles every match panel is drawn in, and the decision
callbacks."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pygame

from src.ui.style import MATCH_GAP, MATCH_MARGIN
from src.engine.football_enums import (
    FootballCoinTossAction,
    FootballConversionAction,
    FootballFourthDownAction,
)
from src.ui.football_match_field import FIELD_HEIGHT
from src.ui.football_match_outcome import STRIP_HEIGHT
from src.ui.football_match_scoreboard import SCOREBOARD_HEIGHT

# The match mockup's grid doubled (docs/mockups/retro/match_8bit_mockup.png): the
# scoreboard, the field, the outcome strip, then the hands between the two decks.
SCOREBOARD_RECT = pygame.Rect(MATCH_MARGIN, 8, 1280 - MATCH_MARGIN * 2, SCOREBOARD_HEIGHT)
FIELD_RECT = pygame.Rect(MATCH_MARGIN, SCOREBOARD_RECT.bottom + MATCH_GAP + 2, 1280 - MATCH_MARGIN * 2,
                         FIELD_HEIGHT)
STRIP_RECT = pygame.Rect(MATCH_MARGIN, FIELD_RECT.bottom + MATCH_GAP + 2, 1280 - MATCH_MARGIN * 2,
                         STRIP_HEIGHT)
BOTTOM_TOP = STRIP_RECT.bottom + MATCH_GAP + 4
BOTTOM_HEIGHT = 720 - 8 - BOTTOM_TOP
PILES_WIDTH = 196  # a deck panel: OFFENSE DECK in the 5x7 font beside its icon
LEFT_PILES_RECT = pygame.Rect(MATCH_MARGIN, BOTTOM_TOP, PILES_WIDTH, BOTTOM_HEIGHT)
RIGHT_PILES_RECT = pygame.Rect(1280 - MATCH_MARGIN - PILES_WIDTH, BOTTOM_TOP, PILES_WIDTH, BOTTOM_HEIGHT)
HAND_RECT = pygame.Rect(LEFT_PILES_RECT.right + MATCH_GAP, BOTTOM_TOP,
                        RIGHT_PILES_RECT.left - LEFT_PILES_RECT.right - 2 * MATCH_GAP, BOTTOM_HEIGHT)
PAUSE_RECT = pygame.Rect(SCOREBOARD_RECT.centerx + 88, SCOREBOARD_RECT.top + 8, 84, 26)
# Every perk the human's roster carries, in the team block between the score and the
# clock panel: offense chips on the top row, defense chips below.
PERK_TRAY_RECT = pygame.Rect(SCOREBOARD_RECT.left + 192, SCOREBOARD_RECT.top + 33, 250, 48)
# The rival's coaches, over its hand counts and left of the widest score and its football.
RIVAL_COACHES_RECT = pygame.Rect(SCOREBOARD_RECT.right - 424, SCOREBOARD_RECT.top + 33, 246, 22)
# The tray's hover tooltip and click popup sit just under the scoreboard, over the field.
PERK_OVERLAY_TOP = SCOREBOARD_RECT.bottom + 4
PERK_CHIP_VARIANT = "perk-chip"
BADGE_RULES_TOP = STRIP_RECT.bottom + 4  # a badge's rules hang under it, clear of the field


@dataclass(frozen=True)
class MatchActions:
    play_card: Callable[[str], None]
    fallback: Callable[[bool], None]
    fourth_down: Callable[[FootballFourthDownAction], None]
    conversion: Callable[[FootballConversionAction, str | None], None]
    challenge: Callable[[bool], None]
    challenge_touchdown: Callable[[], None]
    return_to_menu: Callable[[], None]
    quit_run: Callable[[], None]
    early_kick: Callable[[FootballFourthDownAction], None] = lambda _action: None
    coin_toss: Callable[[FootballCoinTossAction], None] = lambda _call: None
    toss_choice: Callable[[FootballCoinTossAction], None] = lambda _choice: None
