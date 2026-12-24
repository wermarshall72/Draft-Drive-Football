"""The result plate, the TOUCHDOWN! banner, the perk badges, and the replay's own pause
(plan step 22M)."""

from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from dataclasses import replace
from itertools import product
from pathlib import Path

import pygame
import pytest

from src.engine.football import FootballPerkActivation
from src.engine.football_enums import (
    FootballAutomaticAction,
    FootballBonusCardAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTeamSide,
    FootballTurnoverType,
    OffensivePlayAction,
)
from src.engine.football_perk_context import DEFENSE_SCHEME_KEYED_PERKS
from src.ui import frame_clock
from src.ui.football_lead_scene import generic_look
from src.ui.football_match_badges import (
    PERK_BADGE_VARIANT, BadgeTurns, perk_badges,
)
from src.ui.football_match_drive import (
    PAUSED_LABEL, READING_LABEL, REPLAY_PAUSE_LABEL, REPLAY_PAUSE_VARIANT, REPLAY_PLAY_LABEL,
    SKIP_DRIVE_LABEL, SKIP_LABEL, pause_button_rect, skip_button_rect,
)
from src.ui.football_match_events import main_perk, outcome
from src.ui.football_match_field import (
    FieldOverlay, _down_marker, down_tag_rect, field_geometry, fit_plate, plate_rect, scheme_tag_rect,
)
from src.ui.football_match_layout import FIELD_RECT, STRIP_RECT
from src.ui.football_match_lines import absolute_spot, play_line
from src.ui.football_match_outcome import draw_outcome_strip
from src.ui.football_match_plate import (
    BANNER_TEXT, Plate, banner_rect, banner_share, banner_tag_rect, draw_banner_plate, draw_plate,
    letter_scales, moving_spans, plate_scale, plate_size, result_plate,
)
from src.ui.football_match_playback import (
    EVENT_DURATION_MS, LINE_DRAW_MS, PERK_EVENT_DURATION_MS, play_ms,
)
from src.ui.football_player_perks import activation_result, player_perk
from src.ui.football_ui_kit import plain_font, text_audit
from src.ui.style import (
    BADGE_FROM_MS, BADGE_TURN_MS, BANNER_LANDED_MS, BANNER_OPEN_MS, BANNER_STAY_MS, PLATE_FLIP_MS,
    PLATE_OTHER, PLATE_PERK_SIZE, PLATE_SCORE, PLATE_TURNOVER, PLAY_LINE_PASS, PLAY_LINE_RUN,
)
from tests.perk_helpers import ensure_in_hand, match as perk_match, snap
from tests.test_football_match_presentation import _event, _snap
from tests.test_football_perk_ui import _scenario, _select
from tests.test_outcome_strip_text import HUMAN, RIVAL

# Player perks are paused in the game until step 25; their code is kept working here.
pytestmark = pytest.mark.usefixtures("player_perks_on")

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
K = FootballPlayerPerkKind
RUN, PASS = OffensivePlayAction.INSIDE_RUN_RB, OffensivePlayAction.SHORT_PASS_WR
FG, PUNT = FootballFourthDownAction.FIELD_GOAL, FootballFourthDownAction.PUNT
XP, TWO = FootballConversionAction.EXTRA_POINT, FootballConversionAction.TWO_POINT
KICKOFF = FootballAutomaticAction.KICKOFF
INT, FUM = FootballTurnoverType.INTERCEPTION, FootballTurnoverType.FUMBLE
GIVES = {"turnover": True, "possession_changed": True}


def other(side: FootballTeamSide) -> FootballTeamSide:
    return B if side is A else A


# -- every result, for both teams --------------------------------------------------------

def with_perks(event, *activations):
    return replace(event, perk_activations=activations,
                   play_result=replace(event.play_result, perk_activations=activations))


def results(side: FootballTeamSide) -> dict:
    """name: (event, plate, color, is a touchdown), the ball starting at ``side``'s 40."""
    them = other(side)
    return {
        "run": (_snap(2, RUN, side, 46, 6.4), "+6", PLAY_LINE_RUN, False),
        "pass": (_snap(2, PASS, side, 59, 19.0, down=1), "+19", PLAY_LINE_PASS, False),
        "loss": (_snap(2, RUN, side, 37, -3.0), "-3", PLAY_LINE_RUN, False),
        "pass for a loss": (_snap(2, PASS, side, 34, -6.0), "-6", PLAY_LINE_PASS, False),
        "no gain": (_snap(2, RUN, side, 40, 0.2), "NO GAIN", PLAY_LINE_RUN, False),
        "incomplete": (_snap(2, PASS, side, 40, 0.0, incomplete=True), "INCOMPLETE", PLAY_LINE_PASS, False),
        "interception": (_snap(2, PASS, them, 45, 15.0, turnover_type=INT, **GIVES),
                         "INTERCEPTION!", PLATE_TURNOVER, False),
        "fumble": (_snap(2, RUN, them, 55, 5.0, turnover_type=FUM, **GIVES), "FUMBLE!", PLATE_TURNOVER, False),
        "downs": (_snap(2, RUN, them, 59, 1.0, turnover_on_downs=True, possession_changed=True),
                  "TURNOVER ON DOWNS", PLATE_TURNOVER, False),
        "safety": (_snap(2, RUN, them, 40, -40.0, points=2, scoring_team=them, possession_changed=True),
                   "SAFETY", PLATE_TURNOVER, False),
        "touchdown": (_snap(2, PASS, side, 98, 60.0, points=6, scoring_team=side), "TOUCHDOWN", PLATE_SCORE, True),
        "returned interception": (_snap(2, PASS, them, 98, 5.0, points=6, scoring_team=them,
                                        turnover_type=INT, **GIVES), "TOUCHDOWN", PLATE_SCORE, True),
        "punt": (_event(2, PUNT, them, 25, gross_yards=42.0, return_yards=7.0), "PUNT 42", PLATE_OTHER, False),
        "blocked punt": (_event(2, PUNT, them, 60, blocked=True), "BLOCKED!", PLATE_TURNOVER, False),
        "field goal": (_event(2, FG, them, 25, points_scored=3, scoring_team=side, field_goal_distance=44.0),
                       "FIELD GOAL GOOD", PLATE_SCORE, False),
        "missed field goal": (_event(2, FG, them, 60, field_goal_distance=55.0),
                              "FIELD GOAL MISSED", PLATE_OTHER, False),
        "blocked kick for six": (_event(2, FG, them, 98, blocked=True, points_scored=6, scoring_team=them,
                                        field_goal_distance=50.0), "TOUCHDOWN", PLATE_SCORE, True),
        "extra point": (_event(2, XP, them, 25, points_scored=1, scoring_team=side),
                        "EXTRA POINT GOOD", PLATE_SCORE, False),
        "missed extra point": (_event(2, XP, them, 25), "EXTRA POINT MISSED", PLATE_OTHER, False),
        "blocked extra point": (_event(2, XP, them, 25, blocked=True), "BLOCKED!", PLATE_TURNOVER, False),
        "two-point try": (_event(2, TWO, them, 25, card_id="inside_run_rb", points_scored=2, scoring_team=side),
                          "2-PT GOOD", PLATE_SCORE, False),
        "failed try": (_event(2, TWO, them, 25, card_id="short_pass_wr", gross_yards=1.2,
                              description="Two-point try failed"), "2-PT FAILED", PLAY_LINE_PASS, False),
        "kickoff": (_event(2, KICKOFF, them, 31, gross_yards=60.0, return_yards=26.0),
                    "RETURNED 26", PLATE_OTHER, False),
        "touchback": (_event(2, KICKOFF, them, 25, gross_yards=65.0), "TOUCHBACK", PLATE_OTHER, False),
        "kickoff for six": (_event(2, KICKOFF, them, 98, gross_yards=60.0, return_yards=100.0,
                                   points_scored=6, scoring_team=them), "TOUCHDOWN", PLATE_SCORE, True),
    }


