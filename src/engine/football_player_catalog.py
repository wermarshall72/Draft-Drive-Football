"""The 20 player perks, and how drafted players and Transfers are rolled.

A perk belongs to no position: any offensive player can have any offense perk, and any
defender any defense perk. It works only on plays (or drives whose defense call) that
player leads; ``football_perk_context`` says when, and ``src/ui/football_player_perks.py``
holds all the wording. Rules: docs/rules/perks.md.
"""

from __future__ import annotations

import random
from collections.abc import Collection
from dataclasses import dataclass
from math import isfinite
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
PLAYER_BASE_VOLATILITY = 0.10
PLAYER_BASE_STAMINA = 0.50
# Power, volatility %, and stamina % of every drafted player, whatever the position or perk.
DRAFT_BASE_STATS = (53, 10, 53)
# A Transfer's: about 10% (Rare) and 20% (Very Rare) better than a drafted player.
TRANSFER_BASE_STATS: Mapping[FootballTransferTier, tuple[int, int, int]] = MappingProxyType({
    FootballTransferTier.RARE: (58, 9, 58),
    FootballTransferTier.VERY_RARE: (64, 8, 64),
})
# Different perks a Transfer brings; a drafted player has one.
TRANSFER_PERKS: Mapping[FootballTransferTier, int] = MappingProxyType({
    FootballTransferTier.RARE: 1,
    FootballTransferTier.VERY_RARE: 2,
})
# Every player rolls uniformly over whole steps around their base.
STAT_SPREAD = (2, 1, 3)  # power points, volatility and stamina percentage points
DRAFT_CHOICES = 3
MAX_COMBINED_PLAYER_MODIFIER = 1.30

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


def _roll_player(
    position: FootballPosition, perks: tuple[FootballPlayerPerkKind, ...],
    base: tuple[int, int, int], rng: random.Random, transfer: FootballTransferTier | None = None,
) -> FootballPlayer:
    power, volatility, stamina = (
        value + rng.randint(-spread, spread) for value, spread in zip(base, STAT_SPREAD)
    )
    return FootballPlayer(
        name=player_name(position, perks), position=position, power=float(power),
        volatility=volatility / 100, stamina=stamina / 100, perks=perks, transfer=transfer,
    )


def draft_offer(
    position: FootballPosition, rng: random.Random,
    drafted: Collection[FootballPlayerPerkKind] = (),
) -> tuple[FootballPlayer, ...]:
    """The three players offered at ``position``: three different perks of its side, at
    even odds, leaving out those already ``drafted``. Their stats are rolled here, once."""
    if not isinstance(rng, random.Random):
        raise ValueError("Offer generation requires a random.Random instance.")
    left = [perk.kind for perk in perks_for_position(position) if perk.kind not in drafted]
    return tuple(
        _roll_player(position, (kind,), DRAFT_BASE_STATS, rng)
        for kind in rng.sample(left, DRAFT_CHOICES)
    )


def roll_transfer(
    position: FootballPosition, tier: FootballTransferTier, rng: random.Random,
) -> FootballPlayer:
    """The player one Transfer offer brings. Their perks are any of their side's, so they
    may repeat a teammate's; a Very Rare one's two are different."""
    if not isinstance(rng, random.Random):
        raise ValueError("Transfer rolls require a random.Random instance.")
    kinds = [perk.kind for perk in perks_for_position(position)]
    perks = tuple(rng.sample(kinds, TRANSFER_PERKS[tier]))
    return _roll_player(position, perks, TRANSFER_BASE_STATS[tier], rng, tier)


def is_transfer_roll(
    player: FootballPlayer, position: FootballPosition, tier: FootballTransferTier,
) -> bool:
    """Whether ``roll_transfer`` could have made ``player`` for that offer."""
    stats = (player.power, player.volatility * 100, player.stamina * 100)
    return (
        player.position is position and player.transfer is tier
        and all(
            abs(value - base) <= spread + 1e-6
            for value, base, spread in zip(stats, TRANSFER_BASE_STATS[tier], STAT_SPREAD)
        )
    )


def player_contribution_modifier(coach_modifier: float) -> float:
    """A contributing player's power multiplier: 1 plus the coach's position
    modifier, with an upper-only cap. Nothing else about the play changes it."""
    if isinstance(coach_modifier, bool) or not isinstance(coach_modifier, (int, float)):
        raise ValueError("Coach modifier must be numeric.")
    if not isfinite(coach_modifier):
        raise ValueError("Coach modifier must be finite.")
    return min(MAX_COMBINED_PLAYER_MODIFIER, 1.0 + coach_modifier)


def coached_player_power(player: FootballPlayer, coach_modifier: float) -> float:
    """Power with only the coach position modifier (no fatigue, perks, or scheme)."""
    return player.power * player_contribution_modifier(coach_modifier)
