"""Is the four-play design fair? A small seeded simulation outside the game (plan step 23).

It plays whole games between 8-card decks under the rules of docs/strategy-redesign.md
sections 1 and 2: four plays, one lead per card, four defense calls, and three results (open,
small stop, big stop). There are no perks, coaches, shop, setups, or repeat penalty, and every
player has equal stats. Nothing here is used by the game: it only borrows the game's constants
for downs, clock, energy, and kicks.

    .venv/bin/python scripts/prototype_four_plays.py                # the full report
    .venv/bin/python scripts/prototype_four_plays.py --seed 7       # other games
    .venv/bin/python scripts/prototype_four_plays.py --games 1000   # a quick look

Every number of the new design is in the settings block below. The results are written up in
docs/four-play-fairness.md.
"""

from __future__ import annotations

import argparse
import os
import random
import sys
import time
from dataclasses import dataclass, field, replace
from math import sqrt
from multiprocessing import get_context
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engine.football_fatigue import (
    BAR_POWER_STEP,
    DEFENSE_BAR_COST,
    FULL_BARS,
    MIN_BARS,
    MIN_POWER_KEPT,
    OFFENSE_BAR_COST,
    REST_BARS,
)
from src.engine.football_habits import HABIT_WINDOW
from src.engine.football_kicking import (
    field_goal_distance_for_position,
    field_goal_success_probability,
)
from src.engine.football_rules import (
    EXTRA_POINT_SUCCESS_CHANCE,
    FIELD_GOAL_CLOCK_SECONDS,
    FIELD_GOAL_POINTS,
    FIRST_DOWN_YARDS,
    GOAL_LINE_YARDS,
    INCOMPLETE_PASS_CLOCK_SECONDS,
    KICKOFF_CLOCK_SECONDS,
    MATCHUP_INCOMPLETE_SENSITIVITY,
    OVERTIME_START_YARDS,
    POWER_YARDAGE_MULTIPLIER,
    PUNT_CLOCK_SECONDS,
    PUNT_GROSS_MEAN_YARDS,
    PUNT_GROSS_STANDARD_DEVIATION,
    PUNT_RETURN_CHANCE,
    PUNT_RETURN_MEAN_YARDS,
    PUNT_RETURN_STANDARD_DEVIATION,
    REGULATION_PERIOD_SECONDS,
    SAFETY_POINTS,
    TOUCHBACK_START_YARDS,
    TOUCHDOWN_POINTS,
    TWO_MINUTE_WARNING_SECONDS,
)

INSIDE, OUTSIDE, SHORT, DEEP = range(4)
PLAY_NAMES = ("Inside Run", "Outside Run", "Short Pass", "Deep Pass")
RUNS = (INSIDE, OUTSIDE)
PARTNER = (OUTSIDE, INSIDE, DEEP, SHORT)  # the other play of the same type
SAFE = (INSIDE, SHORT)

QB, RB, WR, OL = range(4)  # who can lead a play
DL, LB, CB, S = range(4)  # who can lead a defense call

OPEN, SMALL_STOP, BIG_STOP = range(3)  # the three results


# ======================================================================================
# SETTINGS: every number of the new design.
# A group of three is always (open, small stop, big stop).
# ======================================================================================

@dataclass(frozen=True)
class Play:
    gain: tuple[float, float, float]  # yards in the middle of a normal gain
    spread: float  # a normal gain lands evenly within this many yards of the middle
    big_gain: tuple[float, float, float]  # chance a clean run or catch breaks away
    big_gain_yards: tuple[float, float]  # a breakaway's yards, evenly between these
    turnover: tuple[float, float, float]  # a run's fumble or a pass's interception
    loss: tuple[float, float, float]  # a run's loss of yards, or a pass's sack
    max_loss: float  # a loss or sack costs 1 yard up to this many
    seconds: int  # game clock used (an incomplete pass uses the game's 5)
    incomplete: tuple[float, float, float] = (0.0, 0.0, 0.0)  # passes only