CASES = [(side, name) for side in (A, B) for name in results(A)]


@pytest.mark.parametrize(("side", "name"), CASES)
def test_every_result_has_its_plate(side: FootballTeamSide, name: str) -> None:
    event, text, color, touchdown = results(side)[name]
    previous = _event(1, KICKOFF, side, 40.0)
    told = outcome(event, previous, "Owls", "Hawks")
    line = play_line(event, previous)
    assert line is not None and line.tip is not None
    plate = result_plate(told, line.tip)
    assert plate == Plate(text, tuple(color)[:3], line.tip, touchdown) and plate.perk is None
    # The box says who and which play, and never repeats what the plate says.
    assert told.play and told.team
    assert text not in told.notes and "TOUCHDOWN" not in told.play


@pytest.mark.parametrize(("yards", "to_go", "down", "text"), [
    (9.6, 10.0, 3, "+9"), (10.0, 10.0, 1, "+10"), (0.3, 0.3, 1, "+1"), (-0.5, 10.0, 3, "-1"),
    (6.5, 10.0, 3, "+6"), (0.4, 10.0, 3, "NO GAIN"),
])
def test_the_plate_rounds_like_the_play_log(yards, to_go, down, text) -> None:
    previous = _event(1, KICKOFF, A, 40.0, yards_to_go=to_go)
    told = outcome(_snap(2, RUN, A, 40.0 + yards, yards, down=down), previous, "Owls", "Hawks")
    assert told.plate == text
    assert told.headline.startswith("NO GAIN" if text == "NO GAIN" else f"{text} YARD")


def test_a_loss_is_a_sack_only_when_the_humans_own_perk_made_it() -> None:
    previous = _event(1, KICKOFF, B, 40.0)

    def text(side: FootballTeamSide, activations=()) -> str:
        event = with_perks(_snap(2, PASS, side, 34, -6.0), *activations)
        return outcome(event, replace(previous, possession=side), "Owls", "Hawks").plate

    assert text(B) == text(A) == "-6"
    assert text(B, (FootballPerkActivation(K.STUNT_SACK, A, 1.0),)) == "SACK -6"
    # The rival's would say its call stopped the play.
    assert text(A, (FootballPerkActivation(K.STUNT_SACK, B, 1.0),)) == "-6"


# -- where the plate goes ----------------------------------------------------------------

LONGEST_PERK = ("SPECTACULAR GRAB", "CAUGHT: FIRST DOWN")
SHORTEST_PERK = ("TIP DRILL", "INT")
TEXTS = ("+1", "-3", "+100", "NO GAIN", "INCOMPLETE", "INTERCEPTION!", "TURNOVER ON DOWNS",
         "FIELD GOAL MISSED", "EXTRA POINT MISSED", "SACK -12")


@pytest.mark.parametrize("possession", (A, B))
def test_the_plate_covers_nothing_anywhere_on_the_field(possession: FootballTeamSide) -> None:
    pygame.font.init()
    geometry = field_geometry(FIELD_RECT)
    base = replace(perk_match(), possession=possession, down=1, yards_to_go=10.0)
    for replaying in (False, True):
        label = SKIP_DRIVE_LABEL if replaying else SKIP_LABEL
        buttons = (skip_button_rect(FIELD_RECT, label), pause_button_rect(FIELD_RECT, label))
        for spot in range(0, 101, 4):
            match = replace(base, offense_field_position=float(spot))
            tip = absolute_spot(possession, spot)
            los_x = geometry.x_for(tip)
            ball = pygame.Rect(0, 0, 30, 16)
            ball.center = (los_x, geometry.ball_y)
            down_tag = down_tag_rect(geometry, match, buttons)
            assert down_tag.collidelist(buttons) < 0
            avoid = [ball, _down_marker(geometry, los_x), down_tag, *buttons]
            scheme = scheme_tag_rect(geometry, match)
            avoid += [scheme] if scheme is not None else []
            arrow = pygame.Rect(geometry.playing.left, geometry.lane_y - 9, geometry.playing.width, 18)
            for text, perk in product(TEXTS, (None, SHORTEST_PERK, LONGEST_PERK)):
                overlay = FieldOverlay(plate=Plate(text, PLATE_OTHER, tip, perk=perk), buttons=buttons)
                rect = plate_rect(geometry, match, overlay, los_x, True)
                where = (possession, spot, text, perk, rect)
                assert rect.size == plate_size(text, perk), where
                assert geometry.playing.contains(rect), where
                assert rect.collidelist([*avoid, arrow]) < 0, where
                if geometry.playing.left + 200 < los_x < geometry.playing.right - 200:
                    assert abs(rect.centerx - los_x) <= 1, where  # right over the tip


