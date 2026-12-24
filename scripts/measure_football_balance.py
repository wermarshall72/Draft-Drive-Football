"""Reproducible seeded matchup and full-game balance measurements.

Single-play samples cover every named offensive card; full-game samples cover
Easy, Standard, and Hard local AI opponents. ``--perks off`` disables every
player perk (rosters, drafting, and decks are unchanged) so the two runs can be
compared; with perks on, the report adds how often each perk fires per team
per game for the teams that carry it, against its intended tier.
``--transfers QB,O_LINE:very_rare`` gives Team A a Transfer at each listed
position (Rare unless ``:very_rare``) at the tier's base stats: a Rare Transfer
keeps the drafted type, a Very Rare one is the position's transfer-only type.

``--season`` plays a whole schedule instead (docs/ai-shopping-proposal.md §6.1):
a human proxy that drafts and shops like the Standard AI meets each week's
rival in weeks 1-13, either today's built rival (``--rivals shopping``, the
simulated shopping history) or the pre-shopping ``legacy`` rival (no shopping,
difficulty extra deck cards, the old -0.5 / 0 / +0.5 offsets), with the same
proxy and match seeds for both. It also prints the playtest log's match stats
(scoring-drive rate, points per drive, three-and-outs, yards per snap, gain
buckets; ``src/engine/football_match_stats.py``) by week bucket, so a real
playtest log (``scripts/summarize_playtest_log.py``) can be set beside them.
``--proxy`` picks how the proxy calls its plays (strategy step 6; it always
drafts, shops, defends, kicks, and plays bonus cards like the Standard AI):
``standard`` (the Standard AI), ``greedy`` (always the biggest YDS LIVE
number; your own stops are secret, so it remembers none), or ``mixer`` (YDS
LIVE plus first-down odds, minus the yards it would lose to a rival leaning
toward its recent plays). The report adds how often the
proxy's snaps ran into the rival's call.
"""

from __future__ import annotations

import argparse
import os
import random
import time
from collections import Counter
from dataclasses import dataclass, replace
from math import sqrt

from src.engine import football_perk_context
from src.engine.football import FootballCardCopy, FootballDeckState, FootballMatchState
from src.engine.football_ai import FootballAI
from src.engine.football_ai_draft import draft_roster, with_power_bonus
from src.engine.football_ai_settings import AI_REAL_FIELD_GOAL_CHANCE, HABIT_LEANS, FootballAIDifficulty
from src.engine.football_ai_shop import (
    REFERENCE_ROSTER,
    FootballAIShopPolicy,
    build_rival,
    stable_seed,
)
from src.engine.football_ai_teams import ai_team, draw_run_ai_teams
from src.engine.football_coach_effects import match_start_power
from src.engine.football_coaches import coaches_for_assignment
from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    starting_defensive_deck,
    starting_offensive_deck,
)
from src.engine.football_enums import (
    CALL_KEYS,
    FALLBACK_PLAY,
    PLAY_KEYS,
    PASS_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCardFamily,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballStopResult,
    FootballTeamSide,
    FootballTransferTier,
    OffensivePlayAction,
    family_stop_result,
    stop_result,
)
from src.engine.football_estimates import calculate_blind_play_estimate, calculate_play_estimate
from src.engine.football_fatigue import bonus_card_owners, energy_before_events, is_tired
from src.engine.football_habits import call_weights, recent_families
from src.engine.football_kicking import (
    field_goal_distance_for_position,
    field_goal_success_probability_for_team,
)
from src.engine.football_match_flow import toss_winner
from src.engine.football_match_stats import GAIN_BUCKETS, TeamMatchStats, match_team_stats
from src.engine.football_player_catalog import (
    TRANSFER_BASE_STATS,
    player_contribution_modifier,
    player_types_for_position,
    transfer_player,
)
from src.engine.football_playoffs import (
    FINAL_GAME_NUMBER, PLAYOFF_POWER_STEP, REGULAR_SEASON_GAMES, playoff_round_for_game,
)
from src.engine.football_roster import (
    FootballCoach,
    FootballCoachAssignment,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)
from src.engine.football_rules import REGULATION_PERIOD_SECONDS
from src.engine.football_shop import FootballShop
from src.engine.football_simulator import FootballMatchSimulator

# Team A's Transfers for the full-game samples: position -> tier (set by --transfers).
TEAM_A_TRANSFERS: dict[FootballPosition, FootballTransferTier] = {}
_PERKS_DISABLED = False  # set by disable_player_perks, repeated in worker processes


def _with_transfers(roster: FootballRoster) -> FootballRoster:
    if not TEAM_A_TRANSFERS:
        return roster
    players = dict(roster.players)
    for position, tier in TEAM_A_TRANSFERS.items():
        drafted = players[position]
        type_id = drafted.player_type_id if tier is FootballTransferTier.RARE else None
        if tier is FootballTransferTier.RARE and (
            type_id is None or type_id.startswith("basic_")
        ):
            type_id = next(item.type_id for item in player_types_for_position(position)
                           if item.specialist)
        players[position] = transfer_player(
            position, tier, type_id, TRANSFER_BASE_STATS[position][tier],
        )
    return replace(roster, players=players)


@dataclass(frozen=True)
class Scenario:
    name: str
    offense_power: float
    defense_power: float
    stamina: float = 0.75
    coach_and_specialists: bool = False


SCENARIOS = (
    Scenario("equal, uncountered", 50.0, 50.0),
    Scenario("equal, countered", 50.0, 50.0),
    Scenario("offense +30% / defense +10%", 65.0, 55.0),
    Scenario("same edge, countered", 65.0, 55.0),
    Scenario("offense -20% / defense +20%", 40.0, 60.0),
    Scenario("equal, low stamina", 50.0, 50.0, stamina=0.5),
    Scenario("Ground and Pound + Run Stop + RB/O-line specialists", 50.0, 50.0, coach_and_specialists=True),
)

