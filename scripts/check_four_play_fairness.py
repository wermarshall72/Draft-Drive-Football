"""Are the four plays fair in the real game? A seeded check on the real match engine.

Whole matches between equal average players (50 power, 10% volatility, 50% stamina), with no
coaches, perks, upgrades, or special cards. The tested offensive deck always meets the
starting deck, both teams pick plays like the Standard AI, and both defenses use the
starting defense deck. A deck passes when it wins within ``FAIR_MARGIN`` points of 50%
against a defense that calls evenly. The prototype of the same rules is
scripts/prototype_four_plays.py; the results are written up in docs/four-play-fairness.md.

    .venv/bin/python scripts/check_four_play_fairness.py             # the fairness check
    .venv/bin/python scripts/check_four_play_fairness.py --learning  # against rivals that learn
"""

from __future__ import annotations

import argparse
import sys
import time
from math import sqrt
from multiprocessing import get_context
from pathlib import Path
from typing import NamedTuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.measure_football_balance import _new_match, _play_out
from src.engine.football import FootballCardCopy
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import HABIT_LEANS, FootballAIDifficulty
from src.engine.football_ai_shop import stable_seed
from src.engine.football_decks import starting_defensive_deck, starting_offensive_deck
from src.engine.football_enums import (
    OFFENSIVE_LEADS,
    PASS_FAMILIES,
    PLAY_KEYS,
    RUN_FAMILIES,
    SAFE_FAMILIES,
    FootballCardFamily,
    FootballPosition,
    FootballTeamSide,
)
from src.engine.football_habits import call_weights, recent_families
from src.engine.football_roster import (
    FootballCoach,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)

STARTING_DECK = "Starting deck"
FAIR_MARGIN = 4.0  # points either side of 50%
GAMES = 4400  # a win rate accurate to about 1.5 points (95%)
SEED = 24
# What the defenses do: call evenly, or lean like each difficulty (Hard also changes its
# call mid-drive).
DEFENSES = ("even", *(difficulty.value for difficulty in FootballAIDifficulty))


def _plays(*families: FootballCardFamily) -> tuple[str, ...]:
    """Eight cards: each lead once in each of two plays, or twice in one."""
    plain = {(key.family, key.lead): play.value for play, key in PLAY_KEYS.items()
             if key.effect is None}
    return tuple(plain[family, lead] for family in families for lead in OFFENSIVE_LEADS) * (
        2 // len(families)
    )


RISKY_FAMILIES = frozenset(FootballCardFamily) - SAFE_FAMILIES
DECKS = {
    STARTING_DECK: tuple(card.card_id for card in starting_offensive_deck("x")),
    "All runs": _plays(*sorted(RUN_FAMILIES)),
    "All passes": _plays(*sorted(PASS_FAMILIES)),
    "All safe plays": _plays(*sorted(SAFE_FAMILIES)),
    "All risky plays": _plays(*sorted(RISKY_FAMILIES)),
    **{f"Only {family.label}": _plays(family) for family in FootballCardFamily},
}


class CheckAI(FootballAI):
    """The Standard AI, with the check's own way of calling defense."""

    def __init__(self, side: FootballTeamSide, seed: int, defense: str) -> None:
        super().__init__(side, FootballAIDifficulty.STANDARD, seed)
        self.defense = defense

    def call_likes(self, state):
        lean = 0.0 if self.defense == "even" else HABIT_LEANS[FootballAIDifficulty(self.defense)]
        return call_weights(
            recent_families(state.match_events, self._opponent(self.team_side)), lean,
        )

    def choose_defense_reset(self, state):
        if self.defense != FootballAIDifficulty.HARD.value:
            return None
        self.difficulty = FootballAIDifficulty.HARD  # only for this question
        try:
            return super().choose_defense_reset(state)
        finally:
            self.difficulty = FootballAIDifficulty.STANDARD


def average_team(name: str) -> FootballRoster:
    return FootballRoster(
        team_name=name,
        players={
            position: FootballPlayer(
                name=f"{name} {position.value}", position=position,
                power=50.0, volatility=0.10, stamina=0.50,
            )
            for position in FootballPosition
        },
        coach=FootballCoach(name),
        special_teams=FootballSpecialTeams(name),
    )


