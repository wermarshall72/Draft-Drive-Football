from dataclasses import replace

import pytest

from tests.football_run_driver import hire, receive_opening_kickoff

from src.engine.football import (
    FootballCardCopy,
    FootballDeckState,
    FootballMatchResult,
    FootballMatchState,
)
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAutomaticAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballMatchStatus,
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
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_controller import FootballGameController
from src.engine.football_run_state import FootballRunPhase
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import (
    COACH_UPGRADE_CATALOG,
    PLAYER_UPGRADE_CATALOG,
    TEAM_CATALOG,
)
from src.engine.football_shop_models import (
    ACTION_POINT_BUDGET,
    FootballByeWeek,
    FootballShopRarity,
    FootballShopSection,
)
from src.engine.football_clock import adjusted_offensive_play_clock_seconds
from src.engine.football_estimates import calculate_match_play_estimate, calculate_play_estimate
from src.engine.football_kicking import (
    blocked_kick_probability,
    field_goal_distance_for_position,
    field_goal_success_probability,
    field_goal_success_probability_for_team,
)
from src.engine.football_matchup import calculate_matchup_power
from src.engine.football_rules import (
    coach_stamina_bonus,
    effective_player_stamina,
    FIELD_GOAL_BLOCK_CHANCE,
)
from src.engine.football_simulator import FootballMatchSimulator
from src.engine.football_fatigue import power_kept
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER


def _roster(
    name: str,
    *,
    power: float = 10.0,
    big_play: float = 0.06,
    stamina: float = 0.75,
    coach_assignment: FootballCoachAssignment | None = None,
) -> FootballRoster:
    players = {
        position: FootballPlayer(
            name=f"{name} {position.value}",
            position=position,
            power=power,
            big_play=big_play,
            stamina=stamina,
        )
        for position in FootballPosition
    }
    return FootballRoster(
        name,
        players,
        FootballCoach(f"{name} Coach"),
        FootballSpecialTeams(f"{name} Special Teams"),
        coach_assignment,
    )


def _effect(
    upgrade_id: str,
    kind: FootballCoachUpgradeKind,
    magnitude: float,
    family: FootballCardFamily | None = None,
) -> FootballCoachUpgradeEffect:
    return FootballCoachUpgradeEffect(upgrade_id, kind, magnitude, family)


def _match_state(**overrides) -> FootballMatchState:
    values = {
        "team_a": _roster("Human"),
        "team_b": _roster("AI"),
        "random_seed": 71,
        "team_a_score": 0,
        "team_b_score": 0,
        "possession": FootballTeamSide.TEAM_A,
        "down": 1,
        "yards_to_go": 10.0,
        "offense_field_position": 30.0,
        "game_clock_seconds": 900,
        "period": 1,
        "awaited_action": FootballAwaitedAction.DEFENSIVE_SCHEME,
    }
    values.update(overrides)
    return FootballMatchState(**values)


def _coach_card(card_id: str):
    return next(card for card in TEAM_CATALOG if card.card_id == card_id)


def test_catalog_is_typed_unique_and_includes_required_rarity_and_costs() -> None:
    C, U, R, V = (FootballShopRarity.COMMON, FootballShopRarity.UNCOMMON,
                  FootballShopRarity.RARE, FootballShopRarity.VERY_RARE)
    expected = {
        **dict.fromkeys(("two_minute_drill", "front_seven_film", "fourth_quarter_conditioning",
                         "iron_lungs", "go_for_it_coach", "special_teams_coach", "ground_game",
                         "air_show", "run_stuffers", "pass_blanket"), (C, 3)),
        **dict.fromkeys(("halftime_adjustments", "tempo_install", "vertical_threat",
                         "ball_security_clinic", "balanced_attack", "keep_the_chains",
                         "small_playbook", "open_field", "bombs_away", "run_it_back",
                         "star_treatment", "card_counter", "run_blitz", "pass_rush", "film_loop",
                         "disguise", "takeaway_spark", "empty_hands"), (U, 3)),
        **dict.fromkeys(("next_man_up", "deep_rotation", "multiple_looks", "identity_offense",
                         "identity_defense", "war_chest", "win_streak", "heavy_legs",
                         "bend_dont_break"), (R, 4)),
        "coach_of_the_year": (V, 6),
    }
    assert len(expected) == 38
    assert {card.card_id for card in COACH_UPGRADE_CATALOG} == set(expected)
    assert len({card.name for card in COACH_UPGRADE_CATALOG}) == len(expected)
    assert all(
        card.section is FootballShopSection.TEAM
        and card.coach_upgrade_effect is not None
        and card.name.strip()
        and card.description.strip()
        and (card.rarity, card.cost) == expected[card.card_id]
        for card in COACH_UPGRADE_CATALOG
    )
    bye_week = _coach_card("bye_week")  # a one-time team card, not a coach
    assert (bye_week.rarity, bye_week.cost) == (V, 6)
    assert bye_week.is_bye_week and bye_week.coach_upgrade_effect is None


def test_named_coach_upgrade_is_run_unique_across_rerolls_and_shop_visits() -> None:
    card = _coach_card("two_minute_drill")
    shop = FootballShop(
        _roster("Shop"),
        19,
        game_number=4,
        catalogs={FootballShopSection.TEAM: (card,)},
    )
    assert shop.state.section(FootballShopSection.TEAM).slots[0].card == card

    before_ap = shop.remaining_ap
    shop.buy_card(FootballShopSection.TEAM, card.card_id)
    assert shop.remaining_ap == before_ap - card.cost
    assert shop.state.owned_coach_upgrades == (card,)
    with pytest.raises(ValueError, match="already been purchased"):
        shop.buy_card(FootballShopSection.TEAM, card.card_id)

    shop.move_to_next_day()
    assert shop.state.section(FootballShopSection.TEAM).slots[0].card is None
    shop.finish()
    next_visit = shop.open_next_visit(5)
    assert next_visit.section(FootballShopSection.TEAM).slots[0].card is None
    assert next_visit.owned_coach_upgrades == (card,)


