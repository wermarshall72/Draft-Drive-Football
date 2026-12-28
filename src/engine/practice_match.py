"""One practice match: the state, the dice, and every decision (docs/rules/practice-match.md).

The user is always side "you". The rival's scheme lives only in ``_schemes`` here: it is in no
event, view, or ``repr``, and never leaves except inside a card's finished numbers. Its defenders'
power is kept the same way.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from random import Random

from src.engine import practice_ai as ai
from src.engine.football_clock import run_clock
from src.engine.football_enums import FootballCardFamily
from src.engine.football_rules import (
    FIELD_GOAL_CLOCK_SECONDS,
    FIELD_GOAL_POINTS,
    INCOMPLETE_PASS_CLOCK_SECONDS,
    KICKOFF_CLOCK_SECONDS,
    KICKOFF_RETURN_MEAN_YARDS,
    KICKOFF_RETURN_STANDARD_DEVIATION,
    KICKOFF_TOUCHBACK_CHANCE,
    PUNT_CLOCK_SECONDS,
    PUNT_GROSS_MEAN_YARDS,
    PUNT_GROSS_STANDARD_DEVIATION,
    PUNT_RETURN_CHANCE,
    PUNT_RETURN_MEAN_YARDS,
    PUNT_RETURN_STANDARD_DEVIATION,
)
from src.engine.practice_rules import (
    AVERAGE_POWER,
    DEFENDERS,
    FULL_BARS,
    HALF_SECONDS,
    HAND_SIZE,
    LEADS,
    TOUCHDOWN_POINTS,
    WEAR_DOWN_YARDS,
    CardReading,
    PracticeCard,
    PracticeEffect,
    SchemeReading,
    Situation,
    read_card,
    read_scheme,
)
from src.engine.practice_teams import PracticeRival, PracticeTeam

TOUCHBACK_SPOT = 25
OVERTIME = 3  # the period after a tie: the next score wins, and ``run_clock`` never runs it


class Side(str, Enum):
    YOU = "you"
    RIVAL = "rival"

    @property
    def other(self) -> Side:
        return Side.RIVAL if self is Side.YOU else Side.YOU


class Phase(str, Enum):
    KICK = "kick"  # a kickoff, or the rival's punt, is next: ``kick()``
    OFFENSE = "offense"  # ``play``, ``punt``, or ``field_goal``
    SCHEME = "scheme"  # ``choose_scheme``: then the rival's whole drive is played
    OVER = "over"


class Result(str, Enum):
    GAIN = "gain"
    BIG_PLAY = "big_play"
    TURNOVER = "turnover"
    MISS = "miss"
    LOSS = "loss"


class DriveEnd(str, Enum):
    TOUCHDOWN = "touchdown"
    FIELD_GOAL = "field_goal"
    MISSED_FIELD_GOAL = "missed_field_goal"
    PUNT = "punt"
    INTERCEPTION = "interception"
    FUMBLE = "fumble"
    DOWNS = "downs"
    HALF = "half"
    GAME = "game"


class Matchup(str, Enum):
    """How the user's scheme met a rival play. Only ever told about the user's own scheme."""

    STOPPED = "stopped"
    BEATEN = "beaten"
    EVEN = "even"


@dataclass(frozen=True)
class Scene:
    """What the top bar and field show at one moment."""

    ball: Side
    spot: int  # yards from the ball's own goal line
    down: int
    to_go: int
    clock: int
    half: int  # 1, 2, or OVERTIME
    score: tuple[int, int]  # the user's, the rival's


@dataclass(frozen=True)
class Event:
    """A play or kick: the scene it started from, what happened, and the scene after."""

    kind: str  # "play", "kickoff", "punt", "field_goal"
    side: Side
    before: Scene
    after: Scene
    family: FootballCardFamily | None = None
    result: Result | None = None
    yards: int = 0  # gained (a punt's or kickoff's end shows in ``after``)
    good: bool = False  # a field goal
    distance: int = 0  # ... and how long it was
    matchup: Matchup | None = None  # rival plays only, against the user's own scheme
    end: DriveEnd | None = None  # when it ends the drive


@dataclass(repr=False)  # a printed match never shows the rival's scheme
class _Team:
    side: Side
    team: PracticeTeam
    deck_rng: Random
    draw: list[PracticeCard] = field(default_factory=list)
    hand: list[PracticeCard] = field(default_factory=list)
    discard: list[PracticeCard] = field(default_factory=list)
    half_bars: dict[FootballCardFamily, int] = field(default_factory=dict)
    uses: dict[int, int] = field(default_factory=dict)
    last_play: FootballCardFamily | None = None
    last_scheme: FootballCardFamily | None = None
    wear_down: int = 0  # yards added to the next scheme

    def new_drive(self) -> None:
        """A fresh hand and rested players: they sat out the other team's drive."""
        self.draw = list(self.team.cards)
        self.deck_rng.shuffle(self.draw)
        self.hand, self.discard = [self.draw.pop() for _ in range(HAND_SIZE)], []
        self.half_bars = {family: 2 * FULL_BARS for family in LEADS}
        self.last_play = None

    def use(self, card: PracticeCard) -> None:
        """Swap the played card, and tire and rest the players."""
        index = self.hand.index(card)
        self.discard.append(card)
        if not self.draw:
            self.draw, self.discard = self.discard, []
            self.deck_rng.shuffle(self.draw)
        self.hand[index] = self.draw.pop()
        for family, bars in self.half_bars.items():
            if family is not card.family:
                self.half_bars[family] = min(2 * FULL_BARS, bars + 1)
            elif card.effect is not PracticeEffect.FRESH_LEGS:
                self.half_bars[family] = max(0, bars - 2)
        self.uses[card.copy_id] = self.uses.get(card.copy_id, 0) + 1
        self.last_play = card.family
        if card.effect is PracticeEffect.WEAR_DOWN:
            self.wear_down += WEAR_DOWN_YARDS

    def schemes(self) -> tuple[SchemeReading, ...]:
        return tuple(read_scheme(family, used_last_drive=family is self.last_scheme, wear_down=self.wear_down)
                     for family in LEADS)