PLAYS = tuple(play for play, key in PLAY_KEYS.items() if key.effect is None)
PLAIN_CALLS = tuple(call for call, key in CALL_KEYS.items() if key.effect is None)


def _roster(
    name: str,
    power: float,
    stamina: float,
    *,
    coached: bool = False,
    offense: bool = False,
) -> FootballRoster:
    specialists = {
        position: next(
            player_type for player_type in player_types_for_position(position)
            if player_type.specialist
        )
        for position in (FootballPosition.RB, FootballPosition.O_LINE)
    } if coached else {}
    players = {
        position: FootballPlayer(
            name=f"{name} {position.value}",
            position=position,
            power=power,
            volatility=0.1,
            stamina=stamina,
            player_type_id=(
                specialists[position].type_id
                if position in specialists
                else None
            ),
        )
        for position in FootballPosition
    }
    return FootballRoster(
        team_name=name,
        players=players,
        coach=FootballCoach(name),
        special_teams=FootballSpecialTeams(name),
        coach_assignment=(
            FootballCoachAssignment("ground_and_pound", "run_stop")
            if coached
            else None
        ),
    )


def _init_worker(transfers: dict, perks_off: bool) -> None:
    """A worker process starts from a fresh import: repeat the command line's switches."""
    TEAM_A_TRANSFERS.update(transfers)
    if perks_off:
        disable_player_perks()


def _ordered_map(function, jobs: list, workers: int, chunksize: int = 1):
    """``map(function, jobs)`` on ``workers`` processes, results in job order."""
    if workers <= 1 or len(jobs) <= 1:
        yield from map(function, jobs)
        return
    from multiprocessing import Pool

    with Pool(min(workers, len(jobs)), initializer=_init_worker,
              initargs=(TEAM_A_TRANSFERS, _PERKS_DISABLED)) as pool:
        yield from pool.imap(function, jobs, chunksize)


def _one_play(
    *,
    seed: int,
    scenario: Scenario,
    play: OffensivePlayAction,
    distance: float = 10.0,
) -> tuple[float, bool, bool, bool, bool]:
    matching_scheme = next(
        scheme for scheme in PLAIN_CALLS if stop_result(scheme, play) is FootballStopResult.BIG_STOP
    )
    unmatching_scheme = next(
        scheme for scheme in PLAIN_CALLS if stop_result(scheme, play) is FootballStopResult.OPEN
    )
    scenario_index = SCENARIOS.index(scenario)
    scheme = (
        matching_scheme
        if scenario_index in (1, 3, 6)
        else unmatching_scheme
    )
    offense_card = FootballCardCopy(f"offense:{play.value}", play.value)
    defense_card = FootballCardCopy(f"defense:{scheme.value}", scheme.value)
    state = FootballMatchState(
        team_a=_roster(
            "Offense",
            scenario.offense_power,
            scenario.stamina,
            coached=scenario.coach_and_specialists,
            offense=True,
        ),
        team_b=_roster(
            "Defense",
            scenario.defense_power,
            scenario.stamina,
            coached=scenario.coach_and_specialists,
        ),
        random_seed=seed,
        team_a_score=0,
        team_b_score=0,
        possession=FootballTeamSide.TEAM_A,
        down=1,
        yards_to_go=distance,
        offense_field_position=30.0,
        game_clock_seconds=REGULATION_PERIOD_SECONDS,
        period=1,
        awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        team_a_offense_deck=FootballDeckState((offense_card,), hand=(offense_card,)),
        team_a_defense_deck=FootballDeckState(()),
        team_b_offense_deck=FootballDeckState(()),
        team_b_defense_deck=FootballDeckState((defense_card,), hand=(defense_card,)),
    )
    simulator = FootballMatchSimulator(state)
    simulator.select_defensive_scheme(scheme)
    result_state = simulator.resolve_offensive_play(play)
    result = result_state.match_events[-1].play_result
    if result is None:
        raise RuntimeError("The simulator did not record the sampled play.")
    converted = not result.turnover and not result.incomplete and result.yards_gained >= distance
    is_pass = (
        OFFENSIVE_PLAY_CATALOG[play.value].family
        in PASS_FAMILIES
    )
    is_run = not is_pass
    return (
        result.yards_gained,
        result.yards_gained >= 4.0,
        result.yards_gained < 0,
        converted,
        result.incomplete if is_pass else result.turnover if is_run else False,
    )


def _play_samples(job) -> list:
    """One row's samples: ``job`` is (scenario index, play, first seed, samples, distance)."""
    scenario_index, play, first_seed, samples, distance = job
    return [
        _one_play(seed=first_seed + index, scenario=SCENARIOS[scenario_index],
                  play=play, distance=distance)
        for index in range(samples)
    ]


def _wilson(successes: int, total: int) -> tuple[float, float]:
    if total == 0:
        return 0.0, 0.0
    z = 1.96
    p = successes / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    margin = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return center - margin, center + margin


def _mean_ci(values: list[float]) -> tuple[float, float, float]:
    mean = sum(values) / len(values)
    if len(values) < 2:
        return mean, mean, mean
    variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
    margin = 1.96 * sqrt(variance / len(values))
    return mean, mean - margin, mean + margin


