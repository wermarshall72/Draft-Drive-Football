"""Plan step 14: the two-minute warning, its popup, and short-clock reasons.

In each regulation half the first clock-using action that starts above 2:00
and would end at or below it stops the clock at exactly 2:00 (``run_clock``);
everything else about the action is unchanged. The popup is derived from the
events (``is_two_minute_warning``), shows on offense, on defense, and mid-replay,
and a run saved while it is open shows it again. The outcome strip and Play Log
add a short reason when a snap took less time than its card (plan step 14,
part C).
"""

from __future__ import annotations

import random
from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAutomaticAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballPlayerPerkKind,
    OffensivePlayAction,
)
from src.engine.football_run_state import FootballHumanDecision
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG
from src.engine.football_clock import is_two_minute_warning, run_clock
from src.engine.football_rules import TWO_MINUTE_WARNING_SECONDS
from src.engine.football_simulator import FootballMatchSimulator
from src.ui.football_match_events import (
    clock_note,
    CLOCK_RAN_OUT_NOTE,
    CLOCK_STOPPED_NOTE,
    outcome,
)
from src.ui.football_match_replay import pending_warning, warning_subline
from src.ui.football_match_outcome import StripAction, draw_outcome_strip
from src.ui.football_ui_kit import text_audit
from src.ui.football_match_playback import LINE_DRAW_MS, MatchPlayback
from src.ui.football_match_layout import STRIP_RECT
from src.ui.football_two_minute import WARNING_TITLE

from perk_helpers import A, B, K, ScriptedRNG, match, simulator, snap
from test_bonus_card_half_limit import _bonus, _force_into_hand

WARNING = TWO_MINUTE_WARNING_SECONDS
RUN = OffensivePlayAction.INSIDE_RUN_RB
PASS = OffensivePlayAction.SHORT_PASS_WR


# -- the clock rule ---------------------------------------------------------------------


@pytest.mark.parametrize("period", [1, 2])
def test_run_clock_stops_at_two_minutes_once_per_regulation_half(period) -> None:
    state = match(period=period, game_clock_seconds=130)
    assert run_clock(state, 21) == WARNING
    assert run_clock(state, 10) == WARNING  # ending exactly at 2:00 stops there too
    assert run_clock(state, 200) == WARNING  # it would have run the half out
    assert run_clock(state, 5) == 125
    assert run_clock(state, 0) == 130  # untimed actions
    at_warning = replace(state, game_clock_seconds=WARNING)
    assert run_clock(at_warning, 21) == WARNING - 21  # once per half
    assert run_clock(replace(state, game_clock_seconds=15), 21) == 0


def test_no_warning_or_clock_in_overtime() -> None:
    state = match(period=3, game_clock_seconds=130)
    assert run_clock(state, 21) == 130  # overtime has no clock
    assert run_clock(state, 200) == 130


def _pair(build, act, predicate, seeds=range(40)):
    """The first seed whose action (at 2:05) satisfies ``predicate``: the crossing
    simulator and the same action from 5:00 (a reference with time to spare)."""
    for seed in seeds:
        sims = []
        for clock in (WARNING + 5, 300):
            sim = build(clock)
            sim.rng = random.Random(seed)
            act(sim)
            sims.append(sim)
        if predicate(sims[1].state):
            return sims
    raise AssertionError("No seed produced the outcome.")


def _same_except_clock(crossing, reference, count: int) -> None:
    """The last ``count`` events differ only in their clock fields."""
    for event, other in zip(crossing.state.match_events[-count:],
                            reference.state.match_events[-count:]):
        fields = dict(game_clock_seconds=0, clock_seconds_used=0)
        if event.play_result is not None:
            fields["play_result"] = replace(event.play_result, clock_seconds_used=0)
        other_fields = dict(fields)
        if other.play_result is not None:
            other_fields["play_result"] = replace(other.play_result, clock_seconds_used=0)
        assert replace(event, **fields) == replace(other, **other_fields)
    for name in ("team_a_score", "team_b_score", "possession", "down", "yards_to_go",
                 "offense_field_position", "awaited_action", "team_a_offense_deck",
                 "team_b_defense_deck"):
        assert getattr(crossing.state, name) == getattr(reference.state, name), name


