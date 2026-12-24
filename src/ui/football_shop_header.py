"""The shop's header: the SHOP sign (``football_shop_sign.py``), the season box, the rival
box, and the AP box.

Everything here only reads the run and shop states. An ``OpeningStep`` holds back parts of
the season and rival boxes while a new week's shop opens (``football_shop_opening.py``).
"""

from __future__ import annotations

import pygame

from src.engine.football_playoffs import game_label, playoff_round_for_game
from src.engine.football_run_state import FootballGameControllerState, FootballSeasonOutcome
from src.engine.football_shop_models import FootballShopState
from src.ui import pixel
from src.ui.football_ai_team_colors import opponent_colors
from src.ui.football_match_scoreboard import _helmet_sprite
from src.ui.football_ui_kit import (
    ap_amount_width,
    blit_text,
    draw_ap_amount,
    fitting_font,
    narrow_font,
    plain_font,
    record_ap,
)
from src.ui.football_rival_coaches import staff_coaches
from src.ui.football_shop_opening import OpeningStep
from src.ui.football_shop_sign import SIGN_RECT, draw_sign
from src.ui.motion import blit_flipped
from src.ui.run_tracker import draw_season_dots
from src.ui.style import (
    MATCH_GOOD,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_TEXT,
    OPENING_HELMET_FROM,
    RADIUS_12,
    RED_TEXT,
    TEXT_16,
    TEXT_27,
    TEXT_40,
    TURF_BACK_TEXT,
    YELLOW,
)

SUBLINE_RECT = pygame.Rect(20, 75, 176, 20)
SEASON_RECT = pygame.Rect(200, 12, 484, 72)
RIVAL_RECT = pygame.Rect(696, 12, 284, 72)
WALLET_RECT = pygame.Rect(992, 12, 130, 72)
PAUSE_RECT = pygame.Rect(1134, 12, 126, 72)
# Everything the shop's opening changes, shadows included.
OPENING_AREA = SEASON_RECT.union(RIVAL_RECT).inflate(8, 12)


def last_result(state: FootballGameControllerState) -> tuple[str, pygame.Color] | None:
    """The stop before this shop in a few words, and its color; None before week 1."""
    week = state.game_number
    label = game_label(week - 1, padded=False)
    playoff_round = playoff_round_for_game(week - 1)
    if playoff_round is not None:
        game = state.playoffs.human_game(playoff_round) if state.playoffs is not None else None
        if game is None or not game.decided:
            return None
        seed = state.playoffs.human_seed
        won = game.winner_seed == seed
        return (f"{'WON' if won else 'LOST'} {label}  {game.score_for(seed)}-"
                f"{game.score_for(game.opponent_of(seed))}", MATCH_GOOD if won else RED_TEXT)
    game = next((game for game in state.season_history if game.game_number == week - 1), None)
    if game is None:
        return None
    if game.outcome is FootballSeasonOutcome.BYE:
        return f"BYE {label}", MATCH_MUTED
    won = game.outcome is FootballSeasonOutcome.WIN
    return (f"{'WON' if won else 'LOST'} {label}  {game.team_score}-{game.opponent_score}",
            MATCH_GOOD if won else RED_TEXT)


def _draw_season(surface: pygame.Surface, state: FootballGameControllerState,
                 opening: OpeningStep | None = None) -> None:
    pixel.panel(surface, SEASON_RECT)
    font = narrow_font()
    result = last_result(state) or ("NEW SEASON", MATCH_MUTED)
    if opening is None or opening.result:
        blit_text(surface, font, result[0], result[1], SEASON_RECT,
                  topleft=(SEASON_RECT.left + 16, SEASON_RECT.top + 8))
    right = SEASON_RECT.right - 16, SEASON_RECT.top + 8
    left, middle = SEASON_RECT.left + 27, SEASON_RECT.top + 47
    if opening is None or opening.slide >= 1:
        blit_text(surface, font, game_label(state.game_number, padded=False), YELLOW, SEASON_RECT, topright=right)
        draw_season_dots(surface, state, left, middle)
        return
    # The week's name turns over: the last week's squashes flat, then this week's opens.
    week = state.game_number - (1 if opening.slide < 0.5 else 0)
    if week > 0:
        image = font.render(game_label(week, padded=False), True, YELLOW)
        blit_flipped(surface, image, image.get_rect(topright=right).topleft, abs(1 - 2 * opening.slide))
    clip = surface.get_clip()  # before week 1 the marker comes in from the box's edge
    surface.set_clip(SEASON_RECT.inflate(-2 * pixel.DOT, 0).clip(clip))
    draw_season_dots(surface, state, left, middle, slide=opening.slide, last_known=opening.dot)
    surface.set_clip(clip)


def bye_rival_lines(game_number: int) -> tuple[str, str]:
    """The rival box while a Bye Week is pending: "WEEK 07 · BYE WEEK" over the next stop."""
    next_stop = "NEXT: PLAYOFFS" if game_number >= 10 else f"NEXT SHOP: {game_label(game_number + 1)}"
    return f"{game_label(game_number)} · BYE WEEK", next_stop


