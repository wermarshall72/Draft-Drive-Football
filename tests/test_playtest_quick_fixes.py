"""Project plan step 8: quick fixes from the first Hard playtest.

1. Card names that contain a stat word never draw a stat icon, wherever the name
   appears (no real card has one since plan step 22H: two are renamed here).
2. Every yardage number on the match screen is a whole number; the shop,
   Playbook, and their inspect panels keep one decimal.
"""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football import FootballMatchEvent, FootballPlayResult
from src.engine.football_enums import (
    FootballCardFamily,
    DefensiveSchemeAction,
    FootballConversionAction,
    FootballMatchStatus,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football import FootballCardCopy
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_shop_models import FootballShopRarity
from src.engine.football_estimates import calculate_blind_play_estimate, calculate_standardized_play_estimate
from src.ui import stat_icons
from src.ui.football_card_faces import (
    card_edge,
    copy_face,
    draw_card_face,
    draw_mini_face,
    draw_play_card_face,
    play_face,
    shop_face,
)
from src.ui.football_card_boxes import card_boxes, draw_card_boxes
from src.ui.football_match_events import format_yards, outcome, whole_yards
from src.ui.football_match_hand import tooltip_lines
from src.ui.football_ui_kit import match_font, text_audit
from src.ui.football_match_perks import draw_read_keys_panel
from tests.perk_helpers import snap, with_hand
from tests.test_football_desktop import _assert_text_fits, _surface
from tests.test_football_perk_ui import _scenario, _select, _show, _texts

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
POWER_CARDS = ("outside_run_qb", "inside_run_rb")
POWER_NAMES = {FootballCardFamily.OUTSIDE_RUN: "Power Toss", FootballCardFamily.INSIDE_RUN: "Power Run"}
COMMON = FootballShopRarity.COMMON
CARD_NAME = re.compile(r"power\s+(toss|run)", re.IGNORECASE)


@pytest.fixture(autouse=True)
def _fonts() -> None:
    pygame.font.init()


@pytest.fixture
def power_names(monkeypatch):
    """Both runs renamed to names holding a stat word."""
    monkeypatch.setattr(FootballCardFamily, "label", property(
        lambda family: POWER_NAMES.get(family) or family.value.replace("_", " ").title()))
    stat_icons._card_name_pattern.cache_clear()
    pattern = stat_icons._card_name_pattern
    yield
    pattern.cache_clear()


@pytest.fixture
def icons_on_names(monkeypatch, power_names) -> list[str]:
    """Every text in which a stat icon was placed on a card name's stat word."""
    drawn: list[str] = []
    original = stat_icons._segments

    def spy(text: str):
        pieces = original(text)
        offset = 0
        for piece, stat in pieces:
            if stat and CARD_NAME.match(text, offset):
                drawn.append(text)
            offset += len(piece)
        return pieces

    monkeypatch.setattr(stat_icons, "_segments", spy)
    return drawn


# -- 1. no stat icon in card names --------------------------------------------------


def test_the_spy_catches_an_icon_on_a_card_name(monkeypatch, icons_on_names) -> None:
    """Without the card-name rule the spy would flag the name; stat words outside a
    name keep their icon."""
    font = match_font(14)
    font.render("QB +2 POWER · POWER RUN", True, pygame.Color("white"))
    assert icons_on_names == []
    assert font.size("QB +2 POWER")[0] > stat_icons.without_stat_icons(font).size("QB +2 POWER")[0]
    monkeypatch.setattr(stat_icons, "_card_name_pattern", lambda: None)
    font.render("POWER TOSS · +4 YARDS", True, pygame.Color("white"))
    assert set(icons_on_names) == {"POWER TOSS · +4 YARDS"}


def test_power_card_names_are_plain_text_on_every_card_face(icons_on_names) -> None:
    surface = pygame.Surface((1280, 720))
    for card_id in POWER_CARDS:
        definition = OFFENSIVE_PLAY_CATALOG[card_id]
        name = definition.name.upper()
        with text_audit() as records:
            # Match hand face (with energy bars), shop and Playbook face, mini faces
            # (deck / discard pile top, pile list, Read Keys), and the hover boxes.
            draw_card_face(surface, pygame.Rect(20, 20, 120, 190), play_face(
                definition, clock="25S",
                bars={position: 2.0 for position in (definition.lead,)},
            ), edge=card_edge(card_id))
            draw_card_face(surface, pygame.Rect(160, 20, 84, 150), shop_face(definition),
                           edge=card_edge(card_id))
            draw_play_card_face(surface, pygame.Rect(260, 20, 150, 230), definition, COMMON, bottom_gap=40)
            draw_mini_face(surface, pygame.Rect(440, 20, 70, 96), copy_face(FootballCardCopy("copy", card_id), True),
                           edge=card_edge(card_id))
            draw_card_boxes(surface, card_boxes(definition), pygame.Rect(600, 200, 100, 100))
        texts = _texts(records)
        assert sum(name in text or text in name for text in texts) >= 3
    assert icons_on_names == []


def test_power_card_names_are_plain_text_across_the_match_screen(tmp_path: Path, icons_on_names) -> None:
    """Hand, outcome strip, Play Log, deck / discard piles and the pile list popup,
    and the Read Keys panel."""
    desktop, controller, simulator = _scenario(tmp_path)
    _select(simulator, "stop_inside_run_dl")
    with_hand(simulator, A, (*POWER_CARDS, "short_pass_wr"))
    texts = _texts(_show(desktop))
    joined = " ".join(texts)  # a hand card may wrap its name
    assert "POWER TOSS" in joined and "POWER RUN" in joined

    snap(simulator, "outside_run_qb", yards=4.0)
    texts = _texts(_show(desktop))
    assert "POWER TOSS" in texts  # the box under the field leads with the play's name

    screen = desktop.run_screen.match_screen
    for open_popup in (screen.open_play_log, lambda: screen.open_pile("offense_discard")):
        open_popup()
        with text_audit() as records:
            desktop.router.draw(_surface())
        assert any("POWER TOSS" in text for text in _texts(records))
        screen.popup.close()

    with_hand(simulator, B, POWER_CARDS)
    draw_read_keys_panel(_surface(), pygame.Rect(0, 92, 1280, 286), simulator.state)
    assert icons_on_names == []


# -- 2. whole-number yards on the match screen -------------------------------------


@pytest.mark.parametrize(("yards", "to_go", "reached", "text"), [
    (6.5, None, False, "+7 YARDS"),       # half up, never banker's
    (4.5, None, False, "+5 YARDS"),
    (2.5, None, False, "+3 YARDS"),
    (4.4, None, False, "+4 YARDS"),
    (1.0, None, False, "+1 YARD"),
    (-1.2, None, False, "-1 YARD"),
    (-0.5, None, False, "-1 YARD"),       # losses round half away from zero
    (-2.5, None, False, "-3 YARDS"),
    (0.4, None, False, "NO GAIN"),
    (-0.4, None, False, "NO GAIN"),
    (0.0, None, False, "NO GAIN"),
    (9.6, 10.0, False, "+9 YARDS"),       # short of the line: toward zero
    (1.9, 2.0, False, "+1 YARD"),
    (0.8, 10.0, False, "NO GAIN"),
    (-1.5, 10.0, False, "-2 YARDS"),      # losses are never 'short of the line'
    (0.3, 0.3, False, "+1 YARD"),         # reaching 4th & inches
    (10.2, 10.0, False, "+10 YARDS"),
    (10.0, 10.0, False, "+10 YARDS"),
    (2.6, 2.4, False, "+3 YARDS"),
    (2.2, 2.4, True, "+3 YARDS"),         # a first down never shows less than the distance
    (12.4, 10.0, True, "+12 YARDS"),
])
def test_format_yards_rounds_to_whole_numbers(yards, to_go, reached, text) -> None:
    assert format_yards(yards, to_go=to_go, reached=reached) == text


def test_whole_yards_rounds_half_up_and_losses_away_from_zero() -> None:
    assert [whole_yards(value) for value in (0.5, 1.5, 2.5, 6.49, -0.5, -1.5, -0.49)] == [1, 2, 3, 6, -1, -2, 0]


def _event(sequence, action, position, *, down=1, yards_to_go=10.0, **fields) -> FootballMatchEvent:
    return FootballMatchEvent(
        sequence=sequence, action=action, team_a_score=fields.pop("team_a_score", 0), team_b_score=0,
        possession=fields.pop("possession", A), offense_field_position=position, down=down,
        yards_to_go=yards_to_go, game_clock_seconds=600, period=1,
        status=FootballMatchStatus.IN_PROGRESS, **fields,
    )


def _snap(sequence, yards, position, *, down, yards_to_go, **fields) -> FootballMatchEvent:
    points = fields.pop("points", 0)
    result = FootballPlayResult(OffensivePlayAction.INSIDE_RUN_RB, yards, 25, points_scored=points)
    return _event(sequence, OffensivePlayAction.INSIDE_RUN_RB, position, down=down, yards_to_go=yards_to_go,
                  play_result=result, points_scored=points, clock_seconds_used=25, **fields)


def test_outcome_strip_yards_are_whole_numbers() -> None:
    third_and_ten = _event(1, DefensiveSchemeAction.STOP_INSIDE_RUN_DL, 40.0, down=3, yards_to_go=10.0)
    short = _snap(2, 9.6, 49.6, down=4, yards_to_go=0.4)
    assert outcome(short, third_and_ten, "Home", "Away").headline == "+9 YARDS"
    fourth_and_inches = _event(1, DefensiveSchemeAction.STOP_INSIDE_RUN_DL, 49.7, down=4, yards_to_go=0.3)
    moved = _snap(2, 0.3, 50.0, down=1, yards_to_go=10.0)
    assert outcome(moved, fourth_and_inches, "Home", "Away").headline == "+1 YARD · FIRST DOWN"
    first = _event(1, DefensiveSchemeAction.STOP_INSIDE_RUN_DL, 30.0)
    assert outcome(_snap(2, 6.5, 36.5, down=2, yards_to_go=3.5), first, "H", "A").headline == "+6 YARDS"
    assert outcome(_snap(2, -0.5, 29.5, down=2, yards_to_go=10.5), first, "H", "A").headline == "-1 YARD"
    assert outcome(_snap(2, 0.4, 30.4, down=2, yards_to_go=9.6), first, "H", "A").headline == "NO GAIN"
    goal = _event(1, DefensiveSchemeAction.STOP_INSIDE_RUN_DL, 99.6, down=1, yards_to_go=0.4)
    touchdown = _snap(2, 0.4, 25.0, down=1, yards_to_go=10.0, points=6, scoring_team=A,
                      team_a_score=6)
    assert outcome(touchdown, goal, "Home", "Away").detail.endswith("· +1 YARD")
    failed_try = _event(3, FootballConversionAction.TWO_POINT, 25.0, card_id="inside_run_rb",
                        gross_yards=1.7, description="Two-point power run failed",
                        possession=B, team_a_score=6)
    assert outcome(failed_try, touchdown, "Home", "Away").detail.endswith("· +1 YARD")


def test_hand_cards_and_tooltip_show_whole_yards_in_a_match(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(tmp_path)
    _select(simulator, "stop_inside_run_dl")
    with_hand(simulator, A, ("deep_pass_qb", "inside_run_rb", "short_pass_wr"))
    texts = _texts(_show(desktop))  # _show checks every text fits its box
    match = simulator.state
    hand = desktop.run_screen.match_screen.hand
    for card_id in ("deep_pass_qb", "inside_run_rb", "short_pass_wr"):
        estimate = calculate_blind_play_estimate(match, OFFENSIVE_PLAY_CATALOG[card_id].action)
        preview = hand.card_preview(match, card_id)
        assert preview.live and preview.yards == str(whole_yards(estimate.expected_yards))
        assert preview.tooltip[0] == f"~{whole_yards(estimate.expected_yards)} yds expected"
    assert not any("YDS" in text for text in texts)  # the hover box has them
    assert not any(re.fullmatch(r"-?\d+\.\d", text) for text in texts)

    # Off the ball the printed base yards are whole numbers too.
    defending = replace(match, possession=B)
    base = hand.card_preview(defending, "deep_pass_qb")
    assert not base.live
    assert base.yards == str(whole_yards(
        calculate_standardized_play_estimate(OFFENSIVE_PLAY_CATALOG["deep_pass_qb"].action).expected_yards))


def test_tooltip_line_keeps_the_tilde_with_a_whole_number(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(tmp_path)
    _select(simulator, "stop_inside_run_dl")
    estimate = calculate_blind_play_estimate(simulator.state, OffensivePlayAction.INSIDE_RUN_RB)
    line = tooltip_lines(simulator.state, estimate, 25)[0]
    assert re.fullmatch(r"~-?\d+ yds expected", line)


def test_shop_playbook_and_inspect_keep_one_decimal() -> None:
    surface = pygame.Surface((1280, 720))
    definition = OFFENSIVE_PLAY_CATALOG["outside_run_qb"]
    with text_audit() as records:
        draw_play_card_face(surface, pygame.Rect(20, 20, 150, 230), definition, COMMON, bottom_gap=40)
        draw_card_boxes(surface, card_boxes(definition), pygame.Rect(600, 200, 100, 100))
    _assert_text_fits(records)
    texts = _texts(records)
    assert any(re.search(r"\d+\.\d YDS", text) for text in texts)  # the face
    assert any(re.search(r"[Aa]bout -?\d+\.\d yards", text) for text in texts)  # the hover box
