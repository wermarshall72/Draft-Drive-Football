"""How much is each strategy coach and card version of plan step 29 worth? A seeded check on
the real match engine.

Whole matches between two equal teams of average drafted players: the other team has the
starting decks, no perks, and no coaches. The tested team is Team A in half the games. The
Standard AI plays both; the tested team also plays what its own items ask for whenever its
hand allows, as a player who built the deck would (``--plainly`` turns that off).

By default each coach is measured in a deck that suits it and in the plain starting deck,
with and without the coach. ``--versions`` does the same with four cards of each special
version against the same deck with plain cards. ``--combos`` plays the strongest builds for
each head coach, ``--hands`` Big Hand and Hand Raid, and ``--try`` other magnitudes.
Results: docs/shop-build-balance.md.

    .venv/bin/python scripts/measure_shop_builds.py
    .venv/bin/python scripts/measure_shop_builds.py --versions
    .venv/bin/python scripts/measure_shop_builds.py --combos --games 2500
    .venv/bin/python scripts/measure_shop_builds.py --try film_loop=0.5,1
"""

from __future__ import annotations

import argparse
import gc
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
from scripts.measure_head_coaches import START, START_CALLS, _deck, team
from src.engine import football_coaches
from src.engine.football import FootballMatchState
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import BARS_PER_YARD, FootballAIDifficulty
from src.engine.football_ai_shop import stable_seed
from src.engine.football_card_effects import play_reading, scheme_reading, snap_situation
from src.engine.football_coach_effects import secret_strategy_yards
from src.engine.football_coaches import FootballCoachPair, coach_for_id
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    FootballAwaitedAction,
    FootballCardEffect,
    FootballPlayerPerkKind as K,
    FootballPosition as Pos,
    FootballTeamSide,
    RUN_FAMILIES,
)
from src.engine.football_fatigue import run_it_back_sides
from src.engine.football_head_coaches import secret_coach_yards
from src.engine.football_perk_context import opponent, perk_history
from src.engine.football_roster import FootballCoachAssignment
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG

COACHES = {card.card_id: card for card in COACH_UPGRADE_CATALOG}
STRATEGY = tuple(card.card_id for card in COACH_UPGRADE_CATALOG)[21:]


@dataclass(frozen=True)
class Team:
    """One tested team: decks, perks, head coaches (offense, defense), and shop coaches."""

    offense: tuple[str, ...] = START
    defense: tuple[str, ...] = START_CALLS
    perks: tuple[tuple[Pos, K], ...] = ()
    staff: tuple[str | None, str | None] = (None, None)
    coaches: tuple[str, ...] = ()
    saved: int = 0
    # Magnitudes to try instead of the catalog's, by coach.
    values: tuple[tuple[str, float], ...] = ()

    def plus(self, *coaches: str) -> "Team":
        return replace(self, coaches=self.coaches + coaches)


def _cards(text: str, prefix: str = "") -> tuple[str, ...]:
    """'inside_run_rb*3 deep_pass_wr' as card ids."""
    ids: list[str] = []
    for item in text.split():
        name, _, count = item.partition("*")
        ids += [prefix + name] * int(count or 1)
    return tuple(ids)


def _calls(text: str) -> tuple[str, ...]:
    return _cards(text, "stop_")


RUNS = _cards("inside_run_rb*2 inside_run_ol*2 outside_run_rb outside_run_wr inside_run_wr short_pass_wr")
BOTH_RUNS = _cards("inside_run_rb*2 inside_run_ol outside_run_rb*2 outside_run_wr short_pass_wr deep_pass_qb")
PASSES = _cards("short_pass_wr*2 short_pass_qb short_pass_rb deep_pass_qb deep_pass_wr deep_pass_ol inside_run_rb")
DEEP = _cards("deep_pass_wr*2 deep_pass_qb deep_pass_ol short_pass_wr*2 short_pass_qb inside_run_rb")
ONE_STAR = _cards("inside_run_rb*2 outside_run_rb short_pass_rb*2 deep_pass_rb inside_run_ol short_pass_wr")
ONE_PLAY = _cards("inside_run_rb*2 inside_run_ol*2 inside_run_wr inside_run_qb short_pass_wr deep_pass_qb")
DRAWS = (*START, "offensive_draw", "offensive_draw", "water_break")
FOUR_KINDS = _calls("inside_run_dl outside_run_cb short_pass_lb deep_pass_s inside_run_lb outside_run_s short_pass_cb deep_pass_dl")
ONE_CALL = _calls("deep_pass_s*2 deep_pass_cb*2 deep_pass_dl deep_pass_lb short_pass_cb inside_run_lb")
TIRING = _calls("inside_run_dl_tires outside_run_lb_tires short_pass_cb_tires deep_pass_s_tires inside_run_lb "
                "outside_run_cb short_pass_lb deep_pass_dl")

