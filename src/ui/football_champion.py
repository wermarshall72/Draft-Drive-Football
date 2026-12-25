"""The national-championship celebration: a full screen reached from the title result.

Presentation only (no engine or save change). It shows NATIONAL CHAMPIONS, the
team's name, helmet, and eight players' heads in its profile colors, the pixel trophy, pixel confetti and
streamers that move in whole-dot steps (an injectable clock; ``None`` draws one
still frame), the final
regular-season record, the playoff seed, and the playoff path (QF / SF / FINAL with
each opponent and score). RETURN TO MAIN MENU ends the run as before; VIEW BRACKET
shows the final bracket. Everything is laid out on the 1280x720 logical surface.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass

import pygame

from src.ui import pixel
from src.ui.style import (
    TROPHY_GOLD_DARK,
    TROPHY_GOLD_LIGHT,
    TEXT_12,
    TEXT_13,
    TEXT_14,
    TEXT_15,
    TEXT_16,
    TEXT_17,
    TEXT_20,
    TEXT_22,
    TEXT_30,
    TEXT_72,
    MATCH_GOLD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_TEXT,
    TURF_BACK_TEXT,
)
from src.ui import frame_clock
from src.engine.football_ai_teams import FootballAITeam
from src.engine.football_run_state import FootballGameControllerState
from src.engine.football_playoffs import FootballPlayoffBracketState, FootballPlayoffRound
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui.football_ai_team_colors import draw_team_chip, opponent_colors
from src.ui.football_ui_kit import (
    CARD_STRIP,
    fitted,
    fit_wrapped,
    blit_text,
    draw_title_panel,
    kit_button,
    main_button,
    match_font,
    mix,
    plain_font,
    turf_field,
    team_accent,
)
from src.ui.player_art import player_head, worn_by
from src.ui.surfaces import blit_shrunk
from src.ui.team_helmet import draw_team_helmet
from src.ui.theme import Theme
from src.ui.widgets import Button

TITLE = "NATIONAL CHAMPIONS"
CONTINUE = "CONTINUE"
RETURN_TO_MENU = "RETURN TO MAIN MENU"
VIEW_BRACKET = "VIEW BRACKET"

TITLE_RECT = pygame.Rect(40, 30, 1200, 112)
TEAM_PANEL = pygame.Rect(40, 170, 380, 440)
CHAMPION_HELMET, CHAMPION_HEAD = 74, 44  # the team's helmet over its eight players' heads
TROPHY_RECT = pygame.Rect(440, 160, 400, 460)
PATH_PANEL = pygame.Rect(860, 170, 380, 440)
FOOTER = pygame.Rect(20, 654, 1240, 48)
PRIMARY_RECT = pygame.Rect(0, 0, 380, 48)
PRIMARY_RECT.midtop = (FOOTER.centerx, FOOTER.top)
SECONDARY_RECT = pygame.Rect(FOOTER.left, FOOTER.top, 220, 48)

ROUND_LABELS = {
    FootballPlayoffRound.QUARTERFINAL: "QUARTERFINAL",
    FootballPlayoffRound.SEMIFINAL: "SEMIFINAL",
    FootballPlayoffRound.CHAMPIONSHIP: "FINAL",
}
CONFETTI_COUNT = 70
CONFETTI_SEED = 13  # fixed: the same confetti every time, never a game RNG
FALL_MS = 9000  # one confetti fall from top to bottom


@dataclass(frozen=True)
class PathRow:
    """One playoff game for the path panel."""

    label: str
    opponent: str
    seed: int
    ai_team: FootballAITeam | None
    score: str
    won: bool


def playoff_path(bracket: FootballPlayoffBracketState) -> tuple[PathRow, ...]:
    """The human's QF, SF, and FINAL games with opponents and scores, in order."""
    rows: list[PathRow] = []
    for playoff_round in FootballPlayoffRound:
        game = bracket.human_game(playoff_round)
        if game is None or not game.decided:
            continue
        opponent_seed = game.opponent_of(bracket.human_seed)
        team = bracket.team(opponent_seed)
        score = f"{game.score_for(bracket.human_seed)}-{game.score_for(opponent_seed)}"
        if game.overtime:
            score += " OT"
        rows.append(PathRow(
            ROUND_LABELS[playoff_round],
            team.name.upper(),
            opponent_seed,
            team.ai_team,
            score,
            game.winner_seed == bracket.human_seed,
        ))
    return tuple(rows)