@pytest.mark.parametrize(("game_number", "offered"), ((10, True), (11, False), (13, False)))
def test_bye_week_is_never_offered_in_a_playoff_shop(game_number: int, offered: bool) -> None:
    shop = FootballShop(
        _roster("Shop"),
        22,
        game_number=game_number,
        catalogs={FootballShopSection.TEAM: (_coach_card("bye_week"),)},
    )
    section = shop.state.section(FootballShopSection.TEAM)
    assert (section.slots[0].card is not None) is offered


def test_bye_week_shop_purchase_is_atomic_and_preserves_run_assets() -> None:
    bye_week = _coach_card("bye_week")
    shop = FootballShop(
        _roster("Shop", stamina=0.75),
        23,
        game_number=6,  # Bye Week is Very Rare: from the shop before week 7
        catalogs={FootballShopSection.TEAM: (PLAYER_UPGRADE_CATALOG[0], bye_week)},
    )
    player_upgrade = shop.offer[0]
    shop.buy_upgrade(player_upgrade)
    play_card = next(
        slot.card
        for slot in shop.state.section(FootballShopSection.PLAYBOOK).slots
        if slot.card is not None and slot.card.football_card is not None
    )
    assert play_card is not None
    shop.buy_card(FootballShopSection.PLAYBOOK, play_card.card_id)
    roster_before = shop.roster
    offense_deck_before = shop.offensive_deck
    defense_deck_before = shop.defensive_deck
    player_history_before = shop.purchased_upgrades

    shop.finish()
    shop.open_next_visit(7)
    remaining_before_bye = shop.remaining_ap
    shop.buy_card(FootballShopSection.TEAM, bye_week.card_id)
    # Buying it no longer ends the visit: the rest of the AP stays spendable.
    assert not shop.finished
    assert shop.remaining_ap == remaining_before_bye - bye_week.cost
    assert shop.state.owned_coach_upgrades == ()  # it takes no coach spot
    assert shop.state.bye_week is FootballByeWeek.PENDING
    shop.move_to_next_day()
    saved = shop.finish().remaining_ap

    next_visit = shop.open_next_visit(8)
    assert next_visit.remaining_ap == saved + ACTION_POINT_BUDGET
    assert next_visit.roster == roster_before
    assert next_visit.offensive_deck == offense_deck_before
    assert next_visit.defensive_deck == defense_deck_before
    assert next_visit.purchased_upgrades == player_history_before
    assert next_visit.bye_week is FootballByeWeek.PENDING
    assert all(slot.card is None or not slot.card.is_bye_week
               for slot in next_visit.section(FootballShopSection.TEAM).slots)


def test_bye_week_insufficient_ap_error_does_not_change_shop_or_rng() -> None:
    shop = FootballShop(
        _roster("Shop"),
        24,
        game_number=7,
        catalogs={FootballShopSection.TEAM: (_coach_card("bye_week"),)},
    )
    shop._remaining_ap = 5
    assert shop.remaining_ap < _coach_card("bye_week").cost
    before = shop.state
    rng_before = shop._rng.getstate()
    with pytest.raises(ValueError, match="remaining AP"):
        shop.buy_card(FootballShopSection.TEAM, "bye_week")
    assert shop.state == before
    assert shop._rng.getstate() == rng_before
    assert not shop.finished


def test_team_power_effects_apply_after_player_upgrades_and_head_coaches_add_none() -> None:
    assignment = FootballCoachAssignment("run_heavy", "same_call")
    offense = _roster("Offense", coach_assignment=assignment)
    defense = _roster("Defense", coach_assignment=assignment)
    scheme = DefensiveSchemeAction.STOP_INSIDE_RUN_DL
    play = OffensivePlayAction.DEEP_PASS_QB
    base = calculate_matchup_power(offense, defense, play, scheme)
    effect = _effect(
        "power",
        FootballCoachUpgradeKind.OFFENSE_POWER_BOOST,
        0.05,
    )
    boosted = calculate_matchup_power(
        offense,
        defense,
        play,
        scheme,
        offense_coach_upgrades=(effect,),
    )
    assert boosted.offense == pytest.approx(base.offense * 1.05)
    assert boosted.defense == base.defense

    upgraded_players = dict(offense.players)
    target = upgraded_players[FootballPosition.QB]
    upgraded_players[FootballPosition.QB] = replace(target, power=target.power + 1)
    player_upgraded = replace(offense, players=upgraded_players)
    player_power = calculate_matchup_power(
        player_upgraded, defense, play, scheme
    ).offense
    player_and_coach = calculate_matchup_power(
        player_upgraded,
        defense,
        play,
        scheme,
        offense_coach_upgrades=(effect,),
    ).offense
    assert player_and_coach == pytest.approx(player_power * 1.05)

    defense_effect = _effect(
        "defense_power",
        FootballCoachUpgradeKind.DEFENSE_POWER_BOOST,
        0.05,
    )
    defense_boosted = calculate_matchup_power(
        offense,
        defense,
        play,
        scheme,
        defense_coach_upgrades=(defense_effect,),
    )
    assert defense_boosted.defense == pytest.approx(base.defense * 1.05)


