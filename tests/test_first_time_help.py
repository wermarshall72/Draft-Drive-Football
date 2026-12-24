"""First-time player help: "stops" wording, card tooltips (blind to the rival's
secret defense call), the defense prompt and scouting line, one-time tips, and
the How to Play page."""

from __future__ import annotations

import ast
import json
import os
import re
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.ui.football_player_perks import POSITION_SHORT
from src.profile import ProfileController, TeamProfile, load_profile, save_profile
from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_enums import (
    RUN_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballTeamSide,
)
from src.engine.football_run_state import FootballHumanDecision
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_clock import adjusted_offensive_play_clock_seconds
from src.engine.football_estimates import calculate_blind_play_estimate, open_big_play_chance
from src.ui.application import DesktopApplication
from src.ui.football_match_events import whole_yards
from src.ui.football_card_boxes import card_boxes
from src.ui.football_card_boxes import coach_lines, perk_lines
from src.ui.football_match_hand import SECRET_DEFENSE_LINE, _percent
from src.ui.football_match_outcome import (
    DEFENSE_PROMPT,
    DEFENSE_SUBLINE,
    SHORT_PROMPTS,
    draw_outcome_strip,
    prompt_lines,
    scouting_line,
    status_prompt,
)
from src.ui.football_match_layout import FIELD_RECT, HAND_RECT, SCOREBOARD_RECT, STRIP_RECT
from src.ui.football_tips import (
    GOT_IT,
    TIP_DEFENSE,
    TIP_FOURTH_DOWN,
    TIP_IDS,
    TIP_OFFENSE,
    TIP_SHOP,
    TIP_TEXT,
    TIP_TWO_POINT,
    TipState,
)
from src.ui.football_ui_kit import text_audit
from src.ui.how_to_play import SECTIONS
from src.ui.layout import LOGICAL_SIZE
from src.ui.profile_screen import RESET_TIPS

from test_football_desktop import (
    _activate,
    _assert_text_fits,
    _draft_to_shop,
    _new_desktop,
    _play_human_decision,
    _skip_match_playback,
    _start_match,
    _start_run,
)

UI_DIR = Path(__file__).resolve().parents[1] / "src" / "ui"


def _surface() -> pygame.Surface:
    return pygame.Surface(LOGICAL_SIZE)


def _draw(desktop: DesktopApplication) -> list[tuple[str, pygame.Rect, pygame.Rect]]:
    with text_audit() as records:
        desktop.router.draw(_surface())
    return records


def _texts(records) -> list[str]:
    return [text for text, _rect, _container in records]


def _mark_all_seen(desktop: DesktopApplication) -> None:
    desktop.run_screen.tips.seen.update(TIP_IDS)
    desktop.run_screen.tips.dismiss()


def _drive_to(desktop: DesktopApplication, decision: FootballHumanDecision, limit: int = 400) -> None:
    controller = desktop.football_controller
    for _ in range(limit):
        _skip_match_playback(desktop)
        current = controller.state.human_decision
        if current is decision:
            desktop.router.draw(_surface())
            return
        _play_human_decision(desktop)
    raise AssertionError(f"never reached {decision}")


def _set_offense(desktop: DesktopApplication, scheme: DefensiveSchemeAction,
                 card_ids: tuple[str, ...]) -> None:
    """At a human offensive call, set the rival's defense call and the human's hand."""
    controller = desktop.football_controller
    simulator = controller._simulator
    state = simulator.state
    offense = state.team_a_offense_deck
    hand = tuple(FootballCardCopy(f"help-hand-{i}", card_id) for i, card_id in enumerate(card_ids))
    deck = FootballDeckState(offense.owned + hand, draw_pile=offense.draw_pile + offense.hand,
                             hand=hand, discard_pile=offense.discard_pile)
    simulator.state = replace(state, team_a_offense_deck=deck, current_drive_defensive_scheme=scheme)
    desktop.run_screen.state = controller.state


def _string_literals(path: Path) -> list[str]:
    tree = ast.parse(path.read_text())
    return [node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)]


# -- wording ------------------------------------------------------------------------

