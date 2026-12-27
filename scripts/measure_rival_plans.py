"""How much does a rival's team look like its head coaches (plan step 32)?

Builds many rivals and reports, by difficulty, week, and head coach: the runs' and passes'
share of the offense deck, the biggest play's and the main leader's share, the same for the
defense, how much of the team fits its plan, unspent AP, and how different two rivals are.
``--before`` builds them without plans, exactly as before step 32, and measures them against
the plan they would have had. ``--games`` plays seasons instead and gives each plan's win rate
against a stand-in for the human, and ``--time`` the slowest builds.
Results: docs/rival-plans.md.

    .venv/bin/python scripts/measure_rival_plans.py
    .venv/bin/python scripts/measure_rival_plans.py --before
    .venv/bin/python scripts/measure_rival_plans.py --games 40 --proxy learner
    .venv/bin/python scripts/measure_rival_plans.py --time
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from collections import Counter, defaultdict
from itertools import combinations
from multiprocessing import get_context
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import measure_football_balance as balance
from scripts.measure_shop_builds import _quick
from src.engine import football_ai_shop
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import FootballRivalTeam, RivalBuild, rival_plans, stable_seed
from src.engine.football_ai_teams import AI_TEAM_CATALOG, draw_run_ai_teams
from src.engine.football_coaches import DEFENSIVE_POSITIONS, OFFENSIVE_POSITIONS, coach_for_id
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import FootballCardFamily
from src.engine.football_playoffs import REGULAR_SEASON_GAMES
from src.engine.football_rival_plans import DEFENSE_PLANS, OFFENSE_PLANS, RivalPlan

WEEKS = (4, 8, 11)
F = FootballCardFamily


def side_report(rival: FootballRivalTeam, plan: RivalPlan, offense: bool) -> dict:
    """One side of a built rival against its plan."""
    deck, catalog, positions = (
        (rival.offensive_deck, OFFENSIVE_PLAY_CATALOG, OFFENSIVE_POSITIONS) if offense
        else (rival.defensive_deck, DEFENSIVE_SCHEME_CATALOG, DEFENSIVE_POSITIONS))
    cards = [catalog[card.card_id] for card in deck if card.card_id in catalog]
    plays, leads = Counter(card.family for card in cards), Counter(card.lead for card in cards)
    perks = [perk for position in positions for perk in rival.roster.players[position].perks]
    return dict(
        coach=plan.coach.value, plan=plan.plan_id,
        shares=tuple(plays[family] / len(cards) for family in F),
        runs=sum(plays[family] for family in F if family.is_run) / len(cards),
        top=max(plays.values()) / len(cards), lead=max(leads.values()) / len(cards),
        off_plan=sum(abs(plays[f] / len(cards) - plan.plays[f]) for f in F) / 2,
        perks=sum(perk in plan.perks for perk in perks),
        coaches=sum(coach.upgrade_id in plan.coaches for coach in rival.coach_upgrades),
        cards=sum(card.family in plan.main_plays or card.effect in plan.cards for card in cards) / len(cards),
        versions=sum(card.effect in plan.cards for card in cards),
        staff=frozenset(coach.upgrade_id for coach in rival.coach_upgrades),
        ap=rival.unspent_ap,
    )


def _build(job) -> list:
    seed, team_id, week, difficulty, before = job
    plans = rival_plans(seed, team_id)
    if before:
        football_ai_shop.rival_plans = lambda *_: None
    rival = RivalBuild(seed, team_id, week, difficulty).finish()
    football_ai_shop.rival_plans = rival_plans
    return [difficulty, week, side_report(rival, plans.offense, True), side_report(rival, plans.defense, False)]


def apart(first: dict, second: dict) -> float:
    """How different two rivals' decks are: 0 the same mix of plays, 1 nothing in common."""
    return sum(abs(a - b) for a, b in zip(first["shares"], second["shares"])) / 2


def _mean(rows, key) -> float:
    return sum(row[key] for row in rows) / max(1, len(rows))