def test_stamina_effects_use_existing_caps_and_fatigue_model() -> None:
    tired_offense = _roster("Tired", stamina=0.9)
    stamina = _effect(
        "stamina",
        FootballCoachUpgradeKind.OFFENSE_STAMINA_BOOST,
        0.1,
    )
    # Stamina works through energy (how much power each lost bar costs), not power at rest.
    player = tired_offense.players[FootballPosition.QB]
    assert effective_player_stamina(player, coach_stamina_bonus((stamina,), offense=True)) == pytest.approx(1.0)
    # More stamina keeps more power on each lost bar (it doesn't change the bars).
    assert power_kept(2.0, effective_player_stamina(player, coach_stamina_bonus((stamina,), offense=True))) > power_kept(2.0, 0.9)
    # Bonuses stack to +0.30 and each player caps at 1.00.
    stack = (stamina,) * 5
    assert coach_stamina_bonus(stack, offense=True) == pytest.approx(0.30)
    low = _roster("Low", stamina=0.4).players[FootballPosition.QB]
    assert effective_player_stamina(low, coach_stamina_bonus(stack, offense=True)) == pytest.approx(0.7)
    capped_roster = _roster("Capped", stamina=1.0)
    assert effective_player_stamina(
        capped_roster.players[FootballPosition.QB], coach_stamina_bonus((stamina,), offense=True)
    ) == 1.0
    # A defensive boost does not help the offense.
    assert coach_stamina_bonus((stamina,), offense=False) == 0.0


def test_family_yardage_effects_modify_calculation_after_additive_bonuses() -> None:
    offense = _roster("Offense", big_play=0.06)
    defense = _roster("Defense", big_play=0.06)
    deep_pass = calculate_play_estimate(
        offense,
        defense,
        OffensivePlayAction.DEEP_PASS_QB,
        DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        yardage_bonus=2.0,
    )
    vertical = _effect(
        "vertical",
        FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
        0.10,
        FootballCardFamily.DEEP_PASS,
    )
    boosted = calculate_play_estimate(
        offense,
        defense,
        OffensivePlayAction.DEEP_PASS_QB,
        DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        yardage_bonus=2.0,
        offense_coach_upgrades=(vertical,),
    )
    assert boosted.yards_on_success == pytest.approx(
        deep_pass.yards_on_success * 1.10
    )
    # The multiplier scales the normal gain only; breakaway odds and ranges are fixed.
    assert boosted.expected_yards > deep_pass.expected_yards
    assert (boosted.loss_probability, boosted.breakaway_probability) == (
        deep_pass.loss_probability, deep_pass.breakaway_probability)
    assert boosted.turnover_probability == deep_pass.turnover_probability
    assert boosted.incomplete_probability == deep_pass.incomplete_probability

    negative_bonus = -deep_pass.yards_on_success
    negative_baseline = calculate_play_estimate(
        offense,
        defense,
        OffensivePlayAction.DEEP_PASS_QB,
        DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        yardage_bonus=negative_bonus,
    )
    negative = calculate_play_estimate(
        offense,
        defense,
        OffensivePlayAction.DEEP_PASS_QB,
        DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        yardage_bonus=negative_bonus,
        offense_coach_upgrades=(vertical,),
    )
    assert negative_baseline.yards_on_success == pytest.approx(-2.0)
    assert negative.yards_on_success == pytest.approx(-1.8)
    assert negative.expected_yards > negative_baseline.expected_yards
    zero_baseline = calculate_play_estimate(
        offense,
        defense,
        OffensivePlayAction.DEEP_PASS_QB,
        DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
    )
    zero = calculate_play_estimate(
        offense,
        defense,
        OffensivePlayAction.DEEP_PASS_QB,
        DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        yardage_bonus=-zero_baseline.yards_on_success,
        offense_coach_upgrades=(vertical,),
    )
    assert zero.yards_on_success == pytest.approx(0.0)

    capped_bonus = _effect(
        "large_deep_bonus",
        FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
        0.90,
        FootballCardFamily.DEEP_PASS,
    )
    uncapped_positive = calculate_play_estimate(
        offense,
        defense,
        OffensivePlayAction.DEEP_PASS_QB,
        DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
    )
    capped_positive = calculate_play_estimate(
        offense,
        defense,
        OffensivePlayAction.DEEP_PASS_QB,
        DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        yardage_bonus=20.0 - uncapped_positive.yards_on_success,
        offense_coach_upgrades=(capped_bonus,),
    )
    assert capped_positive.yards_on_success == 25.0


def test_interception_reduction_is_relative_and_human_side_specific() -> None:
    interception = _effect(
        "interception",
        FootballCoachUpgradeKind.INTERCEPTION_RISK_REDUCTION,
        0.20,
    )
    state = _match_state(
        team_a_coach_upgrades=(interception,),
        current_drive_defensive_scheme=DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
    )
    base_state = replace(state, team_a_coach_upgrades=())
    base = calculate_match_play_estimate(base_state, OffensivePlayAction.DEEP_PASS_QB)
    boosted = calculate_match_play_estimate(state, OffensivePlayAction.DEEP_PASS_QB)
    ai_offense = calculate_match_play_estimate(
        state,
        OffensivePlayAction.DEEP_PASS_QB,
        offense_side=FootballTeamSide.TEAM_B,
    )
    assert boosted.turnover_probability == pytest.approx(
        base.turnover_probability * 0.8
    )
    assert boosted.incomplete_probability == base.incomplete_probability
    assert ai_offense.turnover_probability == base.turnover_probability

    run_base = calculate_match_play_estimate(base_state, OffensivePlayAction.INSIDE_RUN_RB)
    run_boosted = calculate_match_play_estimate(state, OffensivePlayAction.INSIDE_RUN_RB)
    assert run_boosted.turnover_probability == run_base.turnover_probability