def test_no_player_facing_counters_wording_remains_in_ui_strings() -> None:
    pattern = re.compile(r"\bcounter(s|ed)?\b", re.IGNORECASE)
    offenders = []
    for path in UI_DIR.glob("*.py"):
        for text in _string_literals(path):
            # Code names in docstrings are not player-facing wording.
            if pattern.search(text) and "\n" not in text.strip():
                offenders.append((path.name, text))
    assert offenders == []


def test_stops_wording_on_hand_strip_shop_and_playbook(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    shop_texts = _texts(_draw(desktop))
    _activate(desktop, "PLAYBOOK")
    playbook_texts = _texts(_draw(desktop))
    assert "STOPS" in playbook_texts
    desktop.run_screen._leave_shop_review()
    _activate(desktop, "START MATCH")
    _drive_to(desktop, FootballHumanDecision.OFFENSIVE_PLAY)
    match_texts = _texts(_draw(desktop))
    assert "STOPS" in match_texts
    # The rival's defense call is secret: the strip never says what it stops.
    assert not any("· STOPS " in text for text in match_texts)
    for texts in (shop_texts, playbook_texts, match_texts):
        assert not [t for t in texts if "COUNTER" in t.upper() and "COUNTER RUN" not in t.upper()]


def test_shop_scheme_cards_say_stops() -> None:
    for definition in DEFENSIVE_SCHEME_CATALOG.values():
        text = card_boxes(definition)[0].text
        assert f"Big stop on {definition.family.label}." in text and "Small stop on" in text


# -- the card tooltip ---------------------------------------------------------------

def test_no_stopped_tag_on_offense_cards_and_none_during_replays(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    _mark_all_seen(desktop)
    _drive_to(desktop, FootballHumanDecision.OFFENSIVE_PLAY)
    _set_offense(desktop, DefensiveSchemeAction.STOP_DEEP_PASS_S, ("deep_pass_qb", "deep_pass_qb", "inside_run_rb"))
    records = _draw(desktop)
    assert "STOPPED" not in _texts(records)
    _assert_text_fits(records)
    screen = desktop.run_screen.match_screen
    state = desktop.football_controller.state
    with text_audit() as records:
        screen.hand.draw(
            _surface(), HAND_RECT, state, state.match, screen.interaction, input_blocked=True,
            focus_index=0, hover_index=None, pressed_index=None, button_offset=0,
            choose_card=lambda _copy_id: None, choose_fallback=lambda _offensive: None,
        )
    assert "STOPPED" not in _texts(records)
    assert all(card.button is None for card in screen.hand.hover_cards)


def test_blocked_hands_open_no_boxes_except_the_call_in_force(tmp_path: Path) -> None:
    """A replay's hands are already past the play it shows, so they open nothing."""
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    _mark_all_seen(desktop)
    _drive_to(desktop, FootballHumanDecision.OFFENSIVE_PLAY)
    screen = desktop.run_screen.match_screen
    now = [10_000]
    screen.clock = lambda: now[0]
    screen.playback.blocking = lambda: True
    _draw(desktop)
    card = screen.hand.hover_cards[0]
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=card.rect.center))
    _draw(desktop)
    now[0] += 500
    _draw(desktop)
    assert screen.card_tip_rects == ()