@dataclass(frozen=True)
class Settings:
    plays: tuple[Play, Play, Play, Play] = (
        Play(  # Inside Run: safe
            gain=(7.1, 4.2, 1.7), spread=3.5,
            big_gain=(0.06, 0.035, 0.01), big_gain_yards=(15.0, 42.0),
            turnover=(0.011, 0.016, 0.026), loss=(0.08, 0.10, 0.14), max_loss=3.0, seconds=22,
        ),
        Play(  # Outside Run: risky
            gain=(9.0, 6.5, 5.8), spread=8.0,
            big_gain=(0.06, 0.035, 0.01), big_gain_yards=(18.0, 65.0),
            turnover=(0.013, 0.019, 0.032), loss=(0.11, 0.22, 0.37), max_loss=4.0, seconds=22,
        ),
        Play(  # Short Pass: safe
            gain=(8.2, 5.2, 3.7), spread=4.0,
            big_gain=(0.06, 0.035, 0.01), big_gain_yards=(15.0, 38.0),
            turnover=(0.011, 0.016, 0.026), loss=(0.01, 0.03, 0.06), max_loss=5.0, seconds=24,
            incomplete=(0.15, 0.22, 0.31),
        ),
        Play(  # Deep Pass: risky
            gain=(12.0, 9.6, 6.0), spread=4.5,
            big_gain=(0.04, 0.02, 0.01), big_gain_yards=(25.0, 75.0),
            turnover=(0.014, 0.020, 0.034), loss=(0.03, 0.05, 0.09), max_loss=6.0, seconds=28,
            incomplete=(0.28, 0.31, 0.36),
        ),
    )
    power: float = 50.0  # every player, both sides
    stamina: float = 0.50  # every player, both sides

    # A defense that learns looks at the offense's last six plays (today's HABIT_WINDOW).
    # Light: picks at random, leaning this much toward the plays it has seen (0 = evenly).
    # Strong: always the call in hand that fits those plays best, as today's Standard and
    # Hard pick theirs.
    light_lean: float = 0.25
    small_stop_credit: float = 0.5  # what a learner thinks a small stop is worth (big = 1)

    # The sensible play picker: safe when little is needed, risky when a lot is, and
    # otherwise whoever is freshest. Points are "bars of energy".
    third_down_short: float = 5.0  # 3rd down, this many yards or fewer: wants a safe play
    third_down_long: float = 7.0  # 3rd down, this many yards or more: wants a risky play
    second_down_long: float = 12.0  # 2nd down, this many yards or more: wants a risky play
    right_kind_worth: float = 3.0  # the right kind is worth this many bars of tiredness
    # The "noticing" picker is the sensible one that also backs off, for the rest of the
    # drive, from what has failed: bars per failed snap for that play, and for its partner.
    failed_gain: float = 1.0  # this many yards or fewer is a failure
    failed_play_cost: float = 1.0
    failed_partner_cost: float = 0.5

    # The one kicking rule, both teams, 4th down only: kick a field goal when it is at least
    # this likely, otherwise punt. Nobody goes for it.
    field_goal_from: float = 0.50


SETTINGS = Settings()

# Eight cards: (play, lead). Every play twice, every player one run and one pass.
STARTING_OFFENSE = (
    (INSIDE, RB), (INSIDE, OL), (OUTSIDE, QB), (OUTSIDE, WR),
    (SHORT, RB), (SHORT, WR), (DEEP, QB), (DEEP, OL),
)
# Eight calls: (play it stops, lead). Every call twice, every defender one run and one pass.
STARTING_DEFENSE = (
    (INSIDE, DL), (INSIDE, LB), (OUTSIDE, CB), (OUTSIDE, S),
    (SHORT, LB), (SHORT, CB), (DEEP, DL), (DEEP, S),
)
OFFENSE_HAND = 3
DEFENSE_HAND = 2

# ======================================================================================
# End of settings.
# ======================================================================================

_LEADS = (QB, RB, WR, OL)


