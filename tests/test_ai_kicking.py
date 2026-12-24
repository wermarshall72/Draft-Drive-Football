"""Smarter AI kicking at the end of a half and in college overtime (plan step 16).

Every rule holds at every difficulty with no random draws, so each test runs
Easy, Standard, and Hard and checks the AI's decision stream did not move.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest

from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_enums import (
    FootballAwaitedAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import (
    AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY,
    AI_OVERTIME_FIELD_GOAL_CHANCE,
    AI_REAL_FIELD_GOAL_CHANCE,
    FootballAIDifficulty,
)
from src.engine.football_bonus_cards import bonus_card_required
from src.engine.football_kicking import (
    field_goal_distance_for_position,
    field_goal_success_probability_for_team,
)
from src.engine.football_match_flow import overtime_possession_number
from tests.test_coin_toss_overtime import _defend, _ot_sim
from tests.test_football_simulator import _match_state

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
FG = FootballFourthDownAction.FIELD_GOAL
GO = FootballFourthDownAction.GO_FOR_IT
PLAY = FootballAwaitedAction.OFFENSIVE_PLAY
FOURTH = FootballAwaitedAction.FOURTH_DOWN_DECISION
DIFFICULTIES = list(FootballAIDifficulty)

# Plays of 20-30 s (the week-6 hand): Inside Run 21, Screen Pass 23, Play-Action Pass 30.
WEEK_SIX_HAND = ("inside_run_rb", "short_pass_wr", "deep_pass_ol")
SHORT_HAND = ("outside_run_qb", "outside_run_wr", "inside_run_rb")  # 21-22 s
PASS_HAND = ("short_pass_wr", "deep_pass_ol", "deep_pass_qb")  # 23-32 s

# Field positions by try distance (distance = 100 - spot + 10).
SPOT_35_YARDS = 75.0  # 77% (reliable)
SPOT_60_YARDS = 50.0  # 39% (a real chance, not reliable)
SPOT_65_YARDS = 45.0  # 21%
SPOT_70_YARDS = 40.0  # 6% (no real chance)


def _hand(*card_ids: str) -> FootballDeckState:
    cards = tuple(FootballCardCopy(f"away:test:{card_id}", card_id) for card_id in card_ids)
    return FootballDeckState(cards, hand=cards)


def _state(*, down=1, clock=25, spot=SPOT_35_YARDS, period=2, score=(0, 0),
           hand=WEEK_SIX_HAND, fourth=False, yards_to_go=10.0, **overrides):
    """Team B (the AI) on offense; ``score`` is (Team A, Team B)."""
    return _match_state(
        possession=B, down=4 if fourth else down, yards_to_go=yards_to_go,
        offense_field_position=spot, game_clock_seconds=clock, period=period,
        team_a_score=score[0], team_b_score=score[1],
        awaited_action=FOURTH if fourth else PLAY,
        team_b_offense_deck=_hand(*hand), **overrides,
    )


def _decide(difficulty, state):
    ai = FootballAI(B, difficulty, 11)
    rng = ai._rng.getstate()
    kicks = ai.wants_early_field_goal(state)
    bonus = ai.choose_bonus_card(state) if state.awaited_action is PLAY else None
    action = ai.choose_action(state) if bonus is None or kicks else None
    if kicks or state.awaited_action is FOURTH or action is FG:
        assert ai._rng.getstate() == rng  # no random draws on these rules
    return action, kicks, bonus


def test_spot_constants_match_their_chances() -> None:
    def chance(spot):
        return field_goal_success_probability_for_team(
            _state(), B, field_goal_distance_for_position(spot))

    assert chance(SPOT_35_YARDS) >= AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY
    assert AI_OVERTIME_FIELD_GOAL_CHANCE <= chance(SPOT_60_YARDS) < AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY
    assert AI_REAL_FIELD_GOAL_CHANCE <= chance(SPOT_65_YARDS) < AI_OVERTIME_FIELD_GOAL_CHANCE
    assert chance(SPOT_70_YARDS) < AI_REAL_FIELD_GOAL_CHANCE


# -- the last-chance kick in regulation ------------------------------------------------


@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_week_six_case_kicks_with_25_seconds_and_plays_with_3_minutes(difficulty) -> None:
    down_one = dict(score=(10, 9), down=1)  # 2nd half, down 9-10, 1st and 10 at a 35-yard try
    assert _decide(difficulty, _state(clock=25, **down_one))[0] is FG
    assert isinstance(_decide(difficulty, _state(clock=180, **down_one))[0], OffensivePlayAction)
    # With only 21-22 s plays, 25 s is not the last snap: it plays on.
    assert isinstance(
        _decide(difficulty, _state(clock=25, hand=SHORT_HAND, **down_one))[0], OffensivePlayAction)


@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_the_two_minute_stop_is_not_a_last_chance(difficulty) -> None:
    # 2:10 left and a 24 s play: the snap stops at 2:00, so the half cannot end.
    assert isinstance(_decide(difficulty, _state(clock=130, score=(10, 9)))[0], OffensivePlayAction)
    assert isinstance(
        _decide(difficulty, _state(clock=130, period=1, score=(10, 9)))[0], OffensivePlayAction)
    # At 2:00 the next snap can run the clock out.
    assert _decide(difficulty, _state(clock=24, score=(10, 9)))[0] is FG


@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_a_long_real_chance_kick_ties_or_wins_but_not_when_leading(difficulty) -> None:
    for score in ((7, 7), (9, 7), (10, 7)):  # tied, down 2, down 3
        for down in (1, 2, 3):
            assert _decide(difficulty, _state(spot=SPOT_60_YARDS, score=score, down=down))[0] is FG
        assert _decide(difficulty, _state(spot=SPOT_65_YARDS, score=score, fourth=True))[0] is FG
    # No real chance: it plays on.
    assert isinstance(
        _decide(difficulty, _state(spot=SPOT_70_YARDS, score=(7, 7)))[0], OffensivePlayAction)
    # Leading: only a reliable kick.
    assert isinstance(
        _decide(difficulty, _state(spot=SPOT_60_YARDS, score=(7, 10)))[0], OffensivePlayAction)
    assert _decide(difficulty, _state(spot=SPOT_35_YARDS, score=(7, 10)))[0] is FG
    # Down more than 3: never the last-chance kick (it plays on).
    assert isinstance(
        _decide(difficulty, _state(spot=SPOT_35_YARDS, score=(14, 7)))[0], OffensivePlayAction)


@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_first_half_reliable_kick_on_any_down_at_any_score(difficulty) -> None:
    for score in ((0, 0), (21, 0), (0, 21)):
        for down in (1, 2, 3):
            assert _decide(difficulty, _state(period=1, score=score, down=down))[0] is FG
        assert _decide(difficulty, _state(period=1, score=score, fourth=True))[0] is FG
        assert isinstance(
            _decide(difficulty, _state(period=1, spot=SPOT_60_YARDS, score=score))[0],
            OffensivePlayAction,
        )


@pytest.mark.parametrize("difficulty", [FootballAIDifficulty.STANDARD, FootballAIDifficulty.HARD])
def test_trailing_by_more_than_3_late_goes_for_it_on_fourth_down(difficulty) -> None:
    # (Easy keeps its random 4th-down choice here.)
    assert _decide(difficulty, _state(score=(14, 7), fourth=True))[0] is GO


@pytest.mark.usefixtures("player_perks_on")
def test_hurry_up_captain_shortens_the_longest_pass_clock() -> None:
    ai = FootballAI(B, FootballAIDifficulty.STANDARD, 11)
    plain = _state(clock=25, hand=PASS_HAND, score=(10, 9))
    assert ai.wants_early_field_goal(plain)
    roster = plain.team_b
    qb = roster.players[next(p for p in roster.players if p.value == "QB")]
    captain = replace(roster, players={
        **roster.players, qb.position: replace(qb, player_type_id="qb_wr_boundary_captain")})
    # Every pass would take 8 s inside the final 3:00, so 25 s is not the last snap.
    assert not ai.wants_early_field_goal(replace(plain, team_b=captain))


@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_the_last_chance_kick_comes_before_any_bonus_card(difficulty) -> None:
    with_bonus = _state(score=(10, 9), hand=("offensive_draw", *WEEK_SIX_HAND))
    action, kicks, bonus = _decide(difficulty, with_bonus)
    assert kicks and bonus is None and action is FG
    bonus_only = _state(score=(10, 9), hand=("offensive_draw", "breather"))
    assert bonus_card_required(bonus_only, B)
    # An empty or bonus-only hand counts the basic run's 21 s: 25 s left is not the last snap.
    action, kicks, bonus = _decide(difficulty, bonus_only)
    assert not kicks and bonus is not None
    bonus_only = replace(bonus_only, game_clock_seconds=21)
    action, kicks, bonus = _decide(difficulty, bonus_only)
    assert kicks and bonus is None and action is FG


# -- overtime ------------------------------------------------------------------------------


def _ot_state(*, second: bool, score=(0, 0), down=4, spot=SPOT_35_YARDS, yards_to_go=10.0):
    """Team B (the AI) on offense in overtime round 1, first or second in the round."""
    sim = _ot_sim(A if second else B)
    _defend(sim)  # the drive's defense call
    state = replace(
        sim.state, possession=B, down=down, yards_to_go=yards_to_go,
        offense_field_position=spot, team_a_score=score[0], team_b_score=score[1],
        awaited_action=FOURTH if down == 4 else PLAY,
    )
    assert overtime_possession_number(state) == (2 if second else 1)
    return state


@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_overtime_first_team(difficulty) -> None:
    assert _decide(difficulty, _ot_state(second=False, yards_to_go=3.0))[0] is GO
    assert _decide(difficulty, _ot_state(second=False, yards_to_go=4.0))[0] is GO
    assert _decide(difficulty, _ot_state(second=False, yards_to_go=6.0))[0] is FG
    # Out of reliable range: go for it, never punt.
    assert _decide(difficulty, _ot_state(second=False, spot=SPOT_60_YARDS))[0] is GO
    assert _decide(difficulty, _ot_state(second=False, spot=SPOT_70_YARDS, yards_to_go=15.0))[0] is GO
    # No early kicks as the first team.
    assert not _decide(difficulty, _ot_state(second=False, down=3))[1]


@pytest.mark.slow
@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_overtime_second_team(difficulty) -> None:
    tied, down_two, down_five = (7, 7), (9, 7), (12, 7)
    # Tied: kick on 3rd down when reliable; not from a long way out.
    assert _decide(difficulty, _ot_state(second=True, score=tied, down=3))[0] is FG
    assert not _decide(difficulty, _ot_state(second=True, score=tied, down=3, spot=SPOT_60_YARDS))[1]
    assert not _decide(difficulty, _ot_state(second=True, score=tied, down=2))[1]
    assert _decide(difficulty, _ot_state(second=True, score=tied, spot=SPOT_60_YARDS))[0] is FG
    assert _decide(difficulty, _ot_state(second=True, score=tied, spot=SPOT_65_YARDS))[0] is GO
    # Down 2: kick on 4th at 30% or better, else go; no early kicks.
    assert _decide(difficulty, _ot_state(second=True, score=down_two, spot=SPOT_60_YARDS))[0] is FG
    assert _decide(difficulty, _ot_state(second=True, score=down_two, spot=SPOT_65_YARDS))[0] is GO
    assert not _decide(difficulty, _ot_state(second=True, score=down_two, down=3))[1]
    # Down 5: never kick.
    assert _decide(difficulty, _ot_state(second=True, score=down_five))[0] is GO
    assert not _decide(difficulty, _ot_state(second=True, score=down_five, down=3))[1]


# -- full games ---------------------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_ai_vs_ai_games_from_a_close_late_second_half_finish(difficulty) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from measure_football_balance import _play_out, missed_last_chance

    for seed in range(4):
        ais = (FootballAI(A, difficulty, seed), FootballAI(B, difficulty, seed + 100))
        state = _match_state(period=2, game_clock_seconds=90, random_seed=seed,
                             team_a_score=10, team_b_score=9, offense_field_position=60.0)
        final = _play_out(state, ais)
        assert final.status is FootballMatchStatus.COMPLETED
        assert missed_last_chance(final) is None


def test_the_ai_never_picks_a_bonus_copy_already_used_this_half(monkeypatch) -> None:
    # A bonus card that ran out the 1st half can be redealt for the 2nd yet still
    # count as used (the halftime reset is recorded before the bonus event); the
    # AI picks only playable copies, so it never plays one the engine rejects.
    import src.engine.football_bonus_cards as bonus_cards

    state = _state(clock=600, score=(0, 0), hand=("breather", "offensive_draw", *WEEK_SIX_HAND),
                   down=3)
    ai = FootballAI(B, FootballAIDifficulty.STANDARD, 11)
    assert ai.choose_bonus_card(state) is not None
    monkeypatch.setattr(bonus_cards, "used_bonus_copies", lambda *_: frozenset(
        card.copy_id for card in state.team_b_offense_deck.hand
        if card.card_id in ("breather", "offensive_draw")))
    assert ai.choose_bonus_card(state) is None
