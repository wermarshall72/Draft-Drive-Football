import random
from dataclasses import replace

import pytest

from src.engine.football import FootballCardCopy, FootballDeckState, FootballMatchState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_roster import (
    FootballCoach,
    FootballCoachAssignment,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_coaches import (
    COACH_PAIR_OFFERS,
    COACHES_BY_ID,
    DEFENSIVE_ACTIONS,
    DEFENSIVE_COACHES,
    DEFENSIVE_POSITIONS,
    OFFENSIVE_ACTIONS,
    OFFENSIVE_COACHES,
    OFFENSIVE_POSITIONS,
    FootballCoachPerkKind,
)
from src.engine.football_estimates import calculate_match_play_estimate, calculate_play_estimate
from src.engine.football_simulator import FootballMatchSimulator


class FixedRNG(random.Random):
    def __init__(
        self,
        rolls: tuple[float, ...] = (0.99,),
        uniforms: tuple[float, ...] = (),
    ) -> None:
        super().__init__(0)
        self.rolls = iter(rolls)
        self.uniforms = iter(uniforms)

    def random(self) -> float:
        return next(self.rolls, 0.99)

    def uniform(self, low: float, high: float) -> float:
        return next(self.uniforms, low)


def _roster(
    team_name: str,
    assignment: FootballCoachAssignment | None = None,
    *,
    power: float = 10.0,
) -> FootballRoster:
    return FootballRoster(
        team_name,
        {
            position: FootballPlayer(
                f"{team_name} {position.value}", position, power, 0.2, 1.0
            )
            for position in FootballPosition
        },
        FootballCoach(f"{team_name} Coach"),
        FootballSpecialTeams(),
        assignment,
    )


def _simulator(
    *,
    offense_assignment: FootballCoachAssignment | None = None,
    defense_assignment: FootballCoachAssignment | None = None,
    possession: FootballTeamSide = FootballTeamSide.TEAM_A,
    down: int = 1,
    yards_to_go: float = 10.0,
    field_position: float = 25.0,
    scheme: DefensiveSchemeAction = DefensiveSchemeAction.DEEP_PASS,
    rolls: tuple[float, ...] = (0.99,),
    uniforms: tuple[float, ...] = (),
    power: float = 10.0,
) -> FootballMatchSimulator:
    team_a = _roster(
        "Home",
        offense_assignment if possession is FootballTeamSide.TEAM_A else defense_assignment,
        power=power,
    )
    team_b = _roster(
        "Away",
        defense_assignment if possession is FootballTeamSide.TEAM_A else offense_assignment,
        power=power,
    )
    offense_deck = _test_deck(OffensivePlayAction, "home-offense")
    away_offense_deck = _test_deck(OffensivePlayAction, "away-offense")
    defense_deck = _test_deck(DefensiveSchemeAction, "away-defense")
    state = FootballMatchState(
        team_a=team_a,
        team_b=team_b,
        random_seed=11,
        team_a_score=0,
        team_b_score=0,
        possession=possession,
        down=down,
        yards_to_go=yards_to_go,
        offense_field_position=field_position,
        game_clock_seconds=900,
        period=1,
        awaited_action=(
            FootballAwaitedAction.FOURTH_DOWN_DECISION
            if down == 4
            else FootballAwaitedAction.DEFENSIVE_SCHEME
        ),
        current_drive_defensive_scheme=scheme if down == 4 else None,
        team_a_offense_deck=offense_deck,
        team_b_offense_deck=away_offense_deck,
        team_a_defense_deck=_test_deck(
            DefensiveSchemeAction,
            "home-defense",
        ),
        team_b_defense_deck=defense_deck,
    )
    simulator = FootballMatchSimulator(state)
    simulator.rng = FixedRNG(rolls, uniforms)
    if down != 4:
        simulator.select_defensive_scheme(scheme)
    return simulator


def _test_deck(
    action_type: type[OffensivePlayAction] | type[DefensiveSchemeAction],
    prefix: str,
) -> FootballDeckState:
    cards = tuple(
        FootballCardCopy(f"{prefix}:{action.value}:{copy_number}", action.value)
        for action in action_type
        for copy_number in range(8)
    )
    return FootballDeckState(owned=cards, hand=cards)


def _assignment(offense: str, defense: str = "balanced_defense") -> FootballCoachAssignment:
    return FootballCoachAssignment(offense, defense)


def test_catalog_is_complete_side_scoped_and_has_all_six_actions() -> None:
    assert len(OFFENSIVE_COACHES) == len(DEFENSIVE_COACHES) == 5
    assert len(COACH_PAIR_OFFERS) == 25
    for coach in OFFENSIVE_COACHES:
        assert set(coach.position_modifiers) == set(OFFENSIVE_POSITIONS)
        assert coach.actions == OFFENSIVE_ACTIONS
    for coach in DEFENSIVE_COACHES:
        assert set(coach.position_modifiers) == set(DEFENSIVE_POSITIONS)
        assert coach.actions == DEFENSIVE_ACTIONS


def test_specialists_distribute_position_modifiers_and_balanced_profiles_are_uniform() -> None:
    for coach in (*OFFENSIVE_COACHES[:4], *DEFENSIVE_COACHES[:4]):
        assert sorted(coach.position_modifiers.values()) == [-0.1, 0.0, 0.1, 0.2]
        assert coach.perk is not None
    for coach in (OFFENSIVE_COACHES[-1], DEFENSIVE_COACHES[-1]):
        assert set(coach.position_modifiers.values()) == {0.05}
        assert coach.perk is None


def test_approved_specialist_position_mappings_are_exact_and_evenly_distributed() -> None:
    expected_offense = {
        "ground_and_pound": {
            FootballPosition.O_LINE: 0.2,
            FootballPosition.RB: 0.1,
            FootballPosition.WR: -0.1,
            FootballPosition.QB: 0.0,
        },
        "option_spread": {
            FootballPosition.RB: 0.2,
            FootballPosition.WR: 0.1,
            FootballPosition.QB: -0.1,
            FootballPosition.O_LINE: 0.0,
        },
        "air_raid": {
            FootballPosition.WR: 0.2,
            FootballPosition.QB: 0.1,
            FootballPosition.O_LINE: -0.1,
            FootballPosition.RB: 0.0,
        },
        "pro_style": {
            FootballPosition.QB: 0.2,
            FootballPosition.O_LINE: 0.1,
            FootballPosition.RB: -0.1,
            FootballPosition.WR: 0.0,
        },
    }
    expected_defense = {
        "run_stop": {
            FootballPosition.D_LINE: 0.2,
            FootballPosition.LINEBACKERS: 0.1,
            FootballPosition.CORNERBACKS: -0.1,
            FootballPosition.SAFETIES: 0.0,
        },
        "pressure_blitz": {
            FootballPosition.LINEBACKERS: 0.2,
            FootballPosition.CORNERBACKS: 0.1,
            FootballPosition.SAFETIES: -0.1,
            FootballPosition.D_LINE: 0.0,
        },
        "coverage": {
            FootballPosition.CORNERBACKS: 0.2,
            FootballPosition.SAFETIES: 0.1,
            FootballPosition.D_LINE: -0.1,
            FootballPosition.LINEBACKERS: 0.0,
        },
        "ball_hawk": {
            FootballPosition.SAFETIES: 0.2,
            FootballPosition.D_LINE: 0.1,
            FootballPosition.LINEBACKERS: -0.1,
            FootballPosition.CORNERBACKS: 0.0,
        },
    }
    for coach_id, expected in expected_offense.items():
        assert COACHES_BY_ID[coach_id].position_modifiers == expected
    for coach_id, expected in expected_defense.items():
        assert COACHES_BY_ID[coach_id].position_modifiers == expected
    for positions, coaches in (
        (OFFENSIVE_POSITIONS, OFFENSIVE_COACHES[:-1]),
        (DEFENSIVE_POSITIONS, DEFENSIVE_COACHES[:-1]),
    ):
        for position in positions:
            assert sorted(
                coach.position_modifiers[position] for coach in coaches
            ) == [-0.1, 0.0, 0.1, 0.2]


def test_seeded_builder_generates_distinct_reproducible_pair_offers() -> None:
    from src.engine.football_team_builder import FootballTeamBuilder

    first = FootballTeamBuilder("First", 603)
    replay = FootballTeamBuilder("Replay", 603)
    other_seed = FootballTeamBuilder("Other", 604)

    assert first.coach_offer == replay.coach_offer
    assert first.coach_offer != other_seed.coach_offer
    assert len(first.coach_offer) == 3
    assert len(set(first.coach_offer)) == 3
    assert all(pair in COACH_PAIR_OFFERS for pair in first.coach_offer)


def test_modifier_calculation_is_additive_and_never_mutates_base_players() -> None:
    simulator = _simulator(
        offense_assignment=_assignment("ground_and_pound"),
        scheme=DefensiveSchemeAction.DEEP_PASS,
        power=50.0,
    )
    base_power = {
        position: player.power
        for position, player in simulator.state.team_a.players.items()
    }

    result_state = simulator.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    result = result_state.match_events[-1].play_result

    assert result is not None
    assert result.offense_power == pytest.approx(115.0)
    assert result.defense_power == pytest.approx(100.0)
    assert {
        position: player.power
        for position, player in result_state.team_a.players.items()
    } == base_power


def test_selected_defensive_scheme_uses_its_positions_even_on_play_mismatch() -> None:
    simulator = _simulator(
        defense_assignment=_assignment("balanced_offense", "run_stop"),
        scheme=DefensiveSchemeAction.RB_RUN,
    )

    result = simulator.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)
    play_result = result.match_events[-1].play_result

    assert play_result is not None
    assert play_result.defense_power == pytest.approx(23.0)


