"""The 20 player perks, and how drafted players and Transfers are rolled.

A perk belongs to no position: any offensive player can have any offense perk, and any
defender any defense perk. It works only on plays (or drives whose defense call) that
player leads; ``football_perk_context`` says when, and ``src/ui/football_player_perks.py``
holds all the wording. Rules: docs/rules/perks.md.
"""

from __future__ import annotations

import random
from math import cos, pi
from collections.abc import Collection
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from src.engine.football_enums import (
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTransferTier,
)
from src.engine.football_roster import FootballPlayer

# The average player of the fairness checks and the standard card numbers.
PLAYER_BASE_POWER = 50.0
PLAYER_BASE_BIG_PLAY = 0.06
PLAYER_BASE_STAMINA = 0.50
# The power, Big Play %, and stamina % a drafted player's split starts from, whatever the
# position or perk: no stat is strong or weak.
DRAFT_BASE_STATS = (53, 6, 53)
# A Transfer's: about 10% (Rare) and 20% (Very Rare) better than a drafted player.
TRANSFER_BASE_STATS: Mapping[FootballTransferTier, tuple[int, int, int]] = MappingProxyType({
    FootballTransferTier.RARE: (58, 7, 58),
    FootballTransferTier.VERY_RARE: (64, 8, 64),
})
# Different perks a Transfer brings; a drafted player has one.
TRANSFER_PERKS: Mapping[FootballTransferTier, int] = MappingProxyType({
    FootballTransferTier.RARE: 1,
    FootballTransferTier.VERY_RARE: 2,
})


@dataclass(frozen=True)
class StatTrade:
    """What one side's players trade for a point of power, in Big Play % and stamina %, and
    how far a split goes, in power (from, to)."""

    big_play: float
    stamina: float
    size: tuple[float, float]


# Every player trades one stat for another around their base, worth the same in all
# (``stat_split``), at each side's own measured rate (docs/big-play-balance.md). A long gain
# is worth less than a stop, and an offensive lead rests between plays while a defense call's
# lead plays the whole drive, so an offensive player gets more of both for a point of power:
# rates between a starting deck's and a deck built around one star.
OFFENSE_TRADE = StatTrade(big_play=1.5, stamina=8.0, size=(3.0, 3.6))
DEFENSE_TRADE = StatTrade(big_play=1.0, stamina=6.0, size=(3.5, 4.5))
# Whole stamina points either way on top of the trade, so stamina doesn't come in steps of 5.
STAMINA_JITTER = 2
# A stat at least this far from its base, in power, is a player's strong or weak one.
LEAN_AT = 1.4
DRAFT_CHOICES = 3

OFFENSIVE_POSITIONS = (
    FootballPosition.QB,
    FootballPosition.RB,
    FootballPosition.WR,
    FootballPosition.O_LINE,
)
DEFENSIVE_POSITIONS = (
    FootballPosition.D_LINE,
    FootballPosition.LINEBACKERS,
    FootballPosition.CORNERBACKS,
    FootballPosition.SAFETIES,
)
POSITION_CODES: Mapping[FootballPosition, str] = MappingProxyType({
    FootballPosition.QB: "QB",
    FootballPosition.RB: "RB",
    FootballPosition.WR: "WR",
    FootballPosition.O_LINE: "OL",
    FootballPosition.D_LINE: "DL",
    FootballPosition.LINEBACKERS: "LB",
    FootballPosition.CORNERBACKS: "CB",
    FootballPosition.SAFETIES: "S",
})
# What a player with two perks (a Very Rare Transfer) is called: "Dual-Threat RB".
TWO_PERK_NAME = "Dual-Threat"

_K = FootballPlayerPerkKind


@dataclass(frozen=True)
class FootballPlayerPerk:
    """One perk: a stable kind, its name, its side, and the numbers the engine reads."""

    kind: FootballPlayerPerkKind
    name: str
    offense: bool
    values: Mapping[str, float]

    def value(self, key: str) -> float:
        return self.values[key]


def _perk(kind: FootballPlayerPerkKind, name: str, offense: bool, **values: float) -> FootballPlayerPerk:
    return FootballPlayerPerk(kind, name, offense, MappingProxyType(values))


