"""What a rival drive's replay shows (the later rounds of plan step 22M): no hint of its
length, perks only on their own plays, which last longer, the 2:00 warning after the result, kickoffs that end
a half, and nothing covering anything on the field."""

from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football import FootballPerkActivation
from src.engine.football_enums import (
    DefensiveSchemeAction, FootballAwaitedAction, FootballBonusCardAction, FootballFourthDownAction,
    FootballPlayerPerkKind, FootballTeamSide,
)
from src.ui.football_match_energy import human_energy
from src.ui import frame_clock
from src.ui.football_match_badges import PERK_BADGE_VARIANT
from src.ui.football_match_drive import (
    PAUSED_LABEL, SKIP_DRIVE_LABEL, SKIP_LABEL, pause_button_rect, skip_button_rect,
)
from src.ui.football_match_events import outcome
from src.ui.football_match_field import (
    FieldOverlay, _chart_row_rect, _down_marker, chart_rows, down_tag_rect, field_geometry, plate_rect,
    scheme_tag_rect,
)
from src.ui.football_match_layout import FIELD_RECT, STRIP_RECT
from src.ui.football_match_lines import absolute_spot, attacking_goal, kicking_side, play_line
from src.ui.football_match_plate import BANNER_TEXT, Plate
from src.ui.football_match_playback import (
    EVENT_DURATION_MS, LINE_DRAW_MS, PERK_EVENT_DURATION_MS, RESULT_SHOWN_MS, MatchPlayback, play_ms,
)
from src.ui.football_match_replay import (
    drive_play_number, kickoff_pending, replay_label, snapshot_state,
)
from src.ui.football_player_perks import activation_result, player_perk
from src.ui.style import (
    BADGE_QUICK_FROM_MS, BADGE_QUICK_SLIDE_MS, BADGE_SLIDE_MS, BANNER_LANDED_MS, BANNER_OPEN_MS,
    BANNER_STAY_MS, PLATE_FLIP_MS,
)
from tests.perk_helpers import ScriptedRNG, match as perk_match
from tests.test_football_match_presentation import _event, _snap
from tests.test_rival_drive_end import _Match
from tests.test_football_perk_ui import _select
from tests.test_match_popups import (
    A, B, FG, GIVES, HIDDEN, INT, KICKOFF, LONGEST_PERK, SHORTEST_PERK, PASS, PUNT, RUN, TWO, XP,
    Game, results, with_perks,
)

# Player perks are paused in the game until step 25; their code is kept working here.
pytestmark = pytest.mark.usefixtures("player_perks_on")

K = FootballPlayerPerkKind
SCHEME = DefensiveSchemeAction.STOP_INSIDE_RUN_DL
STICKS = FootballPerkActivation(K.MOVE_THE_STICKS, B, 1.0)
# A power bonus gets a badge but no plate line and no extra time; BIG gets all three.
BIG = FootballPerkActivation(K.CHECKDOWN, B, 2.0)
MOMENTUM = FootballPerkActivation(K.MOMENTUM, B, 1.0, True)
MINE = FootballPerkActivation(K.DEEP_LOCK, A, 8.0, True)


