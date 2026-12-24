"""The rival's defense call is secret, previews and AI offense are blind, and the
perk tray shows every perk with a hover tooltip and a click/Enter rules popup."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.engine.football import FootballDeckState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballPosition as P,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_perk_context import scheme_keyed_defense
from src.engine.football_player_catalog import DEFENSE_PERKS, OFFENSE_PERKS, PLAYER_PERKS
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
    defense_call_weights,
)
from src.ui.football_match_hand import SECRET_DEFENSE_LINE
from src.ui.football_match_events import (
    PICKPOCKET_NOTE, outcome, perk_log_text, shown_activations, shown_perk_effects, whole_yards,
)
from src.ui.football_match_perks import tray_perks
from src.ui.football_match_layout import HAND_RECT, PERK_TRAY_RECT, SCOREBOARD_RECT, STRIP_RECT
from src.ui.football_match_scoreboard import CENTER_WIDTH
from src.ui.football_player_perks import LEAD_RULE, perk_sentence
from src.ui.football_tips import TIP_IDS
from src.ui.football_ui_kit import text_audit
from src.ui.layout import LOGICAL_SIZE

from perk_helpers import A, B, K, act, deck, ensure_in_hand, fired, roster, simulator, snap
from test_football_desktop import _skip_match_playback
from test_football_perk_ui import _scenario, _select, _show, _texts

DEEP_CALL = DEFENSIVE_SCHEME_CATALOG["stop_deep_pass_cb"].name.upper()
RUN_ONLY_SCHEMES = ("stop_inside_run_dl", "stop_inside_run_dl_strong_early", "stop_inside_run_dl_third_down", "stop_inside_run_dl_punishes_repeats")


def _surface() -> pygame.Surface:
    return pygame.Surface(LOGICAL_SIZE)


def _draw(desktop) -> list:
    with text_audit() as records:
        desktop.router.draw(_surface())
    return records


def _assert_no_reveal(texts: list[str], call: str = DEEP_CALL, family: str = "DEEP PASS") -> None:
    joined = "\n".join(texts)
    assert call not in joined.upper()
    assert f"STOPS {family}" not in joined.upper()
    assert "STOPPED" not in joined and "SLOWED" not in joined
    assert "Stopped by" not in joined and "Open" not in texts


def _ai_defends_deep(tmp_path: Path, a_kinds=(), b_kinds=((P.CORNERBACKS, K.NO_FLY, K.BALL_HAWK), (P.D_LINE, K.BRICK_WALL))):
    """The human (Team A) has the ball; the rival's secret call is Deep. The human's
    defense deck holds only run-front calls, so no Deep call name is on screen.
    The human's roster carries exactly ``a_kinds`` (nobody else has a perk)."""
    desktop, controller, sim = _scenario(
        tmp_path, (), b_kinds,
        team_a=roster("Test Owls", *a_kinds),
        team_a_defense_deck=FootballDeckState(deck("ad", RUN_ONLY_SCHEMES, 0).owned),
    )
    desktop.run_screen.tips.seen.update(TIP_IDS)  # one-time tips would cover the strip
    desktop.run_screen.tips.dismiss()
    _select(sim, "stop_deep_pass_cb")
    for card in ("deep_pass_qb", "short_pass_wr", "inside_run_rb"):
        ensure_in_hand(sim, A, card)
    return desktop, controller, sim


# -- what the human never sees ------------------------------------------------------------