def _snap_sim(period, position=40.0, down=1):
    def build(clock):
        sim = FootballMatchSimulator(match(
            period=period, game_clock_seconds=clock, offense_field_position=position,
        ))
        sim.select_defensive_scheme(DefensiveSchemeAction.STOP_DEEP_PASS_S)
        sim.state = replace(sim.state, down=down)
        return sim
    return build


def _play(action):
    def act(sim):
        from perk_helpers import ensure_in_hand

        ensure_in_hand(sim, A, action.value)
        sim.resolve_offensive_play(action)
    return act


def _last(state):
    return state.match_events[-1]


@pytest.mark.parametrize("period", [1, 2])
@pytest.mark.parametrize(("name", "build", "act", "predicate", "events"), [
    ("run", lambda p: _snap_sim(p), _play(RUN),
     lambda s: _last(s).play_result.yards_gained > 0 and not _last(s).play_result.turnover, 1),
    ("incomplete", lambda p: _snap_sim(p), _play(PASS),
     lambda s: _last(s).play_result.incomplete, 1),
    ("turnover", lambda p: _snap_sim(p), _play(PASS),
     lambda s: _last(s).play_result.turnover and not _last(s).points_scored, 1),
    ("touchdown", lambda p: _snap_sim(p, position=97.0), _play(RUN),
     lambda s: _last(s).points_scored == 6, 1),
    ("early punt", lambda p: _snap_sim(p, down=2),
     lambda sim: sim.resolve_early_kick(FootballFourthDownAction.PUNT),
     lambda s: not _last(s).blocked, 1),
    ("early field goal miss", lambda p: _snap_sim(p, position=50.0, down=3),
     lambda sim: sim.resolve_early_kick(FootballFourthDownAction.FIELD_GOAL),
     lambda s: not _last(s).points_scored and not _last(s).blocked, 1),
    ("bonus card", lambda p: _snap_sim(p), None, lambda s: True, 1),
])
def test_every_clock_using_action_stops_at_two_minutes_with_no_other_change(
    period, name, build, act, predicate, events,
) -> None:
    if act is None:
        def act(sim):
            card = _bonus("human", FootballBonusCardAction.OPPONENT_DISCARD)
            _force_into_hand(sim, card)
            sim.resolve_bonus_card(card.copy_id)
    crossing, reference = _pair(build(period), act, predicate)
    event = _last(crossing.state)
    assert event.game_clock_seconds == WARNING and event.clock_seconds_used == 5
    assert is_two_minute_warning(event)
    assert not is_two_minute_warning(_last(reference.state))
    _same_except_clock(crossing, reference, events)


