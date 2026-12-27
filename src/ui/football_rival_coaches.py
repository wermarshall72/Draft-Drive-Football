"""The rival's two head coaches, before a game (the shop's rival box) and during it (two
chips under the rival's name): their names, and what each does in a hover box.

A secret defense coach is only ever "SECRET", so nothing here may look different between
two of them: every word comes from ``football_head_coaches.rival_coach_name`` and
``rival_coach_line``.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from src.engine.football import FootballMatchState
from src.engine.football_coaches import (
    FootballCoachKind,
    FootballCoachPair,
    FootballCoachProfile,
    FootballCoachSide,
    coaches_for_assignment,
)
from src.engine.football_effect_lines import EffectLine
from src.engine.football_effect_live import rival_head_coach_counts
from src.engine.football_enums import FootballTeamSide, OffensivePlayAction
from src.ui import pixel
from src.ui.football_card_boxes import CARD_GAP, LIT, QUIET, UNLIT, CardBox, draw_card_boxes
from src.ui.football_head_coaches import SECRET_COACH, rival_coach_line, rival_coach_name
from src.ui.football_ui_kit import blit_text, plain_font
from src.ui.style import (
    MATCH_FOCUS,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    RIVAL_COACH_GAP,
    STROKE_2,
    TEXT_13,
)

CHIPS_LABEL = "COACHES"
CHIP_HEIGHT = 22
_CHIP_PAD = 6
# These change the human's own hand and players, so their boxes stand beside the human's plays.
_REASONS = frozenset((FootballCoachKind.HAND_RAID, FootballCoachKind.WEAR_DOWN))


@dataclass(frozen=True)
class RivalCoach:
    """One of the rival's coaches as the human may know them."""

    offense: bool
    name: str
    line: EffectLine
    lit: bool = True  # in a match: whether it counts on this play

    @property
    def key(self) -> tuple[str, str]:
        return ("rival-coach", "offense" if self.offense else "defense")

    @property
    def label(self) -> str:
        return f"RIVAL COACH {self.name}"

    @property
    def box(self) -> CardBox:
        side = "offense" if self.offense else "defense"
        lines = [(f"Their {side} coach", QUIET), (self.line, LIT if self.lit else UNLIT)]
        if self.name == SECRET_COACH:
            lines = lines[1:]  # the line says whose coach it is
        return CardBox(self.name, tuple(lines), active=True)


def _known(coach: FootballCoachProfile, match: FootballMatchState | None = None,
           play: OffensivePlayAction | None = None) -> RivalCoach:
    lit = match is None or coach.secret or rival_head_coach_counts(
        match, FootballTeamSide.TEAM_B, coach, None if play is None else (play,))
    return RivalCoach(coach.side is FootballCoachSide.OFFENSE, rival_coach_name(coach), rival_coach_line(coach), lit)


def staff_coaches(staff: FootballCoachPair | None) -> tuple[RivalCoach, ...]:
    """The next rival's, for the shop."""
    return () if staff is None else (_known(staff.offense), _known(staff.defense))


def match_coaches(match: FootballMatchState) -> tuple[RivalCoach, ...]:
    """This match's rival's."""
    return tuple(_known(coach, match) for coach in coaches_for_assignment(match.team_b.coach_assignment)
                 if coach is not None)


def reason_boxes(match: FootballMatchState, play: OffensivePlayAction) -> tuple[CardBox, ...]:
    """For the hover box of one of the human's plays: the rival's coach who leaves them
    fewer cards or tires their leads faster."""
    return tuple(_known(coach, match, play).box for coach in coaches_for_assignment(match.team_b.coach_assignment)
                 if coach is not None and coach.kind in _REASONS)


def draw_boxes_below(surface: pygame.Surface, boxes: tuple[CardBox, ...], place: pygame.Rect,
                     top: int) -> pygame.Rect:
    """Hover boxes hanging at ``top``, lined up with the left of ``place``."""
    spot = pygame.Rect(place.left - CARD_GAP - 1, top, 1, 1)
    rects = draw_card_boxes(surface, boxes, spot)
    return rects[0].unionall(rects[1:])


def draw_rival_chips(
    surface: pygame.Surface, area: pygame.Rect, coaches: tuple[RivalCoach, ...], *,
    focused: int | None = None, hovered: int | None = None, open_index: int | None = None,
) -> list[tuple[RivalCoach, pygame.Rect]]:
    """The scoreboard's chips, right-aligned in ``area`` with their label. The offense
    coach is on the left, as on the staff screen."""
    if not coaches:
        return []
    font = plain_font(TEXT_13)
    chips, right = [], area.right
    for coach in reversed(coaches):
        width = font.size(coach.name)[0] + 2 * _CHIP_PAD
        chips.insert(0, pygame.Rect(right - width, area.top, width, CHIP_HEIGHT))
        right -= width + RIVAL_COACH_GAP
    for index, (coach, chip) in enumerate(zip(coaches, chips)):
        pixel.rect(surface, MATCH_PANEL_HIGH if index in (hovered, open_index) else MATCH_PANEL_DEEP, chip)
        pixel.rect(surface, MATCH_PANEL_EDGE, chip, STROKE_2)
        blit_text(surface, font, coach.name, MATCH_TEXT, chip, center=chip.center)
        if index == focused:
            pixel.rect(surface, MATCH_FOCUS, chip.inflate(6, 6), STROKE_2)
    label = pygame.Rect((0, 0), font.size(CHIPS_LABEL))
    label.midright = (chips[0].left - RIVAL_COACH_GAP, chips[0].centery)
    blit_text(surface, font, CHIPS_LABEL, MATCH_MUTED, area.inflate(2, 2), center=label.center)
    return list(zip(coaches, chips))