def test_matched_scheme_effect_is_applied_once_after_position_bonuses() -> None:
    simulator = _simulator(
        offense_assignment=_assignment("ground_and_pound"),
        scheme=DefensiveSchemeAction.RB_RUN,
    )

    result = simulator.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    play_result = result.match_events[-1].play_result

    assert play_result is not None
    assert play_result.offense_power == pytest.approx(23.0 * 0.96)
    assert play_result.defense_power == pytest.approx(20.0 * 1.12)


def test_ground_and_pound_first_run_bonus_applies_once_and_refreshes_next_drive() -> None:
    simulator = _simulator(
        offense_assignment=_assignment("ground_and_pound"),
        scheme=DefensiveSchemeAction.DEEP_PASS,
    )
    first = simulator.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    second = simulator.resolve_offensive_play(OffensivePlayAction.RB_RUN)

    first_result = first.match_events[-1].play_result
    second_result = second.match_events[-1].play_result
    assert first_result is not None and second_result is not None
    # +3 Ground and Pound on the first run; the second also repeats it (-1.5), and
    # its O-line and RB are a touch tired from the first (a few hundredths).
    assert first_result.yards_gained - second_result.yards_gained == pytest.approx(4.5, abs=0.05)
    assert first_result.perk_effects
    assert not second_result.perk_effects

    next_drive = replace(
        second,
        possession=FootballTeamSide.TEAM_A,
        down=1,
        yards_to_go=10.0,
        awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        current_drive_defensive_scheme=None,
    )
    simulator.state = next_drive
    simulator.select_defensive_scheme(DefensiveSchemeAction.DEEP_PASS)
    refreshed = simulator.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    assert refreshed.match_events[-1].play_result is not None
    assert refreshed.match_events[-1].play_result.perk_effects