@pytest.mark.slow
@pytest.mark.parametrize("possession", (A, B))
def test_a_plate_with_its_lead_covers_nothing_and_never_loses_the_result(possession: FootballTeamSide) -> None:
    """The face goes first, then the position, never the words (plan step 24C)."""
    pygame.font.init()
    geometry = field_geometry(FIELD_RECT)
    face = generic_look(FootballPosition.WR)
    base = replace(perk_match(), possession=possession, down=1, yards_to_go=10.0)
    buttons = (skip_button_rect(FIELD_RECT, SKIP_DRIVE_LABEL), pause_button_rect(FIELD_RECT, SKIP_DRIVE_LABEL))
    for spot in (0, 1, 3, 8, 20, 50, 80, 92, 97, 99, 100):
        match = replace(base, offense_field_position=float(spot))
        tip = absolute_spot(possession, spot)
        los_x = geometry.x_for(tip)
        ball = pygame.Rect(0, 0, 30, 16)
        ball.center = (los_x, geometry.ball_y)
        scheme = scheme_tag_rect(geometry, match)
        avoid = [ball, _down_marker(geometry, los_x), down_tag_rect(geometry, match, buttons), *buttons,
                 *((scheme,) if scheme is not None else ())]
        for text, perk in product(TEXTS, (None, SHORTEST_PERK, LONGEST_PERK)):
            whole = Plate(text, tuple(PLATE_OTHER)[:3], tip, perk=perk, lead="WR", face=face)
            shown, rect = fit_plate(geometry, match, FieldOverlay(plate=whole, buttons=buttons), los_x, True)
            where = (possession, spot, text, perk, rect)
            assert shown in whole.shorter() and shown.text == text and shown.perk == perk, where
            assert geometry.playing.contains(rect) and rect.collidelist(avoid) < 0, where
            if perk is None:
                assert shown == whole, where  # a plain result always has room for its lead


def test_a_plate_drops_the_face_then_the_position() -> None:
    plate = Plate("+4", (1, 2, 3), 50.0, lead="WR", face=generic_look(FootballPosition.WR))
    assert [(p.text, p.lead, p.face is not None) for p in plate.shorter()] == [
        ("+4", "WR", True), ("+4", "WR", False), ("+4", None, False)]


def test_long_plates_fit_between_the_end_zones() -> None:
    pygame.font.init()
    assert max(plate_size(text)[0] for text in TEXTS) < field_geometry(FIELD_RECT).playing.width // 2


def test_no_perks_text_is_wider_than_the_longest_one_tested() -> None:
    """Of the perks that go on the plate: power bonuses never do."""
    pygame.font.init()
    widths = {}
    for kind in K:
        for applied in (False, True):
            for value in (1.0, 10.0):
                activation = FootballPerkActivation(kind, A, value, applied)
                if main_perk((activation,)) is None:
                    assert "POWER" in activation_result(activation) or kind in (
                        K.SCREEN_WALL, K.CAPTAINS_ADJUSTMENT)
                    continue
                assert "POWER" not in activation_result(activation)
                perk = player_perk(kind).name.upper(), activation_result(activation)
                widths[perk] = plate_size("+1", perk)[0]
    assert max(widths.values()) == plate_size("+1", LONGEST_PERK)[0] and LONGEST_PERK in widths
    assert min(widths.values()) == plate_size("+1", SHORTEST_PERK)[0] and SHORTEST_PERK in widths


@pytest.mark.parametrize("perk", (SHORTEST_PERK, LONGEST_PERK))
def test_the_perks_line_fits_whole_on_the_plate_and_under_the_banner(perk) -> None:
    pygame.font.init()
    surface = pygame.Surface((1280, 720))
    playing = field_geometry(FIELD_RECT).playing
    with text_audit() as records:
        plate = Plate("+1", tuple(PLATE_OTHER)[:3], 50.0, perk=perk)
        draw_plate(surface, plate, pygame.Rect((300, 160), plate_size("+1", perk)), 1)
        draw_banner_plate(surface, playing, 274, LINE_DRAW_MS + BANNER_LANDED_MS, perk)
    font = plain_font(PLATE_PERK_SIZE)
    lines = [(text, container) for text, _rect, container in records if text == " · ".join(perk)]
    assert len(lines) == 2
    assert all(font.size(text)[0] + 2 * 8 <= container.width for text, container in lines)
    tag = banner_tag_rect(playing, 274, perk)
    assert playing.contains(tag) and tag.top == banner_rect(playing, 274).bottom
    # A plate with no perk is the same picture as before there were any.
    assert plate_size("+1") == (plate_size("+1", None)) and plate_size("+1")[1] == 58


@pytest.mark.parametrize("perk", (None, SHORTEST_PERK, LONGEST_PERK))
@pytest.mark.parametrize("rows", (1, 4, 9))
def test_a_plate_on_the_drive_chart_covers_nothing(rows: int, perk) -> None:
    pygame.font.init()
    geometry = field_geometry(FIELD_RECT)
    match = replace(perk_match(), possession=A, offense_field_position=30.0)
    buttons = (skip_button_rect(FIELD_RECT, SKIP_LABEL), pause_button_rect(FIELD_RECT, SKIP_LABEL))
    previous = _event(1, KICKOFF, B, 40.0)
    row = play_line(_snap(2, RUN, B, 46, 6.0), previous)
    los_x = geometry.x_for(30.0)
    ball = pygame.Rect(0, 0, 30, 16)
    ball.center = (los_x, geometry.ball_y)
    avoid = [ball, _down_marker(geometry, los_x), down_tag_rect(geometry, match, buttons), *buttons]
    for name in ("interception", "fumble", "downs", "punt", "missed field goal", "blocked punt"):
        event, text, color, _touchdown = results(B)[name]
        line = play_line(event, previous)
        overlay = FieldOverlay(line=line, chart=(row,) * rows, chart_mode=True, chart_slots=rows + 1,
                               plate=Plate(text, color, line.tip, perk=perk), buttons=buttons)
        rect = plate_rect(geometry, match, overlay, los_x, True)
        assert geometry.playing.contains(rect) and rect.collidelist(avoid) < 0, (name, rect)