def test_rival_call_never_shows_on_strip_field_hand_tooltip_or_log(tmp_path: Path) -> None:
    desktop, controller, sim = _ai_defends_deep(tmp_path)
    texts = _texts(_show(desktop))
    assert any(text.endswith("SET THEIR DEFENSE") for text in texts)
    assert not any(text.endswith("DEFENSE: " + DEEP_CALL) for text in texts)
    _assert_no_reveal(texts)
    # A stopped Deep catch that the rival's No-Fly shortens: neither shows.
    snap(sim, "deep_pass_qb", yards=14.0)
    assert fired(sim.state, K.NO_FLY, B)
    texts = _texts(_show(desktop))
    _assert_no_reveal(texts)
    assert not any("NO-FLY" in text.upper() for text in texts)
    # The hover tooltip on an offense card.
    screen = desktop.run_screen.match_screen
    now = [50_000]
    screen.clock = lambda: now[0]
    card = next(b for b in desktop.run_screen.buttons if b.variant == "hand-card")
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=card.rect.center))
    _draw(desktop)
    now[0] += 600
    records = _draw(desktop)
    texts = _texts(records)
    assert screen.card_tip_rect is not None
    _assert_no_reveal(texts)
    # The tooltip beside the card: its name and what it does, then the secret line last.
    tip = [text for text, rect, _container in records if screen.card_tip_rect.contains(rect)]
    assert tip and tip[-1] == SECRET_DEFENSE_LINE  # drawn last, over the cards beneath
    _assert_no_reveal(tip)
    # The Play Log renders each event's outcome, coach effects, and perk line.
    screen.open_play_log()
    _draw(desktop)
    events = controller.state.match.match_events
    log = []
    for index, event in enumerate(events):
        previous = events[index - 1] if index else None
        result = outcome(event, previous, "Test Owls", "Embers")
        log += [result.headline, result.detail, perk_log_text(event),
                *shown_perk_effects(event, previous)]
    assert any(text.endswith("SET THEIR DEFENSE") for text in log)
    assert not any("no-fly" in text.lower() for text in log)
    _assert_no_reveal(log)


def test_replay_text_never_names_the_rival_call(tmp_path: Path) -> None:
    desktop, controller, sim = _ai_defends_deep(tmp_path)
    screen = desktop.run_screen.match_screen
    now = [10_000]
    screen.clock = lambda: now[0]
    _show(desktop)
    snap(sim, "deep_pass_qb", yards=14.0)
    snap(sim, "short_pass_wr")
    desktop.run_screen.state = controller.state
    seen = []
    for _ in range(6):
        seen += _texts(_draw(desktop))
        now[0] += 1_000
    assert any(text.startswith("REPLAYING") for text in seen)
    _assert_no_reveal(seen)


@pytest.mark.parametrize("perk", DEFENSE_PERKS, ids=lambda perk: perk.kind.value)
def test_every_rival_defense_perk_is_hidden_and_my_own_shows(perk) -> None:
    event = simulator().state.match_events[-1]
    rival = replace(event, perk_activations=(act(perk.kind, B),))
    own = replace(event, perk_activations=(act(perk.kind, A),))
    assert scheme_keyed_defense(act(perk.kind, B)) is B
    assert shown_activations(rival) == () and perk_log_text(rival) == ""
    assert perk.name in perk_log_text(own)  # the human's own defense shows


def test_a_rivals_offense_perks_show() -> None:
    event = simulator().state.match_events[-1]
    for perk in OFFENSE_PERKS:
        assert scheme_keyed_defense(act(perk.kind, B)) is None
        assert perk.name in perk_log_text(replace(event, perk_activations=(act(perk.kind, B),)))


def _third_down_short(tmp_path: Path, b_kinds, scheme: str = "stop_deep_pass_cb"):
    desktop, controller, sim = _ai_defends_deep(tmp_path, (), b_kinds)
    if scheme != "stop_deep_pass_cb":
        sim.state = replace(sim.state, current_drive_defensive_scheme=DefensiveSchemeAction(scheme))
    sim.state = replace(sim.state, down=3, yards_to_go=9.0)
    _show(desktop)
    hand = len(sim.state.team_a_offense_deck.hand)
    snap(sim, "inside_run_rb", yards=2.0)
    return desktop, controller, sim, hand