def play_match(deck: str, defense: str, seed: int, number: int):
    """One whole match: the tested deck is Team A in even games and Team B in odd ones."""
    match_seed = stable_seed(seed, deck, defense, number) & 0xFFFFFFFF
    tested = FootballTeamSide.TEAM_A if number % 2 == 0 else FootballTeamSide.TEAM_B
    decks = {
        side: (
            tuple(FootballCardCopy(f"{side.value}:o{index}", card_id) for index, card_id
                  in enumerate(DECKS[deck if side is tested else STARTING_DECK])),
            starting_defensive_deck(side.value),
        )
        for side in FootballTeamSide
    }
    state = _new_match(
        average_team("A"), average_team("B"), match_seed,
        a_decks=decks[FootballTeamSide.TEAM_A], b_decks=decks[FootballTeamSide.TEAM_B],
    )
    ais = tuple(
        CheckAI(side, match_seed + offset, defense)
        for offset, side in enumerate(FootballTeamSide, start=1)
    )
    return _play_out(state, ais), tested


class Result(NamedTuple):
    games: int
    wins: int
    points: int
    points_allowed: int

    @property
    def win_rate(self) -> float:
        return 100.0 * self.wins / self.games

    @property
    def error(self) -> float:
        """The 95% margin, in points."""
        share = self.wins / self.games
        return 196.0 * sqrt(share * (1.0 - share) / self.games)


def _play_chunk(job) -> tuple[int, int, int, int]:
    deck, defense, seed, start, stop = job
    wins = points = allowed = 0
    for number in range(start, stop):
        state, tested = play_match(deck, defense, seed, number)
        wins += state.final_result.winner is tested
        score = (state.team_a_score, state.team_b_score)
        own, other = score if tested is FootballTeamSide.TEAM_A else reversed(score)
        points, allowed = points + own, allowed + other
    return stop - start, wins, points, allowed


def measure(matchups, games: int, seed: int = SEED, workers: int = 1) -> dict:
    """Results by (deck, defense); the same games whatever ``workers`` is."""
    jobs = [
        (deck, defense, seed, start, min(games, start + 50))
        for deck, defense in matchups for start in range(0, games, 50)
    ]
    if workers > 1:
        with get_context("spawn").Pool(workers) as pool:
            chunks = pool.map(_play_chunk, jobs, chunksize=2)
    else:
        chunks = [_play_chunk(job) for job in jobs]
    totals: dict = {}
    for (deck, defense, *_), chunk in zip(jobs, chunks):
        totals[deck, defense] = tuple(
            a + b for a, b in zip(totals.get((deck, defense), (0, 0, 0, 0)), chunk)
        )
    return {key: Result(*total) for key, total in totals.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=GAMES)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--learning", action="store_true",
                        help="play every deck against rivals leaning like each difficulty")
    args = parser.parse_args()
    started = time.perf_counter()
    defenses = DEFENSES[1:] if args.learning else DEFENSES[:1]
    results = measure(
        [(deck, defense) for defense in defenses for deck in DECKS],
        args.games, args.seed, args.workers,
    )
    print(f"WIN RATE against the starting deck, {args.games} real matches each (95% margin)")
    print(f"{'':<20}" + "".join(f"{defense:>15}" for defense in defenses) + "   points for; against")
    for deck in DECKS:
        cells = [results[deck, defense] for defense in defenses]
        print(f"{deck:<20}" + "".join(f"{c.win_rate:>9.1f} ±{c.error:>3.1f} " for c in cells)
              + "   " + " | ".join(f"{c.points / c.games:.1f}; {c.points_allowed / c.games:.1f}"
                                   for c in cells))
    print(f"{time.perf_counter() - started:.0f} s")
    if args.learning:
        return 0
    unfair = [deck for deck in DECKS if abs(results[deck, "even"].win_rate - 50.0) > FAIR_MARGIN]
    print(f"FAIR: every deck is within {FAIR_MARGIN:g} points of 50%." if not unfair
          else "NOT FAIR: " + ", ".join(unfair))
    return 1 if unfair else 0


if __name__ == "__main__":
    raise SystemExit(main())