# -- timing ------------------------------------------------------------------------------

def test_the_plate_opens_after_the_arrow_and_stays() -> None:
    plate = Plate("+6", PLAY_LINE_RUN, 46.0)
    assert plate_scale(plate, 0) == plate_scale(plate, LINE_DRAW_MS) == 0
    assert 0 < plate_scale(plate, LINE_DRAW_MS + PLATE_FLIP_MS // 2) < 1
    assert plate_scale(plate, LINE_DRAW_MS + PLATE_FLIP_MS) == 1
    assert plate_scale(plate, 60_000) == plate_scale(plate, None) == 1
    assert 200 <= PLATE_FLIP_MS <= 300


def test_the_touchdown_letters_land_in_turn_then_the_banner_closes_to_a_plate() -> None:
    plate = Plate("TOUCHDOWN", PLATE_SCORE, 100.0, touchdown=True)
    assert BANNER_LANDED_MS == 400 and BANNER_STAY_MS == 1500
    assert banner_share(LINE_DRAW_MS) == 0 and set(letter_scales(LINE_DRAW_MS)) == {0.0}
    middle = letter_scales(LINE_DRAW_MS + 220)
    assert middle == sorted(middle, reverse=True) and middle[0] == 1 and middle[-1] == 0
    assert all(scale == pytest.approx(1) for scale in letter_scales(LINE_DRAW_MS + BANNER_LANDED_MS))
    closes = LINE_DRAW_MS + BANNER_STAY_MS
    assert banner_share(closes) == 1 and banner_share(closes + BANNER_OPEN_MS) == 0
    assert plate_scale(plate, closes + BANNER_OPEN_MS) == 0  # one, then the other
    assert plate_scale(plate, closes + BANNER_OPEN_MS + PLATE_FLIP_MS) == 1
    # All of it settles inside what it asks frames for.
    assert moving_spans(plate)[-1][1] == closes + BANNER_OPEN_MS + PLATE_FLIP_MS
    # A play that is over (or a cleared banner) goes straight to the plate.
    assert banner_share(None) == 0 and plate_scale(plate, None) == 1


# -- the match screen --------------------------------------------------------------------

class Game:
    """A real desktop match on a clock the test moves."""

    def __init__(self, tmp_path: Path, a_kinds=(), b_kinds=(), **overrides) -> None:
        self.desktop, self.controller, self.sim = _scenario(tmp_path, a_kinds, b_kinds, **overrides)
        self.now = 1_000_000
        self.run = self.desktop.run_screen
        self.screen = self.run.match_screen
        self.screen.clock = lambda: self.now
        self.texts: list[str] = []
        self.screen.playback.reset()
        self.draw()
        self.run.tips.dismiss()

    def draw(self) -> pygame.Surface:
        self.run.state = self.controller.state
        surface = pygame.Surface((1280, 720))
        with text_audit() as records:
            self.desktop.router.draw(surface)
        self.texts = [text for text, _rect, _container in records]
        return surface

    def picture(self) -> bytes:
        return pygame.image.tobytes(self.draw(), "RGB")

    def after(self, ms: int) -> pygame.Surface:
        self.now += ms
        return self.draw()

    def snap(self, side: FootballTeamSide, card: str, yards: float) -> None:
        ensure_in_hand(self.sim, side, card)
        snap(self.sim, card, yards=yards)

    def button(self, label: str):
        return next((b for b in self.run.buttons if b.label == label), None)

    def click(self, label: str) -> None:
        button = self.button(label)
        assert button is not None, (label, [b.label for b in self.run.buttons])
        for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            self.desktop.router.handle_event(
                pygame.event.Event(kind, pos=button.rect.center, button=1))

    def key(self, key: int) -> None:
        self.desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=""))

    def point(self, pos) -> None:
        self.desktop.router.handle_event(
            pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))

    @property
    def elapsed(self) -> int:
        return self.screen.play_time() - self.screen.playback.step_started


def rival_drive(tmp_path: Path) -> Game:
    """Three rival snaps to replay, each with a perk; the second shows two, one of each team's."""
    game = Game(tmp_path, (K.DEEP_LOCK,), (K.MOMENTUM, K.MOVE_THE_STICKS),
                possession=B, offense_field_position=30.0)
    _select(game.sim, "stop_deep_pass_cb")
    game.draw()
    game.sim.state = replace(game.sim.state, down=2, yards_to_go=4.0)
    for card, yards in (("short_pass_wr", 19.0), ("short_pass_rb", 8.5), ("inside_run_rb", 6.0)):
        game.snap(B, card, yards)
    game.draw()
    assert game.screen.playback.replaying
    return game


def scored(tmp_path: Path) -> Game:
    game = Game(tmp_path, offense_field_position=80.0)
    _select(game.sim, "stop_inside_run_dl")
    game.draw()
    game.before = game.sim.state
    game.snap(A, "deep_pass_qb", 30.0)
    game.draw()
    assert game.sim.state.conversion_team is A
    return game


def test_a_play_opens_its_plate_and_the_box_leads_with_its_name(tmp_path: Path) -> None:
    game = Game(tmp_path)
    _select(game.sim, "stop_deep_pass_s")
    game.draw()
    game.snap(A, "inside_run_rb", 6.0)
    game.draw()
    assert "+6" not in game.texts and "INSIDE RUN" in game.texts
    game.after(LINE_DRAW_MS - 1)
    assert "+6" not in game.texts
    game.after(PLATE_FLIP_MS + 1)
    assert "+6" in game.texts and not any("YARDS" in text for text in game.texts)
    game.after(60_000)
    assert "+6" in game.texts  # until the next play starts
    game.snap(A, "inside_run_rb", 2.0)
    game.draw()
    assert "+6" not in game.texts