def test_a_rival_pickpocket_says_only_that_you_discard_a_card(tmp_path: Path) -> None:
    """The first deliberate exception: your hand really loses a card. The words are the same
    whoever leads the call, and name no perk or player."""
    told = set()
    for scheme, position in (("stop_deep_pass_cb", P.CORNERBACKS), ("stop_inside_run_lb", P.LINEBACKERS)):
        desktop, controller, sim, _hand = _third_down_short(
            tmp_path / scheme, ((position, K.PICKPOCKET),), scheme)
        assert fired(sim.state, K.PICKPOCKET, B)
        events = controller.state.match.match_events
        result = outcome(events[-1], events[-2], "Test Owls", "Embers")
        assert PICKPOCKET_NOTE == "YOU DISCARD A CARD" and PICKPOCKET_NOTE in result.notes
        texts = _texts(_show(desktop))
        assert any(PICKPOCKET_NOTE in text for text in texts)
        assert not any("PICKPOCKET" in text.upper() for text in (*texts, perk_log_text(events[-1])))
        told.add((result, perk_log_text(events[-1])))
    assert len(told) == 1
    _desktop, controller, _sim, _hand = _third_down_short(tmp_path / "none", ())
    events = controller.state.match.match_events
    assert PICKPOCKET_NOTE not in outcome(events[-1], events[-2], "Test Owls", "Embers").notes


def test_a_rival_bruiser_shows_only_as_lost_energy(tmp_path: Path) -> None:
    """The second deliberate exception: the energy bars themselves."""
    from src.engine.football_fatigue import team_energy

    desktop, controller, sim, _hand = _third_down_short(tmp_path, ((P.CORNERBACKS, K.BRUISER),))
    _desktop, plain, _sim, _ = _third_down_short(tmp_path / "plain", ())
    bars = [team_energy(c.state.match, A)[P.RB] for c in (controller, plain)]
    assert bars[0] == bars[1] - PLAYER_PERKS[K.BRUISER].value("bars")
    events = controller.state.match.match_events
    words = [*_texts(_show(desktop)), perk_log_text(events[-1])]
    assert not any("BRUISER" in text.upper() for text in words)


def test_coach_effects_that_reveal_a_stop_are_hidden_from_the_offense() -> None:
    sim = simulator(scheme="stop_deep_pass_s")
    before = sim.state.match_events[-1]
    snap(sim, "deep_pass_qb")
    effects = (
        "Coverage: +5 percentage points to incompletion chance",
        "Pressure / Blitz: +5 percentage points to interception chance",
        "Run Stop: -2 yards on RB Run vs. RB Run scheme",
        "Pro Style: +2 yards on a first-down pass",
    )
    event = sim.state.match_events[-1]
    play = replace(event, perk_effects=effects,
                   play_result=replace(event.play_result, perk_effects=effects))
    assert shown_perk_effects(play, before) == ("Pro Style: +2 yards on a first-down pass",)
    defending = simulator(scheme="stop_deep_pass_s", offense=B)
    before = defending.state.match_events[-1]
    snap(defending, "deep_pass_qb")
    event = defending.state.match_events[-1]
    rival_play = replace(event, perk_effects=effects,
                         play_result=replace(event.play_result, perk_effects=effects))
    assert len(shown_perk_effects(rival_play, before)) == 4  # the human's own call


# -- what the human still sees --------------------------------------------------------------

def test_human_defense_still_shows_its_own_call_and_stops(tmp_path: Path) -> None:
    desktop, controller, sim = _scenario(tmp_path, (), (), possession=B)
    _select(sim, "stop_outside_run_s")
    texts = _texts(_show(desktop))
    name = DEFENSIVE_SCHEME_CATALOG["stop_outside_run_s"].name.upper()
    assert f"YOUR DEFENSE: {name}" in texts
    assert f"DEFENSE SET · {name}" in texts
    assert any(text.endswith("· STOPS OUTSIDE RUN") for text in texts)


# -- the blind estimate -----------------------------------------------------------------------

