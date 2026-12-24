"""Situational card effects (plan steps 22D and 22E): what a play's or defense
call's effect does on one snap.

Every effect reads only the snap's situation (down, clock, score, field position,
the offense's snaps this drive, and each Grows copy's earlier runs this game, all
rebuilt from match events), never a random stream or anything saved.
A play's effect depends only on things both teams know, so it is part of the
blind estimate (YDS LIVE, every AI offensive choice) as well as resolution. A
defense call's effect is applied only with the real call (resolution and the
defense's own reasoning), so the offense never learns it: it adds no perk
activation, callout, strip text, or Play Log line.

Rules: docs/rules/plays.md and docs/rules/defense.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil
from types import MappingProxyType
from typing import Mapping

from src.engine.football import FootballCardCopy, FootballDeckState, FootballMatchState
from src.engine.football_card_upgrades import best_copy
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    OFFENSIVE_PLAY_FAMILIES,
    DefensiveSchemeAction,
    FootballCardEffect,
    FootballCardFamily,
    FootballCoachUpgradeEffect,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction,
)

# Later downs: the lead -5 power on 1st and 2nd down, +5 on 3rd and 4th.
LATER_DOWNS_POWER = 5.0
# Two-minute: half the play's clock (rounded up) in the last 2:00 of either half.
TWO_MINUTE_WINDOW_SECONDS = 120
TWO_MINUTE_CLOCK_SCALE = 0.5
# Red zone: inside the rival's 20 (20 yards or fewer to the goal line).
RED_ZONE_YARDS = 20.0
# ... the lead has this much more Big Play there, and this much less elsewhere.
RED_ZONE_BIG_PLAY = 0.20
OUTSIDE_RED_ZONE_BIG_PLAY = -0.01
# Comeback: +1 power per point the offense trails by, no cap.
COMEBACK_POWER_PER_POINT = 1.0
# Defense: +3 power to the lead on the rival's first 3 snaps of the drive /
# on 3rd and 4th down.
STRONG_EARLY_SNAPS = 3
STRONG_EARLY_POWER = 3.0
THIRD_DOWN_POWER = 3.0

# Plan step 22E. Grows: +1 yard per earlier run of that exact copy this game since
# a run of it gained 0 or fewer yards (no cap). Punishes repeats: -4 yards when the
# rival runs the play of their previous snap again this drive. Stays up: +1
# power per rival snap since their last first down this drive, up to +5. Stronger
# when they convert: +1 power per rival first down this drive, no cap. Tires: the
# rival's lead loses an extra ½ bar a snap (``TIRES_EXTRA_BARS`` in
# ``football_fatigue``, which owns energy).
GROWS_YARDS_PER_RUN = 1.0
REPEAT_YARDS = -4.0
STAYS_UP_POWER_PER_SNAP = 1.0
STAYS_UP_CAP = 5
FIRST_DOWN_POWER = 1.0

GOAL_LINE_YARDS = 100.0

# Plan step 29, part 2 (docs/shop-build-balance.md). Copies: +1 yard for every two owned
# cards of the play, any lead or version. New play / Same lead: yards when the play has not
# been run this drive / when its lead led the last one. Draws: cards for a first down
# (``football_play_resolution``). Ball hunter: added turnover chance, inside the limit it
# shares with Takeaways and Ball Hawk. Same call / New call: yards off when the last
# defensive drive's call stopped the same / a different play. Goal line: yards off rival
# plays that start this close to the defense's goal.
COPIES_PER_YARD = 4
COPIES_CAP = 3.0
NEW_PLAY_YARDS = 3.0
SAME_LEAD_YARDS = 3.0
FIRST_DOWN_DRAWS = 1
BALL_HUNTER_TURNOVER = 0.01
SAME_CALL_YARDS = -2.0
NEW_CALL_YARDS = -1.5
GOAL_LINE_ZONE = 30.0
GOAL_LINE_STOP_YARDS = -3.0

# Defense-call effects whose firing would reveal the call (and its family): all of
# them. Like ``scheme_keyed_defense`` for perks, nothing about them is ever shown
# to the offense (football_perk_context.SCHEME_KEYED_CARD_EFFECTS points here).
SCHEME_KEYED_CARD_EFFECTS = frozenset(
    effect for effect in FootballCardEffect if effect.defensive
)


@dataclass(frozen=True)
class FootballSnapSituation:
    """What a card effect reads about one snap, before it is played."""

    down: int
    is_conversion: bool
    period: int
    game_clock_seconds: int
    margin: int  # the offense's score minus the defense's
    field_position: float  # yards from the offense's own goal line
    drive_snap: int  # the offense's snap number in this drive (1 = its first)
    # Plan step 22E counts, from the offense's non-reversed snaps (tries are not snaps):
    previous_family: FootballCardFamily | None = None  # its previous snap this drive
    snaps_since_first_down: int = 0  # this drive, since its last first down
    drive_first_downs: int = 0  # this drive
    # copy id -> that copy's Grows count: its earlier runs this game since one of
    # them gained 0 or fewer yards (plan step 22H: each copy counts its own).
    grow_counts: Mapping[str, int] = field(
        default_factory=lambda: MappingProxyType({}),
    )
    # Plan step 29, part 2.
    drive_families: frozenset[FootballCardFamily] = frozenset()  # the plays it has run this drive
    previous_lead: FootballPosition | None = None  # its previous snap's lead, this drive
    owned_plays: tuple[FootballCardCopy, ...] = ()  # the offense's whole deck
    # The play the defense's call stopped on its last defensive drive. SECRET from the
    # offense: only a defense call's own effect reads it, never a play's.
    last_call: FootballCardFamily | None = None


@dataclass(frozen=True)
class FootballCardEffectReading:
    """One effect on one snap: whether it applies (gold tag) and its numbers."""

    active: bool
    power: float = 0.0  # added to the card's lead, before energy
    yards: float = 0.0  # added to the play's yards (a play's effect +, a call's -)
    big_play: float = 0.0  # added to the offense lead's Big Play
    clock_scale: float = 1.0  # multiplies the play's clock (rounded up)
    turnover: float = 0.0  # added to the play's turnover chance (Ball hunter)
    draws: int = 0  # cards a first down draws (Draws)


NO_READING = FootballCardEffectReading(False)


def snap_situation(
    state: FootballMatchState,
    offense_side: FootballTeamSide | None = None,
    *,
    is_conversion: bool = False,
) -> FootballSnapSituation:
    """The situation of ``offense_side``'s next snap (default: the team with the
    ball) in ``state``."""
    from src.engine.football_perk_context import opponent, perk_history

    side = offense_side or state.possession
    own, other = (
        (state.team_a_score, state.team_b_score)
        if side is FootballTeamSide.TEAM_A
        else (state.team_b_score, state.team_a_score)
    )
    history = perk_history(state)
    drive = history.drive_snaps(side)
    since, first_downs = 0, 0
    for snap in drive:
        if snap.first_down:
            since, first_downs = 0, first_downs + 1
        else:
            since += 1
    return FootballSnapSituation(
        down=state.down,
        is_conversion=is_conversion,
        period=state.period,
        game_clock_seconds=state.game_clock_seconds,
        margin=own - other,
        field_position=state.offense_field_position,
        drive_snap=len(drive) + 1,
        previous_family=drive[-1].family if drive else None,
        snaps_since_first_down=since,
        drive_first_downs=first_downs,
        grow_counts=_grow_counts(history.snaps, side),
        drive_families=frozenset(snap.family for snap in drive),
        previous_lead=drive[-1].lead if drive else None,
        owned_plays=_owned_offense(state, side),
        last_call=history.last_call(opponent(side)),
    )


def _owned_offense(state: FootballMatchState, side: FootballTeamSide) -> tuple[FootballCardCopy, ...]:
    deck = state.team_a_offense_deck if side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
    return deck.owned if isinstance(deck, FootballDeckState) else ()


def owned_play_copies(owned: tuple[FootballCardCopy, ...], family: FootballCardFamily) -> int:
    """How many owned cards are this play, whoever leads them, special versions included."""
    return sum(
        definition is not None and definition.family is family
        for definition in (OFFENSIVE_PLAY_CATALOG.get(card.card_id) for card in owned)
    )


_GROW_COUNTS: dict = {}


def _grow_counts(snaps, side: FootballTeamSide) -> Mapping[str, int]:
    """Each Grows copy's count for ``side``, by copy id: that exact copy's earlier
    non-reversed runs this game, back to 0 after a run of it that gained 0 or
    fewer yards (an incompletion, sack, turnover, or a stopped play that lost
    ground). Tries are not snaps, so they add nothing and reset nothing."""
    key = (id(snaps), side)
    hit = _GROW_COUNTS.get(key)
    if hit is not None and hit[0] is snaps:
        return hit[1]
    counts: dict[str, int] = {}
    for snap in snaps:
        if snap.team is not side or snap.reversed or snap.copy_id is None:
            continue
        if OFFENSIVE_PLAY_CATALOG[snap.play.value].effect is not FootballCardEffect.GROWS:
            continue
        counts[snap.copy_id] = counts.get(snap.copy_id, 0) + 1 if snap.yards > 0 else 0
    result = MappingProxyType(counts)
    if len(_GROW_COUNTS) >= 128:
        _GROW_COUNTS.clear()
    _GROW_COUNTS[key] = (snaps, result)
    return result


def effect_reading(
    effect: FootballCardEffect | None,
    situation: FootballSnapSituation,
    play: OffensivePlayAction | None = None,
    copy_id: str | None = None,
    scheme: DefensiveSchemeAction | None = None,
) -> FootballCardEffectReading:
    """What ``effect`` does on the snap ``situation`` describes. ``play`` is the
    offense's play a Punishes-repeats call faces (without it, a repeat's yards are
    left out but the call still reads active once the rival has a previous snap
    this drive, for its tag). ``copy_id`` is the exact copy of a Grows play (its
    count is its own; without one the count is 0). ``scheme`` is the call itself, for
    the Same-call and New-call versions."""
    if effect is None:
        return NO_READING
    if effect is FootballCardEffect.LATER_DOWNS:
        if situation.is_conversion:
            return NO_READING  # a try: no change
        late = situation.down >= 3
        return FootballCardEffectReading(late, LATER_DOWNS_POWER if late else -LATER_DOWNS_POWER)
    if effect is FootballCardEffect.TWO_MINUTE:
        # Regulation only (overtime has no clock); a try uses no clock anyway.
        if (
            not situation.is_conversion
            and situation.period <= 2
            and situation.game_clock_seconds <= TWO_MINUTE_WINDOW_SECONDS
        ):
            return FootballCardEffectReading(True, clock_scale=TWO_MINUTE_CLOCK_SCALE)
        return NO_READING
    if effect is FootballCardEffect.RED_ZONE:
        if situation.is_conversion:
            return NO_READING  # a try ignores Big Play
        inside = GOAL_LINE_YARDS - situation.field_position <= RED_ZONE_YARDS
        return FootballCardEffectReading(
            inside,
            big_play=RED_ZONE_BIG_PLAY if inside else OUTSIDE_RED_ZONE_BIG_PLAY,
        )
    if effect is FootballCardEffect.COMEBACK:
        if situation.margin < 0:
            return FootballCardEffectReading(True, -situation.margin * COMEBACK_POWER_PER_POINT)
        return NO_READING
    if effect is FootballCardEffect.STRONG_EARLY:
        # Tries are not snaps.
        if not situation.is_conversion and situation.drive_snap <= STRONG_EARLY_SNAPS:
            return FootballCardEffectReading(True, STRONG_EARLY_POWER)
        return NO_READING
    if effect is FootballCardEffect.THIRD_DOWN:
        if not situation.is_conversion and situation.down >= 3:
            return FootballCardEffectReading(True, THIRD_DOWN_POWER)
        return NO_READING
    if situation.is_conversion:
        return NO_READING  # plan step 22E: tries count for nothing and get no bonus
    if effect is FootballCardEffect.GROWS:
        count = situation.grow_counts.get(copy_id, 0) if copy_id is not None else 0
        return FootballCardEffectReading(count > 0, yards=count * GROWS_YARDS_PER_RUN)
    if effect is FootballCardEffect.PUNISHES_REPEATS:
        if situation.previous_family is None:
            return NO_READING
        repeat = play is not None and OFFENSIVE_PLAY_FAMILIES[play] is situation.previous_family
        return FootballCardEffectReading(True, yards=REPEAT_YARDS if repeat else 0.0)
    if effect is FootballCardEffect.STAYS_UP:
        count = min(STAYS_UP_CAP, situation.snaps_since_first_down)
        return FootballCardEffectReading(count > 0, count * STAYS_UP_POWER_PER_SNAP)
    if effect is FootballCardEffect.FIRST_DOWNS:
        count = situation.drive_first_downs
        return FootballCardEffectReading(count > 0, count * FIRST_DOWN_POWER)
    if effect is FootballCardEffect.TIRES:
        # Its drain is energy (football_fatigue); it changes nothing in the estimate.
        return FootballCardEffectReading(True)
    if effect is FootballCardEffect.COPIES:
        copies = owned_play_copies(situation.owned_plays, OFFENSIVE_PLAY_FAMILIES[play]) if play is not None else 0
        yards = min(COPIES_CAP, float(copies // COPIES_PER_YARD))
        return FootballCardEffectReading(yards > 0, yards=yards)
    if effect is FootballCardEffect.NEW_PLAY:
        if play is not None and OFFENSIVE_PLAY_FAMILIES[play] not in situation.drive_families:
            return FootballCardEffectReading(True, yards=NEW_PLAY_YARDS)
        return NO_READING
    if effect is FootballCardEffect.SAME_LEAD:
        if play is not None and OFFENSIVE_PLAY_CATALOG[play.value].lead is situation.previous_lead:
            return FootballCardEffectReading(True, yards=SAME_LEAD_YARDS)
        return NO_READING
    if effect is FootballCardEffect.DRAWS:
        return FootballCardEffectReading(True, draws=FIRST_DOWN_DRAWS)
    if effect is FootballCardEffect.BALL_HUNTER:
        return FootballCardEffectReading(True, turnover=BALL_HUNTER_TURNOVER)
    if effect in (FootballCardEffect.SAME_CALL, FootballCardEffect.NEW_CALL):
        if scheme is None or situation.last_call is None:
            return NO_READING
        repeats = DEFENSIVE_SCHEME_FAMILIES[scheme] is situation.last_call
        if repeats is not (effect is FootballCardEffect.SAME_CALL):
            return NO_READING
        return FootballCardEffectReading(True, yards=SAME_CALL_YARDS if repeats else NEW_CALL_YARDS)
    if effect is FootballCardEffect.GOAL_LINE:
        if GOAL_LINE_YARDS - situation.field_position <= GOAL_LINE_ZONE:
            return FootballCardEffectReading(True, yards=GOAL_LINE_STOP_YARDS)
        return NO_READING
    raise ValueError(f"Unsupported card effect: {effect!r}")


def card_effect(card_id: str, *, offensive: bool) -> FootballCardEffect | None:
    """The effect of a play (``offensive``) or defense-call card id, or None."""
    catalog = OFFENSIVE_PLAY_CATALOG if offensive else DEFENSIVE_SCHEME_CATALOG
    definition = catalog.get(card_id)
    return definition.effect if definition is not None else None


def play_reading(
    play: OffensivePlayAction, situation: FootballSnapSituation,
    copy: FootballCardCopy | None = None,
) -> FootballCardEffectReading:
    """A play's effect this snap; ``copy`` is the exact copy looked at or played
    (only Grows reads it)."""
    return effect_reading(
        OFFENSIVE_PLAY_CATALOG[play.value].effect, situation, play,
        copy.copy_id if copy is not None else None,
    )


def hand_play_copy(
    state: FootballMatchState,
    play: OffensivePlayAction,
    side: FootballTeamSide | None = None,
    *,
    is_conversion: bool | None = None,
) -> FootballCardCopy | None:
    """The copy the engine plays when only ``play`` is named: the best one in
    ``side``'s hand (``best_copy``; a Grows copy's count is worth nothing on a
    try). The engine, estimates, and the AI all ask here, so they agree. None
    when the hand holds no copy of it (the basic-run fallback)."""
    side = side or state.possession
    deck = getattr(state, f"{side.value}_offense_deck")
    if not isinstance(deck, FootballDeckState):
        return None
    if is_conversion is None:
        is_conversion = state.conversion_team is not None
    grown = None
    if not is_conversion and OFFENSIVE_PLAY_CATALOG[play.value].effect is FootballCardEffect.GROWS:
        grown = {
            copy_id: count * GROWS_YARDS_PER_RUN
            for copy_id, count in snap_situation(state, side).grow_counts.items()
        }
    return best_copy(deck.hand, play, grown)


def scheme_reading(
    scheme: DefensiveSchemeAction,
    situation: FootballSnapSituation,
    play: OffensivePlayAction | None = None,
) -> FootballCardEffectReading:
    """A defense call's effect against ``play`` (the offense's play this snap)."""
    return effect_reading(DEFENSIVE_SCHEME_CATALOG[scheme.value].effect, situation, play, scheme=scheme)



def scaled_play_clock(seconds: int, reading: FootballCardEffectReading) -> int:
    """A play's clock after its effect: half (rounded up) for two-minute plays."""
    if reading.clock_scale == 1.0:
        return seconds
    return max(1, ceil(seconds * reading.clock_scale))


def play_clock_seconds(
    play: OffensivePlayAction,
    upgrades: tuple[FootballCoachUpgradeEffect, ...],
    situation: FootballSnapSituation,
) -> int:
    """The play's card clock with the offense's coach clock upgrades, then its
    effect (the clock step of resolution before Hurry-Up Captain and added
    seconds). Incomplete passes keep their fixed 5 seconds."""
    from src.engine.football_clock import adjusted_offensive_play_clock_seconds

    seconds = adjusted_offensive_play_clock_seconds(
        OFFENSIVE_PLAY_CATALOG[play.value].clock_seconds, upgrades,
    )
    return scaled_play_clock(seconds, play_reading(play, situation))


def two_minute_clock_applies(period: int, game_clock_seconds: int) -> bool:
    """Whether a two-minute play snapped at this period and clock uses half time."""
    return period <= 2 and game_clock_seconds <= TWO_MINUTE_WINDOW_SECONDS
