"""The match's perk tray: a chip for each of the human's players with a perk, a hover
tooltip, and a click popup. A badge in the box under the field opens the same popup.

Everything reads the match state and the pure perk history; nothing here changes rules.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from src.ui import pixel
from src.ui.style import (
    TRAY_CHIP_GAP,
    TRAY_ROW_GAP,
    MATCH_FOCUS,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    STROKE_2,
    TEXT_10,
    TEXT_11,
    TEXT_12,
    TEXT_13,
    TEXT_14,
)
from src.engine.football import FootballMatchState
from src.engine.football_enums import FootballPosition, FootballTeamSide
from src.engine.football_player_catalog import FootballPlayerPerk, player_perks
from src.ui.football_ui_kit import blit_text, plain_font
from src.ui.football_player_perks import LEAD_RULE, POSITION_SHORT, perk_progress, perk_sentence
from src.ui.text import wrap_text_lines

# -- the perk tray ---------------------------------------------------------------------

OFFENSE_POSITIONS = (
    FootballPosition.QB, FootballPosition.RB, FootballPosition.WR, FootballPosition.O_LINE,
)
TRAY_LABEL = "PERKS"
TRAY_CHIP_WIDTH = 44
TRAY_CHIP_HEIGHT = 22
TRAY_FONT_SIZE = TEXT_13


@dataclass(frozen=True)
class TrayPerk:
    """One chip: a player and their perks, with what each is worth so far this match
    (``perk_progress``; None for most)."""

    position: FootballPosition
    perks: tuple[FootballPlayerPerk, ...]
    progress: tuple[str | None, ...]
    transfer: bool = False  # the player joined through a shop Transfer

    @property
    def title(self) -> str:
        return " + ".join(perk.name.upper() for perk in self.perks)

    @property
    def label(self) -> str:
        return f"PERKS {self.title}"

    @property
    def key(self) -> tuple[str, str]:
        return ("perk-chip", self.position.value)


def tray_perks(match: FootballMatchState, side: FootballTeamSide = FootballTeamSide.TEAM_A) -> list[TrayPerk]:
    """Every player of the team who has a perk, in position order."""
    roster = match.team_a if side is FootballTeamSide.TEAM_A else match.team_b
    return [
        TrayPerk(
            position, player_perks(player),
            tuple(perk_progress(match, side, position, kind) for kind in player.perks),
            player.transfer is not None,
        )
        for position in FootballPosition if (player := roster.players[position]).perks
    ]


def tray_layout(rect: pygame.Rect, perks: list[TrayPerk]) -> tuple[pygame.Rect, list[pygame.Rect]]:
    """The PERKS label rect and one chip rect per player: offense on top, defense below."""
    label_font = plain_font(TEXT_10)
    label = pygame.Rect((0, 0), label_font.size(TRAY_LABEL))
    label.midleft = (rect.left, rect.centery)
    left = label.right + 6
    rows = (rect.top, rect.top + TRAY_CHIP_HEIGHT + TRAY_ROW_GAP)
    edges = [left, left]
    chips = []
    for item in perks:
        row = 0 if item.position in OFFENSE_POSITIONS else 1
        chips.append(pygame.Rect(edges[row], rows[row], TRAY_CHIP_WIDTH, TRAY_CHIP_HEIGHT))
        edges[row] += TRAY_CHIP_WIDTH + TRAY_CHIP_GAP
    return label, chips


def draw_perk_tray(
    surface: pygame.Surface,
    rect: pygame.Rect,
    match: FootballMatchState,
    side: FootballTeamSide = FootballTeamSide.TEAM_A,
    *,
    focused: int | None = None,
    hovered: int | None = None,
    open_index: int | None = None,
) -> list[tuple[TrayPerk, pygame.Rect]]:
    """A position chip for each player with a perk. Returns (chip, rect)."""
    perks = tray_perks(match, side)
    if not perks:
        return []
    label_rect, chip_rects = tray_layout(rect, perks)
    blit_text(surface, plain_font(TEXT_10), TRAY_LABEL, MATCH_MUTED, label_rect.inflate(2, 2),
              center=label_rect.center)
    font = plain_font(TRAY_FONT_SIZE)
    for index, (item, chip) in enumerate(zip(perks, chip_rects)):
        lit = index in (hovered, open_index)
        pixel.rect(surface, MATCH_PANEL_HIGH if lit else MATCH_PANEL_DEEP, chip)
        pixel.rect(surface, MATCH_PANEL_EDGE, chip, STROKE_2)
        blit_text(surface, font, POSITION_SHORT[item.position], MATCH_TEXT, chip, center=chip.center)
        if index == focused:
            pixel.rect(surface, MATCH_FOCUS, chip.inflate(6, 6), STROKE_2)
    return list(zip(perks, chip_rects))


def tray_rows(item: TrayPerk) -> list[tuple[str, str]]:
    """(text, "name" / "progress" / "line") rows: each perk's name, its worth so far, and
    its sentence, all from the wording module."""
    rows = []
    for perk, progress in zip(item.perks, item.progress):
        rows.append((perk.name.upper(), "name"))
        if progress is not None:
            rows.append((progress, "progress"))
        rows.append((perk_sentence(perk), "line"))
    return rows


def draw_tray_tooltip(surface: pygame.Surface, item: TrayPerk, anchor: pygame.Rect, top: int) -> pygame.Rect:
    """A compact tooltip just under the scoreboard, left-aligned to its chip."""
    fonts = {"name": plain_font(TEXT_14), "progress": plain_font(TEXT_12), "line": plain_font(TEXT_13, False)}
    colors = {"name": MATCH_GOLD, "progress": MATCH_GOOD, "line": MATCH_TEXT}
    rows = tray_rows(item)
    width = max(fonts[kind].size(text)[0] for text, kind in rows) + 28
    height = 12 + sum(fonts[kind].get_height() + 3 for _text, kind in rows)
    rect = pygame.Rect(anchor.left - 12, top, width, height)
    rect.right = min(rect.right, surface.get_width() - 12)
    rect.left = max(rect.left, 12)
    pixel.small_panel(surface, rect, MATCH_PANEL_DEEP, MATCH_PANEL_EDGE)
    y = rect.top + 7
    for text, kind in rows:
        blit_text(surface, fonts[kind], text, colors[kind], rect, topleft=(rect.left + 14, y))
        y += fonts[kind].get_height() + 3
    return rect


PERK_POPUP_WIDTH = 400
PERK_POPUP_CLOSE = "[ESC] CLOSE"


def draw_perk_popup(surface: pygame.Surface, item: TrayPerk, topleft: tuple[int, int]) -> pygame.Rect:
    """The player's perks in plain words, with the main rule under them."""
    from src.ui.football_display import _POSITION_LABELS
    from src.ui.football_player_draft_view import draw_perk_heading, perk_heading_extra

    pad_x, pad_y = 12, 10
    inner_width = PERK_POPUP_WIDTH - pad_x * 2
    font = plain_font(TEXT_13, False)
    blocks = [(perk, progress, perk_heading_extra(perk, progress, inner_width),
               wrap_text_lines(perk_sentence(perk), font, inner_width))
              for perk, progress in zip(item.perks, item.progress)]
    line = font.get_height()
    height = pad_y * 2 + 18 + sum(18 + extra + 6 + len(lines) * line + 8 for _p, _s, extra, lines in blocks) + line
    rect = pygame.Rect(topleft, (PERK_POPUP_WIDTH, height))
    rect.right = min(rect.right, surface.get_width() - 12)
    pixel.small_panel(surface, rect, MATCH_PANEL_HIGH, MATCH_PANEL_EDGE, 2)
    inner = rect.inflate(-pad_x * 2, -pad_y * 2)
    owner = _POSITION_LABELS[item.position] + (" · TRANSFER" if item.transfer else "")
    blit_text(surface, plain_font(TEXT_11), owner, MATCH_MUTED, inner, topleft=inner.topleft)
    blit_text(surface, plain_font(TEXT_10), PERK_POPUP_CLOSE, MATCH_MUTED, inner, topright=inner.topright)
    y = inner.top + 18
    for perk, progress, _extra, lines in blocks:
        y = draw_perk_heading(surface, pygame.Rect(inner.left, y, inner.width, 18), perk, progress,
                              color=MATCH_GOLD) + 6
        for text in lines:
            blit_text(surface, font, text, MATCH_TEXT, inner, topleft=(inner.left, y))
            y += line
        y += 8
    blit_text(surface, font, LEAD_RULE, MATCH_MUTED, inner, topleft=(inner.left, y))
    return rect