def _simulator_for_play(
    play: OffensivePlayAction,
    effects: tuple[FootballCoachUpgradeEffect, ...] = (),
    *,
    scheme: DefensiveSchemeAction | None = None,
    seed: int = 72,
) -> FootballMatchSimulator:
    copy = FootballCardCopy("human:play:1", play.value)
    state = _match_state(
        random_seed=seed,
        team_a_coach_upgrades=effects,
        current_drive_defensive_scheme=scheme or DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
        team_a_offense_deck=FootballDeckState((copy,), hand=(copy,)),
    )
    return FootballMatchSimulator(state)


def test_play_clock_modifiers_round_and_preserve_incomplete_turnover_and_conversion_rules() -> None:
    faster = _effect(
        "faster",
        FootballCoachUpgradeKind.OFFENSIVE_PLAY_CLOCK_DELTA,
        -0.10,
    )
    slower = _effect(
        "slower",
        FootballCoachUpgradeKind.OFFENSIVE_PLAY_CLOCK_DELTA,
        0.10,
    )
    assert adjusted_offensive_play_clock_seconds(15, (faster,)) == 14
    assert adjusted_offensive_play_clock_seconds(15, (slower,)) == 17
    assert adjusted_offensive_play_clock_seconds(1, (faster,)) == 1
    assert adjusted_offensive_play_clock_seconds(20, (faster, slower)) == 20

    run = _simulator_for_play(OffensivePlayAction.INSIDE_RUN_RB, (faster,))
    run.rng.random = lambda: 0.99
    run.resolve_offensive_play(OffensivePlayAction.INSIDE_RUN_RB)
    run_result = run.state.match_events[-1].play_result
    assert run_result is not None
    assert run_result.clock_seconds_used == adjusted_offensive_play_clock_seconds(
        OFFENSIVE_PLAY_CATALOG["inside_run_rb"].clock_seconds, (faster,)
    )

    turnover = _simulator_for_play(OffensivePlayAction.INSIDE_RUN_RB, (faster,))
    turnover.rng.random = lambda: 0.0  # the turnover comes first in the roll
    turnover.resolve_offensive_play(OffensivePlayAction.INSIDE_RUN_RB)
    turnover_result = turnover.state.match_events[-1].play_result
    assert turnover_result is not None and turnover_result.turnover
    assert turnover_result.clock_seconds_used == adjusted_offensive_play_clock_seconds(
        OFFENSIVE_PLAY_CATALOG["inside_run_rb"].clock_seconds, (faster,)
    )

    deep_copy = FootballCardCopy("human:play:deep", OffensivePlayAction.DEEP_PASS_QB.value)
    incomplete_state = _match_state(
        team_a_coach_upgrades=(
            faster,
            _effect(
                "vertical",
                FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
                0.10,
                FootballCardFamily.DEEP_PASS,
            ),
        ),
        current_drive_defensive_scheme=DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
        team_a_offense_deck=FootballDeckState((deep_copy,), hand=(deep_copy,)),
    )
    incomplete = FootballMatchSimulator(incomplete_state)
    estimate = calculate_match_play_estimate(incomplete_state, OffensivePlayAction.DEEP_PASS_QB)
    incomplete.rng.random = lambda: (
        estimate.turnover_probability + estimate.loss_probability + estimate.incomplete_probability / 2)
    incomplete.resolve_offensive_play(OffensivePlayAction.DEEP_PASS_QB)
    incomplete_result = incomplete.state.match_events[-1].play_result
    assert incomplete_result is not None and incomplete_result.incomplete
    assert incomplete_result.clock_seconds_used == 5
    assert incomplete_result.yards_gained == 0.0

    interception_state = _match_state(
        team_a_coach_upgrades=(
            _effect(
                "vertical",
                FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
                0.10,
                FootballCardFamily.DEEP_PASS,
            ),
        ),
        current_drive_defensive_scheme=DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
        team_a_offense_deck=FootballDeckState((deep_copy,), hand=(deep_copy,)),
    )
    interception_estimate = calculate_match_play_estimate(
        interception_state, OffensivePlayAction.DEEP_PASS_QB
    )
    interception = FootballMatchSimulator(interception_state)
    interception.rng.uniform = lambda _lower, _upper: 0.0
    interception.rng.random = lambda: interception_estimate.turnover_probability / 2
    interception.resolve_offensive_play(OffensivePlayAction.DEEP_PASS_QB)
    interception_result = interception.state.match_events[-1].play_result
    assert interception_result is not None and interception_result.turnover
    assert interception_result.turnover_type is not None
    assert interception_result.yards_gained == 0.0

    conversion_state = _match_state(
        possession=FootballTeamSide.TEAM_A,
        down=1,
        yards_to_go=2.0,
        offense_field_position=98.0,
        team_a_coach_upgrades=(faster,),
        awaited_action=FootballAwaitedAction.CONVERSION,
        current_drive_defensive_scheme=DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        conversion_team=FootballTeamSide.TEAM_A,
        team_a_offense_deck=FootballDeckState((deep_copy,), hand=(deep_copy,)),
    )
    conversion = FootballMatchSimulator(conversion_state)
    conversion.rng.random = lambda: 0.99
    conversion.resolve_conversion(
        action=FootballConversionAction.TWO_POINT,
        play=OffensivePlayAction.DEEP_PASS_QB,
    )
    conversion_event = next(
        event
        for event in conversion.state.match_events
        if event.description is not None and "Two-point" in event.description
    )
    assert conversion_event.clock_seconds_used == 0


