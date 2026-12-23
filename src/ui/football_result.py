"""Full-screen post-game result: scoreboard hero, verdict ribbon, team stats, season tracker.

Layout on the 1280x720 logical surface (see ``HEADER`` .. ``FOOTER``). One layout
serves every result: a regular-season win or loss, a Bye Week skip (no score or
stats; OPEN NEXT WEEK SHOP), Run Over (third loss), the end of the regular season
after week 10 (or its Bye Week, which never shows the previous match's score or
stats), a playoff win, a playoff loss (Eliminated),
and the championship. From week 10 on, the season panel adds the playoff path.
The schedule slot is a week (a Bye Week skips one), so the tracker tiles read
WK1-WK10; "game" means a single match (``N GAMES PLAYED``, ``NO GAME PLAYED``).
"""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum

import pygame

from src.ui import pixel
from src.ui.style import (
    YEL_DK,
    MATCH_FOCUS,
    TEXT_10,
    RESULT_FIRED_RED,
    RESULT_LOSS_TONE,
    RADIUS_6,
    RADIUS_8,
    RADIUS_10,
    STROKE_1,
    STROKE_2,
    STROKE_3,
    STROKE_4,
    TEXT_11,
    TEXT_12,
    TEXT_13,
    TEXT_14,
    TEXT_15,
    TEXT_16,
    TEXT_17,
    TEXT_22,
    TEXT_30,
    TEXT_44,
    TEXT_50,
    TEXT_56,
    TEXT_66,
    TEXT_104,
    MATCH_DIM,
    MATCH_GOLD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_EDGE_SOFT,
    MATCH_TEXT,
    TEXT_20,
    TEXT_26,
    TURF_BACK_TEXT,
)
from src.ui import frame_clock
from src.engine.football import FootballMatchState
from src.engine.football_enums import FootballTeamSide
from src.engine.football_ai_teams import FootballAITeam
from src.engine.football_run_state import (
    FootballGameControllerState,
    FootballRunPhase,
    FootballSeasonGame,
    FootballSeasonOutcome,
)
from src.engine.football_playoffs import (
    FootballPlayoffBracketState,
    FootballPlayoffRound,
    game_label,
)
from src.ui.football_ai_team_colors import NEUTRAL_OPPONENT, draw_team_chip, opponent_colors
from src.ui.football_match_replay import period_label
from src.ui.football_match_scoreboard import _helmet_sprite
from src.ui.football_result_stats import TeamGameStats, match_team_stats
from src.ui.football_ui_kit import (
    fitted,
    blit_text,
    blit_title,
    fitting_font,
    blit_wrapped,
    draw_message_banner,
    fit_wrapped,
    kit_button,
    main_button,
    match_font,
    mix,
    plain_font,
    turf_field,
    team_accent,
)
from src.ui.motion import TitleFlip
from src.ui.team_helmet import draw_team_helmet
from src.ui.theme import Theme
from src.ui.widgets import Button

HEADER = pygame.Rect(20, 16, 1240, 52)
HERO = pygame.Rect(20, 72, 1240, 190)
RIBBON = pygame.Rect(20, 274, 1240, 44)
STATS = pygame.Rect(20, 330, 760, 310)
SEASON = pygame.Rect(796, 330, 464, 310)
# Season tracker tiles: WK1-WK10 and the rival tag share the top row.
TILE_WIDTH, TILE_GAP, TILE_FONT_SIZE = 84, 6, TEXT_10
FOOTER = pygame.Rect(20, 654, 1240, 48)
PRIMARY_RECT = pygame.Rect(0, 0, 380, 48)
PRIMARY_RECT.midtop = (FOOTER.centerx, FOOTER.top)
PAUSE_RECT = pygame.Rect(HEADER.right - 120, HEADER.top, 120, 36)

COUNT_UP_MS = 700

OPEN_NEXT_SHOP = "OPEN NEXT WEEK SHOP"
VIEW_PLAYOFF_BRACKET = "VIEW PLAYOFF BRACKET"
VIEW_BRACKET = "VIEW BRACKET"
RETURN_TO_MENU = "RETURN TO MAIN MENU"
CONTINUE = "CONTINUE"
SECONDARY_RECT = pygame.Rect(FOOTER.left, FOOTER.top, 220, 48)


class ResultVariant(Enum):
    REGULAR = "regular"
    REGULAR_BYE = "regular_bye"  # a Bye Week skipped weeks 1-9
    FIRED = "fired"
    SEASON_COMPLETE = "season_complete"
    BYE_WEEK = "bye_week"
    PLAYOFF_WIN = "playoff_win"
    ELIMINATED = "eliminated"
    CHAMPION = "champion"


# A skipped week: no match score or stats, the record unchanged.
BYE_VARIANTS = frozenset({ResultVariant.REGULAR_BYE, ResultVariant.BYE_WEEK})

# Variants whose primary button opens the bracket before the next playoff shop.
BRACKET_NEXT_VARIANTS = frozenset({
    ResultVariant.SEASON_COMPLETE, ResultVariant.BYE_WEEK, ResultVariant.PLAYOFF_WIN,
})


