"""The practice match's full-screen pages and popups: setup, the one-time picture page, the scheme
popup, the playbook, and the result box."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import pygame

from src.engine.football_enums import FootballCardFamily, FootballPosition
from src.engine.practice_rules import (
    AVERAGE_POWER, DEFENDERS, EFFECTS, FULL_BARS, LEADS, SCHEME_STOP, SchemeReading, even_card,
)
from src.engine.practice_teams import PracticeRival, PracticeTeam
from src.ui import pixel, style
from src.ui.football_lead_scene import stand_in
from src.ui.football_ui_kit import blit_text, fitting_font, narrow_font, plain_font
from src.ui.play_symbols import dark_color, family_color
from src.ui.practice_card import (
    EFFECT_COLORS, PLAYER_NAMES, draw_bars, draw_frame, draw_matrix, draw_person, draw_range, draw_symbol, draw_yards,
    moved_color,
)
from src.ui.practice_field import TeamLook
from src.ui.style import (
    INK, MUTED, PANEL, PANEL_LO, RED_TEXT, TEXT_17, TEXT_27, TEXT_46, TEXT_56, TURF_BACK_TEXT, WHITE, YELLOW,
)
from src.ui.team_helmet import draw_team_helmet

F, P = FootballCardFamily, FootballPosition
PICK_A_PLAY = "Pick a play. It lands in the green box."
DEFENDER_NAMES = {P.D_LINE: "D-LINE", P.LINEBACKERS: "LINEBACKERS", P.SAFETIES: "SAFETIES", P.CORNERBACKS: "CORNERBACKS"}

# -- setup --------------------------------------------------------------------------------------

TEAM_CARDS = tuple(pygame.Rect(40 + 408 * index, 96, 384, 372) for index in range(3))
RIVAL_PANEL = pygame.Rect(40, 506, 1200, 180)
_STARS = {"balanced": (P.RB, P.QB), "run": (P.O_LINE, P.RB), "pass": (P.QB, P.WR)}
_BANDS = {"balanced": style.PANEL_EDGE, "run": style.CARD_RUN_ART, "pass": style.CARD_PASS_ART}
_BACKS = {"balanced": PANEL_LO, "run": style.CARD_RUN_DARK, "pass": style.CARD_PASS_DARK}


def draw_setup(surface: pygame.Surface, teams: Sequence[PracticeTeam], selected: int | None, you: TeamLook,
               rival: PracticeRival, them: TeamLook) -> None:
    surface.blit(pixel.turf_field(surface.get_size()), (0, 0))
    page = surface.get_rect()
    blit_text(surface, plain_font(TEXT_46), "PICK YOUR TEAM", YELLOW, page, midtop=(page.centerx, 26))
    for index, (team, box) in enumerate(zip(teams, TEAM_CARDS)):
        _draw_team(surface, team, box, you, index == selected)
    pixel.panel(surface, RIVAL_PANEL)
    draw_team_helmet(surface, pygame.Rect(60, 516, 190, 160), them.name, them.primary, them.secondary, height=124)
    room = pygame.Rect(280, 516, 410, 160)
    blit_text(surface, plain_font(TEXT_17), "YOU PLAY THE", MUTED, room, topleft=(room.left, room.top + 22))
    name = them.name.upper()
    blit_text(surface, fitting_font(name, room.width, TEXT_56, TEXT_46, TEXT_27), name, WHITE, room,
              midleft=(room.left, room.centery + 4))
    x = room.left
    for position in LEADS.values():
        power = rival.team.power[position]
        words = f"{PLAYER_NAMES[position]} {power}"
        x = blit_text(surface, narrow_font(), words, moved_color(power, AVERAGE_POWER), room,
                      midleft=(x, room.bottom - 26)).right + 18
    draw_labels(surface, rival, pygame.Rect(710, 516, 510, 160), size=TEXT_27, stacked=True)


def draw_labels(surface: pygame.Surface, rival: PracticeRival, area: pygame.Rect, *, size: int,
                stacked: bool = False) -> None:
    """The rival's two labels: red for run things, blue for pass things."""
    for index, (label, run) in enumerate(zip(rival.labels, (rival.run_heavy, rival.blitz_heavy))):
        box = pygame.Rect(0, 0, area.width if stacked else (area.width - 16) // 2, 58 if stacked else area.height)
        if stacked:
            box.midtop = (area.centerx, area.top + 16 + 70 * index)
        else:
            box.topleft = (area.left + index * (box.width + 16), area.top)
        pixel.rect(surface, INK, box.inflate(4, 4), border_radius=style.RADIUS_8)
        pixel.rect(surface, style.CARD_RUN_DARK if run else style.CARD_PASS_DARK, box, border_radius=style.RADIUS_8)
        blit_text(surface, plain_font(size), label, WHITE, box, center=box.center)


def _draw_team(surface: pygame.Surface, team: PracticeTeam, box: pygame.Rect, you: TeamLook, selected: bool) -> None:
    pixel.rect(surface, INK, box.inflate(16, 16), border_radius=style.RADIUS_12)
    pixel.rect(surface, YELLOW if selected else style.RARITY_COLORS["common"], box.inflate(10, 10),
               border_radius=style.RADIUS_12)
    surface.fill(PANEL, box)
    band = pygame.Rect(box.left, box.top, box.width, 46)
    surface.fill(_BANDS[team.team_id], band)
    blit_text(surface, plain_font(TEXT_27), team.name, WHITE, band, center=band.center)
    art = pygame.Rect(box.left, band.bottom, box.width, 130)
    surface.fill(_BACKS[team.team_id], art)
    for index, position in enumerate(_STARS[team.team_id]):
        half = pygame.Rect(art.left + index * art.width // 2, art.top, art.width // 2, art.height)
        draw_person(surface, stand_in(position, *you.colors), half, tag=pygame.Rect(half.left, half.top, 1, 1))
    for index, family in enumerate(LEADS):
        column = pygame.Rect(box.left + index * box.width // 4, art.bottom, box.width // 4, 112)
        draw_symbol(surface, family, 34, midtop=(column.centerx - 18, column.top + 14))
        blit_text(surface, plain_font(TEXT_27), str(team.count(family)), WHITE, column,
                  midleft=(column.centerx + 6, column.top + 33))
        power = team.power[LEADS[family]]
        blit_text(surface, narrow_font(), PLAYER_NAMES[LEADS[family]], MUTED, column,
                  center=(column.centerx, column.top + 66))
        blit_text(surface, narrow_font(), f"{power} power", moved_color(power, AVERAGE_POWER), column,
                  center=(column.centerx, column.top + 86))
    names = [EFFECTS[card.effect].name for card in team.specials]
    colors = [EFFECT_COLORS[card.effect] for card in team.specials]
    rows = (names[:3], names[3:])
    y = art.bottom + 112
    for row, words in enumerate(rows):
        widths = [narrow_font().size(word)[0] + 18 for word in words]
        x = box.centerx - (sum(widths) + 8 * (len(widths) - 1)) // 2
        for index, (word, wide) in enumerate(zip(words, widths)):
            chip = pygame.Rect(x, y + 34 * row, wide, 26)
            surface.fill(colors[index + 3 * row], chip)
            blit_text(surface, narrow_font(), word, WHITE, chip, center=chip.center)
            x += wide + 8


# -- the picture page and the playbook ---------------------------------------------------------------

INTRO_BUTTON = pygame.Rect(500, 622, 280, 60)
PLAYBOOK_PANEL = pygame.Rect(28, 84, 1224, 572)
PLAYBOOK_PAGES = tuple(pygame.Rect(52 + 298 * index, 156, 282, 408) for index in range(4))
PLAYBOOK_BUTTON = pygame.Rect(530, 582, 220, 56)


def draw_intro(surface: pygame.Surface) -> None:
    """One play's matrix, its green box, and one sentence, shown once."""
    surface.blit(pixel.turf_field(surface.get_size()), (0, 0))
    page, family = surface.get_rect(), F.INSIDE_RUN
    blit_text(surface, plain_font(TEXT_46), family.label.upper(), YELLOW, page, midtop=(page.centerx, 32))
    left, right = pygame.Rect(110, 120, 500, 360), pygame.Rect(670, 120, 500, 360)
    for panel, title in ((left, "AGAINST THEIR SCHEME"), (right, "WHERE IT LANDS")):
        pixel.panel(surface, panel)
        blit_text(surface, plain_font(TEXT_27), title, WHITE, panel, center=(panel.centerx, panel.top + 36))
    draw_matrix(surface, family, pygame.Rect(left.left + 40, left.top + 84, 420, 230), defense=False)
    card = even_card(family)
    draw_yards(surface, card.low, card.high, WHITE, pygame.Rect(right.left, right.top + 110, right.width, 60))
    draw_range(surface, card.play, card.low, card.high, pygame.Rect(right.left + 50, right.top + 200, 400, 30))
    blit_text(surface, plain_font(TEXT_27), PICK_A_PLAY.upper(), TURF_BACK_TEXT, page, center=(page.centerx, 548))


def draw_playbook(surface: pygame.Surface) -> None:
    """The four plays' defaults: range, even matchup, chances, and matrix."""
    draw_veil(surface)
    pixel.panel(surface, PLAYBOOK_PANEL, fill=PANEL_LO)
    blit_text(surface, plain_font(TEXT_46), "PLAYBOOK", YELLOW, PLAYBOOK_PANEL,
              midtop=(PLAYBOOK_PANEL.centerx, PLAYBOOK_PANEL.top + 18))
    for family, box in zip(LEADS, PLAYBOOK_PAGES):
        card = even_card(family)
        draw_frame(surface, box.inflate(-14, -14), family_color(family))
        room = box.inflate(-14, -14)
        band = pygame.Rect(room.left, room.top, room.width, 40)
        surface.fill(family_color(family), band)
        blit_text(surface, plain_font(TEXT_17), family.label.upper(), WHITE, band, center=band.center)
        yards = pygame.Rect(room.left, band.bottom + 8, room.width, 46)
        draw_yards(surface, card.low, card.high, WHITE, yards)
        draw_range(surface, card.play, card.low, card.high, pygame.Rect(room.left + 14, yards.bottom + 4, room.width - 28, 20))
        who = f"{PLAYER_NAMES[LEADS[family]]} faces the {DEFENDER_NAMES[DEFENDERS[family]]}"
        lines = [who, f"BIG PLAY {card.big_play}%   TURNOVER {card.turnover}%",
                 f"{'LOSS' if family.is_run else 'SACK'} {card.loss}%" + (f"   MISS {card.miss}%" if card.miss else "")]
        for index, line in enumerate(lines):
            blit_text(surface, narrow_font(), line, MUTED if not index else WHITE, room,
                      center=(room.centerx, yards.bottom + 46 + 22 * index))
        draw_matrix(surface, family, pygame.Rect(room.left + 6, room.bottom - 172, room.width - 12, 164), defense=False)


# -- the scheme popup -------------------------------------------------------------------------------

SCHEME_PANEL = pygame.Rect(60, 88, 1160, 616)
SCHEME_CARDS = tuple(pygame.Rect(98 + 276 * index, 254, 256, 418) for index in range(4))


def draw_veil(surface: pygame.Surface) -> None:
    veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    veil.fill(style.PRACTICE_VEIL)
    surface.blit(veil, (0, 0))


def draw_scheme_popup(surface: pygame.Surface, schemes: Sequence[SchemeReading], selected: int | None,
                      team: PracticeTeam, you: TeamLook, them: TeamLook, rival: PracticeRival) -> None:
    draw_veil(surface)
    pixel.panel(surface, SCHEME_PANEL, fill=PANEL_LO)
    blit_text(surface, plain_font(TEXT_46), "WHAT WILL YOU STOP?", YELLOW, SCHEME_PANEL,
              midtop=(SCHEME_PANEL.centerx, SCHEME_PANEL.top + 18))
    row = pygame.Rect(SCHEME_PANEL.left + 38, SCHEME_PANEL.top + 78, SCHEME_PANEL.width - 76, 40)
    name = pygame.Rect(row.left, row.top, 400, row.height)
    words = them.name.upper()
    blit_text(surface, fitting_font(words, name.width, TEXT_27, TEXT_17), words, WHITE, name,
              midright=(name.right, name.centery))
    draw_labels(surface, rival, pygame.Rect(name.right + 20, row.top, 540, row.height), size=TEXT_17)
    for index, (scheme, box) in enumerate(zip(schemes, SCHEME_CARDS)):
        _draw_scheme(surface, scheme, box, you, team.power[DEFENDERS[scheme.family]], index == selected)


def _draw_scheme(surface: pygame.Surface, scheme: SchemeReading, box: pygame.Rect, you: TeamLook,
                 power: int, selected: bool) -> None:
    family = scheme.family
    draw_frame(surface, box, style.RARITY_COLORS["common"], selected=selected)
    band = pygame.Rect(box.left, box.top, box.width, 40)
    surface.fill(family_color(family), band)
    blit_text(surface, plain_font(TEXT_17), family.label.upper(), WHITE, band, center=band.center)
    art = pygame.Rect(box.left, band.bottom, box.width, 138)
    surface.fill(dark_color(family), art)
    if selected:  # pointed at: its matrix takes the picture's place
        draw_matrix(surface, family, art.inflate(-8, -8), defense=True)
    else:
        name = f"{DEFENDER_NAMES[DEFENDERS[family]]} {power}"
        tag = pygame.Rect((0, 0), narrow_font().size(name)).inflate(10, 2)
        tag.topright = art.topright
        draw_person(surface, stand_in(DEFENDERS[family], *you.colors), art, defense=True, tag=tag)
        surface.fill(INK, tag)
        blit_text(surface, narrow_font(), name, WHITE, tag, center=tag.center)
    stops = pygame.Rect(box.left, art.bottom, box.width, 92)
    blit_text(surface, plain_font(TEXT_17), "STOPS", MUTED, stops, midtop=(stops.centerx, stops.top + 8))
    draw_symbol(surface, family, 50, defense=True, center=(stops.left + 52, stops.top + 58))
    number = blit_text(surface, plain_font(TEXT_56), f"-{scheme.stops}", moved_color(scheme.stops, SCHEME_STOP), stops,
                       midleft=(stops.left + 88, stops.top + 60))
    blit_text(surface, plain_font(TEXT_17), "YARDS", WHITE, stops, midleft=(number.right + 8, stops.top + 66))
    beaten = pygame.Rect(box.left + 12, stops.bottom + 4, box.width - 24, 62)
    pixel.rect(surface, style.MATCHUP_LOSES, beaten, border_radius=style.RADIUS_8)
    blit_text(surface, plain_font(TEXT_17), "BEATEN BY", WHITE, beaten, midleft=(beaten.left + 16, beaten.centery))
    draw_symbol(surface, scheme.beaten_by, 46, center=(beaten.right - 44, beaten.centery))
    draw_bars(surface, 2 * scheme.bars, pygame.Rect(box.left + 38, beaten.bottom + 18, box.width - 76, 14))
    tired = scheme.bars < FULL_BARS
    blit_text(surface, narrow_font() if tired else plain_font(TEXT_17), "TIRED: USED LAST DRIVE" if tired else "STAMINA",
              RED_TEXT if tired else MUTED, box, center=(box.centerx, beaten.bottom + 52))


# -- the box after a drive ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Notice:
    """One simple result: a title, a line, and what the button does next."""

    title: str
    color: pygame.Color
    line: str
    button: str
    second: str | None = None  # another button: only at the end of the match


NOTICE_BOX = pygame.Rect(320, 220, 640, 280)


def notice_buttons(notice: Notice) -> list[pygame.Rect]:
    labels = [notice.button] + ([notice.second] if notice.second else [])
    width, gap = 280, 20
    left = NOTICE_BOX.centerx - (len(labels) * width + (len(labels) - 1) * gap) // 2
    return [pygame.Rect(left + index * (width + gap), NOTICE_BOX.bottom - 84, width, 60) for index in range(len(labels))]


def draw_notice(surface: pygame.Surface, notice: Notice) -> None:
    pixel.rect(surface, INK, NOTICE_BOX.inflate(16, 16), border_radius=style.RADIUS_12)
    pixel.rect(surface, notice.color, NOTICE_BOX.inflate(6, 6), border_radius=style.RADIUS_12)
    pixel.rect(surface, PANEL, NOTICE_BOX.inflate(-4, -4), border_radius=style.RADIUS_8)
    room = NOTICE_BOX.inflate(-48, -20)
    blit_text(surface, fitting_font(notice.title, room.width, TEXT_46, TEXT_27, TEXT_17), notice.title, notice.color, room,
              center=(room.centerx, room.top + (56 if notice.line else 78)))
    if notice.line:
        blit_text(surface, fitting_font(notice.line, room.width, TEXT_27, TEXT_17), notice.line, WHITE, room,
                  center=(room.centerx, room.top + 122))