@pytest.mark.parametrize(
    "upgrade_ids",
    (
        (),
        ("tempo_install",),
        ("tempo_install", "two_minute_drill"),
    ),
)
def test_normal_play_clock_matches_live_upgrade_calculation(
    upgrade_ids: tuple[str, ...],
) -> None:
    upgrades = tuple(_coach_card(upgrade_id).coach_upgrade_effect for upgrade_id in upgrade_ids)
    simulator = _simulator_for_play(OffensivePlayAction.INSIDE_RUN_RB, upgrades)
    simulator.rng.random = lambda: 0.99
    simulator.resolve_offensive_play(OffensivePlayAction.INSIDE_RUN_RB)
    result = simulator.state.match_events[-1].play_result
    assert result is not None
    assert result.clock_seconds_used == adjusted_offensive_play_clock_seconds(
        OFFENSIVE_PLAY_CATALOG[OffensivePlayAction.INSIDE_RUN_RB.value].clock_seconds,
        upgrades,
    )


def test_special_teams_coach_helps_unblocked_field_goals_and_blocks() -> None:
    upgrade = _coach_card("special_teams_coach").coach_upgrade_effect
    assert upgrade is not None
    state = _match_state(team_a_coach_upgrades=(upgrade,))
    distance = 42.0
    base = field_goal_success_probability(distance)
    assert field_goal_success_probability_for_team(
        state, FootballTeamSide.TEAM_A, distance) == pytest.approx(base + 0.05)
    assert field_goal_success_probability_for_team(state, FootballTeamSide.TEAM_B, distance) == base
    # Its accuracy caps at 100%, and it blocks 25% less often.
    assert field_goal_success_probability_for_team(state, FootballTeamSide.TEAM_A, 17.0) == 1.0
    assert blocked_kick_probability(
        state, FootballTeamSide.TEAM_A, FIELD_GOAL_BLOCK_CHANCE
    ) == pytest.approx(FIELD_GOAL_BLOCK_CHANCE * 0.75)
    assert blocked_kick_probability(
        state, FootballTeamSide.TEAM_B, FIELD_GOAL_BLOCK_CHANCE
    ) == FIELD_GOAL_BLOCK_CHANCE


def test_simulation_and_estimate_share_family_effects_and_field_goal_probability() -> None:
    vertical = _effect(
        "vertical",
        FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
        0.10,
        FootballCardFamily.DEEP_PASS,
    )
    simulator = _simulator_for_play(
        OffensivePlayAction.DEEP_PASS_QB,
        (vertical,),
        seed=75,
    )
    before = calculate_match_play_estimate(
        simulator.state, OffensivePlayAction.DEEP_PASS_QB
    )
    simulator.rng.random = lambda: 0.99
    simulator.rng.uniform = lambda _low, _high: 0.0
    simulator.resolve_offensive_play(OffensivePlayAction.DEEP_PASS_QB)
    result = simulator.state.match_events[-1].play_result
    assert result is not None
    assert result.yards_gained == pytest.approx(before.yards_on_success)

    field_goal = _coach_card("special_teams_coach").coach_upgrade_effect
    state = _match_state(team_a_coach_upgrades=(field_goal,))
    distance = field_goal_distance_for_position(60.0)
    boosted = field_goal_success_probability_for_team(
        state, FootballTeamSide.TEAM_A, distance
    )
    base = field_goal_success_probability_for_team(
        replace(state, team_a_coach_upgrades=()),
        FootballTeamSide.TEAM_A,
        distance,
    )
    assert boosted == pytest.approx(min(1.0, base + 0.05))
    assert field_goal_success_probability_for_team(
        state, FootballTeamSide.TEAM_B, distance
    ) == base

    field_goal_state = replace(
        state,
        down=4,
        offense_field_position=60.0,
        awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION,
        current_drive_defensive_scheme=DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
    )
    distance = field_goal_distance_for_position(60.0)
    base_probability = field_goal_success_probability_for_team(
        replace(field_goal_state, team_a_coach_upgrades=()),
        FootballTeamSide.TEAM_A,
        distance,
    )
    roll = base_probability + 0.02
    upgraded_simulator = FootballMatchSimulator(field_goal_state)
    upgraded_rolls = iter((0.5, roll, 0.99, 0.99))
    upgraded_simulator.rng.random = lambda: next(upgraded_rolls)
    upgraded_simulator.rng.gauss = lambda mean, _deviation: mean
    upgraded_simulator.resolve_fourth_down(FootballFourthDownAction.FIELD_GOAL)
    upgraded_attempt = next(
        event
        for event in upgraded_simulator.state.match_events
        if event.action is FootballFourthDownAction.FIELD_GOAL
    )
    assert upgraded_attempt.points_scored == 3

    baseline_simulator = FootballMatchSimulator(
        replace(field_goal_state, team_a_coach_upgrades=())
    )
    baseline_rolls = iter((0.5, roll))
    baseline_simulator.rng.random = lambda: next(baseline_rolls)
    baseline_simulator.resolve_fourth_down(FootballFourthDownAction.FIELD_GOAL)
    baseline_attempt = next(
        event
        for event in baseline_simulator.state.match_events
        if event.action is FootballFourthDownAction.FIELD_GOAL
    )
    assert baseline_attempt.points_scored == 0


