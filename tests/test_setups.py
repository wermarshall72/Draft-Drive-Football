"""Strategy build step 3 (docs/strategy-proposal.md §5): plays that set each other up.

Five setups from the previous snap of the drive and an uncapped repeat penalty,
all inside the play estimate, so YDS LIVE shows them and nothing else does.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_setups import (
    REPEAT_YARDS,
    SETUP_RULES,
    set_up_families,
    setup_effect,
)
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
    calculate_play_estimate,
    current_drive_events,
    defense_call_weights,
)
from src.engine.football_fatigue import team_energy

from test_football_simulator import SequenceRNG, _roster, _sim_with_scheme

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
F = FootballCardFamily
D = DefensiveSchemeAction
P = OffensivePlayAction


def _after(plays: tuple[P, ...], scheme: D = D.SCREEN_PASS, *, power: float = 40.0):
    """A drive after ``plays`` (a strong offense, so it keeps its downs)."""
    sim = _sim_with_scheme(
        scheme=scheme, rng=SequenceRNG((0.99,) * 100, (0.0,) * 100),
        team_a=_roster("Home", power=power),
    )
    for play in plays:
        sim.resolve_offensive_play(play)
    return sim


def _without_setup(state, play: P, *, scheme: D | None = None, rested: bool = False,
                   conversion: bool = False):
    """The same moment (same players' energy, down and distance) with the drive's
    earlier snaps forgotten, so only the setup differs. Test rosters carry no perks
    or coach upgrades."""
    defense = None if rested else team_energy(state, B)
    return calculate_play_estimate(
        state.team_a, state.team_b, play, scheme or state.current_drive_defensive_scheme,
        offense_energy=team_energy(state, A), defense_energy=defense, down=state.down,
        is_conversion=conversion,
    )


def test_the_five_setups_and_the_repeat() -> None:
    assert [rule.name for rule in SETUP_RULES] == [
        "run_to_play_action", "play_action_to_deep", "deep_to_screen",
        "outside_to_inside", "inside_to_outside",
    ]
    assert REPEAT_YARDS == 1.5
    # Every family both sets up and is set up.
    assert set().union(*(rule.sources for rule in SETUP_RULES)) == set(F)
    assert set().union(*(rule.targets for rule in SETUP_RULES)) == set(F)


@pytest.mark.parametrize(
    ("first", "then", "yards", "incomplete", "breakaway"),
    [
        (P.RB_RUN, P.PA_PASS, 2.0, -0.08, 1.0),
        (P.TOSS_RUN, P.PA_PASS, 2.0, -0.08, 1.0),
        (P.READ_OPTION, P.PA_PASS, 2.0, -0.08, 1.0),
        (P.PA_PASS, P.DEEP_PASS, 0.0, -0.08, 1.5),
        (P.DEEP_PASS, P.SCREEN_PASS, 2.0, 0.0, 2.0),
        (P.TOSS_RUN, P.RB_RUN, 1.5, 0.0, 1.0),
        (P.SCREEN_PASS, P.RB_RUN, 1.5, 0.0, 1.0),
        (P.RB_RUN, P.TOSS_RUN, 1.5, 0.0, 1.0),
        (P.RB_RUN, P.READ_OPTION, 1.5, 0.0, 1.0),
    ],
)
def test_a_setup_changes_the_next_estimate(
    first: P, then: P, yards: float, incomplete: float, breakaway: float,
) -> None:
    state = _after((first,), D.SHORT_PASS).state
    set_up = calculate_match_play_estimate(state, then)
    plain = _without_setup(state, then)
    assert set_up.yards_on_success - plain.yards_on_success == pytest.approx(yards)
    if then in (P.PA_PASS, P.DEEP_PASS, P.SCREEN_PASS):
        assert set_up.incomplete_probability - plain.incomplete_probability == pytest.approx(incomplete)
    assert set_up.breakaway_scale == breakaway
    assert set_up.big_play_chances()[1] == pytest.approx(
        min(1.0, plain.big_play_chances()[1] * breakaway)
    )


def test_unrelated_pairs_and_the_first_snap_get_nothing() -> None:
    assert setup_effect((), P.PA_PASS).yards == 0.0
    sim = _after((P.SCREEN_PASS,))
    effect = setup_effect(current_drive_events(sim.state, A), P.PA_PASS)
    assert effect.rule is None and effect.yards == 0.0 and effect.repeats == 0


def test_only_the_previous_snap_counts() -> None:
    sim = _after((P.RB_RUN, P.SCREEN_PASS))  # the run is two snaps back
    effect = setup_effect(current_drive_events(sim.state, A), P.PA_PASS)
    assert effect.rule is None


def test_the_repeat_penalty_grows_without_a_cap() -> None:
    for count, expected in ((1, -1.5), (2, -3.0), (3, -4.5), (4, -6.0)):
        sim = _after((P.DEEP_PASS,) * count)
        effect = setup_effect(current_drive_events(sim.state, A), P.FADE_ROUTE)
        assert effect.repeats == count and effect.yards == pytest.approx(expected)
    # A different family breaks the streak.
    sim = _after((P.DEEP_PASS, P.DEEP_PASS, P.SCREEN_PASS, P.DEEP_PASS))
    assert setup_effect(current_drive_events(sim.state, A), P.DEEP_PASS).repeats == 1


def test_basic_cards_still_repeat_until_step_5() -> None:
    sim = _after((P.RB_RUN,))
    assert setup_effect(current_drive_events(sim.state, A), P.RB_RUN).yards == -1.5


def test_setups_end_with_the_drive() -> None:
    sim = _after((P.RB_RUN,))
    next_drive = replace(
        sim.state, awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        current_drive_defensive_scheme=None,
    )
    assert current_drive_events(next_drive, A) == ()


def test_setups_are_in_yds_live_and_never_depend_on_the_call() -> None:
    state = _after((P.RB_RUN,)).state
    # Every plain call (a step 22D call's own power would move the yards too).
    for scheme in (scheme for scheme in D if DEFENSIVE_SCHEME_CATALOG[scheme.value].effect is None):
        delta = (
            calculate_match_play_estimate(state, P.PA_PASS, scheme=scheme).yards_on_success
            - _without_setup(state, P.PA_PASS, scheme=scheme).yards_on_success
        )
        assert delta == pytest.approx(2.0)
    blind = calculate_blind_play_estimate(state, P.PA_PASS)
    plain_blind = sum(
        weight * _without_setup(state, P.PA_PASS, scheme=scheme, rested=True).yards_on_success
        for scheme, weight in defense_call_weights(state, B)
    )
    assert blind.yards_on_success - plain_blind == pytest.approx(2.0)


def test_two_point_tries_take_no_setup() -> None:
    sim = _after((P.RB_RUN,))
    state = replace(
        sim.state, awaited_action=FootballAwaitedAction.CONVERSION, conversion_team=A,
        offense_field_position=98.0, yards_to_go=2.0,
    )
    with_history = calculate_match_play_estimate(state, P.PA_PASS, is_conversion=True)
    plain = _without_setup(state, P.PA_PASS, conversion=True)
    assert with_history.yards_on_success == pytest.approx(plain.yards_on_success)
    assert with_history.breakaway_scale == 1.0


def test_resolution_uses_the_setup() -> None:
    sim = _after((P.RB_RUN,), power=10.0)
    before = sim.state.offense_field_position
    after = sim.resolve_offensive_play(P.PA_PASS)
    # base 8.0 + 0.5 open + 2 setup, every roll at the centre; the O-line ran the
    # first snap, so it plays a bar down (a tenth of a yard at this power).
    gained = after.match_events[-1].play_result.yards_gained
    assert gained == pytest.approx(10.4, abs=0.05)
    assert after.offense_field_position == pytest.approx(before + gained)


# -- the AI --------------------------------------------------------------------------------


def test_standard_offense_leans_toward_a_set_up_play() -> None:
    sim = _sim_with_scheme(
        scheme=D.SCREEN_PASS, rng=SequenceRNG((0.99,) * 10, (0.0,) * 10), possession=B,
    )
    sim.resolve_offensive_play(P.RB_RUN)
    ai = FootballAI(B, FootballAIDifficulty.STANDARD, 1)
    assert ai._setup_play_bonus(sim.state, P.PA_PASS) == pytest.approx(0.35 * (2.0 + 0.64))
    assert ai._setup_play_bonus(sim.state, P.RB_RUN) == pytest.approx(0.35 * -1.5)
    assert ai._setup_play_bonus(sim.state, P.DEEP_PASS) == 0.0


def test_hard_defense_reads_the_chain() -> None:
    from src.engine.football_ai_settings import HABIT_WEIGHTS, HARD_CHAIN_GUESS
    from src.engine.football_habits import blend_guess, habit_shares, recent_families

    sim = _after((P.RB_RUN,), D.DEEP_PASS)
    chained = set_up_families(current_drive_events(sim.state, A))
    assert chained == {F.PA_PASS, F.TOSS_RUN, F.OPTION}
    hard = FootballAI(B, FootballAIDifficulty.HARD, 1)
    situation = {family: hard._situation_score(sim.state, family) for family in F}
    habits = habit_shares(recent_families(sim.state.match_events, A))
    expected = blend_guess(
        situation, habits, HABIT_WEIGHTS[FootballAIDifficulty.HARD],
        bonus={family: HARD_CHAIN_GUESS / 3 for family in chained},
    )
    assert hard.offense_guess(sim.state) == pytest.approx(expected)
    # Standard does not read chains.
    standard = FootballAI(B, FootballAIDifficulty.STANDARD, 1)
    assert standard.offense_guess(sim.state) == pytest.approx(
        blend_guess(situation, habits, HABIT_WEIGHTS[FootballAIDifficulty.STANDARD])
    )
