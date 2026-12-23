"""Football card definitions and the run's initial playbook."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from types import MappingProxyType

from src.engine.football import FootballCardCopy
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    DefensiveSchemeAction,
    FootballBonusCardAction,
    FootballCardEffect,
    FootballCardFamily,
    FootballPosition,
    matchup_for_play,
    matchup_for_scheme,
    OFFENSIVE_PLAY_FAMILIES,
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
class FootballPlayDefinition:
    action: OffensivePlayAction
    name: str
    description: str
    contributors: tuple[FootballPosition, ...]
    family: FootballCardFamily
    base_yards: float
    clock_seconds: int
    # A situational effect (plan step 22D); None on the plain card.
    effect: FootballCardEffect | None = None

    @property
    def card_id(self) -> str:
        return self.action.value

    def __post_init__(self) -> None:
        if not isinstance(self.action, OffensivePlayAction):
            raise ValueError("Play definition action must be an OffensivePlayAction.")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Play definition name must be a non-empty string.")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("Play definition description must be a non-empty string.")
        if not isinstance(self.family, FootballCardFamily):
            raise ValueError("Play definition family must be a FootballCardFamily.")
        if self.family is not OFFENSIVE_PLAY_FAMILIES[self.action]:
            raise ValueError("Play definition family does not match its action.")
        if not isinstance(self.contributors, tuple) or not self.contributors or any(
            not isinstance(position, FootballPosition)
            for position in self.contributors
        ):
            raise ValueError("Play contributors must be a non-empty position tuple.")
        if self.contributors != matchup_for_play(self.action)[0]:
            raise ValueError("Play contributors must match their family's matchup.")
        if isinstance(self.base_yards, bool) or not isinstance(
            self.base_yards, (int, float)
        ) or not isfinite(self.base_yards):
            raise ValueError("Play base yards must be finite.")
        if isinstance(self.clock_seconds, bool) or not isinstance(
            self.clock_seconds, int
        ) or self.clock_seconds <= 0:
            raise ValueError("Play clock duration must be a positive integer.")
        if self.effect is not None and (
            not isinstance(self.effect, FootballCardEffect) or self.effect.defensive
        ):
            raise ValueError("A play's effect must be an offensive FootballCardEffect.")


@dataclass(frozen=True)
class FootballSchemeDefinition:
    action: DefensiveSchemeAction
    name: str
    description: str
    contributors: tuple[FootballPosition, ...]
    family: FootballCardFamily
    counters: frozenset[OffensivePlayAction]
    effect: FootballCardEffect | None = None  # plan step 22D; None on the plain card

    @property
    def card_id(self) -> str:
        return self.action.value

    def __post_init__(self) -> None:
        if not isinstance(self.action, DefensiveSchemeAction):
            raise ValueError("Scheme definition action must be a DefensiveSchemeAction.")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Scheme definition name must be a non-empty string.")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("Scheme definition description must be a non-empty string.")
        if not isinstance(self.family, FootballCardFamily):
            raise ValueError("Scheme definition family must be a FootballCardFamily.")
        if self.family is not DEFENSIVE_SCHEME_FAMILIES[self.action]:
            raise ValueError("Scheme definition family does not match its action.")
        if not isinstance(self.contributors, tuple) or not self.contributors or any(
            not isinstance(position, FootballPosition)
            for position in self.contributors
        ):
            raise ValueError("Scheme contributors must be a non-empty position tuple.")
        if not isinstance(self.counters, frozenset) or any(
            not isinstance(play, OffensivePlayAction) for play in self.counters
        ):
            raise ValueError("Scheme counters must be an immutable set of offensive plays.")
        contributors, counters = matchup_for_scheme(self.action)
        if self.contributors != contributors or self.counters != counters:
            raise ValueError("Scheme contributors and counters must match its family.")
        if self.effect is not None and (
            not isinstance(self.effect, FootballCardEffect) or not self.effect.defensive
        ):
            raise ValueError("A defense call's effect must be a defensive FootballCardEffect.")


def _play(
    action: OffensivePlayAction,
    name: str,
    description: str,
    base_yards: float,
    clock_seconds: int,
    effect: FootballCardEffect | None = None,
) -> FootballPlayDefinition:
    contributors, _ = matchup_for_play(action)
    return FootballPlayDefinition(
        action,
        name,
        description,
        contributors,
        OFFENSIVE_PLAY_FAMILIES[action],
        base_yards,
        clock_seconds,
        effect,
    )


def _scheme(
    action: DefensiveSchemeAction,
    name: str,
    description: str,
    effect: FootballCardEffect | None = None,
) -> FootballSchemeDefinition:
    contributors, counters = matchup_for_scheme(action)
    return FootballSchemeDefinition(
        action,
        name,
        description,
        contributors,
        DEFENSIVE_SCHEME_FAMILIES[action],
        counters,
        effect,
    )


OFFENSIVE_PLAY_CATALOG = MappingProxyType(
    {
        definition.card_id: definition
        for definition in (
            _play(
                OffensivePlayAction.TOSS_RUN,
                "Toss Run",
                "The quarterback pitches to the back, who races for the edge.",
                6.7,
                22,
            ),
            _play(
                OffensivePlayAction.READ_OPTION,
                "Read Option",
                "The quarterback reads the end and keeps it or hands it off.",
                6.8,
                22,
            ),
            _play(
                OffensivePlayAction.RB_RUN,
                "Inside Run",
                "O-line and running back press the interior gap.",
                6.2,
                21,
            ),
            _play(
                OffensivePlayAction.SCREEN_PASS,
                "Screen Pass",
                "The back and receiver set up a short throw behind the rush.",
                6.2,
                23,
            ),
            _play(
                OffensivePlayAction.PA_PASS,
                "Play-Action Pass",
                "The line sells the run before the receiver breaks open.",
                8.0,
                30,
            ),
            _play(
                OffensivePlayAction.DEEP_PASS,
                "Deep Pass",
                "Quarterback and receiver challenge coverage downfield.",
                12.2,
                32,
            ),
            # The special versions (plan steps 22D-E, renamed in 22H): each has its
            # family's plain name, yards, and clock, so the effect is the only
            # difference. Screens show the effect's tag to tell them apart.
            _play(
                OffensivePlayAction.THIRD_DOWN_TOSS,
                "Toss Run",
                "The back takes a late-down pitch wide when the defense sits inside.",
                6.7,
                22,
                FootballCardEffect.LATER_DOWNS,
            ),
            _play(
                OffensivePlayAction.HURRY_UP_SWEEP,
                "Toss Run",
                "A no-huddle sweep that gets the back to the sideline fast.",
                6.7,
                22,
                FootballCardEffect.TWO_MINUTE,
            ),
            _play(
                OffensivePlayAction.GOAL_LINE_PITCH,
                "Toss Run",
                "A tight pitch to the edge built for the short field.",
                6.7,
                22,
                FootballCardEffect.RED_ZONE,
            ),
            _play(
                OffensivePlayAction.COMEBACK_SWEEP,
                "Toss Run",
                "The back runs harder to the edge with the game slipping away.",
                6.7,
                22,
                FootballCardEffect.COMEBACK,
            ),
            _play(
                OffensivePlayAction.SHORT_YARDAGE_KEEPER,
                "Read Option",
                "The quarterback keeps it on a late down to grind out the line to gain.",
                6.8,
                22,
                FootballCardEffect.LATER_DOWNS,
            ),
            _play(
                OffensivePlayAction.HURRY_UP_OPTION,
                "Read Option",
                "A quick option read run from the no-huddle.",
                6.8,
                22,
                FootballCardEffect.TWO_MINUTE,
            ),
            _play(
                OffensivePlayAction.GOAL_LINE_OPTION,
                "Read Option",
                "A tight option read that attacks the goal line.",
                6.8,
                22,
                FootballCardEffect.RED_ZONE,
            ),
            _play(
                OffensivePlayAction.RALLY_OPTION,
                "Read Option",
                "The quarterback takes the option into his own hands to rally the team.",
                6.8,
                22,
                FootballCardEffect.COMEBACK,
            ),
            _play(
                OffensivePlayAction.FOURTH_DOWN_DIVE,
                "Inside Run",
                "The back dives behind the line when the yards matter most.",
                6.2,
                21,
                FootballCardEffect.LATER_DOWNS,
            ),
            _play(
                OffensivePlayAction.HURRY_UP_DRAW,
                "Inside Run",
                "A quick draw from the no-huddle that keeps the clock moving fast.",
                6.2,
                21,
                FootballCardEffect.TWO_MINUTE,
            ),
            _play(
                OffensivePlayAction.GOAL_LINE_PLUNGE,
                "Inside Run",
                "The line fires low and the back plunges for the short field.",
                6.2,
                21,
                FootballCardEffect.RED_ZONE,
            ),
            _play(
                OffensivePlayAction.RALLY_RUN,
                "Inside Run",
                "The line and back dig in harder the further behind the team falls.",
                6.2,
                21,
                FootballCardEffect.COMEBACK,
            ),
            _play(
                OffensivePlayAction.THIRD_DOWN_SCREEN,
                "Screen Pass",
                "A late-down screen that lets the rush run past the back.",
                6.2,
                23,
                FootballCardEffect.LATER_DOWNS,
            ),
            _play(
                OffensivePlayAction.HURRY_UP_SCREEN,
                "Screen Pass",
                "A quick no-huddle screen to the sideline.",
                6.2,
                23,
                FootballCardEffect.TWO_MINUTE,
            ),
            _play(
                OffensivePlayAction.RED_ZONE_SCREEN,
                "Screen Pass",
                "A tight screen with blockers set for the short field.",
                6.2,
                23,
                FootballCardEffect.RED_ZONE,
            ),
            _play(
                OffensivePlayAction.COMEBACK_SCREEN,
                "Screen Pass",
                "The back and receiver push harder after the catch when the team trails.",
                6.2,
                23,
                FootballCardEffect.COMEBACK,
            ),
            _play(
                OffensivePlayAction.THIRD_DOWN_PLAY_ACTION,
                "Play-Action Pass",
                "A late-down run fake that catches the defense crowding the line.",
                8.0,
                30,
                FootballCardEffect.LATER_DOWNS,
            ),
            _play(
                OffensivePlayAction.HURRY_UP_BOOT,
                "Play-Action Pass",
                "A quick bootleg from the no-huddle toward the sideline.",
                8.0,
                30,
                FootballCardEffect.TWO_MINUTE,
            ),
            _play(
                OffensivePlayAction.RED_ZONE_PLAY_ACTION,
                "Play-Action Pass",
                "A short-field run fake with a tight throwing window.",
                8.0,
                30,
                FootballCardEffect.RED_ZONE,
            ),
            _play(
                OffensivePlayAction.COMEBACK_PLAY_ACTION,
                "Play-Action Pass",
                "The line sells the fake harder the further behind the team falls.",
                8.0,
                30,
                FootballCardEffect.COMEBACK,
            ),
            _play(
                OffensivePlayAction.THIRD_AND_LONG_SHOT,
                "Deep Pass",
                "A late-down shot downfield when the defense expects it least.",
                12.2,
                32,
                FootballCardEffect.LATER_DOWNS,
            ),
            _play(
                OffensivePlayAction.TWO_MINUTE_BOMB,
                "Deep Pass",
                "A quick deep throw from the no-huddle toward the sideline.",
                12.2,
                32,
                FootballCardEffect.TWO_MINUTE,
            ),
            _play(
                OffensivePlayAction.FADE_ROUTE,
                "Deep Pass",
                "A lofted throw to the back corner built for the short field.",
                12.2,
                32,
                FootballCardEffect.RED_ZONE,
            ),
            _play(
                OffensivePlayAction.HAIL_MARY,
                "Deep Pass",
                "The quarterback heaves it deep when the team needs points most.",
                12.2,
                32,
                FootballCardEffect.COMEBACK,
            ),
            _play(
                OffensivePlayAction.STAPLE_TOSS,
                "Toss Run",
                "A go-to pitch wide that gains more each time the back gets it.",
                6.7,
                22,
                FootballCardEffect.GROWS,
            ),
            _play(
                OffensivePlayAction.STAPLE_OPTION,
                "Read Option",
                "A favorite option read that sharpens each time the offense runs it.",
                6.8,
                22,
                FootballCardEffect.GROWS,
            ),
            _play(
                OffensivePlayAction.STAPLE_DIVE,
                "Inside Run",
                "A bread-and-butter dive that gains more each time the line runs it.",
                6.2,
                21,
                FootballCardEffect.GROWS,
            ),
            _play(
                OffensivePlayAction.STAPLE_SCREEN,
                "Screen Pass",
                "A favorite screen whose blocking gets sharper each time it is called.",
                6.2,
                23,
                FootballCardEffect.GROWS,
            ),
            _play(
                OffensivePlayAction.STAPLE_PLAY_FAKE,
                "Play-Action Pass",
                "A trusted run fake that bites harder each time the offense shows it.",
                8.0,
                30,
                FootballCardEffect.GROWS,
            ),
            _play(
                OffensivePlayAction.STAPLE_SHOT,
                "Deep Pass",
                "A favorite deep shot whose timing gets sharper each time it is thrown.",
                12.2,
                32,
                FootballCardEffect.GROWS,
            ),
        )
    }
)

DEFENSIVE_SCHEME_CATALOG = MappingProxyType(
    {
        definition.card_id: definition
        for definition in (
            _scheme(*entry)
            for entry in (
                (
                    DefensiveSchemeAction.SHORT_PASS,
                    "Edge Force",
                    "Linebackers and corners force the Toss Run back inside.",
                ),
                (
                    DefensiveSchemeAction.MEDIUM_PASS,
                    "QB Spy",
                    "Safeties and D-line shadow the quarterback to stop the Option.",
                ),
                (
                    DefensiveSchemeAction.RB_RUN,
                    "Run Fit",
                    "D-line and linebackers fit the Inside Run gaps.",
                ),
                (
                    DefensiveSchemeAction.SCREEN_PASS,
                    "Screen Read",
                    "D-line and corners close down screen routes.",
                ),
                (
                    DefensiveSchemeAction.PA_PASS,
                    "Play-Action Read",
                    "Safeties and linebackers read the play fake.",
                ),
                (
                    DefensiveSchemeAction.DEEP_PASS,
                    "Deep Coverage",
                    "Safeties and corners protect the deep passing family.",
                ),
                (
                    DefensiveSchemeAction.OPENING_EDGE,
                    "Edge Force",
                    "Linebackers and corners fly to the edge on the first snaps of the drive.",
                    FootballCardEffect.STRONG_EARLY,
                ),
                (
                    DefensiveSchemeAction.THIRD_DOWN_EDGE,
                    "Edge Force",
                    "Linebackers and corners seal the edge on the late downs.",
                    FootballCardEffect.THIRD_DOWN,
                ),
                (
                    DefensiveSchemeAction.OPENING_SPY,
                    "QB Spy",
                    "Safeties and D-line shadow the quarterback hard on the first snaps of the drive.",
                    FootballCardEffect.STRONG_EARLY,
                ),
                (
                    DefensiveSchemeAction.THIRD_DOWN_SPY,
                    "QB Spy",
                    "Safeties and D-line spy the quarterback on the late downs.",
                    FootballCardEffect.THIRD_DOWN,
                ),
                (
                    DefensiveSchemeAction.OPENING_FRONT,
                    "Run Fit",
                    "D-line and linebackers attack the gaps on the first snaps of the drive.",
                    FootballCardEffect.STRONG_EARLY,
                ),
                (
                    DefensiveSchemeAction.SHORT_YARDAGE_FRONT,
                    "Run Fit",
                    "D-line and linebackers load the box on the late downs.",
                    FootballCardEffect.THIRD_DOWN,
                ),
                (
                    DefensiveSchemeAction.OPENING_SCREEN_JUMP,
                    "Screen Read",
                    "D-line and corners jump screen routes on the first snaps of the drive.",
                    FootballCardEffect.STRONG_EARLY,
                ),
                (
                    DefensiveSchemeAction.THIRD_DOWN_SCREEN_JUMP,
                    "Screen Read",
                    "D-line and corners sit on the screen on the late downs.",
                    FootballCardEffect.THIRD_DOWN,
                ),
                (
                    DefensiveSchemeAction.OPENING_ROBBER,
                    "Play-Action Read",
                    "A low safety jumps the play fake on the first snaps of the drive.",
                    FootballCardEffect.STRONG_EARLY,
                ),
                (
                    DefensiveSchemeAction.THIRD_DOWN_ROBBER,
                    "Play-Action Read",
                    "A low safety robs the play fake on the late downs.",
                    FootballCardEffect.THIRD_DOWN,
                ),
                (
                    DefensiveSchemeAction.OPENING_SHELL,
                    "Deep Coverage",
                    "Safeties and corners take away the deep shot on the first snaps of the drive.",
                    FootballCardEffect.STRONG_EARLY,
                ),
                (
                    DefensiveSchemeAction.THIRD_AND_LONG_SHELL,
                    "Deep Coverage",
                    "Safeties and corners sink deep on the late downs.",
                    FootballCardEffect.THIRD_DOWN,
                ),
                # Plan step 22E versions.
                (
                    DefensiveSchemeAction.SCOUTED_EDGE,
                    "Edge Force",
                    "Linebackers and corners sit on a toss they have already seen this drive.",
                    FootballCardEffect.PUNISHES_REPEATS,
                ),
                (
                    DefensiveSchemeAction.SCOUTED_SPY,
                    "QB Spy",
                    "Safeties and D-line wait on an option read they have already seen this drive.",
                    FootballCardEffect.PUNISHES_REPEATS,
                ),
                (
                    DefensiveSchemeAction.SCOUTED_FRONT,
                    "Run Fit",
                    "D-line and linebackers jump an inside run they have already seen this drive.",
                    FootballCardEffect.PUNISHES_REPEATS,
                ),
                (
                    DefensiveSchemeAction.SCOUTED_SCREEN,
                    "Screen Read",
                    "D-line and corners read a screen they have already seen this drive.",
                    FootballCardEffect.PUNISHES_REPEATS,
                ),
                (
                    DefensiveSchemeAction.SCOUTED_ROBBER,
                    "Play-Action Read",
                    "A low safety jumps a play fake the defense has already seen this drive.",
                    FootballCardEffect.PUNISHES_REPEATS,
                ),
                (
                    DefensiveSchemeAction.SCOUTED_SHELL,
                    "Deep Coverage",
                    "Safeties and corners sit on a deep shot they have already seen this drive.",
                    FootballCardEffect.PUNISHES_REPEATS,
                ),
                (
                    DefensiveSchemeAction.IRON_EDGE,
                    "Edge Force",
                    "Linebackers and corners set the edge harder every snap they hold the chains.",
                    FootballCardEffect.STAYS_UP,
                ),
                (
                    DefensiveSchemeAction.IRON_SPY,
                    "QB Spy",
                    "Safeties and D-line squeeze the quarterback harder every snap they hold the chains.",
                    FootballCardEffect.STAYS_UP,
                ),
                (
                    DefensiveSchemeAction.IRON_FRONT,
                    "Run Fit",
                    "D-line and linebackers dig in harder every snap they hold the chains.",
                    FootballCardEffect.STAYS_UP,
                ),
                (
                    DefensiveSchemeAction.IRON_SCREEN,
                    "Screen Read",
                    "D-line and corners close faster every snap they hold the chains.",
                    FootballCardEffect.STAYS_UP,
                ),
                (
                    DefensiveSchemeAction.IRON_ROBBER,
                    "Play-Action Read",
                    "A low safety reads the fake better every snap the defense holds the chains.",
                    FootballCardEffect.STAYS_UP,
                ),
                (
                    DefensiveSchemeAction.IRON_SHELL,
                    "Deep Coverage",
                    "Safeties and corners tighten up every snap they hold the chains.",
                    FootballCardEffect.STAYS_UP,
                ),
                (
                    DefensiveSchemeAction.GRUDGE_EDGE,
                    "Edge Force",
                    "Linebackers and corners fly to the edge harder after every first down they allow.",
                    FootballCardEffect.FIRST_DOWNS,
                ),
                (
                    DefensiveSchemeAction.GRUDGE_SPY,
                    "QB Spy",
                    "Safeties and D-line chase the quarterback harder after every first down they allow.",
                    FootballCardEffect.FIRST_DOWNS,
                ),
                (
                    DefensiveSchemeAction.GRUDGE_FRONT,
                    "Run Fit",
                    "D-line and linebackers hit harder after every first down they allow.",
                    FootballCardEffect.FIRST_DOWNS,
                ),
                (
                    DefensiveSchemeAction.GRUDGE_SCREEN,
                    "Screen Read",
                    "D-line and corners jump screens harder after every first down they allow.",
                    FootballCardEffect.FIRST_DOWNS,
                ),
                (
                    DefensiveSchemeAction.GRUDGE_ROBBER,
                    "Play-Action Read",
                    "A low safety gets meaner after every first down the defense allows.",
                    FootballCardEffect.FIRST_DOWNS,
                ),
                (
                    DefensiveSchemeAction.GRUDGE_SHELL,
                    "Deep Coverage",
                    "Safeties and corners play angrier after every first down they allow.",
                    FootballCardEffect.FIRST_DOWNS,
                ),
                (
                    DefensiveSchemeAction.GRIND_EDGE,
                    "Edge Force",
                    "Linebackers and corners hit the edge hard enough to wear the ball carriers down.",
                    FootballCardEffect.TIRES,
                ),
                (
                    DefensiveSchemeAction.GRIND_SPY,
                    "QB Spy",
                    "Safeties and D-line punish the quarterback on every snap to wear the offense down.",
                    FootballCardEffect.TIRES,
                ),
                (
                    DefensiveSchemeAction.GRIND_FRONT,
                    "Run Fit",
                    "D-line and linebackers pound every snap to wear the offense down.",
                    FootballCardEffect.TIRES,
                ),
                (
                    DefensiveSchemeAction.GRIND_SCREEN,
                    "Screen Read",
                    "D-line and corners rally hard on every catch to wear the offense down.",
                    FootballCardEffect.TIRES,
                ),
                (
                    DefensiveSchemeAction.GRIND_ROBBER,
                    "Play-Action Read",
                    "A low safety lays a hit on every snap to wear the offense down.",
                    FootballCardEffect.TIRES,
                ),
                (
                    DefensiveSchemeAction.GRIND_SHELL,
                    "Deep Coverage",
                    "Safeties and corners hit every catch hard to wear the offense down.",
                    FootballCardEffect.TIRES,
                ),
            )
        )
    }
)

BONUS_CARD_CATALOG = MappingProxyType(
    {
        definition.card_id: definition
        for definition in (
            FootballBonusCardDefinition(
                FootballBonusCardAction.OFFENSIVE_DRAW,
                "Offensive Draw",
                "Draw one extra offensive card. Both teams get 1 stamina back. Once per half. Costs 10 seconds.",
            ),
            FootballBonusCardDefinition(
                FootballBonusCardAction.DEFENSIVE_DRAW,
                "Defensive Draw",
                "Draw one extra defensive scheme. Both teams get 1 stamina back. Once per half. Costs 10 seconds.",
            ),
            FootballBonusCardDefinition(
                FootballBonusCardAction.OPPONENT_DISCARD,
                "Opponent Discard",
                "The opponent discards a random defense call. Their hand stays one short until halftime. Both teams get 1 stamina back. Once per half. Costs 10 seconds.",
            ),
            FootballBonusCardDefinition(
                FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
                "Offensive Draw & Discard",
                "Draw one extra offensive card. The opponent discards a random defense call; their hand stays one short until halftime. Both teams get 1 stamina back. Once per half. Costs 10 seconds.",
            ),
            FootballBonusCardDefinition(
                FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
                "Defensive Draw & Discard",
                "Draw one extra defensive scheme. The opponent discards a random defense call; their hand stays one short until halftime. Both teams get 1 stamina back. Once per half. Costs 10 seconds.",
            ),
            FootballBonusCardDefinition(
                FootballBonusCardAction.CHALLENGE,
                "Challenge",
                "Undo your last offensive play, or your missed or blocked field goal or blocked punt. Both teams get 1 stamina back. Once per half. The clock is not refunded.",
            ),
            FootballBonusCardDefinition(
                FootballBonusCardAction.BREATHER,
                "Breather",
                "Your team gets 2 stamina back, the rival 1. Once per half. Costs 10 seconds.",
                offense_bars=1,
            ),
            FootballBonusCardDefinition(
                FootballBonusCardAction.WATER_BREAK,
                "Water Break",
                "Your team gets 3 stamina back, the rival 1. Once per half. Costs 10 seconds.",
                offense_bars=2,
            ),
            FootballBonusCardDefinition(
                FootballBonusCardAction.SECOND_WIND,
                "Second Wind",
                "Your team gets 4 stamina back, the rival 1. Once per half. Costs 10 seconds.",
                offense_bars=3,
            ),
        )
    }
)
# Bars every bonus card gives every player on both teams.
BONUS_CARD_TEAM_BARS = 1
ENERGY_BONUS_ACTIONS = frozenset(
    definition.action for definition in BONUS_CARD_CATALOG.values() if definition.offense_bars
)


def bonus_offense_bars(action: FootballBonusCardAction) -> int:
    """The nominal bars a bonus card gives the team that played it (+1 for every
    card, plus an energy card's own bars), before the cap."""
    return BONUS_CARD_TEAM_BARS + BONUS_CARD_CATALOG[action.value].offense_bars


STARTING_OFFENSIVE_ACTIONS = tuple(
    action
    for action in OffensivePlayAction
    if action
    in (
        OffensivePlayAction.TOSS_RUN,
        OffensivePlayAction.READ_OPTION,
        OffensivePlayAction.RB_RUN,
        OffensivePlayAction.SCREEN_PASS,
        OffensivePlayAction.PA_PASS,
        OffensivePlayAction.DEEP_PASS,
    )
)
STARTING_DEFENSIVE_ACTIONS = tuple(
    action
    for action in DefensiveSchemeAction
    if action
    in (
        DefensiveSchemeAction.SHORT_PASS,
        DefensiveSchemeAction.MEDIUM_PASS,
        DefensiveSchemeAction.RB_RUN,
        DefensiveSchemeAction.SCREEN_PASS,
        DefensiveSchemeAction.PA_PASS,
        DefensiveSchemeAction.DEEP_PASS,
    )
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