def test_ground_and_pound_spends_first_run_attempt_on_turnover() -> None:
    simulator = _simulator(
        offense_assignment=_assignment("ground_and_pound"),
        scheme=DefensiveSchemeAction.DEEP_PASS,
        rolls=(0.0,),
    )

    turnover = simulator.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    result = turnover.match_events[-1].play_result

    assert result is not None and result.turnover
    assert any("attempt used" in effect for effect in result.perk_effects)


def test_ground_and_pound_triggers_only_on_first_rb_run_family_attempt() -> None:
    simulator = _simulator(
        offense_assignment=_assignment("ground_and_pound"),
        scheme=DefensiveSchemeAction.DEEP_PASS,
    )
    first = simulator.resolve_offensive_play(OffensivePlayAction.JET_SWEEP)
    result = simulator.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    assert first.match_events[-1].play_result is not None
    assert any(
        "Ground and Pound" in item
        for item in first.match_events[-1].play_result.perk_effects
    )
    assert result.match_events[-1].play_result is not None
    assert not result.match_events[-1].play_result.perk_effects

    other_run = _simulator(
        offense_assignment=_assignment("ground_and_pound"),
        scheme=DefensiveSchemeAction.DEEP_PASS,
    )
    result = other_run.resolve_offensive_play(OffensivePlayAction.JET_SWEEP)
    assert result.match_events[-1].play_result is not None
    assert any(
        "Ground and Pound" in item
        for item in result.match_events[-1].play_result.perk_effects
    )


