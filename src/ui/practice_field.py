"""The practice match's top bar, field, and what a play shows on it."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from src.engine.football_enums import FootballCardFamily
from src.engine.practice_match import OVERTIME, DriveEnd, Event, Matchup, Result, Scene, Side
from src.engine.practice_rules import DEFENDERS, LEADS
from src.ui import pixel, style
from src.ui.football_lead_scene import stand_in
from src.ui.football_match_field import FieldGeometry, _end_zone, _turf_surface, field_geometry
from src.ui.football_ui_kit import blit_text, fitting_font, plain_font
from src.ui.motion import ease
from src.ui.practice_card import draw_person, draw_symbol
from src.ui.style import (
    FIELD_BALL_1, FIRST_DOWN_LINE, GREEN, INK, LINE_OF_SCRIMMAGE, MUTED, PANEL, RED_TEXT, STROKE_4,
    TEXT_17, TEXT_27, TEXT_34, TEXT_46, TEXT_56, TEXT_66, WHITE, YELLOW,
)
from src.ui.team_colors import team_colors

SMALL_FIELD = pygame.Rect(16, 84, 1248, 290)
TALL_FIELD = pygame.Rect(16, 84, 1248, 620)
DOWNS = ("1ST", "2ND", "3RD", "4TH")


@dataclass(frozen=True)
class TeamLook:
    name: str
    primary: pygame.Color
    secondary: pygame.Color

    @property
    def colors(self) -> tuple[pygame.Color, pygame.Color]:
        return self.primary, self.secondary


Looks = dict[Side, TeamLook]


def absolute(side: Side, spot: float) -> float:
    """Yards from the left goal line: the user attacks to the right."""
    return spot if side is Side.YOU else 100 - spot


def clock_text(scene: Scene) -> str:
    if scene.half == OVERTIME:
        return "OVERTIME: NEXT SCORE WINS"
    return f"{'1ST' if scene.half == 1 else '2ND'} HALF {scene.clock // 60}:{scene.clock % 60:02d}"


def down_text(scene: Scene) -> str:
    distance = "GOAL" if scene.spot + scene.to_go >= 100 else str(scene.to_go)
    return f"{DOWNS[scene.down - 1]} & {distance}"


def draw_top_bar(surface: pygame.Surface, scene: Scene, looks: Looks, middle: str, *, possession: bool = True) -> None:
    """Names, scores, the down (or ``middle``), and the clock."""
    for side, left in ((Side.YOU, 16), (Side.RIVAL, 864)):
        look, box, you = looks[side], pygame.Rect(left, 10, 400, 62), side is Side.YOU
        shades = team_colors(look.primary)
        pixel.rect(surface, shades.base, box, border_radius=style.RADIUS_12)
        pixel.rect(surface, shades.dark, box.inflate(-6, -6), border_radius=style.RADIUS_8)
        score = str(scene.score[0 if you else 1])
        edge = {"midright": (box.right - 18, box.centery)} if you else {"midleft": (box.left + 18, box.centery)}
        blit_text(surface, plain_font(TEXT_56), score, WHITE, box, **edge)
        name = look.name.upper()
        font = fitting_font(name, 246, TEXT_27, TEXT_17)
        side_edge = {"midleft": (box.left + 18, box.centery)} if you else {"midright": (box.right - 18, box.centery)}
        words = blit_text(surface, font, name, WHITE, box, **side_edge)
        if possession and scene.ball is side:
            x = words.right + 24 if you else words.left - 26
            pixel.draw_football(surface, (x, box.centery), FIELD_BALL_1)
    center = pygame.Rect(420, 8, 440, 68)
    text = middle or down_text(scene)
    blit_text(surface, fitting_font(text, center.width, TEXT_34, TEXT_17), text, YELLOW, center,
              center=(center.centerx, 28))
    blit_text(surface, plain_font(TEXT_17), clock_text(scene), WHITE, center, center=(center.centerx, 58))


def draw_field(surface: pygame.Surface, rect: pygame.Rect, scene: Scene, looks: Looks, *,
               ball: float | None = None, lines: bool = True) -> FieldGeometry:
    """The turf with the line of scrimmage, the first-down line, and the ball (``ball`` is where
    it is in the middle of a play, in yards from the left)."""
    geometry = field_geometry(rect)
    pixel.rect(surface, INK, rect)
    surface.blit(_turf_surface(geometry.playing.size), geometry.playing)
    _end_zone(surface, geometry.left_end_zone, looks[Side.YOU].primary, looks[Side.YOU].name, left=True,
              short="YOU")  # a name too long even in small letters
    _end_zone(surface, geometry.right_end_zone, looks[Side.RIVAL].primary, looks[Side.RIVAL].name, left=False)
    start = absolute(scene.ball, scene.spot)
    if lines:
        goal = scene.spot + scene.to_go
        for yards, color in ((start, LINE_OF_SCRIMMAGE),
                             (absolute(scene.ball, goal) if goal < 100 else None, FIRST_DOWN_LINE)):
            if yards is not None:
                x = geometry.x_for(yards)
                pygame.draw.line(surface, INK, (x, geometry.turf.top), (x, geometry.turf.bottom - 1), style.STROKE_7)
                pygame.draw.line(surface, color, (x, geometry.turf.top), (x, geometry.turf.bottom - 1), STROKE_4)
    at = geometry.x_for(start if ball is None else ball)
    pixel.draw_football(surface, (at, geometry.turf.centery), FIELD_BALL_1, 3)
    return geometry


def ball_at(event: Event, share: float) -> float:
    """Where the ball is, ``share`` of the way through ``event``."""
    start = absolute(event.side, event.before.spot)
    end = start + (1 if event.side is Side.YOU else -1) * event.yards
    if event.kind == "kickoff":
        start = absolute(event.side, 35)
    if event.kind in ("kickoff", "punt"):
        # At the end of a half the next drive is already another one: just off the field's middle.
        end = absolute(event.after.ball, event.after.spot) if event.end is not DriveEnd.HALF else start
    elif event.kind == "field_goal":
        end = 100 if event.side is Side.YOU else 0
    return start + (end - start) * ease(min(1.0, share))


# -- what happened ------------------------------------------------------------------------


@dataclass(frozen=True)
class Moment:
    """A result's big words, and the play whose symbol (and, when ``big``, player) shows."""

    title: str
    color: pygame.Color
    yards: str = ""
    line: str = ""
    family: FootballCardFamily | None = None
    defender: bool = False
    big: bool = False  # STOPPED! or how the rival beat you


