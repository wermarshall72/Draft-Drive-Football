"""The practice match's numbers and math (docs/rules/practice-match.md): what a card gains and
risks now, what a scheme does to a play, special cards, and stamina. No state and no dice here.

A card's ``CardReading`` is both what the screen shows and what the snap rolls, so the two can't
differ. The current game's rules (``football_rules.py`` and the simulator) are separate.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from types import MappingProxyType

from src.engine.football_enums import FootballCardFamily, FootballPosition
from src.engine.football_shop_models import FootballShopRarity

F, P, R = FootballCardFamily, FootballPosition, FootballShopRarity

HALF_SECONDS = 480
RUN_SECONDS = 30
PASS_SECONDS = 25
FULL_BARS = 4  # a player's and a scheme's stamina
RED_ZONE_START = 80  # yards from your own goal line: inside their 20
TOUCHDOWN_POINTS = 7  # the kick after always counts
HAND_SIZE = 4

SCHEME_STOP = 5  # yards a scheme takes off its own play ...
SCHEME_GIVE = 4  # ... and gives to that play's opposite
TIRED_SCHEME_BARS = 2  # a scheme used last drive: bars it lacks, and yards it stops less

AVERAGE_POWER = 50
YARD_POWER = 10  # this much more power than the player across from you is 1 yard
BAR_POWER = 10  # each stamina bar a player has lost
# Each yard the box is pushed up or down also moves the chances, up to this many yards' worth.
MOST_CHANCE_PUSH = 10
YARDS_PER_CHANCE = 2  # yards that move a chance by 1%
MISS_SPEED = 2  # an incompletion moves this many times as fast as the other chances
LEAST_CHANCE = 1

LEADS = MappingProxyType({
    F.INSIDE_RUN: P.O_LINE, F.OUTSIDE_RUN: P.RB, F.SHORT_PASS: P.QB, F.DEEP_PASS: P.WR,
})
# A play's player always faces the same defender, whatever the scheme.
DEFENDERS = MappingProxyType({
    F.INSIDE_RUN: P.D_LINE, F.OUTSIDE_RUN: P.LINEBACKERS,
    F.SHORT_PASS: P.SAFETIES, F.DEEP_PASS: P.CORNERBACKS,
})
# Each play's opposite beats the scheme that stops it.
OPPOSITES = MappingProxyType({
    F.INSIDE_RUN: F.DEEP_PASS, F.DEEP_PASS: F.INSIDE_RUN,
    F.OUTSIDE_RUN: F.SHORT_PASS, F.SHORT_PASS: F.OUTSIDE_RUN,
})


@dataclass(frozen=True)
class PlayNumbers:
    """One play. ``low`` to ``high`` is its range and never changes; an even matchup lands within
    ``spread`` of ``middle``. Chances are whole percents of every snap in an even matchup."""

    low: int
    high: int
    middle: int
    spread: int
    big_play: int
    big_yards: tuple[int, int]  # a big play gains this much on top of where it landed
    turnover: int
    miss: int  # an incomplete pass
    loss: int  # a sack, or a run's small loss
    loss_yards: tuple[int, int]


PLAYS = MappingProxyType({
    F.INSIDE_RUN: PlayNumbers(1, 9, 5, 1, 5, (10, 30), 2, 0, 3, (1, 2)),
    F.OUTSIDE_RUN: PlayNumbers(-1, 12, 6, 2, 9, (10, 40), 3, 0, 6, (2, 4)),
    F.SHORT_PASS: PlayNumbers(2, 14, 8, 2, 7, (10, 30), 3, 25, 3, (3, 6)),
    F.DEEP_PASS: PlayNumbers(4, 22, 13, 4, 10, (15, 45), 4, 45, 6, (4, 8)),
})


class PracticeEffect(str, Enum):
    GROWS = "grows"
    COPIES = "copies"
    REPEAT = "repeat"
    SWITCH = "switch"
    RED_ZONE = "red_zone"
    LAST_TWO = "last_two"
    WEAR_DOWN = "wear_down"
    FRESH_LEGS = "fresh_legs"


@dataclass(frozen=True)
class EffectText:
    """What a special card says: its name and one short line, both on the card."""

    name: str
    line: str
    rarity: FootballShopRarity


GROWS_YARDS = 1
COPIES_PER_YARD = 2
REPEAT_YARDS = 2
SWITCH_YARDS = 2
RED_ZONE_YARDS = 3
WEAR_DOWN_YARDS = 2

E = PracticeEffect
EFFECTS = MappingProxyType({
    E.GROWS: EffectText("GROWS", f"+{GROWS_YARDS} yard each use", R.RARE),
    E.COPIES: EffectText("COPIES", f"+1 yard per {COPIES_PER_YARD} in deck", R.VERY_RARE),
    E.REPEAT: EffectText("REPEAT", f"+{REPEAT_YARDS} if just played", R.UNCOMMON),
    E.SWITCH: EffectText("SWITCH", f"+{SWITCH_YARDS} after a run", R.UNCOMMON),
    E.RED_ZONE: EffectText("RED ZONE", f"+{RED_ZONE_YARDS} inside the 20", R.RARE),
    E.LAST_TWO: EffectText("LAST 2:00", "Half the clock", R.UNCOMMON),
    E.WEAR_DOWN: EffectText("WEAR DOWN", f"Next scheme stops +{WEAR_DOWN_YARDS}", R.UNCOMMON),
    E.FRESH_LEGS: EffectText("FRESH LEGS", "Costs no stamina", R.RARE),
})


@dataclass(frozen=True)
class PracticeCard:
    """One card in a deck. ``copy_id`` tells two alike cards apart."""

    copy_id: int
    family: FootballCardFamily
    effect: PracticeEffect | None = None


def effect_line(card: PracticeCard) -> str:
    """The card's one line. SWITCH names the type it follows, since that depends on the card."""
    if card.effect is None:
        return ""
    if card.effect is E.SWITCH:
        return f"+{SWITCH_YARDS} after a {'pass' if card.family.is_run else 'run'}"
    return EFFECTS[card.effect].line