@pytest.mark.parametrize(
    "possession",
    (FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B),
)
def test_match_estimate_matches_ground_and_pound_first_use_and_spent_state(
    possession: FootballTeamSide,
) -> None:
    simulator = _simulator(
        offense_assignment=_assignment("ground_and_pound"),
        possession=possession,
        scheme=DefensiveSchemeAction.DEEP_PASS,
        uniforms=(0.0, 0.0),
    )
    estimate = calculate_match_play_estimate(
        simulator.state,
        OffensivePlayAction.RB_RUN,
    )
    assert FootballCoachPerkKind.FIRST_RUN_YARDS in estimate.active_perks
    first = simulator.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    first_result = first.match_events[-1].play_result
    assert first_result is not None
    assert first_result.yards_gained == pytest.approx(estimate.yards_on_success)
    assert any("Ground and Pound: +3 yards" in item for item in first_result.perk_effects)

    next_estimate = calculate_match_play_estimate(
        simulator.state,
        OffensivePlayAction.RB_RUN,
    )
    assert FootballCoachPerkKind.FIRST_RUN_YARDS not in next_estimate.active_perks
    second = simulator.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    second_result = second.match_events[-1].play_result
    assert second_result is not None
    assert second_result.yards_gained == pytest.approx(
        next_estimate.yards_on_success
    )
    assert not second_result.perk_effects


@pytest.mark.parametrize(
    "possession",
    (FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B),
)
def test_match_estimate_and_resolution_include_defensive_run_stop(
    possession: FootballTeamSide,
) -> None:
    simulator = _simulator(
        defense_assignment=_assignment("balanced_offense", "run_stop"),
        possession=possession,
        scheme=DefensiveSchemeAction.RB_RUN,
        uniforms=(0.0,),
    )
    estimate = calculate_match_play_estimate(
        simulator.state,
        OffensivePlayAction.RB_RUN,
    )
    assert FootballCoachPerkKind.MATCHED_RUN_YARDS_REDUCTION in estimate.active_perks
    result_state = simulator.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    result = result_state.match_events[-1].play_result
    assert result is not None
    assert result.yards_gained == pytest.approx(estimate.yards_on_success)
    assert any("Run Stop" in item for item in result.perk_effects)


