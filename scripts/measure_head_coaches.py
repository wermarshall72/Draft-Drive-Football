"""How much is each head coach worth? A seeded check on the real match engine.

Whole matches between two equal teams of average drafted players with the starting decks, no
perks, and no other coaches: one team has one head coach. The tested team is Team A in half
the games, and the Standard AI plays both. It counts its offense coach's yards when it picks
a play, as it counts perks, but never repeats a defense call on purpose, so Same Call is
measured twice: "by chance", and "on purpose" (it repeats its last call whenever its hand
allows, as a player who hired that coach would).

``--builds`` instead plays three different builds (deck and player perks) for each coach
against a plain starting team, with and without the coach: what it adds to each.
Results: docs/head-coach-balance.md.

    .venv/bin/python scripts/measure_head_coaches.py
    .venv/bin/python scripts/measure_head_coaches.py --builds
    .venv/bin/python scripts/measure_head_coaches.py --coaches run_heavy --value 2.5
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections import Counter
from dataclasses import dataclass, replace
from math import sqrt
from multiprocessing import get_context
from pathlib import Path
from types import MappingProxyType

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.measure_football_balance import _new_match, _play_out
from src.engine import football_coaches
from src.engine.football import FootballCardCopy
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import stable_seed
from src.engine.football_coaches import FootballCoachKind, FootballCoachSide, coach_for_id
from src.engine.football_decks import STARTING_DEFENSIVE_ACTIONS, STARTING_OFFENSIVE_ACTIONS
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    FootballCardFamily,
    FootballPlayerPerkKind as K,
    FootballPosition,
    FootballTeamSide,
)
from src.engine.football_perk_context import opponent, perk_history
from src.engine.football_player_catalog import DRAFT_BASE_STATS
from src.engine.football_roster import (
    FootballCoach,
    FootballCoachAssignment,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)

NONE = "none"
ON_PURPOSE = "same_call+"  # Same Call, repeating calls whenever the hand allows
START = tuple(action.value for action in STARTING_OFFENSIVE_ACTIONS)
START_CALLS = tuple(action.value for action in STARTING_DEFENSIVE_ACTIONS)


@dataclass(frozen=True)
class Build:
    name: str
    coach: str
    offense: tuple[str, ...] = START
    defense: tuple[str, ...] = START_CALLS
    perks: tuple[tuple[FootballPosition, K], ...] = ()


_P = FootballPosition
BUILDS = (
    Build("Power runs: inside runs led by the RB and OL", "run_heavy", (
        "inside_run_rb", "inside_run_rb", "inside_run_rb", "inside_run_ol", "inside_run_ol",
        "inside_run_ol", "outside_run_rb", "short_pass_rb"), perks=((_P.RB, K.BROKEN_RECORD), (_P.O_LINE, K.BULLDOZER))),
    Build("Speed: outside runs, red-zone and grows cards", "run_heavy", (
        "outside_run_qb_grows", "outside_run_wr_grows", "outside_run_rb_red_zone", "outside_run_qb",
        "outside_run_wr", "inside_run_rb", "deep_pass_qb", "deep_pass_wr"),
        perks=((_P.QB, K.HOME_RUN), (_P.WR, K.BULLDOZER))),
    Build("Run first: half runs, half short passes, and the clock", "run_heavy", (
        "inside_run_rb", "inside_run_ol", "outside_run_rb", "outside_run_wr", "short_pass_wr",
        "short_pass_wr", "short_pass_ol", "short_pass_rb"), perks=((_P.RB, K.CLOCK_KILLER), (_P.WR, K.SPARK_PLUG))),
    Build("One of each: all four plays, a Wild Card", "many_plays",
          perks=((_P.RB, K.WILD_CARD), (_P.WR, K.WILD_CARD))),
    Build("Pass spread: three short, three deep, two runs", "many_plays", (
        "short_pass_wr", "short_pass_rb", "short_pass_qb", "deep_pass_qb", "deep_pass_wr", "deep_pass_ol",
        "inside_run_ol", "outside_run_rb"), perks=((_P.WR, K.SKY_HIGH), (_P.QB, K.HOME_RUN))),
    Build("Two stars: the RB and WR lead all four plays", "many_plays", (
        "inside_run_rb", "outside_run_rb", "short_pass_rb", "deep_pass_rb", "inside_run_wr", "outside_run_wr",
        "short_pass_wr", "deep_pass_wr"), perks=((_P.RB, K.IRON_MAN), (_P.WR, K.IRON_MAN))),
    Build("Ball hawks: two Ball Hawks lead every call", "takeaways", defense=(
        "stop_inside_run_lb", "stop_outside_run_lb", "stop_short_pass_lb", "stop_deep_pass_lb",
        "stop_inside_run_cb", "stop_outside_run_cb", "stop_short_pass_cb", "stop_deep_pass_cb"),
        perks=((_P.LINEBACKERS, K.BALL_HAWK), (_P.CORNERBACKS, K.BALL_HAWK))),
    Build("Shapeshifter: a new call every drive", "takeaways",
          perks=((_P.SAFETIES, K.SHAPESHIFTER), (_P.D_LINE, K.SHAPESHIFTER))),
    Build("Bend, don't break: Last Stand and Brick Wall", "takeaways",
          perks=((_P.D_LINE, K.BRICK_WALL), (_P.SAFETIES, K.LAST_STAND))),
    Build("Run wall: mostly inside-run calls", ON_PURPOSE, defense=(
        "stop_inside_run_dl", "stop_inside_run_dl", "stop_inside_run_lb", "stop_inside_run_lb",
        "stop_inside_run_s", "stop_outside_run_cb", "stop_short_pass_lb", "stop_deep_pass_s"),
        perks=((_P.D_LINE, K.STUBBORN), (_P.LINEBACKERS, K.BRICK_WALL))),
    Build("No-fly zone: mostly deep-pass calls", ON_PURPOSE, defense=(
        "stop_deep_pass_s", "stop_deep_pass_s", "stop_deep_pass_cb", "stop_deep_pass_cb",
        "stop_deep_pass_dl", "stop_short_pass_cb", "stop_inside_run_lb", "stop_outside_run_s"),
        perks=((_P.SAFETIES, K.STUBBORN), (_P.CORNERBACKS, K.NO_FLY))),
    Build("Two-way: half short-pass calls, half outside-run calls", ON_PURPOSE, defense=(
        "stop_short_pass_lb", "stop_short_pass_lb", "stop_short_pass_cb", "stop_short_pass_cb",
        "stop_outside_run_s", "stop_outside_run_s", "stop_outside_run_cb", "stop_outside_run_lb"),
        perks=((_P.LINEBACKERS, K.BRUISER), (_P.SAFETIES, K.CLOSER))),
)


class RepeatingAI(FootballAI):
    """The Standard AI, but it repeats its last call whenever its hand allows."""

    def _choose_defensive_scheme(self, state, schemes):
        last = perk_history(state).last_call(self.team_side)
        same = tuple(scheme for scheme in schemes if DEFENSIVE_SCHEME_FAMILIES[scheme] is last)
        return super()._choose_defensive_scheme(state, same or schemes)


def team(name: str, coach: str = NONE, perks=()) -> FootballRoster:
    power, volatility, stamina = DRAFT_BASE_STATS
    held = dict(perks)
    # The other side's seat holds a coach that ``_use`` has made worth nothing.
    assignment = None if coach == NONE else (
        FootballCoachAssignment(coach.rstrip("+"), "takeaways")
        if coach_for_id(coach.rstrip("+")).side is FootballCoachSide.OFFENSE
        else FootballCoachAssignment("many_plays", coach.rstrip("+"))
    )
    return FootballRoster(
        team_name=name,
        players={
            slot: FootballPlayer(
                name=f"{name} {slot.value}", position=slot, power=float(power),
                volatility=volatility / 100, stamina=stamina / 100,
                perks=(held[slot],) if slot in held else (),
            )
            for slot in FootballPosition
        },
        coach=FootballCoach(name),
        special_teams=FootballSpecialTeams(name),
        coach_assignment=assignment,
    )


_CATALOG = dict(football_coaches.COACHES_BY_ID)


def _use(coach: str, value: float | None) -> None:
    """In this process, make every coach but the tested one worth nothing."""
    name = coach.rstrip("+")
    football_coaches.COACHES_BY_ID = MappingProxyType({
        coach_id: profile if coach_id == name and value is None
        else replace(profile, value=value if coach_id == name else 1e-9)
        for coach_id, profile in _CATALOG.items()
    })


def _deck(letter: str, side: str, cards: tuple[str, ...]) -> tuple[FootballCardCopy, ...]:
    return tuple(FootballCardCopy(f"{letter}:{side}:{card}:{index}", card) for index, card in enumerate(cards, 1))


def play_match(coach: str, seed: int, number: int, build: Build | None = None):
    """One match: (final state, the tested team's side). The seed does not depend on the
    coach, so every row plays the same matches."""
    match_seed = stable_seed(seed, "head_coach", number) & 0xFFFFFFFF
    side = FootballTeamSide.TEAM_A if number % 2 == 0 else FootballTeamSide.TEAM_B
    rosters = [team("Tested", coach, build.perks if build else ()), team("Other")]
    decks = [(build.offense, build.defense) if build else (START, START_CALLS), (START, START_CALLS)]
    if side is FootballTeamSide.TEAM_B:
        rosters.reverse()
        decks.reverse()
    state = _new_match(*rosters, match_seed, **{
        f"{letter}_decks": (_deck(letter, "offense", offense), _deck(letter, "defense", defense))
        for letter, (offense, defense) in zip("ab", decks)
    })
    repeats = coach.endswith("+") or (build is not None and build.coach.endswith("+"))
    ais = tuple(
        (RepeatingAI if repeats and owner is side else FootballAI)(
            owner, FootballAIDifficulty.STANDARD, match_seed + offset)
        for offset, owner in enumerate(FootballTeamSide, start=1)
    )
    return _play_out(state, ais), side


def times_worked(coach: str, state, side: FootballTeamSide) -> int:
    """How often the coach's rule changed a result: yards on a gain, or any takeaway."""
    history = perk_history(state)
    kind = coach.rstrip("+")
    if kind == NONE:
        return 0
    if kind == FootballCoachKind.TAKEAWAYS.value:
        return sum(snap.turnover for snap in history.snaps if snap.team is opponent(side))
    count, seen, previous, repeated = 0, set(), None, {}
    for drive, (owner, family) in enumerate(history.calls):
        if owner is side:
            repeated[drive] = family is previous
            previous = family
    for snap in history.snaps:
        if snap.reversed:
            continue
        gain = snap.yards > 0 and not snap.turnover
        if kind == FootballCoachKind.SAME_CALL.value:
            count += gain and snap.team is opponent(side) and repeated.get(snap.drive, False)
        elif snap.team is side:
            new = (snap.drive, snap.family) not in seen
            seen.add((snap.drive, snap.family))
            count += gain and (new if kind == FootballCoachKind.MANY_PLAYS.value else snap.family in (
                FootballCardFamily.INSIDE_RUN, FootballCardFamily.OUTSIDE_RUN))
    return count


def _chunk(job) -> tuple[int, int, int]:
    (coach, build), value, seed, start, stop = job
    _use(coach, value)
    wins = worked = 0
    for number in range(start, stop):
        state, side = play_match(coach, seed, number, build)
        wins += state.final_result.winner is side
        worked += times_worked(coach, state, side)
    return stop - start, wins, worked


def measure(rows, games: int, seed: int, workers: int, value: float | None = None) -> list[tuple[int, int, int]]:
    """(games, wins, times worked) for each (coach, build) row."""
    jobs = [(row, value, seed, start, min(games, start + 40)) for row in rows for start in range(0, games, 40)]
    if workers > 1:
        with get_context("spawn").Pool(workers) as pool:
            chunks = pool.map(_chunk, jobs, chunksize=2)
    else:
        chunks = [_chunk(job) for job in jobs]
    totals: dict = {row: Counter() for row in rows}
    for (row, *_), chunk in zip(jobs, chunks):
        totals[row].update(dict(enumerate(chunk)))
    return [tuple(totals[row][index] for index in range(3)) for row in rows]


def _share(games: int, wins: int) -> tuple[float, float]:
    share = wins / games
    return share, 1.96 * sqrt(share * (1 - share) / games)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=8000)
    parser.add_argument("--seed", type=int, default=26)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--coaches", nargs="*", default=[NONE, *_CATALOG, ON_PURPOSE])
    parser.add_argument("--value", type=float, default=None, help="try this value instead of the coach's own")
    parser.add_argument("--builds", action="store_true")
    args = parser.parse_args()
    started = time.perf_counter()
    if args.builds:
        builds = [build for build in BUILDS if build.coach in args.coaches]
        rows = [(coach, build) for build in builds for coach in (NONE, build.coach)]
        results = measure(rows, args.games, args.seed, args.workers)
        print("| Coach | Build | Without the coach | With the coach | Adds | Worked per game |")
        print("|---|---|---|---|---|---|")
        for build, plain, coached in zip(builds, results[::2], results[1::2]):
            before, _ = _share(*plain[:2])
            after, margin = _share(*coached[:2])
            print(f"| {coach_for_id(build.coach.rstrip('+')).name} | {build.name} | {before:.1%} | {after:.1%} "
                  f"(±{margin:.1%}) | {100 * (after - before):+.1f} | {coached[2] / coached[0]:.1f} |")
    else:
        rows = [(coach, None) for coach in args.coaches]
        print("| Coach | Value | Win rate | 95% margin | Worked per game |")
        print("|---|---|---|---|---|")
        for (coach, _), (games, wins, worked) in zip(rows, measure(
                rows, args.games, args.seed, args.workers, args.value)):
            share, margin = _share(games, wins)
            profile = _CATALOG.get(coach.rstrip("+"))
            name = profile.name + (" (on purpose)" if coach.endswith("+") else "") if profile else "No coach"
            value = "" if profile is None else f"{args.value if args.value is not None else profile.value:g}"
            print(f"| {name} | {value} | {share:.1%} | ±{margin:.1%} | {worked / games:.1f} |")
    print(f"\n{args.games} games a row, seed {args.seed}, {time.perf_counter() - started:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