def test_kick_block_risk_and_return_yard_effects_apply_only_to_the_human_team() -> None:
    effects = (_coach_card("special_teams_coach").coach_upgrade_effect,)
    state = _match_state(team_a_coach_upgrades=effects)
    assert blocked_kick_probability(state, FootballTeamSide.TEAM_A, 0.007) == pytest.approx(
        0.007 * 0.75
    )
    assert blocked_kick_probability(state, FootballTeamSide.TEAM_B, 0.007) == 0.007

    kicking_state = _match_state(
        possession=FootballTeamSide.TEAM_A,
        down=4,
        awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION,
        current_drive_defensive_scheme=DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        team_a_coach_upgrades=effects,
    )
    protected_punt = FootballMatchSimulator(kicking_state)
    protected_punt.rng.random = lambda: 0.006
    protected_punt.rng.gauss = lambda mean, _deviation: mean
    protected_punt.resolve_fourth_down(FootballFourthDownAction.PUNT)
    protected_event = protected_punt.state.match_events[-1]
    assert not protected_event.blocked

    baseline_punt = FootballMatchSimulator(
        replace(kicking_state, team_a_coach_upgrades=())
    )
    baseline_punt.rng.random = lambda: 0.006
    baseline_punt.rng.gauss = lambda mean, _deviation: mean
    baseline_punt.resolve_fourth_down(FootballFourthDownAction.PUNT)
    assert baseline_punt.state.match_events[-1].blocked

    punt_state = _match_state(
        possession=FootballTeamSide.TEAM_B,
        down=4,
        awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION,
        current_drive_defensive_scheme=DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        team_a_coach_upgrades=effects,
    )
    punt = FootballMatchSimulator(punt_state)
    punt_rolls = iter((0.99, 0.0))
    punt.rng.random = lambda: next(punt_rolls)
    punt.rng.gauss = lambda mean, _deviation: mean
    punt.resolve_fourth_down(FootballFourthDownAction.PUNT)
    punt_event = punt.state.match_events[-1]
    assert punt_event.return_yards == 13.0  # 8, and +5
    assert not punt_event.blocked

    kickoff = FootballMatchSimulator(state)
    rolls = iter((0.99, 0.99))
    kickoff.rng.random = lambda: next(rolls)
    kickoff.rng.gauss = lambda mean, _deviation: mean
    kickoff.state = kickoff._resolve_kickoff(
        kickoff.state, FootballTeamSide.TEAM_B
    )
    kickoff_event = kickoff.state.match_events[-1]
    assert kickoff_event.return_yards == 30.0  # 25, and +5


@pytest.mark.parametrize("with_upgrade", (False, True))
@pytest.mark.parametrize(
    ("raw_field_position", "expected_return_yards", "expected_field_position"),
    (
        (98.9, 98.9, 98.9),
        (100.0, 99.0, 99.0),
        (101.0, 99.0, 99.0),
    ),
)
def test_kickoff_returns_stop_before_goal_line(
    raw_field_position: float,
    expected_return_yards: float,
    expected_field_position: float,
    with_upgrade: bool,
) -> None:
    upgrade = _coach_card("special_teams_coach").coach_upgrade_effect
    assert upgrade is not None
    bonus = upgrade.magnitude if with_upgrade else 0.0
    state = _match_state(
        team_b_coach_upgrades=(upgrade,) if with_upgrade else (),
    )
    simulator = FootballMatchSimulator(state)
    simulator.rng.random = iter((0.99, 0.99)).__next__
    simulator.rng.gauss = lambda _mean, _deviation: raw_field_position - bonus

    result = simulator._resolve_kickoff(state, FootballTeamSide.TEAM_A)
    event = result.match_events[-1]

    assert event.points_scored == 0
    assert event.scoring_team is None
    assert event.description == f"Kickoff returned {expected_return_yards:.1f} yards"
    assert event.return_yards == pytest.approx(expected_return_yards)
    assert result.team_a_score == result.team_b_score == 0
    assert result.possession is FootballTeamSide.TEAM_B
    assert result.offense_field_position == pytest.approx(expected_field_position)
    assert result.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME


@pytest.mark.parametrize("with_upgrade", (False, True))
@pytest.mark.parametrize(
    ("raw_field_position", "expected_return_yards", "expected_field_position"),
    (
        (98.9, 13.9, 98.9),
        (100.0, 14.0, 99.0),
        (101.0, 14.0, 99.0),
    ),
)
def test_punt_returns_stop_before_goal_line(
    raw_field_position: float,
    expected_return_yards: float,
    expected_field_position: float,
    with_upgrade: bool,
) -> None:
    upgrade = _coach_card("special_teams_coach").coach_upgrade_effect
    assert upgrade is not None
    bonus = upgrade.magnitude if with_upgrade else 0.0
    state = _match_state(
        down=4,
        offense_field_position=0.0,
        awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION,
        current_drive_defensive_scheme=DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        team_b_coach_upgrades=(upgrade,) if with_upgrade else (),
    )
    simulator = FootballMatchSimulator(state)
    simulator.rng.random = iter((0.99, 0.0)).__next__
    gauss_values = iter((15.0, raw_field_position - 85.0 - bonus))
    simulator.rng.gauss = lambda _mean, _deviation: next(gauss_values)

    result = simulator.resolve_fourth_down(FootballFourthDownAction.PUNT)
    event = result.match_events[-1]

    assert event.points_scored == 0
    assert event.scoring_team is None
    assert event.description == (
        f"Punt 15.0 yards, returned {expected_return_yards:.1f}"
    )
    assert event.return_yards == pytest.approx(expected_return_yards)
    assert result.team_a_score == result.team_b_score == 0
    assert result.possession is FootballTeamSide.TEAM_B
    assert result.offense_field_position == pytest.approx(expected_field_position)
    assert result.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME


@pytest.mark.parametrize("return_type", ("kickoff", "punt"))
@pytest.mark.parametrize("with_upgrade", (False, True))
@pytest.mark.parametrize("position", (88.0, 90.0, 95.0, 99.0))
def test_returns_start_drive_with_correct_goal_distance_and_next_play(
    return_type: str, with_upgrade: bool, position: float,
) -> None:
    upgrade = _coach_card("special_teams_coach").coach_upgrade_effect
    assert upgrade is not None
    bonus = upgrade.magnitude if with_upgrade else 0.0
    run_card = FootballCardCopy("return-test:run", OffensivePlayAction.INSIDE_RUN_RB.value)
    scheme_card = FootballCardCopy("return-test:scheme", DefensiveSchemeAction.STOP_INSIDE_RUN_DL.value)
    state = _match_state(
        down=4 if return_type == "punt" else 1,
        offense_field_position=0.0 if return_type == "punt" else 30.0,
        awaited_action=(
            FootballAwaitedAction.FOURTH_DOWN_DECISION
            if return_type == "punt"
            else FootballAwaitedAction.DEFENSIVE_SCHEME
        ),
        current_drive_defensive_scheme=(
            DefensiveSchemeAction.STOP_INSIDE_RUN_DL if return_type == "punt" else None
        ),
        team_b_coach_upgrades=(upgrade,) if with_upgrade else (),
        team_b_offense_deck=FootballDeckState((run_card,), hand=(run_card,)),
        team_a_defense_deck=FootballDeckState((scheme_card,), hand=(scheme_card,)),
    )
    simulator = FootballMatchSimulator(state)
    state = simulator.state
    if return_type == "kickoff":
        simulator.rng.random = iter((0.99, 0.99)).__next__
        simulator.rng.gauss = lambda _mean, _deviation: position - bonus
        result = simulator._resolve_kickoff(state, FootballTeamSide.TEAM_A)
        expected_return = position
    else:
        simulator.rng.random = iter((0.99, 0.0)).__next__
        gauss_values = iter((15.0, position - 85.0 - bonus))
        simulator.rng.gauss = lambda _mean, _deviation: next(gauss_values)
        result = simulator.resolve_fourth_down(FootballFourthDownAction.PUNT)
        expected_return = position - 85.0

    assert result.possession is FootballTeamSide.TEAM_B
    assert result.offense_field_position == pytest.approx(position)
    assert result.down == 1
    assert result.yards_to_go == pytest.approx(min(10.0, 100.0 - position))
    assert (result.team_a_score, result.team_b_score) == (0, 0)
    assert len(result.match_events) == 1
    assert result.match_events[-1].action is (
        FootballAutomaticAction.KICKOFF
        if return_type == "kickoff"
        else FootballFourthDownAction.PUNT
    )
    assert result.match_events[-1].return_yards == pytest.approx(expected_return)
    assert result.match_events[-1].points_scored == 0
    assert result.match_events[-1].possession is FootballTeamSide.TEAM_B
    assert result.match_events[-1].offense_field_position == pytest.approx(position)
    assert result.match_events[-1].down == 1
    assert result.match_events[-1].yards_to_go == pytest.approx(result.yards_to_go)

    simulator.state = result
    simulator.select_defensive_scheme(DefensiveSchemeAction.STOP_INSIDE_RUN_DL)
    estimate = calculate_match_play_estimate(simulator.state, OffensivePlayAction.INSIDE_RUN_RB)
    gain = 0.5 if position == 99.0 else 2.0
    simulator.rng.uniform = lambda _low, _high: gain - estimate.yards_on_success
    simulator.rng.random = lambda: 0.99
    after_play = simulator.resolve_offensive_play(OffensivePlayAction.INSIDE_RUN_RB)
    assert after_play.possession is FootballTeamSide.TEAM_B
    assert after_play.down == 2
    assert after_play.yards_to_go == pytest.approx(min(10.0, 100.0 - position) - gain)
    assert after_play.match_events[-1].play_result.yards_gained == pytest.approx(gain)
    assert (after_play.team_a_score, after_play.team_b_score) == (0, 0)
    if position == 88.0:
        estimate = calculate_match_play_estimate(simulator.state, OffensivePlayAction.INSIDE_RUN_RB)
        simulator.rng.uniform = lambda _low, _high: 8.0 - estimate.yards_on_success
        first_down = simulator.resolve_offensive_play(OffensivePlayAction.INSIDE_RUN_RB)
        assert first_down.down == 1
        assert first_down.offense_field_position == pytest.approx(98.0)
        assert first_down.yards_to_go == pytest.approx(2.0)
        assert first_down.team_b_score == 0
    if position == 99.0:
        estimate = calculate_match_play_estimate(simulator.state, OffensivePlayAction.INSIDE_RUN_RB)
        simulator.rng.uniform = lambda _low, _high: 1.0 - estimate.yards_on_success
        touchdown = simulator.resolve_offensive_play(OffensivePlayAction.INSIDE_RUN_RB)
        assert touchdown.team_b_score == 6
        assert touchdown.awaited_action is FootballAwaitedAction.CONVERSION
        assert touchdown.match_events[-1].points_scored == 6


def _controller_with_bye(shop_catalogs=None) -> FootballGameController:
    return FootballGameController(
        "Human Team",
        difficulty=FootballAIDifficulty.EASY,
        builder_seed=31,
        shop_seed=37,
        ai_seed=41,
        match_seed=43,
        shop_catalogs=shop_catalogs
        or {
            FootballShopSection.TEAM: (_coach_card("bye_week"),)
        },
    )


def _draft_to_shop(controller: FootballGameController) -> None:
    hire(controller)
    for position in PLAYER_DRAFT_ORDER:
        controller.choose_player(position, 0)


def _force_wins(monkeypatch) -> None:
    def complete(simulator, _play):
        state = simulator.state
        result = FootballMatchResult(7, 0, FootballTeamSide.TEAM_A, True)
        simulator.state = replace(
            state,
            team_a_score=7,
            team_b_score=0,
            status=FootballMatchStatus.COMPLETED,
            awaited_action=None,
            current_drive_defensive_scheme=None,
            conversion_team=None,
            final_result=result,
        )
        return simulator.state

    monkeypatch.setattr(FootballMatchSimulator, "resolve_offensive_play", complete)