@pytest.mark.parametrize("period", [1, 2])
def test_fourth_down_kicks_and_the_kickoff_after_a_field_goal_stop_at_two_minutes(period) -> None:
    def fourth(position):
        def build(clock):
            sim = _snap_sim(period, position=position)(clock)
            sim.state = replace(sim.state, down=4,
                                awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
            return sim
        return build

    crossing, reference = _pair(
        fourth(40.0), lambda sim: sim.resolve_fourth_down(FootballFourthDownAction.PUNT),
        lambda s: not _last(s).blocked,
    )
    assert _last(crossing.state).game_clock_seconds == WARNING
    _same_except_clock(crossing, reference, 1)

    # A made field goal from 2:10 takes 5 s; its kickoff (10 s) crosses 2:00.
    def build_fg(clock):
        return fourth(80.0)(clock + 5)

    crossing, reference = _pair(
        build_fg, lambda sim: sim.resolve_fourth_down(FootballFourthDownAction.FIELD_GOAL),
        lambda s: s.match_events[-2].points_scored == 3,
    )
    kick, kickoff = crossing.state.match_events[-2:]
    assert kick.game_clock_seconds == WARNING + 5 and not is_two_minute_warning(kick)
    assert kickoff.action is FootballAutomaticAction.KICKOFF
    assert kickoff.game_clock_seconds == WARNING and kickoff.clock_seconds_used == 5
    _same_except_clock(crossing, reference, 2)


def test_once_per_half_never_in_overtime_or_on_conversions() -> None:
    sim = simulator(game_clock_seconds=WARNING + 5)
    snap(sim, "inside_run_rb", yards=3.0)
    snap(sim, "inside_run_rb", yards=3.0)
    first, second = sim.state.match_events[-2:]
    assert is_two_minute_warning(first) and not is_two_minute_warning(second)
    assert second.game_clock_seconds == WARNING - 22

    overtime = simulator(period=3, game_clock_seconds=WARNING + 5)
    snap(overtime, "inside_run_rb", yards=3.0)
    assert _last(overtime.state).game_clock_seconds == WARNING + 5  # no clock in overtime
    assert not is_two_minute_warning(_last(overtime.state))

    # A touchdown from 2:05 stops at 2:00; the untimed conversion leaves it there.
    scoring = simulator(game_clock_seconds=WARNING + 5, offense_field_position=97.0)
    snap(scoring, "inside_run_rb", yards=5.0)
    assert scoring.state.awaited_action is FootballAwaitedAction.CONVERSION
    scoring.rng = ScriptedRNG()
    scoring.resolve_conversion(FootballConversionAction.EXTRA_POINT)
    conversion = next(e for e in scoring.state.match_events
                      if e.action is FootballConversionAction.EXTRA_POINT)
    assert conversion.clock_seconds_used == 0 and not is_two_minute_warning(conversion)


@pytest.mark.usefixtures("player_perks_on")
def test_hurry_up_and_clock_upgrades_apply_before_the_stop() -> None:
    sim = simulator((K.HURRY_UP_CAPTAIN,), game_clock_seconds=WARNING + 5)
    snap(sim, "short_pass_wr", yards=4.0)
    event = _last(sim.state)
    hurry = [a for a in event.perk_activations if a.kind is FootballPlayerPerkKind.HURRY_UP_CAPTAIN]
    assert hurry and event.clock_seconds_used == 5 and event.game_clock_seconds == WARNING


def test_a_restored_match_continues_identically_after_a_warning() -> None:
    sim = simulator(game_clock_seconds=WARNING + 5)
    sim.rng = random.Random(7)
    sim.resolve_offensive_play(RUN)
    restored = FootballMatchSimulator.from_save_data(sim.to_save_data())
    for each in (sim, restored):
        for _ in range(3):
            if each.state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY:
                break
            hand = each.state.team_a_offense_deck.hand
            each.resolve_offensive_play(next(
                card.copy_id for card in hand if card.card_id in {
                    "inside_run_rb", "short_pass_wr", "deep_pass_ol", "outside_run_qb", "deep_pass_qb", "outside_run_wr",
                }
            ))
    assert restored.state == sim.state


# -- the popup's derivation and the playback ----------------------------------------------


class _Match:
    def __init__(self, events) -> None:
        self.match_events = tuple(events)
        self.random_seed = 1
        self.team_a = type("T", (), {"team_name": "Owls"})()
        self.team_b = type("T", (), {"team_name": "Hawks"})()


def _rival_drive_events():
    """The human sets a defense; the rival snaps four times, the second hitting 2:00."""
    sim = simulator(offense=B, scheme=None, game_clock_seconds=WARNING + 30)
    sim.select_defensive_scheme(DefensiveSchemeAction.STOP_DEEP_PASS_S)
    for _ in range(4):
        snap(sim, "inside_run_rb", yards=11.0)
    return sim.state.match_events


def test_pending_warning_follows_the_last_human_decision() -> None:
    events = _rival_drive_events()
    warnings = [index for index, event in enumerate(events) if is_two_minute_warning(event)]
    assert len(warnings) == 1
    assert pending_warning(events) == warnings[0]  # no human choice since the warning
    assert pending_warning(events[:warnings[0]]) is None
    assert warning_subline(events[warnings[0]]) == "2:00 LEFT IN THE 1ST HALF"


def test_the_replay_pauses_at_the_warning_and_skip_stops_there_first() -> None:
    events = _rival_drive_events()
    warning = next(index for index, event in enumerate(events) if is_two_minute_warning(event))
    playback = MatchPlayback()
    playback.sync(_Match(events[:1]), 0)
    playback.sync(_Match(events), 1000)
    assert playback.replaying
    playback.skip()
    assert playback.shown == warning + 1 and playback.warning_reached and playback.blocking()
    assert not playback.box_open
    assert playback.warning_open(1000)  # SKIP draws the line at once, so the popup is up
    playback.close_warning(5000)
    assert not playback.warning_reached and playback.replaying
    playback.skip()
    assert playback.shown == len(events) and not playback.blocking()
    # Nothing shows again for that half in the same run.
    playback.sync(_Match(events), 9000)
    assert not playback.warning_reached


def test_skip_stops_at_the_warning_then_at_the_drive_result_box() -> None:
    sim = simulator(offense=B, scheme=None, game_clock_seconds=WARNING + 30)
    sim.select_defensive_scheme(DefensiveSchemeAction.STOP_DEEP_PASS_S)
    for _ in range(3):
        snap(sim, "inside_run_rb", yards=1.0)
    sim.rng = ScriptedRNG()
    sim.resolve_fourth_down(FootballFourthDownAction.PUNT)
    events = sim.state.match_events
    warning = next(index for index, event in enumerate(events) if is_two_minute_warning(event))
    punt = len(events) - 1
    while events[punt].action is not FootballFourthDownAction.PUNT:
        punt -= 1
    assert warning < punt
    playback = MatchPlayback()
    playback.sync(_Match(events[:1]), 0)
    playback.sync(_Match(events), 1000)
    playback.skip()
    assert playback.warning_reached and not playback.box_open and playback.shown == warning + 1
    playback.close_warning(3000)
    playback.skip()
    assert playback.box_open and playback.shown == punt and not playback.warning_reached


def test_a_resumed_run_shows_the_warning_it_was_saved_with_and_finish_keeps_it() -> None:
    events = _rival_drive_events()
    resumed = MatchPlayback()
    resumed.sync(_Match(events), 0)  # a new match key: a run loaded from disk
    assert resumed.warning_reached and resumed.warning_open(LINE_DRAW_MS)
    resumed.close_warning(LINE_DRAW_MS)
    assert not resumed.blocking()

    left = MatchPlayback()
    left.sync(_Match(events[:1]), 0)
    left.sync(_Match(events), 1000)
    left.finish()  # Return to Menu mid-replay: the warning is still owed
    assert left.warning_reached


# -- the popup on the real match screen ---------------------------------------------------


def _desktop_at(tmp_path: Path, decision: FootballHumanDecision, clock: int):
    from test_football_desktop import _new_desktop, _play_human_decision, _start_match, _surface

    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    screen = desktop.run_screen
    now = [100_000]
    screen.match_screen.clock = lambda: now[0]
    controller = desktop.football_controller
    for _ in range(300):
        desktop.router.draw(_surface())
        playback = screen.match_screen.playback
        if playback.blocking():
            if playback.warning_reached:
                screen.match_screen.close_warning()
            elif playback.box_open:
                screen.match_screen.close_drive_box()
            else:
                playback.skip()
            now[0] += 2000
            continue
        if controller.state.human_decision is decision:
            break
        _play_human_decision(desktop)
    assert controller.state.human_decision is decision
    simulator = controller._simulator
    simulator.state = replace(simulator.state, game_clock_seconds=clock, period=1)
    screen.state = controller.state
    desktop.router.draw(_surface())
    return desktop, now


def _settle_to_warning(desktop, now) -> None:
    from test_football_desktop import _surface

    playback = desktop.run_screen.match_screen.playback
    for _ in range(60):
        desktop.router.draw(_surface())
        if playback.warning_open(now[0]):
            return
        if playback.box_open:
            desktop.run_screen.match_screen.close_drive_box()
        elif playback.replaying:
            playback.skip()
        now[0] += LINE_DRAW_MS
    pytest.fail("The warning never showed.")


def _popup_texts(desktop) -> list[str]:
    from test_football_desktop import _surface

    with text_audit() as records:
        desktop.router.draw(_surface())
    return [text for text, _, _ in records]


@pytest.mark.slow
def test_the_popup_shows_after_the_humans_snap_and_blocks_until_ok(tmp_path: Path) -> None:
    from test_football_desktop import _surface

    desktop, now = _desktop_at(tmp_path, FootballHumanDecision.OFFENSIVE_PLAY, WARNING + 5)
    screen = desktop.run_screen
    controller = desktop.football_controller
    card = next(b for b in screen.buttons if b.variant == "hand-card" and b.enabled)
    card.action()
    desktop.router.draw(_surface())
    playback = screen.match_screen.playback
    assert playback.warning_reached and playback.blocking()
    assert not playback.warning_open(now[0])  # the play's line draws first
    _settle_to_warning(desktop, now)
    texts = _popup_texts(desktop)
    assert WARNING_TITLE in texts and "2:00 LEFT IN THE 1ST HALF" in texts
    assert [button.label for button in screen.buttons] == ["OK"]
    unchanged = controller.state
    for key in (pygame.K_1, pygame.K_k, pygame.K_s):
        desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": key}))
    assert controller.state == unchanged and playback.warning_reached
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RETURN}))
    assert not playback.warning_reached
    now[0] += 5000
    assert WARNING_TITLE not in _popup_texts(desktop)


