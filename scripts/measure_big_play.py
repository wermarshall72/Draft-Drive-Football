"""How much is each player stat worth? A seeded check on the real match engine.

Whole matches between two equal teams of average drafted players with the starting decks, no
perks and no coaches. One team is changed as its row says; it is Team A in half the games, and
the Standard AI plays both. Every row plays the same match seeds. A row's ``points`` is how many
more points a game the changed team scored than the other: it settles sooner than the win rate.

* ``offense-4``, ``defense-8``, ...: that much more of one stat (5 times as much stamina) for
  all four players of a side.
* ``drafts``: a whole team split toward power, Big Play, or stamina (``stat_split``).
* ``star-offense``, ``star-defense``: one player leads 6 of the 8 plays (or calls), and has
  more of one stat.
* ``cards``: all 8 plays one special version, for RED ZONE's values.

Results: docs/big-play-balance.md.

    .venv/bin/python scripts/measure_big_play.py
    .venv/bin/python scripts/measure_big_play.py --sets offense-4 defense-4
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import replace
from math import sqrt
from multiprocessing import get_context
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.measure_football_balance import _new_match, _play_out
from src.engine.football import FootballCardCopy
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import REFERENCE_ROSTER, stable_seed
from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    starting_defensive_deck,
    starting_offensive_deck,
)
from src.engine.football_enums import FootballCardEffect, FootballPosition, FootballTeamSide
from src.engine.football_match_stats import match_team_stats
from src.engine.football_player_catalog import (
    DEFENSIVE_POSITIONS,
    DRAFT_BASE_STATS,
    OFFENSIVE_POSITIONS,
    stat_split,
    stat_trade,
)
from src.engine.football_roster import FootballRoster

SIDES = {"offense": OFFENSIVE_POSITIONS, "defense": DEFENSIVE_POSITIONS}
TURNS = {"power": 0.0, "big play": 1 / 3, "stamina": 2 / 3}
STARS = {"offense": FootballPosition.RB, "defense": FootballPosition.LINEBACKERS}
STAR_CARDS = 6
# More of one stat, in power, Big Play %, and stamina %.
DELTAS = {
    f"+{step} {stat}": tuple(step * per if name == stat else 0 for name, per in (
        ("power", 1), ("big play", 1), ("stamina", 5)))
    for step in (4, 8) for stat in ("power", "big play", "stamina")
}


def _with_stats(roster: FootballRoster, positions, stats) -> FootballRoster:
    power, big_play, stamina = stats
    return replace(roster, players={**roster.players, **{
        position: replace(roster.players[position], power=float(power), big_play=big_play / 100,
                          stamina=stamina / 100)
        for position in positions
    }})


def _starred(cards, catalog, star: FootballPosition):
    """The deck with ``STAR_CARDS`` of its cards led by ``star``, every play or call kept."""
    changed = 0
    result = []
    for card in cards:
        definition = catalog[card.card_id]
        if definition.lead is not star and changed < STAR_CARDS - sum(
            catalog[c.card_id].lead is star for c in cards
        ):
            card = FootballCardCopy(card.copy_id, next(
                key for key, other in catalog.items()
                if other.family is definition.family and other.lead is star and other.effect is None))
            changed += 1
        result.append(card)
    return tuple(result)


def _versions(cards, effect: FootballCardEffect):
    return tuple(FootballCardCopy(card.copy_id, next(
        key for key, other in OFFENSIVE_PLAY_CATALOG.items()
        if other.family is OFFENSIVE_PLAY_CATALOG[card.card_id].family
        and other.lead is OFFENSIVE_PLAY_CATALOG[card.card_id].lead and other.effect is effect
    )) for card in cards)


def changed_team(row: str, letter: str):
    """(roster, offense deck, defense deck) of a row's changed team."""
    roster = REFERENCE_ROSTER
    decks = [starting_offensive_deck(letter), starting_defensive_deck(letter)]
    kind, _, what = row.partition(": ")
    if kind in ("offense", "defense"):
        stats = tuple(a + b for a, b in zip(DRAFT_BASE_STATS, DELTAS[what]))
        roster = _with_stats(roster, SIDES[kind], stats)
    elif kind == "draft":
        for positions in SIDES.values():
            trade = stat_trade(positions[0])
            roster = _with_stats(roster, positions, stat_split(
                DRAFT_BASE_STATS, TURNS[what], sum(trade.size) / 2, trade))
    elif kind.startswith("star "):
        side = kind.removeprefix("star ")
        index, catalog = (0, OFFENSIVE_PLAY_CATALOG) if side == "offense" else (1, DEFENSIVE_SCHEME_CATALOG)
        decks[index] = _starred(decks[index], catalog, STARS[side])
        if what != "average":
            stats = tuple(a + b for a, b in zip(DRAFT_BASE_STATS, DELTAS[what]))
            roster = _with_stats(roster, (STARS[side],), stats)
    elif kind == "cards":
        decks[0] = _versions(decks[0], FootballCardEffect(what))
    return roster, *decks