@pytest.mark.parametrize(
    ("defense_id", "perk_kind"),
    (
        ("coverage", FootballCoachPerkKind.MATCHED_PASS_INCOMPLETE_BONUS),
        ("pressure_blitz", FootballCoachPerkKind.MATCHED_PASS_INTERCEPTION_BONUS),
    ),
)
@pytest.mark.parametrize(
    "possession",
    (FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B),
)
def test_contextual_pass_estimate_matches_defensive_completion_and_turnover(
    defense_id: str,
    perk_kind: FootballCoachPerkKind,
    possession: FootballTeamSide,
) -> None:
    simulator = _simulator(
        defense_assignment=_assignment("balanced_offense", defense_id),
        possession=possession,
        scheme=DefensiveSchemeAction.DEEP_PASS,
    )
    state = simulator.state
    estimate = calculate_match_play_estimate(
        state,
        OffensivePlayAction.DEEP_PASS,
    )
    assert perk_kind in estimate.active_perks

    if perk_kind is FootballCoachPerkKind.MATCHED_PASS_INCOMPLETE_BONUS:
        roll = estimate.incomplete_probability / 2
    else:
        roll = estimate.incomplete_probability + (
            1.0 - estimate.incomplete_probability
        ) * estimate.turnover_probability / 2

    simulator.rng = FixedRNG((0.99, roll), (0.0,))  # no sack on the stopped pass, then the catch roll
    result_state = simulator.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)
    result = result_state.match_events[-1].play_result
    assert result is not None
    assert (
        result.incomplete
        if perk_kind is FootballCoachPerkKind.MATCHED_PASS_INCOMPLETE_BONUS
        else result.turnover
    )
    assert result.perk_effects


def test_conversion_estimates_apply_eligible_run_perks_but_not_first_down_perks() -> None:
    ground = _simulator(
        offense_assignment=_assignment("ground_and_pound"),
        scheme=DefensiveSchemeAction.GOAL_LINE_FRONT,
        uniforms=(0.0,),
    )
    ground_state = replace(
        ground.state,
        awaited_action=FootballAwaitedAction.CONVERSION,
        conversion_team=FootballTeamSide.TEAM_A,
        yards_to_go=2.0,
        offense_field_position=98.0,
    )
    ground = FootballMatchSimulator(ground_state)
    ground.rng = FixedRNG((0.99,), (0.0,))
    run_estimate = calculate_match_play_estimate(
        ground.state,
        OffensivePlayAction.RB_RUN,
        is_conversion=True,
    )
    assert FootballCoachPerkKind.FIRST_RUN_YARDS in run_estimate.active_perks
    run_result = ground.resolve_conversion(
        FootballConversionAction.TWO_POINT,
        OffensivePlayAction.RB_RUN,
    )
    run_event = next(
        event
        for event in run_result.match_events
        if event.action is FootballConversionAction.TWO_POINT
    )
    assert any("Ground and Pound: +3 yards" in item for item in run_event.perk_effects)

    pro_style = _simulator(
        offense_assignment=_assignment("pro_style"),
        scheme=DefensiveSchemeAction.DEEP_PASS,
        uniforms=(0.0,),
    )
    pro_state = replace(
        pro_style.state,
        awaited_action=FootballAwaitedAction.CONVERSION,
        conversion_team=FootballTeamSide.TEAM_A,
        yards_to_go=2.0,
        offense_field_position=98.0,
    )
    pro_style = FootballMatchSimulator(pro_state)
    pro_style.rng = FixedRNG((0.99,), (0.0,))
    pass_estimate = calculate_match_play_estimate(
        pro_style.state,
        OffensivePlayAction.SCREEN_PASS,
        is_conversion=True,
    )
    assert (
        FootballCoachPerkKind.FIRST_DOWN_PASS_YARDS
        not in pass_estimate.active_perks
    )
    pass_result = pro_style.resolve_conversion(
        FootballConversionAction.TWO_POINT,
        OffensivePlayAction.SCREEN_PASS,
    )
    pass_event = next(
        event
        for event in pass_result.match_events
        if event.action is FootballConversionAction.TWO_POINT
    )
    assert not any("Pro Style" in item for item in pass_event.perk_effects)