SUITS: dict[str, Team] = {
    "ground_game": Team(RUNS),
    "air_show": Team(PASSES),
    "open_field": Team(BOTH_RUNS),
    "bombs_away": Team(DEEP),
    "run_it_back": Team(_cards("inside_run_rb*4 inside_run_ol inside_run_wr short_pass_rb deep_pass_wr"), staff=("same_play", None)),
    "star_treatment": Team(ONE_STAR, perks=((Pos.RB, K.IRON_MAN),)),
    "card_counter": Team(DRAWS, perks=((Pos.WR, K.SPARK_PLUG), (Pos.RB, K.SPARK_PLUG)), staff=("big_hand", None)),
    "run_stuffers": Team(),
    "pass_blanket": Team(),
    "run_blitz": Team(),
    "pass_rush": Team(),
    "film_loop": Team(defense=ONE_CALL),
    "disguise": Team(defense=FOUR_KINDS),
    "takeaway_spark": Team(perks=((Pos.LINEBACKERS, K.BALL_HAWK), (Pos.CORNERBACKS, K.BALL_HAWK)),
                           staff=(None, "takeaways")),
    "empty_hands": Team(perks=((Pos.CORNERBACKS, K.PICKPOCKET), (Pos.LINEBACKERS, K.PICKPOCKET)),
                        staff=(None, "hand_raid")),
    "heavy_legs": Team(defense=TIRING, perks=((Pos.D_LINE, K.BRUISER), (Pos.LINEBACKERS, K.BRUISER)), staff=(None, "wear_down")),
    "bend_dont_break": Team(perks=((Pos.SAFETIES, K.LAST_STAND),)),
}


def _with_versions(team_: Team, effect: str, count: int = 4) -> Team:
    """``team_`` with ``count`` plain cards turned into this version: of the play it owns most
    for Copies, else spread over its cards."""
    offense = effect in ("copies", "new_play", "same_lead", "draws")
    cards = list(team_.offense if offense else team_.defense)
    order = [i for i, card in enumerate(cards) if card.count("_") == 2]
    if effect == "copies":
        plays = Counter(cards[i].rsplit("_", 1)[0] for i in order)
        order.sort(key=lambda i: -plays[cards[i].rsplit("_", 1)[0]])
    elif effect != "copies" and offense:
        order = order[::2] + order[1::2]
    for i in order[:count] if offense else [i for i, card in enumerate(cards) if card.count("_") == 3][:count]:
        cards[i] += f"_{effect}"
    return replace(team_, **{"offense" if offense else "defense": tuple(cards)})


VERSIONS: dict[str, Team] = {
    "copies": Team(ONE_PLAY),
    "new_play": Team(staff=(None, None)),
    "same_lead": Team(ONE_STAR, perks=((Pos.RB, K.IRON_MAN),)),
    "draws": Team(DRAWS, perks=((Pos.WR, K.SPARK_PLUG),), staff=("big_hand", None), coaches=("card_counter",)),
    "ball_hunter": Team(),
    "same_call": Team(defense=_calls("deep_pass_s deep_pass_cb deep_pass_dl deep_pass_lb deep_pass_s short_pass_cb inside_run_lb outside_run_s")),
    "new_call": Team(defense=FOUR_KINDS),
    "goal_line": Team(),
}


def _plain_cards(built: Team) -> Team:
    """The same build before step 29's versions: every version turned into its plain card."""
    return replace(
        built, offense=tuple(card if card.startswith("offensive") else "_".join(card.split("_")[:3]) for card in built.offense),
        defense=tuple("_".join(card.split("_")[:4]) for card in built.defense))


