"""Stadium scoreboard: badges, scores, clock, situation, and opponent hand counts."""

from __future__ import annotations

import logging
from functools import lru_cache

import pygame

from src.ui import pixel
from src.ui.style import (
    RED_DK,
    YELLOW,
    SCOREBOARD_OPPONENT_FOOTBALL,
    SCOREBOARD_TEAM_FOOTBALL,
    RADIUS_1,
    RADIUS_2,
    STROKE_1,
    TEXT_13,
    TEXT_16,
    TEXT_20,
    TEXT_46,
    TEXT_56,
    TEXT_66,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_EDGE_SOFT,
    MATCH_TEXT,
)
from src.engine.football import FootballMatchState
from src.engine.football_enums import FootballAwaitedAction, FootballTeamSide
from src.engine.football_playoffs import game_label
from src.ui.football_ai_team_colors import NEUTRAL_OPPONENT, OpponentColors
from src.engine.football_match_flow import overtime_possession_number
from src.ui.football_match_events import whole_yards
from src.ui.football_match_replay import period_label
from src.ui.football_ui_kit import fitted, blit_text, fitting_font, match_font, mix, plain_font
from src.ui.team_colors import team_colors
from src.ui.theme import Theme, readable_ink

_LOG = logging.getLogger(__name__)

SCOREBOARD_HEIGHT = 96
CENTER_WIDTH = 368  # the clock panel and its gaps
SCORE_SIZE = TEXT_66  # the mockup's 3x scores, doubled
CLOCK_SIZE = TEXT_56  # 5x: the 6x clock would run under PAUSE [ESC]
PAUSE_LEFT = 640 + 88  # where the clock panel's PAUSE [ESC] starts (football_match_layout)


@lru_cache(maxsize=8)
def _helmet_sprite(rgb: tuple[int, int, int], height: int) -> pygame.Surface | None:
    try:
        from src.ui.main_menu_art import _tinted_helmet

        sprite = _tinted_helmet(rgb)
    except (OSError, pygame.error, ValueError) as error:
        _LOG.warning("Could not load scoreboard helmet artwork: %s", error)
        return None
    bounds = sprite.get_bounding_rect()
    sprite = sprite.subsurface(bounds).copy()
    width = max(1, round(sprite.get_width() * height / sprite.get_height()))
    return pygame.transform.smoothscale(sprite, (width, height))


def ball_spot_text(match: FootballMatchState) -> str:
    position = match.offense_field_position
    if abs(position - 50) < 0.5:
        return "BALL ON 50"
    if position < 50:
        return f"BALL ON OWN {whole_yards(position)}"
    return f"BALL ON OPP {max(1, whole_yards(100 - position))}"


CONVERSION_TEXT = "EXTRA POINT / 2-PT"


def is_conversion(match: FootballMatchState) -> bool:
    return (
        match.conversion_team is not None
        or match.awaited_action is FootballAwaitedAction.CONVERSION
    )


def down_text(match: FootballMatchState) -> str:
    if is_conversion(match):
        return CONVERSION_TEXT
    suffix = {1: "ST", 2: "ND", 3: "RD", 4: "TH"}[match.down]
    goal_to_go = match.offense_field_position + match.yards_to_go >= 99.95
    distance = "GOAL" if goal_to_go else (
        f"{whole_yards(match.yards_to_go)}" if match.yards_to_go >= 1 else "INCHES"
    )
    return f"{match.down}{suffix} & {distance}"


COIN_TOSS_TEXT = "COIN TOSS"


