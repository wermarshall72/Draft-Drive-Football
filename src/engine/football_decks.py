"""Football card definitions and the run's initial playbook."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from types import MappingProxyType

from src.engine.football import FootballCardCopy
from src.engine.football_enums import (
    CALL_KEYS,
    OFFENSIVE_LEADS,
    PLAY_KEYS,
    DefensiveSchemeAction,
    FootballBonusCardAction,
    FootballCardEffect,
    FootballCardFamily,
    FootballCardKey,
    FootballPosition,
    OffensivePlayAction,
)


@dataclass(frozen=True)
class FootballBonusCardDefinition:
    action: FootballBonusCardAction
    name: str
    description: str
    # Energy cards: bars back for all eight players of the team that plays it, on
    # top of the bar every bonus card gives both teams (``football_fatigue``).
    offense_bars: int = 0

    @property
    def card_id(self) -> str:
        return self.action.value


@dataclass(frozen=True)
class _CardDefinition:
    """What a play and a defense-call card share. Everything follows from its action."""

    action: OffensivePlayAction | DefensiveSchemeAction

    @property
    def card_id(self) -> str:
        return self.action.value

    @cached_property
    def family(self) -> FootballCardFamily:
        return self.key.family

    @cached_property
    def lead(self) -> FootballPosition:
        """The one player who counts: their power, stamina, and energy."""
        return self.key.lead

    @cached_property
    def effect(self) -> FootballCardEffect | None:
        """A special version's situational effect; None on the plain card."""
        return self.key.effect


@dataclass(frozen=True)
class FootballPlayDefinition(_CardDefinition):
    action: OffensivePlayAction

    def __post_init__(self) -> None:
        if not isinstance(self.action, OffensivePlayAction):
            raise ValueError("Play definition action must be an OffensivePlayAction.")

    @property
    def key(self) -> FootballCardKey:
        return PLAY_KEYS[self.action]

    @property
    def name(self) -> str:
        return self.family.label

    @property
    def football_name(self) -> str:
        """The play's football name (RB Dive), for the hover box and the Collection only."""
        return FOOTBALL_NAMES[self.family][OFFENSIVE_LEADS.index(self.lead)]

    @property
    def description(self) -> str:
        return PLAY_DESCRIPTIONS[self.family]

    @property
    def clock_seconds(self) -> int:
        return PLAY_CLOCK_SECONDS[self.family]


@dataclass(frozen=True)
class FootballSchemeDefinition(_CardDefinition):
    action: DefensiveSchemeAction

    def __post_init__(self) -> None:
        if not isinstance(self.action, DefensiveSchemeAction):
            raise ValueError("Scheme definition action must be a DefensiveSchemeAction.")

    @property
    def key(self) -> FootballCardKey:
        return CALL_KEYS[self.action]

    @property
    def name(self) -> str:
        return f"{self.family.label} Defense"

    @property
    def description(self) -> str:
        other = next(f for f in FootballCardFamily if f.is_run is self.family.is_run and f is not self.family)
        return f"Stops {self.family.label}. Slows {other.label}."


# Seconds a play runs off the clock (an incomplete pass uses 5 instead).
PLAY_CLOCK_SECONDS = MappingProxyType({
    FootballCardFamily.INSIDE_RUN: 22,
    FootballCardFamily.OUTSIDE_RUN: 22,
    FootballCardFamily.SHORT_PASS: 24,
    FootballCardFamily.DEEP_PASS: 28,
})
PLAY_DESCRIPTIONS = MappingProxyType({
    FootballCardFamily.INSIDE_RUN: "Safe run. Steady yards up the middle.",
    FootballCardFamily.OUTSIDE_RUN: "Risky run. More yards, more losses.",
    FootballCardFamily.SHORT_PASS: "Safe pass. Steady yards, few misses.",
    FootballCardFamily.DEEP_PASS: "Risky pass. Big yards, more misses.",
})
# In ``OFFENSIVE_LEADS`` order: QB, RB, WR, O-line.
FOOTBALL_NAMES = MappingProxyType({
    FootballCardFamily.INSIDE_RUN: ("QB Sneak", "RB Dive", "WR Reverse", "Power Run"),
    FootballCardFamily.OUTSIDE_RUN: ("Read Option", "Toss Run", "Jet Sweep", "Pulling Guard"),
    FootballCardFamily.SHORT_PASS: ("Rollout", "Screen Pass", "Slant", "Quick Pass"),
    FootballCardFamily.DEEP_PASS: ("Deep Bomb", "Wheel Route", "Go Route", "Play-Action"),
})