def measure_plays(samples: int, seed: int, workers: int = 1) -> None:
    coached = SCENARIOS[-1]
    jobs = [
        (scenario_index, play, seed + scenario_index * 1_000_000 + play_index * 100_000, samples, 10.0)
        for scenario_index in range(len(SCENARIOS) - 1)
        for play_index, play in enumerate(PLAYS)
    ]
    jobs.append((len(SCENARIOS) - 1, FALLBACK_PLAY, seed + 3_000_000, samples, 10.0))
    jobs += [
        (2, play, seed + 2_000_000 + play_index * 1_000_000 + int(distance * 10_000), samples, distance)
        for play_index, play in enumerate(PLAYS)
        for distance in (1.0, 3.0, 7.0, 10.0)
    ]
    results = _ordered_map(_play_samples, jobs, workers)
    print("SINGLE-PLAY MATCHUP SAMPLES")
    print(
        "scenario | play | n | mean yd (95% CI) | 4+ yd (95% CI) | "
        "negative | distance conversions | pass incompletions | run fumbles lost"
    )
    for scenario in SCENARIOS[:-1]:
        for play in PLAYS:
            yards: list[float] = []
            useful = negative = converted = incompletions = fumbles = 0
            for result in next(results):
                yards.append(result[0])
                useful += result[1]
                negative += result[2]
                converted += result[3]
                is_pass = (
                    OFFENSIVE_PLAY_CATALOG[play.value].family
                    in PASS_FAMILIES
                )
                if is_pass:
                    incompletions += result[4]
                else:
                    fumbles += result[4]
            mean, low, high = _mean_ci(yards)
            useful_low, useful_high = _wilson(useful, samples)
            conversions_low, conversions_high = _wilson(converted, samples)
            print(
                f"{scenario.name} | {play.value} | {samples} | "
                f"{mean:.2f} [{low:.2f}, {high:.2f}] | "
                f"{useful / samples:.3f} [{useful_low:.3f}, {useful_high:.3f}] | "
                f"{negative / samples:.3f} | {converted / samples:.3f} "
                f"[{conversions_low:.3f}, {conversions_high:.3f}] | "
                f"{incompletions / samples:.3f} | {fumbles / samples:.3f}"
            )
    yards: list[float] = []
    useful = fumbles = 0
    for result in next(results):
        yards.append(result[0])
        useful += result[1]
        fumbles += result[4]
    mean, low, high = _mean_ci(yards)
    useful_low, useful_high = _wilson(useful, samples)
    print(
        f"{coached.name} | {FALLBACK_PLAY.value} | {samples} | "
        f"{mean:.2f} [{low:.2f}, {high:.2f}] | "
        f"{useful / samples:.3f} [{useful_low:.3f}, {useful_high:.3f}] | "
        f"0.000 | n/a | 0.000 | {fumbles / samples:.3f}"
    )

    print("\nCONDITIONAL FIRST-DOWN CONVERSIONS (same card and matchup)")
    for play in PLAYS:
        for distance in (1.0, 3.0, 7.0, 10.0):
            converted = sum(result[3] for result in next(results))
            low, high = _wilson(converted, samples)
            print(
                f"{play.value} & {distance:g} yd: "
                f"{converted}/{samples} = {converted / samples:.3f} "
                f"[{low:.3f}, {high:.3f}]"
            )


def legacy_opponent_decks(
    ai: FootballAI, game_number: int, roster: FootballRoster, *, bonus_cards: int = 0,
) -> tuple[tuple[FootballCardCopy, ...], tuple[FootballCardCopy, ...]]:
    """The pre-shopping rival decks (retired from matches by AI shopping): the
    starting cards plus difficulty extras (2/3/4, growing every 3 weeks) and
    ``bonus_cards`` more per deck, led by the team's strongest players."""
    rng = random.Random(ai.seed ^ (game_number * 0x9E3779B1))
    extra_count = min(
        {FootballAIDifficulty.EASY: 2, FootballAIDifficulty.STANDARD: 3,
         FootballAIDifficulty.HARD: 4}[ai.difficulty],
        1 + (game_number - 1) // 3,
    ) + bonus_cards
    offense, defense = coaches_for_assignment(roster.coach_assignment)
    offense_cards = list(starting_offensive_deck(f"ai:{game_number}"))
    defense_cards = list(starting_defensive_deck(f"ai:{game_number}"))

    def weighted_choice(definitions, *, is_offense: bool):
        coach = offense if is_offense else defense

        def strength(position) -> float:
            return roster.players[position].power * player_contribution_modifier(
                coach.position_modifiers[position] if coach is not None else 0.0,
            )

        leads = sorted({d.lead for d in definitions}, key=lambda p: (-strength(p), p.value))
        pool_size = {FootballAIDifficulty.EASY: 4, FootballAIDifficulty.STANDARD: 3,
                     FootballAIDifficulty.HARD: 2}[ai.difficulty]
        lead = rng.choice(leads[:pool_size])
        return rng.choice([d for d in definitions if d.lead is lead])

    # The pre-shopping decks held only plain cards (no effects).
    plays = tuple(d for d in OFFENSIVE_PLAY_CATALOG.values() if d.effect is None)
    schemes = tuple(d for d in DEFENSIVE_SCHEME_CATALOG.values() if d.effect is None)
    for index in range(extra_count):
        play = weighted_choice(plays, is_offense=True)
        scheme = weighted_choice(schemes, is_offense=False)
        offense_cards.append(FootballCardCopy(
            f"ai:{game_number}:offense:purchased:{index + 1}", play.card_id))
        defense_cards.append(FootballCardCopy(
            f"ai:{game_number}:defense:purchased:{index + 1}", scheme.card_id))
    return tuple(offense_cards), tuple(defense_cards)


def _stop_yards() -> dict:
    """Average yards of each play against each stop result, between average leads."""
    table = {}
    for play in PLAYS:
        for call in PLAIN_CALLS:
            table.setdefault((PLAY_KEYS[play].family, stop_result(call, play)), (
                calculate_play_estimate(REFERENCE_ROSTER, REFERENCE_ROSTER, play, call).expected_yards
            ))
    return table


STOP_YARDS = _stop_yards()
MIXER_FIRST_DOWN_WEIGHT = 4.0  # yards a sure first down is worth to the mixer
PROXIES = ("standard", "greedy", "mixer")