def clock_text(seconds: int) -> str:
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def draw_football_icon(
    surface: pygame.Surface, center: tuple[int, int], width: int, color: pygame.Color
) -> None:
    """The pixel football; ``width`` picks a whole-number scale (15 dots wide)."""
    pixel.draw_football(surface, center, color, max(1, -(-width // 15)))


def draw_card_back(
    surface: pygame.Surface, rect: pygame.Rect, fill: pygame.Color, edge: pygame.Color
) -> None:
    pixel.rect(surface, fill, rect, border_radius=RADIUS_2)
    pixel.rect(surface, edge, rect, STROKE_1, border_radius=RADIUS_2)
    inner = rect.inflate(-4, -4)
    if inner.width > 2 and inner.height > 2:
        pixel.rect(surface, mix(fill, edge, 0.45), inner, STROKE_1, border_radius=RADIUS_1)


def draw_scoreboard(
    surface: pygame.Surface,
    rect: pygame.Rect,
    match: FootballMatchState,
    theme: Theme,
    *,
    game_number: int,
    wins: int,
    losses: int,
    kickoff_next: bool = False,
    opponent: OpponentColors = NEUTRAL_OPPONENT,
) -> pygame.Rect:
    """Draw everything except the PAUSE button; returns the opponent hand-count area."""
    # Three panels: ours in the team color, the clock, and the rival's in red. The
    # rail along a team's panel glows brighter while it has the ball.
    ours = pygame.Rect(rect.left, rect.top, (rect.width - CENTER_WIDTH) // 2 - 4, rect.height)
    theirs = ours.copy()
    theirs.right = rect.right
    for side, box, accent, border in (
        (FootballTeamSide.TEAM_A, ours, theme.primary_accent, None),
        (FootballTeamSide.TEAM_B, theirs, opponent.accent, RED_DK),
    ):
        inside = pixel.panel(surface, box, border=border)
        color = accent if match.possession is side else mix(accent, MATCH_PANEL, 0.55)
        pygame.draw.rect(surface, color, (inside.left, inside.bottom - 4, inside.width, 4))

    _draw_team_block(surface, rect, match, theme)
    opponent_hand = _draw_opponent_block(surface, rect, match, opponent)
    _draw_center(surface, rect, match, game_number, wins, losses, kickoff_next)
    return opponent_hand


def _draw_team_block(
    surface: pygame.Surface, rect: pygame.Rect, match: FootballMatchState, theme: Theme
) -> None:
    badge = pygame.Rect(rect.left + 14, rect.top + 13, 64, 64)
    pixel.bevel(surface, badge, theme.primary, theme.primary_accent, edge=2,
                high=mix(theme.primary, pygame.Color("white"), 0.3), low=mix(theme.primary, MATCH_INK, 0.35))
    initial = (match.team_a.team_name.strip()[:1] or "?").upper()
    ink = readable_ink(theme.primary)
    letter = plain_font(TEXT_46).render(initial, True, ink)
    surface.blit(letter, letter.get_rect(center=(badge.centerx, badge.centery + 1)))

    name_left = badge.right + 14
    name_width = rect.width // 2 - 190 - (name_left - rect.left)
    name_font = plain_font(TEXT_20)
    name_font, name = fitted(name_font, match.team_a.team_name.upper(), max(40, name_width))
    block = pygame.Rect(rect.left, rect.top, rect.width // 2 - 180, rect.height)
    blit_text(surface, name_font, name, team_colors(theme.primary).light, block,
              topleft=(name_left, rect.top + 10))
    score_font = plain_font(SCORE_SIZE)
    score = blit_text(surface, score_font, str(match.team_a_score), MATCH_TEXT, block,
                      topleft=(name_left - 2, rect.top + 30))
    if match.possession is FootballTeamSide.TEAM_A:
        draw_football_icon(
            surface,
            (score.right + 22, rect.top + 60),
            22,
            pygame.Color(SCOREBOARD_TEAM_FOOTBALL),
        )


def _draw_opponent_block(
    surface: pygame.Surface, rect: pygame.Rect, match: FootballMatchState,
    opponent: OpponentColors = NEUTRAL_OPPONENT,
) -> pygame.Rect:
    helmet_box = pygame.Rect(rect.right - 14 - 72, rect.top + 12, 72, 66)
    sprite = _helmet_sprite(tuple(opponent.primary[:3]), 60)
    if sprite is not None:
        # The menu helmet faces right; mirror it to face our team across the board.
        sprite = pygame.transform.flip(sprite, True, False)
        surface.blit(sprite, sprite.get_rect(center=helmet_box.center))
    else:
        pygame.draw.ellipse(surface, opponent.primary, helmet_box.inflate(-8, -6))

    right = helmet_box.left - 14
    name_font = plain_font(TEXT_20)
    name_width = rect.width // 2 - 190 - (rect.right - right)
    name_font, name = fitted(name_font, match.team_b.team_name.upper(), max(40, name_width))
    block = pygame.Rect(rect.centerx + 180, rect.top, rect.right - rect.centerx - 180, rect.height)
    blit_text(surface, name_font, name, team_colors(opponent.primary).light, block,
              topright=(right, rect.top + 10))
    score_font = plain_font(SCORE_SIZE)
    score_rect = blit_text(surface, score_font, str(match.team_b_score), MATCH_TEXT, block,
                           topright=(right + 2, rect.top + 30))
    cursor = score_rect.left - 16
    if match.possession is FootballTeamSide.TEAM_B:
        draw_football_icon(surface, (cursor - 11, rect.top + 60), 22, pygame.Color(SCOREBOARD_OPPONENT_FOOTBALL))
        cursor -= 34
    return draw_opponent_hand(surface, match, right_edge=cursor, center_y=rect.top + 60,
                              colors=opponent)


def opponent_hand_counts(match: FootballMatchState) -> tuple[int, int]:
    offense = match.team_b_offense_deck
    defense = match.team_b_defense_deck
    return (
        len(offense.hand) if offense is not None else 0,
        len(defense.hand) if defense is not None else 0,
    )


def draw_opponent_hand(
    surface: pygame.Surface, match: FootballMatchState, *, right_edge: int, center_y: int,
    colors: OpponentColors = NEUTRAL_OPPONENT,
) -> pygame.Rect:
    """Face-down backs with counts only; the AI's card identities never render."""
    offense_count, defense_count = opponent_hand_counts(match)
    label_font = match_font(TEXT_13)
    groups = (("DEF", defense_count), ("OFF", offense_count))
    x = right_edge
    left = right_edge
    for label, count in groups:
        text = f"{label} ×{count}"
        x -= label_font.size(text)[0]
        blit_text(surface, label_font, text, MATCH_MUTED, surface.get_rect(), midleft=(x, center_y))
        shown = min(count, 5)
        x -= 6 + 8 * max(0, shown - 1) + 12
        for index in range(shown):
            back = pygame.Rect(x + index * 8, center_y - 9, 12, 18)
            draw_card_back(surface, back, colors.dark, colors.accent)
        if not shown:
            empty = pygame.Rect(x, center_y - 9, 12, 18)
            pixel.rect(surface, MATCH_PANEL_EDGE_SOFT, empty, STROKE_1, border_radius=RADIUS_2)
        x -= 14
        left = x
    return pygame.Rect(left, center_y - 10, right_edge - left, 20)


def _draw_center(
    surface: pygame.Surface,
    rect: pygame.Rect,
    match: FootballMatchState,
    game_number: int,
    wins: int,
    losses: int,
    kickoff_next: bool = False,
) -> None:
    center = pygame.Rect(0, 0, CENTER_WIDTH - 8, rect.height)
    center.midtop = rect.midtop
    pixel.panel(surface, center, fill=MATCH_PANEL_DEEP, border=MATCH_PANEL_EDGE)
    # Overtime has no clock: the round ("OT1") and whose drive it is instead.
    overtime = match.period >= 3
    big = f"OT{match.period - 2}" if overtime else clock_text(match.game_clock_seconds)
    clock_box = pygame.Rect(center.left, center.top, PAUSE_LEFT - center.left, 56)
    blit_text(surface, plain_font(CLOCK_SIZE), big, YELLOW, clock_box,
              midtop=(min(rect.centerx, clock_box.right - 6 - plain_font(CLOCK_SIZE).size(big)[0] // 2),
                      rect.top + 6))
    label = period_label(match.period)
    if overtime:
        number = overtime_possession_number(match)
        label = f"{('1ST', '2ND')[number - 1]} POSSESSION" if number else COIN_TOSS_TEXT
    if match.status.value == "completed":
        situation = "FINAL"
    elif match.awaited_action in (
        FootballAwaitedAction.COIN_TOSS, FootballAwaitedAction.TOSS_CHOICE,
    ) or (overtime and overtime_possession_number(match) is None):
        situation = COIN_TOSS_TEXT
        label = "OVERTIME" if overtime else period_label(match.period)
    elif kickoff_next:
        team = match.team_a.team_name if match.possession is FootballTeamSide.TEAM_A else match.team_b.team_name
        situation = f"KICKOFF NEXT · {team.upper()} KICKS"
    elif is_conversion(match):
        team = match.team_a.team_name if match.possession is FootballTeamSide.TEAM_A else match.team_b.team_name
        situation = f"{CONVERSION_TEXT} · {team.upper()}"
    else:
        situation = f"{down_text(match)} · {ball_spot_text(match)}"
    situation_font = fitting_font(situation, center.width - 16, TEXT_16)
    situation_font, situation = fitted(situation_font, situation, center.width - 16)
    blit_text(surface, situation_font, situation, MATCH_TEXT, center, midtop=(rect.centerx, rect.top + 52))
    meta = f"{label} · {game_label(game_number)} · RECORD {wins}-{losses}"
    meta_font = fitting_font(meta, center.width - 16, TEXT_16)
    blit_text(surface, meta_font, meta, MATCH_MUTED, center, midtop=(rect.centerx, rect.top + 72))