# Starting values, measured in docs/player-perk-balance.md; plan step 33 balances them.
OFFENSE_PERKS = (
    _perk(_K.BULLDOZER, "Bulldozer", True, yards=2),
    _perk(_K.SKY_HIGH, "Sky High", True, yards=2),
    # Yards for each time in a row the same play was just run.
    _perk(_K.BROKEN_RECORD, "Broken Record", True, yards=3, cap=6),
    # Yards for each different play already run this drive.
    _perk(_K.WILD_CARD, "Wild Card", True, yards=1, cap=3),
    _perk(_K.SPARK_PLUG, "Spark Plug", True, cards=1),
    # Yards for every ``step`` AP unspent at kickoff.
    _perk(_K.MONEYBAGS, "Moneybags", True, yards=1, step=2, cap=4),
    _perk(_K.CLOCK_KILLER, "Clock Killer", True, seconds=12),
    _perk(_K.CLUTCH, "Clutch", True, yards=6),
    _perk(_K.IRON_MAN, "Iron Man", True),
    _perk(_K.HOME_RUN, "Home Run", True, chance=0.08),
)
DEFENSE_PERKS = (
    _perk(_K.BRICK_WALL, "Brick Wall", False, yards=3),
    _perk(_K.NO_FLY, "No-Fly", False, yards=3),
    _perk(_K.STUBBORN, "Stubborn", False, yards=2.5),
    _perk(_K.SHAPESHIFTER, "Shapeshifter", False, yards=3),
    _perk(_K.PICKPOCKET, "Pickpocket", False, cards=1),
    # AP for each takeaway, up to ``cap`` a game.
    _perk(_K.BOUNTY_HUNTER, "Bounty Hunter", False, ap=3, cap=6),
    _perk(_K.CLOSER, "Closer", False, yards=3),
    _perk(_K.LAST_STAND, "Last Stand", False, yards=5, zone=20),
    _perk(_K.BRUISER, "Bruiser", False, bars=1),
    _perk(_K.BALL_HAWK, "Ball Hawk", False, chance=0.03),
)
PLAYER_PERKS: Mapping[FootballPlayerPerkKind, FootballPlayerPerk] = MappingProxyType({
    perk.kind: perk for perk in OFFENSE_PERKS + DEFENSE_PERKS
})


def perks_for_position(position: FootballPosition) -> tuple[FootballPlayerPerk, ...]:
    """The perks of the position's side: ten, the same for all four positions."""
    if not isinstance(position, FootballPosition):
        raise ValueError("Position must be a FootballPosition.")
    return OFFENSE_PERKS if position in OFFENSIVE_POSITIONS else DEFENSE_PERKS


def player_perks(player: FootballPlayer) -> tuple[FootballPlayerPerk, ...]:
    return tuple(PLAYER_PERKS[kind] for kind in player.perks)


def player_name(position: FootballPosition, perks: tuple[FootballPlayerPerkKind, ...]) -> str:
    """'Bulldozer RB', or 'Dual-Threat RB' with two perks."""
    first = TWO_PERK_NAME if len(perks) > 1 else PLAYER_PERKS[perks[0]].name
    return f"{first} {POSITION_CODES[position]}"


def stat_trade(position: FootballPosition) -> StatTrade:
    return OFFENSE_TRADE if position in OFFENSIVE_POSITIONS else DEFENSE_TRADE


def stat_split(
    base: tuple[int, int, int], turn: float, size: float, trade: StatTrade,
) -> tuple[int, int, int]:
    """Power, Big Play %, and stamina % traded against each other around ``base``.

    ``turn`` (0 to 1) goes round a circle with the three stats a third of a turn apart, so
    what one gains the others lose: 0 is all for power, 1/3 for Big Play, 2/3 for stamina,
    and in between two are a little strong and one is weak. ``size`` is how far it goes, in
    power. Every split of a base is worth the same: stamina, the finest stat, makes up for
    rounding the other two to whole numbers."""
    power = round(size * cos(2 * pi * turn))
    big_play = round(size * cos(2 * pi * (turn - 1 / 3)) * trade.big_play)
    stamina = round(-(power + big_play / trade.big_play) * trade.stamina)
    return base[0] + power, base[1] + big_play, base[2] + stamina