# -- schemes ------------------------------------------------------------------------------


@dataclass(frozen=True)
class SchemeReading:
    """One of a team's four schemes as it would play this drive."""

    family: FootballCardFamily
    stops: int
    bars: int

    @property
    def beaten_by(self) -> FootballCardFamily:
        return OPPOSITES[self.family]


def read_scheme(family: FootballCardFamily, *, used_last_drive: bool, wear_down: int) -> SchemeReading:
    tired = TIRED_SCHEME_BARS if used_last_drive else 0
    return SchemeReading(family, max(0, SCHEME_STOP - tired + wear_down), FULL_BARS - tired)


class Rating(str, Enum):
    """A matrix square, from the side that is looking at it."""

    GOOD = "GOOD"
    OK = "OK"
    BAD = "BAD"


def play_rating(play: FootballCardFamily, scheme: FootballCardFamily) -> Rating:
    """How ``play`` does against ``scheme``."""
    return Rating.BAD if play is scheme else Rating.GOOD if play is OPPOSITES[scheme] else Rating.OK


def scheme_rating(scheme: FootballCardFamily, play: FootballCardFamily) -> Rating:
    """How ``scheme`` does against ``play``: the other side of ``play_rating``."""
    return {Rating.GOOD: Rating.BAD, Rating.BAD: Rating.GOOD}.get(play_rating(play, scheme), Rating.OK)


def scheme_yards(scheme: SchemeReading, play: FootballCardFamily) -> int:
    """What the scheme changes about a play's yards: less for its own, more for the opposite."""
    if play is scheme.family:
        return -scheme.stops
    return SCHEME_GIVE if play is scheme.beaten_by else 0


# -- a card now -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Situation:
    """What a team's bonuses look at. ``last_play`` is this drive's last play, if any."""

    spot: int
    clock: int
    last_play: FootballCardFamily | None
    uses: int  # of this card, this match
    copies: int  # of this play in the deck


