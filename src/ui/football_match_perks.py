"""Match-screen perk pieces: the ready/used tray and the Read Keys panel.

Everything reads the match state and the pure perk history; nothing here changes
rules. The tray shows one chip per perk the human's roster carries (limited ones
with a READY / USED dot, Momentum and Hot Hand with their bonus so far), a hover
tooltip, and a click popup with the full rules. The Read Keys panel shows the
rival's offensive hand while the human picks a scheme.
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
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_EDGE_SOFT,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    RADIUS_7,
    RADIUS_10,
    STROKE_2,
    TEXT_9,
    TEXT_10,
    TEXT_11,
    TEXT_12,
    TEXT_13,
    TEXT_14,
    TEXT_20,
)
from src.engine.football import FootballCardCopy, FootballMatchState
from src.engine.football_enums import FootballPlayerPerkKind, FootballPosition, FootballTeamSide
from src.engine.football_perk_context import opponent, perk_history, team_perks
from src.engine.football_player_catalog import FootballPerkLimit, FootballPlayerPerk
from src.ui.football_card_faces import card_edge, copy_face, draw_mini_face
from src.ui.football_lead_scene import Looks
from src.ui.football_ui_kit import fitted, blit_text, mix, match_font, plain_font
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.text import fit_text

READY, USED = "READY", "USED"
READ_KEYS_TITLE = "READ KEYS"
STATUS_COLORS = {READY: MATCH_GOOD, USED: MATCH_MUTED}
_SCOPES = {FootballPerkLimit.DRIVE: "drive", FootballPerkLimit.HALF: "half", FootballPerkLimit.GAME: "game"}


@dataclass(frozen=True)
class PerkStatus:
    position: FootballPosition
    perk: FootballPlayerPerk
    status: str  # READY or USED


def limited_perk_statuses(match: FootballMatchState, side: FootballTeamSide) -> list[PerkStatus]:
    """Each limited perk the team carries and whether it can still fire."""
    history = perk_history(match)
    statuses = []
    order = list(FootballPosition)
    for kind, (position, perk) in sorted(
        team_perks(match, side).items(), key=lambda item: order.index(item[1][0])
    ):
        if perk.limit in _SCOPES:
            used = history.used(kind, side, _SCOPES[perk.limit])
            statuses.append(PerkStatus(position, perk, USED if used else READY))
    return statuses


def momentum_bonus(match: FootballMatchState, side: FootballTeamSide) -> float | None:
    """The power Momentum gives the team's RB right now (None without Momentum):
    +1 per first down on a play the RB leads or touchdown so far this game, up to its cap."""
    entry = team_perks(match, side).get(FootballPlayerPerkKind.MOMENTUM)
    if entry is None:
        return None
    perk = entry[1]
    count = perk_history(match).first_downs(side, FootballPosition.RB)
    return min(perk.value("cap"), perk.value("power") * count)


def hot_hand_bonus(match: FootballMatchState, side: FootballTeamSide) -> float | None:
    """The power Hot Hand gives the team's QB right now (None without Hot Hand):
    +2 per touchdown this game on a play the QB was in on, with no cap."""
    entry = team_perks(match, side).get(FootballPlayerPerkKind.HOT_HAND)
    if entry is None:
        return None
    perk = entry[1]
    return perk.value("power") * perk_history(match).touchdowns(side, FootballPosition.QB)


# The perks that grow during a game and show their bonus so far ('QB +4').
_GROWING = {
    FootballPlayerPerkKind.MOMENTUM: momentum_bonus,
    FootballPlayerPerkKind.HOT_HAND: hot_hand_bonus,
}


def growing_bonus(
    match: FootballMatchState, side: FootballTeamSide, kind: FootballPlayerPerkKind,
) -> float | None:
    """Momentum's or Hot Hand's power so far this game; None for other perks."""
    bonus = _GROWING.get(kind)
    return bonus(match, side) if bonus is not None else None


def bonus_status(bonus: float) -> str:
    """'NOW +3': Momentum's or Hot Hand's bonus so far, for tooltips and card backs."""
    from src.ui.football_player_perks import momentum_bonus_text

    return f"NOW {momentum_bonus_text(bonus)}"


def perk_status_for(match: FootballMatchState | None, side: FootballTeamSide,
                    kind: FootballPlayerPerkKind) -> str | None:
    """READY / USED for a limited perk, 'NOW +3' for Momentum and Hot Hand, else None."""
    if match is None:
        return None
    if kind in _GROWING:
        bonus = growing_bonus(match, side, kind)
        return None if bonus is None else bonus_status(bonus)
    return next(
        (item.status for item in limited_perk_statuses(match, side) if item.perk.kind is kind), None
    )


# -- the perk tray ---------------------------------------------------------------------

OFFENSE_POSITIONS = (
    FootballPosition.QB, FootballPosition.RB, FootballPosition.WR, FootballPosition.O_LINE,
)
TRAY_LABEL = "PERKS"
TRAY_CHIP_WIDTH = 44
TRAY_CHIP_HEIGHT = 22
TRAY_FONT_SIZE = TEXT_13
ALWAYS_ON = "ALWAYS ON"


@dataclass(frozen=True)
class TrayPerk:
    """One chip: a drafted specialist's perk, with a status when it is limited."""

    position: FootballPosition
    perk: FootballPlayerPerk
    status: str | None  # READY or USED; None for always-on perks
    transfer: bool = False  # the perk's player joined through a shop Transfer
    bonus: float | None = None  # Momentum's or Hot Hand's power so far this game
    rules_only: bool = False  # a badge's perk: its rules, without a status

    @property
    def chip_text(self) -> str:
        """'RB', or 'RB +3' for Momentum ('QB +4' for Hot Hand) once it has grown."""
        from src.ui.football_player_perks import momentum_bonus_text

        code = POSITION_SHORT[self.position]
        return f"{code} {momentum_bonus_text(self.bonus)}" if self.bonus else code

    @property
    def key(self) -> tuple[str, str]:
        return ("perk-chip", self.perk.kind.value)


