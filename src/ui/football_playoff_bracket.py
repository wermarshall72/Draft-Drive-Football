"""Full-screen eight-team playoff bracket, in the retro kit.

Columns on the 1280x720 logical surface: quarterfinals (four games), semifinals
(two), championship (one), and the champion slot, titled on the board's strip. The
human team's rows carry the team color; its next game has the yellow frame and a
NEXT tag. Undecided slots read TBD. Every team name is whole: a long one takes up to
three narrow lines and its game box grows around the same center. The footer holds
one raised main button: the next playoff shop, or Return to Main Menu once the run
has ended.
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from src.engine.football_playoffs import (
    FootballPlayoffBracketState,
    FootballPlayoffGame,
    FootballPlayoffRound,
)
from src.ui import pixel
from src.ui.football_ai_team_colors import draw_team_chip, opponent_colors
from src.ui.football_ui_kit import (
    CARD_STRIP,
    fitted,
    fit_wrapped,
    blit_text,
    main_button,
    match_font,
    plain_font,
    night_field,
    team_accent,
)
from src.ui.style import (
    TROPHY_GOLD_DARK,
    TROPHY_GOLD_LIGHT,
    YEL_DK,
    MATCH_FOCUS,
    MATCH_GOLD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    DIM,
    STROKE_2,
    TEXT_11,
    TEXT_12,
    TEXT_13,
    TEXT_15,
    TEXT_17,
    TEXT_27,
    TEXT_30,
)
from src.ui.theme import Theme
from src.ui.widgets import Button

HEADER = pygame.Rect(20, 16, 1240, 52)
BOARD = pygame.Rect(20, 80, 1240, 562)
FOOTER = pygame.Rect(20, 654, 1240, 48)
PRIMARY_RECT = pygame.Rect(0, 0, 380, 48)
PRIMARY_RECT.midtop = (FOOTER.centerx, FOOTER.top)
PAUSE_RECT = pygame.Rect(HEADER.right - 120, HEADER.top, 120, 36)

COLUMN_WIDTH = 276
COLUMN_LEFTS = (44, 354, 664, 974)
CHAMPION_WIDTH = 242
COLUMN_TOP = BOARD.top + CARD_STRIP + 24
COLUMN_HEIGHT = BOARD.bottom - 18 - COLUMN_TOP
ROW_HEIGHT = 34
GAME_HEIGHT = ROW_HEIGHT * 2 + 2
NAME_LINES = 3  # a long name's most narrow lines
LINE_HEIGHT = 17  # the narrow font's line
TALL_ROW = NAME_LINES * LINE_HEIGHT + 10
MAX_GAME_HEIGHT = TALL_ROW + ROW_HEIGHT + 2  # a game with the longest name in one row

ROUND_TITLES = {
    FootballPlayoffRound.QUARTERFINAL: "QUARTERFINALS",
    FootballPlayoffRound.SEMIFINAL: "SEMIFINALS",
    FootballPlayoffRound.CHAMPIONSHIP: "CHAMPIONSHIP",
}
SHOP_LABELS = {
    FootballPlayoffRound.QUARTERFINAL: "OPEN QUARTERFINAL SHOP",
    FootballPlayoffRound.SEMIFINAL: "OPEN SEMIFINAL SHOP",
    FootballPlayoffRound.CHAMPIONSHIP: "OPEN CHAMPIONSHIP SHOP",
}
RETURN_TO_MENU = "RETURN TO MAIN MENU"


def game_rect(playoff_round: FootballPlayoffRound, slot: int,
              height: int = GAME_HEIGHT) -> pygame.Rect:
    """The box of one bracket game; later rounds center between their feeders. A box
    with a long name is taller, around the same center."""
    count = 4 >> (playoff_round.value - 1)
    band = COLUMN_HEIGHT / count
    center_y = COLUMN_TOP + band * (slot + 0.5)
    rect = pygame.Rect(COLUMN_LEFTS[playoff_round.value - 1], 0, COLUMN_WIDTH, height)
    rect.centery = round(center_y)
    return rect


def champion_rect(height: int = 150) -> pygame.Rect:
    rect = pygame.Rect(COLUMN_LEFTS[3], 0, CHAMPION_WIDTH, height)
    rect.centery = game_rect(FootballPlayoffRound.CHAMPIONSHIP, 0).centery
    return rect


def _score_width(game: FootballPlayoffGame) -> int:
    return plain_font(TEXT_27).size("00")[0] + (narrow_width("OT") + 6 if game.overtime else 0)


def narrow_width(text: str) -> int:
    return plain_font(TEXT_15).size(text)[0]


def _name_room(game: FootballPlayoffGame | None, ai: bool) -> int:
    """The width a row gives its team name."""
    score = _score_width(game) if game is not None else 0
    return COLUMN_WIDTH - 44 - (23 if ai else 0) - 12 - score - 6


def name_lines(name: str, room: int) -> tuple[pygame.font.Font, tuple[str, ...]]:
    """A row's team name: the 5x7 font, else up to three narrow lines (never cut)."""
    return fit_wrapped(name.upper(), room, (TEXT_17, TEXT_15), NAME_LINES)