def test_air_raid_first_completed_pass_skips_incomplete_and_applies_once() -> None:
    simulator = _simulator(
        offense_assignment=_assignment("air_raid"),
        scheme=DefensiveSchemeAction.RB_RUN,
        rolls=(0.0, 0.99, 0.99, 0.99),
    )
    incomplete = simulator.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)
    completed = simulator.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)

    incomplete_result = incomplete.match_events[-1].play_result
    completed_result = completed.match_events[-1].play_result
    assert incomplete_result is not None and incomplete_result.incomplete
    assert not incomplete_result.perk_effects
    assert completed_result is not None and not completed_result.turnover
    assert completed_result.perk_effects
    assert completed_result.yards_gained > 3.0
    next_completed = simulator.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)
    assert next_completed.match_events[-1].play_result is not None
    assert not next_completed.match_events[-1].play_result.perk_effects


def test_pro_style_first_down_pass_and_option_spread_fourth_down_perk() -> None:
    pro_style = _simulator(
        offense_assignment=_assignment("pro_style"),
        scheme=DefensiveSchemeAction.RB_RUN,
        yards_to_go=1.0,
    )
    first_pass = pro_style.resolve_offensive_play(OffensivePlayAction.SCREEN_PASS)
    second_pass = pro_style.resolve_offensive_play(OffensivePlayAction.SCREEN_PASS)
    assert first_pass.match_events[-1].play_result is not None
    assert second_pass.match_events[-1].play_result is not None
    assert first_pass.match_events[-1].play_result.perk_effects
    assert second_pass.match_events[-1].play_result.perk_effects

    assert COACHES_BY_ID["option_spread"].perk is not None
    option = _simulator(
        offense_assignment=_assignment("option_spread"),
        down=4,
        yards_to_go=15.0,
        uniforms=(10.5,),
    )
    option_state = option.resolve_fourth_down(
        FootballFourthDownAction.GO_FOR_IT
    )
    assert option_state.awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY
    assert option_state.match_events[-1].action is FootballFourthDownAction.GO_FOR_IT
    assert not option_state.match_events[-1].perk_effects
    played = option.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    assert played.match_events[-1].play_result is not None
    result = played.match_events[-1].play_result
    assert result is not None
    state = option_state
    estimate = calculate_match_play_estimate(
        state,
        OffensivePlayAction.RB_RUN,
    )
    assert result.yards_gained == pytest.approx(
        estimate.yards_on_success + 10.5
    )
    assert result.perk_effects == (
        "Option / Spread: +1 yard on a fourth-down play",
    )
    assert played.possession is FootballTeamSide.TEAM_A


@pytest.mark.parametrize(
    ("play", "rolls", "uniforms", "expected_yards", "eligible"),
    [
        (OffensivePlayAction.RB_RUN, (0.99,), (9.0,), 15.0, True),
        (OffensivePlayAction.SCREEN_PASS, (0.99,), (7.0,), 15.0, True),
        (OffensivePlayAction.SCREEN_PASS, (0.0,), (7.0,), 0.0, False),
        (OffensivePlayAction.DEEP_PASS, (0.99, 0.35), (9.0,), 0.0, False),  # no sack, incomplete
        (OffensivePlayAction.RB_RUN, (0.0,), (9.0,), 0.0, False),
    ],
)
def test_option_spread_bonus_only_applies_to_non_turnover_fourth_down_plays(
    play: OffensivePlayAction,
    rolls: tuple[float, ...],
    uniforms: tuple[float, ...],
    expected_yards: float,
    eligible: bool,
) -> None:
    simulator = _simulator(
        offense_assignment=_assignment("option_spread"),
        down=4,
        yards_to_go=15.0,
        scheme=DefensiveSchemeAction.DEEP_PASS,
        rolls=rolls,
        uniforms=uniforms,
    )
    simulator.resolve_fourth_down(FootballFourthDownAction.GO_FOR_IT)
    before_play = simulator.state
    result_state = simulator.resolve_offensive_play(play)
    result = result_state.match_events[-1].play_result
    assert result is not None
    if eligible:
        state = before_play
        scheme = state.current_drive_defensive_scheme
        assert scheme is not None
        estimate = calculate_play_estimate(
            state.team_a,
            state.team_b,
            play,
            scheme,
        )
        assert result.yards_gained == pytest.approx(
            estimate.yards_on_success + uniforms[0] + 1.0
        )
    else:
        assert result.yards_gained == pytest.approx(expected_yards)
    assert bool(result.perk_effects) is eligible