def _proxy_play(proxy: str, state: FootballMatchState, plays) -> OffensivePlayAction:
    """The greedy or mixer proxy's call from its hand (blind estimates only)."""
    def blind(play):
        return calculate_blind_play_estimate(state, play, offense_side=FootballTeamSide.TEAM_A)

    if proxy == "greedy":
        return max(plays, key=lambda play: blind(play).expected_yards)
    likes = call_weights(
        recent_families(state.match_events, FootballTeamSide.TEAM_A),
        HABIT_LEANS[FootballAIDifficulty.STANDARD],
    )

    def score(play):
        estimate = blind(play)
        family = OFFENSIVE_PLAY_CATALOG[play.value].family
        return (estimate.expected_yards
                + MIXER_FIRST_DOWN_WEIGHT * estimate.first_down_probability(state.yards_to_go)
                - sum(
                    likes[stopped] * (
                        STOP_YARDS[family, FootballStopResult.OPEN]
                        - STOP_YARDS[family, family_stop_result(stopped, family)]
                    )
                    for stopped in FootballCardFamily
                ))

    return max(plays, key=score)


def _play_out(state: FootballMatchState, ais, proxy: str = "standard") -> FootballMatchState:
    """Both teams AI-controlled, bonus cards included (never Challenge). With a
    ``proxy`` other than ``standard``, Team A's offensive calls use it."""
    simulator = FootballMatchSimulator(state)
    actions = 0
    while simulator.state.status is FootballMatchStatus.IN_PROGRESS:
        if simulator.state.awaited_action is FootballAwaitedAction.COIN_TOSS:
            simulator.resolve_coin_toss(ais[0].choose_action(simulator.state))  # Team A calls
            actions += 1
            continue
        if simulator.state.awaited_action is FootballAwaitedAction.TOSS_CHOICE:
            winner = 0 if toss_winner(simulator.state) is FootballTeamSide.TEAM_A else 1
            simulator.resolve_toss_choice(ais[winner].choose_toss_choice(simulator.state))
            actions += 1
            continue
        defender = 1 if simulator.state.possession is FootballTeamSide.TEAM_A else 0
        reset = ais[defender].choose_defense_reset(simulator.state)  # Hard only
        if reset is not None:
            simulator.reset_defense(reset)
        current = simulator.state
        if current.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
            actor = 1 if current.possession is FootballTeamSide.TEAM_A else 0
        else:
            actor = 0 if current.possession is FootballTeamSide.TEAM_A else 1
        bonus = ais[actor].choose_bonus_card(current)
        if bonus is not None:
            simulator.resolve_bonus_card(bonus)
            actions += 1
            continue
        if (actor == 0 and proxy != "standard"
                and current.awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY
                and not ais[0].wants_early_field_goal(current)):
            plays = ais[0]._hand_plays(current) or (FALLBACK_PLAY,)
            action = _proxy_play(proxy, current, plays)
        else:
            action = ais[actor].choose_action(current)
        if current.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
            simulator.select_defensive_scheme(action)
        elif current.awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY:
            if action in (FootballFourthDownAction.PUNT, FootballFourthDownAction.FIELD_GOAL):
                simulator.resolve_early_kick(action)
            else:
                simulator.resolve_offensive_play(action)
        elif current.awaited_action is FootballAwaitedAction.FOURTH_DOWN_DECISION:
            simulator.resolve_fourth_down(action)
        elif current.awaited_action is FootballAwaitedAction.CONVERSION:
            play = (
                ais[actor].choose_conversion_card(current)
                if action is FootballConversionAction.TWO_POINT
                else None
            )
            simulator.resolve_conversion(action, play)
        else:
            raise RuntimeError(f"Unexpected action state: {current.awaited_action!r}")
        actions += 1
        if actions > 1500:
            raise RuntimeError("A seeded game exceeded 1,500 actions.")
    return simulator.state


def _new_match(team_a, team_b, seed: int, *, a_decks, b_decks, a_upgrades=(), b_upgrades=(),
               a_coach_power=0.0, b_coach_power=0.0):
    return FootballMatchState(
        team_a=team_a,
        team_b=team_b,
        random_seed=seed,
        team_a_score=0,
        team_b_score=0,
        possession=FootballTeamSide.TEAM_A,
        down=1,
        yards_to_go=10.0,
        offense_field_position=25.0,
        game_clock_seconds=REGULATION_PERIOD_SECONDS,
        period=1,
        awaited_action=FootballAwaitedAction.COIN_TOSS,  # the opening toss
        team_a_offense_deck=FootballDeckState(a_decks[0]),
        team_a_defense_deck=FootballDeckState(a_decks[1]),
        team_b_offense_deck=FootballDeckState(b_decks[0]),
        team_b_defense_deck=FootballDeckState(b_decks[1]),
        team_a_coach_upgrades=a_upgrades,
        team_b_coach_upgrades=b_upgrades,
        team_a_coach_power=a_coach_power,
        team_b_coach_power=b_coach_power,
    )


def _full_game(seed: int, difficulty: FootballAIDifficulty) -> tuple[object, tuple[object, object]]:
    """Two freshly drafted AI teams (current offsets) with week-1 legacy decks."""
    ais = (
        FootballAI(FootballTeamSide.TEAM_A, FootballAIDifficulty.STANDARD, seed + 1, "Team A"),
        FootballAI(FootballTeamSide.TEAM_B, difficulty, seed + 2, "Team B"),
    )
    rosters = tuple(ai.generate_opponent_roster() for ai in ais)
    rosters = (_with_transfers(rosters[0]), rosters[1])
    decks = tuple(legacy_opponent_decks(ai, 1, roster) for ai, roster in zip(ais, rosters))
    state = _new_match(rosters[0], rosters[1], seed, a_decks=decks[0], b_decks=decks[1])
    return _play_out(state, ais), (ais[0], ais[1])


# -- season mode (docs/ai-shopping-proposal.md §6.1) -------------------------------------

LEGACY_POWER_OFFSETS = {
    FootballAIDifficulty.EASY: -0.5, FootballAIDifficulty.STANDARD: 0.0,
    FootballAIDifficulty.HARD: 0.5,
}
WEEK_BUCKETS = (("1-3", range(1, 4)), ("4-6", range(4, 7)), ("7-10", range(7, 11)),
                ("11-13", range(11, 14)))