@pytest.mark.slow
def test_the_popup_pauses_a_rival_drive_and_reshows_after_a_restart(tmp_path: Path) -> None:
    desktop, now = _desktop_at(tmp_path, FootballHumanDecision.DEFENSIVE_SCHEME, WARNING + 5)
    screen = desktop.run_screen
    controller = desktop.football_controller
    card = next(b for b in screen.buttons if b.variant == "hand-card" and b.enabled)
    card.action()
    playback = screen.match_screen.playback
    events = controller.state.match.match_events
    warning = next(i for i in range(len(events)) if is_two_minute_warning(events[i]))
    _settle_to_warning(desktop, now)
    assert playback.shown == warning + 1  # paused right after the play that hit 2:00
    assert WARNING_TITLE in _popup_texts(desktop)
    assert [button.label for button in screen.buttons] == ["OK"]
    # A restart from the save shows it again (the save is taken after each decision).
    screen.restore(controller)
    screen.match_screen.clock = lambda: now[0]
    now[0] += 1000
    _settle_to_warning(desktop, now)
    # A click outside the panel closes it.
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"button": 1, "pos": (5, 5)}))
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, {"button": 1, "pos": (5, 5)}))
    assert not playback.warning_reached or screen.match_screen.playback is not playback
    assert not screen.match_screen.playback.warning_reached