def yards_text(yards: int) -> str:
    unit = "YARD" if abs(yards) == 1 else "YARDS"
    return "NO GAIN" if not yards else f"{yards:+d} {unit}"


BEATEN_WORDS = {
    FootballCardFamily.INSIDE_RUN: "BEAT YOU INSIDE!", FootballCardFamily.OUTSIDE_RUN: "BEAT YOU OUTSIDE!",
    FootballCardFamily.SHORT_PASS: "BEAT YOU SHORT!", FootballCardFamily.DEEP_PASS: "BEAT YOU DEEP!",
}


def play_moment(event: Event, your_scheme: FootballCardFamily | None) -> Moment:
    """One play in a few words. The rival's scheme is never given here, so it can't be named."""
    family, yours = event.family, event.side is Side.YOU
    good, bad = (GREEN, RED_TEXT) if yours else (RED_TEXT, GREEN)
    if event.result is Result.TURNOVER:
        return Moment("FUMBLE!" if family.is_run else "INTERCEPTED!", bad,
                      line="THEIR BALL" if yours else "YOUR BALL", family=family)
    if event.matchup is Matchup.STOPPED and event.result is not Result.BIG_PLAY:
        return Moment("STOPPED!", GREEN, "INCOMPLETE" if event.result is Result.MISS else yards_text(event.yards),
                      f"THEY TRIED {family.label.upper()}", family, defender=True, big=True)
    if event.matchup is Matchup.BEATEN and event.result in (Result.GAIN, Result.BIG_PLAY):
        stopping = f"YOU WERE STOPPING {your_scheme.label.upper()}" if your_scheme is not None else ""
        return Moment(BEATEN_WORDS[family], RED_TEXT, yards_text(event.yards), stopping, family, big=True)
    if event.end is DriveEnd.DOWNS and yours:
        return Moment("STOPPED ON 4TH!", RED_TEXT, line="THEIR BALL", family=family)
    if event.end is DriveEnd.TOUCHDOWN and yours:
        return Moment("TOUCHDOWN!", GREEN, yards_text(event.yards), family=family)
    title, color = {
        Result.MISS: ("INCOMPLETE", MUTED), Result.BIG_PLAY: ("BIG PLAY!", good),
        Result.LOSS: ("TACKLED BACK" if family.is_run else "SACKED!", bad),
    }.get(event.result, (family.label.upper(), WHITE))
    return Moment(title, color, "" if event.result is Result.MISS else yards_text(event.yards), family=family)


