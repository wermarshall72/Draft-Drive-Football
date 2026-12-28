"""The practice match's three ready-made teams, and the rival with its two labels.

A rival is one of the same teams: RUN HEAVY plays the RUN team's deck and players, PASS HEAVY the
PASS team's with slightly better players, which the setup screen shows. Only its defenders' power is its own, and secret: a low green box can mean its scheme or
a great defender.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from random import Random

from src.engine.football_ai_teams import AI_TEAM_CATALOG, FootballAITeam
from src.engine.football_enums import FootballCardFamily, FootballPosition
from src.engine.practice_rules import AVERAGE_POWER, DEFENDERS, LEADS, PracticeCard, PracticeEffect

F, E, P = FootballCardFamily, PracticeEffect, FootballPosition


@dataclass(frozen=True)
class PracticeTeam:
    team_id: str
    name: str
    cards: tuple[PracticeCard, ...]
    power: Mapping[FootballPosition, int] = field(repr=False)  # each player's and defender's; 50 is average

    def count(self, family: FootballCardFamily) -> int:
        return sum(card.family is family for card in self.cards)

    @property
    def specials(self) -> tuple[PracticeCard, ...]:
        return tuple(card for card in self.cards if card.effect is not None)


def make_team(team_id: str, name: str, deck: Mapping[FootballCardFamily, tuple[PracticeEffect | None, ...]],
              power: Mapping[FootballPosition, int] | None = None) -> PracticeTeam:
    """``power`` lists only the players who are not average."""
    kinds = [(family, effect) for family, effects in deck.items() for effect in effects]
    cards = tuple(PracticeCard(index, family, effect) for index, (family, effect) in enumerate(kinds, 1))
    everyone = dict.fromkeys((*LEADS.values(), *DEFENDERS.values()), AVERAGE_POWER)
    return PracticeTeam(team_id, name, cards, everyone | dict(power or {}))


BALANCED = make_team("balanced", "BALANCED", {
    F.INSIDE_RUN: (None, None, E.WEAR_DOWN),
    F.OUTSIDE_RUN: (None, E.SWITCH),
    F.SHORT_PASS: (None, None, E.SWITCH),
    F.DEEP_PASS: (None, E.RED_ZONE),
})
RUN = make_team("run", "RUN", {
    F.INSIDE_RUN: (None, None, E.REPEAT, E.WEAR_DOWN),
    F.OUTSIDE_RUN: (None, E.GROWS, E.FRESH_LEGS),
    F.SHORT_PASS: (None, E.SWITCH),
    F.DEEP_PASS: (None,),
}, {P.O_LINE: 60, P.RB: 60, P.QB: 30, P.WR: 30})
PASS = make_team("pass", "PASS", {
    F.INSIDE_RUN: (None,),
    F.OUTSIDE_RUN: (None, E.SWITCH),
    F.SHORT_PASS: (None, None, E.COPIES, E.LAST_TWO),
    F.DEEP_PASS: (None, E.GROWS, E.RED_ZONE),
}, {P.O_LINE: 40, P.RB: 40, P.QB: 60, P.WR: 60})
TEAMS = (BALANCED, RUN, PASS)
RIVAL_EDGE = 10  # more power for a rival's four players than your team's, shown on the setup screen:
# you see your green box before each play, and it has to guess
RIVAL_DEFENSE = (70, 60, 40, 30)  # dealt to a rival's four defenders: average together, and never shown


@dataclass(frozen=True)
class PracticeRival:
    """Who the user plays: a catalog name and colors, and the two true labels."""

    identity: FootballAITeam
    run_heavy: bool
    blitz_heavy: bool
    defense: tuple[int, ...] = field(default=(AVERAGE_POWER,) * 4, repr=False)  # in ``DEFENDERS`` order

    @property
    def team(self) -> PracticeTeam:
        team = RUN if self.run_heavy else PASS
        players = {position: team.power[position] + RIVAL_EDGE for position in LEADS.values()}
        return replace(team, power={**players, **dict(zip(DEFENDERS.values(), self.defense))})

    @property
    def labels(self) -> tuple[str, str]:
        return ("RUN HEAVY" if self.run_heavy else "PASS HEAVY",
                "BLITZ HEAVY" if self.blitz_heavy else "COVERAGE HEAVY")


def pick_rival(seed: int, *, avoid_color: str | None = None, avoid_name: str = "") -> PracticeRival:
    """The match's rival, from its own stream. Never the user's main color or name."""
    rng = Random(f"practice-rival-{seed}")
    teams = [team for team in AI_TEAM_CATALOG if team.primary_color_id != avoid_color
             and team.name.casefold() != avoid_name.strip().casefold()]
    return PracticeRival(rng.choice(teams), rng.random() < 0.5, rng.random() < 0.5,
                         tuple(rng.sample(RIVAL_DEFENSE, 4)))
