"""The rival's memory of your play calls (docs/strategy-proposal.md §2).

Rebuilt from match events like perk history; nothing is saved. A defense blends
what the situation suggests with what the offense has called lately, then picks
the call in its options that stops the most likely family. Nothing here is shown
to the human.
"""

from __future__ import annotations

from collections import Counter
from typing import Iterable, Mapping

from src.engine.football import FootballMatchEvent
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballCardFamily,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG

# How many of the offense's latest snaps a defense remembers (this game only).
HABIT_WINDOW = 6


def recent_families(
    events: Iterable[FootballMatchEvent],
    offense_side: FootballTeamSide,
    window: int = HABIT_WINDOW,
) -> tuple[FootballCardFamily, ...]:
    """The families of ``offense_side``'s last ``window`` snaps this game, oldest first.

    A snap belongs to the offense of its drive (the team whose drive the latest
    defense call opened). Two-point tries, kicks, and bonus cards do not count.
    """
    families: list[FootballCardFamily] = []
    drive_offense: FootballTeamSide | None = None
    for event in events:
        if isinstance(event.action, DefensiveSchemeAction):
            drive_offense = event.possession
            continue
        result = event.play_result
        if (
            isinstance(event.action, OffensivePlayAction)
            and result is not None
            and not result.conversion_attempt
            and drive_offense is offense_side
        ):
            families.append(OFFENSIVE_PLAY_CATALOG[event.action.value].family)
    return tuple(families[-window:]) if window > 0 else ()


def habit_shares(families: tuple[FootballCardFamily, ...]) -> dict[FootballCardFamily, float]:
    """Each family's share of the remembered calls, smoothed: (count + 0.5) / (n + 3).

    With no calls remembered every family is 1/6.
    """
    counts = Counter(families)
    total = len(families) + 3.0
    return {family: (counts[family] + 0.5) / total for family in FootballCardFamily}


def blend_guess(
    situation: Mapping[FootballCardFamily, float],
    habits: Mapping[FootballCardFamily, float],
    weight: float,
    allowed: frozenset[FootballCardFamily] | None = None,
    bonus: Mapping[FootballCardFamily, float] | None = None,
) -> dict[FootballCardFamily, float]:
    """How likely each family is next: (1 - weight) x situation + weight x habit.

    ``situation`` scores are scaled to add to 1 first; ``bonus`` (Hard reading
    setup chains) is then added. ``allowed`` (Read Keys: the families in the
    offense's revealed hand) zeroes every other family. The result adds to 1 (an
    even split if nothing is allowed).
    """
    total = sum(situation.values()) or 1.0
    guess = {
        family: (1.0 - weight) * situation[family] / total + weight * habits[family]
        + (bonus.get(family, 0.0) if bonus else 0.0)
        for family in FootballCardFamily
    }
    if allowed:
        guess = {family: (value if family in allowed else 0.0) for family, value in guess.items()}
    norm = sum(guess.values())
    if norm <= 0:
        return {family: 1.0 / len(guess) for family in guess}
    return {family: value / norm for family, value in guess.items()}