def _proxy_weeks(seed: int):
    """The human proxy after each of its 13 shops: (roster, decks, coaches, their
    flat power). It has no schedule, so it never buys Win Streak."""
    roster = draft_roster(random.Random(stable_seed(seed, "proxy", "draft")), "Proxy")
    shop = FootballShop(roster, rng=random.Random(stable_seed(seed, "proxy", "shop")))
    policy = FootballAIShopPolicy(
        FootballAIDifficulty.STANDARD, random.Random(stable_seed(seed, "proxy", "policy"))
    )
    weeks = {}
    for week in range(1, FINAL_GAME_NUMBER + 1):
        if week > 1:
            shop.complete_match()
            shop.open_next_visit(week)
        policy.shop_visit(shop)
        weeks[week] = (
            shop.match_roster(), (shop.offensive_deck, shop.defensive_deck),
            coaches := tuple(card.coach_upgrade_effect for card in shop.owned_coach_upgrades),
            match_start_power(coaches, saved_ap=shop.remaining_ap),
        )
    return weeks


def _season_rival(seed: int, week: int, difficulty: FootballAIDifficulty, rivals: str):
    ai_seed = stable_seed(seed, "ai") & 0xFFFFFFFF
    teams = draw_run_ai_teams(random.Random(ai_seed), "Proxy")
    team_id = (
        teams[week - 1] if week <= REGULAR_SEASON_GAMES
        else random.Random(stable_seed(seed, "bracket", week)).choice(teams)
    )
    playoff = playoff_round_for_game(week)
    if rivals == "shopping":
        rival = build_rival(ai_seed, team_id, week, difficulty)
        return (rival.roster, (rival.offensive_deck, rival.defensive_deck), rival.coach_upgrades,
                rival.coach_power)
    ai = FootballAI(FootballTeamSide.TEAM_B, difficulty, ai_seed)
    roster = with_power_bonus(
        draft_roster(ai._rng, ai_team(team_id).name),
        LEGACY_POWER_OFFSETS[difficulty] + (PLAYOFF_POWER_STEP * playoff.value if playoff else 0.0),
    )
    decks = legacy_opponent_decks(ai, week, roster, bonus_cards=playoff.value if playoff else 0)
    return roster, decks, (), 0.0


def _season_run(args):
    seed, difficulty, rivals, proxy_kind = args
    proxy = _proxy_weeks(seed)
    rows = []
    for week in range(1, FINAL_GAME_NUMBER + 1):
        team_b, b_decks, b_upgrades, b_power = _season_rival(seed, week, difficulty, rivals)
        team_a, a_decks, a_upgrades, a_power = proxy[week]
        match_seed = stable_seed(seed, "match", week) & 0xFFFFFFFF
        ais = (
            FootballAI(FootballTeamSide.TEAM_A, FootballAIDifficulty.STANDARD, match_seed + 1),
            FootballAI(FootballTeamSide.TEAM_B, difficulty, match_seed + 2),
        )
        state = _play_out(_new_match(
            team_a, team_b, match_seed, a_decks=a_decks, b_decks=b_decks,
            a_upgrades=a_upgrades, b_upgrades=b_upgrades,
            a_coach_power=a_power, b_coach_power=b_power,
        ), ais, proxy_kind)
        result = state.final_result
        snaps = {side: [event.play_result.yards_gained for event in state.match_events
                        if event.play_result is not None
                        and isinstance(event.action, OffensivePlayAction)
                        and event.possession is side] for side in FootballTeamSide}
        drive_stats = match_team_stats(state.match_events)
        rows.append(dict(
            missed=missed_last_chance(state),
            stopped=_stopped_snaps(state),
            tired=_tired_snaps(state),
            bonus=_bonus_plays(state),
            drive_stats=(drive_stats[FootballTeamSide.TEAM_A], drive_stats[FootballTeamSide.TEAM_B]),
            week=week, win=result.winner is FootballTeamSide.TEAM_A,
            points=(result.team_a_score, result.team_b_score),
            yards=tuple(sum(v) / max(1, len(v)) for v in snaps.values()),
            snaps=sum(len(v) for v in snaps.values()),
            transfers=sum(player.transfer is not None for player in team_b.players.values()),
            coach=len(b_upgrades),
        ))
    return difficulty, rows


def missed_last_chance(state: FootballMatchState) -> FootballTeamSide | None:
    """The team that missed its last chance in regulation (plan step 16), or None.

    Regulation ended (the period-2 clock hit 0) on a snap or bonus card by a team
    that was tied or trailing by 1-3 before it, with the ball where a field goal
    had a real chance (``AI_REAL_FIELD_GOAL_CHANCE``, every bonus): it never kicked.
    """
    events = state.match_events
    for index, event in enumerate(events):
        if event.period != 2 or event.game_clock_seconds != 0 or index == 0:
            continue
        if not isinstance(event.action, (OffensivePlayAction, FootballBonusCardAction)):
            return None
        if event.play_result is not None and event.play_result.conversion_attempt:
            return None
        before = events[index - 1]
        offense = before.possession
        own, other = (
            (before.team_a_score, before.team_b_score)
            if offense is FootballTeamSide.TEAM_A
            else (before.team_b_score, before.team_a_score)
        )
        if not -3 <= own - other <= 0:
            return None
        distance = field_goal_distance_for_position(before.offense_field_position)
        chance = field_goal_success_probability_for_team(state, offense, distance)
        return offense if chance >= AI_REAL_FIELD_GOAL_CHANCE else None
    return None


def _stopped_snaps(state: FootballMatchState) -> tuple[int, int, int]:
    """The proxy's (snaps with a big stop, with a small stop, snaps), tries excluded."""
    results = Counter(
        stop_result(event.play_result.defensive_scheme, event.play_result.offensive_play)
        for event in state.match_events
        if event.possession is FootballTeamSide.TEAM_A and event.play_result is not None
        and isinstance(event.action, OffensivePlayAction)
        and not event.play_result.conversion_attempt
    )
    return (results[FootballStopResult.BIG_STOP], results[FootballStopResult.SMALL_STOP],
            results.total())