def test_the_touchdown_banner_stays_then_leaves_a_plate(tmp_path: Path) -> None:
    game = scored(tmp_path)
    assert BANNER_TEXT not in game.texts
    game.after(LINE_DRAW_MS + BANNER_LANDED_MS)
    assert BANNER_TEXT in game.texts and "TOUCHDOWN" not in game.texts
    game.after(BANNER_STAY_MS - BANNER_LANDED_MS - 1)
    assert BANNER_TEXT in game.texts
    game.after(1 + BANNER_OPEN_MS + PLATE_FLIP_MS)
    assert BANNER_TEXT not in game.texts and "TOUCHDOWN" in game.texts


def test_input_during_the_banner_works_at_once_and_clears_it(tmp_path: Path) -> None:
    game = scored(tmp_path)
    game.after(LINE_DRAW_MS + 200)
    assert BANNER_TEXT in game.texts and not game.screen.playback.blocking()
    before = len(game.sim.state.match_events)
    game.click("EXTRA POINT")
    game.draw()
    assert len(game.sim.state.match_events) > before
    assert BANNER_TEXT not in game.texts and "TOUCHDOWN" not in game.texts


def test_a_reversed_touchdown_takes_its_banner_away(tmp_path: Path) -> None:
    game = scored(tmp_path)
    game.after(LINE_DRAW_MS + 300)
    assert BANNER_TEXT in game.texts
    template = game.sim.state.match_events[-1]
    undone = replace(template, sequence=template.sequence + 1, action=FootballBonusCardAction.CHALLENGE,
                     reverses_event_sequences=(template.sequence,),
                     card_id="challenge", play_result=None, points_scored=0, scoring_team=None, perk_activations=(),
                     team_a_score=0, offense_field_position=80.0)
    game.sim.state = replace(game.before, match_events=(*game.sim.state.match_events, undone))
    for ms in (0, 300, 700, 3_000):
        game.after(ms)
        assert BANNER_TEXT not in game.texts and "TOUCHDOWN" not in game.texts
    assert "CHALLENGE · PLAY OVERTURNED" in game.texts


# -- the replay's own pause --------------------------------------------------------------

def without_perks(game: Game) -> Game:
    """The same drive with nothing to show, from its start: every play lasts a second."""
    state = game.sim.state
    events = tuple(with_perks(event) if event.play_result is not None else event
                   for event in state.match_events)
    game.screen.reset()
    game.sim.state = replace(state, match_events=events[:1])
    game.draw()
    game.sim.state = replace(state, match_events=events)
    game.draw()
    assert game.screen.playback.replaying
    return game


@pytest.mark.parametrize(("perk", "moment"), [
    *((False, moment) for moment in (0, 150, 399, 520, 701, 999)),
    *((True, moment) for moment in (0, 90, 399, 999, 1_000, 1_400, 1_999)),
])
def test_a_pause_holds_the_picture_and_play_goes_on_from_the_same_moment(tmp_path: Path, perk, moment) -> None:
    game = rival_drive(tmp_path) if perk else without_perks(rival_drive(tmp_path))
    length = PERK_EVENT_DURATION_MS if perk else EVENT_DURATION_MS
    game.after(moment)
    game.key(pygame.K_p)
    assert game.screen.replay_paused and game.elapsed == moment
    game.draw()
    assert PAUSED_LABEL in game.texts and game.button(REPLAY_PLAY_LABEL) is not None
    shown = game.screen.playback.shown
    game.after(50_000)
    assert game.screen.playback.shown == shown and game.elapsed == moment
    game.key(pygame.K_p)
    game.draw()
    assert game.elapsed == moment and not game.screen.replay_paused
    assert PAUSED_LABEL not in game.texts and game.button(REPLAY_PAUSE_LABEL) is not None
    game.after(length - moment - 1)
    assert game.screen.playback.shown == shown
    game.after(1)
    assert game.screen.playback.shown == shown + 1


@pytest.mark.parametrize("perk", (False, True))
def test_pressing_pause_late_never_lets_the_next_play_in(tmp_path: Path, perk) -> None:
    game = rival_drive(tmp_path) if perk else without_perks(rival_drive(tmp_path))
    length = PERK_EVENT_DURATION_MS if perk else EVENT_DURATION_MS
    shown = game.screen.playback.shown
    game.now += length + 8  # the next frame would have been the next play's
    game.key(pygame.K_p)
    game.draw()
    assert game.screen.playback.shown == shown and game.elapsed == length - 1


def test_skip_while_paused_ends_both(tmp_path: Path) -> None:
    for use_key in (False, True):
        game = rival_drive(tmp_path / str(use_key))
        game.after(300)
        game.click(REPLAY_PAUSE_LABEL)
        game.after(2_000)
        game.key(pygame.K_s) if use_key else game.click(SKIP_DRIVE_LABEL)
        game.draw()
        assert not game.screen.playback.replaying and not game.screen.replay_paused
        assert game.button(REPLAY_PLAY_LABEL) is None and "+6" in game.texts
        game.key(pygame.K_p)  # nothing left to pause
        assert not game.screen.replay_paused


def test_the_replays_pause_and_the_menus_are_separate(tmp_path: Path) -> None:
    game = rival_drive(tmp_path)
    game.after(650)
    menu, replay = game.button("PAUSE"), game.button(REPLAY_PAUSE_LABEL)
    skip = game.button(SKIP_DRIVE_LABEL)
    assert replay.rect.right < skip.rect.left and replay.rect.height == skip.rect.height
    assert FIELD_RECT.contains(replay.rect) and not FIELD_RECT.colliderect(menu.rect)
    game.click("PAUSE")
    assert game.screen.popup.open and not game.screen.replay_paused
    game.after(30_000)
    assert game.elapsed == 650
    game.key(pygame.K_ESCAPE)
    game.draw()
    assert not game.screen.popup.open and game.elapsed == 650
    # Paused already: the menu opens and closes over it, and it stays paused.
    game.key(pygame.K_p)
    game.click("PAUSE")
    game.after(5_000)
    game.key(pygame.K_ESCAPE)
    game.after(5_000)
    assert game.screen.replay_paused and game.elapsed == 650


