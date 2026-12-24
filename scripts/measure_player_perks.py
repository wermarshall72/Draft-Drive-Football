"""How much is each player perk worth? A seeded check on the real match engine.

Whole matches between two equal teams of average drafted players with the starting decks,
no coaches, no perks but one: one player of the tested team has the tested perk. The player
rotates through the four positions of the perk's side, the tested team is Team A in half the
games, and both teams are played by the Standard AI. "none" is the same match with no perk.
Moneybags is tested with ``SAVED_AP`` AP unspent. Bounty Hunter pays AP after the game, so
its win rate can't move: read its AP column. Results: docs/player-perk-balance.md.

    .venv/bin/python scripts/measure_player_perks.py
    .venv/bin/python scripts/measure_player_perks.py --perks clutch spark_plug --games 20000
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections import Counter
from dataclasses import replace
from math import sqrt
from multiprocessing import get_context
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.measure_football_balance import _new_match, _play_out
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import stable_seed
from src.engine.football_decks import starting_defensive_deck, starting_offensive_deck
from src.engine.football_enums import FootballPlayerPerkKind, FootballPosition, FootballTeamSide
from src.engine.football_player_catalog import (
    DEFENSIVE_POSITIONS,
    DRAFT_BASE_STATS,
    OFFENSIVE_POSITIONS,
    PLAYER_PERKS,
)
from src.engine.football_roster import (
    FootballCoach,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)

SAVED_AP = 4  # Moneybags' test: a third of a shop kept
NONE = "none"


def team(name: str, perk: str = NONE, position: FootballPosition | None = None) -> FootballRoster:
    power, volatility, stamina = DRAFT_BASE_STATS
    return FootballRoster(
        team_name=name,
        players={
            slot: FootballPlayer(
                name=f"{name} {slot.value}", position=slot, power=float(power),
                volatility=volatility / 100, stamina=stamina / 100,
                perks=(FootballPlayerPerkKind(perk),) if slot is position else (),
            )
            for slot in FootballPosition
        },
        coach=FootballCoach(name),
        special_teams=FootballSpecialTeams(name),
    )


def play_match(perk: str, seed: int, number: int):
    """One match: (final state, the tested team's side). The seed does not depend on the
    perk, so every row plays the same matches."""
    match_seed = stable_seed(seed, "perk", number) & 0xFFFFFFFF
    side = FootballTeamSide.TEAM_A if number % 2 == 0 else FootballTeamSide.TEAM_B
    position = None
    if perk != NONE:
        offense = PLAYER_PERKS[FootballPlayerPerkKind(perk)].offense
        position = (OFFENSIVE_POSITIONS if offense else DEFENSIVE_POSITIONS)[number // 2 % 4]
    rosters = [team("Tested", perk, position), team("Other")]
    if side is FootballTeamSide.TEAM_B:
        rosters.reverse()
    state = _new_match(*rosters, match_seed, **{
        f"{letter}_decks": (starting_offensive_deck(letter), starting_defensive_deck(letter))
        for letter in "ab"
    })
    if perk == FootballPlayerPerkKind.MONEYBAGS.value:
        state = replace(state, **{f"{side.value}_saved_ap": SAVED_AP})
    ais = tuple(
        FootballAI(owner, FootballAIDifficulty.STANDARD, match_seed + offset)
        for offset, owner in enumerate(FootballTeamSide, start=1)
    )
    return _play_out(state, ais), side


def _chunk(job) -> tuple[int, int, int, float]:
    perk, seed, start, stop = job
    wins = fired = 0
    value = 0.0
    for number in range(start, stop):
        state, side = play_match(perk, seed, number)
        wins += state.final_result.winner is side
        for event in state.match_events:
            for activation in event.perk_activations:
                fired += 1
                value += activation.value
    return stop - start, wins, fired, value


def measure(perks, games: int, seed: int, workers: int) -> dict[str, tuple]:
    jobs = [(perk, seed, start, min(games, start + 40)) for perk in perks for start in range(0, games, 40)]
    if workers > 1:
        with get_context("spawn").Pool(workers) as pool:
            chunks = pool.map(_chunk, jobs, chunksize=2)
    else:
        chunks = [_chunk(job) for job in jobs]
    totals: dict[str, Counter] = {perk: Counter() for perk in perks}
    for (perk, *_), chunk in zip(jobs, chunks):
        totals[perk].update(dict(zip(("games", "wins", "fired", "value"), chunk)))
    return {perk: tuple(total[key] for key in ("games", "wins", "fired", "value"))
            for perk, total in totals.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=6000)
    parser.add_argument("--seed", type=int, default=25)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--perks", nargs="*", default=[NONE, *(kind.value for kind in PLAYER_PERKS)])
    args = parser.parse_args()
    started = time.perf_counter()
    print("| Perk | Side | Win rate | 95% margin | Worked per game | Total effect per game |")
    print("|---|---|---|---|---|---|")
    for perk, (games, wins, fired, value) in measure(args.perks, args.games, args.seed, args.workers).items():
        share = wins / games
        margin = 1.96 * sqrt(share * (1 - share) / games)
        entry = PLAYER_PERKS.get(FootballPlayerPerkKind(perk)) if perk != NONE else None
        print(f"| {entry.name if entry else 'No perk'} | "
              f"{('offense' if entry.offense else 'defense') if entry else ''} | {share:.1%} | "
              f"±{margin:.1%} | {fired / games:.2f} | {value / games:.2f} |")
    print(f"\n{args.games} games a row, seed {args.seed}, {time.perf_counter() - started:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
