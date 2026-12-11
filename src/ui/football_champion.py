"""The national-championship celebration: a full screen reached from the title result.

Presentation only (no engine or save change). It shows NATIONAL CHAMPIONS, the
team's name and helmet in its profile colors, a drawn trophy, a light confetti and
streamer animation (an injectable clock; ``None`` draws one still frame), the final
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

from src.ui.style import (
    TROPHY_GOLD_DARK,
    TROPHY_GOLD_LIGHT,
    RADIUS_2,
    RADIUS_4,
    RADIUS_5,
    RADIUS_6,
    RADIUS_10,
    RADIUS_12,
    RADIUS_14,
    RADIUS_16,
    RADIUS_100,
    STROKE_1,
    STROKE_2,
    STROKE_3,
    STROKE_5,
    STROKE_14,
    STROKE_16,
    TEXT_12,
    TEXT_13,
    TEXT_14,
    TEXT_16,
    TEXT_20,
    TEXT_22,
    TEXT_30,
    TEXT_72,
    MATCH_DIM,
    MATCH_GOLD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE_SOFT,
    MATCH_TEXT,
)
from src.ui import frame_clock
from src.engine.football_ai_teams import FootballAITeam
from src.engine.football_run_state import FootballGameControllerState
from src.engine.football_playoffs import FootballPlayoffBracketState, FootballPlayoffRound
from src.ui.football_ai_team_colors import draw_team_chip, opponent_colors
from src.ui.football_ui_kit import (
    blit_text,
    kit_button,
    match_font,
    mix,
    plain_font,
    stadium_backdrop,
    team_accent,
)
from src.ui.team_helmet import draw_team_helmet
from src.ui.text import fit_text
from src.ui.theme import Theme
from src.ui.widgets import Button

TITLE = "NATIONAL CHAMPIONS"
CONTINUE = "CONTINUE"
RETURN_TO_MENU = "RETURN TO MAIN MENU"
VIEW_BRACKET = "VIEW BRACKET"

TITLE_RECT = pygame.Rect(40, 30, 1200, 112)
TEAM_PANEL = pygame.Rect(40, 170, 380, 440)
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
        surface.blit(stadium_backdrop(surface.get_size()), (0, 0))
        self._draw_glow(surface)
        self._draw_streamers(surface, elapsed, theme)
        # Confetti falls behind the panels and trophy so every line stays readable.
        self._draw_confetti(surface, elapsed, theme)
        self._draw_title(surface, bracket)
        self._draw_team(surface, state, bracket, theme, accent)
        self._draw_trophy(surface, theme)
        self._draw_path(surface, bracket)
        self._draw_key_hint(surface)
        return [
            kit_button(RETURN_TO_MENU, self.return_to_menu, PRIMARY_RECT, variant="kit-primary"),
            kit_button(VIEW_BRACKET, self.open_bracket, SECONDARY_RECT),
        ]

    # -- backdrop and animation ---------------------------------------------------

    @staticmethod
    def _draw_glow(surface) -> None:
        glow = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        center = (TROPHY_RECT.centerx, TROPHY_RECT.centery - 20)
        for radius, alpha in ((300, 16), (220, 22), (150, 30)):
            pygame.draw.circle(glow, (*MATCH_GOLD[:3], alpha), center, radius)
        surface.blit(glow, (0, 0))

    @staticmethod
    def _palette(theme: Theme) -> tuple[pygame.Color, ...]:
        return (team_accent(theme.primary_accent), pygame.Color(theme.secondary), MATCH_GOLD,
                MATCH_TEXT)

    def _draw_streamers(self, surface, elapsed: int, theme: Theme) -> None:
        """Two gently waving ribbons hanging from each top corner."""
        palette = self._palette(theme)
        t = elapsed / 1000.0
        for index, (anchor, direction) in enumerate((((0, 0), 1), ((1280, 0), -1))):
            for strand in range(2):
                color = palette[(index + strand) % 2]
                points = []
                for step in range(16):
                    y = anchor[1] + step * 14
                    wave = math.sin(step * 0.55 + t * 2.0 + strand * 1.7) * (4 + step * 0.9)
                    x = anchor[0] + direction * (30 + strand * 42 + step * 9) + wave
                    points.append((x, y))
                pygame.draw.lines(surface, mix(color, MATCH_PANEL, 0.25), False, points, STROKE_5)

    def _draw_confetti(self, surface, elapsed: int, theme: Theme) -> None:
        palette = self._palette(theme)
        height = surface.get_height() + 40
        t = elapsed / FALL_MS
        for piece in self._pieces:
            progress = (piece.phase + t * piece.speed) % 1.0
            y = progress * height - 20
            x = piece.x + math.sin(progress * 12 + piece.phase * 6) * piece.sway
            angle = piece.spin * (progress * 10 + piece.phase)
            w, h = piece.size
            cos, sin = math.cos(angle), math.sin(angle)
            corners = [(x + dx * cos - dy * sin, y + dx * sin + dy * cos)
                       for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
            pygame.draw.polygon(surface, palette[piece.color], corners)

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
        sub = match_font(TEXT_16)
        blit_text(surface, sub, fit_text(line, sub, TITLE_RECT.width), MATCH_MUTED, TITLE_RECT,
                  midtop=(TITLE_RECT.centerx, TITLE_RECT.top + 82))

    # -- panels --------------------------------------------------------------------

    @staticmethod
    def _panel(surface, rect: pygame.Rect, edge: pygame.Color) -> None:
        pygame.draw.rect(surface, MATCH_INK, rect.move(0, 5), border_radius=RADIUS_16)
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, rect, border_radius=RADIUS_16)
        pygame.draw.rect(surface, MATCH_PANEL, rect.inflate(-6, -6), border_radius=RADIUS_14)
        pygame.draw.rect(surface, edge, rect, STROKE_2, border_radius=RADIUS_16)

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
        self._panel(surface, rect, mix(accent, MATCH_PANEL_EDGE_SOFT, 0.35))
        name = self._team_name(state)
        helmet_box = pygame.Rect(rect.left, rect.top + 22, rect.width, 170)
        draw_team_helmet(surface, helmet_box, name, theme.primary, theme.secondary, height=150)
        font = plain_font(TEXT_30)
        inner = rect.inflate(-32, 0)
        blit_text(surface, font, fit_text(name.upper(), font, inner.width), MATCH_TEXT, inner,
                  midtop=(rect.centerx, rect.top + 206))
        pygame.draw.rect(surface, accent, (rect.centerx - 60, rect.top + 250, 120, 4), border_radius=RADIUS_2)
        path = playoff_path(bracket)
        rows = (
            ("REGULAR SEASON", f"{state.wins}-{state.losses}"),
            ("PLAYOFF SEED", f"#{bracket.human_seed}"),
            ("PLAYOFFS", f"{sum(row.won for row in path)}-{sum(not row.won for row in path)}"),
        )
        label_font, value_font = match_font(TEXT_14), plain_font(TEXT_30)
        y = rect.top + 274
        for label, value in rows:
            row = pygame.Rect(rect.left + 24, y, rect.width - 48, 46)
            pygame.draw.rect(surface, MATCH_PANEL_DEEP, row, border_radius=RADIUS_10)
            blit_text(surface, label_font, label, MATCH_MUTED, row, midleft=(row.left + 14, row.centery))
            blit_text(surface, value_font, value, MATCH_GOLD, row, midright=(row.right - 14, row.centery + 1))
            y += 54

    def _draw_path(self, surface, bracket: FootballPlayoffBracketState) -> None:
        rect = PATH_PANEL
        self._panel(surface, rect, mix(MATCH_GOLD, MATCH_PANEL_EDGE_SOFT, 0.5))
        blit_text(surface, plain_font(TEXT_22), "PLAYOFF PATH", MATCH_TEXT, rect,
                  midtop=(rect.centerx, rect.top + 22))
        y = rect.top + 70
        for row in playoff_path(bracket):
            box = pygame.Rect(rect.left + 20, y, rect.width - 40, 104)
            pygame.draw.rect(surface, MATCH_PANEL_DEEP, box, border_radius=RADIUS_12)
            pygame.draw.rect(surface, mix(MATCH_GOLD, MATCH_PANEL_DEEP, 0.45), box, STROKE_2, border_radius=RADIUS_12)
            blit_text(surface, match_font(TEXT_13), row.label, MATCH_GOLD, box,
                      topleft=(box.left + 14, box.top + 10))
            chip_x = box.left + 14
            if row.ai_team is not None:
                chip = pygame.Rect(chip_x, box.top + 44, 18, 13)
                draw_team_chip(surface, chip, opponent_colors(row.ai_team))
                chip_x = chip.right + 8
            name_font = plain_font(TEXT_20)
            score_font = plain_font(TEXT_30)
            score_width = score_font.size(row.score)[0] + 40
            name_box = pygame.Rect(chip_x, box.top + 36, box.right - 14 - score_width - chip_x, 30)
            blit_text(surface, name_font, fit_text(f"VS {row.opponent}", name_font, name_box.width),
                      MATCH_TEXT, name_box, midleft=(name_box.left, box.top + 51))
            blit_text(surface, match_font(TEXT_12), f"#{row.seed} SEED", MATCH_DIM, box,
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
        """A large gold cup in the bracket's trophy style: bowl, handles, stem, and base."""
        cx = TROPHY_RECT.centerx
        top = TROPHY_RECT.top + 20
        # Handles behind the bowl.
        for side in (-1, 1):
            handle = pygame.Rect(0, 0, 92, 120)
            handle.center = (cx + side * 112, top + 92)
            pygame.draw.ellipse(surface, TROPHY_GOLD_DARK, handle.move(0, 4), STROKE_16)
            pygame.draw.ellipse(surface, MATCH_GOLD, handle, STROKE_14)
        bowl = pygame.Rect(0, 0, 210, 190)
        bowl.midtop = (cx, top)
        pygame.draw.rect(surface, TROPHY_GOLD_DARK, bowl.move(0, 6),
                         border_bottom_left_radius=RADIUS_100, border_bottom_right_radius=RADIUS_100)
        pygame.draw.rect(surface, MATCH_GOLD, bowl,
                         border_bottom_left_radius=RADIUS_100, border_bottom_right_radius=RADIUS_100)
        rim = pygame.Rect(0, 0, bowl.width + 20, 22)
        rim.midtop = (cx, top - 8)
        pygame.draw.rect(surface, TROPHY_GOLD_DARK, rim.move(0, 3), border_radius=RADIUS_10)
        pygame.draw.rect(surface, TROPHY_GOLD_LIGHT, rim, border_radius=RADIUS_10)
        # A soft highlight down the left side of the bowl.
        shine = pygame.Rect(bowl.left + 30, bowl.top + 26, 26, 120)
        pygame.draw.ellipse(surface, mix(TROPHY_GOLD_LIGHT, MATCH_GOLD, 0.3), shine)
        # A football emblem on the bowl.
        ball = pygame.Rect(0, 0, 86, 50)
        ball.center = (cx + 10, bowl.top + 92)
        pygame.draw.ellipse(surface, TROPHY_GOLD_DARK, ball)
        pygame.draw.line(surface, TROPHY_GOLD_LIGHT, (ball.left + 24, ball.centery), (ball.right - 24, ball.centery), STROKE_3)
        for offset in (-12, -4, 4, 12):
            pygame.draw.line(surface, TROPHY_GOLD_LIGHT, (ball.centerx + offset, ball.centery - 6),
                             (ball.centerx + offset, ball.centery + 6), STROKE_2)
        # Stem and knot.
        stem = pygame.Rect(0, 0, 34, 70)
        stem.midtop = (cx, bowl.bottom - 6)
        pygame.draw.rect(surface, TROPHY_GOLD_DARK, stem)
        pygame.draw.rect(surface, MATCH_GOLD, stem.inflate(-10, 0))
        knot = pygame.Rect(0, 0, 70, 24)
        knot.center = (cx, stem.top + 30)
        pygame.draw.ellipse(surface, MATCH_GOLD, knot)
        pygame.draw.ellipse(surface, TROPHY_GOLD_DARK, knot, STROKE_3)
        # Two-step base with a plaque in the team's color.
        upper = pygame.Rect(0, 0, 170, 34)
        upper.midtop = (cx, stem.bottom - 4)
        pygame.draw.rect(surface, TROPHY_GOLD_DARK, upper, border_radius=RADIUS_6)
        pygame.draw.rect(surface, MATCH_GOLD, upper.inflate(-8, -8), border_radius=RADIUS_4)
        base = pygame.Rect(0, 0, 250, 74)
        base.midtop = (cx, upper.bottom - 2)
        pygame.draw.rect(surface, MATCH_INK, base.move(0, 6), border_radius=RADIUS_10)
        pygame.draw.rect(surface, mix(theme.primary, MATCH_INK, 0.35), base, border_radius=RADIUS_10)
        pygame.draw.rect(surface, TROPHY_GOLD_DARK, base, STROKE_3, border_radius=RADIUS_10)
        plaque = base.inflate(-60, -34)
        pygame.draw.rect(surface, MATCH_GOLD, plaque, border_radius=RADIUS_4)
        blit_text(surface, match_font(TEXT_13), "CHAMPIONS", MATCH_INK, plaque, center=plaque.center)
        # A few sparkles around the cup.
        for dx, dy, size in ((-150, 10, 9), (160, 40, 7), (-120, 200, 6), (140, 230, 8)):
            point = (cx + dx, top + dy)
            pygame.draw.line(surface, TROPHY_GOLD_LIGHT, (point[0] - size, point[1]), (point[0] + size, point[1]), STROKE_2)
            pygame.draw.line(surface, TROPHY_GOLD_LIGHT, (point[0], point[1] - size), (point[0], point[1] + size), STROKE_2)

    # -- footer --------------------------------------------------------------------

    @staticmethod
    def _draw_key_hint(surface) -> None:
        font = match_font(TEXT_12)
        cap = pygame.Rect(0, 0, font.size("ENTER")[0] + 14, 22)
        cap.midleft = (PRIMARY_RECT.right + 16, PRIMARY_RECT.centery)
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, cap, border_radius=RADIUS_5)
        pygame.draw.rect(surface, MATCH_PANEL_EDGE_SOFT, cap, STROKE_1, border_radius=RADIUS_5)
        blit_text(surface, font, "ENTER", MATCH_DIM, cap, center=cap.center)
