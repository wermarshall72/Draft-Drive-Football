"""Tired players (docs/strategy-proposal.md §7; four bars from
docs/card-energy-redesign-proposal.md §2).

Every player on both teams has four bars of energy at the start of every drive,
every half, and every overtime round. A snap costs the played card's lead
one bar (1½ under a Tires call, plan step 22E) and the lead of the call in force
a quarter of a bar, whatever the call (plan step 22H); every other player on each side gets half a bar back. Nobody drops below
the last bar. Each lost bar costs power by stamina:
power kept = 1 - bars lost x 0.5 x (1 - effective stamina), never below 10%, so a
50-stamina player keeps 75% / 50% / 25% at 3 / 2 / 1 bars.

Every bonus card played (a Challenge's own event included) gives every player on
both teams a bar back (``BONUS_CARD_TEAM_BARS``: nobody plays during the break),
and an energy card (Breather, Water Break, Second Wind) gives all eight players
of the team that played it its own bars on top; nobody goes over four bars.

Energy is rebuilt from match events like perk history (``football_perk_context``)
and cached; nothing is saved. Kicks, two-point tries, and snaps a Challenge
overturned neither cost energy nor count as rest. A 4th-down play of a team with
Go-For-It Coach (plan step 22F) costs its lead nothing, and so does a card
copy with a No-Tire Upgrade (plan step 22G): its lead loses nothing when it is
played, or on each rival snap while it is the call in force. A Wear Down head coach
(plan step 28) takes a full bar more from the lead of every rival play. With a Run It
Back coach (plan step 29) a play that is the same as the drive's last one costs its lead
nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from types import MappingProxyType
from typing import Mapping

from src.engine.football import FootballMatchState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballBonusCardAction,
    FootballCardEffect,
    FootballCardFamily,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_card_upgrades import no_tire_copy_ids
from src.engine.football_coaches import DEFENSIVE_POSITIONS, OFFENSIVE_POSITIONS
from src.engine.football_player_catalog import PLAYER_PERKS
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    BONUS_CARD_TEAM_BARS,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
)

# Energy is counted in bars.
FULL_BARS = 4.0
MIN_BARS = 1.0  # the last bar: nobody drops below it
OFFENSE_BAR_COST = 1.0  # a snap a player leads
DEFENSE_BAR_COST = 0.25  # the call's lead, each rival snap (every call)
REST_BARS = 0.5  # a snap your side runs without you
# A Tires call in force (plan step 22E): the play's lead loses this
# much more each snap (1½ bars), still never below the last bar.
TIRES_EXTRA_BARS = 0.5
BAR_POWER_STEP = 0.5  # each lost bar costs 0.5 x (1 - effective stamina) of power
MIN_POWER_KEPT = 0.10
TIRED_AT = 1.5  # 1½ bars or fewer: TIRED (orange)

# The AI shop's average drive (``average_drive_power``): six snaps that start fresh,
# each led by the same player with chance ``AVERAGE_LEAD_SHARE`` (one of four).
AVERAGE_DRIVE_SNAPS = 6
AVERAGE_LEAD_SHARE = 0.25

EnergyMap = Mapping[tuple[FootballTeamSide, FootballPosition], float]


def power_kept(bars: float, effective_stamina: float, floor: float | None = None) -> float:
    """The share of power a player keeps with ``bars`` of energy. ``floor`` is a
    coach power floor (Next Man Up / Deep Rotation, ``coach_power_floor``): the
    player keeps whichever is higher; without one, ``MIN_POWER_KEPT``."""
    lost = FULL_BARS - min(FULL_BARS, max(MIN_BARS, bars))
    stamina = min(1.0, max(0.0, effective_stamina))
    least = MIN_POWER_KEPT if floor is None else max(MIN_POWER_KEPT, floor)
    return max(least, 1.0 - lost * BAR_POWER_STEP * (1.0 - stamina))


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


def bonus_card_owners(state: FootballMatchState) -> Mapping[str, FootballTeamSide]:
    """Card copy id -> the team whose offensive deck owns it (a bonus card's team is
    its copy's owner, as in ``football_perk_context.used_bonus_copies``)."""
    owners: dict[str, FootballTeamSide] = {}
    for side in FootballTeamSide:
        deck = state.team_a_offense_deck if side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
        if deck is not None:
            owners.update((card.copy_id, side) for card in deck.owned)
    return owners


def _bonus_refill(event, energy: dict, owners: Mapping[str, FootballTeamSide]) -> None:
    """A bonus card's bars: +1 for all sixteen players (nobody plays during the
    break), and an energy card's own bars on top for all eight players of the
    team that played it; capped at four."""
    side = owners.get(event.card_copy_id, event.possession)
    extra = BONUS_CARD_CATALOG[event.action.value].offense_bars
    for owner in FootballTeamSide:
        gain = BONUS_CARD_TEAM_BARS + (extra if owner is side else 0)
        for position in FootballPosition:
            key = (owner, position)
            energy[key] = min(FULL_BARS, energy[key] + gain)


def free_fourth_down_sides(state: FootballMatchState) -> frozenset:
    """The teams whose 4th-down plays cost their lead nothing (Go-For-It Coach)."""
    from src.engine.football_enums import FootballCoachUpgradeKind

    return frozenset(
        side for side, upgrades in (
            (FootballTeamSide.TEAM_A, state.team_a_coach_upgrades),
            (FootballTeamSide.TEAM_B, state.team_b_coach_upgrades),
        )
        if any(upgrade.kind is FootballCoachUpgradeKind.FOURTH_DOWN_PLAY for upgrade in upgrades)
    )


def energy_perks(state: FootballMatchState) -> tuple:
    """The (side, position) of every Iron Man and of every Bruiser, then ``wear_down_sides``
    and the teams with a Run It Back coach."""
    slots = [
        (side, position, player.perks)
        for side, roster in ((FootballTeamSide.TEAM_A, state.team_a), (FootballTeamSide.TEAM_B, state.team_b))
        for position, player in roster.players.items()
    ]
    return tuple(
        frozenset((side, position) for side, position, kinds in slots if kind in kinds)
        for kind in (FootballPlayerPerkKind.IRON_MAN, FootballPlayerPerkKind.BRUISER)
    ) + (wear_down_sides(state), run_it_back_sides(state))


def run_it_back_sides(state: FootballMatchState) -> frozenset:
    """The teams whose repeated plays cost their lead nothing (Run It Back)."""
    from src.engine.football_enums import FootballCoachUpgradeKind

    return frozenset(
        side for side, upgrades in (
            (FootballTeamSide.TEAM_A, state.team_a_coach_upgrades),
            (FootballTeamSide.TEAM_B, state.team_b_coach_upgrades),
        )
        if any(upgrade.kind is FootballCoachUpgradeKind.REPEAT_PLAY_ENERGY for upgrade in upgrades)
    )

def wear_down_sides(state: FootballMatchState) -> tuple[tuple[FootballTeamSide, float], ...]:
    """Each defense whose Wear Down coach takes extra bars from every rival play's lead."""
    from src.engine.football_head_coaches import wear_down_bars

    return tuple(
        (side, bars) for side in FootballTeamSide if (bars := wear_down_bars(state, side))
    )


def _call_copy_after(event, call_copy: str | None) -> str | None:
    """The copy id of the call in force after ``event``: a new drive's call or a Hard
    rival's reset; else unchanged."""
    if isinstance(event.action, DefensiveSchemeAction):
        return event.card_copy_id
    if event.defense_reset is not None:
        return event.defense_reset[1]
    return call_copy


def _apply(
    event, energy: dict, drive_offense, previous_period, overturned, owners,
    pre_down: int = 1, free_fourth: frozenset = frozenset(),
    no_tire: frozenset = frozenset(), call_copy: str | None = None,
    perks: tuple = ((), (), (), ()), last_play: FootballCardFamily | None = None,
) -> tuple:
    """One event's effect on everyone's bars; returns (drive offense, period, the
    call in force's copy id after it, the drive's last play). ``last_play`` is the play
    the drive's previous snap was, for Run It Back. ``pre_down`` is the down before the event
    (the previous event's); a 4th-down play of a team in ``free_fourth`` costs its
    lead nothing; so does a played copy in ``no_tire`` (No-Tire
    Upgrade), and the call in force (``call_copy``) in ``no_tire`` costs its
    lead nothing. ``perks`` is ``energy_perks``: an Iron Man leading the play loses
    nothing, a Bruiser leading the call takes its extra bars from the play's lead, and a
    Wear Down head coach takes its own from every rival lead."""
    action_period = previous_period if previous_period is not None else event.period
    result = event.play_result
    if isinstance(event.action, FootballBonusCardAction):
        _bonus_refill(event, energy, owners)
    elif isinstance(event.action, DefensiveSchemeAction):
        drive_offense = event.possession
        last_play = None
        energy.update(_FULL)  # every drive starts fresh
    elif (
        isinstance(event.action, OffensivePlayAction)
        and result is not None
        and not result.conversion_attempt
        and event.sequence not in overturned
        and drive_offense is not None
    ):
        defense = _opponent(drive_offense)
        played = OFFENSIVE_PLAY_CATALOG[result.offensive_play.value].lead
        scheme = result.defensive_scheme
        called = DEFENSIVE_SCHEME_CATALOG[scheme.value].lead if scheme else None
        defense_cost = DEFENSE_BAR_COST
        offense_cost = OFFENSE_BAR_COST + (
            TIRES_EXTRA_BARS
            if scheme is not None
            and DEFENSIVE_SCHEME_CATALOG[scheme.value].effect is FootballCardEffect.TIRES
            else 0.0
        )
        iron_men, bruisers, wear_down, run_it_back = perks
        offense_cost += sum(bars for side, bars in wear_down if side is defense)
        if (defense, called) in bruisers:
            offense_cost += PLAYER_PERKS[FootballPlayerPerkKind.BRUISER].value("bars")
        if (drive_offense, played) in iron_men:
            offense_cost = 0.0
        if pre_down == 4 and drive_offense in free_fourth:
            offense_cost = 0.0  # Go-For-It Coach (plan step 22F)
        family = OFFENSIVE_PLAY_CATALOG[result.offensive_play.value].family
        if drive_offense in run_it_back and family is last_play:
            offense_cost = 0.0  # Run It Back (plan step 29)
        last_play = family
        if event.card_copy_id is not None and event.card_copy_id in no_tire:
            offense_cost = 0.0  # the played copy's No-Tire Upgrade (plan step 22G)
        if call_copy is not None and call_copy in no_tire:
            defense_cost = 0.0  # the call in force's No-Tire Upgrade
        for side, positions, in_play, cost in (
            (drive_offense, OFFENSIVE_POSITIONS, played, offense_cost),
            (defense, DEFENSIVE_POSITIONS, called, defense_cost),
        ):
            for position in positions:
                key = (side, position)
                if position is in_play:
                    energy[key] = max(MIN_BARS, energy[key] - cost)
                else:
                    energy[key] = min(FULL_BARS, energy[key] + REST_BARS)
    if event.period > action_period:
        # The half (or an overtime round) ended on this event: everyone is fresh.
        energy.update(_FULL)
    return drive_offense, event.period, _call_copy_after(event, call_copy), last_play


def _rebuild(state: FootballMatchState, history: list | None = None) -> EnergyMap:
    energy = dict(_FULL)
    events = state.match_events
    overturned = {sequence for event in events for sequence in event.reverses_event_sequences}
    owners = bonus_card_owners(state)
    free_fourth = free_fourth_down_sides(state)
    no_tire = no_tire_copy_ids(state)
    perks = energy_perks(state)
    drive_offense: FootballTeamSide | None = None
    previous_period: int | None = None
    call_copy: str | None = None
    last_play: FootballCardFamily | None = None
    pre_down = 1
    for event in events:
        if history is not None:
            history.append(MappingProxyType(dict(energy)))
        drive_offense, previous_period, call_copy, last_play = _apply(
            event, energy, drive_offense, previous_period, overturned, owners, pre_down, free_fourth,
            no_tire, call_copy, perks, last_play,
        )
        pre_down = event.down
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
    call_copy: str | None = None  # the call in force's copy id
    last_play: FootballCardFamily | None = None  # the drive's last play


# (id of a history's last event, Go-For-It sides, No-Tire copies, energy perks) -> its entry. Histories share
# event objects, so a history one event longer than a cached one is updated from it
# in one step (unless the new event reverses earlier snaps, which needs a full
# rebuild).
_CACHE: dict[tuple, _Entry] = {}
_CACHE_SIZE = 256


def _entry(state: FootballMatchState) -> _Entry:
    events = state.match_events
    if not events:
        energy = MappingProxyType(dict(_FULL))
        return _Entry(events, energy, _split(energy), None, None)
    free_fourth = free_fourth_down_sides(state)
    no_tire = no_tire_copy_ids(state)
    perks = energy_perks(state)
    cached = _CACHE.get((id(events[-1]), free_fourth, no_tire, perks))
    if cached is not None and cached.events is events:
        return cached
    if cached is not None and len(cached.events) == len(events) and cached.events[-1] is events[-1]:
        return cached
    previous = _CACHE.get((id(events[-2]), free_fourth, no_tire, perks)) if len(events) > 1 else None
    last = events[-1]
    if (
        previous is not None
        and len(previous.events) == len(events) - 1
        and previous.events[-1] is events[-2]
        and not last.reverses_event_sequences
    ):
        energy = dict(previous.energy)
        # Reversals only point back, so nothing earlier can overturn the new event.
        drive_offense, period, call_copy, last_play = _apply(
            last, energy, previous.drive_offense, previous.period, frozenset(), bonus_card_owners(state),
            events[-2].down, free_fourth, no_tire, previous.call_copy, perks, previous.last_play,
        )
        frozen = MappingProxyType(energy)
        entry = _Entry(events, frozen, _split(frozen), drive_offense, period, call_copy, last_play)
    else:
        history_energy = dict(_FULL)
        overturned = {sequence for event in events for sequence in event.reverses_event_sequences}
        owners = bonus_card_owners(state)
        drive_offense, period, call_copy, last_play = None, None, None, None
        pre_down = 1
        for event in events:
            drive_offense, period, call_copy, last_play = _apply(
                event, history_energy, drive_offense, period, overturned, owners, pre_down, free_fourth,
                no_tire, call_copy, perks, last_play,
            )
            pre_down = event.down
        frozen = MappingProxyType(history_energy)
        entry = _Entry(events, frozen, _split(frozen), drive_offense, period, call_copy, last_play)
    if len(_CACHE) >= _CACHE_SIZE:
        _CACHE.clear()
    _CACHE[(id(last), free_fourth, no_tire, perks)] = entry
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
    from src.engine.football_rules import coach_stamina_bonus, effective_player_stamina

    roster = state.team_a if side is FootballTeamSide.TEAM_A else state.team_b
    upgrades = state.team_a_coach_upgrades if side is FootballTeamSide.TEAM_A else state.team_b_coach_upgrades
    bonus = coach_stamina_bonus(upgrades, offense=position in OFFENSIVE_POSITIONS)
    return effective_player_stamina(roster.players[position], bonus)


def player_power_kept(state: FootballMatchState, side: FootballTeamSide, position: FootballPosition) -> float:
    """The share of power a player keeps right now (with their side's coach power floor)."""
    from src.engine.football_rules import coach_power_floor

    upgrades = state.team_a_coach_upgrades if side is FootballTeamSide.TEAM_A else state.team_b_coach_upgrades
    floor = coach_power_floor(upgrades, offense=position in OFFENSIVE_POSITIONS)
    return power_kept(team_energy(state, side)[position], effective_stamina(state, side, position), floor)


def _step(odds: dict[float, float], share: float, cost: float) -> dict[float, float]:
    """The odds of each energy level after one more snap."""
    after: dict[float, float] = {}
    for bars, chance in odds.items():
        for level, part in (
            (max(MIN_BARS, bars - cost), share), (min(FULL_BARS, bars + REST_BARS), 1.0 - share),
        ):
            after[level] = after.get(level, 0.0) + chance * part
    return after


@lru_cache(maxsize=4096)
def drive_bar_odds(
    share: float = AVERAGE_LEAD_SHARE, cost: float = OFFENSE_BAR_COST,
    snaps: int = AVERAGE_DRIVE_SNAPS, start: float = FULL_BARS,
) -> tuple[tuple[tuple[float, float], ...], ...]:
    """(bars, chance) pairs just before each of ``snaps`` snaps for a player who leads
    each one with chance ``share``, losing ``cost`` when they do."""
    odds = {start: 1.0}
    found = []
    for _ in range(snaps):
        found.append(tuple(odds.items()))
        odds = _step(odds, share, cost)
    return tuple(found)


@lru_cache(maxsize=4096)
def average_drive_bars(
    share: float = AVERAGE_LEAD_SHARE, cost: float = OFFENSE_BAR_COST,
) -> float:
    """The bars such a player has on average when they lead a snap."""
    levels = drive_bar_odds(share, cost)
    return sum(bars * chance for odds in levels for bars, chance in odds) / len(levels)


@lru_cache(maxsize=4096)
def average_drive_power(
    effective_stamina: float, snaps: int = AVERAGE_DRIVE_SNAPS, floor: float | None = None,
    share: float = AVERAGE_LEAD_SHARE, start: float = FULL_BARS,
) -> float:
    """The AI shop's simple model: the average share of power a player keeps on the
    snaps they lead in a drive (``floor``: a coach power floor)."""
    levels = drive_bar_odds(share, snaps=snaps, start=start)
    return sum(
        power_kept(bars, effective_stamina, floor) * chance for odds in levels for bars, chance in odds
    ) / len(levels)


@lru_cache(maxsize=1024)
def average_call_power(effective_stamina: float, floor: float | None = None) -> float:
    """The same for a call's lead, who gives up a little on every snap of the drive."""
    return sum(
        power_kept(max(MIN_BARS, FULL_BARS - snap * DEFENSE_BAR_COST), effective_stamina, floor)
        for snap in range(AVERAGE_DRIVE_SNAPS)
    ) / AVERAGE_DRIVE_SNAPS


def restored_drive_power(
    effective_stamina: float, bars_lost: float, bars: float, snaps: int = AVERAGE_DRIVE_SNAPS // 2,
    floor: float | None = None,
) -> float:
    """The AI shop's value of bars given back mid-drive: the average power kept
    gained over the next ``snaps`` when a player ``bars_lost`` down gets ``bars``
    back now (capped at four)."""
    base = FULL_BARS - bars_lost
    return (
        average_drive_power(effective_stamina, snaps, floor, start=min(FULL_BARS, base + bars))
        - average_drive_power(effective_stamina, snaps, floor, start=base)
    )