def stat_worth(player: FootballPlayer) -> tuple[float, float, float]:
    """The player's power, Big Play, and stamina, each in points of power."""
    return _worth(player.position, (player.power, player.big_play * 100, player.stamina * 100))


def _worth(position: FootballPosition, stats: tuple[float, float, float]) -> tuple[float, float, float]:
    trade = stat_trade(position)
    return stats[0], stats[1] / trade.big_play, stats[2] / trade.stamina


def stat_leans(player: FootballPlayer) -> tuple[int, int, int]:
    """1 for a stat this drafted player or Transfer is strong in, -1 for a weak one, else 0:
    power, Big Play, stamina. Their best and worst always count. Meant for a player as
    rolled, before upgrades."""
    base = DRAFT_BASE_STATS if player.transfer is None else TRANSFER_BASE_STATS[player.transfer]
    even = _worth(player.position, base)
    gaps = [worth - middle for worth, middle in zip(stat_worth(player), even)]
    high, low = min(LEAN_AT, max(gaps)), max(-LEAN_AT, min(gaps))
    return tuple((gap >= high) - (gap <= low) if high > low else 0 for gap in gaps)


def _roll_player(
    position: FootballPosition, perks: tuple[FootballPlayerPerkKind, ...],
    base: tuple[int, int, int], turn: float, rng: random.Random,
    transfer: FootballTransferTier | None = None,
) -> FootballPlayer:
    trade = stat_trade(position)
    power, big_play, stamina = stat_split(base, turn, rng.uniform(*trade.size), trade)
    stamina += rng.randint(-STAMINA_JITTER, STAMINA_JITTER)
    return FootballPlayer(
        name=player_name(position, perks), position=position, power=float(power),
        big_play=big_play / 100, stamina=stamina / 100, perks=perks, transfer=transfer,
    )


def draft_offer(
    position: FootballPosition, rng: random.Random,
    drafted: Collection[FootballPlayerPerkKind] = (),
) -> tuple[FootballPlayer, ...]:
    """The three players offered at ``position``: three different perks of its side, at
    even odds, leaving out those already ``drafted``. Their stats are rolled here, once: a
    random split for the first (``stat_split``) and the others a third of a turn from it, so
    each is best at something else. Neither the perk nor the position leans it any way; only
    the rate of the trade is each side's own."""
    if not isinstance(rng, random.Random):
        raise ValueError("Offer generation requires a random.Random instance.")
    left = [perk.kind for perk in perks_for_position(position) if perk.kind not in drafted]
    kinds, turn = rng.sample(left, DRAFT_CHOICES), rng.random()
    return tuple(
        _roll_player(position, (kind,), DRAFT_BASE_STATS, turn + index / DRAFT_CHOICES, rng)
        for index, kind in enumerate(kinds)
    )


def roll_transfer(
    position: FootballPosition, tier: FootballTransferTier, rng: random.Random,
) -> FootballPlayer:
    """The player one Transfer offer brings. Their perks are any of their side's, so they
    may repeat a teammate's; a Very Rare one's two are different. Their stats are split like
    a drafted player's, around a higher base."""
    if not isinstance(rng, random.Random):
        raise ValueError("Transfer rolls require a random.Random instance.")
    kinds = [perk.kind for perk in perks_for_position(position)]
    perks = tuple(rng.sample(kinds, TRANSFER_PERKS[tier]))
    return _roll_player(position, perks, TRANSFER_BASE_STATS[tier], rng.random(), rng, tier)


def is_transfer_roll(
    player: FootballPlayer, position: FootballPosition, tier: FootballTransferTier,
) -> bool:
    """Whether ``player``'s stats are in reach of ``roll_transfer`` for that offer (or of
    the narrower rolls before save format 22)."""
    stats = (player.power, player.big_play * 100, player.stamina * 100)
    trade = stat_trade(position)
    most = trade.size[1]
    reach = (most, most * trade.big_play, most * trade.stamina)
    return (
        player.position is position and player.transfer is tier
        and all(
            abs(value - base) <= furthest + trade.stamina
            for value, base, furthest in zip(stats, TRANSFER_BASE_STATS[tier], reach)
        )
    )