def test_blind_estimate_is_the_deck_weighted_average_and_ignores_the_real_call() -> None:
    owned = ("stop_deep_pass_s",) * 3 + ("stop_inside_run_dl", "stop_outside_run_s", "stop_inside_run_dl")
    sim = simulator((K.BULLDOZER, K.HOME_RUN), (K.BRICK_WALL, K.NO_FLY, K.CLOSER, K.BALL_HAWK), scheme="stop_deep_pass_s",
                    b_decks={"offense": deck("bo", ("inside_run_rb",) * 6, 3),
                             "defense": deck("bd", owned, 2)})
    state = sim.state
    plain = replace(state, team_b=roster("Away"))  # it never counts the rival's defense perks
    weights = dict(defense_call_weights(state, B))
    assert weights == pytest.approx({
        DefensiveSchemeAction.STOP_INSIDE_RUN_DL: 2 / 6,
        DefensiveSchemeAction.STOP_OUTSIDE_RUN_S: 1 / 6,
        DefensiveSchemeAction.STOP_DEEP_PASS_S: 3 / 6,
    })
    for play_id in ("short_pass_wr", "inside_run_rb", "deep_pass_qb", "short_pass_wr"):
        play = OFFENSIVE_PLAY_CATALOG[play_id].action
        blind = calculate_blind_play_estimate(state, play)
        expected = sum(
            weight * calculate_match_play_estimate(plain, play, scheme=scheme).expected_yards
            for scheme, weight in weights.items()
        )
        assert blind.expected_yards == pytest.approx(expected)
        for hidden in DefensiveSchemeAction:
            other = calculate_blind_play_estimate(replace(state, current_drive_defensive_scheme=hidden), play)
            assert other.expected_yards == pytest.approx(blind.expected_yards)
            assert other.first_down_probability(10.0) == pytest.approx(blind.first_down_probability(10.0))
        # Only perks that fire whatever the call is are previewed.
        assert all(scheme_keyed_defense(activation) is None for activation in blind.player_perks)


def test_card_numbers_use_the_blind_estimate(tmp_path: Path) -> None:
    desktop, controller, sim = _ai_defends_deep(tmp_path)
    texts = _texts(_show(desktop))
    assert not any("YDS" in text for text in texts)  # yards are only in the hover box
    hand = desktop.run_screen.match_screen.hand
    match_state = controller.state.match
    for card_id in ("deep_pass_qb", "short_pass_wr", "inside_run_rb"):
        blind = calculate_blind_play_estimate(match_state, OFFENSIVE_PLAY_CATALOG[card_id].action)
        hovered = next(card for card in hand.hover_cards if card.card.card_id == card_id)
        lines = [line for line, _tone in hand.hover_boxes(match_state, hovered)[0].lines]
        assert f"~{whole_yards(blind.expected_yards)} yds expected" in lines
        assert lines[-1] == SECRET_DEFENSE_LINE
    real = calculate_match_play_estimate(match_state, OFFENSIVE_PLAY_CATALOG["deep_pass_qb"].action)
    blind = calculate_blind_play_estimate(match_state, OFFENSIVE_PLAY_CATALOG["deep_pass_qb"].action)
    assert f"{real.expected_yards:.1f}" != f"{blind.expected_yards:.1f}"


# -- the AI's offense is blind ----------------------------------------------------------------

@pytest.mark.parametrize("difficulty", [
    FootballAIDifficulty.STANDARD, pytest.param(FootballAIDifficulty.HARD, marks=pytest.mark.slow),
])
@pytest.mark.parametrize("defense", [
    (K.BRICK_WALL, K.NO_FLY, K.PICKPOCKET, K.BALL_HAWK), (K.LAST_STAND, K.BRUISER, K.CLOSER, K.BOUNTY_HUNTER),
])
def test_ai_offense_choices_do_not_depend_on_the_human_call(difficulty, defense) -> None:
    kinds = (K.BULLDOZER, K.CLUTCH, K.HOME_RUN, K.SPARK_PLUG)
    for down, distance, position in ((1, 10.0, 40.0), (3, 2.0, 70.0), (3, 9.0, 30.0), (4, 1.0, 92.0)):
        sim = simulator(defense, kinds, scheme="stop_inside_run_dl", offense=B)
        sim.state = replace(sim.state, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
                            down=down, yards_to_go=distance, offense_field_position=position)
        choices = set()
        conversions = set()
        for hidden in DefensiveSchemeAction:
            state = replace(sim.state, current_drive_defensive_scheme=hidden)
            choices.add(FootballAI(B, difficulty, 5).choose_action(state))
            conversion = replace(state, awaited_action=FootballAwaitedAction.CONVERSION,
                                 conversion_team=B, offense_field_position=98.0, down=1,
                                 yards_to_go=2.0)
            conversions.add(FootballAI(B, difficulty, 5).choose_conversion_card(conversion))
        assert len(choices) == 1
        assert len(conversions) == 1