def _draw_rival(surface: pygame.Surface, state: FootballGameControllerState,
                opening: OpeningStep | None = None) -> None:
    """The rival's helmet and name, or the skipped week over the next stop."""
    card = RIVAL_RECT
    if state.bye_week_pending:
        pixel.panel(surface, card)
        box = card.inflate(-24, 0)
        for line, color, y in zip(bye_rival_lines(state.game_number), (MATCH_TEXT, MATCH_MUTED),
                                  (card.top + 24, card.top + 48)):
            blit_text(surface, fitting_font(line, box.width, TEXT_16), line, color, box, center=(box.centerx, y))
        return
    rival = state.opponent_team
    if rival is None:
        return
    pixel.panel(surface, card)
    coaches = " · ".join(coach.name for coach in staff_coaches(state.opponent_staff))
    colors = opponent_colors(rival)
    helmet = pygame.Rect(card.left + 10, card.top + 8, 68, card.height - 16)
    box = pygame.Rect(helmet.right + 8, card.top, card.right - 10 - helmet.right - 8, card.height)
    if opening is None or opening.helmet > 0:
        clip = surface.get_clip()
        surface.set_clip(card.inflate(-2 * pixel.DOT, 0).clip(clip))
        place = helmet.move(0 if opening is None else round(OPENING_HELMET_FROM * (1 - opening.helmet)), 0)
        sprite = _helmet_sprite(tuple(colors.primary[:3]), 48)
        if sprite is not None:
            surface.blit(sprite, sprite.get_rect(center=place.center))
        else:
            pygame.draw.ellipse(surface, colors.primary, place.inflate(-14, -16))
        surface.set_clip(clip)
    if opening is None or opening.name >= 1:
        _write_rival(surface, rival.name.upper(), box, coaches)
    elif opening.name > 0:
        words = pygame.Surface(card.size, pygame.SRCALPHA)
        _write_rival(words, rival.name.upper(), box.move(-card.left, -card.top), coaches)
        words.set_alpha(round(255 * opening.name))
        surface.blit(words, card)


def _write_rival(surface: pygame.Surface, name: str, box: pygame.Rect, coaches: str = "") -> None:
    """The rival's name over its two coaches; pointing at the box tells what they do."""
    blit_text(surface, narrow_font(), "NEXT OPPONENT", MATCH_MUTED, box, topleft=(box.left, box.top + 6))
    blit_text(surface, fitting_font(name, box.width, TEXT_27, TEXT_16), name, MATCH_TEXT, box,
              midleft=(box.left, box.top + 37))
    if coaches:
        blit_text(surface, narrow_font(), coaches, YELLOW, box, midleft=(box.left, box.top + 59))


def draw_ap_box(surface: pygame.Surface, box: pygame.Rect, amount: int, bonus: int) -> pygame.Rect:
    """The AP box: the whistle, the amount, and AP, at the biggest size that keeps clear of
    the frame; ``bonus`` next-shop AP (Sponsors) adds its line underneath. Returns the
    area everything was drawn in."""
    pixel.shadow(surface, box)
    pixel.rect(surface, MATCH_PANEL_DEEP, box, border_radius=RADIUS_12)
    room = box.inflate(-16, -8)
    whistle, unit_font, number = pixel.icon("whistle"), plain_font(TEXT_16), str(amount)
    for size in (TEXT_40, TEXT_27, TEXT_16):
        font = plain_font(size)
        for icon_gap, unit_gap in ((6, 4), (2, 2)):
            width = (whistle.get_width() + icon_gap + font.size(number)[0] + unit_gap
                     + unit_font.size("AP")[0])
            if width <= room.width and (not bonus or size != TEXT_40):
                break
        else:
            continue
        break
    middle = room.centery - (10 if bonus else 0)
    left = room.centerx - width // 2
    mark = whistle.get_rect(midleft=(left, middle))
    surface.blit(whistle, mark)
    value = blit_text(surface, font, number, YELLOW, room, midleft=(mark.right + icon_gap, middle + 1))
    unit = blit_text(surface, unit_font, "AP", YELLOW, room,
                     bottomleft=(value.right + unit_gap, value.bottom - (5 if size == TEXT_40 else 2)))
    record_ap(f"{number} AP", mark, value.union(unit))
    drawn = mark.unionall([value, unit])
    if bonus:
        small = narrow_font()
        line = f"+{bonus} AP NEXT SHOP"
        if ap_amount_width(small, line, scale=1) > room.width:
            line = f"+{bonus} NEXT SHOP"
        drawn.union_ip(draw_ap_amount(surface, small, line, MATCH_GOOD, room, scale=1,
                                      center=(room.centerx, room.bottom - 9)))
    return drawn


def draw_shop_header(surface: pygame.Surface, shop: FootballShopState,
                     state: FootballGameControllerState | None, *, ball: int | None = None,
                     opening: OpeningStep | None = None) -> None:
    """``ball`` is how far into a flight the sign's ball is; ``opening`` what a new week's
    shop shows so far."""
    draw_sign(surface, ball)  # first: the ball leaves behind the season box
    label = f"{game_label(shop.game_number, padded=False)} · DAY {shop.day}"
    blit_text(surface, narrow_font(), label, TURF_BACK_TEXT, SUBLINE_RECT, topleft=SUBLINE_RECT.topleft)
    if state is not None:
        _draw_season(surface, state, opening)
        _draw_rival(surface, state, opening)
    draw_ap_box(surface, WALLET_RECT, shop.remaining_ap, 0 if shop.is_last_shop else shop.future_shop_ap_bonus)


def paint_pause(surface: pygame.Surface, button, hovered: bool, pressed: bool) -> None:
    """The shop's tall PAUSE button, with its key under the word."""
    if button.focused:
        pixel.focus_ring(surface, button.rect)
    face = pixel.button_face(surface, button.rect, button.job, lit=hovered, pressed=pressed)
    blit_text(surface, plain_font(TEXT_16), "PAUSE", MATCH_TEXT, face, center=(face.centerx, face.top + 19))
    blit_text(surface, narrow_font(), "ESC", MATCH_TEXT, face, center=(face.centerx, face.bottom - 17))


__all__ = ["OPENING_AREA", "PAUSE_RECT", "RIVAL_RECT", "SEASON_RECT", "SIGN_RECT", "WALLET_RECT", "bye_rival_lines",
           "draw_ap_box", "draw_shop_header", "last_result", "paint_pause"]