def test_card_tooltip_lines_match_the_blind_estimate(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    _drive_to(desktop, FootballHumanDecision.OFFENSIVE_PLAY)
    _set_offense(desktop, DefensiveSchemeAction.STOP_DEEP_PASS_S, ("deep_pass_qb", "inside_run_rb", "short_pass_wr"))
    desktop.router.draw(_surface())
    match = desktop.football_controller.state.match
    hand = desktop.run_screen.match_screen.hand
    for card_id in ("deep_pass_qb", "inside_run_rb", "short_pass_wr"):
        definition = OFFENSIVE_PLAY_CATALOG[card_id]
        estimate = calculate_blind_play_estimate(match, definition.action)
        seconds = adjusted_offensive_play_clock_seconds(
            definition.clock_seconds, match.team_a_coach_upgrades)
        lines = hand.card_preview(match, card_id).tooltip
        assert lines[0] == f"~{whole_yards(estimate.expected_yards)} yds expected"
        if definition.family is FootballCardFamily.INSIDE_RUN:
            assert lines[1].endswith("fumble")
            value = float(lines[1][1:].split("%")[0])
            assert value == pytest.approx(estimate.turnover_probability * 100, abs=0.06)
        else:
            assert lines[1] == f"~{estimate.incomplete_probability * 100:.0f}% incomplete"
        chance = open_big_play_chance(match, definition.action, FootballTeamSide.TEAM_A)
        assert lines[2] == f"{_percent(chance)} big play if open"
        assert lines[3] == f"{seconds}s clock"
        assert lines[4] == SECRET_DEFENSE_LINE
        hovered = next(card for card in hand.hover_cards if card.card.card_id == card_id)
        box, *others = hand.hover_boxes(match, hovered)
        coach = [line for line, _tone in coach_lines(definition, match.team_a, definition.family in RUN_FAMILIES)]
        if others and others[0].title == coach[0]:  # too tall for one: the coach has their own box
            assert [line for line, _tone in others[0].lines] == coach[1:]
            coach = []
        assert [line for line, _tone in box.lines] == [
            f"{definition.football_name}, led by your {POSITION_SHORT[definition.lead]}", definition.description,
            *(line for line, _tone in perk_lines(match.team_a.players[definition.lead], hand.card_preview(match, card_id).perks_on)),
            *coach,
            *lines]


def test_card_tooltip_appears_after_a_short_hover_beside_the_card_in_the_hand(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    _mark_all_seen(desktop)
    _drive_to(desktop, FootballHumanDecision.OFFENSIVE_PLAY)
    _set_offense(desktop, DefensiveSchemeAction.STOP_DEEP_PASS_S, ("deep_pass_qb", "inside_run_rb", "short_pass_wr"))
    now = [10_000]
    screen = desktop.run_screen.match_screen
    screen.clock = lambda: now[0]
    desktop.router.draw(_surface())
    card = next(b for b in desktop.run_screen.buttons if b.label == "DEEP PASS")
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=card.rect.center))
    texts = _texts(_draw(desktop))
    assert screen.card_tip_rect is None
    now[0] += 500
    texts = _texts(_draw(desktop))
    rect = screen.card_tip_rect
    # Beside the card, ending at the hand's top edge: it never covers the strip.
    assert rect is not None and HAND_RECT.contains(rect)
    assert not rect.colliderect(STRIP_RECT) and not rect.colliderect(card.rect)
    assert "DEEP PASS" in texts and SECRET_DEFENSE_LINE in texts
    assert not any(text.startswith("Stopped by") or text == "Open" for text in texts)
    # Esc hides the tooltip before it can pause.
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    _draw(desktop)
    assert screen.card_tip_rect is None and not screen.popup.open
    # Keyboard focus shows it too, once the pointer has left the cards.
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(640, 200)))
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB))
    _draw(desktop)
    now[0] += 500
    _draw(desktop)
    focused = desktop.run_screen.buttons[desktop.run_screen.focus_index]
    assert focused.variant == "hand-card" and focused.label != "DEEP PASS"
    assert screen.card_tip_rect is not None


