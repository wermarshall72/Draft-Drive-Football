"""Tired players (docs/strategy-proposal.md §7; four bars from
docs/card-energy-redesign-proposal.md §2).

Every player on both teams has four bars of energy at the start of every drive,
every half, and every overtime period. A snap costs the played card's two
contributors one bar and the two defenders of the call in force half a bar (a
quarter on the six basic calls); every other player on each side gets half a bar
back. Nobody drops below the last bar. Each lost bar costs power by stamina:
power kept = 1 - bars lost x 0.5 x (1 - effective stamina), never below 10%, so a
50-stamina player keeps 75% / 50% / 25% at 3 / 2 / 1 bars.

Energy is rebuilt from match events like perk history (``football_perk_context``)
and cached; nothing is saved. Kicks, two-point tries, bonus cards, and snaps a
Challenge overturned neither cost energy nor count as rest.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from src.engine.football import (
    DefensiveSchemeAction,
    FootballMatchState,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_coaches import DEFENSIVE_POSITIONS, OFFENSIVE_POSITIONS
from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    STARTING_DEFENSIVE_ACTIONS,
)

# Energy is counted in bars.
FULL_BARS = 4.0
MIN_BARS = 1.0  # the last bar: nobody drops below it
OFFENSE_BAR_COST = 1.0  # a snap a contributor plays
DEFENSE_BAR_COST = 0.5  # the call's defenders, each rival snap
BASIC_DEFENSE_BAR_COST = 0.25  # ...on the six basic calls of the opening playbook
REST_BARS = 0.5  # a snap your side runs without you
BAR_POWER_STEP = 0.5  # each lost bar costs 0.5 x (1 - effective stamina) of power
MIN_POWER_KEPT = 0.10
TIRED_AT = 1.5  # 1½ bars or fewer: TIRED (orange)
BASIC_DEFENSE_CALLS = frozenset(STARTING_DEFENSIVE_ACTIONS)

# The AI shop's average drive (``average_drive_power``): a player called on every
# other snap of a six-snap drive that starts fresh.
AVERAGE_DRIVE_SNAPS = 6

EnergyMap = Mapping[tuple[FootballTeamSide, FootballPosition], float]


def power_kept(bars: float, effective_stamina: float) -> float:
    """The share of power a player keeps with ``bars`` of energy."""
    lost = FULL_BARS - min(FULL_BARS, max(MIN_BARS, bars))
    stamina = min(1.0, max(0.0, effective_stamina))
    return max(MIN_POWER_KEPT, 1.0 - lost * BAR_POWER_STEP * (1.0 - stamina))


def bars_lost(bars: float) -> float:
    return FULL_BARS - bars


def is_fresh(bars: float) -> bool:
    return bars >= FULL_BARS


def is_tired(bars: float) -> bool:
    return bars <= TIRED_AT


def energy_label(bars: float) -> str:
    """FRESH at full, TIRED at 1½ bars or fewer, else no label."""
    if is_fresh(bars):
        return "FRESH"
    if is_tired(bars):
        return "TIRED"
    return ""


def bars_text(bars: float) -> str:
    """'4 bars', '2½ bars', '1 bar'."""
    whole = int(bars)
    half = "½" if bars - whole >= 0.25 else ""
    unit = "bar" if bars == 1 else "bars"
    return f"{whole}{half} {unit}"


def _opponent(side: FootballTeamSide) -> FootballTeamSide:
    return FootballTeamSide.TEAM_B if side is FootballTeamSide.TEAM_A else FootballTeamSide.TEAM_A


def energy_before_events(state: FootballMatchState) -> tuple[EnergyMap, ...]:
    """Everyone's bars just before each event, then after the last one (one more
    entry than there are events). For measurement and replays of a whole match."""
    history: list[EnergyMap] = []
    _rebuild(state, history)
    return tuple(history)


_FULL = {(side, position): FULL_BARS for side in FootballTeamSide for position in FootballPosition}


def _apply(event, energy: dict, drive_offense, previous_period, overturned) -> tuple:
    """One event's effect on everyone's bars; returns (drive offense, period)."""
    action_period = previous_period if previous_period is not None else event.period
    result = event.play_result
    if isinstance(event.action, DefensiveSchemeAction):
        drive_offense = event.possession
        energy.update(_FULL)  # every drive starts fresh
    elif (
        isinstance(event.action, OffensivePlayAction)
        and result is not None
        and not result.conversion_attempt
        and event.sequence not in overturned
        and drive_offense is not None
    ):
        defense = _opponent(drive_offense)
        played = OFFENSIVE_PLAY_CATALOG[result.offensive_play.value].contributors
        scheme = result.defensive_scheme
        called = DEFENSIVE_SCHEME_CATALOG[scheme.value].contributors if scheme else ()
        defense_cost = BASIC_DEFENSE_BAR_COST if scheme in BASIC_DEFENSE_CALLS else DEFENSE_BAR_COST
        for side, positions, in_play, cost in (
            (drive_offense, OFFENSIVE_POSITIONS, played, OFFENSE_BAR_COST),
            (defense, DEFENSIVE_POSITIONS, called, defense_cost),
        ):
            for position in positions:
                key = (side, position)
                if position in in_play:
                    energy[key] = max(MIN_BARS, energy[key] - cost)
                else:
                    energy[key] = min(FULL_BARS, energy[key] + REST_BARS)
    if event.period > action_period:
        # The half (or an overtime period) ended on this event: everyone is fresh.
        energy.update(_FULL)
    return drive_offense, event.period


def _rebuild(state: FootballMatchState, history: list | None = None) -> EnergyMap:
    energy = dict(_FULL)
    events = state.match_events
    overturned = {sequence for event in events for sequence in event.reverses_event_sequences}
    drive_offense: FootballTeamSide | None = None
    previous_period: int | None = None
    for event in events:
        if history is not None:
            history.append(MappingProxyType(dict(energy)))
        drive_offense, previous_period = _apply(event, energy, drive_offense, previous_period, overturned)
    final = MappingProxyType(energy)
    if history is not None:
        history.append(final)
    return final


@dataclass(frozen=True)
class _Entry:
    events: tuple
    energy: EnergyMap
    sides: dict  # side -> MappingProxyType of position -> bars
    drive_offense: FootballTeamSide | None
    period: int | None


# id of a history's last event -> its entry. Histories share event objects, so a
# history one event longer than a cached one is updated from it in one step (unless
# the new event reverses earlier snaps, which needs a full rebuild).
_CACHE: dict[int, _Entry] = {}
_CACHE_SIZE = 256


def _entry(state: FootballMatchState) -> _Entry:
    events = state.match_events
    if not events:
        energy = MappingProxyType(dict(_FULL))
        return _Entry(events, energy, _split(energy), None, None)
    cached = _CACHE.get(id(events[-1]))
    if cached is not None and cached.events is events:
        return cached
    if cached is not None and len(cached.events) == len(events) and cached.events[-1] is events[-1]:
        return cached
    previous = _CACHE.get(id(events[-2])) if len(events) > 1 else None
    last = events[-1]
    if (
        previous is not None
        and len(previous.events) == len(events) - 1
        and previous.events[-1] is events[-2]
        and not last.reverses_event_sequences
    ):
        energy = dict(previous.energy)
        # Reversals only point back, so nothing earlier can overturn the new event.
        drive_offense, period = _apply(last, energy, previous.drive_offense, previous.period, frozenset())
        frozen = MappingProxyType(energy)
        entry = _Entry(events, frozen, _split(frozen), drive_offense, period)
    else:
        history_energy = dict(_FULL)
        overturned = {sequence for event in events for sequence in event.reverses_event_sequences}
        drive_offense, period = None, None
        for event in events:
            drive_offense, period = _apply(event, history_energy, drive_offense, period, overturned)
        frozen = MappingProxyType(history_energy)
        entry = _Entry(events, frozen, _split(frozen), drive_offense, period)
    if len(_CACHE) >= _CACHE_SIZE:
        _CACHE.clear()
    _CACHE[id(last)] = entry
    return entry


def _split(energy: EnergyMap) -> dict:
    return {
        side: MappingProxyType({
            position: value for (owner, position), value in energy.items() if owner is side
        })
        for side in FootballTeamSide
    }


def match_energy(state: FootballMatchState) -> EnergyMap:
    """Every player's bars after the state's events, keyed by (side, position)."""
    return _entry(state).energy


def team_energy(state: FootballMatchState, side: FootballTeamSide) -> Mapping[FootballPosition, float]:
    """One team's bars by position (read-only)."""
    return _entry(state).sides[side]