def drive(tmp_path: Path, *perks: tuple, punt: bool = True, clock: int = 700) -> Game:
    """A rival drive of one short run per entry of ``perks`` (what each showed), and a punt."""
    game = Game(tmp_path, possession=B, offense_field_position=30.0, game_clock_seconds=clock)
    _select(game.sim, "stop_deep_pass_s")
    game.draw()
    first = len(game.sim.state.match_events)
    for index in range(len(perks)):
        game.sim.state = replace(game.sim.state, down=1, yards_to_go=10.0)
        game.snap(B, "inside_run_rb", 2.0)
    if punt:
        game.sim.state = replace(game.sim.state, down=4, yards_to_go=8.0)
        game.sim.state = replace(game.sim.state, awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
        game.sim.rng = ScriptedRNG()
        game.sim.resolve_fourth_down(PUNT)
    events = list(game.sim.state.match_events)
    for index, shown in enumerate(perks):
        events[first + index] = with_perks(events[first + index], *shown)
    game.sim.state = replace(game.sim.state, match_events=tuple(events))
    game.first = first
    game.draw()
    assert game.screen.playback.replaying and game.screen.playback.shown == first + 1
    return game


def badges(game: Game) -> list[str]:
    return [b.label.removeprefix("PERK ") for b in game.run.buttons if b.variant == PERK_BADGE_VARIANT]


def next_play(game: Game, ms: int = 500) -> None:
    playback = game.screen.playback
    game.now = playback.step_started + playback.step_ms + ms
    game.draw()


def on_plate(game: Game, perk: FootballPerkActivation) -> bool:
    return f"{player_perk(perk.kind).name.upper()} · {activation_result(perk)}" in game.texts


# -- 1. never how long the drive is --------------------------------------------------------

def test_the_replay_label_counts_from_the_drives_start_and_never_says_a_total() -> None:
    events = (
        _event(1, PUNT, B, 25.0, gross_yards=40.0),
        _event(2, SCHEME, B, 25.0),
        _snap(3, RUN, B, 31.0, 6.0),
        _event(4, FootballFourthDownAction.GO_FOR_IT, B, 31.0),
        _snap(5, PASS, B, 98.0, 67.0, points=6, scoring_team=B),
        _event(6, XP, A, 25.0, points_scored=1, scoring_team=B),
        _event(7, KICKOFF, A, 25.0, gross_yards=65.0),
        _snap(8, RUN, A, 28.0, 3.0),
    )
    labels = [replay_label(events, shown) for shown in range(1, len(events) + 1)]
    none = "REPLAYING · [S] SKIP"
    assert labels == [none, none, "REPLAYING · PLAY 1 · [S] SKIP", none, "REPLAYING · PLAY 2 · [S] SKIP",
                      none, none, none]
    assert drive_play_number((*events[:3], _event(4, FG, A, 25.0, points_scored=3, scoring_team=B,
                                                       field_goal_distance=40.0)), 3) == 2
    assert drive_play_number((*events[:3], _event(4, PUNT, A, 25.0, gross_yards=40.0)), 3) == 2


@pytest.mark.slow
def test_the_drives_length_shows_nowhere_until_it_ends(tmp_path: Path) -> None:
    short, long = drive(tmp_path / "a", (), ()), drive(tmp_path / "b", *[()] * 9)
    for game in (short, long):
        # The hand and piles behind the replay are the same in both; only the events differ.
        game.after(500)
    assert short.texts == long.texts
    # Paused, in the Play Log, and in the Depth Chart too.
    for open_it in (lambda g: g.key(pygame.K_p), lambda g: g.screen.open_play_log(),
                    lambda g: g.screen.open_depth_chart()):
        for game in (short, long):
            open_it(game)
            game.draw()
            game.draw()
        assert short.texts == long.texts
        for game in (short, long):
            game.screen.close_popups()
    short.draw()
    assert PAUSED_LABEL in short.texts
    state = long.screen.shown_state(long.controller.state, long.screen.display_match(long.sim.state))
    assert human_energy(state.match) != human_energy(long.sim.state)  # nine snaps tired someone


def test_numbers_carry_on_after_a_two_minute_warning_and_no_chart_shows(tmp_path: Path) -> None:
    game = drive(tmp_path, (BIG,), (), (), (), clock=150)
    playback = game.screen.playback
    assert playback.warnings and playback.drive is not None
    while not playback.warning_open(game.now):
        game.after(100)
        assert not playback.chart_visible
    at = playback.shown - 1
    number = drive_play_number(game.sim.state.match_events, at)
    assert at < len(game.sim.state.match_events) - 2  # the drive goes on
    game.screen.close_warning()
    game.after(300)
    assert f"REPLAYING · PLAY {number + 1} · [S] SKIP" in game.texts
    assert badges(game) == []  # the first play's perk left with it


# -- 2. a perk shows on its own play, which lasts two seconds -------------------------------

def test_badges_leave_with_their_play_and_only_perk_plays_last_two_seconds(tmp_path: Path) -> None:
    game = drive(tmp_path, (STICKS, MINE), (), (BIG, MOMENTUM), (MOMENTUM,), punt=False)
    playback = game.screen.playback
    start, first = game.now, playback.shown
    # Each play: when it starts and ends, and its badges (the closest to the result first).
    plays = [(0, 2_000, ["DEEP LOCK", "MOVE THE STICKS"]), (2_000, 3_000, []),
             (3_000, 5_000, ["CHECKDOWN", "MOMENTUM"]), (5_000, 6_000, ["MOMENTUM"])]
    for number, (begins, ends, names) in enumerate(plays):
        game.now = start + begins + BADGE_QUICK_FROM_MS - 1
        game.draw()
        assert playback.shown == first + number and badges(game) == []
        game.after(1 + BADGE_QUICK_SLIDE_MS)
        assert badges(game) == names
        game.now = start + ends - 1
        game.draw()
        assert playback.shown == first + number and playback.replaying and badges(game) == names
    game.after(1)
    assert not playback.replaying and game.now == start + 6_000


def test_a_play_with_only_power_bonuses_has_badges_a_plain_plate_and_one_second(tmp_path: Path) -> None:
    decoy = FootballPerkActivation(K.DECOY, B, 2.0)
    plain, power = drive(tmp_path / "a", (), ()), drive(tmp_path / "b", (MOMENTUM, decoy), ())
    for game in (plain, power):
        game.after(EVENT_DURATION_MS - 1)
    assert badges(plain) == [] and sorted(badges(power)) == ["DECOY", "MOMENTUM"]
    assert not on_plate(power, MOMENTUM) and not on_plate(power, decoy)
    field = [pygame.image.tobytes(game.draw().subsurface(FIELD_RECT), "RGB") for game in (plain, power)]
    assert field[0] == field[1]
    for game in (plain, power):
        shown = game.screen.playback.shown
        game.after(1)
        assert game.screen.playback.shown == shown + 1


def test_a_long_jump_in_time_counts_each_plays_own_length(tmp_path: Path) -> None:
    game = drive(tmp_path, (STICKS,), (), (BIG,), (), punt=False)
    first = game.screen.playback.shown
    game.after(4_999)  # one slow frame: 2 + 1 + most of 2
    assert game.screen.playback.shown == first + 2 and game.elapsed == 1_999
    game.after(1)
    assert game.screen.playback.shown == first + 3 and game.elapsed == 0


@pytest.mark.slow
@pytest.mark.parametrize("count", (1, 2, 3, 4))
def test_one_to_four_perks_are_each_seen_once_in_equal_turns(tmp_path: Path, count: int) -> None:
    perks = (BIG, MINE, STICKS, FootballPerkActivation(K.HOLD_THE_LINE, A, 1.0))[:count]
    game = drive(tmp_path, perks, (), punt=False)
    game.after(BADGE_QUICK_FROM_MS + BADGE_QUICK_SLIDE_MS)
    seen: list[list[str]] = [badges(game)]
    times = [game.elapsed]
    while game.elapsed < PERK_EVENT_DURATION_MS - 20:
        game.after(20)
        assert on_plate(game, perks[-1] if count > 1 else BIG) == (game.elapsed > 400)
        if badges(game) != seen[-1]:
            seen.append(badges(game))
            times.append(game.elapsed)
    names = [name for page in seen for name in page]
    assert len(names) == len(set(names)) == count
    for turn, moment in enumerate(times[1:], 1):
        assert 0 <= moment - PERK_EVENT_DURATION_MS * turn / len(seen) < 20
    game.after(100)
    assert badges(game) == []


def test_skip_ends_on_the_last_play_and_its_own_perks_only(tmp_path: Path) -> None:
    for name, last, shown in (("none", (), []), ("perk", (BIG,), ["CHECKDOWN"])):
        game = drive(tmp_path / name, (STICKS,), last, punt=False)
        game.after(50)
        game.key(pygame.K_s)
        game.draw()
        assert badges(game) == shown and on_plate(game, BIG) == bool(shown)
        assert not game.screen.playback.replaying


def test_the_result_box_waits_for_a_perk_play_and_the_released_play_has_its_own_time(tmp_path: Path) -> None:
    game = drive(tmp_path, (), (BIG,))
    playback = game.screen.playback
    game.after(EVENT_DURATION_MS + PERK_EVENT_DURATION_MS - 1)
    assert not playback.box_open and badges(game) == ["CHECKDOWN"]
    game.after(1)
    assert playback.box_open and badges(game) == [] and not on_plate(game, BIG)
    game.key(pygame.K_RETURN)
    game.draw()
    game.after(EVENT_DURATION_MS - 1)
    assert playback.replaying and badges(game) == []
    game.after(1)
    assert not playback.replaying

    # A drive that ends on my interception: the pick is the play the button releases.
    events = (
        _event(1, SCHEME, B, 25.0),
        _snap(2, RUN, B, 31.0, 6.0),
        with_perks(_snap(3, PASS, A, 45.0, 15.0, turnover_type=INT, **GIVES),
                   FootballPerkActivation(K.TIP_DRILL, A, 1.0)),
        _event(4, DefensiveSchemeAction.STOP_OUTSIDE_RUN_CB, A, 45.0),
    )
    playback = MatchPlayback()
    playback.sync(_Match(events[:1]), 0)
    playback.sync(_Match(events), 1_000)
    playback.sync(_Match(events), 2_000)
    assert playback.box_open
    playback.release(5_000, events)
    assert playback.step_ms == PERK_EVENT_DURATION_MS and playback.step_first == 2
    playback.sync(_Match(events), 6_999)
    assert playback.blocking()
    playback.sync(_Match(events), 7_000)
    assert not playback.blocking()


def test_rules_read_past_a_plays_end_hold_it_and_its_time_goes_on(tmp_path: Path) -> None:
    game = drive(tmp_path, (BIG,), ())
    shown = game.screen.playback.shown
    game.after(1_700)
    game.click("PERK CHECKDOWN")
    game.after(20_000)
    assert game.screen.playback.shown == shown and game.elapsed == 1_700
    assert game.screen.perk_popup_rect is not None and badges(game) == ["CHECKDOWN"]
    game.key(pygame.K_ESCAPE)
    game.draw()
    game.after(299)
    assert game.screen.playback.shown == shown
    game.after(1)
    assert game.screen.playback.shown == shown + 1 and badges(game) == []


def test_a_warning_on_a_perk_play_waits_its_two_seconds(tmp_path: Path) -> None:
    game = drive(tmp_path, (), (), (), clock=130)
    playback = game.screen.playback
    warned = playback.warnings[0]
    events = list(game.sim.state.match_events)
    events[warned] = with_perks(events[warned], BIG)
    state = game.sim.state
    game.screen.reset()
    game.sim.state = replace(state, match_events=tuple(events[:game.first]))
    game.draw()
    game.sim.state = replace(state, match_events=tuple(events))
    game.draw()
    start = game.now
    wait = (warned - game.first) * EVENT_DURATION_MS + PERK_EVENT_DURATION_MS
    game.now = start + wait - 1
    game.draw()
    assert "2:00 WARNING" not in game.texts and on_plate(game, BIG)
    game.after(1)
    assert "2:00 WARNING" in game.texts
    game.screen.close_warning()
    game.draw()
    assert playback.step_ms == EVENT_DURATION_MS and badges(game) == []


def test_my_own_single_play_with_a_perk_blocks_nothing(tmp_path: Path) -> None:
    game = Game(tmp_path)
    _select(game.sim, "stop_deep_pass_s")
    game.draw()
    game.snap(A, "inside_run_rb", 4.0)
    state = game.sim.state
    last = with_perks(state.match_events[-1], FootballPerkActivation(K.CHECKDOWN, A, 2.0))
    game.sim.state = replace(state, match_events=(*state.match_events[:-1], last))
    game.draw()
    assert not game.screen.playback.blocking() and badges(game) == []
    game.after(LINE_DRAW_MS + PLATE_FLIP_MS - 1)
    assert badges(game) == [] and on_plate(game, FootballPerkActivation(K.CHECKDOWN, A, 2.0))
    game.after(1 + BADGE_SLIDE_MS)
    assert badges(game) == ["CHECKDOWN"]
    game.after(60_000)
    assert badges(game) == ["CHECKDOWN"]  # until my next play
    game.snap(A, "inside_run_rb", 2.0)
    game.draw()
    assert badges(game) == [] and not any("CHECKDOWN ·" in text for text in game.texts)


def touchdown(tmp_path: Path, side: FootballTeamSide, *perks: FootballPerkActivation) -> Game:
    game = Game(tmp_path, possession=side, offense_field_position=70.0)
    _select(game.sim, "stop_inside_run_dl")
    game.draw()
    before = game.sim.state
    game.snap(side, "short_pass_wr", 45.0)
    state = game.sim.state
    scored = with_perks(state.match_events[-1], *perks)
    game.before = before
    game.sim.state = replace(state, match_events=(*state.match_events[:-1], scored))
    game.draw()
    return game


@pytest.mark.parametrize("side", (A, B))
@pytest.mark.parametrize("perk", (False, True))
def test_a_touchdowns_perk_hangs_under_the_banner_then_joins_the_plate(tmp_path, side, perk) -> None:
    act = FootballPerkActivation(K.PYLON_REACH, side, 1.0)
    game = touchdown(tmp_path, side, *((act,) if perk else ()))
    assert not on_plate(game, act)
    game.after(LINE_DRAW_MS + BANNER_LANDED_MS)
    assert BANNER_TEXT in game.texts and on_plate(game, act) == perk
    if side is B:  # a rival's is replayed for its own time, and then the drive's result box opens
        length = PERK_EVENT_DURATION_MS if perk else EVENT_DURATION_MS
        game.after(900 - game.elapsed)
        area = field_geometry(FIELD_RECT).playing.inflate(-8, -8)  # (the end zone still flashes)
        opened = pygame.image.tobytes(game.draw().subsurface(area), "RGB")
        game.after(length - game.elapsed - 1)
        assert BANNER_TEXT in game.texts and on_plate(game, act) == perk
        # Still wide open on the play's last millisecond.
        assert pygame.image.tobytes(game.draw().subsurface(area), "RGB") == opened
        game.after(1)
        assert game.screen.playback.box_open
        assert BANNER_TEXT not in game.texts and not on_plate(game, act)
        return
    game.after(BANNER_STAY_MS - BANNER_LANDED_MS - 1)
    assert BANNER_TEXT in game.texts and on_plate(game, act) == perk
    game.after(1 + BANNER_OPEN_MS)
    assert BANNER_TEXT not in game.texts and not on_plate(game, act)  # it closed with the banner
    game.after(PLATE_FLIP_MS)
    assert "TOUCHDOWN" in game.texts and on_plate(game, act) == perk


def test_a_reversed_plays_perk_line_goes_with_its_plate(tmp_path: Path) -> None:
    act = FootballPerkActivation(K.PYLON_REACH, A, 1.0)
    game = touchdown(tmp_path, A, act)
    game.after(10_000)
    assert on_plate(game, act)
    last = game.sim.state.match_events[-1]
    undone = replace(last, sequence=last.sequence + 1, action=FootballBonusCardAction.CHALLENGE,
                     reverses_event_sequences=(last.sequence,), card_id="challenge", play_result=None,
                     points_scored=0, scoring_team=None, perk_activations=(), team_a_score=0,
                     offense_field_position=70.0)
    game.sim.state = replace(game.before, match_events=(*game.sim.state.match_events, undone))
    for ms in (0, 500, 3_000):
        game.after(ms)
        assert not on_plate(game, act) and badges(game) == []


def _film(game: Game, events: tuple, asked: list) -> tuple:
    state = game.sim.state
    game.screen.reset()
    game.sim.state = replace(state, match_events=events[:game.first])
    game.draw()
    game.sim.state = replace(state, match_events=events)
    asked.clear()
    start, pictures = game.now, []
    for ms in (0, 60, 130, 500, 999, 1_000, 1_500, 1_999, 2_000, 2_110, 2_600, 2_999, 3_000, 3_110, 3_900,
               4_999, 5_000, 5_600, 6_000, 9_000):
        game.now = start + ms
        pictures.append(game.picture())
    game.now = start + 30_000
    return pictures, list(asked)


@pytest.mark.slow
def test_a_hidden_perk_changes_no_play_of_a_drive_nor_its_length(tmp_path: Path, monkeypatch) -> None:
    """Shown perks on plays 1, 3, and 4 of a drive (the last only a power bonus), hidden ones
    on plays 1, 2, and 4: the same pictures at the same times as with no hidden perk at all."""
    game = drive(tmp_path, (BIG,), (), (STICKS,), (MOMENTUM,), punt=False)
    asked: list = []
    monkeypatch.setattr(frame_clock, "now", lambda: 0)
    monkeypatch.setattr(frame_clock, "visible", lambda: True)
    monkeypatch.setattr(frame_clock, "wake_at", lambda ms, **kw: asked.append((ms, str(kw))))
    events, first = game.sim.state.match_events, game.first
    clean = _film(game, events, asked)
    seen = (*events[:first + 1], with_perks(events[first + 1], STICKS), *events[first + 2:])
    assert _film(game, seen, asked) != clean  # a perk that shows does change the film
    for kind, side, applied in HIDDEN:
        hidden = FootballPerkActivation(kind, side, 3.0, applied)
        edited = list(events)
        for at in (0, 1, 3):
            edited[first + at] = with_perks(
                edited[first + at], hidden, *edited[first + at].perk_activations)
            assert play_ms(edited[first + at]) == play_ms(events[first + at]) == (
                PERK_EVENT_DURATION_MS if at == 0 else EVENT_DURATION_MS)
        assert _film(game, tuple(edited), asked) == clean, (kind, applied)


@pytest.mark.slow
@pytest.mark.parametrize("side", (A, B))
def test_a_hidden_perk_leaves_no_tag_under_a_touchdown_banner(tmp_path: Path, side) -> None:
    pictures, looks = [], None
    seen = FootballPerkActivation(K.PYLON_REACH, side, 1.0)
    hidden = [FootballPerkActivation(kind, team, 3.0, applied) for kind, team, applied in HIDDEN]
    for number, perks in enumerate(((), hidden, (seen,), (hidden[0], seen, *hidden[1:]))):
        game = touchdown(tmp_path / str(number), side, *perks)
        # Every new game rolls its own players' looks, which the plate shows: use one set.
        looks = looks or game.controller._player_appearances
        game.controller._player_appearances = looks
        film = []
        for ms in (450, 350, 1_000, 130, 90, 500):
            game.after(ms)
            film.append(game.picture())
        pictures.append(film)
    assert pictures[0] == pictures[1] and pictures[2] == pictures[3] != pictures[0]


# -- 3. the 2:00 warning waits for the result ------------------------------------------------

@pytest.mark.parametrize("yards", (6.0, 45.0))
def test_the_warning_opens_over_a_finished_plate_or_banner(tmp_path: Path, yards: float) -> None:
    game = Game(tmp_path, offense_field_position=70.0, game_clock_seconds=122)
    _select(game.sim, "stop_inside_run_dl")
    game.draw()
    game.snap(A, "deep_pass_qb", yards)
    game.draw()
    playback = game.screen.playback
    assert playback.warning_reached and playback.blocking()
    game.after(RESULT_SHOWN_MS - 1)
    assert not playback.warning_open(game.now) and playback.blocking() and "2:00 WARNING" not in game.texts
    game.after(1)
    assert playback.warning_open(game.now) and "2:00 WARNING" in game.texts
    # What stands behind it is whole.
    from src.ui.football_match_plate import letter_scales, plate_scale
    if yards > 30:
        assert BANNER_TEXT in game.texts and min(letter_scales(game.elapsed)) == pytest.approx(1)
    else:
        assert "+6" in game.texts
        assert plate_scale(Plate("+6", (0, 0, 0), 76.0), game.elapsed) == 1


# -- 4. a kickoff that ends a half -------------------------------------------------------------

def _before_kickoff(kicker: FootballTeamSide, how: str, period: int):
    other = B if kicker is A else A
    return {
        "field goal": _event(5, FG, other, 25.0, period=period, points_scored=3, scoring_team=kicker,
                             field_goal_distance=40.0),
        "extra point": _event(5, XP, kicker, 25.0, period=period, points_scored=1, scoring_team=kicker),
        "missed try": _event(5, XP, kicker, 25.0, period=period),
        "failed two": _event(5, TWO, kicker, 25.0, period=period, card_id="inside_run_rb"),
        "safety": _snap(5, RUN, other, 25.0, -9.0, points=2, scoring_team=other),
    }[how]


@pytest.mark.parametrize("next_ball", (A, B))
@pytest.mark.parametrize("kicker", (A, B))
@pytest.mark.parametrize("how", ("field goal", "extra point", "missed try", "failed two", "safety"))
@pytest.mark.parametrize("period", (1, 2))
def test_a_kickoff_that_ends_a_half_names_who_really_kicked(kicker, how, period, next_ball) -> None:
    receiver = B if kicker is A else A
    before = replace(_before_kickoff(kicker, how, period), period=period)
    kick = _event(6, KICKOFF, next_ball, 25.0, period=period + 1, gross_yards=60.0, return_yards=22.0)
    assert kicking_side(kick, before) is kicker
    names = {A: "OWLS", B: "HAWKS"}
    told = outcome(kick, before, "Owls", "Hawks")
    assert told.team == f"{names[kicker]} KICKS" and f"{names[receiver]} BALL" in told.notes
    assert told.detail.startswith(f"{names[kicker]} KICKS · {names[receiver]} BALL")
    line = play_line(kick, before)
    first = line.segments[0]
    assert (first.end > first.start) == (kicker is A)  # away from the kicker's own goal
    assert line.tip == absolute_spot(receiver, 22.0)
    # Returned for a touchdown as time ran out.
    score = replace(kick, points_scored=6, scoring_team=receiver, return_yards=100.0)
    assert kicking_side(score, before) is kicker and play_line(score, before).tip == attacking_goal(receiver)
    assert outcome(score, before, "Owls", "Hawks").team == names[receiver]


@pytest.mark.slow
def test_a_half_ending_kickoff_after_a_score_is_drawn_the_right_way() -> None:
    import random
    from tests.football_run_driver import new_controller, step

    controller, rng = new_controller(5), random.Random(5)
    events = ()
    while step(controller, rng):
        match = controller.state.match
        events = match.match_events if match is not None else ()
        found = [index for index in range(1, len(events)) if events[index].action is KICKOFF
                 and events[index].period != events[index - 1].period
                 and events[index - 1].scoring_team is not None]
        if found:
            break
    index = found[0]
    kick, before = events[index], events[index - 1]
    assert before.scoring_team is not None
    assert kicking_side(kick, before) is (
        before.possession if before.action in (XP, TWO) else before.scoring_team)
    assert kickoff_pending(match, index) is kicking_side(kick, before)
    assert snapshot_state(match, index).possession is kicking_side(kick, before)


# -- 5 and 6. nothing covers anything on the field ------------------------------------------------

@pytest.mark.parametrize("perk", (None, SHORTEST_PERK, LONGEST_PERK))
@pytest.mark.parametrize("rows", (2, 5, 8, 12))
def test_the_possession_changes_plate_keeps_off_the_drives_older_rows(rows: int, perk) -> None:
    pygame.font.init()
    geometry = field_geometry(FIELD_RECT)
    match = replace(perk_match(), possession=A, offense_field_position=42.0)
    buttons = (skip_button_rect(FIELD_RECT, SKIP_LABEL), pause_button_rect(FIELD_RECT, SKIP_LABEL))
    chart, spot = [], 25.0
    for _ in range(rows):  # down the field from the rival's own 25
        previous = _event(1, SCHEME, B, spot)
        spot += min(6.0, 60.0 / rows)
        chart.append(play_line(_snap(2, RUN, B, spot, min(6.0, 60.0 / rows)), previous))
    los_x = geometry.x_for(42.0)
    for name in ("downs", "interception", "fumble", "punt", "missed field goal"):
        event, text, color, _touchdown = results(B)[name]
        line = play_line(event, _event(1, SCHEME, B, spot))
        overlay = FieldOverlay(line=line, chart=tuple(chart), chart_mode=True, chart_slots=rows + 1,
                               plate=Plate(text, color, line.tip, perk=perk), buttons=buttons)
        rect = plate_rect(geometry, match, overlay, los_x, True)
        ys, spacing = chart_rows(geometry, rows + 1)
        old = [_chart_row_rect(geometry, row, y, spacing) for row, y in zip(chart, ys)]
        assert rect.collidelist(old) < 0, (name, rect)
        assert geometry.playing.contains(rect)
        assert rect.collidelist([_down_marker(geometry, los_x), down_tag_rect(geometry, match, buttons),
                                 *buttons]) < 0


def test_a_plate_on_a_full_chart_covers_as_little_as_it_can() -> None:
    pygame.font.init()
    from src.ui.football_match_plate import place_plate, plate_size

    playing = field_geometry(FIELD_RECT).playing
    rows = [pygame.Rect(playing.left, y, playing.width - (120 if y < 250 else 0), 14)
            for y in range(playing.top, playing.bottom, 16)]
    size = plate_size("TURNOVER ON DOWNS")
    rect = place_plate(size, playing.left + 200, 330, playing, [], rows)

    def covered(spot) -> int:
        return sum(spot.clip(row).width * spot.clip(row).height for row in rows)

    assert covered(rect) and rect.right > playing.right - 120  # over the shorter rows' ends
    assert covered(rect) < covered(place_plate(size, playing.left + 200, 330, playing, []))


@pytest.mark.parametrize("scheme", tuple(DefensiveSchemeAction))
def test_your_defense_never_covers_the_down_marker(scheme: DefensiveSchemeAction) -> None:
    pygame.font.init()
    geometry = field_geometry(FIELD_RECT)
    base = replace(perk_match(), possession=B, down=1, yards_to_go=10.0,
                   awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
                   current_drive_defensive_scheme=scheme)
    buttons = (skip_button_rect(FIELD_RECT, SKIP_DRIVE_LABEL), pause_button_rect(FIELD_RECT, SKIP_DRIVE_LABEL))
    for spot in range(0, 101):
        match = replace(base, offense_field_position=float(spot))
        tip = absolute_spot(B, spot)
        los_x = geometry.x_for(tip)
        tag, marker = scheme_tag_rect(geometry, match), _down_marker(geometry, los_x)
        assert tag is not None and geometry.playing.contains(tag), (spot, tag)
        assert not tag.colliderect(marker), (spot, tag, marker)
        ball = pygame.Rect(0, 0, 30, 16)
        ball.center = (los_x, geometry.ball_y)
        arrow = pygame.Rect(geometry.playing.left, geometry.lane_y - 9, geometry.playing.width, 18)
        for perk in (None, SHORTEST_PERK, LONGEST_PERK):
            plate = plate_rect(geometry, match, FieldOverlay(
                plate=Plate("INCOMPLETE", (0, 0, 0), tip, perk=perk), buttons=buttons), los_x, True)
            assert geometry.playing.contains(plate) and plate.collidelist((ball, arrow)) < 0, (spot, plate)
            parts = [tag, marker, plate, down_tag_rect(geometry, match, buttons), *buttons]
            for index, part in enumerate(parts):
                assert part.collidelist(parts[index + 1:]) < 0, (spot, perk, parts)


# -- redrawing ---------------------------------------------------------------------------------

@pytest.mark.slow
def test_a_drives_partial_frames_match_whole_ones_and_a_pause_draws_nothing(tmp_path: Path, monkeypatch) -> None:
    game = drive(tmp_path, (STICKS, MINE), (), (BIG, MOMENTUM), (MOMENTUM,), punt=False)
    monkeypatch.setattr(frame_clock, "now", lambda: game.now)
    monkeypatch.setattr(frame_clock, "visible", lambda: True)
    frame_clock.begin_frame()
    canvas, parts = game.draw(), 0
    end = game.now + 6_600
    while game.now < end:
        game.now += 20
        if frame_clock.frames_due(game.now):
            area = frame_clock.begin_motion(game.now)
            if area is None:
                frame_clock.begin_frame()
                canvas = game.draw()
            else:
                parts += 1
                canvas.set_clip(area)
                game.desktop.router.draw(canvas)
                canvas.set_clip(None)
        whole = game.draw()
        for rect in (FIELD_RECT, STRIP_RECT):
            assert pygame.image.tobytes(canvas.subsurface(rect), "RGB") == pygame.image.tobytes(
                whole.subsurface(rect), "RGB"), (end - game.now, rect)
    assert parts > 20

    game = drive(tmp_path / "paused", (STICKS,), (), ())
    next_play(game)
    game.key(pygame.K_p)
    game.draw()
    frame_clock.begin_frame()
    game.draw()
    assert not frame_clock.due(game.now + 60_000)