def bonus_yards(card: PracticeCard, now: Situation) -> int:
    effect = card.effect
    if effect is E.GROWS:
        return GROWS_YARDS * now.uses
    if effect is E.COPIES:
        return now.copies // COPIES_PER_YARD
    if effect is E.REPEAT and now.last_play is card.family:
        return REPEAT_YARDS
    if effect is E.SWITCH and now.last_play is not None and now.last_play.is_run != card.family.is_run:
        return SWITCH_YARDS
    if effect is E.RED_ZONE and now.spot >= RED_ZONE_START:
        return RED_ZONE_YARDS
    return 0


def half_clock(card: PracticeCard, clock: int) -> bool:
    """LAST 2:00 counts from when the clock is stopped at 2:00."""
    return card.effect is E.LAST_TWO and clock <= 120


def play_seconds(card: PracticeCard, clock: int) -> int:
    seconds = RUN_SECONDS if card.family.is_run else PASS_SECONDS
    return (seconds + 1) // 2 if half_clock(card, clock) else seconds


@dataclass(frozen=True)
class CardReading:
    """Everything a card shows, and exactly what its snap rolls: ``low`` to ``high`` is the green
    box, always inside the play's own range."""

    card: PracticeCard
    push: int  # yards everything moves the box from an even matchup, even past the range's end
    low: int
    high: int
    power: int  # the player's, tired or not
    full_power: int
    half_bars: int  # the player's stamina in half bars, 0-8
    big_play: int
    turnover: int
    miss: int
    loss: int
    seconds: int

    @property
    def play(self) -> PlayNumbers:
        return PLAYS[self.card.family]

    @property
    def average(self) -> float:
        return (self.low + self.high) / 2


def lost_bars(half_bars: int) -> int:
    """Whole bars gone: a half-empty bar still counts as there."""
    return (2 * FULL_BARS - half_bars) // 2


def power_yards(power: int, against: int) -> int:
    """What the gap between two players is worth, to the nearest yard."""
    gap = power - against
    yards = (abs(gap) + YARD_POWER // 2) // YARD_POWER
    return yards if gap >= 0 else -yards


def box(play: PlayNumbers, push: int) -> tuple[int, int]:
    """Where the play lands: at least two yards wide, and never outside its range."""
    middle = play.middle + push
    return (max(play.low, min(middle - play.spread, play.high - 1)),
            min(play.high, max(middle + play.spread, play.low + 1)))


def pushed(card: CardReading, push: int) -> CardReading:
    """The same card with its box, and every chance with it, moved to ``push``."""
    play = card.play
    low, high = box(play, push)
    change = max(-MOST_CHANCE_PUSH, min(MOST_CHANCE_PUSH, push))

    def chance(normal: int, speed: int) -> int:
        moved = (abs(change * speed) + YARDS_PER_CHANCE // 2) // YARDS_PER_CHANCE
        return max(LEAST_CHANCE, normal + (moved if change * speed > 0 else -moved)) if normal else 0

    return replace(card, push=push, low=low, high=high, big_play=chance(play.big_play, 1),
                   turnover=chance(play.turnover, -1), miss=chance(play.miss, -MISS_SPEED),
                   loss=chance(play.loss, -1))


def read_card(card: PracticeCard, now: Situation, *, power: int, against: int, half_bars: int,
              scheme: SchemeReading | None) -> CardReading:
    """The card in this situation, its player facing one with ``against`` power. ``scheme`` None
    leaves the scheme out (what the rival's own choices see)."""
    tired = power - BAR_POWER * lost_bars(half_bars)
    push = power_yards(tired, against) + bonus_yards(card, now)
    if scheme is not None:
        push += scheme_yards(scheme, card.family)
    return pushed(CardReading(card, 0, 0, 0, tired, power, half_bars, 0, 0, 0, 0,
                              play_seconds(card, now.clock)), push)


def even_card(family: FootballCardFamily) -> CardReading:
    """The play in an even matchup: what the playbook shows."""
    return read_card(PracticeCard(0, family), Situation(50, HALF_SECONDS, None, 0, 0), power=AVERAGE_POWER,
                     against=AVERAGE_POWER, half_bars=2 * FULL_BARS, scheme=None)