def effective_stamina(state: FootballMatchState, side: FootballTeamSide, position: FootballPosition) -> float:
    """A player's stamina with their team's coach stamina upgrades (capped)."""
    # Imported here: the simulator imports this module.
    from src.engine.football_simulator import coach_stamina_bonus, effective_player_stamina

    roster = state.team_a if side is FootballTeamSide.TEAM_A else state.team_b
    upgrades = state.team_a_coach_upgrades if side is FootballTeamSide.TEAM_A else state.team_b_coach_upgrades
    bonus = coach_stamina_bonus(upgrades, offense=position in OFFENSIVE_POSITIONS)
    return effective_player_stamina(roster.players[position], bonus)


def player_power_kept(state: FootballMatchState, side: FootballTeamSide, position: FootballPosition) -> float:
    """The share of power a player keeps right now."""
    return power_kept(team_energy(state, side)[position], effective_stamina(state, side, position))


def average_drive_power(effective_stamina: float, snaps: int = AVERAGE_DRIVE_SNAPS) -> float:
    """The AI shop's simple model: the average power kept at the snaps a player is
    called when used on every other snap of a drive that starts fresh."""
    bars = FULL_BARS
    kept: list[float] = []
    for snap in range(snaps):
        if snap % 2 == 0:
            kept.append(power_kept(bars, effective_stamina))
            bars = max(MIN_BARS, bars - OFFENSE_BAR_COST)
        else:
            bars = min(FULL_BARS, bars + REST_BARS)
    return sum(kept) / len(kept)