def _spread_leads(*plays: int) -> tuple[tuple[int, int], ...]:
    """Eight cards of these plays, with every player leading two."""
    return tuple((play, lead) for play in plays for lead in _LEADS) * (2 // len(plays))


BALANCED = "Balanced starting deck"
DECKS = {
    BALANCED: STARTING_OFFENSE,
    "All runs": _spread_leads(INSIDE, OUTSIDE),
    "All passes": _spread_leads(SHORT, DEEP),
    "Only Inside Run": _spread_leads(INSIDE),
    "Only Outside Run": _spread_leads(OUTSIDE),
    "Only Short Pass": _spread_leads(SHORT),
    "Only Deep Pass": _spread_leads(DEEP),
    "All safe plays": _spread_leads(INSIDE, SHORT),
    "All risky plays": _spread_leads(OUTSIDE, DEEP),
    # Every player has equal stats, so any other star gives the same deck.
    "Star deck (one lead)": tuple((play, QB) for play in range(4)) * 2,
}
STAR_DECK = "Star deck (one lead)"
FAIR_DECKS = tuple(name for name in DECKS if name != STAR_DECK)  # groups 1-4
FAIR_MARGIN = 3.0  # the goal: within this many points of 50%

DEFENSES = ("even", "light", "strong")
PICKERS = ("sensible", "random", "freshest", "noticing")


def stop_result(play: int, call: int) -> int:
    """The exact play is a big stop, the right type a small stop, the wrong type open."""
    if play == call:
        return BIG_STOP
    return SMALL_STOP if (play in RUNS) == (call in RUNS) else OPEN


def power_kept(bars: float, stamina: float) -> float:
    """Today's rule (``football_fatigue.power_kept``) without its input checks."""
    return max(MIN_POWER_KEPT, 1.0 - (FULL_BARS - bars) * BAR_POWER_STEP * (1.0 - stamina))


def tire(energy: list[float], lead: int, cost: float) -> None:
    """After a snap the side's lead loses ``cost`` bars; its other players recover."""
    for player in range(4):
        if player == lead:
            energy[player] = max(MIN_BARS, energy[player] - cost)
        else:
            energy[player] = min(FULL_BARS, energy[player] + REST_BARS)


def resolve_play(
    play: Play, result: int, edge: float, rng: random.Random
) -> tuple[str, float]:
    """One snap: (what happened, yards). ``edge`` is the lead's power minus the defender's."""
    roll = rng.random()
    is_pass = play.incomplete[OPEN] > 0.0
    turnover = play.turnover[result]
    loss = turnover + play.loss[result]
    if roll < turnover:
        return ("interception" if is_pass else "fumble"), 0.0
    if roll < loss:
        return ("sack" if is_pass else "loss"), -rng.uniform(1.0, play.max_loss)
    if is_pass:
        miss = play.incomplete[result] - edge * MATCHUP_INCOMPLETE_SENSITIVITY / 100.0
        if roll < loss + max(0.0, miss):
            return "incomplete", 0.0
    yards = max(0.0, play.gain[result] + edge * POWER_YARDAGE_MULTIPLIER
                + rng.uniform(-play.spread, play.spread))
    if rng.random() < play.big_gain[result]:
        yards = max(yards, rng.uniform(*play.big_gain_yards))
    return "gain", yards


class Hand:
    """A shuffled deck, a hand, and a discard pile. A played card is replaced from the deck."""

    def __init__(self, cards, size: int, rng: random.Random):
        self.rng = rng
        self.pile = list(cards)
        rng.shuffle(self.pile)
        self.cards = [self.pile.pop() for _ in range(size)]
        self.discard: list = []

    def play(self, index: int):
        card = self.cards.pop(index)
        self.discard.append(card)
        if not self.pile:
            self.pile, self.discard = self.discard, []
            self.rng.shuffle(self.pile)
        self.cards.append(self.pile.pop())
        return card


def pick_play(
    picker: str, hand: list, energy: list[float], down: int, to_go: float,
    settings: Settings, rng: random.Random, failed: tuple | list = (0, 0, 0, 0),
) -> int:
    """The hand index an offense plays. It never knows the defense call.

    ``failed`` counts this drive's failed snaps of each play (the noticing picker only).
    """
    if picker == "random":
        return rng.randrange(len(hand))
    wanted = None  # True: a safe play, False: a risky one
    if picker != "freshest":
        if down == 3 and to_go <= settings.third_down_short:
            wanted = True
        elif (down == 3 and to_go >= settings.third_down_long) or (
            down == 2 and to_go >= settings.second_down_long
        ):
            wanted = False
    best, best_score = 0, float("-inf")
    for index, (play, lead) in enumerate(hand):
        score = energy[lead] + rng.random() * 0.01  # an even tie-break
        if wanted is not None and (play in SAFE) is wanted:
            score += settings.right_kind_worth
        if picker == "noticing":
            score -= (settings.failed_play_cost * failed[play]
                      + settings.failed_partner_cost * failed[PARTNER[play]])
        if score > best_score:
            best, best_score = index, score
    return best


def call_weights(recent: list[int], lean: float, credit: float) -> list[float]:
    """How much a learning defense likes each call, from the offense's recent plays only.

    A call is worth its play's share plus ``credit`` of the partner play's (the small stop).
    With nothing remembered, or ``lean`` 0, all four are equal.
    """
    total = len(recent) + 2.0
    share = [(recent.count(play) + 0.5) / total for play in range(4)]
    return [
        (1.0 - lean) * 0.25
        + lean * (share[call] + credit * share[PARTNER[call]]) / (1.0 + credit)
        for call in range(4)
    ]


def pick_call(
    defense: str, hand: list, recent: list[int], settings: Settings, rng: random.Random
) -> int:
    """The hand index a defense calls for the whole drive, before any play of it."""
    if defense == "even":
        return rng.randrange(len(hand))
    strong = defense == "strong"
    weights = call_weights(recent[-HABIT_WINDOW:], 1.0 if strong else settings.light_lean,
                           settings.small_stop_credit)
    likes = [weights[call] for call, _ in hand]
    if strong:
        return max(range(len(hand)), key=lambda index: (likes[index], rng.random()))
    return rng.choices(range(len(hand)), weights=likes)[0]


@dataclass
class Totals:
    """What happened over many games, from the tested deck's side."""

    games: int = 0
    wins: int = 0
    overtimes: int = 0
    points: list[int] = field(default_factory=lambda: [0, 0])
    snaps: list[int] = field(default_factory=lambda: [0, 0])
    yards: list[float] = field(default_factory=lambda: [0.0, 0.0])
    lead_bars: list[float] = field(default_factory=lambda: [0.0, 0.0])

    def add(self, other: "Totals") -> None:
        self.games += other.games
        self.wins += other.wins
        self.overtimes += other.overtimes
        for name in ("points", "snaps", "yards", "lead_bars"):
            mine, theirs = getattr(self, name), getattr(other, name)
            mine[0] += theirs[0]
            mine[1] += theirs[1]

    @property
    def win_rate(self) -> float:
        return 100.0 * self.wins / self.games

    @property
    def error(self) -> float:
        """The 95% margin on ``win_rate``, in points."""
        rate = self.wins / self.games
        return 196.0 * sqrt(rate * (1.0 - rate) / self.games)


class Game:
    """One game. Team 0 has the tested deck and picker; both teams use the same defense."""

    def __init__(self, decks, pickers, defense: str, settings: Settings, rng: random.Random,
                 receives: int, totals: Totals):
        self.decks, self.pickers, self.defense = decks, pickers, defense
        self.settings, self.rng, self.totals = settings, rng, totals
        self.receives = receives  # who takes the opening kickoff
        self.score = [0, 0]
        self.recent: list[list[int]] = [[], []]  # each offense's plays so far this game
        self.clock: float = 0.0
        self.timed = True

    def deal(self) -> None:
        self.plays = [Hand(deck, OFFENSE_HAND, self.rng) for deck in self.decks]
        self.calls = [Hand(STARTING_DEFENSE, DEFENSE_HAND, self.rng) for _ in range(2)]

    def run_clock(self, seconds: float) -> None:
        """Today's clock: the first action past 2:00 stops there (``football_clock``)."""
        if self.timed:
            after = max(0.0, self.clock - seconds)
            warning = TWO_MINUTE_WARNING_SECONDS
            self.clock = warning if self.clock > warning >= after else after

    def play(self) -> int:
        """Play to a winner and return it (0 or 1)."""
        for half in range(2):
            self.deal()
            self.clock = REGULATION_PERIOD_SECONDS
            team = self.receives if half == 0 else 1 - self.receives
            self.run_clock(KICKOFF_CLOCK_SECONDS)
            spot = TOUCHBACK_START_YARDS
            while self.clock > 0:
                team, spot = self.drive(team, spot)
        # A tie: overtime rounds of one drive each from the rival's 25, no clock. A coin
        # picks who goes first, then it alternates, until a round has a winner.
        self.timed = False
        first = self.rng.randrange(2)
        if self.score[0] == self.score[1]:
            self.totals.overtimes += 1
        while self.score[0] == self.score[1]:
            self.deal()
            self.drive(first, OVERTIME_START_YARDS)
            self.drive(1 - first, OVERTIME_START_YARDS)
            first = 1 - first
        return 0 if self.score[0] > self.score[1] else 1

    def drive(self, team: int, spot: float) -> tuple[int, float]:
        """One drive. Returns the next team with the ball and where it starts."""
        rng, settings, totals = self.rng, self.settings, self.totals
        rival = 1 - team
        hand, recent, picker = self.plays[team], self.recent[team], self.pickers[team]
        calls = self.calls[rival]
        call, defender = calls.play(pick_call(self.defense, calls.cards, recent, settings, rng))
        offense, defense = [FULL_BARS] * 4, [FULL_BARS] * 4  # everyone starts a drive fresh
        down, to_go = 1, min(FIRST_DOWN_YARDS, GOAL_LINE_YARDS - spot)
        failed = [0, 0, 0, 0]
        while self.clock > 0 or not self.timed:
            if down == 4:
                return self.kick(team, spot)
            index = pick_play(picker, hand.cards, offense, down, to_go, settings, rng,
                              failed)
            play, lead = hand.play(index)
            recent.append(play)
            result = stop_result(play, call)
            edge = settings.power * (
                power_kept(offense[lead], settings.stamina)
                - power_kept(defense[defender], settings.stamina)
            )
            what, yards = resolve_play(settings.plays[play], result, edge, rng)
            yards = min(yards, GOAL_LINE_YARDS - spot)
            failed[play] += yards <= settings.failed_gain
            totals.snaps[team] += 1
            totals.yards[team] += yards
            totals.lead_bars[team] += offense[lead]
            tire(offense, lead, OFFENSE_BAR_COST)
            tire(defense, defender, DEFENSE_BAR_COST)
            self.run_clock(INCOMPLETE_PASS_CLOCK_SECONDS if what == "incomplete"
                           else settings.plays[play].seconds)
            if what in ("interception", "fumble"):
                return rival, GOAL_LINE_YARDS - spot
            spot += yards
            if spot >= GOAL_LINE_YARDS:
                self.score[team] += TOUCHDOWN_POINTS + (rng.random() < EXTRA_POINT_SUCCESS_CHANCE)
                return self.kickoff(rival)
            if spot <= 0.0:  # tackled in the end zone: a safety, and the rival gets the ball
                self.score[rival] += SAFETY_POINTS
                return self.kickoff(rival)
            to_go -= yards
            down += 1
            if to_go <= 0.0:
                down, to_go = 1, min(FIRST_DOWN_YARDS, GOAL_LINE_YARDS - spot)
        return rival, TOUCHBACK_START_YARDS  # the half ended

    def kickoff(self, receiver: int) -> tuple[int, float]:
        self.run_clock(KICKOFF_CLOCK_SECONDS)
        return receiver, TOUCHBACK_START_YARDS

    def kick(self, team: int, spot: float) -> tuple[int, float]:
        """4th down: a field goal when it is likely enough, otherwise a punt."""
        rng, rival = self.rng, 1 - team
        chance = field_goal_success_probability(field_goal_distance_for_position(spot))
        if chance >= self.settings.field_goal_from:
            self.run_clock(FIELD_GOAL_CLOCK_SECONDS)
            if rng.random() < chance:
                self.score[team] += FIELD_GOAL_POINTS
                return self.kickoff(rival)
            return rival, GOAL_LINE_YARDS - spot
        self.run_clock(PUNT_CLOCK_SECONDS)
        end = spot + rng.gauss(PUNT_GROSS_MEAN_YARDS, PUNT_GROSS_STANDARD_DEVIATION)
        if end >= GOAL_LINE_YARDS:
            return rival, TOUCHBACK_START_YARDS
        if rng.random() < PUNT_RETURN_CHANCE:
            end -= max(0.0, rng.gauss(PUNT_RETURN_MEAN_YARDS, PUNT_RETURN_STANDARD_DEVIATION))
        return rival, min(GOAL_LINE_YARDS - 1.0, GOAL_LINE_YARDS - end)


@dataclass(frozen=True)
class Match:
    """Many games of one deck and picker against another."""

    deck: str
    defense: str = "even"
    picker: str = "sensible"
    rival_deck: str = BALANCED
    rival_picker: str = "sensible"


def play_games(match: Match, start: int, stop: int, seed: int, settings: Settings) -> Totals:
    """Games ``start`` to ``stop`` of a match. Each game has its own seed, so results never
    depend on how the games are shared out between processes."""
    totals = Totals()
    decks = (DECKS[match.deck], DECKS[match.rival_deck])
    for number in range(start, stop):
        rng = random.Random(f"{seed}/{match}/{number}")
        # Sides are swapped evenly: the tested deck takes every second opening kickoff.
        game = Game(decks, (match.picker, match.rival_picker), match.defense, settings, rng,
                    number % 2, totals)
        totals.games += 1
        totals.wins += game.play() == 0
        totals.points[0] += game.score[0]
        totals.points[1] += game.score[1]
    return totals


def _play_job(job) -> Totals:
    return play_games(*job)


def default_workers() -> int:
    """Leave two cores free so the computer stays usable."""
    return max(1, (os.cpu_count() or 2) - 2)


def run_matches(
    matches: list[Match], games: int, seed: int, settings: Settings = SETTINGS, pool=None,
) -> dict[Match, Totals]:
    """Each match's totals, played on ``pool``'s processes (or in this one without a pool)."""
    chunk = 500
    jobs = [(match, start, min(start + chunk, games), seed, settings)
            for match in matches for start in range(0, games, chunk)]
    results = {match: Totals() for match in matches}
    for job, part in zip(jobs, (pool.imap if pool else map)(_play_job, jobs)):
        results[job[0]].add(part)
    return results


@dataclass(frozen=True)
class PlayFacts:
    """One play with fresh players against even calls, with no goal line in the way."""

    average: float
    by_result: tuple[float, float, float]  # average yards when open / small stop / big stop
    swing: float  # standard deviation of yards
    lose_yards: float  # % of plays
    no_gain: float  # % of plays with 0 yards or less, incompletions and turnovers included
    fifteen_plus: float  # %
    turnover: float  # %


def play_facts(play: int, samples: int, seed: int, settings: Settings = SETTINGS) -> PlayFacts:
    """Measured, not calculated: ``samples`` snaps, split evenly over the four calls."""
    rng = random.Random(f"{seed}/facts/{play}")
    yards: list[float] = []
    groups: list[list[float]] = [[], [], []]
    turnovers = 0
    for number in range(samples):
        result = stop_result(play, number % 4)
        what, gained = resolve_play(settings.plays[play], result, 0.0, rng)
        yards.append(gained)
        groups[result].append(gained)
        turnovers += what in ("interception", "fumble")
    average = sum(yards) / samples

    def share(count: int) -> float:
        return 100.0 * count / samples

    return PlayFacts(
        average,
        tuple(sum(group) / len(group) for group in groups),
        sqrt(sum((value - average) ** 2 for value in yards) / samples),
        share(sum(value < 0 for value in yards)),
        share(sum(value <= 0 for value in yards)),
        share(sum(value >= 15 for value in yards)),
        share(turnovers),
    )


def equal_average_settings(samples: int, seed: int) -> Settings:
    """What if every play had to gain exactly the same on average? Only ``gain`` changes."""
    settings = SETTINGS
    target = sum(play_facts(play, samples, seed).average for play in range(4)) / 4
    for _ in range(4):
        plays = []
        for number, play in enumerate(settings.plays):
            short = target - play_facts(number, samples, seed, settings).average
            plays.append(replace(play, gain=tuple(gain + short for gain in play.gain)))
        settings = replace(settings, plays=tuple(plays))
    return settings


PICKER_MATCHES = (
    Match(BALANCED, rival_picker="random"),
    Match(BALANCED, rival_picker="freshest"),
    Match(BALANCED, picker="freshest", rival_picker="random"),
    Match(BALANCED, picker="noticing"),
)
EXTREME_DECKS = ("Only Inside Run", "Only Outside Run", "All safe plays", "All risky plays")


def print_play_facts(settings: Settings, seed: int) -> None:
    print(f"{'':<14}{'Avg':>6}{'Open':>7}{'Small':>7}{'Big':>7}{'Swing':>7}{'Loses':>8}"
          f"{'0 or less':>11}{'15+':>7}{'Turnover':>10}")
    for play, name in enumerate(PLAY_NAMES):
        facts = play_facts(play, 200_000, seed, settings)
        print(f"{name:<14}{facts.average:>6.2f}" + "".join(f"{v:>7.2f}" for v in facts.by_result)
              + f"{facts.swing:>7.2f}{facts.lose_yards:>7.1f}%{facts.no_gain:>10.1f}%"
              f"{facts.fifteen_plus:>6.1f}%{facts.turnover:>9.1f}%")


def report(games: int, seed: int, workers: int) -> bool:
    """Print every table. True when the fairness goal is met."""
    began = time.perf_counter()
    print(f"Four-play fairness: seed {seed}, {games:,} games per line "
          f"({2 * games:,} for groups 1-4 against the even defense)\n")
    print("EACH PLAY (fresh players, even calls)")
    print_play_facts(SETTINGS, seed)

    fair = [Match(deck) for deck in FAIR_DECKS]
    careful = [Match(deck, rival_picker="noticing") for deck in FAIR_DECKS]
    other = [Match(STAR_DECK), *PICKER_MATCHES, *careful] + [
        Match(deck, defense) for defense in DEFENSES[1:] for deck in DECKS
    ]
    equal = equal_average_settings(40_000, seed)
    with get_context("spawn").Pool(workers) as pool:
        results = run_matches(fair, 2 * games, seed, pool=pool)
        results.update(run_matches(other, games, seed, pool=pool))
        forced = run_matches([Match(deck) for deck in EXTREME_DECKS], games, seed, equal, pool)

    print("\nWIN RATE against the balanced starting deck (95% margin)")
    print(f"{'':<26}{'Even defense':>16}{'Light learner':>16}{'Strong learner':>16}")
    for deck in DECKS:
        cells = [results[Match(deck, defense)] for defense in DEFENSES]
        print(f"{deck:<26}" + "".join(f"{c.win_rate:>9.1f} ±{c.error:>4.1f} " for c in cells))

    print("\nPICKING PLAYS (same balanced deck, even defense)")
    for match in PICKER_MATCHES:
        cell = results[match]
        print(f"{match.picker + ' against ' + match.rival_picker:<30}"
              f"{cell.win_rate:>5.1f} ±{cell.error:>4.1f}")

    print("\nIF THE BALANCED DECK'S PLAYER ALSO NOTICES WHAT IS FAILING (even defense)")
    for match in careful:
        print(f"{match.deck:<30}{results[match].win_rate:>5.1f} ±{results[match].error:>4.1f}")

    print("\nWHAT IF every play gained the same on average? (not the settings above)")
    print_play_facts(equal, seed)
    for match, cell in forced.items():
        print(f"{match.deck:<30}{cell.win_rate:>5.1f} ±{cell.error:>4.1f}")

    print("\nTHE GAMES (even defense, tested deck)")
    print(f"{'':<26}{'Points':>8}{'Rival':>8}{'Snaps':>7}{'Yds/snap':>10}{'Lead bars':>11}"
          f"{'Overtime':>10}")
    for deck in DECKS:
        cell = results[Match(deck)]
        print(f"{deck:<26}{cell.points[0] / cell.games:>8.1f}{cell.points[1] / cell.games:>8.1f}"
              f"{cell.snaps[0] / cell.games:>7.1f}{cell.yards[0] / cell.snaps[0]:>10.2f}"
              f"{cell.lead_bars[0] / cell.snaps[0]:>11.2f}"
              f"{100 * cell.overtimes / cell.games:>9.1f}%")

    misses = [match.deck for match in fair
              if abs(results[match].win_rate - 50.0) > FAIR_MARGIN]
    worst = max(fair, key=lambda match: abs(results[match].win_rate - 50.0))
    print(f"\nGOAL (groups 1-4 within {FAIR_MARGIN:.0f} points of 50%): "
          + ("MET" if not misses else "MISSED by " + ", ".join(misses))
          + f". Furthest: {worst.deck} at {results[worst].win_rate:.1f}%.")
    print(f"{time.perf_counter() - began:.0f} s on {workers} processes")
    return not misses


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--games", type=int, default=9000,
                        help="games per line (twice that for the fairness goal)")
    parser.add_argument("--seed", type=int, default=2300)
    parser.add_argument("--workers", type=int, default=default_workers())
    options = parser.parse_args()
    if options.games < 1 or options.workers < 1:
        parser.error("--games and --workers must be at least 1")
    report(options.games, options.seed, options.workers)


if __name__ == "__main__":
    main()