class PracticeMatch:
    """Play it with ``kick``, ``play`` / ``punt`` / ``field_goal``, and ``choose_scheme``,
    whichever ``phase`` asks for. Each returns the events it caused."""

    def __init__(self, team: PracticeTeam, rival: PracticeRival, seed: int) -> None:
        def stream(name: str) -> Random:  # text seeds are hashed the same on every machine
            return Random(f"practice-{name}-{seed}")

        self.rival = rival
        self._dice, self._kicks = stream("plays"), stream("kicks")
        self._ai_plays, self._ai_schemes = stream("rival-plays"), stream("rival-schemes")
        self._teams = {
            Side.YOU: _Team(Side.YOU, team, stream("deck")),
            Side.RIVAL: _Team(Side.RIVAL, rival.team, stream("rival-deck")),
        }
        self._schemes: dict[Side, SchemeReading] = {}  # the defense's, for this drive
        self._rival_past: list[FootballCardFamily] = []
        self._rival_plays: list[FootballCardFamily] = []
        self._rival_seen: dict[FootballCardFamily, int] = {}  # this drive's surprises, from its own gains
        self._score = {Side.YOU: 0, Side.RIVAL: 0}
        self.period, self.game_clock_seconds = 1, HALF_SECONDS  # the names ``run_clock`` reads
        self.ball, self.spot, self.down, self.to_go = Side.YOU, TOUCHBACK_SPOT, 1, 10
        self._opening_kicker = stream("toss").choice((Side.YOU, Side.RIVAL))
        self.kicker, self.kick_kind = self._opening_kicker, "kickoff"
        self.phase = Phase.KICK
        self.events: list[Event] = []

    # -- what a screen may show ---------------------------------------------------------------

    @property
    def score(self) -> tuple[int, int]:
        return self._score[Side.YOU], self._score[Side.RIVAL]

    def scene(self) -> Scene:
        return Scene(self.ball, self.spot, self.down, self.to_go, self.game_clock_seconds, self.period, self.score)

    def hand(self) -> tuple[CardReading, ...]:
        """The user's four cards, exactly as they would play now."""
        return self._read_hand(Side.YOU, blind=False) if self.phase is Phase.OFFENSE else ()

    def schemes(self) -> tuple[SchemeReading, ...]:
        """The user's four schemes for the next defensive drive."""
        return self._teams[Side.YOU].schemes()

    @property
    def wear_down(self) -> int:
        return self._teams[Side.YOU].wear_down

    @property
    def your_scheme(self) -> SchemeReading | None:
        """The user's own scheme, on their defensive drives."""
        return self._schemes.get(Side.YOU)

    def field_goal_odds(self) -> tuple[int, int]:
        """(yards, whole percent) from here; the kick rolls that same percent."""
        return 100 - self.spot + 10, round(100 * ai.field_goal_chance(self.spot))

    def can_punt(self) -> bool:
        return self.phase is Phase.OFFENSE and self.down == 4

    def can_field_goal(self) -> bool:
        """On 4th down, and on any down late in a half, once there is a real chance."""
        late = self.game_clock_seconds <= 120
        return self.phase is Phase.OFFENSE and (self.down == 4 or late) and self.field_goal_odds()[1] >= 10

    # -- decisions --------------------------------------------------------------------------------

    def kick(self) -> list[Event]:
        """The kickoff or the rival's punt that is next (KICKOFF or RETURN)."""
        self._need(Phase.KICK)
        return [self._punt(Side.RIVAL) if self.kick_kind == "punt" else self._kickoff()]

    def play(self, copy_id: int) -> list[Event]:
        self._need(Phase.OFFENSE)
        reading = next((card for card in self.hand() if card.card.copy_id == copy_id), None)
        if reading is None:
            raise ValueError("That card is not in your hand.")
        return [self._snap(Side.YOU, reading)]

    def punt(self) -> list[Event]:
        if not self.can_punt():
            raise ValueError("You can punt only on 4th down.")
        return [self._punt(Side.YOU)]

    def field_goal(self) -> list[Event]:
        if not self.can_field_goal():
            raise ValueError("You can't kick a field goal now.")
        return [self._field_goal(Side.YOU)]

    def choose_scheme(self, family: FootballCardFamily) -> list[Event]:
        """The user's scheme for this drive, and the rival's whole drive against it."""
        self._need(Phase.SCHEME)
        self._set_scheme(Side.YOU, next(s for s in self.schemes() if s.family is family))
        events: list[Event] = []
        while not events or events[-1].end is None:
            events.append(self._rival_turn())
            if self.phase is Phase.KICK and self.kick_kind == "punt":
                break  # the punt itself waits for RETURN
        return events

    def _need(self, phase: Phase) -> None:
        if self.phase is not phase:
            raise ValueError(f"The match is waiting for: {self.phase.value}.")

    # -- the rival -----------------------------------------------------------------------------------

    def _rival_turn(self) -> Event:
        lead = self._score[Side.RIVAL] - self._score[Side.YOU]
        if ai.last_chance_kick(self.spot, self.game_clock_seconds, self.period, lead):
            return self._field_goal(Side.RIVAL)
        if self.down == 4:
            choice = ai.fourth_down(self.spot, self.to_go, self.game_clock_seconds, self.period, lead)
            if choice == "field_goal":
                return self._field_goal(Side.RIVAL)
            if choice == "punt":
                scene = self.scene()
                self.phase, self.kick_kind, self.kicker = Phase.KICK, "punt", Side.RIVAL
                return self._record(Event("punt_next", Side.RIVAL, scene, scene, end=DriveEnd.PUNT))
        blind = self._read_hand(Side.RIVAL, blind=True)
        guess = ai.choose_card(self.rival, blind, self.to_go, self._rival_seen,
                                tuple(self._rival_plays), self._ai_plays)
        reading = next(card for card in self._read_hand(Side.RIVAL, blind=False) if card.card == guess.card)
        event = self._snap(Side.RIVAL, reading)
        self._rival_plays.append(guess.card.family)
        if event.result is Result.GAIN:  # what anyone watching saw: it went better or worse than usual
            self._rival_seen[guess.card.family] = round(event.yards - guess.average)
        return event

    # -- plays --------------------------------------------------------------------------------------

    def _read_hand(self, side: Side, *, blind: bool) -> tuple[CardReading, ...]:
        team = self._teams[side]
        scheme, other = None if blind else self._schemes[side.other], self._teams[side.other].team
        return tuple(
            read_card(card, Situation(self.spot, self.game_clock_seconds, team.last_play,
                                      team.uses.get(card.copy_id, 0), team.team.count(card.family)),
                      power=team.team.power[LEADS[card.family]],
                      against=AVERAGE_POWER if blind else other.power[DEFENDERS[card.family]],
                      half_bars=team.half_bars[card.family], scheme=scheme)
            for card in team.hand)

    def roll(self, card: CardReading, dice: Random) -> tuple[Result, int]:
        """One snap of exactly what the card shows: (result, yards)."""
        roll = 100 * dice.random()
        for result, chance in ((Result.TURNOVER, card.turnover), (Result.MISS, card.miss),
                               (Result.LOSS, card.loss), (Result.BIG_PLAY, card.big_play)):
            if roll < chance:
                break
            roll -= chance
        else:
            result = Result.GAIN
        if result is Result.LOSS:
            return result, -dice.randint(*card.play.loss_yards)
        if result in (Result.TURNOVER, Result.MISS):
            return result, 0
        yards = dice.randint(card.low, card.high)
        return result, yards + (dice.randint(*card.play.big_yards) if result is Result.BIG_PLAY else 0)

    def _snap(self, side: Side, card: CardReading) -> Event:
        before, family = self.scene(), card.card.family
        result, yards = self.roll(card, self._dice)
        yards = max(1 - self.spot, min(100 - self.spot, yards))  # never past a goal line; no safeties
        self._teams[side].use(card.card)
        self.game_clock_seconds = run_clock(
            self, INCOMPLETE_PASS_CLOCK_SECONDS if result is Result.MISS else card.seconds)
        self.spot += yards
        self.to_go -= yards
        end = None
        if result is Result.TURNOVER:
            end = DriveEnd.FUMBLE if family.is_run else DriveEnd.INTERCEPTION
        elif self.spot >= 100:
            end = DriveEnd.TOUCHDOWN
            self._score[side] += TOUCHDOWN_POINTS
        elif self.to_go <= 0:
            self.down, self.to_go = 1, min(10, 100 - self.spot)
        elif self.down == 4:
            end = DriveEnd.DOWNS
        else:
            self.down += 1
        matchup = None
        if side is Side.RIVAL:
            scheme = self._schemes[Side.YOU]
            matchup = (Matchup.STOPPED if family is scheme.family else
                       Matchup.BEATEN if family is scheme.beaten_by else Matchup.EVEN)
        return self._finish("play", side, before, end, family=family, result=result, yards=yards, matchup=matchup)

    # -- kicks -------------------------------------------------------------------------------------

    def _kickoff(self) -> Event:
        kicker, rng = self.kicker, self._kicks
        before = self.scene()
        self.game_clock_seconds = run_clock(self, KICKOFF_CLOCK_SECONDS)
        spot = TOUCHBACK_SPOT
        if rng.random() >= KICKOFF_TOUCHBACK_CHANCE:
            spot = max(5, min(60, round(rng.gauss(KICKOFF_RETURN_MEAN_YARDS, KICKOFF_RETURN_STANDARD_DEVIATION))))
        self._new_drive(kicker.other, spot)
        return self._finish("kickoff", kicker, before, None)

    def _punt(self, side: Side) -> Event:
        before, rng = self.scene(), self._kicks
        self.game_clock_seconds = run_clock(self, PUNT_CLOCK_SECONDS)
        gross = round(max(15, min(70, rng.gauss(PUNT_GROSS_MEAN_YARDS, PUNT_GROSS_STANDARD_DEVIATION))))
        back = 0
        if rng.random() < PUNT_RETURN_CHANCE:
            back = round(max(0, min(40, rng.gauss(PUNT_RETURN_MEAN_YARDS, PUNT_RETURN_STANDARD_DEVIATION))))
        landed = self.spot + gross
        self._new_drive(side.other, TOUCHBACK_SPOT if landed >= 100 else 100 - landed + back)
        return self._finish("punt", side, before, DriveEnd.PUNT if side is Side.YOU else None)

    def _field_goal(self, side: Side) -> Event:
        before = self.scene()
        distance, percent = self.field_goal_odds()
        good = 100 * self._kicks.random() < percent
        self.game_clock_seconds = run_clock(self, FIELD_GOAL_CLOCK_SECONDS)
        if good:
            self._score[side] += FIELD_GOAL_POINTS
        return self._finish("field_goal", side, before, DriveEnd.FIELD_GOAL if good else DriveEnd.MISSED_FIELD_GOAL,
                            good=good, distance=distance)

    # -- drives and halves ------------------------------------------------------------------------------

    def _new_drive(self, side: Side, spot: int) -> None:
        self._schemes, self._rival_seen = {}, {}
        self.ball, self.spot, self.down, self.to_go = side, spot, 1, min(10, 100 - spot)
        self._teams[side].new_drive()
        if side is Side.RIVAL:
            self.phase = Phase.SCHEME
            return
        rival = self._teams[Side.RIVAL]
        scheme = ai.choose_scheme(self.rival, rival.schemes(), tuple(self._rival_past), self._ai_schemes)
        self._rival_past.append(scheme.family)
        self._set_scheme(Side.RIVAL, scheme)
        self.phase = Phase.OFFENSE

    def _set_scheme(self, side: Side, scheme: SchemeReading) -> None:
        self._schemes[side] = scheme
        self._teams[side].last_scheme, self._teams[side].wear_down = scheme.family, 0

    def _finish(self, kind: str, side: Side, before: Scene, end: DriveEnd | None, **details) -> Event:
        """Move on from a play or kick: a new half, the final whistle, or the next drive."""
        you, rival = self.score
        if you != rival and (self.period == OVERTIME or (self.period == 2 and self.game_clock_seconds == 0)):
            self.phase, end = Phase.OVER, end or DriveEnd.GAME
        elif self.game_clock_seconds == 0:
            end = end or DriveEnd.HALF
            self.period, self.game_clock_seconds = self.period + 1, HALF_SECONDS
            self._next_kickoff(self._opening_kicker.other if self.period == 2 else self._opening_kicker)
        elif end in (DriveEnd.TOUCHDOWN, DriveEnd.FIELD_GOAL):
            self._next_kickoff(side)
        elif end is not None and end is not DriveEnd.PUNT:
            self._new_drive(side.other, 100 - self.spot)
        return self._record(Event(kind, side, before, self.scene(), end=end, **details))

    def _next_kickoff(self, kicker: Side) -> None:
        self.phase, self.kick_kind, self.kicker = Phase.KICK, "kickoff", kicker

    def _record(self, event: Event) -> Event:
        self.events.append(event)
        return event