def test_opening_a_perks_rules_holds_the_replay_until_they_close(tmp_path: Path) -> None:
    game = rival_drive(tmp_path)
    game.after(PERK_EVENT_DURATION_MS + 900)
    label = "PERK MOVE THE STICKS"
    game.click(label)
    shown, moment = game.screen.playback.shown, game.elapsed
    game.after(20_000)
    assert (game.screen.playback.shown, game.elapsed) == (shown, moment)
    assert READING_LABEL in game.texts and game.screen.perk_popup_rect is not None
    assert not game.screen.perk_popup_rect.colliderect(FIELD_RECT)
    assert game.button(REPLAY_PAUSE_LABEL) is not None  # the human paused nothing
    game.key(pygame.K_ESCAPE)
    game.draw()
    assert game.elapsed == moment and not game.screen._holds
    # The tray's popup does the same; over the human's own pause, closing changes nothing.
    game.key(pygame.K_p)
    game.click("PERK DEEP LOCK")
    game.after(3_000)
    game.key(pygame.K_ESCAPE)
    game.after(3_000)
    assert game.screen.replay_paused and game.elapsed == moment


def test_hovering_a_badge_shows_its_rules_and_holds_the_replay(tmp_path: Path) -> None:
    game = rival_drive(tmp_path)
    game.after(PERK_EVENT_DURATION_MS + 650 + 180)
    badge = [b for b in game.run.buttons if b.variant == PERK_BADGE_VARIANT][0]
    game.point(badge.rect.center)
    game.key(pygame.K_p)
    game.draw()
    game.after(600)
    assert game.screen.reading_badge
    assert "MOVE THE STICKS" in game.texts and "READY" not in game.texts and "USED" not in game.texts
    game.key(pygame.K_p)  # the human's pause ends; the open rules still hold it
    game.after(4_000)
    moment = game.elapsed
    assert READING_LABEL in game.texts
    game.point((640, 20))
    game.draw()
    game.draw()
    assert not game.screen._holds and abs(game.elapsed - moment) <= 1


def test_a_pause_ends_with_the_match_screens_state(tmp_path: Path) -> None:
    game = rival_drive(tmp_path)
    game.after(500)
    before = game.controller.to_save_data()
    game.key(pygame.K_p)
    game.draw()
    assert game.controller.to_save_data() == before  # the save never hears of it
    game.screen.settle()  # Return to Menu, or quitting
    assert not game.screen._holds and not game.screen.playback.replaying
    game.key(pygame.K_p)
    assert not game.screen._holds


def test_a_pause_never_outlives_the_two_minute_warning_or_the_result_box(tmp_path: Path) -> None:
    game = rival_drive(tmp_path)
    playback = game.screen.playback
    # The same replay with a 2:00 warning after its first play, then a held possession change.
    from src.ui.football_match_replay import RivalDriveEnd

    first = playback.shown - 1
    playback.warnings = (first,)
    playback.drive = RivalDriveEnd(start=first, hold=playback.target - 1, end=playback.target,
                                   headline="EMBERS PUNT", detail="", button="TAKE THE BALL")
    game.after(500)
    game.key(pygame.K_p)
    game.after(10_000)
    assert playback.replaying and not playback.warning_open(game.screen.play_time())
    game.key(pygame.K_p)
    game.after(PERK_EVENT_DURATION_MS - 501)
    assert not playback.warning_open(game.screen.play_time())
    game.after(1)
    assert playback.warning_open(game.screen.play_time())
    game.key(pygame.K_p)  # nothing is replaying behind the warning
    assert not game.screen._holds
    game.screen.close_warning()
    game.draw()
    game.after(300)
    game.key(pygame.K_p)
    assert game.screen.replay_paused
    game.key(pygame.K_s)
    game.draw()
    assert playback.box_open and not game.screen._holds
    # No plate, badge, or replay button shows with the result box.
    assert not {"+10", "+6", BANNER_TEXT, REPLAY_PAUSE_LABEL, REPLAY_PLAY_LABEL} & set(game.texts)
    assert not [b for b in game.run.buttons if b.variant == PERK_BADGE_VARIANT]
    game.key(pygame.K_p)
    assert not game.screen._holds
    game.key(pygame.K_RETURN)
    game.draw()
    assert not playback.box_open


def test_enter_after_the_replay_never_plays_a_card(tmp_path: Path) -> None:
    game = rival_drive(tmp_path)
    game.after(300)
    game.click(REPLAY_PAUSE_LABEL)
    game.draw()
    assert game.run.buttons[game.run.focus_index].variant == REPLAY_PAUSE_VARIANT
    game.click(REPLAY_PLAY_LABEL)
    events = len(game.sim.state.match_events)
    for _ in range(4):
        game.after(PERK_EVENT_DURATION_MS)
    assert not game.screen.playback.replaying and game.run.focus_index == 0
    assert len(game.sim.state.match_events) == events


@pytest.mark.parametrize(("side", "name"), CASES)
def test_every_results_box_is_whole_at_the_longest_names(side: FootballTeamSide, name: str) -> None:
    pygame.font.init()
    event = results(side)[name][0]
    told = outcome(event, _event(1, KICKOFF, side, 40.0), HUMAN, RIVAL, clock="CLOCK RAN OUT")
    for label in ("REPLAYING · PLAY 24 · [S] SKIP", PAUSED_LABEL, READING_LABEL):
        with text_audit() as records:
            draw_outcome_strip(pygame.Surface((1280, 720)), STRIP_RECT, told, prompt="", actions=[],
                               playback_label=label, elapsed_ms=2_000)
        texts = [text for text, _rect, _container in records]
        assert told.play in texts and label in texts
        assert not any("..." in text or "\u2026" in text for text in texts)
        assert all(STRIP_RECT.contains(rect) for _text, rect, _container in records)
        assert all(note in " ".join(texts) for note in told.notes), texts


# -- badges ------------------------------------------------------------------------------

def test_a_human_plays_badges_wait_for_the_plate_and_only_time_moves_their_turns() -> None:
    turns = BadgeTurns()
    turns.update("p", 0, 0)
    assert turns.arrived() is None and turns.next_change(1) == BADGE_FROM_MS
    turns.update("p", 700, 700)
    assert 0 < turns.arrived() < 1 and turns.next_change(1) == 0
    turns.update("p", 1_700, 1_700)
    assert turns.arrived() == 1 and turns.next_change(1) is None and turns.page(2) == 0
    wait = turns.next_change(2)
    turns.update("p", 9_000, 9_000, running=False)  # open rules hold them
    assert turns.next_change(2) == wait == BADGE_FROM_MS + BADGE_TURN_MS - 1_700
    turns.update("p", 9_000 + wait - 1, 9_000 + wait - 1)
    assert turns.page(2) == 0
    turns.update("p", 9_000 + wait, 9_000 + wait)
    assert turns.page(2) == 1 and turns.next_change(2) == BADGE_TURN_MS


