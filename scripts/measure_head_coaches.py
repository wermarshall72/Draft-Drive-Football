"""How much is each head coach worth? A seeded check on the real match engine.

Whole matches between two equal teams of average drafted players with the starting decks, no
perks, and no other coaches: one team has one head coach. The tested team is Team A in half
the games, and the Standard AI plays both.

A plain row is the coach as a rival uses it. ``+`` after a coach is "on purpose": the team
plays what the coach's sentence asks whenever its hand allows, as a player who hired it
would. ``~`` is "at random": it never thinks of the coach. ``--hands`` shows what is left to
choose from on each of the tested team's snaps, and on the other team's.

Big Saver needs unspent AP: ``--saved`` gives the tested team that much, and ``--spent`` the
other team that much AP of whole-run power upgrades, so saving is not free.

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
from src.engine.football_ai_settings import BARS_PER_YARD, FootballAIDifficulty
from src.engine.football_ai_shop import stable_seed
from src.engine.football_coaches import FootballCoachKind, FootballCoachSide, coach_for_id
from src.engine.football_decks import STARTING_DEFENSIVE_ACTIONS, STARTING_OFFENSIVE_ACTIONS
from src.engine.football_enums import (
    OFFENSIVE_PLAY_FAMILIES,
    PLAY_KEYS,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballPlayerPerkKind as K,
    FootballPosition,
    FootballTeamSide,
)
from src.engine.football_fatigue import MIN_BARS, team_energy
from src.engine.football_head_coaches import kicking_coach, offense_coach_yards, secret_coach_yards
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
PURPOSE, RANDOM = "+", "~"  # after a coach: played as its sentence asks, or never thinking of it
ON_PURPOSE = "same_call+"
GO_ON_PURPOSE, GO_FROM = 7, 40  # 4th Down on purpose: go with this far to go, from here on
CHOICES = ("fourth_down", "big_hand", "hand_raid", "same_play", "star_player", "same_call", "many_calls")  # where how you play matters most
START = tuple(action.value for action in STARTING_OFFENSIVE_ACTIONS)
START_CALLS = tuple(action.value for action in STARTING_DEFENSIVE_ACTIONS)


@dataclass(frozen=True)
class Build:
    name: str
    coach: str
    offense: tuple[str, ...] = START
    defense: tuple[str, ...] = START_CALLS
    perks: tuple[tuple[FootballPosition, K], ...] = ()
    saved: int = 0  # the unspent AP it plays with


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
    # Plan step 28.
    Build("Air show: six deep passes and two short", "pass_heavy", (
        "deep_pass_qb", "deep_pass_wr", "deep_pass_rb", "deep_pass_ol", "deep_pass_qb", "deep_pass_wr",
        "short_pass_wr", "short_pass_rb"), perks=((_P.QB, K.HOME_RUN), (_P.WR, K.SKY_HIGH))),
    Build("Quick game: six short passes and two runs", "pass_heavy", (
        "short_pass_wr", "short_pass_wr", "short_pass_rb", "short_pass_qb", "short_pass_qb", "short_pass_ol",
        "inside_run_rb", "outside_run_rb"), perks=((_P.WR, K.SPARK_PLUG), (_P.QB, K.SKY_HIGH))),
    Build("Late downs: passes that shine later", "pass_heavy", (
        "short_pass_wr_later_downs", "deep_pass_qb_later_downs", "short_pass_rb_grows", "deep_pass_wr_grows",
        "short_pass_qb", "deep_pass_rb", "inside_run_ol", "outside_run_qb"),
        perks=((_P.WR, K.CLUTCH), (_P.QB, K.SKY_HIGH))),
    Build("Ground hammer: six inside runs", "same_play+", (
        "inside_run_rb", "inside_run_rb", "inside_run_ol", "inside_run_ol", "inside_run_wr", "inside_run_qb",
        "short_pass_wr", "deep_pass_qb"), perks=((_P.RB, K.BROKEN_RECORD), (_P.O_LINE, K.BULLDOZER))),
    Build("Short-pass machine: six short passes", "same_play+", (
        "short_pass_wr", "short_pass_wr", "short_pass_rb", "short_pass_qb", "short_pass_ol", "short_pass_qb",
        "outside_run_rb", "deep_pass_wr"), perks=((_P.WR, K.BROKEN_RECORD), (_P.QB, K.SKY_HIGH))),
    Build("Two halves: four outside runs, four deep passes", "same_play+", (
        "outside_run_wr", "outside_run_rb", "outside_run_qb", "outside_run_ol", "deep_pass_qb", "deep_pass_wr",
        "deep_pass_rb", "deep_pass_ol"), perks=((_P.QB, K.HOME_RUN), (_P.WR, K.HOME_RUN))),
    Build("One star: the RB leads every play", "star_player+", (
        "inside_run_rb", "inside_run_rb", "outside_run_rb", "outside_run_rb", "short_pass_rb", "short_pass_rb",
        "deep_pass_rb", "deep_pass_rb"), perks=((_P.RB, K.IRON_MAN),)),
    Build("Half a star: the RB leads four of eight", "star_player+", (
        "inside_run_rb", "outside_run_rb", "short_pass_rb", "deep_pass_rb", "inside_run_ol", "outside_run_wr",
        "short_pass_wr", "deep_pass_qb"), perks=((_P.RB, K.BULLDOZER), (_P.WR, K.SKY_HIGH))),
    Build("Two stars: the QB and WR lead four each", "star_player+", (
        "inside_run_qb", "outside_run_qb", "short_pass_qb", "deep_pass_qb", "inside_run_wr", "outside_run_wr",
        "short_pass_wr", "deep_pass_wr"), perks=((_P.QB, K.HOME_RUN), (_P.WR, K.BROKEN_RECORD))),
    Build("Specialists: a special card for each moment", "big_hand", (
        "inside_run_rb_red_zone", "short_pass_wr_later_downs", "deep_pass_qb_later_downs", "outside_run_wr_grows",
        "inside_run_ol_grows", "deep_pass_wr_comeback", "short_pass_rb", "outside_run_qb"),
        perks=((_P.WR, K.CLUTCH), (_P.RB, K.BULLDOZER))),
    Build("Card engine: draws, energy, and eight plays", "big_hand",
          (*START, "offensive_draw", "offensive_draw", "water_break"), perks=((_P.WR, K.SPARK_PLUG), (_P.RB, K.SPARK_PLUG))),
    Build("Perk chooser: four leads with four perks", "big_hand",
          perks=((_P.QB, K.SKY_HIGH), (_P.RB, K.BULLDOZER), (_P.WR, K.WILD_CARD), (_P.O_LINE, K.CLUTCH))),
    Build("Miser: two Moneybags on a starting deck", "big_saver", saved=12,
          perks=((_P.QB, K.MONEYBAGS), (_P.RB, K.MONEYBAGS))),
    Build("Saved up: long runs and passes", "big_saver", (
        "outside_run_wr", "outside_run_rb", "deep_pass_qb", "deep_pass_wr", "outside_run_qb", "deep_pass_rb",
        "short_pass_wr", "inside_run_ol"), perks=((_P.WR, K.HOME_RUN), (_P.RB, K.BULLDOZER)), saved=12),
    Build("Steady saver: inside runs and short passes", "big_saver", (
        "inside_run_rb", "inside_run_ol", "inside_run_wr", "short_pass_wr", "short_pass_rb", "short_pass_qb",
        "short_pass_ol", "inside_run_qb"), perks=((_P.RB, K.CLOCK_KILLER), (_P.WR, K.SPARK_PLUG)), saved=12),
    Build("Never punt: later-down cards and Clutch", "fourth_down+", (
        "inside_run_rb_later_downs", "short_pass_wr_later_downs", "short_pass_qb_later_downs", "deep_pass_qb",
        "outside_run_rb", "inside_run_ol", "short_pass_rb", "deep_pass_wr"),
        perks=((_P.WR, K.CLUTCH), (_P.QB, K.CLUTCH))),
    Build("Four-down ground game", "fourth_down+", (
        "inside_run_rb", "inside_run_rb", "inside_run_ol", "inside_run_ol", "outside_run_rb", "outside_run_wr",
        "short_pass_wr", "short_pass_qb"), perks=((_P.RB, K.BULLDOZER), (_P.O_LINE, K.BULLDOZER))),
    Build("Field position: kicks and a defense", "fourth_down+",
          perks=((_P.SAFETIES, K.LAST_STAND), (_P.LINEBACKERS, K.BALL_HAWK))),
    Build("Pass calls only: the coach has the runs", "run_wall", defense=(
        "stop_short_pass_lb", "stop_short_pass_cb", "stop_short_pass_s", "stop_short_pass_dl",
        "stop_deep_pass_s", "stop_deep_pass_cb", "stop_deep_pass_lb", "stop_deep_pass_dl"),
        perks=((_P.CORNERBACKS, K.NO_FLY), (_P.SAFETIES, K.NO_FLY))),
    Build("No run at all: run calls and Brick Walls", "run_wall", defense=(
        "stop_inside_run_dl", "stop_inside_run_lb", "stop_inside_run_dl", "stop_outside_run_lb",
        "stop_outside_run_cb", "stop_outside_run_dl", "stop_short_pass_cb", "stop_deep_pass_s"),
        perks=((_P.D_LINE, K.BRICK_WALL), (_P.LINEBACKERS, K.BRICK_WALL))),
    Build("Bounty: takeaways behind the wall", "run_wall",
          perks=((_P.LINEBACKERS, K.BALL_HAWK), (_P.SAFETIES, K.BALL_HAWK))),
    Build("Run calls only: the coach has the passes", "pass_wall", defense=(
        "stop_inside_run_dl", "stop_inside_run_lb", "stop_inside_run_s", "stop_inside_run_cb",
        "stop_outside_run_lb", "stop_outside_run_cb", "stop_outside_run_s", "stop_outside_run_dl"),
        perks=((_P.D_LINE, K.BRICK_WALL), (_P.LINEBACKERS, K.BRICK_WALL))),
    Build("Lockdown: pass calls and No Fly", "pass_wall", defense=(
        "stop_short_pass_lb", "stop_short_pass_cb", "stop_short_pass_s", "stop_deep_pass_dl",
        "stop_deep_pass_s", "stop_deep_pass_cb", "stop_inside_run_dl", "stop_outside_run_lb"),
        perks=((_P.CORNERBACKS, K.NO_FLY), (_P.SAFETIES, K.NO_FLY))),
    Build("Third-down defense: Closer and Last Stand", "pass_wall",
          perks=((_P.CORNERBACKS, K.CLOSER), (_P.SAFETIES, K.LAST_STAND))),
    Build("Shapeshifters: a new call every drive", "many_calls+",
          perks=((_P.SAFETIES, K.SHAPESHIFTER), (_P.D_LINE, K.SHAPESHIFTER))),
    Build("Back and forth: inside runs, then deep passes", "many_calls+", defense=(
        "stop_inside_run_dl", "stop_inside_run_lb", "stop_inside_run_s", "stop_inside_run_dl",
        "stop_deep_pass_s", "stop_deep_pass_cb", "stop_deep_pass_dl", "stop_deep_pass_s"),
        perks=((_P.D_LINE, K.BRICK_WALL), (_P.SAFETIES, K.NO_FLY))),
    Build("Changing hawks: Ball Hawks on every kind of call", "many_calls+", defense=(
        "stop_inside_run_lb", "stop_outside_run_lb", "stop_short_pass_lb", "stop_deep_pass_lb",
        "stop_inside_run_cb", "stop_outside_run_cb", "stop_short_pass_cb", "stop_deep_pass_cb"),
        perks=((_P.LINEBACKERS, K.BALL_HAWK), (_P.CORNERBACKS, K.BALL_HAWK))),
    Build("Empty hands: two Pickpockets", "hand_raid",
          perks=((_P.CORNERBACKS, K.PICKPOCKET), (_P.LINEBACKERS, K.PICKPOCKET))),
    Build("No good card: two Bruisers tire what is left", "hand_raid",
          perks=((_P.D_LINE, K.BRUISER), (_P.LINEBACKERS, K.BRUISER))),
    Build("Punish repeats: calls that punish the same play", "hand_raid", defense=(
        "stop_inside_run_dl_punishes_repeats", "stop_outside_run_lb_punishes_repeats",
        "stop_short_pass_cb_punishes_repeats", "stop_deep_pass_s_punishes_repeats", "stop_inside_run_lb",
        "stop_outside_run_cb", "stop_short_pass_lb", "stop_deep_pass_cb"),
        perks=((_P.D_LINE, K.STUBBORN), (_P.SAFETIES, K.CLOSER))),
    Build("Grinder: two Bruisers", "wear_down",
          perks=((_P.D_LINE, K.BRUISER), (_P.LINEBACKERS, K.BRUISER))),
    Build("Heavy legs: calls that tire", "wear_down", defense=(
        "stop_inside_run_dl_tires", "stop_outside_run_lb_tires", "stop_short_pass_cb_tires", "stop_deep_pass_s_tires",
        "stop_inside_run_lb", "stop_outside_run_cb", "stop_short_pass_lb", "stop_deep_pass_dl"),
        perks=((_P.D_LINE, K.STUBBORN), (_P.SAFETIES, K.CLOSER))),
    Build("Thin and tired: Pickpockets take the fresh leads", "wear_down",
          perks=((_P.CORNERBACKS, K.PICKPOCKET), (_P.LINEBACKERS, K.PICKPOCKET))),
    Build("Goal-line stand: two Last Stands", "last_line",
          perks=((_P.SAFETIES, K.LAST_STAND), (_P.CORNERBACKS, K.LAST_STAND))),
    Build("Bend, don't break: calls that stay up", "last_line", defense=(
        "stop_inside_run_dl_stays_up", "stop_outside_run_lb_stays_up", "stop_short_pass_cb_stays_up",
        "stop_deep_pass_s_stays_up", "stop_inside_run_lb", "stop_outside_run_cb", "stop_short_pass_lb",
        "stop_deep_pass_cb"), perks=((_P.D_LINE, K.BRICK_WALL), (_P.SAFETIES, K.CLOSER))),
    Build("Give up yards, take the ball", "last_line",
          perks=((_P.LINEBACKERS, K.BALL_HAWK), (_P.CORNERBACKS, K.BALL_HAWK))),
)


class CountingAI(FootballAI):
    """The Standard AI. It notes what each of its regular snaps left it to choose from."""

    hands: Counter

    def choose_action(self, state):
        if state.awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY:
            plays = self._hand_plays(state)
            self.hands["snaps"] += 1
            self.hands["cards"] += len(plays)
            self.hands["empty"] += not plays
            self.hands["one"] += len(set(plays)) == 1
            self.hands["same"] += len(plays) > 1 and len({OFFENSIVE_PLAY_FAMILIES[play] for play in plays}) == 1
            energy = team_energy(state, self.team_side)
            self.hands["tired"] += bool(plays) and all(energy[PLAY_KEYS[play].lead] <= MIN_BARS for play in plays)
        return super().choose_action(state)


class PurposefulAI(CountingAI):
    """It plays what its head coaches ask for whenever its hand allows. With 4th Down it goes
    for it on any 4th down it can expect to make. ``careful`` weighs every card in its hand, for
    Big Hand and Hand Raid, whose worth is the choice itself."""

    careful = False

    def _go_for_it_yards(self, state):
        if kicking_coach(state, self.team_side) is None:
            return super()._go_for_it_yards(state)
        return GO_ON_PURPOSE if state.offense_field_position >= GO_FROM else 1

    def _choose_offensive_play(self, state, plays):
        if self.careful:
            return max(plays, key=lambda play: self._hard_play_score(state, play))
        wanted = tuple(play for play in plays if offense_coach_yards(state, self.team_side, play) > 0.01)
        return super()._choose_offensive_play(state, wanted or plays)

    def _choose_defensive_scheme(self, state, schemes):
        wanted = tuple(call for call in schemes if secret_coach_yards(state, self.team_side, call) > 0.01)
        return super()._choose_defensive_scheme(state, wanted or schemes)


class RandomAI(CountingAI):
    """It never thinks of its head coaches."""

    def _perk_play_bonus(self, state, play):
        bonus = super()._perk_play_bonus(state, play)
        if state.awaited_action is FootballAwaitedAction.CONVERSION:
            return bonus
        return bonus - BARS_PER_YARD * offense_coach_yards(state, self.team_side, play)

    def _coach_likes(self, state):
        return self.call_likes(state)


CAREFUL = ("none+", "big_hand+")
CAREFUL_RIVAL = ("none~", "hand_raid+")  # the other team is the careful one: "none~" is its plain row


def _name(coach: str) -> str:
    return coach.rstrip(PURPOSE + RANDOM)


def team(name: str, coach: str = NONE, perks=()) -> FootballRoster:
    power, big_play, stamina = DRAFT_BASE_STATS
    held = dict(perks)
    # The other side's seat holds a coach that ``_use`` has made worth nothing.
    assignment = None if _name(coach) == NONE else (
        FootballCoachAssignment(_name(coach), "takeaways")
        if coach_for_id(_name(coach)).side is FootballCoachSide.OFFENSE
        else FootballCoachAssignment("many_plays", _name(coach))
    )
    return FootballRoster(
        team_name=name,
        players={
            slot: FootballPlayer(
                name=f"{name} {slot.value}", position=slot, power=float(power),
                big_play=big_play / 100, stamina=stamina / 100,
                perks=(held[slot],) if slot in held else (),
            )
            for slot in FootballPosition
        },
        coach=FootballCoach(name),
        special_teams=FootballSpecialTeams(name),
        coach_assignment=assignment,
    )


_CATALOG = dict(football_coaches.COACHES_BY_ID)


def _use(coach: str, value: float | None, extra: tuple[tuple[str, float], ...] = ()) -> None:
    """In this process, make every coach but the tested one worth nothing."""
    name = _name(coach)
    football_coaches.COACHES_BY_ID = MappingProxyType({
        coach_id: replace(profile, value=profile.value if value is None else value,
                          extra={**profile.extra, **dict(extra)}) if coach_id == name
        else replace(profile, value=1e-9)
        for coach_id, profile in _CATALOG.items()
    })


def _deck(letter: str, side: str, cards: tuple[str, ...]) -> tuple[FootballCardCopy, ...]:
    return tuple(FootballCardCopy(f"{letter}:{side}:{card}:{index}", card) for index, card in enumerate(cards, 1))


def _spent(roster: FootballRoster, ap: int) -> FootballRoster:
    """``roster`` after ``ap`` went on +1 power for the whole run (3 AP each), one position
    after another."""
    players = dict(roster.players)
    for index in range(ap // 3):
        slot = tuple(FootballPosition)[index % len(FootballPosition)]
        players[slot] = replace(players[slot], power=players[slot].power + 1)
    return replace(roster, players=players)


def play_match(coach: str, seed: int, number: int, build: Build | None = None, saved: int = 0, spent: int = 0,
               hands: tuple[Counter, Counter] | None = None):
    """One match: (final state, the tested team's side). The seed does not depend on the
    coach, so every row plays the same matches."""
    match_seed = stable_seed(seed, "head_coach", number) & 0xFFFFFFFF
    side = FootballTeamSide.TEAM_A if number % 2 == 0 else FootballTeamSide.TEAM_B
    rosters = [team("Tested", coach, build.perks if build else ()), _spent(team("Other"), spent)]
    decks = [(build.offense, build.defense) if build else (START, START_CALLS), (START, START_CALLS)]
    if side is FootballTeamSide.TEAM_B:
        rosters.reverse()
        decks.reverse()
    state = _new_match(*rosters, match_seed, **{
        f"{letter}_decks": (_deck(letter, "offense", offense), _deck(letter, "defense", defense))
        for letter, (offense, defense) in zip("ab", decks)
    }, **{"a_saved_ap" if side is FootballTeamSide.TEAM_A else "b_saved_ap": build.saved if build else saved})
    kind = (PurposefulAI if coach.endswith(PURPOSE) or (build is not None and build.coach.endswith(PURPOSE))
            else RandomAI if coach.endswith(RANDOM) else CountingAI)
    hands = hands or (Counter(), Counter())
    ais = []
    for offset, owner in enumerate(FootballTeamSide, start=1):
        ai = (kind if owner is side else CountingAI)(owner, FootballAIDifficulty.STANDARD, match_seed + offset)
        ai.hands = hands[owner is not side]
        if coach in (CAREFUL if owner is side else CAREFUL_RIVAL):
            ai.__class__, ai.careful = PurposefulAI, True
        ais.append(ai)
    return _play_out(state, ais), side


def times_worked(coach: str, state, side: FootballTeamSide) -> int:
    """How often the coach's rule changed a result: yards on a gain, or any takeaway; the
    rival's snaps for Hand Raid and Wear Down, and the team's own for Big Hand."""
    history = perk_history(state)
    kind = _name(coach)
    if kind == NONE:
        return 0
    if kind in ("big_hand", "hand_raid", "wear_down"):
        owner = side if kind == "big_hand" else opponent(side)
        return sum(snap.team is owner for snap in history.snaps)
    if kind == FootballCoachKind.TAKEAWAYS.value:
        return sum(snap.turnover for snap in history.snaps if snap.team is opponent(side))
    runs = (FootballCardFamily.INSIDE_RUN, FootballCardFamily.OUTSIDE_RUN)
    saved = state.team_a_saved_ap if side is FootballTeamSide.TEAM_A else state.team_b_saved_ap
    saves = saved >= _CATALOG["big_saver"].extra["step"]
    count, seen, previous, repeated, before = 0, set(), None, {}, None
    for drive, (owner, family) in enumerate(history.calls):
        if owner is side:
            repeated[drive] = None if previous is None else family is previous
            previous = family
    for snap in history.snaps:
        if snap.reversed:
            continue
        gain = snap.yards > 0 and not snap.turnover
        if kind == FootballCoachKind.SAME_CALL.value:
            count += gain and snap.team is opponent(side) and repeated.get(snap.drive) is True
        elif snap.team is not side:
            count += gain and {
                "run_wall": snap.family in runs, "pass_wall": snap.family not in runs,
                "many_calls": repeated.get(snap.drive) is False,
                "last_line": 100 - snap.field_position <= _CATALOG["last_line"].extra["zone"],
            }.get(kind, False)
        else:
            new = (snap.drive, snap.family) not in seen
            seen.add((snap.drive, snap.family))
            last = before if before is not None and before.drive == snap.drive else None
            before = snap
            count += gain and {
                "many_plays": new, "run_heavy": snap.family in runs, "pass_heavy": snap.family not in runs,
                "same_play": last is not None and last.family is snap.family,
                "star_player": last is not None and last.lead is snap.lead,
                "fourth_down": snap.down == 4, "big_saver": saves,
            }.get(kind, False)
    return count


_HANDS = ("snaps", "cards", "empty", "one", "same", "tired")


def _chunk(job) -> tuple[int, ...]:
    (coach, build), value, extra, saved, spent, seed, start, stop = job
    _use(coach, value, extra)
    wins = worked = 0
    hands = Counter(), Counter()
    for number in range(start, stop):
        state, side = play_match(coach, seed, number, build, saved, spent, hands)
        wins += state.final_result.winner is side
        worked += times_worked(coach, state, side)
    return (stop - start, wins, worked, *(count[name] for count in hands for name in _HANDS))


def measure(rows, games: int, seed: int, workers: int, value: float | None = None, extra=(),
            saved: int = 0, spent: int = 0) -> list[tuple[int, ...]]:
    """(games, wins, times worked, then ``_HANDS`` for each team) for each (coach, build) row."""
    jobs = [(row, value, tuple(extra), saved, spent, seed, start, min(games, start + 40))
            for row in rows for start in range(0, games, 40)]
    if workers > 1:
        with get_context("spawn").Pool(workers) as pool:
            chunks = pool.map(_chunk, jobs, chunksize=2)
    else:
        chunks = [_chunk(job) for job in jobs]
    totals: dict = {row: Counter() for row in rows}
    for (row, *_), chunk in zip(jobs, chunks):
        totals[row].update(dict(enumerate(chunk)))
    return [tuple(totals[row][index] for index in range(3 + 2 * len(_HANDS))) for row in rows]


def _hands_cells(counts: tuple[int, ...]) -> str:
    """Average cards, then the share of snaps with no card, one card to pick, only one kind of
    play in two or more cards, and every lead out of energy."""
    snaps, cards, *bad = counts
    return " | ".join((f"{cards / snaps:.2f}", *(f"{count / snaps:.1%}" for count in bad)))


def _share(games: int, wins: int) -> tuple[float, float]:
    share = wins / games
    return share, 1.96 * sqrt(share * (1 - share) / games)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=8000)
    parser.add_argument("--seed", type=int, default=26)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--coaches", nargs="*", default=[NONE, *_CATALOG, *(coach + how for coach in CHOICES for how in (PURPOSE, RANDOM))])
    parser.add_argument("--value", type=float, default=None, help="try this value instead of the coach's own")
    parser.add_argument("--extra", nargs="*", default=[], help="try other extra numbers, as cap=2")
    parser.add_argument("--saved", type=int, default=0, help="the tested team's unspent AP")
    parser.add_argument("--spent", type=int, default=0, help="AP the other team spent on power instead")
    parser.add_argument("--hands", action="store_true")
    parser.add_argument("--builds", action="store_true")
    args = parser.parse_args()
    extra = [(name, float(number)) for name, _, number in (item.partition("=") for item in args.extra)]
    started = time.perf_counter()
    if args.builds:
        builds = [build for build in BUILDS if build.coach in args.coaches]
        rows = [(coach, build) for build in builds for coach in (NONE, build.coach)]
        results = measure(rows, args.games, args.seed, args.workers, args.value, extra, args.saved, args.spent)
        print("| Coach | Build | Without the coach | With the coach | Adds | Worked per game |")
        print("|---|---|---|---|---|---|")
        for build, plain, coached in zip(builds, results[::2], results[1::2]):
            before, _ = _share(*plain[:2])
            after, margin = _share(*coached[:2])
            print(f"| {coach_for_id(_name(build.coach)).name} | {build.name} | {before:.1%} | {after:.1%} "
                  f"(±{margin:.1%}) | {100 * (after - before):+.1f} | {coached[2] / coached[0]:.1f} |")
    else:
        rows = [(coach, None) for coach in args.coaches]
        more = (" Cards | None | One | One kind | All tired |" * 2) if args.hands else ""
        print("| Coach | Value | Win rate | 95% margin | Worked per game |" + more)
        print("|---|---|---|---|---|" + "---|" * (10 if args.hands else 0))
        for (coach, _), (games, wins, worked, *hands) in zip(rows, measure(
                rows, args.games, args.seed, args.workers, args.value, extra, args.saved, args.spent)):
            share, margin = _share(games, wins)
            profile = _CATALOG.get(_name(coach))
            how = {PURPOSE: " (on purpose)", RANDOM: " (at random)"}.get(coach[-1], "")
            name = (profile.name if profile else "No coach") + how
            value = "" if profile is None else f"{args.value if args.value is not None else profile.value:g}"
            print(f"| {name} | {value} | {share:.1%} | ±{margin:.1%} | {worked / games:.1f} |" + (
                f" {_hands_cells(tuple(hands[:len(_HANDS)]))} | {_hands_cells(tuple(hands[len(_HANDS):]))} |"
                if args.hands else ""), flush=True)
    print(f"\n{args.games} games a row, seed {args.seed}, {time.perf_counter() - started:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