# -- part C: why a snap took little time --------------------------------------------------


@pytest.mark.usefixtures("player_perks_on")
def test_incomplete_and_hurry_up_reasons() -> None:
    sim = simulator()
    snap(sim, "short_pass_wr", randoms=("incomplete",))
    events = sim.state.match_events
    assert events[-1].play_result.incomplete
    assert clock_note(sim.state, len(events) - 1) == "5 S · INCOMPLETE"
    told = outcome(events[-1], events[-2], "Owls", "Hawks", clock=clock_note(sim.state, len(events) - 1))
    assert told.detail.endswith(" · 5 S · INCOMPLETE")

    hurry = simulator((K.HURRY_UP_CAPTAIN,), game_clock_seconds=170)
    snap(hurry, "short_pass_wr", yards=4.0)
    assert clock_note(hurry.state, len(hurry.state.match_events) - 1) == "8 S · HURRY-UP"

    normal = simulator()
    snap(normal, "inside_run_rb", yards=4.0)
    assert clock_note(normal.state, len(normal.state.match_events) - 1) == ""


def test_two_minute_stop_and_clock_ran_out_reasons() -> None:
    stopped = simulator(game_clock_seconds=WARNING + 5)
    snap(stopped, "inside_run_rb", yards=4.0)
    index = len(stopped.state.match_events) - 1
    assert clock_note(stopped.state, index) == CLOCK_STOPPED_NOTE
    # An incomplete pass cut short by the stop names the stop, not "5 S".
    short = simulator(game_clock_seconds=WARNING + 3)
    snap(short, "short_pass_wr", randoms=("incomplete",))
    assert clock_note(short.state, len(short.state.match_events) - 1) == CLOCK_STOPPED_NOTE
    # Exactly 5 s down to 2:00 is a normal incomplete pass.
    exact = simulator(game_clock_seconds=WARNING + 5)
    snap(exact, "short_pass_wr", randoms=("incomplete",))
    assert clock_note(exact.state, len(exact.state.match_events) - 1) == "5 S · INCOMPLETE"

    ran_out = simulator(game_clock_seconds=9)
    snap(ran_out, "inside_run_rb", yards=4.0)
    events = ran_out.state.match_events
    index = next(i for i, e in enumerate(events) if e.action is RUN)
    assert clock_note(ran_out.state, index) == CLOCK_RAN_OUT_NOTE
    told = outcome(events[index], events[index - 1], "Owls", "Hawks",
                   clock=clock_note(ran_out.state, index))
    assert told.detail.endswith(f" · {CLOCK_RAN_OUT_NOTE} · HALFTIME")

    # A rival snap gets the same reasons; none of them names a defense call.
    rival = simulator(offense=B, game_clock_seconds=WARNING + 5)
    snap(rival, "inside_run_rb", yards=4.0)
    assert clock_note(rival.state, len(rival.state.match_events) - 1) == CLOCK_STOPPED_NOTE
    secret = {scheme.name.upper() for scheme in DEFENSIVE_SCHEME_CATALOG.values()}
    for note in (CLOCK_STOPPED_NOTE, CLOCK_RAN_OUT_NOTE, "5 S · INCOMPLETE", "8 S · HURRY-UP"):
        assert not any(name in note for name in secret) and "STOP" + "S " not in note


