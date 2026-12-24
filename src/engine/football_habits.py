"""The rival's memory of your play calls (docs/rules/defense.md).

Rebuilt from match events like perk history; nothing is saved. A rival picks its
call at random, leaning toward what stops the plays you called lately, and never
always takes its best guess. Nothing here is shown to the human.
"""

from __future__ import annotations

from collections import Counter
from typing import Iterable

from src.engine.football import FootballMatchEvent
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballCardFamily,
    FootballStopResult,
    FootballTeamSide,
    OffensivePlayAction,
    family_stop_result,
)
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG

# How many of the offense's latest snaps a defense remembers (this game only).
HABIT_WINDOW = 6
# What a small stop is worth to a learning defense (a big stop is 1).
SMALL_STOP_CREDIT = 0.5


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


def call_weights(
    recent: tuple[FootballCardFamily, ...], lean: float,
) -> dict[FootballCardFamily, float]:
    """How much a learning defense likes a call that stops each play (they add to 1).

    ``lean`` of the weight follows the remembered plays: a call is worth its play's
    share plus ``SMALL_STOP_CREDIT`` of the other play of the same type. The rest is
    even, so every call always has a real chance. With nothing remembered all are equal.
    """
    counts = Counter(recent)
    total = len(recent) + 0.5 * len(FootballCardFamily)
    share = {family: (counts[family] + 0.5) / total for family in FootballCardFamily}
    credit = {
        FootballStopResult.BIG_STOP: 1.0, FootballStopResult.SMALL_STOP: SMALL_STOP_CREDIT,
        FootballStopResult.OPEN: 0.0,
    }
    return {
        stopped: (1.0 - lean) / len(FootballCardFamily) + lean * sum(
            credit[family_stop_result(stopped, played)] * share[played]
            for played in FootballCardFamily
        ) / (1.0 + SMALL_STOP_CREDIT)
        for stopped in FootballCardFamily
    }