# -- the perk tray ----------------------------------------------------------------------------

EIGHT = ((P.QB, K.CLUTCH, K.BROKEN_RECORD), K.MONEYBAGS, K.HOME_RUN, K.IRON_MAN,
         K.BRICK_WALL, K.BOUNTY_HUNTER, K.NO_FLY, K.LAST_STAND)


def _tray_desktop(tmp_path: Path):
    desktop, controller, sim = _ai_defends_deep(tmp_path, EIGHT, ())
    _show(desktop)
    return desktop, controller, sim


def _chips(desktop):
    return [b for b in desktop.run_screen.buttons if b.variant == "perk-chip"]


@pytest.mark.slow
def test_tray_shows_every_player_with_a_perk_and_fits(tmp_path: Path) -> None:
    desktop, controller, sim = _tray_desktop(tmp_path)
    records = _draw(desktop)
    texts = _texts(records)
    chips = _chips(desktop)
    assert len(chips) == 8 and "PERKS" in texts
    assert [b.label for b in chips] == [
        f"PERKS {item.title}" for item in tray_perks(controller.state.match)
    ]
    for label in ("QB", "RB", "WR", "OL", "DL", "LB", "CB", "S"):
        assert label in texts
    assert not any(text.startswith("+") and text[1:].isdigit() for text in texts)  # no "+N"
    rects = [b.rect for b in chips]
    assert all(rect.height >= 22 for rect in rects)
    assert all(PERK_TRAY_RECT.contains(rect) and SCOREBOARD_RECT.contains(rect) for rect in rects)
    assert not any(a.colliderect(b) for i, a in enumerate(rects) for b in rects[i + 1:])
    clock_panel = pygame.Rect(0, 0, CENTER_WIDTH, SCOREBOARD_RECT.height - 4)
    clock_panel.midtop = (SCOREBOARD_RECT.centerx, SCOREBOARD_RECT.top + 2)
    team = controller.state.match.team_a.team_name.upper()
    name_rect = next(rect for text, rect, _ in records if text == team)
    score_rect = next(rect for text, rect, _ in records
                      if text == "0" and rect.left < PERK_TRAY_RECT.left and rect.height >= 36)
    for rect in rects:
        assert not rect.colliderect(clock_panel)
        assert not rect.colliderect(name_rect) and not rect.colliderect(score_rect)
        assert rect.left > score_rect.right + 40  # clear of the football icon too
    # Players without a perk have no chip.
    desktop2, _, _ = _ai_defends_deep(tmp_path / "two", (K.CLUTCH, K.CLOSER), ())
    _show(desktop2)
    assert len(_chips(desktop2)) == 2


def test_tray_hover_tooltip_appears_after_the_delay(tmp_path: Path) -> None:
    desktop, controller, sim = _tray_desktop(tmp_path)
    screen = desktop.run_screen.match_screen
    now = [20_000]
    screen.clock = lambda: now[0]
    _draw(desktop)
    chip = _chips(desktop)[0]
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=chip.rect.center))
    _draw(desktop)
    assert screen.perk_tip_rect is None
    now[0] += 600
    records = _draw(desktop)
    texts = _texts(records)
    rect = screen.perk_tip_rect
    perks = tray_perks(controller.state.match)[0].perks
    assert rect is not None and len(perks) == 2
    assert all(perk.name.upper() in texts and perk_sentence(perk) in texts for perk in perks)
    assert rect.top >= SCOREBOARD_RECT.bottom and not rect.colliderect(HAND_RECT)
    assert not rect.colliderect(STRIP_RECT)
    # Esc hides it without pausing.
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    _draw(desktop)
    assert screen.perk_tip_rect is None and not screen.popup.open


def _rules_lines_shown(texts, perk) -> bool:
    words = " ".join(texts)
    return perk_sentence(perk) in words and LEAD_RULE in words