def kick_moment(event: Event) -> Moment:
    if event.kind == "field_goal":
        return Moment("GOOD!" if event.good else "NO GOOD", GREEN if event.good is (event.side is Side.YOU) else RED_TEXT,
                      f"{event.distance} YARDS")
    if event.end is DriveEnd.HALF:
        return Moment("TIME'S UP", WHITE)
    spot = event.after.spot
    return Moment("YOUR BALL" if event.after.ball is Side.YOU else "THEIR BALL", WHITE,
                  f"ON THE {min(spot, 100 - spot)}")


def draw_moment(surface: pygame.Surface, field: pygame.Rect, moment: Moment, looks: Looks, side: Side) -> pygame.Rect:
    """The result over the field: large with a player for STOPPED! and BEAT YOU, else a small plate."""
    box = pygame.Rect(0, 0, 680 if moment.big else 480, 240 if moment.big else 116)
    box.center = field.center
    pixel.rect(surface, INK, box.inflate(12, 12), border_radius=style.RADIUS_12)
    pixel.rect(surface, moment.color, box, border_radius=style.RADIUS_12)
    inside = box.inflate(-10, -10)
    pixel.rect(surface, PANEL, inside, border_radius=style.RADIUS_8)
    if not moment.big:
        words = inside.inflate(-20, -8)
        lines = [text for text in (moment.yards, moment.line) if text]
        middle = words.centery if not lines else words.top + 30
        font = fitting_font(moment.title, words.width - 110, TEXT_46, TEXT_27)
        title = blit_text(surface, font, moment.title, moment.color, words, center=(words.centerx, middle))
        if moment.family is not None:
            draw_symbol(surface, moment.family, 44, midright=(title.left - 10, middle))
        if lines:
            blit_text(surface, plain_font(TEXT_34), lines[0], WHITE, words, center=(words.centerx, words.bottom - 22))
        return box
    who = Side.YOU if moment.defender else side
    position = (DEFENDERS if moment.defender else LEADS)[moment.family]
    art = pygame.Rect(inside.left + 6, inside.top + 6, 190, inside.height - 12)
    draw_person(surface, stand_in(position, *looks[who].colors), art, defense=moment.defender)
    draw_symbol(surface, moment.family, 56, defense=moment.defender, topleft=art.topleft)
    words = pygame.Rect(art.right, inside.top, inside.right - art.right - 8, inside.height)
    font = fitting_font(moment.title, words.width, TEXT_56, TEXT_46, TEXT_27)
    blit_text(surface, font, moment.title, moment.color, words, center=(words.centerx, words.top + 50))
    blit_text(surface, fitting_font(moment.yards, words.width, TEXT_66, TEXT_46), moment.yards, WHITE, words,
              center=(words.centerx, words.centery + 6))
    blit_text(surface, fitting_font(moment.line, words.width, TEXT_17), moment.line, WHITE, words,
              center=(words.centerx, words.bottom - 38))
    return box