class BuildAI(FootballAI):
    """The Standard AI, but it plays what its own items ask for when its hand allows: their
    yards count double beside a lead's energy, and a call they strengthen always comes first."""

    def _sensible_play_score(self, state, play) -> float:
        score = super()._sensible_play_score(state, play)
        if state.awaited_action is FootballAwaitedAction.CONVERSION:
            return score
        return score + self._perk_play_bonus(state, play) + BARS_PER_YARD * play_reading(
            play, snap_situation(state, self.team_side)).yards

    def _choose_defensive_scheme(self, state, schemes):
        worth = {}
        for call in schemes:
            reading = scheme_reading(call, snap_situation(state, opponent(self.team_side)), None)
            worth[call] = (secret_coach_yards(state, self.team_side, call) - reading.yards
                           + secret_strategy_yards(state, self.team_side, call)
                           + self._next_drives(state, call))
        best = max(worth.values())
        return super()._choose_defensive_scheme(state, tuple(call for call in schemes if worth[call] > best - 0.1))

    def _next_drives(self, state, call) -> float:
        """Disguise pays later for a play not stopped yet."""
        from src.engine.football_enums import FootballCoachUpgradeKind

        upgrades = state.team_a_coach_upgrades if self.team_side is FootballTeamSide.TEAM_A else state.team_b_coach_upgrades
        if not any(item.kind is FootballCoachUpgradeKind.CALL_VARIETY_YARDS for item in upgrades):
            return 0.0
        return 0.5 * (DEFENSIVE_SCHEME_FAMILIES[call] not in perk_history(state).past_calls(self.team_side))


def _roster(name: str, tested: Team | None):
    built = team(name, perks=tested.perks if tested else ())
    if tested is None or tested.staff == (None, None):
        return built
    return replace(built, coach_assignment=FootballCoachAssignment(*(
        coach_id or idle for coach_id, idle in zip(tested.staff, _IDLE))))


# A seat a Team leaves empty is held by a head coach worth nothing.
_IDLE = ("idle_offense", "idle_defense")
football_coaches.COACHES_BY_ID = MappingProxyType({
    **football_coaches.COACHES_BY_ID,
    **{idle: replace(football_coaches.COACHES_BY_ID[kind], value=1e-9)
       for idle, kind in zip(_IDLE, ("run_heavy", "takeaways"))},
})


def _upgrades(tested: Team) -> tuple:
    """The team's shop coaches, with the magnitudes it tries."""
    values = dict(tested.values)
    return tuple(
        replace(COACHES[card_id].coach_upgrade_effect, magnitude=values[card_id])
        if card_id in values else COACHES[card_id].coach_upgrade_effect
        for card_id in tested.coaches)


def play_match(tested: Team, seed: int, number: int, plainly: bool = False):
    match_seed = stable_seed(seed, "shop_build", number) & 0xFFFFFFFF
    side = FootballTeamSide.TEAM_A if number % 2 == 0 else FootballTeamSide.TEAM_B
    rosters = [_roster("Tested", tested), _roster("Other", None)]
    decks = [(tested.offense, tested.defense), (START, START_CALLS)]
    letters = "ab" if side is FootballTeamSide.TEAM_A else "ba"
    if side is FootballTeamSide.TEAM_B:
        rosters.reverse()
    state = _new_match(*rosters, match_seed, **{
        f"{letter}_decks": (_deck(letter, "offense", offense), _deck(letter, "defense", defense))
        for letter, (offense, defense) in zip(letters, decks)
    }, **{f"{letters[0]}_upgrades": _upgrades(tested), f"{letters[0]}_saved_ap": tested.saved})
    ais = [
        (BuildAI if owner is side and not plainly else FootballAI)(
            owner, FootballAIDifficulty.STANDARD, match_seed + offset)
        for offset, owner in enumerate(FootballTeamSide, start=1)
    ]
    return _play_out(state, ais), side


_STATS = ("runs", "run_losses", "passes", "incomplete", "sacks", "takeaways")