@dataclass(frozen=True)
class _Piece:
    x: float
    phase: float  # 0..1 starting point in the fall
    speed: float
    sway: float
    spin: float
    size: tuple[int, int]
    color: int  # index into the frame's palette


def _confetti() -> tuple[_Piece, ...]:
    rng = random.Random(CONFETTI_SEED)
    return tuple(
        _Piece(
            x=rng.uniform(0, 1280), phase=rng.random(), speed=rng.uniform(0.75, 1.25),
            sway=rng.uniform(8, 26), spin=rng.uniform(-3.0, 3.0),
            size=(rng.randint(5, 9), rng.randint(3, 5)), color=rng.randrange(4),
        )
        for _ in range(CONFETTI_COUNT)
    )


TROPHY_SCALE = 10  # the pixel trophy's dot size on this screen
DOT = pixel.DOT


def _snap(value: float) -> int:
    """A position on the dot grid, so everything moves in whole-dot steps."""
    return int(value) // DOT * DOT


class FootballChampionView:
    """Draw the celebration and return its buttons (RETURN TO MAIN MENU, VIEW BRACKET)."""

    def __init__(
        self,
        return_to_menu: Callable[[], None],
        open_bracket: Callable[[], None],
        *,
        clock: Callable[[], int] | None = frame_clock.now,
    ) -> None:
        self.return_to_menu = return_to_menu
        self.open_bracket = open_bracket
        self.clock = clock
        self._pieces = _confetti()
        self._start: int | None = None

    def reset(self) -> None:
        """Restart the animation the next time the screen opens."""
        self._start = None

    def _elapsed(self) -> int:
        if self.clock is None:
            return 0
        now = self.clock()
        if self._start is None:
            self._start = now
        return max(0, now - self._start)

    def draw(self, surface: pygame.Surface, state: FootballGameControllerState,
             theme: Theme) -> list[Button]:
        bracket = state.playoffs
        if bracket is None or bracket.champion_seed != bracket.human_seed:
            raise RuntimeError("The celebration is only for a national champion.")
        frame_clock.keep_drawing()  # the confetti and streamers never stop
        elapsed = self._elapsed()
        accent = team_accent(theme.primary_accent)
        surface.blit(turf_field(surface.get_size()), (0, 0))
        self._draw_streamers(surface, elapsed, theme)
        # Confetti falls behind the panels and trophy so every line stays readable.
        self._draw_confetti(surface, elapsed, theme)
        self._draw_title(surface, bracket)
        self._draw_team(surface, state, bracket, theme, accent)
        self._draw_trophy(surface, theme)
        self._draw_path(surface, bracket)
        self._draw_key_hint(surface)
        return [
            main_button(RETURN_TO_MENU, self.return_to_menu, PRIMARY_RECT),
            kit_button(VIEW_BRACKET, self.open_bracket, SECONDARY_RECT),
        ]

    # -- backdrop and animation ---------------------------------------------------

    @staticmethod
    def _palette(theme: Theme) -> tuple[pygame.Color, ...]:
        """The team's and the trophy's colors."""
        return (team_accent(theme.primary_accent), pygame.Color(theme.secondary), MATCH_GOLD,
                TROPHY_GOLD_LIGHT)

    def _draw_streamers(self, surface, elapsed: int, theme: Theme) -> None:
        """Two gently waving ribbons hanging from each top corner, in dot-sized steps."""
        palette = self._palette(theme)
        t = elapsed / 1000.0
        for index, (anchor, direction) in enumerate((((0, 0), 1), ((1280, 0), -1))):
            for strand in range(2):
                color = mix(palette[(index + strand) % 2], MATCH_PANEL_DEEP, 0.25)
                for step in range(32):
                    y = anchor[1] + step * 7
                    wave = math.sin(step * 0.275 + t * 2.0 + strand * 1.7) * (4 + step * 0.45)
                    x = anchor[0] + direction * (30 + strand * 42 + step * 4.5) + wave
                    surface.fill(color, (_snap(x) - DOT, _snap(y), 3 * DOT, 4 * DOT))

    def _draw_confetti(self, surface, elapsed: int, theme: Theme) -> None:
        """Square pieces on the dot grid; each tumbles by turning edge-on and back."""
        palette = self._palette(theme)
        height = surface.get_height() + 40
        t = elapsed / FALL_MS
        for piece in self._pieces:
            progress = (piece.phase + t * piece.speed) % 1.0
            y = progress * height - 20
            x = piece.x + math.sin(progress * 12 + piece.phase * 6) * piece.sway
            side = DOT * (2 if piece.size[0] < 7 else 3)
            turn = math.cos(piece.spin * (progress * 10 + piece.phase))
            tall = side if abs(turn) > 0.35 else DOT
            surface.fill(palette[piece.color], (_snap(x), _snap(y), side, tall))

    # -- title ---------------------------------------------------------------------

    @staticmethod
    def _draw_title(surface, bracket: FootballPlayoffBracketState) -> None:
        font = plain_font(TEXT_72)
        shadow = blit_text(surface, font, TITLE, mix(TROPHY_GOLD_DARK, MATCH_INK, 0.4), TITLE_RECT,
                           midtop=(TITLE_RECT.centerx, TITLE_RECT.top + 5))
        blit_text(surface, font, TITLE, MATCH_GOLD, TITLE_RECT, midtop=(shadow.centerx, TITLE_RECT.top))
        final = next((row for row in playoff_path(bracket) if row.label == "FINAL"), None)
        line = "CHAMPIONSHIP GAME WON"
        if final is not None:
            line = f"CHAMPIONSHIP GAME  ·  {final.score} OVER {final.opponent}"
        blit_text(surface, *fitted(match_font(TEXT_16), line, TITLE_RECT.width), TURF_BACK_TEXT,
                  TITLE_RECT, midtop=(TITLE_RECT.centerx, TITLE_RECT.top + 82))

    # -- panels --------------------------------------------------------------------

    @staticmethod
    def _players(state: FootballGameControllerState) -> list:
        """The eight champions: each saved look with what he wears."""
        players = (state.match.team_a.players if state.match is not None
                   else state.shop.roster.players if state.shop is not None else {})
        return [(state.player_appearances[position], worn_by(players[position]))
                for position in PLAYER_DRAFT_ORDER
                if position in players and position in state.player_appearances]

    @staticmethod
    def _team_name(state: FootballGameControllerState) -> str:
        if state.match is not None:
            return state.match.team_a.team_name
        if state.shop is not None:
            return state.shop.roster.team_name
        return "Team"

    def _draw_team(self, surface, state, bracket: FootballPlayoffBracketState, theme: Theme,
                   accent: pygame.Color) -> None:
        rect = TEAM_PANEL
        draw_title_panel(surface, rect, "YOUR PROGRAM", sizes=(TEXT_22,))
        name = self._team_name(state)
        helmet_box = pygame.Rect(rect.left, rect.top + CARD_STRIP + 8, rect.width, 132)
        team = self._players(state)
        height = CHAMPION_HELMET if team else 120
        draw_team_helmet(surface, pygame.Rect(helmet_box.topleft, (rect.width, height + 12)) if team else helmet_box,
                         name, theme.primary, theme.secondary, height=height)
        for index, (look, wear) in enumerate(team):
            head = player_head(look, CHAMPION_HEAD, wear)
            left = rect.centerx - len(team) * CHAMPION_HEAD // 2 + index * CHAMPION_HEAD
            blit_shrunk(surface, head, head.get_rect(midbottom=(left + CHAMPION_HEAD // 2, helmet_box.bottom)))
        inner = rect.inflate(-32, 0)
        font, lines = fit_wrapped(name.upper(), inner.width, (TEXT_30, TEXT_22, TEXT_15), 3)
        y = helmet_box.bottom + 8
        for line in lines:
            blit_text(surface, font, line, MATCH_TEXT, inner, midtop=(rect.centerx, y))
            y += font.get_height() + 2
        pixel.rect(surface, accent, (rect.centerx - 60, y + 6, 120, 4))
        path = playoff_path(bracket)
        rows = (
            ("REGULAR SEASON", f"{state.wins}-{state.losses}"),
            ("PLAYOFF SEED", f"#{bracket.human_seed}"),
            ("PLAYOFFS", f"{sum(row.won for row in path)}-{sum(not row.won for row in path)}"),
        )
        label_font, value_font = match_font(TEXT_14), plain_font(TEXT_30)
        height, gap = 44, 8
        y = rect.bottom - 20 - 3 * height - 2 * gap
        for label, value in rows:
            row = pygame.Rect(rect.left + 24, y, rect.width - 48, height)
            pixel.inset(surface, row)
            blit_text(surface, label_font, label, MATCH_MUTED, row, midleft=(row.left + 14, row.centery))
            blit_text(surface, value_font, value, MATCH_GOLD, row, midright=(row.right - 14, row.centery + 1))
            y += height + gap

    def _draw_path(self, surface, bracket: FootballPlayoffBracketState) -> None:
        rect = PATH_PANEL
        draw_title_panel(surface, rect, "PLAYOFF PATH", sizes=(TEXT_22,))
        y = rect.top + CARD_STRIP + 24
        for row in playoff_path(bracket):
            box = pygame.Rect(rect.left + 20, y, rect.width - 40, 104)
            pixel.small_panel(surface, box, fill=MATCH_PANEL_DEEP,
                              border=mix(MATCH_GOLD, MATCH_PANEL_DEEP, 0.45))
            blit_text(surface, match_font(TEXT_13), row.label, MATCH_GOLD, box,
                      topleft=(box.left + 14, box.top + 10))
            chip_x = box.left + 14
            if row.ai_team is not None:
                chip = pygame.Rect(chip_x, box.top + 44, 18, 13)
                pixel.rect(surface, MATCH_INK, chip.inflate(4, 4))
                draw_team_chip(surface, chip, opponent_colors(row.ai_team))
                chip_x = chip.right + 8
            name_font = plain_font(TEXT_20)
            score_font = plain_font(TEXT_30)
            score_width = score_font.size(row.score)[0] + 40
            name_box = pygame.Rect(chip_x, box.top + 36, box.right - 14 - score_width - chip_x, 30)
            blit_text(surface, *fitted(name_font, f"VS {row.opponent}", name_box.width),
                      MATCH_TEXT, name_box, midleft=(name_box.left, box.top + 51))
            blit_text(surface, match_font(TEXT_12), f"#{row.seed} SEED", MATCH_MUTED, box,
                      topleft=(chip_x, box.top + 70))
            word = "W" if row.won else "L"
            score = blit_text(surface, score_font, row.score, MATCH_TEXT, box,
                              midright=(box.right - 14, box.centery + 4))
            blit_text(surface, plain_font(TEXT_22), word, MATCH_GOLD if row.won else MATCH_MUTED, box,
                      midright=(score.left - 10, score.centery))
            y += 116

    # -- trophy ----------------------------------------------------------------------

    @staticmethod
    def _draw_trophy(surface, theme: Theme) -> None:
        """The pixel trophy on a plinth in the team's color with a CHAMPIONS plaque,
        and a few still sparkles around it."""
        cup = pixel.trophy(TROPHY_SCALE, tuple(MATCH_GOLD[:3]), tuple(TROPHY_GOLD_DARK[:3]),
                           tuple(TROPHY_GOLD_LIGHT[:3]))
        place = cup.get_rect(midtop=(TROPHY_RECT.centerx, TROPHY_RECT.top + 10))
        surface.blit(cup, place)
        base = pygame.Rect(0, 0, 270, 92)
        base.midtop = (TROPHY_RECT.centerx, place.bottom + 4)
        pixel.panel(surface, base, fill=mix(theme.primary, MATCH_INK, 0.35), border=TROPHY_GOLD_DARK)
        plaque = base.inflate(-64, -40)
        pixel.rect(surface, MATCH_INK, plaque.move(DOT, DOT))
        pixel.rect(surface, MATCH_GOLD, plaque)
        blit_text(surface, plain_font(TEXT_17), "CHAMPIONS", MATCH_INK, plaque, center=plaque.center)
        cx, top = TROPHY_RECT.centerx, TROPHY_RECT.top + 20
        for dx, dy, size in ((-160, 10, 4), (166, 44, 3), (-150, 200, 3), (150, 222, 4)):
            x, y = _snap(cx + dx), _snap(top + dy)
            surface.fill(TROPHY_GOLD_LIGHT, (x - size * DOT, y, (2 * size + 1) * DOT, DOT))
            surface.fill(TROPHY_GOLD_LIGHT, (x, y - size * DOT, DOT, (2 * size + 1) * DOT))

    # -- footer --------------------------------------------------------------------

    @staticmethod
    def _draw_key_hint(surface) -> None:
        font = match_font(TEXT_12)
        cap = pygame.Rect(0, 0, font.size("ENTER")[0] + 14, 26)
        cap.midleft = (PRIMARY_RECT.right + 16, PRIMARY_RECT.centery)
        cap = pixel.keycap(surface, cap)
        blit_text(surface, font, "ENTER", MATCH_INK, cap, center=cap.center)