def test_tray_click_and_enter_open_the_rules_popup_and_esc_closes(tmp_path: Path) -> None:
    desktop, controller, sim = _tray_desktop(tmp_path)
    screen = desktop.run_screen.match_screen
    events_before = len(controller.state.match.match_events)
    decision = controller.state.human_decision
    chip = _chips(desktop)[6]  # CB: No-Fly
    perk = tray_perks(controller.state.match)[6].perks[0]
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=chip.rect.center, button=1))
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=chip.rect.center, button=1))
    records = _draw(desktop)
    texts = _texts(records)
    assert screen.perk_popup_rect is not None
    assert _rules_lines_shown(texts, perk)
    assert not screen.perk_popup_rect.colliderect(HAND_RECT)
    assert not screen.perk_popup_rect.colliderect(STRIP_RECT)
    # A click on a hand card only closes the popup: no play is made.
    card = next(b for b in desktop.run_screen.buttons if b.variant == "hand-card")
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=card.rect.center, button=1))
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=card.rect.center, button=1))
    _draw(desktop)
    assert screen.perk_popup_key is None
    assert len(controller.state.match.match_events) == events_before
    # Keyboard: Tab to the first chip (after the hand), Enter opens, Esc closes.
    buttons = desktop.run_screen.buttons
    first_chip = next(i for i, b in enumerate(buttons) if b.variant == "perk-chip")
    assert all(b.variant != "hand-card" for b in buttons[first_chip:])
    desktop.run_screen._focus(first_chip)
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    texts = _texts(_draw(desktop))
    first = tray_perks(controller.state.match)[0].perks[0]
    assert screen.perk_popup_rect is not None and _rules_lines_shown(texts, first)
    # Number keys and Enter never play a card while the popup is open.
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1))
    assert len(controller.state.match.match_events) == events_before
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    _draw(desktop)
    assert screen.perk_popup_key is None and not screen.popup.open
    assert not desktop.run_screen.pause.is_open
    assert controller.state.human_decision is decision
    assert len(controller.state.match.match_events) == events_before


def test_tray_works_during_replays_without_advancing_them(tmp_path: Path) -> None:
    desktop, controller, sim = _tray_desktop(tmp_path)
    screen = desktop.run_screen.match_screen
    now = [30_000]
    screen.clock = lambda: now[0]
    _draw(desktop)
    snap(sim, "short_pass_wr")
    snap(sim, "short_pass_wr")
    desktop.run_screen.state = controller.state
    _draw(desktop)
    assert screen.playback.blocking()
    shown = screen.playback.shown
    chip = _chips(desktop)[1]
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=chip.rect.center, button=1))
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=chip.rect.center, button=1))
    _draw(desktop)
    assert screen.perk_popup_rect is not None
    assert screen.playback.blocking() and screen.playback.shown == shown
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_s))
    assert screen.playback.blocking()  # keys go to the open popup, not the replay
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    _draw(desktop)
    assert screen.perk_popup_key is None
    _skip_match_playback(desktop)


def test_a_rivals_perks_and_energy_never_move_the_blind_estimate(monkeypatch) -> None:
    import src.engine.football_fatigue as fatigue

    both = tuple((position, *kinds) for position, kinds in zip(
        (P.D_LINE, P.LINEBACKERS, P.CORNERBACKS, P.SAFETIES),
        ((K.BRICK_WALL, K.LAST_STAND), (K.NO_FLY, K.CLOSER), (K.BALL_HAWK, K.BRUISER), (K.STUBBORN, K.SHAPESHIFTER))))
    states = [simulator((), kinds, team_b_score=7).state for kinds in ((), both)]
    tired = {(side, position): 4.0 for side in (A, B) for position in P}
    for play_id in ("short_pass_wr", "inside_run_rb", "deep_pass_qb"):
        play = OFFENSIVE_PLAY_CATALOG[play_id].action
        seen = {calculate_blind_play_estimate(state, play).expected_yards for state in states}
        assert len(seen) == 1
        assert not calculate_blind_play_estimate(states[1], play).player_perks
        with monkeypatch.context() as patch:
            patch.setattr(fatigue, "match_energy", lambda _state: {**tired, (B, P.D_LINE): 1.0})
            assert calculate_blind_play_estimate(states[1], play).expected_yards == pytest.approx(*seen)