def result_variant(state: FootballGameControllerState) -> ResultVariant:
    if state.phase is FootballRunPhase.FIRED:
        return ResultVariant.FIRED
    if state.phase is FootballRunPhase.ELIMINATED:
        return ResultVariant.ELIMINATED
    if state.phase is FootballRunPhase.CHAMPION:
        return ResultVariant.CHAMPION
    if state.phase is FootballRunPhase.READY_FOR_NEXT_GAME:
        if state.playoff_round is not None:
            return ResultVariant.PLAYOFF_WIN
        if state.playoffs is not None:
            if state.game_number in state.skipped_games:
                return ResultVariant.BYE_WEEK
            return ResultVariant.SEASON_COMPLETE
        if state.game_number in state.skipped_games:
            return ResultVariant.REGULAR_BYE
        return ResultVariant.REGULAR
    raise RuntimeError(f"No result screen for phase {state.phase!r}.")


def _next_rival(bracket: FootballPlayoffBracketState) -> tuple[FootballPlayoffRound, str] | None:
    playoff_round = bracket.next_human_round
    if playoff_round is None:
        return None
    game = bracket.human_game(playoff_round)
    assert game is not None
    return playoff_round, bracket.team(game.opponent_of(bracket.human_seed)).name


def stat_rows(
    team: TeamGameStats, opponent: TeamGameStats
) -> tuple[tuple[str, int | tuple[int, int], int | tuple[int, int], str], ...]:
    """(label, ours, theirs, kind) rows; totals carry (rushing, passing)."""
    return (
        ("TOTAL YARDS", (team.rushing_yards, team.passing_yards),
         (opponent.rushing_yards, opponent.passing_yards), "total"),
        ("RUSHING", team.rushing_yards, opponent.rushing_yards, "run"),
        ("PASSING", team.passing_yards, opponent.passing_yards, "pass"),
        ("PLAYS", team.plays, opponent.plays, "count"),
        ("TURNOVERS", team.turnovers, opponent.turnovers, "turnover"),
        ("LONGEST PLAY", team.longest_play, opponent.longest_play, "long"),
    )


def _row_value(value: int | tuple[int, int]) -> int:
    return sum(value) if isinstance(value, tuple) else value


PANEL_STRIP = 36