class FootballPlayoffBracketView:
    """Draw the bracket and return its buttons."""

    def draw(
        self,
        surface: pygame.Surface,
        bracket: FootballPlayoffBracketState,
        theme: Theme,
        *,
        record: str,
        primary: Callable[[], None],
        request_exit: Callable[[], None] | None,
    ) -> list[Button]:
        accent = team_accent(theme.primary_accent)
        surface.blit(night_field(surface.get_size()), (0, 0))
        self._draw_header(surface, bracket, record)
        self._draw_board(surface, bracket, accent)
        self._draw_footer_note(surface, bracket, record)
        pixel.draw_stars(surface)
        next_round = None if bracket.human_eliminated else bracket.next_human_round
        label = SHOP_LABELS[next_round] if next_round is not None else RETURN_TO_MENU
        buttons = [main_button(label, primary, PRIMARY_RECT)]
        if request_exit is not None:
            buttons.append(Button("PAUSE", request_exit, PAUSE_RECT, variant="run-pause"))
        return buttons

    # -- header ------------------------------------------------------------------

    @staticmethod
    def _draw_header(surface, bracket: FootballPlayoffBracketState, record: str) -> None:
        title = blit_text(surface, plain_font(TEXT_30), "PLAYOFFS", MATCH_FOCUS, HEADER,
                          topleft=(HEADER.left, HEADER.top))
        tail = blit_text(surface, plain_font(TEXT_30), " · 8-TEAM BRACKET", MATCH_FOCUS, HEADER,
                         topleft=(title.right, HEADER.top))
        pixel.rect(surface, YEL_DK, (HEADER.left, title.bottom, tail.right - HEADER.left - 4, 4))
        human = bracket.team(bracket.human_seed)
        line = (f"SINGLE ELIMINATION  ·  {human.name.upper()} IS THE #{human.seed} SEED"
                f"  ·  REGULAR SEASON {record}")
        font = plain_font(TEXT_13)
        box = pygame.Rect(HEADER.left + 2, HEADER.top + 35, PAUSE_RECT.left - 20 - HEADER.left, 18)
        blit_text(surface, *fitted(font, line, box.width), MATCH_MUTED, box, topleft=box.topleft)

    # -- board -------------------------------------------------------------------

    def _draw_board(self, surface, bracket: FootballPlayoffBracketState, accent) -> None:
        pixel.panel(surface, BOARD, strip=CARD_STRIP)
        titles = (*ROUND_TITLES.values(), "CHAMPION")
        for index, title in enumerate(titles):
            width = CHAMPION_WIDTH if index == 3 else COLUMN_WIDTH
            column = pygame.Rect(COLUMN_LEFTS[index], BOARD.top, width, CARD_STRIP)
            blit_text(surface, plain_font(TEXT_17), title, MATCH_TEXT, column,
                      midleft=(column.left, column.centery + 2))

        boxes = self._boxes(bracket)
        self._draw_connectors(surface, boxes)
        next_round = None if bracket.human_eliminated else bracket.next_human_round
        for playoff_round in FootballPlayoffRound:
            games = {game.slot: game for game in bracket.round_games(playoff_round)}
            for slot in range(4 >> (playoff_round.value - 1)):
                game = games.get(slot)
                is_next = (
                    game is not None and next_round is playoff_round
                    and game.has(bracket.human_seed)
                )
                self._draw_game(surface, boxes[playoff_round, slot], bracket, game, accent, is_next)
        self._draw_champion(surface, bracket, accent)

    @staticmethod
    def _row_heights(bracket: FootballPlayoffBracketState,
                     game: FootballPlayoffGame | None) -> tuple[int, int]:
        if game is None:
            return ROW_HEIGHT, ROW_HEIGHT
        heights = []
        for seed in (game.high_seed, game.low_seed):
            team = bracket.team(seed)
            font, lines = name_lines(team.name, _name_room(game, team.ai_team is not None))
            heights.append(max(ROW_HEIGHT, len(lines) * font.get_height() + 10))
        return heights[0], heights[1]

    def _boxes(self, bracket: FootballPlayoffBracketState) -> dict:
        boxes = {}
        for playoff_round in FootballPlayoffRound:
            games = {game.slot: game for game in bracket.round_games(playoff_round)}
            for slot in range(4 >> (playoff_round.value - 1)):
                top, bottom = self._row_heights(bracket, games.get(slot))
                boxes[playoff_round, slot] = game_rect(playoff_round, slot, top + bottom + 2)
        return boxes

    @staticmethod
    def _draw_connectors(surface, boxes: dict) -> None:
        for playoff_round in (FootballPlayoffRound.QUARTERFINAL, FootballPlayoffRound.SEMIFINAL):
            next_round = FootballPlayoffRound(playoff_round + 1)
            for slot in range(4 >> playoff_round.value):
                target = boxes[next_round, slot]
                mid_x = (game_rect(playoff_round, 0).right + target.left) // 2
                for feeder in (2 * slot, 2 * slot + 1):
                    source = boxes[playoff_round, feeder]
                    points = [(source.right, source.centery), (mid_x, source.centery),
                              (mid_x, target.centery), (target.left, target.centery)]
                    pygame.draw.lines(surface, MATCH_PANEL_EDGE, False, points, STROKE_2)
        final = boxes[FootballPlayoffRound.CHAMPIONSHIP, 0]
        champion = champion_rect()
        pygame.draw.line(surface, MATCH_PANEL_EDGE, (final.right, final.centery),
                         (champion.left, final.centery), STROKE_2)

    def _draw_game(self, surface, rect: pygame.Rect, bracket: FootballPlayoffBracketState,
                   game: FootballPlayoffGame | None, accent, is_next: bool) -> None:
        if is_next:
            pixel.selected_panel(surface, rect, fill=MATCH_PANEL_DEEP)
        else:
            pixel.small_panel(surface, rect, fill=MATCH_PANEL_DEEP, border=MATCH_PANEL_EDGE)
        top_height, bottom_height = self._row_heights(bracket, game)
        top = pygame.Rect(rect.left, rect.top + 1, rect.width, top_height)
        bottom = pygame.Rect(rect.left, top.bottom, rect.width, bottom_height)
        pygame.draw.rect(surface, MATCH_PANEL_HIGH, (rect.left + 8, top.bottom - 1, rect.width - 16, pixel.DOT))
        if game is None:
            for row in (top, bottom):
                blit_text(surface, match_font(TEXT_13), "TBD", MATCH_MUTED, row,
                          midleft=(row.left + 44, row.centery))
            return
        for row, seed in ((top, game.high_seed), (bottom, game.low_seed)):
            self._draw_row(surface, row, bracket, game, seed, accent)
        if is_next:
            tag = pygame.Rect(0, 0, 54, 20)
            tag.bottomright = (rect.right - 8, rect.top - 4)
            pixel.rect(surface, MATCH_INK, tag.move(pixel.DOT, pixel.DOT))
            pixel.rect(surface, MATCH_GOLD, tag)
            blit_text(surface, match_font(TEXT_11), "NEXT", MATCH_INK, tag, center=tag.center)

    @staticmethod
    def _draw_row(surface, row: pygame.Rect, bracket: FootballPlayoffBracketState,
                  game: FootballPlayoffGame, seed: int, accent) -> None:
        team = bracket.team(seed)
        lost = game.decided and game.winner_seed != seed
        won = game.decided and game.winner_seed == seed
        if team.is_human:
            band = row.inflate(-12, -8)
            pygame.draw.rect(surface, MATCH_PANEL, band)
            pygame.draw.rect(surface, accent, (band.left, band.top, pixel.DOT * 2, band.height))
        badge = pygame.Rect(row.left + 12, 0, 24, 22)
        badge.centery = row.centery
        pixel.rect(surface, MATCH_INK, badge)
        pixel.rect(surface, accent if team.is_human else MATCH_PANEL_HIGH, badge.inflate(-4, -4))
        seed_ink = MATCH_INK if team.is_human else MATCH_TEXT
        blit_text(surface, match_font(TEXT_12), str(seed), seed_ink, badge, center=badge.center)
        ink = MATCH_MUTED if lost else MATCH_TEXT
        score = game.score_for(seed)
        name_left = badge.right + 8
        if team.ai_team is not None:
            chip = pygame.Rect(name_left, 0, 16, 14)
            chip.centery = row.centery
            pixel.rect(surface, MATCH_INK, chip.inflate(4, 4))
            draw_team_chip(surface, chip, opponent_colors(team.ai_team))
            name_left = chip.right + 7
        room = _name_room(game, team.ai_team is not None)
        name_box = pygame.Rect(name_left, row.top, room, row.height)
        font, lines = name_lines(team.name, room)
        y = row.centery - len(lines) * font.get_height() // 2
        for line in lines:
            blit_text(surface, font, line, ink, name_box, topleft=(name_box.left, y + 1))
            y += font.get_height()
        if score is not None:
            digits = blit_text(surface, plain_font(TEXT_27), str(score),
                               MATCH_GOLD if won else MATCH_MUTED, row,
                               midright=(row.right - 12, row.centery + 1))
            if game.overtime and won:
                blit_text(surface, plain_font(TEXT_15), "OT", MATCH_GOLD, row,
                          midright=(digits.left - 6, row.centery))

    @staticmethod
    def _draw_champion(surface, bracket: FootballPlayoffBracketState, accent) -> None:
        seed = bracket.champion_seed
        team = bracket.team(seed) if seed is not None else None
        font, lines = (fit_wrapped(team.name.upper(), CHAMPION_WIDTH - 28, (TEXT_27, TEXT_17, TEXT_15),
                                   NAME_LINES) if team is not None else (plain_font(TEXT_27), ("TBD",)))
        rect = champion_rect(max(150, 104 + len(lines) * font.get_height() + 44))
        if seed is not None:
            pixel.selected_panel(surface, rect, fill=MATCH_PANEL_DEEP)
        else:
            pixel.small_panel(surface, rect, fill=MATCH_PANEL_DEEP, border=MATCH_PANEL_EDGE)
        if seed is None:
            cup = pixel.trophy(3, tuple(DIM[:3]), tuple(MATCH_PANEL[:3]), tuple(MATCH_PANEL_EDGE[:3]))
        else:
            cup = pixel.trophy(3, tuple(MATCH_GOLD[:3]), tuple(TROPHY_GOLD_DARK[:3]),
                               tuple(TROPHY_GOLD_LIGHT[:3]))
        surface.blit(cup, cup.get_rect(midtop=(rect.centerx, rect.top + 14)))
        y = rect.top + 104
        for line in lines:
            blit_text(surface, font, line, accent if team is not None and team.is_human else
                      MATCH_TEXT if team is not None else MATCH_MUTED, rect, midtop=(rect.centerx, y))
            y += font.get_height()
        if team is None:
            return
        if team.ai_team is not None:
            chip = pygame.Rect(0, 0, 28, 6)
            chip.midtop = (rect.centerx, y + 4)
            pixel.rect(surface, opponent_colors(team.ai_team).accent, chip)
        blit_text(surface, match_font(TEXT_12), f"#{seed} SEED", MATCH_MUTED, rect,
                  midtop=(rect.centerx, y + 12))

    # -- footer ------------------------------------------------------------------

    @staticmethod
    def _draw_footer_note(surface, bracket: FootballPlayoffBracketState, record: str) -> None:
        if bracket.champion_seed == bracket.human_seed:
            note = "NATIONAL CHAMPIONS"
        elif bracket.human_eliminated:
            note = "ELIMINATED"
        else:
            note = "ONE LOSS ENDS THE RUN  ·  RIVALS GET TOUGHER EACH ROUND"
        font = match_font(TEXT_12)
        box = pygame.Rect(FOOTER.left, FOOTER.top, PRIMARY_RECT.left - FOOTER.left - 20, FOOTER.height)
        blit_text(surface, *fitted(font, note, box.width), MATCH_MUTED, box,
                  midleft=(box.left + 4, PRIMARY_RECT.centery))
        cap = pygame.Rect(0, 0, font.size("ENTER")[0] + 14, 26)
        cap.midleft = (PRIMARY_RECT.right + 16, PRIMARY_RECT.centery)
        cap = pixel.keycap(surface, cap)
        blit_text(surface, font, "ENTER", MATCH_INK, cap, center=cap.center)