def measure_builds(count: int, seed: int, workers: int, before: bool) -> None:
    jobs = [
        (seed + index // len(AI_TEAM_CATALOG), AI_TEAM_CATALOG[index % len(AI_TEAM_CATALOG)].team_id, week, difficulty, before)
        for difficulty in FootballAIDifficulty for week in WEEKS for index in range(count)
    ]
    with get_context("spawn").Pool(workers) as pool:
        built = pool.map(_build, jobs, chunksize=8)
    print(f"RIVALS {'BEFORE' if before else 'AFTER'} STEP 32: {count} a row's difficulty and week")
    for title, side in (("OFFENSE", 2), ("DEFENSE", 3)):
        print(f"\n## {title}\n\n| Rival | Week | Head coach | Runs | Biggest play | Main leader | Off plan | "
              "Fitting perks of 4 | Fitting assistant coaches | Fitting cards | Unspent AP |")
        print("|---|---|---|---|---|---|---|---|---|---|---|")
        for difficulty in FootballAIDifficulty:
            for week in WEEKS:
                rows = [row[side] for row in built if row[0] is difficulty and row[1] == week]
                groups = [("All", rows)]
                if week == WEEKS[-1]:
                    by_coach = defaultdict(list)
                    for row in rows:
                        by_coach[coach_for_id(row["coach"]).name].append(row)
                    groups += sorted(by_coach.items())
                for name, group in groups:
                    print(f"| {difficulty.value} | {week} | {name} | {_mean(group, 'runs'):.0%} | {_mean(group, 'top'):.0%} | "
                          f"{_mean(group, 'lead'):.0%} | {_mean(group, 'off_plan'):.2f} | {_mean(group, 'perks'):.1f} | "
                          f"{_mean(group, 'coaches'):.1f} | {_mean(group, 'cards'):.0%} | {_mean(group, 'ap'):.1f} |")
    print("\n## How different two week-11 rivals are (0 the same, 1 nothing in common)\n")
    print("| Rival | Offense decks: any two | Same plan | Defense decks: any two | Same plan | Assistant coaches shared, any two (of 5) | Same plans' |")
    print("|---|---|---|---|---|---|---|")
    for difficulty in FootballAIDifficulty:
        cells = []
        shared = []
        for side in (2, 3):
            rows = [row[side] for row in built if row[0] is difficulty and row[1] == WEEKS[-1]]
            pairs = list(combinations(rows, 2))
            same = [pair for pair in pairs if pair[0]["plan"] == pair[1]["plan"]]
            cells += [f"{sum(apart(*p) for p in group) / max(1, len(group)):.2f}" for group in (pairs, same)]
            shared = [f"{sum(len(a['staff'] & b['staff']) for a, b in group) / max(1, len(group)):.2f}" for group in (pairs, same)]
        print(f"| {difficulty.value} | " + " | ".join(cells + shared) + " |")
    popular = Counter(coach for row in built if row[1] == WEEKS[-1] for coach in row[2]["staff"])
    total = sum(row[1] == WEEKS[-1] for row in built)
    print("\nMost owned assistant coaches, week 11: "
          + ", ".join(f"{name} {number / total:.0%}" for name, number in popular.most_common(10)))


def _season(job) -> list[dict]:
    seed, difficulty, proxy = job
    ai_seed = stable_seed(seed, "ai") & 0xFFFFFFFF
    teams = draw_run_ai_teams(random.Random(ai_seed), "Proxy")
    rows = []
    for row in balance._season_run((seed, difficulty, "shopping", proxy))[1]:
        week = row["week"]
        team_id = teams[week - 1] if week <= REGULAR_SEASON_GAMES else random.Random(
            stable_seed(seed, "bracket", week)).choice(teams)
        plans = rival_plans(ai_seed, team_id)
        rows.append(dict(difficulty=difficulty, week=week, win=not row["win"], offense=plans.offense.plan_id,
                         defense=plans.defense.plan_id, points=row["points"][1] - row["points"][0]))
    return rows


def measure_games(runs: int, seed: int, workers: int, proxy: str, difficulties) -> None:
    jobs = [(seed + run, difficulty, proxy) for run in range(runs) for difficulty in difficulties]
    with get_context("spawn").Pool(workers, initializer=_quick) as pool:
        rows = [row for season in pool.imap_unordered(_season, jobs) for row in season]
    print(f"RIVAL WIN RATE BY PLAN against the {proxy} stand-in, {runs} seasons a difficulty")
    print("\n| Plan | Head coach | Games | Rival wins | Points a game | From week 6 |\n|---|---|---|---|---|---|")
    for side, plans in (("offense", OFFENSE_PLANS), ("defense", DEFENSE_PLANS)):
        for plan in plans:
            mine = [row for row in rows if row[side] == plan.plan_id]
            late = [row for row in mine if row["week"] >= 6]
            print(f"| {plan.plan_id} | {coach_for_id(plan.coach.value).name} | {len(mine)} | {_mean(mine, 'win'):.0%} | "
                  f"{_mean(mine, 'points'):+.1f} | {_mean(late, 'win'):.0%} |")
    for difficulty in difficulties:
        mine = [row for row in rows if row["difficulty"] is difficulty]
        print(f"{difficulty.value}: the stand-in wins {1 - _mean(mine, 'win'):.1%} of {len(mine)}")


def measure_time(count: int, seed: int) -> None:
    print("| Rival | Week | Typical build | Slowest | Slowest single shop visit |\n|---|---|---|---|---|")
    for difficulty in FootballAIDifficulty:
        for week in (8, 13):
            builds, steps = [], []
            for index in range(count):
                build = RivalBuild(seed + index, AI_TEAM_CATALOG[index].team_id, week, difficulty)
                total, done = 0.0, False
                while not done:
                    start = time.process_time()
                    done = build.step()
                    steps.append(time.process_time() - start)
                    total += steps[-1]
                builds.append(total)
            builds.sort()
            print(f"| {difficulty.value} | {week} | {1000 * builds[count // 2]:.0f} ms | {1000 * builds[-1]:.0f} ms | "
                  f"{1000 * max(steps):.0f} ms |")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rivals", type=int, default=200, help="rivals a difficulty and week")
    parser.add_argument("--before", action="store_true", help="without plans, as before step 32")
    parser.add_argument("--games", type=int, default=0, metavar="SEASONS", help="play seasons: each plan's win rate")
    parser.add_argument("--proxy", choices=balance.PROXIES, default="greedy")
    parser.add_argument("--difficulty", nargs="*", type=FootballAIDifficulty, default=list(FootballAIDifficulty))
    parser.add_argument("--time", action="store_true", help="how long building takes")
    parser.add_argument("--seed", type=int, default=32)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.time:
        measure_time(min(args.rivals, 30), args.seed)
    elif args.games:
        measure_games(args.games, args.seed, args.workers, args.proxy, args.difficulty)
    else:
        measure_builds(args.rivals, args.seed, args.workers, args.before)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