def test_option_spread_fourth_down_bonus_applies_for_either_team_and_can_score() -> None:
    away = _simulator(
        offense_assignment=_assignment("option_spread"),
        possession=FootballTeamSide.TEAM_B,
        down=4,
        yards_to_go=1.0,
        field_position=99.0,
        scheme=DefensiveSchemeAction.RB_RUN,
        uniforms=(-2.0,),
    )
    away.resolve_fourth_down(FootballFourthDownAction.GO_FOR_IT)
    scored = away.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    assert scored.team_b_score == 6
    assert scored.awaited_action is FootballAwaitedAction.CONVERSION
    assert scored.match_events[-1].play_result is not None
    assert scored.match_events[-1].play_result.perk_effects

    no_perk = _simulator(
        down=4,
        yards_to_go=15.0,
        scheme=DefensiveSchemeAction.DEEP_PASS,
        uniforms=(7.0,),
    )
    no_perk.resolve_fourth_down(FootballFourthDownAction.GO_FOR_IT)
    failed = no_perk.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    assert failed.match_events[-1].play_result is not None
    assert failed.match_events[-1].play_result.yards_gained == pytest.approx(13.05)  # 5.8 + 0.25 open + 7
    assert failed.match_events[-1].play_result.turnover_on_downs


def test_run_stop_pressure_coverage_and_ball_hawk_perks_have_matching_triggers() -> None:
    run_stop = _simulator(
        defense_assignment=_assignment("balanced_offense", "run_stop"),
        scheme=DefensiveSchemeAction.RB_RUN,
    )
    stopped = run_stop.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    assert stopped.match_events[-1].play_result is not None
    assert stopped.match_events[-1].play_result.perk_effects

    wrong_play = _simulator(
        defense_assignment=_assignment("balanced_offense", "run_stop"),
        scheme=DefensiveSchemeAction.RB_RUN,
    )
    not_stopped = wrong_play.resolve_offensive_play(OffensivePlayAction.SCREEN_PASS)
    assert not_stopped.match_events[-1].play_result is not None
    assert not not_stopped.match_events[-1].play_result.perk_effects

    wrong_scheme = _simulator(
        defense_assignment=_assignment("balanced_offense", "run_stop"),
        scheme=DefensiveSchemeAction.DEEP_PASS,
    )
    not_matched = wrong_scheme.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    assert not_matched.match_events[-1].play_result is not None
    assert not not_matched.match_events[-1].play_result.perk_effects

    pressure = _simulator(
        defense_assignment=_assignment("balanced_offense", "pressure_blitz"),
        scheme=DefensiveSchemeAction.DEEP_PASS,
        rolls=(0.99, 0.57),  # no sack, then inside the interception band of a stopped Deep pass
    )
    intercepted = pressure.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)
    assert intercepted.match_events[-1].play_result is not None
    assert intercepted.match_events[-1].play_result.turnover
    assert intercepted.match_events[-1].play_result.perk_effects

    coverage = _simulator(
        defense_assignment=_assignment("balanced_offense", "coverage"),
        scheme=DefensiveSchemeAction.DEEP_PASS,
        rolls=(0.99, 0.36),  # no sack, then incomplete
    )
    incomplete = coverage.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)
    assert incomplete.match_events[-1].play_result is not None
    assert incomplete.match_events[-1].play_result.incomplete
    assert incomplete.match_events[-1].play_result.perk_effects

    ball_hawk = _simulator(
        defense_assignment=_assignment("balanced_offense", "ball_hawk"),
        scheme=DefensiveSchemeAction.DEEP_PASS,
        rolls=(0.99, 0.56),  # no sack, then intercepted
    )
    returned = ball_hawk.resolve_offensive_play(OffensivePlayAction.DEEP_PASS)
    assert returned.possession is FootballTeamSide.TEAM_B
    assert returned.offense_field_position == pytest.approx(85.0)
    assert returned.match_events[-1].play_result is not None
    assert returned.match_events[-1].play_result.perk_effects