class FootballResultView:
    """Render a finished game's result and expose the matching next action.

    ``clock`` (milliseconds) drives an optional score count-up; pass ``None``
    to draw final values immediately. The primary button is live on the first
    frame either way.
    """

    def __init__(
        self,
        open_next_shop: Callable[[], None],
        return_to_menu: Callable[[], None],
        request_exit: Callable[[], None],
        *,
        open_bracket: Callable[[], None] = lambda: None,
        open_celebration: Callable[[], None] = lambda: None,
        clock: Callable[[], int] | None = frame_clock.now,
    ) -> None:
        self.open_next_shop = open_next_shop
        self.open_bracket = open_bracket
        self.open_celebration = open_celebration
        self.return_to_menu = return_to_menu
        self.request_exit = request_exit
        self.clock = clock
        self._animation_key: tuple | None = None
        self._animation_start = 0

    # -- entry ---------------------------------------------------------------------

    def draw(
        self,
        surface: pygame.Surface,
        state: FootballGameControllerState,
        theme: Theme,
        *,
        error: str | None = None,
        flip: TitleFlip | None = None,
    ) -> list[Button]:
        variant = result_variant(state)
        match: FootballMatchState | None = None
        if variant not in BYE_VARIANTS:
            match = state.match
            if match is None or match.final_result is None:
                raise RuntimeError("A season result requires the completed match result.")
        accent = team_accent(theme.primary_accent)
        surface.blit(turf_field(surface.get_size()), (0, 0))
        self._draw_header(surface, state, variant, match, flip)
        if match is None:
            self._draw_bye_hero(surface, state, theme)
        else:
            self._draw_hero(surface, state, match, theme)
        self._draw_ribbon(surface, state, variant)
        if match is None:
            self._draw_bye_panel(surface, state, accent)
        else:
            stats = match_team_stats(match.match_events)
            self._draw_stats(surface, match, stats.team_a, stats.team_b, accent,
                             opponent_colors(state.opponent_team).accent)
        self._draw_season(surface, state, variant, accent)
        if error:
            draw_message_banner(surface, pygame.Rect(FOOTER.left, FOOTER.top, PRIMARY_RECT.left
                                                     - FOOTER.left - 20, FOOTER.height),
                                error, danger=True)
        else:
            self._draw_key_hint(surface)

        if variant in (ResultVariant.REGULAR, ResultVariant.REGULAR_BYE):
            buttons: list[Button] = [
                main_button(OPEN_NEXT_SHOP, self.open_next_shop, PRIMARY_RECT),
                Button("PAUSE", self.request_exit, PAUSE_RECT, variant="run-pause"),
            ]
        elif variant in BRACKET_NEXT_VARIANTS:
            buttons = [
                main_button(VIEW_PLAYOFF_BRACKET, self.open_bracket, PRIMARY_RECT),
                Button("PAUSE", self.request_exit, PAUSE_RECT, variant="run-pause"),
            ]
        elif variant is ResultVariant.CHAMPION:
            # The title leads to the full-screen celebration (football_champion.py).
            buttons = [main_button(CONTINUE, self.open_celebration, PRIMARY_RECT)]
            if not error:
                buttons.append(kit_button(VIEW_BRACKET, self.open_bracket, SECONDARY_RECT))
        else:
            buttons = [main_button(RETURN_TO_MENU, self.return_to_menu, PRIMARY_RECT)]
            if variant is not ResultVariant.FIRED and not error:
                buttons.append(kit_button(VIEW_BRACKET, self.open_bracket, SECONDARY_RECT))
        return buttons

    # -- animation -----------------------------------------------------------------

    def _progress(self, state: FootballGameControllerState) -> float:
        if self.clock is None:
            return 1.0
        now = self.clock()
        key = (state.game_number, state.phase, state.games_played, state.losses)
        if key != self._animation_key:
            self._animation_key = key
            self._animation_start = now
        elapsed = max(0, now - self._animation_start)
        t = min(1.0, elapsed / COUNT_UP_MS)
        if t < 1.0:
            frame_clock.keep_drawing()  # the numbers are still counting up
        return 1 - (1 - t) ** 3

    # -- header --------------------------------------------------------------------

    def _draw_header(self, surface, state, variant, match, flip: TitleFlip | None = None) -> None:
        if match is None:
            tail = "BYE WEEK"
        elif match.period > 2:
            tail = f"FINAL · {period_label(match.period)}"
        else:
            tail = "FINAL"
        title = blit_title(surface, plain_font(TEXT_30), ((game_label(state.game_number), MATCH_FOCUS),
                                                          (f" · {tail}", MATCH_FOCUS)),
                           HEADER, HEADER.topleft, flip)
        pixel.rect(surface, YEL_DK, (HEADER.left, title.bottom, title.width - 4, 4))
        stage = {
            ResultVariant.REGULAR: "REGULAR SEASON",
            ResultVariant.REGULAR_BYE: "REGULAR SEASON",
            ResultVariant.FIRED: "SEASON OVER",
            ResultVariant.SEASON_COMPLETE: "REGULAR SEASON COMPLETE",
            ResultVariant.BYE_WEEK: "REGULAR SEASON COMPLETE",
            ResultVariant.PLAYOFF_WIN: "PLAYOFFS",
            ResultVariant.ELIMINATED: "PLAYOFFS",
            ResultVariant.CHAMPION: "PLAYOFFS",
        }[variant]
        blit_text(surface, plain_font(TEXT_13), stage, TURF_BACK_TEXT, HEADER,
                  topleft=(HEADER.left + 2, HEADER.top + 35))

    # -- hero ----------------------------------------------------------------------

    def _hero_frame(self, surface, edge: pygame.Color) -> None:
        pixel.panel(surface, HERO, border=edge)

    def _draw_badge(self, surface, rect: pygame.Rect, name: str, theme: Theme) -> None:
        """The team's helmet, facing the rival's across the board."""
        draw_team_helmet(surface, rect, name, theme.primary, theme.secondary, height=104)

    def _team_block(self) -> tuple[pygame.Rect, pygame.Rect]:
        badge = pygame.Rect(HERO.left + 26, HERO.top + 34, 120, 120)
        block = pygame.Rect(badge.right + 18, HERO.top + 18, HERO.centerx - 170 - badge.right - 18, 160)
        return badge, block

    def _draw_hero(self, surface, state, match: FootballMatchState, theme: Theme) -> None:
        result = match.final_result
        assert result is not None
        won = result.winner is FootballTeamSide.TEAM_A
        tone = MATCH_GOLD if won else RESULT_LOSS_TONE
        self._hero_frame(surface, mix(tone, MATCH_PANEL_EDGE, 0.5))
        accent = team_accent(theme.primary_accent)
        rail_width = HERO.width // 2 - 190
        pixel.rect(surface, accent if won else mix(accent, MATCH_PANEL, 0.45),
                         (HERO.left + 18, HERO.bottom - 14, rail_width, 4))
        opponent = opponent_colors(state.opponent_team)
        pixel.rect(surface, mix(opponent.accent, MATCH_PANEL, 0.55 if won else 0.15),
                         (HERO.right - 18 - rail_width, HERO.bottom - 14, rail_width, 4))

        progress = self._progress(state)
        score_font = plain_font(TEXT_104)
        badge, block = self._team_block()
        self._draw_badge(surface, badge, match.team_a.team_name, theme)
        name_bottom = _draw_name(surface, match.team_a.team_name, block)
        blit_text(surface, score_font, str(round(result.team_a_score * progress)),
                  MATCH_TEXT if won else mix(MATCH_TEXT, MATCH_PANEL, 0.3), HERO,
                  topleft=(block.left - 4, max(block.top + 30, name_bottom + 6)))

        helmet = pygame.Rect(HERO.right - 26 - 140, HERO.top + 34, 140, 120)
        sprite = _helmet_sprite(tuple(opponent.primary[:3]), 110)
        if sprite is not None:
            sprite = pygame.transform.flip(sprite, True, False)
            surface.blit(sprite, sprite.get_rect(center=helmet.center))
        else:
            pygame.draw.ellipse(surface, opponent.primary, helmet.inflate(-16, -14))
        opp_block = pygame.Rect(HERO.centerx + 170, HERO.top + 18,
                                helmet.left - 18 - HERO.centerx - 170, 160)
        name_bottom = _draw_name(surface, match.team_b.team_name, opp_block, right=True)
        blit_text(surface, score_font, str(round(result.team_b_score * progress)),
                  MATCH_TEXT if not won else mix(MATCH_TEXT, MATCH_PANEL, 0.3), HERO,
                  topright=(opp_block.right + 4, max(opp_block.top + 30, name_bottom + 6)))

        center = pygame.Rect(0, 0, 300, 160)
        center.center = HERO.center
        final = "FINAL" if match.period <= 2 else f"FINAL · {period_label(match.period)}"
        blit_text(surface, match_font(TEXT_14), final, MATCH_MUTED, center,
                  midtop=(center.centerx, center.top + 6))
        banner = pygame.Rect(0, 0, 260, 84)
        banner.midtop = (center.centerx, center.top + 32)
        if won:
            pixel.shadow(surface, banner)
            pixel.bevel(surface, banner, MATCH_GOLD)
            ink = MATCH_INK
        else:
            pixel.panel(surface, banner, fill=MATCH_PANEL_DEEP, border=RESULT_LOSS_TONE)
            ink = RESULT_LOSS_TONE
        blit_text(surface, plain_font(TEXT_66), "WIN" if won else "LOSS", ink, banner,
                  center=(banner.centerx, banner.centery + 1))
        difficulty = f"{state.opponent_difficulty.value.upper()} OPPONENT"
        blit_text(surface, match_font(TEXT_13), difficulty, MATCH_MUTED, center,
                  midtop=(center.centerx, banner.bottom + 10))

    def _draw_bye_hero(self, surface, state, theme: Theme) -> None:
        self._hero_frame(surface, MATCH_PANEL_EDGE)
        accent = team_accent(theme.primary_accent)
        rail_width = HERO.width // 2 - 190
        pixel.rect(surface, accent, (HERO.left + 18, HERO.bottom - 14, rail_width, 4))
        badge, block = self._team_block()
        self._draw_badge(surface, badge, self._team_name(state), theme)
        name_bottom = _draw_name(surface, self._team_name(state), block)
        record = blit_text(surface, plain_font(TEXT_56), f"{state.wins}-{state.losses}", MATCH_TEXT,
                           HERO, topleft=(block.left - 2, max(block.top + 40, name_bottom + 8)))
        played = "GAME" if state.games_played == 1 else "GAMES"
        blit_text(surface, match_font(TEXT_14), f"{state.games_played} {played} PLAYED", MATCH_MUTED, block,
                  topleft=(block.left, record.bottom + 6))

        center = pygame.Rect(0, 0, 320, 160)
        center.center = HERO.center
        blit_text(surface, match_font(TEXT_14), "NO GAME PLAYED", MATCH_MUTED, center,
                  midtop=(center.centerx, center.top + 6))
        banner = pygame.Rect(0, 0, 300, 84)
        banner.midtop = (center.centerx, center.top + 32)
        pixel.panel(surface, banner, fill=MATCH_PANEL_DEEP, border=MATCH_MUTED)
        blit_text(surface, plain_font(TEXT_50), "BYE WEEK", MATCH_MUTED, banner,
                  center=(banner.centerx, banner.centery + 1))

        slot = pygame.Rect(HERO.right - 26 - 330, HERO.top + 34, 330, 120)
        pixel.dashed_slot(surface, slot)
        blit_text(surface, plain_font(TEXT_22), f"WEEK {state.game_number}", MATCH_MUTED, slot,
                  center=(slot.centerx, slot.centery - 14))
        blit_text(surface, match_font(TEXT_14), "SKIPPED · NO SCORE", MATCH_MUTED, slot,
                  center=(slot.centerx, slot.centery + 16))

    @staticmethod
    def _team_name(state: FootballGameControllerState) -> str:
        if state.shop is not None:
            return state.shop.roster.team_name
        return state.match.team_a.team_name if state.match is not None else "Team"

    # -- ribbon --------------------------------------------------------------------

    def _draw_ribbon(self, surface, state, variant: ResultVariant) -> None:
        record = f"{state.wins}-{state.losses}"
        bracket = state.playoffs
        rival = _next_rival(bracket) if bracket is not None else None
        next_up = (f"NEXT UP · {rival[0].name} VS {rival[1].upper()}" if rival is not None else "")
        seed = f"#{bracket.human_seed} SEED" if bracket is not None else ""
        gold = False
        if variant is ResultVariant.REGULAR:
            stamp, line, tone = None, f"NEXT UP · SHOP BEFORE WEEK {state.game_number + 1}", MATCH_PANEL_EDGE
        elif variant is ResultVariant.FIRED:
            stamp, line, tone = "FIRED", f"RUN OVER · 3 LOSSES  ·  FINAL RECORD {record}", RESULT_FIRED_RED
        elif variant is ResultVariant.SEASON_COMPLETE:
            stamp, tone, gold = "PLAYOFFS", MATCH_GOLD, True
            line = f"REGULAR SEASON COMPLETE  ·  {record}  ·  {seed}  ·  {next_up}"
        elif variant is ResultVariant.BYE_WEEK:
            stamp, tone = "BYE WEEK", MATCH_MUTED
            line = f"WEEK {state.game_number} SKIPPED  ·  {record}  ·  {seed}  ·  {next_up}"
        elif variant is ResultVariant.REGULAR_BYE:
            stamp, tone = "BYE WEEK", MATCH_MUTED
            line = (f"WEEK {state.game_number} SKIPPED  ·  {record}  ·  "
                    f"NEXT UP · SHOP BEFORE WEEK {state.game_number + 1}")
        elif variant is ResultVariant.PLAYOFF_WIN:
            stamp, tone, gold = "ADVANCES", MATCH_GOLD, True
            assert state.playoff_round is not None
            line = f"{state.playoff_round.name} WON  ·  {next_up}"
        elif variant is ResultVariant.CHAMPION:
            stamp, tone, gold = "CHAMPIONS", MATCH_GOLD, True
            line = f"CHAMPIONSHIP WON  ·  {seed}  ·  REGULAR SEASON {record}"
        else:
            stamp, tone = "ELIMINATED", RESULT_FIRED_RED
            round_name = state.playoff_round.name if state.playoff_round is not None else "PLAYOFF"
            line = f"{round_name} LOSS  ·  RUN OVER  ·  {seed}  ·  REGULAR SEASON {record}"
        fill = MATCH_PANEL_DEEP
        if tone is RESULT_FIRED_RED:
            fill = mix(RESULT_FIRED_RED, MATCH_PANEL_DEEP, 0.88)
        if gold:
            fill = mix(MATCH_GOLD, MATCH_PANEL_DEEP, 0.9)
        pixel.small_panel(surface, RIBBON, fill, mix(tone, MATCH_PANEL_DEEP, 0.35))
        x = RIBBON.left + 14
        if stamp is not None:
            font = plain_font(TEXT_22)
            box = pygame.Rect(0, 0, font.size(stamp)[0] + 28, 32)
            box.midleft = (x, RIBBON.centery)
            if gold:
                pixel.rect(surface, MATCH_GOLD, box, border_radius=RADIUS_6)
                blit_text(surface, font, stamp, MATCH_INK, box, center=box.center)
            else:
                pixel.rect(surface, tone, box, STROKE_3, border_radius=RADIUS_6)
                blit_text(surface, font, stamp, tone, box, center=box.center)
            x = box.right + 16
        box = pygame.Rect(x, RIBBON.top, RIBBON.right - 14 - x, RIBBON.height)
        font = fitting_font(line, box.width, TEXT_16)
        color = MATCH_MUTED if variant is ResultVariant.REGULAR else MATCH_TEXT
        blit_text(surface, *fitted(font, line, box.width), color, box, midleft=(x, RIBBON.centery))

    # -- panels --------------------------------------------------------------------

    @staticmethod
    def _panel(surface, rect: pygame.Rect) -> None:
        pixel.panel(surface, rect)

    def _draw_stats(self, surface, match: FootballMatchState, team: TeamGameStats,
                    opponent: TeamGameStats, accent: pygame.Color,
                    opponent_accent: pygame.Color = NEUTRAL_OPPONENT.accent) -> None:
        """TEAM STATS: both teams' whole names over their columns, then one row per
        stat with each side's bar in its own team color."""
        self._panel(surface, STATS)
        blit_text(surface, plain_font(TEXT_17), "TEAM STATS", MATCH_TEXT, STATS,
                  midleft=(STATS.left + 14, STATS.top + 20))
        label_width = 150
        bar_max = (STATS.width - 40 - label_width) // 2 - 90
        left_edge = STATS.centerx - label_width // 2
        right_edge = STATS.centerx + label_width // 2
        names = 3 * plain_font(TEXT_15).get_height()  # a long name takes three narrow lines
        columns = (pygame.Rect(STATS.left + 16, STATS.top + PANEL_STRIP + 6,
                               left_edge - 8 - STATS.left - 16, names),
                   pygame.Rect(right_edge + 8, STATS.top + PANEL_STRIP + 6,
                               STATS.right - 16 - right_edge - 8, names))
        for column, name, color, right in ((columns[0], match.team_a.team_name, accent, False),
                                           (columns[1], match.team_b.team_name, opponent_accent, True)):
            chip = pygame.Rect(0, 0, 10, 16)
            chip.midleft = (column.left, column.centery)
            if right:
                chip.midright = (column.right, column.centery)
            pixel.rect(surface, MATCH_INK, chip)
            pixel.rect(surface, color, chip.inflate(-4, -4))
            box = pygame.Rect(column.left + 16, column.top, column.width - 32, column.height)
            # The pixel font while its lines fit the box's height, else three narrow lines.
            font, lines = fit_wrapped(name.upper(), box.width, (TEXT_17,), 3)
            if len(lines) * font.get_height() > box.height:
                font, lines = fit_wrapped(name.upper(), box.width, (TEXT_15,), 3)
            y = column.centery - len(lines) * font.get_height() // 2
            for line in lines:
                blit_text(surface, font, line, MATCH_TEXT, box, midtop=(box.centerx, y))
                y += font.get_height()

        row_height = (STATS.bottom - 10 - columns[0].bottom - 6) // 6
        top = columns[0].bottom + 6
        value_font = plain_font(TEXT_22)
        label_font = match_font(TEXT_13)
        for index, (label, ours, theirs, kind) in enumerate(stat_rows(team, opponent)):
            y = top + index * row_height
            cy = y + row_height // 2
            pygame.draw.line(surface, MATCH_PANEL_EDGE_SOFT, (STATS.left + 16, y), (STATS.right - 16, y))
            blit_text(surface, label_font, label, MATCH_MUTED, STATS, center=(STATS.centerx, cy))
            our_value, their_value = _row_value(ours), _row_value(theirs)
            scale = max(our_value, their_value, 1)
            for side, value, color in ((0, our_value, accent), (1, their_value, opponent_accent)):
                track = pygame.Rect(left_edge - bar_max if side == 0 else right_edge, cy - 8, bar_max, 16)
                pixel.inset(surface, track)
                width = round((bar_max - 4) * value / scale) if value > 0 else 0
                if width:
                    inner = track.inflate(-4, -4)
                    bar = pygame.Rect(inner.right - width if side == 0 else inner.left, inner.top,
                                      width, inner.height)
                    pygame.draw.rect(surface, color, bar)
                    pygame.draw.rect(surface, mix(color, MATCH_TEXT, 0.45),
                                     (bar.left, bar.top, bar.width, pixel.DOT))
                other = their_value if side == 0 else our_value
                leads = value < other if kind == "turnover" else value > other
                text = f"{value} yd" if kind in ("total", "run", "pass", "long") else str(value)
                ink = MATCH_TEXT if leads else MATCH_MUTED
                if side == 0:
                    blit_text(surface, value_font, text, ink, STATS, midright=(track.left - 10, cy))
                else:
                    blit_text(surface, value_font, text, ink, STATS, midleft=(track.right + 10, cy))

    def _draw_bye_panel(self, surface, state, accent: pygame.Color) -> None:
        self._panel(surface, STATS)
        blit_text(surface, plain_font(TEXT_17), f"WEEK {state.game_number}", MATCH_TEXT, STATS,
                  midleft=(STATS.left + 14, STATS.top + 20))
        blit_text(surface, plain_font(TEXT_44), "NO GAME PLAYED", MATCH_MUTED, STATS,
                  center=(STATS.centerx, STATS.top + 104))
        message = state.transition_message or (
            "Bye Week skipped week 10 without a score or win/loss. "
            "The regular season is complete: on to the playoffs."
            if state.game_number >= 10 else
            f"Bye Week skipped week {state.game_number} without a win or loss. "
            f"Next up: the shop before week {state.game_number + 1}."
        )
        blit_wrapped(surface, message, pygame.Rect(STATS.left + 60, STATS.top + 156, STATS.width - 120, 110),
                     (TEXT_17, TEXT_16, TEXT_15, TEXT_14), MATCH_MUTED, max_lines=4)

    def _draw_season(self, surface, state, variant: ResultVariant, accent: pygame.Color) -> None:
        self._panel(surface, SEASON)
        blit_text(surface, plain_font(TEXT_17), "SEASON", MATCH_TEXT, SEASON,
                  midleft=(SEASON.left + 14, SEASON.top + 20))
        blit_text(surface, plain_font(TEXT_30), f"{state.wins}-{state.losses}", MATCH_TEXT, SEASON,
                  midright=(SEASON.right - 16, SEASON.top + 21))
        history: dict[int, FootballSeasonGame] = {game.game_number: game for game in state.season_history}
        # 84px tiles fit WK10, the widest abbreviation (WRNG), and the chip without overlap.
        width, height, gap = TILE_WIDTH, 64, TILE_GAP
        grid_left = SEASON.left + (SEASON.width - (5 * width + 4 * gap)) // 2
        grid_top = SEASON.top + 48
        for number in range(1, 11):
            tile = pygame.Rect(grid_left + (number - 1) % 5 * (width + gap),
                               grid_top + (number - 1) // 5 * (height + gap), width, height)
            rival = (state.regular_season_teams[number - 1]
                     if len(state.regular_season_teams) >= number else None)
            self._draw_tile(surface, tile, number, history.get(number), number == state.game_number,
                            rival)

        strikes_y = grid_top + 2 * height + gap + 34
        if state.playoffs is not None:
            self._draw_playoff_path(surface, state.playoffs, state.playoff_round,
                                    pygame.Rect(SEASON.left + 16, strikes_y - 22, SEASON.width - 32, 50))
        else:
            self._draw_losses(surface, state, variant, strikes_y)

        scored = sum(game.team_score or 0 for game in state.season_history)
        allowed = sum(game.opponent_score or 0 for game in state.season_history)
        totals = f"POINTS FOR {scored}  ·  AGAINST {allowed}"
        totals_box = pygame.Rect(SEASON.left + 16, SEASON.bottom - 40, SEASON.width - 32, 28)
        pygame.draw.line(surface, MATCH_PANEL_EDGE_SOFT, (totals_box.left, totals_box.top - 6),
                         (totals_box.right, totals_box.top - 6))
        font = match_font(TEXT_13)
        blit_text(surface, *fitted(font, totals, totals_box.width), MATCH_MUTED, totals_box,
                  center=totals_box.center)

    def _draw_losses(self, surface, state, variant: ResultVariant, strikes_y: int) -> None:
        blit_text(surface, plain_font(TEXT_15), "LOSSES", MATCH_MUTED, SEASON,
                  midleft=(SEASON.left + 22, strikes_y))
        strikes_left = SEASON.left + 104
        for index in range(3):
            strike = pygame.Rect(strikes_left + index * 52, strikes_y - 15, 42, 30)
            filled = index < state.losses
            if filled:
                pixel.rect(surface, mix(RESULT_FIRED_RED, MATCH_PANEL_DEEP, 0.15), strike, border_radius=RADIUS_6)
                ink = MATCH_INK
            else:
                pixel.rect(surface, MATCH_PANEL_DEEP, strike, border_radius=RADIUS_6)
                pixel.rect(surface, MATCH_PANEL_EDGE_SOFT, strike, STROKE_2, border_radius=RADIUS_6)
                ink = MATCH_PANEL_EDGE_SOFT
            cx, cy = strike.center
            pygame.draw.line(surface, ink, (cx - 7, cy - 7), (cx + 7, cy + 7), STROKE_4)
            pygame.draw.line(surface, ink, (cx - 7, cy + 7), (cx + 7, cy - 7), STROKE_4)
        if variant in (ResultVariant.REGULAR, ResultVariant.REGULAR_BYE, ResultVariant.FIRED):
            note = {0: "3 LOSSES ENDS THE RUN", 1: "2 MORE ENDS THE RUN",
                    2: "1 MORE ENDS THE RUN"}.get(state.losses, "RUN OVER")
            note_box = pygame.Rect(strikes_left + 3 * 52 + 4, strikes_y - 10,
                                   SEASON.right - 16 - strikes_left - 3 * 52 - 4, 20)
            note_font = match_font(TEXT_12)
            blit_text(surface, *fitted(note_font, note, note_box.width),
                      RESULT_FIRED_RED if state.losses >= 2 else MATCH_MUTED, note_box,
                      midleft=(note_box.left, strikes_y))


    @staticmethod
    def _draw_playoff_path(surface, bracket: FootballPlayoffBracketState,
                           current: FootballPlayoffRound | None, rect: pygame.Rect) -> None:
        """PLAYOFFS label and one tile per round: W/L and score, NEXT, or pending."""
        blit_text(surface, plain_font(TEXT_15), "PLAYOFFS", MATCH_MUTED, SEASON,
                  midleft=(rect.left + 6, rect.centery))
        labels = {FootballPlayoffRound.QUARTERFINAL: "QF", FootballPlayoffRound.SEMIFINAL: "SF",
                  FootballPlayoffRound.CHAMPIONSHIP: "FINAL"}
        left = rect.left + 100
        gap = 8
        width = (rect.right - left - 2 * gap) // 3
        next_round = None if bracket.human_eliminated else bracket.next_human_round
        for index, playoff_round in enumerate(FootballPlayoffRound):
            tile = pygame.Rect(left + index * (width + gap), rect.top, width, rect.height)
            game = bracket.human_game(playoff_round)
            decided = game is not None and game.decided
            won = decided and game.winner_seed == bracket.human_seed
            if decided:
                tone = MATCH_GOLD if won else RESULT_FIRED_RED
                fill, edge = mix(tone, MATCH_PANEL_DEEP, 0.8), mix(tone, MATCH_PANEL_DEEP, 0.3)
            elif playoff_round is next_round:
                fill, edge = MATCH_PANEL_DEEP, MATCH_GOLD
            else:
                fill, edge = mix(MATCH_PANEL_DEEP, MATCH_PANEL, 0.5), MATCH_PANEL_EDGE_SOFT
            pixel.rect(surface, fill, tile, border_radius=RADIUS_8)
            pixel.rect(surface, edge, tile, STROKE_2 if decided or playoff_round is next_round else STROKE_1,
                             border_radius=RADIUS_8)
            if playoff_round is current:
                pixel.rect(surface, MATCH_TEXT, tile.inflate(6, 6), STROKE_2, border_radius=RADIUS_10)
            blit_text(surface, match_font(TEXT_11), labels[playoff_round], MATCH_MUTED, tile,
                      topleft=(tile.left + 7, tile.top + 4))
            if game is not None:
                rival = bracket.team(game.opponent_of(bracket.human_seed)).ai_team
                if rival is not None:
                    _draw_rival_tag(surface, tile, rival, dim=False)
            if decided:
                assert game is not None
                opponent = game.opponent_of(bracket.human_seed)
                word = "W" if won else "L"
                blit_text(surface, plain_font(TEXT_22), word, MATCH_GOLD if won else RESULT_FIRED_RED, tile,
                          midright=(tile.centerx - 4, tile.centery + 4))
                score = f"{game.score_for(bracket.human_seed)}-{game.score_for(opponent)}"
                score += " OT" if game.overtime else ""
                font = match_font(TEXT_11)
                blit_text(surface, *fitted(font, score, tile.width // 2 - 6), MATCH_MUTED, tile,
                          midleft=(tile.centerx + 2, tile.centery + 5))
            elif playoff_round is next_round:
                blit_text(surface, match_font(TEXT_13), "NEXT", MATCH_GOLD, tile,
                          center=(tile.centerx, tile.centery + 5))
            else:
                pygame.draw.circle(surface, MATCH_PANEL_EDGE_SOFT, (tile.centerx, tile.centery + 5), 3)


    @staticmethod
    def _draw_tile(surface, tile: pygame.Rect, number: int, game: FootballSeasonGame | None,
                   current: bool, rival: FootballAITeam | None = None) -> None:
        outcome = game.outcome if game is not None else None
        if outcome is FootballSeasonOutcome.WIN:
            fill, edge, ink = (mix(MATCH_GOLD, MATCH_PANEL_DEEP, 0.8),
                               mix(MATCH_GOLD, MATCH_PANEL_DEEP, 0.3), MATCH_GOLD)
        elif outcome is FootballSeasonOutcome.LOSS:
            fill, edge, ink = (mix(RESULT_FIRED_RED, MATCH_PANEL_DEEP, 0.82),
                               mix(RESULT_FIRED_RED, MATCH_PANEL_DEEP, 0.4), RESULT_FIRED_RED)
        elif outcome is FootballSeasonOutcome.BYE:
            fill, edge, ink = MATCH_PANEL_DEEP, MATCH_PANEL_EDGE, MATCH_MUTED
        else:
            fill, edge, ink = mix(MATCH_PANEL_DEEP, MATCH_PANEL, 0.5), MATCH_PANEL_EDGE_SOFT, MATCH_DIM
        pixel.rect(surface, fill, tile, border_radius=RADIUS_8)
        pixel.rect(surface, edge, tile, STROKE_1 if outcome is None else STROKE_2, border_radius=RADIUS_8)
        if current:
            pixel.rect(surface, MATCH_TEXT, tile.inflate(6, 6), STROKE_2, border_radius=RADIUS_10)
        blit_text(surface, match_font(TILE_FONT_SIZE), f"WK{number}", MATCH_MUTED if game else MATCH_MUTED,
                  tile, topleft=(tile.left + 5, tile.top + 3))
        if rival is not None:
            _draw_rival_tag(surface, tile, rival, dim=game is None, font_size=TILE_FONT_SIZE, chip_below=True)
        if outcome is None:
            pygame.draw.circle(surface, MATCH_PANEL_EDGE_SOFT, (tile.centerx, tile.centery + 2), 3)
            return
        word = outcome.value
        blit_text(surface, plain_font(TEXT_26 if outcome is not FootballSeasonOutcome.BYE else TEXT_20), word, ink,
                  tile, center=(tile.centerx, tile.centery + 4))
        if game is not None and game.team_score is not None:
            score = f"{game.team_score}-{game.opponent_score}" + (" OT" if game.overtime else "")
            font = match_font(TEXT_11)
            blit_text(surface, *fitted(font, score, tile.width - 6), MATCH_MUTED, tile,
                      midbottom=(tile.centerx, tile.bottom - 2))

    # -- footer --------------------------------------------------------------------

    @staticmethod
    def _draw_key_hint(surface) -> None:
        font = match_font(TEXT_12)
        cap = pygame.Rect(0, 0, font.size("ENTER")[0] + 14, 26)
        cap.midleft = (PRIMARY_RECT.right + 16, PRIMARY_RECT.centery)
        cap = pixel.keycap(surface, cap)
        blit_text(surface, font, "ENTER", MATCH_INK, cap, center=cap.center)


def _draw_name(surface, name: str, block: pygame.Rect, *, right: bool = False) -> int:
    """A team's whole name at the top of its hero block: the 5x7 font, else the narrow
    one, on up to two lines. Returns the bottom of the last line."""
    font, lines = fit_wrapped(name.upper(), block.width, (TEXT_22, TEXT_15), 2)
    y = block.top + 6
    for line in lines:
        anchor = {"topright": (block.right, y)} if right else {"topleft": (block.left, y)}
        blit_text(surface, font, line, MATCH_TEXT, block, **anchor)
        y += font.get_height()
    return y


def _draw_rival_tag(surface, tile: pygame.Rect, rival: FootballAITeam, *, dim: bool,
                    font_size: int = TEXT_11, chip_below: bool = False) -> None:
    """The opponent's abbreviation in a tile's top-right corner, with the color chip
    beside it (or under it, in a tile too narrow for both)."""
    font = match_font(font_size)
    chip = pygame.Rect(0, 0, 12, 9)
    chip.topright = (tile.right - 6, tile.top + (22 if chip_below else 6))
    draw_team_chip(surface, chip, opponent_colors(rival))
    blit_text(surface, font, rival.abbreviation, MATCH_MUTED if dim else MATCH_MUTED, tile,
              topright=(tile.right - 4 if chip_below else chip.left - 4, tile.top + 3))