ENERGY_BONUS_ACTIONS_ORDER = (
    FootballBonusCardAction.BREATHER,
    FootballBonusCardAction.WATER_BREAK,
    FootballBonusCardAction.SECOND_WIND,
)


def _bonus_plays(state: FootballMatchState) -> dict:
    """Per side: a Counter of bonus card ids played (the team is the copy's owner)."""
    owners = bonus_card_owners(state)
    counts = {side: Counter() for side in FootballTeamSide}
    for event in state.match_events:
        if isinstance(event.action, FootballBonusCardAction):
            counts[owners.get(event.card_copy_id, event.possession)][event.card_id] += 1
    return counts


def _tired_snaps(state: FootballMatchState) -> dict:
    """Per side: (snaps whose played card had a TIRED lead, snaps), energy as
    it was at each snap (strategy step 4)."""
    history = energy_before_events(state)
    counts = {side: [0, 0] for side in FootballTeamSide}
    offense = None
    for index, event in enumerate(state.match_events):
        if isinstance(event.action, DefensiveSchemeAction):
            offense = event.possession
            continue
        result = event.play_result
        if (not isinstance(event.action, OffensivePlayAction) or result is None
                or result.conversion_attempt or offense is None):
            continue
        lead = OFFENSIVE_PLAY_CATALOG[result.offensive_play.value].lead
        counts[offense][1] += 1
        counts[offense][0] += is_tired(history[index][(offense, lead)])
    return counts


def measure_season(runs: int, seed: int, rivals: str, workers: int, proxy: str = "standard") -> None:
    print(f"\nSEASON SAMPLES: Standard-shopping {proxy} proxy vs {rivals} rivals, "
          f"{runs} runs x 13 weeks per difficulty")
    jobs = [(seed + run, difficulty, rivals, proxy) for difficulty in FootballAIDifficulty
            for run in range(runs)]
    results = list(_ordered_map(_season_run, jobs, workers, chunksize=2))
    by_difficulty: dict = {}
    for difficulty, rows in results:
        by_difficulty.setdefault(difficulty, []).extend(rows)
    print("rival | games | win rate | " + " | ".join(f"weeks {n}" for n, _ in WEEK_BUCKETS)
          + " | points proxy; rival | yards/snap proxy; rival | snaps/game")
    for difficulty in FootballAIDifficulty:
        rows = by_difficulty[difficulty]
        n = len(rows)

        def rate(subset):
            return sum(row["win"] for row in subset) / max(1, len(subset))

        print(f"{difficulty.value} | {n} | {rate(rows):.3f} | " + " | ".join(
            f"{rate([r for r in rows if r['week'] in weeks]):.3f}" for _, weeks in WEEK_BUCKETS)
            + f" | {sum(r['points'][0] for r in rows) / n:.1f}; {sum(r['points'][1] for r in rows) / n:.1f}"
            + f" | {sum(r['yards'][0] for r in rows) / n:.2f}; {sum(r['yards'][1] for r in rows) / n:.2f}"
            + f" | {sum(r['snaps'] for r in rows) / n:.1f}")
    print("\nmissed last chances (regulation ended on a snap by a team tied or down 1-3 "
          "with a real field-goal chance): proxy; rival")
    for difficulty in FootballAIDifficulty:
        rows = by_difficulty[difficulty]
        print(f"{difficulty.value} | " + "; ".join(
            str(sum(r["missed"] is side for r in rows)) for side in FootballTeamSide))
    print("\nproxy snaps that met a big stop | a small stop")
    for difficulty in FootballAIDifficulty:
        rows = by_difficulty[difficulty]
        big, small, snaps = (sum(r["stopped"][i] for r in rows) for i in range(3))
        print(f"{difficulty.value} | {big / max(1, snaps):.1%} | {small / max(1, snaps):.1%}")
    print("\nplayed cards with a TIRED lead (energy at the snap): proxy; rival")
    for difficulty in FootballAIDifficulty:
        rows = by_difficulty[difficulty]
        shares = []
        for side in FootballTeamSide:
            tired = sum(r["tired"][side][0] for r in rows)
            snaps = sum(r["tired"][side][1] for r in rows)
            shares.append(f"{tired / max(1, snaps):.1%}")
        print(f"{difficulty.value} | " + "; ".join(shares))
    print("\nbonus cards played per game: proxy; rival (energy cards: "
          + ", ".join(action.value for action in ENERGY_BONUS_ACTIONS_ORDER) + ")")
    for difficulty in FootballAIDifficulty:
        rows = by_difficulty[difficulty]
        n = max(1, len(rows))
        cells = []
        for side in FootballTeamSide:
            total = sum(sum(r["bonus"][side].values()) for r in rows) / n
            energy = "/".join(f"{sum(r['bonus'][side][a.value] for r in rows) / n:.2f}"
                              for a in ENERGY_BONUS_ACTIONS_ORDER)
            cells.append(f"{total:.2f} ({energy})")
        print(f"{difficulty.value} | " + "; ".join(cells))
    print_season_drive_stats(by_difficulty)
    print("\nrival Transfers (share with 1+ / mean) and coach upgrades (mean), by week")
    print("rival | " + " | ".join(f"W{week}" for week in range(1, FINAL_GAME_NUMBER + 1)))
    for difficulty in FootballAIDifficulty:
        cells = []
        for week in range(1, FINAL_GAME_NUMBER + 1):
            rows = [r for r in by_difficulty[difficulty] if r["week"] == week]
            cells.append(f"{sum(r['transfers'] > 0 for r in rows) / len(rows):.0%}/"
                         f"{sum(r['transfers'] for r in rows) / len(rows):.1f}/"
                         f"{sum(r['coach'] for r in rows) / len(rows):.1f}")
        print(f"{difficulty.value} | " + " | ".join(cells))
    if rivals == "shopping":
        print("\nweek-13 rival build time (ms, 20 builds): median | worst")
        saved = {}
        for difficulty in FootballAIDifficulty:
            times = []
            saved[difficulty] = []
            for index in range(20):
                start = time.perf_counter()
                rival = build_rival(seed + index, "herons", FINAL_GAME_NUMBER, difficulty)
                saved[difficulty].append(rival.saved_ap)
                times.append(1000 * (time.perf_counter() - start))
            times.sort()
            print(f"{difficulty.value} | {times[10]:.0f} | {times[-1]:.0f}")
        print("\nAP those rivals carried out of each shop (mean), before weeks 1-12")
        for difficulty, shops in saved.items():
            print(f"{difficulty.value} | " + " | ".join(
                f"{sum(week) / len(week):.1f}" for week in zip(*shops)))