@pytest.mark.parametrize("count", (1, 2, 3, 4))
def test_a_replayed_play_splits_its_two_seconds_evenly(count: int) -> None:
    turns, pages = BadgeTurns(), []
    length = PERK_EVENT_DURATION_MS
    for ms in range(length):
        turns.update("p", ms, ms, quick=True, length=length)
        page = turns.page(count)
        if pages and page != pages[-1]:
            assert change == 1  # the frame it asked for is the one where the turn changes
        change = turns.next_change(count)
        pages.append(page)
    assert pages == sorted(pages) and set(pages) == set(range(count))
    times = [pages.count(page) for page in range(count)]
    assert max(times) - min(times) <= 1
    # Left up after the replay they go around again, a normal turn each.
    turns.update("p", length, length, quick=True)
    assert turns.page(count) == 0
    turns.update("p", length + BADGE_TURN_MS, length + BADGE_TURN_MS, quick=True)
    assert turns.page(count) == min(1, count - 1)


def test_a_pause_gives_every_badge_a_normal_turn_and_then_goes_back() -> None:
    turns, length = BadgeTurns(), PERK_EVENT_DURATION_MS
    turns.update("p", 50, 0, quick=True, length=length, paused=True)
    assert turns.arrived() == 1  # there to read at once
    turns.update("q", 1_100, 100, quick=True, length=length)
    assert turns.page(2) == 1
    seen = []
    for now in range(100, 100 + 2 * BADGE_TURN_MS, 100):
        turns.update("q", 1_100, now, quick=True, length=length, paused=True)
        seen.append(turns.page(2))
    assert seen == [1] * 15 + [0] * 15 and turns.next_change(2) == 100
    turns.update("q", 1_100, 60_000, quick=True, length=length, paused=True, running=False)
    assert turns.page(2) == 0  # one being read stays put
    turns.update("q", 1_100, 60_000, quick=True, length=length)
    assert turns.page(2) == 1 and turns.next_change(2) == 900


@pytest.mark.parametrize(("fired", "order"), [
    # What changed the result, the last to act first; then what triggered, power bonuses after
    # the rest; then what stands.
    (((K.MOMENTUM, 0), (K.TEMPO_READ, 0)), (K.TEMPO_READ, K.MOMENTUM)),
    (((K.CAPTAINS_ADJUSTMENT, 1), (K.MOMENTUM, 0)), (K.MOMENTUM, K.CAPTAINS_ADJUSTMENT)),
    (((K.MOMENTUM, 0), (K.SCREEN_WALL, 1), (K.CHECKDOWN, 0)), (K.CHECKDOWN, K.MOMENTUM)),
    (((K.CHECKDOWN, 0), (K.MOVE_THE_STICKS, 0)), (K.MOVE_THE_STICKS, K.CHECKDOWN)),
    (((K.CHECKDOWN, 0), (K.DEEP_LOCK, 0)), (K.DEEP_LOCK, K.CHECKDOWN)),
    (((K.PYLON_REACH, 0), (K.LAST_LINE, 0)), (K.LAST_LINE, K.PYLON_REACH)),
    (((K.TIP_DRILL, 0), (K.HOUSE_CALL, 0), (K.SUDDEN_CHANGE, 0), (K.SHORT_FIELD, 0)),
     (K.HOUSE_CALL, K.TIP_DRILL, K.SUDDEN_CHANGE, K.SHORT_FIELD)),
    (((K.CAPTAINS_ADJUSTMENT, 1), (K.TEMPO_READ, 0)), (K.TEMPO_READ, K.CAPTAINS_ADJUSTMENT)),
    (((K.MOMENTUM, 0), (K.CONTESTED_CATCH, 0)), (K.CONTESTED_CATCH, K.MOMENTUM)),
])
def test_the_plate_picks_the_perk_closest_to_the_result(fired, order) -> None:
    previous = _event(1, KICKOFF, B, 40.0)
    activations = [FootballPerkActivation(kind, A, 2.0, bool(applied)) for kind, applied in fired]
    told = outcome(with_perks(_snap(2, PASS, B, 46, 6.0), *activations), previous, "Owls", "Hawks")
    # (My own Screen Wall's standing effect is one of the hidden ones.)
    assert tuple(perk.kind for perk in told.perks) == order
    plate = result_plate(told, 46.0)
    if set(order) <= {K.MOMENTUM, K.CAPTAINS_ADJUSTMENT}:
        assert plate.perk is None  # nothing but power
    else:
        assert plate.perk == (player_perk(order[0]).name.upper(), activation_result(told.perks[0]))
    # Every hidden perk, anywhere among them, leaves the order as it was.
    for kind, side, applied in HIDDEN:
        hidden = FootballPerkActivation(kind, side, 3.0, applied)
        for at in range(len(activations) + 1):
            mixed = [*activations[:at], hidden, *activations[at:]]
            assert outcome(with_perks(_snap(2, PASS, B, 46, 6.0), *mixed), previous,
                           "Owls", "Hawks").perks == told.perks


def test_a_failed_reroll_did_not_change_the_result() -> None:
    previous = _event(1, KICKOFF, A, 40.0)
    event = _snap(2, PASS, A, 40, 0.0, incomplete=True)
    fired = (FootballPerkActivation(K.CONTESTED_CATCH, A, 0.0), FootballPerkActivation(K.SHORT_MEMORY, A, 1.0))
    told = outcome(with_perks(event, *fired), previous, "Owls", "Hawks")
    assert [perk.kind for perk in told.perks] == [K.SHORT_MEMORY, K.CONTESTED_CATCH]


