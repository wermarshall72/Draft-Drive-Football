"""Plays that set each other up (docs/strategy-proposal.md §5, build step 3).

What the offense called on the previous snap of this drive can set up the next
call, and calling the same family again gets weaker. Only the previous snap
counts, whatever happened on it; kicks, bonus cards, and two-point tries are not
snaps. None of this depends on the defense's call, so it is part of the blind
estimate (YDS LIVE) exactly; no card tag or text names it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from src.engine.football import FootballMatchEvent
from src.engine.football_enums import FootballCardFamily, OffensivePlayAction, RUN_FAMILIES
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG

F = FootballCardFamily


@dataclass(frozen=True)
class FootballSetupRule:
    """The previous snap's family in ``sources`` sets up a call in ``targets``."""

    name: str
    sources: frozenset[FootballCardFamily]
    targets: frozenset[FootballCardFamily]
    yards: float = 0.0
    incomplete: float = 0.0  # added to the pass incompletion chance (negative helps)
    breakaway: float = 1.0  # multiplies the breakaway chance


SETUP_RULES: tuple[FootballSetupRule, ...] = (
    FootballSetupRule("run_to_play_action", frozenset(RUN_FAMILIES), frozenset({F.PA_PASS}),
                      yards=2.0, incomplete=-0.08),
    FootballSetupRule("play_action_to_deep", frozenset({F.PA_PASS}), frozenset({F.DEEP_PASS}),
                      incomplete=-0.08, breakaway=1.5),
    FootballSetupRule("deep_to_screen", frozenset({F.DEEP_PASS}), frozenset({F.SCREEN_PASS}),
                      yards=2.0, breakaway=2.0),
    FootballSetupRule("outside_to_inside", frozenset({F.TOSS_RUN, F.SCREEN_PASS}),
                      frozenset({F.INSIDE_RUN}), yards=1.5),
    FootballSetupRule("inside_to_outside", frozenset({F.INSIDE_RUN}),
                      frozenset({F.TOSS_RUN, F.OPTION}), yards=1.5),
)
# Each straight repeat of the previous snap's family costs this much more (no cap).
REPEAT_YARDS = 1.5


@dataclass(frozen=True)
class FootballSetupEffect:
    """What the drive so far does to the next call."""

    rule: FootballSetupRule | None = None
    repeats: int = 0  # straight earlier snaps of the same family
    yards: float = 0.0
    incomplete: float = 0.0
    breakaway: float = 1.0


NO_SETUP = FootballSetupEffect()


def drive_snap_families(events: Iterable[FootballMatchEvent]) -> tuple[FootballCardFamily, ...]:
    """The families of a drive's snaps, oldest first (no two-point tries)."""
    return tuple(
        OFFENSIVE_PLAY_CATALOG[event.action.value].family
        for event in events
        if isinstance(event.action, OffensivePlayAction)
        and event.play_result is not None
        and not event.play_result.conversion_attempt
    )


def setup_effect(
    drive_events: Iterable[FootballMatchEvent], play: OffensivePlayAction,
) -> FootballSetupEffect:
    """The setup or repeat that the drive's previous snap gives ``play``."""
    families = drive_snap_families(drive_events)
    if not families:
        return NO_SETUP
    family = OFFENSIVE_PLAY_CATALOG[play.value].family
    last = families[-1]
    if last is family:
        repeats = 0
        for earlier in reversed(families):
            if earlier is not family:
                break
            repeats += 1
        return FootballSetupEffect(repeats=repeats, yards=-REPEAT_YARDS * repeats)
    for rule in SETUP_RULES:
        if last in rule.sources and family in rule.targets:
            return FootballSetupEffect(
                rule=rule, yards=rule.yards, incomplete=rule.incomplete, breakaway=rule.breakaway,
            )
    return NO_SETUP


def set_up_families(drive_events: Iterable[FootballMatchEvent]) -> frozenset[FootballCardFamily]:
    """The families the drive's previous snap sets up (for a defense reading chains)."""
    families = drive_snap_families(drive_events)
    if not families:
        return frozenset()
    targets: set[FootballCardFamily] = set()
    for rule in SETUP_RULES:
        if families[-1] in rule.sources:
            targets |= rule.targets
    return frozenset(targets)