def test_ai_generates_a_reproducible_coach_pair_used_by_the_roster() -> None:
    first = FootballAI(FootballTeamSide.TEAM_B, FootballAIDifficulty.STANDARD, 72)
    replay = FootballAI(FootballTeamSide.TEAM_B, FootballAIDifficulty.STANDARD, 72)

    first_roster = first.generate_opponent_roster()
    replay_roster = replay.generate_opponent_roster()

    assert first_roster == replay_roster
    assert first_roster.coach_assignment is not None
    offense_id = first_roster.coach_assignment.offensive_coach_id
    defense_id = first_roster.coach_assignment.defensive_coach_id
    assert COACHES_BY_ID[offense_id].side.value == "offense"
    assert COACHES_BY_ID[defense_id].side.value == "defense"

    state = FootballMatchState(
        team_a=_roster("Human"),
        team_b=first_roster,
        random_seed=2,
        team_a_score=0,
        team_b_score=0,
        possession=FootballTeamSide.TEAM_B,
        down=1,
        yards_to_go=10.0,
        offense_field_position=25.0,
        game_clock_seconds=900,
        period=1,
        awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        team_a_offense_deck=_test_deck(OffensivePlayAction, "human-offense"),
        team_a_defense_deck=_test_deck(DefensiveSchemeAction, "human-defense"),
        team_b_offense_deck=_test_deck(OffensivePlayAction, "ai-offense"),
        team_b_defense_deck=_test_deck(DefensiveSchemeAction, "ai-defense"),
    )
    simulator = FootballMatchSimulator(state)
    simulator.rng = FixedRNG()
    simulator.select_defensive_scheme(DefensiveSchemeAction.RB_RUN)
    from src.engine.football_perk_context import estimate_perk_inputs
    from src.engine.football_player_catalog import player_contribution_modifier

    perks = estimate_perk_inputs(
        simulator.state, FootballTeamSide.TEAM_B, OffensivePlayAction.RB_RUN, DefensiveSchemeAction.RB_RUN,
    )
    result = simulator.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    play_result = result.match_events[-1].play_result
    offense_profile = COACHES_BY_ID[offense_id]
    contributors = tuple(
        first_roster.players[position] for position in (FootballPosition.O_LINE, FootballPosition.RB)
    )
    assert play_result is not None
    # The roster's coach modifiers (plus any partnership and flat perk power) set the power.
    assert play_result.offense_power == pytest.approx(
        sum(
            (player.power + perks.power_delta("offense", player.position))
            * player_contribution_modifier(
                player, contributors, offense_profile.position_modifiers[player.position]
            )
            for player in contributors
        )
        * (0.96 if perks.counter is None else 1.0)
    )


def test_balanced_pair_combines_all_eight_position_bonuses() -> None:
    pair = next(
        pair
        for pair in COACH_PAIR_OFFERS
        if pair.offense.coach_id == "balanced_offense"
        and pair.defense.coach_id == "balanced_defense"
    )
    assert set(pair.offense.position_modifiers.values()) == {0.05}
    assert set(pair.defense.position_modifiers.values()) == {0.05}


def test_coach_perk_definitions_include_trigger_effect_duration_and_reset() -> None:
    for coach in (*OFFENSIVE_COACHES[:-1], *DEFENSIVE_COACHES[:-1]):
        assert coach.perk is not None
        assert coach.perk.trigger.strip()
        assert coach.perk.effect.strip()
        assert coach.perk.duration.strip()
        assert coach.perk.reset.strip()
        assert isinstance(coach.perk.kind, FootballCoachPerkKind)