OFFENSIVE_PLAY_CATALOG = MappingProxyType(
    {action.value: FootballPlayDefinition(action) for action in OffensivePlayAction}
)
DEFENSIVE_SCHEME_CATALOG = MappingProxyType(
    {action.value: FootballSchemeDefinition(action) for action in DefensiveSchemeAction}
)

# Bars every bonus card gives every player on both teams.
BONUS_CARD_TEAM_BARS = 1


def _energy_text(offense_bars: int) -> str:
    return f"Your team +{BONUS_CARD_TEAM_BARS + offense_bars} energy. Rival +{BONUS_CARD_TEAM_BARS}"


# Each description is the card's one line (``football_effect_lines``). What every bonus card
# shares (once per half, its clock, the bar both teams get back) is told once, in How to Play.
BONUS_CARD_CATALOG = MappingProxyType({
    definition.card_id: definition
    for definition in (
        FootballBonusCardDefinition(
            FootballBonusCardAction.OFFENSIVE_DRAW, "Offensive Draw", "Draw 1 offense card"),
        FootballBonusCardDefinition(
            FootballBonusCardAction.DEFENSIVE_DRAW, "Defensive Draw", "Draw 1 defense card"),
        FootballBonusCardDefinition(
            FootballBonusCardAction.OPPONENT_DISCARD, "Opponent Discard", "Rival discards 1 defense card"),
        FootballBonusCardDefinition(
            FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD, "Offensive Draw & Discard",
            "Draw 1 offense card. Rival discards 1 defense card"),
        FootballBonusCardDefinition(
            FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD, "Defensive Draw & Discard",
            "Draw 1 defense card. Rival discards 1 defense card"),
        FootballBonusCardDefinition(
            FootballBonusCardAction.CHALLENGE, "Challenge", "Undo your last play or missed kick"),
        FootballBonusCardDefinition(
            FootballBonusCardAction.BREATHER, "Breather", _energy_text(1), offense_bars=1),
        FootballBonusCardDefinition(
            FootballBonusCardAction.WATER_BREAK, "Water Break", _energy_text(2), offense_bars=2),
        FootballBonusCardDefinition(
            FootballBonusCardAction.SECOND_WIND, "Second Wind", _energy_text(3), offense_bars=3),
    )
})
ENERGY_BONUS_ACTIONS = frozenset(
    definition.action for definition in BONUS_CARD_CATALOG.values() if definition.offense_bars
)


def bonus_offense_bars(action: FootballBonusCardAction) -> int:
    """The nominal bars a bonus card gives the team that played it (+1 for every
    card, plus an energy card's own bars), before the cap."""
    return BONUS_CARD_TEAM_BARS + BONUS_CARD_CATALOG[action.value].offense_bars


# Eight cards a side: every player leads one run and one pass (or stops one of each),
# and every play appears twice.
STARTING_OFFENSIVE_ACTIONS = (
    OffensivePlayAction.INSIDE_RUN_RB,
    OffensivePlayAction.INSIDE_RUN_OL,
    OffensivePlayAction.OUTSIDE_RUN_QB,
    OffensivePlayAction.OUTSIDE_RUN_WR,
    OffensivePlayAction.SHORT_PASS_RB,
    OffensivePlayAction.SHORT_PASS_WR,
    OffensivePlayAction.DEEP_PASS_QB,
    OffensivePlayAction.DEEP_PASS_OL,
)
STARTING_DEFENSIVE_ACTIONS = (
    DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
    DefensiveSchemeAction.STOP_INSIDE_RUN_LB,
    DefensiveSchemeAction.STOP_OUTSIDE_RUN_CB,
    DefensiveSchemeAction.STOP_OUTSIDE_RUN_S,
    DefensiveSchemeAction.STOP_SHORT_PASS_LB,
    DefensiveSchemeAction.STOP_SHORT_PASS_CB,
    DefensiveSchemeAction.STOP_DEEP_PASS_DL,
    DefensiveSchemeAction.STOP_DEEP_PASS_S,
)


def starting_offensive_deck(prefix: str) -> tuple[FootballCardCopy, ...]:
    return tuple(
        FootballCardCopy(f"{prefix}:offense:{action.value}:1", action.value)
        for action in STARTING_OFFENSIVE_ACTIONS
    )


def starting_defensive_deck(prefix: str) -> tuple[FootballCardCopy, ...]:
    return tuple(
        FootballCardCopy(f"{prefix}:defense:{action.value}:1", action.value)
        for action in STARTING_DEFENSIVE_ACTIONS
    )