def _quick() -> None:
    """In a worker: leave out the state's own checks (they change nothing) and most garbage
    collection, about a third of a match's time."""
    def opening(state) -> None:
        if state.opening_possession is None:
            object.__setattr__(state, "opening_possession", state.possession)

    FootballMatchState.__post_init__ = opening
    gc.freeze()
    gc.set_threshold(100_000, 50, 50)


def _chunk(job) -> Counter:
    tested, plainly, seed, start, stop = job
    told: Counter = Counter()
    for number in range(start, stop):
        state, side = play_match(tested, seed, number, plainly)
        told["games"] += 1
        told["wins"] += state.final_result.winner is side
        ahead = state.team_a_score - state.team_b_score
        told["points"] += ahead if side is FootballTeamSide.TEAM_A else -ahead
        for snap in perk_history(state).snaps:
            if snap.team is side or snap.reversed:
                continue
            is_run = snap.family in RUN_FAMILIES
            told["runs" if is_run else "passes"] += 1
            told["run_losses" if is_run else "sacks"] += snap.yards < 0
            told["incomplete"] += snap.incomplete
            told["takeaways"] += snap.turnover
    return told


def measure(rows: list[Team], games: int, seed: int, workers: int,
            plainly: bool = False) -> list[Counter]:
    """The counts for each team; every team plays the same matches."""
    unique = list(dict.fromkeys(rows))
    jobs = [(row, plainly, seed, start, min(games, start + 50))
            for start in range(0, games, 50) for row in unique]
    with get_context("spawn").Pool(workers, initializer=_quick) as pool:
        chunks = pool.map(_chunk, jobs, chunksize=1)
    totals = {row: Counter() for row in unique}
    for (row, *_), chunk in zip(jobs, chunks):
        totals[row].update(chunk)
    return [totals[row] for row in rows]


def share(counts: Counter) -> float:
    return counts["wins"] / counts["games"]


def _gain(with_: Counter, without: Counter) -> str:
    """Points added, with the 95% margin of the difference."""
    a, b, games = share(with_), share(without), with_["games"]
    points = (with_["points"] - without["points"]) / games
    return f"{100 * (a - b):+.1f} (±{196 * sqrt((a * (1 - a) + b * (1 - b)) / games):.1f}), {points:+.1f} pts"


def _per_game(counts: Counter) -> str:
    games = counts["games"]
    return (f"{counts['run_losses'] / counts['runs']:.1%} | {counts['incomplete'] / counts['passes']:.1%} | "
            f"{counts['sacks'] / counts['passes']:.1%} | {counts['takeaways'] / games:.2f}")


# -- the strongest builds for each head coach ------------------------------------------------