def test_a_triggered_perk_comes_before_a_standing_bonus_and_wears_its_teams_look() -> None:
    pygame.font.init()
    previous = _event(1, KICKOFF, A, 40.0)
    event = with_perks(_snap(2, RUN, A, 46, 6.0), FootballPerkActivation(K.MOMENTUM, A, 1.0, True),
                       FootballPerkActivation(K.MOVE_THE_STICKS, A, 1.0))
    told = outcome(event, previous, "Owls", "Hawks")
    badges = perk_badges(told, perk_match(), {})
    assert [badge.name for badge in badges] == ["MOVE THE STICKS", "MOMENTUM"]
    assert badges[1].effect == "RB +1 POWER"


# -- secrets -----------------------------------------------------------------------------

HIDDEN = [(kind, B, applied) for kind in sorted(DEFENSE_SCHEME_KEYED_PERKS, key=lambda item: item.value)
          for applied in (False, True) if kind is not K.CAPTAINS_ADJUSTMENT or applied]
HIDDEN.append((K.SCREEN_WALL, A, True))
MOMENTS = (0, 200, 450, 700, 900, 1_200, BADGE_FROM_MS + BADGE_TURN_MS + 50, 5_000)


def _film(game: Game, activations, asked: list, monkeypatch) -> tuple[list, list]:
    """The pictures and frame requests after the last snap, with these perks on it."""
    state = game.sim.state
    last = state.match_events[-1]
    events = (*state.match_events[:-1], with_perks(last, *activations))
    game.screen.reset()
    game.sim.state = replace(state, match_events=events[:-1])
    game.draw()
    game.sim.state = replace(state, match_events=events)
    asked.clear()
    start, pictures = game.now, []
    for moment in MOMENTS:
        game.now = start + moment
        pictures.append(game.picture())
    game.now = start + 20_000
    return pictures, list(asked)


@pytest.mark.slow
@pytest.mark.parametrize(("card", "yards"), (("inside_run_rb", -3.0), ("short_pass_wr", -3.0), ("deep_pass_qb", 60.0)))
@pytest.mark.parametrize("visible", (0, 1))
def test_a_hidden_perk_changes_no_pixel_and_no_timing(
        tmp_path: Path, monkeypatch, card, yards, visible) -> None:
    """On a loss, and on a touchdown (its banner's tag, then its plate)."""
    game = Game(tmp_path, offense_field_position=40.0)
    _select(game.sim, "stop_inside_run_dl" if yards > 0 else "stop_deep_pass_s")
    game.draw()
    game.snap(A, card, yards)
    assert (game.sim.state.conversion_team is A) == (yards > 0)
    asked: list = []
    monkeypatch.setattr(frame_clock, "visible", lambda: True)
    monkeypatch.setattr(frame_clock, "now", lambda: 0)  # requests relative to the frame
    monkeypatch.setattr(frame_clock, "wake_at", lambda ms, **kw: asked.append((ms, str(kw))))
    shown = (FootballPerkActivation(K.MOMENTUM, A, 1.0, True),) if visible else ()
    clean = _film(game, shown, asked, monkeypatch)
    # The film is sensitive: one more perk the human may see changes it.
    assert _film(game, (*shown, FootballPerkActivation(K.DECOY, A, 1.0)), asked, monkeypatch) != clean
    for kind, side, applied in HIDDEN:
        hidden = FootballPerkActivation(kind, side, 3.0, applied)
        assert play_ms(with_perks(game.sim.state.match_events[-1], hidden)) == EVENT_DURATION_MS
        for activations in ((hidden, *shown), (*shown, hidden)):
            assert _film(game, activations, asked, monkeypatch) == clean, (kind, applied)


# -- only what moves is redrawn ------------------------------------------------------------

@pytest.mark.slow
@pytest.mark.parametrize("play", ("touchdown", "run"))
def test_partial_frames_leave_no_marks(tmp_path: Path, monkeypatch, play) -> None:
    """Each frame the screen asks for, redrawn only where it asked, is the whole picture."""
    if play == "touchdown":
        game = scored(tmp_path)
    else:
        game = Game(tmp_path, (K.MOMENTUM,))
        _select(game.sim, "stop_deep_pass_s")
        game.draw()
        for yards in (4.0, 6.0):
            game.snap(A, "inside_run_rb", yards)
        game.screen.reset()
        state = game.sim.state
        game.sim.state = replace(state, match_events=state.match_events[:-1])
        game.draw()
        game.sim.state = state
    monkeypatch.setattr(frame_clock, "now", lambda: game.now)
    monkeypatch.setattr(frame_clock, "visible", lambda: True)
    start = game.now
    canvas = game.draw()
    areas, full = set(), 0
    frame_clock.begin_frame()
    game.draw()
    while game.now < start + 3_000:
        game.now += 16
        due = frame_clock.frames_due(game.now)
        if due:
            area = frame_clock.begin_motion(game.now)
            if area is None:
                frame_clock.begin_frame()
                canvas, full = game.draw(), full + 1
            else:
                areas.add(tuple(area))
                canvas.set_clip(area)
                game.desktop.router.draw(canvas)
                canvas.set_clip(None)
        whole = game.picture()
        elapsed = game.now - start
        before = pygame.image.tobytes(canvas, "RGB")
        if before != whole:
            same = pygame.image.frombytes(whole, (1280, 720), "RGB")
            for rect in (FIELD_RECT, STRIP_RECT):
                assert pygame.image.tobytes(canvas.subsurface(rect), "RGB") == pygame.image.tobytes(
                    same.subsurface(rect), "RGB"), (elapsed, rect)
    assert tuple(FIELD_RECT) in areas and full <= 3


def test_a_paused_replay_asks_for_no_frames(tmp_path: Path, monkeypatch) -> None:
    game = rival_drive(tmp_path)
    game.after(PERK_EVENT_DURATION_MS + 900)
    monkeypatch.setattr(frame_clock, "now", lambda: game.now)
    monkeypatch.setattr(frame_clock, "visible", lambda: True)
    game.key(pygame.K_p)
    game.draw()
    frame_clock.begin_frame()
    game.draw()
    assert not frame_clock.due(game.now + 60_000)  # both badges fit: nothing takes turns
    game.key(pygame.K_p)
    frame_clock.begin_frame()
    game.draw()
    left = PERK_EVENT_DURATION_MS - 900
    assert not frame_clock.due(game.now + left - 1) and frame_clock.due(game.now + left)