def print_season_drive_stats(by_difficulty: dict) -> None:
    """The playtest log's match stats for the proxy (and its rivals) by week bucket."""
    print("\nMATCH STATS by week bucket (same definitions as the playtest log; "
          "gains are shares of snaps)")
    print("rival | weeks | side | scoring-drive rate | points/drive | three-and-out rate | "
          "yards/snap | " + " | ".join(GAIN_BUCKETS) + " | breakaways/game | drives/game")
    for difficulty in FootballAIDifficulty:
        for name, weeks in (("all", range(1, FINAL_GAME_NUMBER + 1)), *WEEK_BUCKETS):
            rows = [r for r in by_difficulty[difficulty] if r["week"] in weeks]
            for side, label in ((0, "proxy"), (1, "rival")):
                total = TeamMatchStats()
                for row in rows:
                    total.add(row["drive_stats"][side])
                games = max(1, total.games)
                shares = total.bucket_shares()
                print(f"{difficulty.value} | {name} | {label} | {total.scoring_drive_rate:.1%} | "
                      f"{total.points_per_drive:.2f} | {total.three_and_out_rate:.1%} | "
                      f"{total.yards_per_snap:.2f} | "
                      + " | ".join(f"{shares[bucket]:.1%}" for bucket in GAIN_BUCKETS)
                      + f" | {total.breakaways / games:.2f} | {total.drives / games:.1f}")


_K = FootballPlayerPerkKind
# Intended tiers (docs/player-perks-proposal.md §3): fires per team per game.
INTENDED_TIERS = {
    **{kind: "frequent" for kind in (
        _K.HURRY_UP_CAPTAIN, _K.POCKET_PRESENCE, _K.CHECKDOWN, _K.OUTLET_REPEAT, _K.DOWNHILL,
        _K.DECOY, _K.MOTION_JUMP, _K.TEMPO_READ, _K.PULL_LEAD, _K.SCREEN_WALL, _K.EDGE_SET,
        _K.COLLAPSE, _K.FIT_AND_SHED, _K.CAPTAINS_ADJUSTMENT, _K.READ_KEYS, _K.KEEP_IT_INBOUNDS,
        _K.NICKEL_LOCK, _K.DEEP_LOCK, _K.SAFETY_BLITZ, _K.DOWNHILL_FILL,
        _K.WAKES_UP_LATE, _K.MOMENTUM, _K.FRESH_LEGS, _K.INSPIRE, _K.SIDELINE_HELP,
    )},
    **{kind: "moderate" for kind in (
        _K.HOT_HAND, _K.CLOSER, _K.RELEASE_READ, _K.FOUR_MINUTE_DRILL, _K.CONTAIN,
        _K.STUNT_SACK, _K.SHORT_FIELD, _K.SUDDEN_CHANGE,
    )},
    **{kind: "rare" for kind in (
        _K.OPTION_LEDGER, _K.ORBIT_BREAKAWAY, _K.FALL_FORWARD,
        _K.CONTESTED_CATCH, _K.MOVE_THE_STICKS, _K.PYLON_REACH, _K.PASS_PRO, _K.BREATHING_ROOM,
        _K.KICK_RUSH, _K.HOLD_THE_LINE, _K.BRACKET,
        _K.LAST_LINE, _K.TIP_DRILL, _K.RANGE_DENIAL,
        # Very Rare Transfer perks: big moments, about 0.3-1.0 a game.
        _K.SHORT_MEMORY, _K.SECOND_GEAR, _K.SPECTACULAR_GRAB, _K.PUSH_THE_PILE,
        _K.WRECKING_BALL, _K.FILM_STUDY, _K.HOUSE_CALL, _K.ANGLE_TACKLE,
    )},
}
# A rate is "far outside" its tier when it leaves these generous bands.
FAR_OUTSIDE = {"frequent": (1.0, 99.0), "moderate": (0.4, 4.0), "rare": (0.0, 2.0)}


def _game_sample(job) -> dict:
    """One full game's figures (``job`` is (seed, difficulty, perks))."""
    seed, difficulty, perks = job
    state, _ = _full_game(seed, difficulty)
    result = state.final_result
    if result is None:
        raise RuntimeError("A sampled game has no final result.")
    snaps = [event.play_result for event in state.match_events
             if event.play_result is not None and isinstance(event.action, OffensivePlayAction)]
    fires: Counter = Counter()
    carriers: Counter = Counter()
    if perks:
        for side in FootballTeamSide:
            for kind in football_perk_context.team_perks(state, side):
                carriers[kind] += 1
        for event in state.match_events:
            for activation in event.perk_activations:
                if not activation.applied:
                    fires[activation.kind] += 1
    return dict(
        score_a=result.team_a_score,
        score_b=result.team_b_score,
        win_a=result.winner is FootballTeamSide.TEAM_A,
        plays=float(sum(event.play_result is not None for event in state.match_events)),
        drives=sum(isinstance(event.action, DefensiveSchemeAction) for event in state.match_events),
        two_points=sum(
            event.action is FootballConversionAction.TWO_POINT for event in state.match_events
        ),
        overtime=any(event.period >= 3 for event in state.match_events),
        yards=[snap.yards_gained for snap in snaps],
        turnovers=sum(snap.turnover for snap in snaps),
        big20=sum(snap.yards_gained >= 20 for snap in snaps),
        big40=sum(snap.yards_gained >= 40 for snap in snaps),
        breakaways=sum(snap.breakaway for snap in snaps),
        long_tds=sum(
            snap.points_scored >= 6 and not snap.turnover and snap.yards_gained >= 20
            for snap in snaps
        ),
        fires=fires,
        carriers=carriers,
    )