SETS = {
    **{f"{side}-{step}": [f"{side}: {delta}" for delta in DELTAS if delta.startswith(f"+{step}")]
       for side in SIDES for step in (4, 8)},
    "drafts": [f"draft: {lean}" for lean in TURNS],
    **{f"star-{side}": [f"star {side}: {what}" for what in ("average", *DELTAS)
                        if what == "average" or what.startswith("+8")] for side in SIDES},
    "cards": [f"cards: {effect.value}" for effect in (
        FootballCardEffect.RED_ZONE, FootballCardEffect.LATER_DOWNS)],
}


def play_match(row: str, seed: int, number: int):
    """One match: (final state, the changed team's side)."""
    match_seed = stable_seed(seed, "big play", number) & 0xFFFFFFFF
    side = FootballTeamSide.TEAM_A if number % 2 == 0 else FootballTeamSide.TEAM_B
    teams = {letter: changed_team(row if (letter == "a") is (side is FootballTeamSide.TEAM_A) else "even", letter)
             for letter in "ab"}
    state = _new_match(teams["a"][0], teams["b"][0], match_seed, a_decks=teams["a"][1:], b_decks=teams["b"][1:])
    ais = tuple(
        FootballAI(owner, FootballAIDifficulty.STANDARD, match_seed + offset)
        for offset, owner in enumerate(FootballTeamSide, start=1)
    )
    return _play_out(state, ais), side


def _chunk(job) -> list[float]:
    """Sums over some games: games, wins, points, points squared, then the changed team's
    snaps, yards, big plays, losses, and giveaways, and the other team's."""
    row, seed, start, stop = job
    sums = [0.0] * 14
    for number in range(start, stop):
        state, side = play_match(row, seed, number)
        margin = state.team_a_score - state.team_b_score
        if side is FootballTeamSide.TEAM_B:
            margin = -margin
        values = [1, state.final_result.winner is side, margin, margin * margin]
        stats = match_team_stats(state.match_events)
        other = next(team for team in FootballTeamSide if team is not side)
        for team in (side, other):
            told = stats[team]
            values += [told.snaps, told.yards, told.breakaways, told.turnovers]
            values.append(sum(
                event.play_result is not None and event.play_result.yards_gained < 0
                and before.possession is team
                for before, event in zip(state.match_events, state.match_events[1:])
            ))
        sums = [total + value for total, value in zip(sums, values)]
    return sums


def measure(rows, games: int, seed: int, workers: int) -> dict[str, list[float]]:
    jobs = [(row, seed, start, min(games, start + 40)) for row in rows for start in range(0, games, 40)]
    with get_context("spawn").Pool(workers) as pool:
        chunks = pool.map(_chunk, jobs, chunksize=2)
    totals: dict[str, list[float]] = {}
    for (row, *_), chunk in zip(jobs, chunks):
        totals[row] = [a + b for a, b in zip(totals.get(row, [0.0] * len(chunk)), chunk)]
    return totals


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=2400)
    parser.add_argument("--seed", type=int, default=29)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--sets", nargs="*", choices=SETS, default=list(SETS))
    args = parser.parse_args()
    started = time.perf_counter()
    rows = ["even", *(row for name in args.sets for row in SETS[name])]
    print("| Changed team | Win rate | Points a game | Yards a play | Big plays | Losses and sacks "
          "| Giveaways | Rival: yards a play | Big plays | Losses and sacks | Giveaways |")
    print("|" + "---|" * 11)
    for row, totals in measure(rows, args.games, args.seed, args.workers).items():
        games, wins, points, squares, *teams = totals
        share, mean = wins / games, points / games
        spread = sqrt((squares / games - mean * mean) / games)
        cells = []
        for snaps, yards, big, given, losses in (teams[:5], teams[5:]):
            cells += [f"{yards / snaps:.2f}", f"{big / games:.2f}", f"{losses / games:.2f}", f"{given / games:.2f}"]
        print(f"| {row} | {share:.1%} ±{1.96 * sqrt(share * (1 - share) / games):.1%} | "
              f"{mean:+.2f} ±{1.96 * spread:.2f} | " + " | ".join(cells) + " |")
    print(f"\n{args.games} games a row, seed {args.seed}, {time.perf_counter() - started:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