_IRON = (Pos.RB, K.IRON_MAN)
_STAR_DECK = _cards("inside_run_rb_same_lead*2 outside_run_rb_same_lead short_pass_rb_same_lead deep_pass_rb deep_pass_rb short_pass_rb")
_LOOP = _calls("deep_pass_s_same_call*2 deep_pass_cb_same_call*2 deep_pass_s deep_pass_cb")
_BOMBS = _cards("deep_pass_wr_copies*2 deep_pass_qb_copies*2 deep_pass_wr deep_pass_qb short_pass_wr")
_GROUND = _cards("inside_run_rb_copies*2 inside_run_ol_copies*2 inside_run_rb inside_run_ol outside_run_rb")
COMBOS: tuple[tuple[str, str, Team], ...] = (
    ("run_heavy", "Ground Game + Open Field, COPIES inside runs, Bulldozer + Broken Record", Team(
        _GROUND, perks=((Pos.RB, K.BROKEN_RECORD), (Pos.O_LINE, K.BULLDOZER)), staff=("run_heavy", None),
        coaches=("ground_game", "open_field", "star_treatment"))),
    ("run_heavy", "Ground Game + Run It Back, outside runs, Home Run", Team(
        _cards("outside_run_rb_copies*2 outside_run_wr_copies*2 outside_run_rb outside_run_wr"),
        perks=((Pos.RB, K.HOME_RUN), (Pos.WR, K.HOME_RUN)), staff=("run_heavy", None),
        coaches=("ground_game", "open_field", "run_it_back"))),
    ("many_plays", "Card Counter, NEW PLAY on all four plays, two Wild Cards", Team(
        _cards("inside_run_rb_new_play outside_run_wr_new_play short_pass_wr_new_play deep_pass_rb_new_play "
               "inside_run_wr outside_run_rb short_pass_rb deep_pass_wr"),
        perks=((Pos.RB, K.WILD_CARD), (Pos.WR, K.WILD_CARD)), staff=("many_plays", None),
        coaches=("star_treatment", "card_counter", "open_field"))),
    ("pass_heavy", "Bombs Away + Air Show, COPIES deep passes, Home Run + Sky High", Team(
        _BOMBS, perks=((Pos.QB, K.HOME_RUN), (Pos.WR, K.SKY_HIGH)), staff=("pass_heavy", None),
        coaches=("bombs_away", "air_show", "star_treatment"))),
    ("pass_heavy", "Air Show + Card Counter, short passes that draw", Team(
        _cards("short_pass_wr_copies*2 short_pass_qb_copies*2 short_pass_wr_draws short_pass_qb_draws"),
        perks=((Pos.QB, K.SKY_HIGH), (Pos.WR, K.SKY_HIGH)), staff=("pass_heavy", None),
        coaches=("air_show", "bombs_away", "card_counter"))),
    ("same_play", "Run It Back + Ground Game, COPIES inside runs, Broken Record", Team(
        _GROUND, perks=((Pos.RB, K.BROKEN_RECORD), (Pos.O_LINE, K.BROKEN_RECORD)), staff=("same_play", None),
        coaches=("run_it_back", "ground_game", "open_field"))),
    ("same_play", "Run It Back + Air Show, COPIES short passes, Broken Record", Team(
        _cards("short_pass_wr_copies*2 short_pass_qb_copies*2 short_pass_wr short_pass_qb"),
        perks=((Pos.WR, K.BROKEN_RECORD), (Pos.QB, K.BROKEN_RECORD)), staff=("same_play", None),
        coaches=("run_it_back", "air_show", "bombs_away"))),
    ("star_player", "Star Treatment, SAME LEAD, Iron Man RB", Team(
        _STAR_DECK, perks=(_IRON,), staff=("star_player", None), coaches=("star_treatment", "ground_game", "open_field"))),
    ("star_player", "Star Treatment, SAME LEAD runs, Bulldozer RB, Run It Back", Team(
        _cards("inside_run_rb_same_lead*4 inside_run_rb_copies*2"), perks=((Pos.RB, K.BULLDOZER),),
        staff=("star_player", None), coaches=("star_treatment", "ground_game", "run_it_back"))),
    ("big_hand", "Card Counter, DRAWS and Spark Plug", Team(
        _cards("short_pass_wr_draws*2 inside_run_rb_draws*2 deep_pass_wr outside_run_rb short_pass_rb "
               "offensive_draw*2"),
        perks=((Pos.WR, K.SPARK_PLUG), (Pos.RB, K.SPARK_PLUG)), staff=("big_hand", None),
        coaches=("card_counter", "star_treatment", "open_field"))),
    ("big_saver", "Star Treatment + Ground Game, two Moneybags, 12 AP saved", Team(
        _cards("inside_run_rb*2 outside_run_rb short_pass_rb inside_run_qb*2 outside_run_qb"), saved=12,
        perks=((Pos.QB, K.MONEYBAGS), (Pos.RB, K.MONEYBAGS)), staff=("big_saver", None),
        coaches=("star_treatment", "ground_game", "open_field"))),
    ("fourth_down", "Go-For-It, Ground Game, Clutch", Team(
        _cards("inside_run_rb_later_downs*2 inside_run_ol_later_downs*2 inside_run_rb inside_run_ol"),
        perks=((Pos.RB, K.CLUTCH), (Pos.O_LINE, K.CLUTCH)), staff=("fourth_down", None),
        coaches=("go_for_it_coach", "ground_game", "star_treatment"))),
    ("takeaways", "Takeaway Spark + Run Blitz + Pass Rush, BALL HUNTER, Ball Hawks", Team(
        defense=_calls("inside_run_lb_ball_hunter outside_run_cb_ball_hunter short_pass_lb_ball_hunter deep_pass_cb_ball_hunter "
                       "inside_run_cb deep_pass_lb"),
        perks=((Pos.LINEBACKERS, K.BALL_HAWK), (Pos.CORNERBACKS, K.BALL_HAWK)), staff=(None, "takeaways"),
        coaches=("takeaway_spark", "run_blitz", "pass_rush"))),
    ("same_call", "Film Loop, SAME CALL deep, Stubborn", Team(
        defense=_LOOP, perks=((Pos.SAFETIES, K.STUBBORN), (Pos.CORNERBACKS, K.STUBBORN)), staff=(None, "same_call"),
        coaches=("film_loop", "pass_blanket", "bend_dont_break"))),
    ("same_call", "Film Loop, SAME CALL inside run, Stubborn", Team(
        defense=_calls("inside_run_dl_same_call*2 inside_run_lb_same_call*2 inside_run_dl inside_run_lb"),
        perks=((Pos.D_LINE, K.STUBBORN), (Pos.LINEBACKERS, K.STUBBORN)), staff=(None, "same_call"),
        coaches=("film_loop", "pass_blanket", "bend_dont_break"))),
    ("run_wall", "Run Stuffers + Run Blitz, pass calls, No Fly", Team(
        defense=_calls("deep_pass_s*2 deep_pass_cb*2 short_pass_s short_pass_cb"),
        perks=((Pos.SAFETIES, K.NO_FLY), (Pos.CORNERBACKS, K.NO_FLY)), staff=(None, "run_wall"),
        coaches=("run_stuffers", "run_blitz", "bend_dont_break"))),
    ("pass_wall", "Pass Blanket + Pass Rush, run calls, Brick Wall", Team(
        defense=_calls("inside_run_dl*2 inside_run_lb*2 outside_run_dl outside_run_lb"),
        perks=((Pos.D_LINE, K.BRICK_WALL), (Pos.LINEBACKERS, K.BRICK_WALL)), staff=(None, "pass_wall"),
        coaches=("pass_blanket", "pass_rush", "bend_dont_break"))),
    ("many_calls", "Disguise, NEW CALL, Shapeshifters", Team(
        defense=_calls("inside_run_dl_new_call outside_run_s_new_call short_pass_dl_new_call deep_pass_s_new_call "
                       "inside_run_s deep_pass_dl"),
        perks=((Pos.D_LINE, K.SHAPESHIFTER), (Pos.SAFETIES, K.SHAPESHIFTER)), staff=(None, "many_calls"),
        coaches=("disguise", "bend_dont_break", "pass_blanket"))),
    ("hand_raid", "Empty Hands, Pickpockets", Team(
        perks=((Pos.CORNERBACKS, K.PICKPOCKET), (Pos.LINEBACKERS, K.PICKPOCKET)), staff=(None, "hand_raid"),
        coaches=("empty_hands", "heavy_legs", "pass_blanket"))),
    ("wear_down", "Heavy Legs, TIRES calls, Bruisers", Team(
        defense=TIRING, perks=((Pos.D_LINE, K.BRUISER), (Pos.LINEBACKERS, K.BRUISER)), staff=(None, "wear_down"),
        coaches=("heavy_legs", "bend_dont_break", "pass_blanket"))),
    ("last_line", "Bend Don't Break, GOAL LINE calls, Last Stands", Team(
        defense=_calls("inside_run_s_goal_line outside_run_cb_goal_line short_pass_cb_goal_line deep_pass_s_goal_line "
                       "inside_run_cb deep_pass_cb"),
        perks=((Pos.SAFETIES, K.LAST_STAND), (Pos.CORNERBACKS, K.LAST_STAND)), staff=(None, "last_line"),
        coaches=("bend_dont_break", "pass_blanket", "run_stuffers"))),
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=29)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--only", nargs="*", default=None, help="these coaches, versions, or head coaches")
    parser.add_argument("--try", nargs="*", dest="tries", metavar="COACH=A,B",
                        help="try these magnitudes for a coach in the deck that suits it")
    parser.add_argument("--plain-too", action="store_true", help="--try in the plain deck as well")
    parser.add_argument("--versions", action="store_true")
    parser.add_argument("--combos", action="store_true")
    parser.add_argument("--hands", action="store_true", help="Big Hand and Hand Raid with their coaches")
    parser.add_argument("--plainly", action="store_true", help="the Standard AI, with nothing done on purpose")
    args = parser.parse_args()
    started = time.perf_counter()

    def run(rows):
        return measure(rows, args.games, args.seed, args.workers, args.plainly)

    wanted = lambda name: args.only is None or name in args.only
    if args.hands:
        rows = {
            "Nothing": Team(),
            "Big Hand": Team(staff=("big_hand", None)),
            "Card Counter": Team(coaches=("card_counter",)),
            "Big Hand + Card Counter": Team(staff=("big_hand", None), coaches=("card_counter",)),
            "Hand Raid": Team(staff=(None, "hand_raid")),
            "Empty Hands": Team(coaches=("empty_hands",)),
            "Hand Raid + Empty Hands": Team(staff=(None, "hand_raid"), coaches=("empty_hands",)),
        }
        print("| Starting decks with | Win rate | Points a game |\n|---|---|---|")
        for name, counts in zip(rows, run(list(rows.values()))):
            print(f"| {name} | {share(counts):.1%} | {counts['points'] / counts['games']:+.1f} |")
    elif args.tries:
        rows, lines = [], []
        for text in args.tries:
            name, _, amounts = text.partition("=")
            for amount in amounts.split(","):
                for deck, built in (("suited", SUITS[name]), ("plain", Team()))[:2 if args.plain_too else 1]:
                    rows += [built, replace(built.plus(name), values=((name, float(amount)),))]
                    lines.append(f"| {name} | {amount} | {deck} |")
        told = run(rows)
        print("| Coach | Amount | Deck | Without | Adds |\n|---|---|---|---|---|")
        for index, line in enumerate(lines):
            print(f"{line} {share(told[2 * index]):.1%} | {_gain(told[2 * index + 1], told[2 * index])} |")
    elif args.versions:
        names = [name for name in VERSIONS if wanted(name)]
        rows = [row for name in names for row in (
            VERSIONS[name], _with_versions(VERSIONS[name], name), Team(), _with_versions(Team(), name))]
        told = run(rows)
        print("| Version | Suited deck, plain cards | Four of them add | Added to the plain deck |")
        print("|---|---|---|---|")
        for index, name in enumerate(names):
            plain, special, start, started_with = told[4 * index:4 * index + 4]
            print(f"| {name} | {share(plain):.1%} | {_gain(special, plain)} | {_gain(started_with, start)} |")
    elif args.combos:
        combos = [combo for combo in COMBOS if wanted(combo[0])]
        rows = [row for _coach, _name, built in combos for row in (_plain_cards(replace(built, coaches=())), replace(built, coaches=()), built)]
        told = run(rows)
        print("| Head coach | Build | Perks and plain cards | With the versions | And the shop coaches |")
        print("|---|---|---|---|---|")
        for index, (coach, name, _built) in enumerate(combos):
            print(f"| {coach_for_id(coach).name} | {name} | " + " | ".join(
                f"{share(counts):.1%}" for counts in told[3 * index:3 * index + 3]) + " |")
    else:
        names = [name for name in STRATEGY if wanted(name)]
        rows = [row for name in names for row in (SUITS[name], SUITS[name].plus(name), Team(), Team().plus(name))]
        told = run(rows)
        print("| Coach | Suited deck without | Adds | Adds to the plain deck | Rival runs lost | "
              "Passes incomplete | Sacks | Takeaways a game |")
        print("|---|---|---|---|---|---|---|---|")
        for index, name in enumerate(names):
            plain, coached, start, started_with = told[4 * index:4 * index + 4]
            print(f"| {name} | {share(plain):.1%} | {_gain(coached, plain)} | {_gain(started_with, start)} | "
                  f"{_per_game(coached)} |")
        print(f"| none | | | | {_per_game(run([Team()])[0])} |")
    print(f"\n{args.games} games a row, seed {args.seed}, {time.perf_counter() - started:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