def test_two_point_cards_keep_live_yards(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    _mark_all_seen(desktop)
    _drive_to(desktop, FootballHumanDecision.OFFENSIVE_PLAY)
    simulator = desktop.football_controller._simulator
    simulator.state = replace(simulator.state, conversion_team=FootballTeamSide.TEAM_A,
                              awaited_action=FootballAwaitedAction.CONVERSION,
                              offense_field_position=98.0, down=1, yards_to_go=2.0)
    desktop.run_screen.state = desktop.football_controller.state
    texts = _texts(_draw(desktop))
    assert not any("YDS" in text for text in texts)  # only the hover box has them
    screen = desktop.run_screen.match_screen
    plays = [card for card in screen.hand.hover_cards if card.group == "offense"
             and card.card.card_id in OFFENSIVE_PLAY_CATALOG]
    assert plays
    for card in plays:
        box = screen.hand.hover_boxes(simulator.state, card)[0].text
        assert "yds expected" in box and box.endswith(SECRET_DEFENSE_LINE)


# -- the defense call -------------------------------------------------------------

def _scouting_match(card_ids: list[str], name: str = "Hounds"):
    owned = tuple(FootballCardCopy(f"c{i}", card_id) for i, card_id in enumerate(card_ids))
    return SimpleNamespace(team_b_offense_deck=SimpleNamespace(owned=owned),
                           team_b=SimpleNamespace(team_name=name))


def test_scouting_line_uses_the_whole_owned_deck() -> None:
    assert scouting_line(_scouting_match(["deep_pass_qb", "deep_pass_qb", "inside_run_rb"])) == \
        "SCOUTING · HOUNDS LEAN DEEP PASS"
    assert scouting_line(_scouting_match(["deep_pass_qb", "inside_run_rb", "inside_run_rb_red_zone", "short_pass_ol"])) == \
        "SCOUTING · HOUNDS LEAN INSIDE RUN"
    tie = scouting_line(_scouting_match(["deep_pass_qb", "inside_run_rb"]))
    assert tie == "SCOUTING · HOUNDS LEAN INSIDE RUN OR DEEP PASS"
    assert scouting_line(_scouting_match(["deep_pass_qb", "inside_run_rb", "short_pass_wr"])) == \
        "SCOUTING · HOUNDS SHOW NO CLEAR LEAN"
    assert scouting_line(_scouting_match([])) is None
    assert scouting_line(SimpleNamespace(team_b_offense_deck=None)) is None


def test_defense_prompt_sub_line_and_scouting_render_in_the_strip(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    _mark_all_seen(desktop)
    _drive_to(desktop, FootballHumanDecision.DEFENSIVE_SCHEME)
    state = desktop.football_controller.state
    assert status_prompt(state) == DEFENSE_PROMPT == "PICK ONE DEFENSE FOR THIS DRIVE"
    lines = prompt_lines(state)
    assert lines[0] == DEFENSE_SUBLINE == "It stays until they score, punt, or turn it over"
    assert lines[1] == scouting_line(state.match) and lines[1].startswith("SCOUTING · ")
    records = _draw(desktop)
    in_strip = {text for text, rect, _ in records if STRIP_RECT.contains(rect)}
    assert {DEFENSE_PROMPT, DEFENSE_SUBLINE, lines[1]} <= in_strip
    _assert_text_fits(records)


# -- one-time tips ------------------------------------------------------------------

def test_shop_tip_shows_once_and_is_saved_to_the_profile(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    records = _draw(desktop)
    tips = desktop.run_screen.tips
    assert tips.current == TIP_SHOP and TIP_SHOP in tips.seen
    _assert_text_fits(records)
    saved = json.loads((tmp_path / "team.json").read_text())
    assert saved["seen_tips"] == [TIP_SHOP]
    assert desktop.profile.seen_tips == (TIP_SHOP,)
    # A later launch remembers it.
    reopened = DesktopApplication(ProfileController(tmp_path / "team.json"))
    assert TIP_SHOP in reopened.run_screen.tips.seen


def test_each_match_tip_shows_once_and_dismisses_on_the_decision(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    tips = desktop.run_screen.tips
    _drive_to(desktop, FootballHumanDecision.OFFENSIVE_PLAY)
    assert tips.current == TIP_OFFENSE
    texts = _texts(_draw(desktop))
    assert GOT_IT in texts
    _play_human_decision(desktop)
    _skip_match_playback(desktop)
    if desktop.football_controller.state.human_decision is FootballHumanDecision.OFFENSIVE_PLAY:
        assert tips.current is None  # the second call shows no tip
    _drive_to(desktop, FootballHumanDecision.DEFENSIVE_SCHEME)
    assert tips.current == TIP_DEFENSE
    rect = tips.rect
    assert rect is not None and STRIP_RECT.contains(rect)
    assert not rect.colliderect(HAND_RECT) and not rect.colliderect(FIELD_RECT)
    assert not rect.colliderect(SCOREBOARD_RECT)
    _play_human_decision(desktop)
    desktop.router.draw(_surface())
    assert tips.current != TIP_DEFENSE
    saved = json.loads((tmp_path / "team.json").read_text())["seen_tips"]
    assert TIP_OFFENSE in saved and TIP_DEFENSE in saved and TIP_SHOP in saved


def test_tips_never_block_clicks(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    _drive_to(desktop, FootballHumanDecision.OFFENSIVE_PLAY)
    tips = desktop.run_screen.tips
    assert tips.current == TIP_OFFENSE
    # A click on the tip's text (not GOT IT) passes through.
    point = (tips.rect.left + 30, tips.rect.centery)
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        assert not tips.handle_event(pygame.event.Event(kind, pos=point, button=1))
    # A hand card is still playable with the tip showing.
    events_before = len(desktop.football_controller.state.match.match_events)
    card = next(b for b in desktop.run_screen.buttons if b.variant == "hand-card" and b.enabled)
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        desktop.router.handle_event(pygame.event.Event(kind, pos=card.hit_rect.center, button=1))
    assert len(desktop.football_controller.state.match.match_events) > events_before


def test_fourth_down_tip_leaves_the_strip_buttons_clickable(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    _drive_to(desktop, FootballHumanDecision.OFFENSIVE_PLAY)
    simulator = desktop.football_controller._simulator
    simulator.state = replace(simulator.state, down=4,
                              awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
    desktop.run_screen.state = desktop.football_controller.state
    desktop.router.draw(_surface())
    tips = desktop.run_screen.tips
    assert tips.current == TIP_FOURTH_DOWN
    strip_buttons = [b for b in desktop.run_screen.buttons if b.variant.startswith("strip")]
    assert strip_buttons and not any(b.rect.colliderect(tips.rect) for b in strip_buttons)
    _activate(desktop, "PUNT")
    desktop.router.draw(_surface())
    assert tips.current != TIP_FOURTH_DOWN


def test_got_it_and_escape_dismiss_without_pausing(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    desktop.router.draw(_surface())
    tips = desktop.run_screen.tips
    assert tips.current == TIP_SHOP
    center = tips.button_rect.center
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        desktop.router.handle_event(pygame.event.Event(kind, pos=center, button=1))
    desktop.router.draw(_surface())
    assert tips.current is None and not desktop.run_screen.pause.is_open

    _activate(desktop, "START MATCH")
    _drive_to(desktop, FootballHumanDecision.OFFENSIVE_PLAY)
    assert tips.current == TIP_OFFENSE
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    desktop.router.draw(_surface())
    assert tips.current is None
    assert not desktop.run_screen.match_screen.popup.open
    # With no tip showing, Esc pauses as before.
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    assert desktop.run_screen.match_screen.popup.open


def test_tips_wait_out_replays(tmp_path: Path) -> None:
    state = TipState()
    assert state.update(None) is None  # a replay offers no tip
    assert state.update(TIP_DEFENSE, ("k", 1)) == TIP_DEFENSE
    assert state.update(None) is None and state.current is None
    assert state.update(TIP_DEFENSE, ("k", 1)) is None  # seen
    assert state.update(TIP_TWO_POINT, 1, hold=True) is None and TIP_TWO_POINT not in state.seen


STRIP_CASES = {
    TIP_OFFENSE: ({}, "YOUR BALL · PLAY AN OFFENSE CARD"),
    TIP_DEFENSE: (None, DEFENSE_PROMPT),
    TIP_FOURTH_DOWN: (dict(down=4, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION),
                      "4TH DOWN · MAKE THE CALL"),
    TIP_TWO_POINT: (dict(awaited_action=FootballAwaitedAction.CONVERSION,
                         conversion_team=FootballTeamSide.TEAM_A, down=1, yards_to_go=2.0,
                         offense_field_position=98.0),
                    "KICK FOR 1, OR PLAY A CARD TO GO FOR 2"),
}


@pytest.mark.slow
@pytest.mark.parametrize("name", ["Molly", "The Northern State University Fighting Owls"])
@pytest.mark.parametrize("tip_id", list(STRIP_CASES))
def test_nothing_beside_a_strip_tip_is_covered_or_cut(tmp_path: Path, tip_id: str, name: str) -> None:
    desktop = _new_desktop(tmp_path, team_name=name)
    _start_match(desktop)
    changes, prompt = STRIP_CASES[tip_id]
    screen, tips = desktop.run_screen, desktop.run_screen.tips
    _drive_to(desktop, FootballHumanDecision.DEFENSIVE_SCHEME if changes is None
              else FootballHumanDecision.OFFENSIVE_PLAY)
    controller = desktop.football_controller
    if changes:
        controller._simulator.state = replace(controller._simulator.state, **changes)
    base = controller.state
    states = [base]
    if tip_id == TIP_TWO_POINT:
        no_plays = replace(base.match, team_a_offense_deck=replace(
            base.match.team_a_offense_deck, owned=(), draw_pile=(), hand=(), discard_pile=()))
        states += [replace(base, challenge_available=True), replace(base, match=no_plays),
                   replace(base, match=no_plays, challenge_available=True)]
    for state in states:
        screen.state = state
        tips.seen.clear()
        tips.dismiss()
        opened = _draw(desktop)
        assert tips.current == tip_id
        tip = tips.rect
        assert STRIP_RECT.contains(tip)
        inside = [record for record in opened if record[2].colliderect(tip) and tip.contains(record[1])]
        assert TIP_TEXT[tip_id] in " ".join(_texts(inside))  # the tip itself is whole
        beside = [(text, rect) for text, rect, _box in opened
                  if rect.colliderect(STRIP_RECT) and not tip.contains(rect)]
        for text, rect in beside:
            assert not rect.colliderect(tip), text
            assert STRIP_RECT.contains(rect) and "..." not in text
        words = {text for text, _rect in beside}
        labels = [b for b in screen.buttons if b.rect.colliderect(STRIP_RECT)]
        for button in labels:
            assert not button.rect.colliderect(tip) and any(button.label.startswith(w) for w in words)
        assert prompt in words or SHORT_PROMPTS[prompt] in words or state is not base
        # Closed, the whole prompt is back and the buttons never moved.
        tips.dismiss()
        closed = _texts(_draw(desktop))
        assert state is not base or prompt in closed
        assert [b.rect for b in screen.buttons if b.rect.colliderect(STRIP_RECT)] == [b.rect for b in labels]


def test_a_crowded_strip_beside_a_tip_shows_the_short_prompt_or_none() -> None:
    prompt = "KICK FOR 1, OR PLAY A CARD TO GO FOR 2"
    for width, shown in ((1256, prompt), (640, SHORT_PROMPTS[prompt]), (520, None)):
        strip = pygame.Rect(0, 0, width, STRIP_RECT.height)
        tip = pygame.Rect(8, 4, 0, STRIP_RECT.height - 8)
        with text_audit() as records:
            draw_outcome_strip(pygame.Surface(strip.size), strip, None, prompt=prompt, actions=[],
                               playback_label=None, elapsed_ms=0, tip=tip)
        assert _texts(records) == ([shown] if shown else [])
        assert all(rect.left >= tip.right and strip.contains(rect) for _text, rect, _box in records)


def test_tips_never_show_during_a_real_replay(tmp_path: Path) -> None:
    from src.ui.football_run_match import MATCH_TIPS
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    controller = desktop.football_controller
    screen = desktop.run_screen.match_screen
    tips = desktop.run_screen.tips
    checked = False
    for _ in range(200):
        tips.seen.clear()
        tips.dismiss()
        desktop.router.draw(_surface())  # no skip: any replay is still running
        if screen.input_blocked() and controller.state.human_decision in MATCH_TIPS:
            texts = _texts(_draw(desktop))
            assert tips.current is None and GOT_IT not in texts
            _skip_match_playback(desktop)
            assert tips.current == MATCH_TIPS[controller.state.human_decision]
            checked = True
            break
        tips.seen.update(TIP_IDS)
        _drive_to(desktop, controller.state.human_decision)
        _play_human_decision(desktop)
    assert checked


def test_reset_tips_from_settings(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    desktop.router.draw(_surface())
    assert desktop.profile.seen_tips == (TIP_SHOP,)
    desktop.navigate("settings")
    _activate(desktop, RESET_TIPS)
    assert desktop.profile.seen_tips == ()
    assert desktop.run_screen.tips.seen == set()
    assert json.loads((tmp_path / "team.json").read_text())["seen_tips"] == []


def test_old_profile_without_seen_tips_loads_and_saves_other_fields(tmp_path: Path) -> None:
    path = tmp_path / "profile.json"
    data = {
        "profile_id": "0f0e8a40-5c1c-4a0b-9f3c-2b2f1b7d8c11",
        "team_name": "Old Owls",
        "primary_color_id": "navy",
        "secondary_color_id": "gold",
    }
    path.write_text(json.dumps(data))
    profile = load_profile(path)
    assert profile is not None and profile.seen_tips == ()
    save_profile(replace(profile, seen_tips=(TIP_SHOP,)), path)
    saved = json.loads(path.read_text())
    assert {key: saved[key] for key in data} == data
    assert saved["seen_tips"] == [TIP_SHOP]
    assert load_profile(path).seen_tips == (TIP_SHOP,)
    # A malformed list is treated as nothing seen rather than an unloadable profile.
    path.write_text(json.dumps({**data, "seen_tips": "shop"}))
    assert load_profile(path).seen_tips == ()
    with pytest.raises(ValueError):
        TeamProfile(data["profile_id"], "Owls", "navy", "gold", seen_tips=["shop"])  # type: ignore[arg-type]


# -- How to Play --------------------------------------------------------------------

@pytest.mark.parametrize("primary", ["navy", "yellow"])
def test_how_to_play_headings_sit_at_the_top_of_their_boxes(tmp_path: Path, primary: str) -> None:
    """Each heading, its ink shadow included, lies in its box above the body, in a font
    bigger than the body text, and no box takes the team's color."""
    from src.ui.football_ui_kit import plain_font
    from src.ui.pixel_font import PixelFont
    from src.ui.style import PANEL

    desktop = _new_desktop(tmp_path, primary=primary)
    desktop.navigate("how_to_play")
    canvas = _surface()
    with text_audit() as records:
        desktop.router.draw(canvas)
    body = [(rect, panel) for text, rect, panel in records
            if any(text in " ".join(p) for _h, p in SECTIONS) and text.strip()]
    headings = {heading.upper() for heading, _paragraphs in SECTIONS}
    found = 0
    for text, rect, panel in records:
        if text not in headings:
            continue
        found += 1
        assert panel.contains(rect), (text, rect, panel)
        assert canvas.get_at((panel.left + 8, rect.centery))[:3] == PANEL[:3]
        own = [other for other, box in body if panel.contains(box)]
        assert own and min(other.top for other in own) >= rect.bottom, text
        assert rect.height > max(other.height for other in own), text
    assert found == len(SECTIONS)
    from src.ui import how_to_play

    assert all(isinstance(plain_font(size)._font, PixelFont) for size in how_to_play.HEADING_SIZES)


def test_how_to_play_opens_from_the_menu_fits_and_closes(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _activate(desktop, "HOW TO PLAY")
    assert desktop.router.current_id == "how_to_play"
    records = _draw(desktop)
    _assert_text_fits(records)
    texts = _texts(records)
    for heading, _paragraphs in SECTIONS:
        assert heading.upper() in texts
    canvas = pygame.Rect((0, 0), LOGICAL_SIZE)
    assert all(canvas.contains(rect) for _text, rect, _ in records)
    joined = " ".join(texts)
    for phrase in ("stop", "slowed", "big play", "Stamina", "AP"):
        assert phrase.lower() in joined.lower()
    for gone in ("partner", "setup", "sets up", "toss run", "play-action", "screen pass"):
        assert gone not in joined.lower()
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    assert desktop.router.current_id == "main_menu"
    _activate(desktop, "HOW TO PLAY")
    _activate(desktop, "BACK")
    assert desktop.router.current_id == "main_menu"