def test_a_bonus_card_cut_short_says_so() -> None:
    sim = simulator(game_clock_seconds=WARNING + 4)
    card = _bonus("human", FootballBonusCardAction.OFFENSIVE_DRAW)
    _force_into_hand(sim, card)
    sim.resolve_bonus_card(card.copy_id)
    events = sim.state.match_events
    note = clock_note(sim.state, len(events) - 1)
    assert note == CLOCK_STOPPED_NOTE
    detail = outcome(events[-1], events[-2], "Owls", "Hawks", clock=note).detail
    assert "· 4s · " in detail and detail.endswith(CLOCK_STOPPED_NOTE)


def test_the_longest_reason_line_fits_the_strip() -> None:
    """The canvas is drawn at the logical size and scaled to every window size, so
    one check at 1280 x 720 covers them all."""
    pygame.font.init()
    from src.engine.football_ai_teams import AI_TEAM_CATALOG
    from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
    from src.ui.football_match_events import Outcome
    from src.ui.football_match_lines import PlayLineKind
    from src.ui.football_ui_kit import plain_font

    font = plain_font(14)
    play = max((d.name.upper() for d in OFFENSIVE_PLAY_CATALOG.values() if d.action is not None),
               key=lambda name: font.size(name)[0])
    team = max((t.name.upper() for t in AI_TEAM_CATALOG), key=lambda name: font.size(name)[0])
    surface = pygame.Surface((1280, 720))
    for note, end in ((CLOCK_STOPPED_NOTE, ""), (CLOCK_RAN_OUT_NOTE, " · END OF REGULATION")):
        detail = f"{play} · {team} · {note}{end}"
        told = Outcome("+4 YARDS", detail, PlayLineKind.RUN, why="RAN INTO YOUR CALL",
                       tail=f"{note}{end}")
        layouts = (
            ([], "", 0),
            ([], "YOUR BALL · PLAY AN OFFENSE CARD", 90),
            ([StripAction("GO FOR IT", None), StripAction("PUNT", None),
              StripAction("FIELD GOAL · 45 YDS", None)], "4TH DOWN · MAKE THE CALL", 0),
        )
        for actions, prompt, reserve in layouts:
            with text_audit() as records:
                draw_outcome_strip(surface, STRIP_RECT, told, prompt=prompt, actions=actions,
                                   playback_label=None, elapsed_ms=2000, reserve_right=reserve)
            for text, rect, container in records:
                assert container.inflate(2, 2).contains(rect), (text, rect)
            shown = " ".join(text for text, _, _ in records)
            assert note in shown, (prompt, shown)