def measure_games(games: int, seed: int, *, perks: bool = True, workers: int = 1) -> None:
    print(f"\nSEEDED FULL-GAME AI SAMPLES (player perks {'ON' if perks else 'OFF'})")
    print(
        "Team A is Standard; Team B is the listed difficulty.\n"
        "opponent difficulty | games | Team A win rate | points/game A; B | combined points/game "
        "(mean; median; 10th-90th pct) | offensive snaps/game | total drives/game | "
        "2-point attempts/game | overtime games | yards/snap | turnovers/game | "
        "20+ gains/game | 40+ gains/game | breakaways/game | TDs of 20+ yds/game"
    )
    fires: Counter = Counter()
    carriers: Counter = Counter()
    results = _ordered_map(_game_sample, [
        (seed + difficulty_index * 1_000_000 + index, difficulty, perks)
        for difficulty_index, difficulty in enumerate(FootballAIDifficulty)
        for index in range(games)
    ], workers)
    for difficulty in FootballAIDifficulty:
        combined_points: list[float] = []
        points_a = points_b = 0
        wins_a = 0
        plays: list[float] = []
        two_point_attempts = 0
        overtime_games = 0
        drive_count = 0
        snap_yards: list[float] = []
        turnovers = big20 = big40 = breakaways = long_tds = 0
        for _ in range(games):
            game = next(results)
            combined_points.append(float(game["score_a"] + game["score_b"]))
            points_a += game["score_a"]
            points_b += game["score_b"]
            wins_a += game["win_a"]
            plays.append(game["plays"])
            drive_count += game["drives"]
            two_point_attempts += game["two_points"]
            overtime_games += game["overtime"]
            snap_yards += game["yards"]
            turnovers += game["turnovers"]
            big20 += game["big20"]
            big40 += game["big40"]
            breakaways += game["breakaways"]
            long_tds += game["long_tds"]
            fires.update(game["fires"])
            carriers.update(game["carriers"])
        ordered_points = sorted(combined_points)
        median = ordered_points[len(ordered_points) // 2]
        p10 = ordered_points[int((len(ordered_points) - 1) * 0.10)]
        p90 = ordered_points[int((len(ordered_points) - 1) * 0.90)]
        print(
            f"{difficulty.value} | {games} | {wins_a / games:.3f} | "
            f"{points_a / games:.2f}; {points_b / games:.2f} | "
            f"{sum(combined_points) / games:.2f}; {median:.0f}; {p10:.0f}-{p90:.0f} | "
            f"{sum(plays) / games:.1f} | {drive_count / games:.2f} | "
            f"{two_point_attempts / games:.2f} | {overtime_games} | "
            f"{sum(snap_yards) / max(1, len(snap_yards)):.2f} | {turnovers / games:.2f} | "
            f"{big20 / games:.2f} | {big40 / games:.2f} | {breakaways / games:.2f} | "
            f"{long_tds / games:.2f}"
        )
    if perks:
        print("\nPERK FIRES PER CARRYING TEAM PER GAME (all difficulties; * = far outside its tier)")
        print("perk | intended tier | carrier games | fires/game")
        for kind in sorted(INTENDED_TIERS, key=lambda item: -fires[item] / max(1, carriers[item])):
            tier = INTENDED_TIERS[kind]
            rate = fires[kind] / max(1, carriers[kind])
            low, high = FAR_OUTSIDE[tier]
            flag = " *" if not low <= rate <= high else ""
            print(f"{kind.value} | {tier} | {carriers[kind]} | {rate:.2f}{flag}")


def disable_player_perks() -> None:
    """Every roster reports no perks, so no perk can fire anywhere."""
    global _PERKS_DISABLED
    _PERKS_DISABLED = True
    football_perk_context._roster_perks = lambda slots: ()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=5_000)
    parser.add_argument("--games", type=int, default=300)
    parser.add_argument("--seed", type=int, default=20261114)
    parser.add_argument("--perks", choices=("on", "off"), default="on")
    parser.add_argument("--skip-plays", action="store_true", help="Only run the full-game samples.")
    parser.add_argument("--season", action="store_true",
                        help="Play whole seasons with the Standard-shopping human proxy.")
    parser.add_argument("--rivals", choices=("shopping", "legacy"), default="shopping")
    parser.add_argument("--proxy", choices=PROXIES, default="standard",
                        help="How the season proxy calls its plays (see above).")
    parser.add_argument("--runs", type=int, default=100, help="Season runs per difficulty.")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1,
                        help="Processes to play on (default: every core). Results do not depend on it.")
    parser.add_argument(
        "--transfers", default="",
        help="Team A Transfers, e.g. QB,O_LINE:very_rare (Rare unless :very_rare).",
    )
    args = parser.parse_args()
    for item in filter(None, args.transfers.split(",")):
        name, _, tier = item.partition(":")
        try:
            TEAM_A_TRANSFERS[FootballPosition[name.strip().upper()]] = FootballTransferTier(
                tier.strip().lower() or "rare"
            )
        except (KeyError, ValueError):
            parser.error(f"Unknown transfer {item!r}; use a position name and rare/very_rare.")
    if args.samples < 1 or args.games < 1 or args.workers < 1:
        parser.error("--samples, --games, and --workers must be positive.")
    if args.perks == "off":
        disable_player_perks()
    if args.season:
        measure_season(args.runs, args.seed, args.rivals, args.workers, args.proxy)
        return
    if not args.skip_plays:
        measure_plays(args.samples, args.seed, args.workers)
    measure_games(args.games, args.seed, perks=args.perks == "on", workers=args.workers)


if __name__ == "__main__":
    main()