def tray_perks(match: FootballMatchState, side: FootballTeamSide = FootballTeamSide.TEAM_A) -> list[TrayPerk]:
    """Every perk the team's roster carries, in position order (Basic players have none)."""
    limited = {item.perk.kind: item.status for item in limited_perk_statuses(match, side)}
    order = list(FootballPosition)
    roster = match.team_a if side is FootballTeamSide.TEAM_A else match.team_b
    return [
        TrayPerk(
            position, perk, limited.get(kind), roster.players[position].transfer is not None,
            growing_bonus(match, side, kind),
        )
        for kind, (position, perk) in sorted(
            team_perks(match, side).items(), key=lambda item: order.index(item[1][0])
        )
    ]


def tray_layout(rect: pygame.Rect, perks: list[TrayPerk]) -> tuple[pygame.Rect, list[pygame.Rect]]:
    """The PERKS label rect and one chip rect per perk: offense on top, defense below."""
    label_font = plain_font(TEXT_10)
    label = pygame.Rect((0, 0), label_font.size(TRAY_LABEL))
    label.midleft = (rect.left, rect.centery)
    left = label.right + 6
    rows = (rect.top, rect.top + TRAY_CHIP_HEIGHT + TRAY_ROW_GAP)
    chip_font = plain_font(TRAY_FONT_SIZE)
    edges = [left, left]
    chips = []
    for item in perks:
        row = 0 if item.position in OFFENSE_POSITIONS else 1
        # A chip grows only when its text (Momentum's 'RB +3') needs more room.
        width = max(TRAY_CHIP_WIDTH, chip_font.size(item.chip_text)[0] + 16)
        chips.append(pygame.Rect(edges[row], rows[row], width, TRAY_CHIP_HEIGHT))
        edges[row] += width + TRAY_CHIP_GAP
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
    """Position chips for every perk; limited ones carry a status dot. Returns (perk, rect)."""
    perks = tray_perks(match, side)
    if not perks:
        return []
    label_rect, chip_rects = tray_layout(rect, perks)
    blit_text(surface, plain_font(TEXT_10), TRAY_LABEL, MATCH_MUTED, label_rect.inflate(2, 2),
              center=label_rect.center)
    font = plain_font(TRAY_FONT_SIZE)
    for index, (item, chip) in enumerate(zip(perks, chip_rects)):
        text = item.chip_text
        lit = index in (hovered, open_index)
        # A ready perk's chip is green; always-on chips are plain (Momentum's bonus gold).
        live = item.status == READY
        color = STATUS_COLORS[item.status] if item.status is not None else MATCH_PANEL_EDGE
        edge = color if live or item.status is None else MATCH_PANEL_EDGE_SOFT
        fill = mix(MATCH_PANEL_DEEP, color, 0.3) if live else MATCH_PANEL_DEEP
        pixel.rect(surface, MATCH_PANEL_HIGH if lit else fill, chip)
        pixel.rect(surface, edge, chip, STROKE_2)
        if item.status is None:
            blit_text(surface, font, text, MATCH_GOLD if item.bonus else MATCH_TEXT, chip,
                      center=chip.center)
        else:
            pixel.rect(surface, color, (chip.left + 7, chip.centery - 3, 6, 6))
            blit_text(surface, font, text, MATCH_TEXT if live else MATCH_MUTED, chip,
                      midleft=(chip.left + 18, chip.centery))
        if index == focused:
            pixel.rect(surface, MATCH_FOCUS, chip.inflate(6, 6), STROKE_2)
    return list(zip(perks, chip_rects))