def _finish_game_as_win(controller: FootballGameController) -> None:
    assert controller.state.human_decision is not None
    controller.finish_shop()
    receive_opening_kickoff(controller)
    controller.choose_offensive_play(OffensivePlayAction.INSIDE_RUN_RB)
    assert controller.state.phase is FootballRunPhase.READY_FOR_NEXT_GAME


@pytest.mark.slow  # plan step 22E's cards add rival valuation work
def test_bye_week_skips_a_game_without_match_or_ai_rng_and_run_finishes_after_nine(
    monkeypatch,
) -> None:
    _force_wins(monkeypatch)
    controller = _controller_with_bye()
    _draft_to_shop(controller)
    _finish_game_as_win(controller)
    for _game in range(2, 7):  # Bye Week (Very Rare) is offered from week 7
        controller.enter_next_shop()
        _finish_game_as_win(controller)

    controller.enter_next_shop()
    assert controller.state.game_number == 7
    match_rng_before = controller._match_seed_rng.getstate()
    ai_rng_before = controller._ai._rng.getstate()
    prior_match = controller.state.match
    bought = controller.buy_shop_card(
        FootballShopSection.TEAM, "bye_week"
    )
    assert bought.phase is FootballRunPhase.PRE_MATCH_SHOP
    assert bought.bye_week_pending and bought.game_number == 7
    assert bought.skipped_games == () and not bought.shop.finished

    skipped = controller.finish_shop()
    assert skipped.phase is FootballRunPhase.READY_FOR_NEXT_GAME
    assert not skipped.bye_week_pending
    assert skipped.game_number == 7
    assert skipped.games_played == 6
    assert skipped.skipped_games == (7,)
    assert (skipped.wins, skipped.losses) == (6, 0)
    assert skipped.match is prior_match
    assert "skipped week 7" in (skipped.transition_message or "")
    assert controller._match_seed_rng.getstate() == match_rng_before
    assert controller._ai._rng.getstate() == ai_rng_before

    opened = controller.enter_next_shop()
    assert opened.phase is FootballRunPhase.PRE_MATCH_SHOP and opened.game_number == 8
    assert opened.shop is not None and opened.shop.remaining_ap == (
        skipped.shop.remaining_ap + ACTION_POINT_BUDGET)  # AP carries over a Bye Week too
    assert opened.transition_message is None
    assert opened.shop.section(FootballShopSection.TEAM).slots[0].card is None

    for game_number in range(8, 11):
        assert controller.state.game_number == game_number
        _finish_game_as_win(controller)
        if game_number < 10:
            controller.enter_next_shop()
    final = controller.state
    assert final.phase is FootballRunPhase.READY_FOR_NEXT_GAME
    assert final.playoffs is not None
    assert final.games_played == 9
    assert (final.wins, final.losses) == (9, 0)
    assert final.skipped_games == (7,)
    assert len(final.match.match_events) > 0


def test_bye_week_on_game_ten_reaches_the_playoffs_without_a_fake_result(monkeypatch) -> None:
    _force_wins(monkeypatch)
    controller = _controller_with_bye()
    _draft_to_shop(controller)
    _finish_game_as_win(controller)

    for game_number in range(2, 10):
        controller.enter_next_shop()
        _finish_game_as_win(controller)
    controller.enter_next_shop()
    assert controller.state.game_number == 10
    match_rng_before = controller._match_seed_rng.getstate()
    ai_rng_before = controller._ai._rng.getstate()
    prior_match = controller.state.match

    controller.buy_shop_card(FootballShopSection.TEAM, "bye_week")
    assert controller.state.bye_week_pending
    final = controller.finish_shop()
    assert final.phase is FootballRunPhase.READY_FOR_NEXT_GAME
    assert final.playoffs is not None and final.playoffs.human_seed == 1
    assert final.playoff_round is None
    assert final.game_number == 10
    assert final.skipped_games == (10,)
    assert final.games_played == 9
    assert (final.wins, final.losses) == (9, 0)
    assert final.match is prior_match
    assert final.match is not None and final.match.final_result is not None
    assert "without a match result" in (final.transition_message or "")
    assert controller._match_seed_rng.getstate() == match_rng_before
    assert controller._ai._rng.getstate() == ai_rng_before


def test_purchased_upgrade_reaches_only_human_match_state_and_new_runs_reset(
    monkeypatch,
) -> None:
    _force_wins(monkeypatch)
    catalogs = {
        FootballShopSection.TEAM: (_coach_card("two_minute_drill"),)
    }
    controller = _controller_with_bye(catalogs)
    _draft_to_shop(controller)
    _finish_game_as_win(controller)
    for _game in (2, 3):
        controller.enter_next_shop()
        _finish_game_as_win(controller)
    controller.enter_next_shop()
    controller.buy_shop_card(
        FootballShopSection.TEAM, "two_minute_drill"
    )
    match_state = controller.finish_shop().match
    assert match_state is not None
    assert tuple(
        upgrade.upgrade_id for upgrade in match_state.team_a_coach_upgrades
    ) == ("two_minute_drill",)
    # The rival has its own staff.
    assert match_state.team_b_coach_upgrades is not match_state.team_a_coach_upgrades

    fresh_run = _controller_with_bye(catalogs)
    _draft_to_shop(fresh_run)
    assert fresh_run.state.shop is not None
    assert fresh_run.state.shop.owned_coach_upgrades == ()
    assert fresh_run.state.shop.future_shop_ap_bonus == 0