def tray_status_text(item: TrayPerk) -> str:
    if item.status is not None:
        return item.status
    return bonus_status(item.bonus) if item.bonus is not None else ALWAYS_ON


def tray_tooltip_lines(item: TrayPerk) -> tuple[str, str, str]:
    """(perk name, 'QB · 1/DRIVE · READY', card line), all from the wording module."""
    from src.ui.football_player_perks import limit_label, perk_card_line

    meta = [POSITION_SHORT[item.position]] + (["TRANSFER"] if item.transfer else [])
    meta += [text for text in (limit_label(item.perk),) if text]
    meta.append(tray_status_text(item))
    return item.perk.name.upper(), " · ".join(meta), perk_card_line(item.perk)


def _status_color(item: TrayPerk):
    """Green for a ready perk, gold for a grown Momentum or Hot Hand, else muted."""
    if item.status == READY:
        return MATCH_GOOD
    return MATCH_GOLD if item.bonus else MATCH_MUTED


def draw_tray_tooltip(surface: pygame.Surface, item: TrayPerk, anchor: pygame.Rect, top: int) -> pygame.Rect:
    """A compact two-row tooltip just under the scoreboard, left-aligned to its chip."""
    name, meta, line = tray_tooltip_lines(item)
    name_font, meta_font, line_font = plain_font(TEXT_14), plain_font(TEXT_12), plain_font(TEXT_13, False)
    gap = 12
    first = name_font.size(name)[0] + gap + meta_font.size(meta)[0]
    width = max(first, line_font.size(line)[0]) + 28
    rect = pygame.Rect(anchor.left - 12, top, width, 50)
    rect.right = min(rect.right, surface.get_width() - 12)
    rect.left = max(rect.left, 12)
    pixel.small_panel(surface, rect, MATCH_PANEL_DEEP, MATCH_PANEL_EDGE)
    name_rect = blit_text(surface, name_font, name, MATCH_GOLD, rect, topleft=(rect.left + 14, rect.top + 6))
    color = _status_color(item)
    blit_text(surface, meta_font, meta, color, rect, midleft=(name_rect.right + gap, name_rect.centery + 1))
    blit_text(surface, line_font, line, MATCH_TEXT, rect, topleft=(rect.left + 14, rect.top + 27))
    return rect


PERK_POPUP_WIDTH = 400
PERK_POPUP_CLOSE = "[ESC] CLOSE"


def draw_perk_popup(surface: pygame.Surface, item: TrayPerk, match: FootballMatchState,
                    topleft: tuple[int, int], side: FootballTeamSide = FootballTeamSide.TEAM_A) -> pygame.Rect:
    """The full rules, limit, and status, drawn like a Depth Chart card back."""
    from src.engine.football_player_catalog import player_type_for_id
    from src.ui.football_display import _POSITION_LABELS
    from src.ui.football_player_draft_view import draw_perk_heading, perk_heading_extra
    from src.ui.football_player_perks import perk_rules
    from src.ui.text import wrap_text_lines

    pad_x, pad_y = 12, 10
    inner_width = PERK_POPUP_WIDTH - pad_x * 2
    rules_font = plain_font(TEXT_13, False)
    lines = wrap_text_lines(perk_rules(item.perk), rules_font, inner_width)
    extra = perk_heading_extra(item.perk, item.status, inner_width)
    height = pad_y * 2 + 18 + 18 + extra + 8 + len(lines) * rules_font.get_height()
    height += 0 if item.rules_only else 10 + 20
    rect = pygame.Rect(topleft, (PERK_POPUP_WIDTH, height))
    rect.right = min(rect.right, surface.get_width() - 12)
    pixel.small_panel(surface, rect, MATCH_PANEL_HIGH, MATCH_PANEL_EDGE, 2)
    inner = rect.inflate(-pad_x * 2, -pad_y * 2)
    roster = match.team_a if side is FootballTeamSide.TEAM_A else match.team_b
    player = roster.players[item.position]
    player_type = player_type_for_id(player.player_type_id) if player.player_type_id else None
    owner = player_type.name.upper() if player_type is not None else player.name.upper()
    header_font = plain_font(TEXT_11)
    blit_text(surface, header_font, fit_text(f"{_POSITION_LABELS[item.position]} · {owner}",
                                             header_font, inner.width - 80),
              MATCH_MUTED, inner, topleft=inner.topleft)
    blit_text(surface, plain_font(TEXT_10), PERK_POPUP_CLOSE, MATCH_MUTED, inner, topright=inner.topright)
    heading = pygame.Rect(inner.left, inner.top + 18, inner.width, 18)
    y = draw_perk_heading(surface, heading, item.perk, item.status) + 8
    for index, line in enumerate(lines):
        blit_text(surface, rules_font, line, MATCH_TEXT, inner,
                  topleft=(inner.left, y + index * rules_font.get_height()))
    if item.rules_only:
        return rect
    chip_font = plain_font(TEXT_11)
    text = f"STATUS  {tray_status_text(item)}"
    chip = pygame.Rect(inner.left, inner.bottom - 20, chip_font.size(text)[0] + 14, 20)
    pixel.rect(surface, MATCH_PANEL_DEEP, chip, border_radius=RADIUS_10)
    color = MATCH_TEXT if item.status is None and not item.bonus else _status_color(item)
    blit_text(surface, chip_font, text, color, chip.inflate(2, 2), center=chip.center)
    return rect


def _mini_card(surface: pygame.Surface, rect: pygame.Rect, card_id: str, *, offensive: bool,
               looks: Looks | None = None, caption: str | None = None, highlight: bool = False) -> None:
    """A small card face (plus an optional caption above)."""
    # Only the card's own effect shows: a rival copy's upgrades stay secret.
    draw_mini_face(surface, rect, copy_face(FootballCardCopy("read-keys", card_id), offensive, looks),
                   edge=card_edge(card_id), selected=highlight, lit=False)
    if caption:
        tag_font = plain_font(TEXT_9)
        tag = pygame.Rect(0, 0, tag_font.size(caption)[0] + 12, 18)
        tag.midbottom = (rect.centerx, rect.top + 1)
        pixel.rect(surface, MATCH_FOCUS if highlight else MATCH_PANEL, tag, border_radius=RADIUS_7)
        blit_text(surface, tag_font, caption, MATCH_INK if highlight else MATCH_MUTED, tag, center=tag.center)


def _overlay_width(title: str, subtitle: str) -> int:
    """The narrowest overlay panel (at least 420) whose header shows both whole."""
    title_width = plain_font(TEXT_20).size(title)[0]
    subtitle_width = match_font(TEXT_12, False).size(subtitle)[0]
    return max(420, 18 + title_width + 14 + subtitle_width + 18)


def _overlay_panel(surface: pygame.Surface, rect: pygame.Rect, title: str, subtitle: str) -> pygame.Rect:
    """The match popup style, compact enough to sit over the field."""
    pixel.panel(surface, rect)
    title_font = plain_font(TEXT_20)
    title_rect = blit_text(surface, title_font, title, MATCH_GOLD, rect, topleft=(rect.left + 18, rect.top + 10))
    subtitle_font = match_font(TEXT_12, False)
    blit_text(surface, *fitted(subtitle_font, subtitle, rect.right - title_rect.right - 32),
              MATCH_MUTED, rect, midleft=(title_rect.right + 14, title_rect.centery + 1))
    pygame.draw.line(surface, MATCH_PANEL_EDGE_SOFT, (rect.left + 16, rect.top + 42),
                     (rect.right - 16, rect.top + 42))
    return pygame.Rect(rect.left + 16, rect.top + 52, rect.width - 32, rect.height - 62)


def read_keys_cards(match: FootballMatchState, side: FootballTeamSide = FootballTeamSide.TEAM_A) -> tuple[str, ...]:
    deck = getattr(match, f"{opponent(side).value}_offense_deck")
    return tuple(card.card_id for card in deck.hand) if deck is not None else ()


def has_read_keys(match: FootballMatchState, side: FootballTeamSide = FootballTeamSide.TEAM_A) -> bool:
    return FootballPlayerPerkKind.READ_KEYS in team_perks(match, side)


def draw_read_keys_panel(surface: pygame.Surface, field: pygame.Rect, match: FootballMatchState,
                         looks: Looks | None = None) -> pygame.Rect:
    """The rival's whole offensive hand, shown over the field while you set your defense:
    their players (``looks``) in their colors, and nothing about their energy."""
    cards = read_keys_cards(match)
    card_width, gap = 112, 12
    count = max(1, len(cards))
    subtitle = f"Rival's offensive hand · {len(cards)} card{'s' if len(cards) != 1 else ''} · [R] hide"
    width = min(field.width - 40, max(_overlay_width(READ_KEYS_TITLE, subtitle),
                                      count * (card_width + gap) - gap + 32))
    rect = pygame.Rect(0, 0, width, min(field.height - 20, 236))
    rect.center = field.center
    content = _overlay_panel(surface, rect, READ_KEYS_TITLE, subtitle)
    if not cards:
        blit_text(surface, match_font(TEXT_14), "The rival's hand is empty.", MATCH_MUTED, content,
                  midleft=(content.left, content.centery))
        return rect
    card_width = min(card_width, (content.width - gap * (len(cards) - 1)) // len(cards))
    total = len(cards) * card_width + gap * (len(cards) - 1)
    x = content.centerx - total // 2
    for card_id in cards:
        _mini_card(surface, pygame.Rect(x, content.top + 6, card_width, content.height - 8),
                   card_id, offensive=True, looks=looks)
        x += card_width + gap
    return rect
