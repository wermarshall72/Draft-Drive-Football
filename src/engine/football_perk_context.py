"""Pure per-team player-perk history rebuilt from a match's recorded events.

Nothing here is stored on the simulator: drive, half, and game history (snap
index, families used, uses spent, first downs) is derived from
``FootballMatchState.match_events`` every time it is needed, so a restored save
continues exactly like an uninterrupted match.

Rules this module encodes (see docs/player-perks-proposal.md §2):

* A drive starts at its defensive-scheme event and lasts until the next one.
  A two-point try belongs to its scoring drive. Halftime ends the drive.
* Halves are period 1, period 2, and overtime (all OT periods together).
* An event's own half is the period *before* it (its recorded snapshot is the
  state after it, which can already be the next period).
* Uses count every event, including plays later reversed by a Challenge
  (perk uses are never refunded). Bonus-card uses
  (``used_bonus_copies``: each copy once per half) count the same way, and a
  Challenge's own event is a use. Football history
  (snap index, previous snap, families used, first downs) ignores reversed
  plays, because the Challenge restored the football state.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache, wraps

from src.engine.football import FootballMatchEvent, FootballMatchState, FootballPerkActivation
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCardEffect,
    FootballCardFamily,
    FootballPerkDecision,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTeamSide,
    OFFENSIVE_PLAY_FAMILIES,
    OffensivePlayAction,
    PASS_FAMILIES,
    RUN_FAMILIES,
)
from src.engine.football_player_catalog import (
    FootballPlayerPerk,
    player_type_for_id,
)

GOAL_LINE_YARDS = 100.0
FIRST_DOWN_YARDS = 10.0
# The families each skill position contributes to (Checkdown's and Momentum's "RB play").
RB_FAMILIES = frozenset((
    FootballCardFamily.TOSS_RUN, FootballCardFamily.INSIDE_RUN, FootballCardFamily.SCREEN_PASS,
))


def half_of(period: int) -> int:
    """The half a period belongs to: 1, 2, then each overtime round (period 3,
    4, ...) is its own half, so per-half uses refresh every round."""
    return period


def opponent(side: FootballTeamSide) -> FootballTeamSide:
    return FootballTeamSide.TEAM_B if side is FootballTeamSide.TEAM_A else FootballTeamSide.TEAM_A


def team_perks(
    state: FootballMatchState, side: FootballTeamSide
) -> dict[FootballPlayerPerkKind, tuple[FootballPosition, FootballPlayerPerk]]:
    """The perks a team's roster carries, keyed by kind, with each owner's position."""
    roster = state.team_a if side is FootballTeamSide.TEAM_A else state.team_b
    return dict(_roster_perks(tuple(
        (position, player.player_type_id) for position, player in roster.players.items()
    )))


def _events_memo(maxsize: int):
    """Like ``lru_cache`` for a function of a match's events tuple and hashable
    arguments, but keyed on the tuple's identity: hashing it would re-hash every
    event on every call. A cached tuple is kept alive, so its id stays unique."""
    def decorate(function):
        cache: dict = {}

        @wraps(function)
        def memo(events, *args):
            key = (id(events), *args)
            hit = cache.get(key)
            if hit is not None and hit[0] is events:
                return hit[1]
            result = function(events, *args)
            if len(cache) >= maxsize:
                del cache[next(iter(cache))]
            cache[key] = (events, result)
            return result

        return memo

    return decorate


@lru_cache(maxsize=256)
def _roster_perks(
    slots: tuple[tuple[FootballPosition, str | None], ...],
) -> tuple[tuple[FootballPlayerPerkKind, tuple[FootballPosition, FootballPlayerPerk]], ...]:
    found = []
    for position, type_id in slots:
        if type_id is None:
            continue
        perk = player_type_for_id(type_id).perk
        if perk is not None:
            found.append((perk.kind, (position, perk)))
    return tuple(found)


@dataclass(frozen=True)
class FootballSnapRecord:
    """One regular offensive snap (not a two-point try), with its pre-snap situation."""

    index: int  # 0-based event index
    team: FootballTeamSide
    play: OffensivePlayAction
    family: FootballCardFamily
    scheme: DefensiveSchemeAction | None
    down: int
    yards_to_go: float
    field_position: float
    period: int
    clock: int
    yards: float
    incomplete: bool
    turnover: bool
    touchdown: bool
    first_down: bool
    reversed: bool
    drive: int

    @property
    def completed_pass(self) -> bool:
        return (
            self.family in PASS_FAMILIES
            and not self.incomplete
            and not self.turnover
        )


@dataclass(frozen=True)
class FootballPerkHistory:
    """Everything perks need to know about the match so far, for both teams."""

    snaps: tuple[FootballSnapRecord, ...]
    # (event index, pre-event half, drive index, activation) for every activation.
    activations: tuple[tuple[int, int, int, FootballPerkActivation], ...]
    current_drive: int
    current_half: int

    def drive_snaps(self, team: FootballTeamSide) -> tuple[FootballSnapRecord, ...]:
        """The team's non-reversed snaps in the current drive."""
        return tuple(
            snap for snap in self.snaps
            if snap.drive == self.current_drive and snap.team is team and not snap.reversed
        )

    def used(
        self, kind: FootballPlayerPerkKind, team: FootballTeamSide, scope: str
    ) -> bool:
        """Has ``team`` triggered ``kind`` this 'drive', 'half', or 'game'?"""
        for _index, half, drive, activation in self.activations:
            if activation.kind is not kind or activation.team is not team or activation.applied:
                continue
            if scope == "game":
                return True
            if scope == "half" and half == self.current_half:
                return True
            if scope == "drive" and drive == self.current_drive:
                return True
        return False

    def first_downs(self, team: FootballTeamSide, families: frozenset[FootballCardFamily]) -> int:
        """``team``'s non-reversed snaps this game in ``families`` that earned a
        first down or a touchdown (Momentum). Two-point tries are not snaps."""
        return sum(
            1 for snap in self.snaps
            if snap.team is team and snap.family in families and not snap.reversed
            and (snap.first_down or snap.touchdown)
        )

    def touchdowns(self, team: FootballTeamSide, position: FootballPosition) -> int:
        """``team``'s non-reversed snaps this game that scored a touchdown with
        ``position`` among the play's contributors (Hot Hand). Two-point tries
        are not snaps; a turnover returned for a score is the other team's."""
        from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG

        return sum(
            1 for snap in self.snaps
            if snap.team is team and snap.touchdown and not snap.reversed
            and position in OFFENSIVE_PLAY_CATALOG[snap.play.value].contributors
        )


def perk_history(state: FootballMatchState) -> FootballPerkHistory:
    return _history(state.match_events, state.awaited_action, state.period)


def _add_event(
    events: tuple[FootballMatchEvent, ...],
    index: int,
    reversed_sequences: set[int],
    snaps: list[FootballSnapRecord],
    activations: list[tuple[int, int, int, FootballPerkActivation]],
    drive: int,
    scheme: DefensiveSchemeAction | None,
) -> tuple[int, DefensiveSchemeAction | None]:
    """Record ``events[index]``; returns the (drive, defense call) after it."""
    event = events[index]
    previous = events[index - 1] if index else None
    pre_period = previous.period if previous is not None else 1
    if isinstance(event.action, DefensiveSchemeAction):
        drive += 1
        scheme = event.action
    result = event.play_result
    if result is not None and previous is not None and not result.conversion_attempt:
        family = OFFENSIVE_PLAY_FAMILIES[result.offensive_play]
        team = previous.possession
        line_to_gain = max(0.1, min(
            previous.yards_to_go, GOAL_LINE_YARDS - previous.offense_field_position,
        ))
        touchdown = bool(event.points_scored) and event.scoring_team is team and not result.turnover
        first_down = (
            not result.incomplete
            and not result.turnover
            and not touchdown
            and result.yards_gained >= line_to_gain
        )
        snaps.append(FootballSnapRecord(
            index=index,
            team=team,
            play=result.offensive_play,
            family=family,
            scheme=result.defensive_scheme or scheme,
            down=previous.down,
            yards_to_go=previous.yards_to_go,
            field_position=previous.offense_field_position,
            period=pre_period,
            clock=previous.game_clock_seconds,
            yards=result.yards_gained,
            incomplete=result.incomplete,
            turnover=result.turnover,
            touchdown=touchdown,
            first_down=first_down,
            reversed=event.sequence in reversed_sequences,
            drive=drive,
        ))
    if event.action is FootballPerkDecision.GREEN_DOG_SWAP and event.card_id:
        scheme = DefensiveSchemeAction(event.card_id)
    if event.defense_reset is not None:
        scheme = DefensiveSchemeAction(event.defense_reset[0])
    for activation in event.perk_activations:
        activations.append((index, half_of(pre_period), max(drive, 0), activation))
    return drive, scheme


# id(a history's last event) -> (history, snaps, activations, drive, call). Histories
# share event objects, so one event more than a cached history is one step (unless
# that event reverses earlier snaps, which needs a full rebuild).
_RECORDS: dict[int, tuple] = {}


def _records(events: tuple[FootballMatchEvent, ...]) -> tuple:
    if not events:
        return events, (), (), -1, None
    last = events[-1]
    cached = _RECORDS.get(id(last))
    if cached is not None and cached[0] is events:
        return cached
    previous = _RECORDS.get(id(events[-2])) if len(events) > 1 else None
    if (
        previous is not None
        and len(previous[0]) == len(events) - 1
        and previous[0][-1] is events[-2]
        # The rest of the prefix too: compared by identity first, so this is cheap.
        and previous[0] == events[:-1]
        and not last.reverses_event_sequences
    ):
        _, old_snaps, old_activations, drive, scheme = previous
        snaps: list[FootballSnapRecord] = []
        activations: list[tuple[int, int, int, FootballPerkActivation]] = []
        drive, scheme = _add_event(events, len(events) - 1, set(), snaps, activations, drive, scheme)
        entry = (events, old_snaps + tuple(snaps), old_activations + tuple(activations), drive, scheme)
    else:
        reversed_sequences = {
            sequence for event in events for sequence in event.reverses_event_sequences
        }
        snaps, activations, drive, scheme = [], [], -1, None
        for index in range(len(events)):
            drive, scheme = _add_event(
                events, index, reversed_sequences, snaps, activations, drive, scheme,
            )
        entry = (events, tuple(snaps), tuple(activations), drive, scheme)
    if len(_RECORDS) >= 256:
        _RECORDS.clear()
    _RECORDS[id(last)] = entry
    return entry


@_events_memo(maxsize=64)
def _history(
    events: tuple[FootballMatchEvent, ...],
    awaited: FootballAwaitedAction | None,
    period: int,
) -> FootballPerkHistory:
    _, snaps, activations, drive, _ = _records(events)
    current_drive = max(drive, 0)
    if awaited is FootballAwaitedAction.DEFENSIVE_SCHEME:
        # A new drive is about to start: nothing in it has happened yet.
        current_drive = drive + 1
    return FootballPerkHistory(
        snaps=snaps,
        activations=activations,
        current_drive=current_drive,
        current_half=half_of(period),
    )



def used_bonus_copies(state: FootballMatchState, side: FootballTeamSide) -> frozenset[str]:
    """Copy ids of the bonus cards ``side`` has played this half (each copy is once per half).

    A play's team is the owner of its card copy (a Challenge can come while
    the rival has the ball). Every bonus event counts: a Challenge's own event,
    and a bonus card played before a play that a Challenge later reversed.
    """
    deck = state.team_a_offense_deck if side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
    owned = frozenset(card.copy_id for card in deck.owned) if deck is not None else frozenset()
    return _used_bonus_copies(state.match_events, owned, half_of(state.period))


@_events_memo(maxsize=64)
def _used_bonus_copies(
    events: tuple[FootballMatchEvent, ...],
    owned_copy_ids: frozenset[str],
    half: int,
) -> frozenset[str]:
    used = set()
    for index, event in enumerate(events):
        if not isinstance(event.action, FootballBonusCardAction):
            continue
        if event.card_copy_id not in owned_copy_ids:
            continue
        pre_period = events[index - 1].period if index else 1
        if half_of(pre_period) == half:
            used.add(event.card_copy_id)
    return frozenset(used)


# Perks whose firing depends on the defense's active call (its family or which
# defensive players contribute). The defense's call is secret from the offense, so
# these never feed the offense's blind estimate, preview notes, or what the
# offense is shown. Offensive kinds depend on the rival's call; defensive kinds
# on their owner's own call. Screen Wall and Captain's Adjustment depend on the
# call only for their standing (``applied``) effect, not for their trigger.
OFFENSE_SCHEME_KEYED_PERKS = frozenset((
    FootballPlayerPerkKind.SCREEN_WALL,
))
# Fresh Legs, Inspire, and Sideline Help depend on which defenders the call uses
# (and Fresh Legs and Inspire on those defenders' energy, which past calls set).
DEFENSE_SCHEME_KEYED_PERKS = frozenset((
    FootballPlayerPerkKind.FRESH_LEGS,
    FootballPlayerPerkKind.EDGE_SET,
    FootballPlayerPerkKind.CONTAIN,
    FootballPlayerPerkKind.STUNT_SACK,
    FootballPlayerPerkKind.FIT_AND_SHED,
    FootballPlayerPerkKind.CAPTAINS_ADJUSTMENT,
    FootballPlayerPerkKind.SIDELINE_HELP,
    FootballPlayerPerkKind.NICKEL_LOCK,
    FootballPlayerPerkKind.BRACKET,
    FootballPlayerPerkKind.DEEP_LOCK,
    FootballPlayerPerkKind.INSPIRE,
    FootballPlayerPerkKind.SAFETY_BLITZ,
    FootballPlayerPerkKind.DOWNHILL_FILL,
    FootballPlayerPerkKind.TIP_DRILL,
))
_APPLIED_ONLY_SCHEME_KEYED = frozenset((
    FootballPlayerPerkKind.SCREEN_WALL,
    FootballPlayerPerkKind.CAPTAINS_ADJUSTMENT,
))


def scheme_keyed_defense(activation: FootballPerkActivation) -> FootballTeamSide | None:
    """The team whose secret defense call this activation depends on, or None."""
    if activation.kind in _APPLIED_ONLY_SCHEME_KEYED and not activation.applied:
        return None
    if activation.kind in OFFENSE_SCHEME_KEYED_PERKS:
        return opponent(activation.team)
    if activation.kind in DEFENSE_SCHEME_KEYED_PERKS:
        return activation.team
    return None


def scheme_keyed_card_effect(effect: FootballCardEffect | None) -> bool:
    """Whether a card effect's firing would reveal the defense's secret call (plan
    step 22D): every defense-call effect (strong early, 3rd down). Like the
    scheme-keyed perks, they work at resolution but nothing about them (a tag, a
    callout, strip text, a Play Log line, a replay, a tooltip hint, YDS LIVE) is
    ever shown to the offense; they add no perk activation at all. Play effects
    depend only on what both sides know, so they are never keyed."""
    from src.engine.football_card_effects import SCHEME_KEYED_CARD_EFFECTS

    return effect in SCHEME_KEYED_CARD_EFFECTS


def scheme_family(scheme: DefensiveSchemeAction) -> FootballCardFamily:
    return DEFENSIVE_SCHEME_FAMILIES[scheme]


@dataclass(frozen=True)
class FootballPerkEstimateInputs:
    """Player-perk changes to one play's estimate, all computed before the roll.

    ``power`` maps (side, position) to flat power added before fatigue, where
    side is "offense" or "defense". ``counter`` overrides whether the scheme
    counters the play (None keeps the family rule). ``activations`` lists the
    perks that shaped the estimate, in order, for previews and event records.
    """

    power: tuple[tuple[str, FootballPosition, float], ...] = ()
    counter: bool | None = None
    yards: float = 0.0
    incomplete: float = 0.0
    interception: float = 0.0
    activations: tuple[FootballPerkActivation, ...] = ()

    def power_delta(self, side: str, position: FootballPosition) -> float:
        return sum(amount for owner, slot, amount in self.power if owner == side and slot is position)


NO_PERK_INPUTS = FootballPerkEstimateInputs()


def estimate_perk_inputs(
    state: FootballMatchState,
    offense_side: FootballTeamSide,
    play: OffensivePlayAction,
    scheme: DefensiveSchemeAction,
    *,
    is_conversion: bool = False,
    history: FootballPerkHistory | None = None,
    rested_defense: bool = False,
) -> FootballPerkEstimateInputs:
    """The estimate-phase perks (power, counter, yards, odds) for a snap in ``state``.

    Perks ignore two-point tries. ``rested_defense`` treats the defenders as fresh
    for the energy perks (Fresh Legs, Inspire), as the blind estimate does: their
    real energy would reveal past calls.
    """
    from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
    from src.engine.football_fatigue import FULL_BARS, match_energy

    offense_perks = team_perks(state, offense_side)
    defense_side = opponent(offense_side)
    defense_perks = team_perks(state, defense_side)
    if is_conversion or (not offense_perks and not defense_perks):
        return NO_PERK_INPUTS
    K = FootballPlayerPerkKind
    history = history or perk_history(state)
    family = OFFENSIVE_PLAY_FAMILIES[play]
    defense_family = DEFENSIVE_SCHEME_FAMILIES[scheme]
    offense_slots = OFFENSIVE_PLAY_CATALOG[play.value].contributors
    defense_slots = DEFENSIVE_SCHEME_CATALOG[scheme.value].contributors
    power: list[tuple[str, FootballPosition, float]] = []
    activations: list[FootballPerkActivation] = []
    yards = incomplete = interception = 0.0
    counter: bool | None = None

    def has(perks, kind) -> FootballPlayerPerk | None:
        entry = perks.get(kind)
        return entry[1] if entry is not None else None

    def fire(kind, team, value=0.0, applied=False) -> None:
        activations.append(FootballPerkActivation(kind, team, float(value), applied))

    def defender_bars(position: FootballPosition) -> float:
        if rested_defense:
            return FULL_BARS
        return match_energy(state).get((defense_side, position), FULL_BARS)

    drive_snaps = history.drive_snaps(offense_side)
    previous = drive_snaps[-1] if drive_snaps else None
    down = state.down
    natural_counter = defense_family is family
    period = state.period
    pass_play = family in PASS_FAMILIES

    # -- offense: power ------------------------------------------------------------
    perk = has(offense_perks, K.POCKET_PRESENCE)
    if perk is not None and FootballPosition.QB in offense_slots and len(drive_snaps) + 1 >= perk.value("from_snap"):
        power.append(("offense", FootballPosition.QB, perk.value("power")))
        fire(K.POCKET_PRESENCE, offense_side, perk.value("power"))
    perk = has(offense_perks, K.MOTION_JUMP)
    if (
        perk is not None
        and FootballPosition.WR in offense_slots
        and not history.used(K.MOTION_JUMP, offense_side, "drive")
    ):
        power.append(("offense", FootballPosition.WR, perk.value("power")))
        fire(K.MOTION_JUMP, offense_side, perk.value("power"))
    perk = has(offense_perks, K.PULL_LEAD)
    if (
        perk is not None
        and down >= 3
        and state.yards_to_go <= perk.value("distance")
        and FootballPosition.O_LINE in offense_slots
    ):
        power.append(("offense", FootballPosition.O_LINE, perk.value("power")))
        fire(K.PULL_LEAD, offense_side, perk.value("power"))
    perk = has(offense_perks, K.SCREEN_WALL)
    if (
        perk is not None
        and FootballPosition.D_LINE in defense_slots
        and history.used(K.SCREEN_WALL, offense_side, "drive")
    ):
        power.append(("defense", FootballPosition.D_LINE, -perk.value("power")))
        fire(K.SCREEN_WALL, offense_side, perk.value("power"), applied=True)
    perk = has(offense_perks, K.CLOSER)
    if (
        perk is not None
        and FootballPosition.QB in offense_slots
        and period <= 2
        and state.game_clock_seconds <= perk.value("window_seconds")
    ):
        power.append(("offense", FootballPosition.QB, perk.value("power")))
        fire(K.CLOSER, offense_side, perk.value("power"))
    perk = has(offense_perks, K.WAKES_UP_LATE)
    if perk is not None and FootballPosition.QB in offense_slots:
        # -penalty in the 1st half; +power in the 2nd half and every overtime round.
        amount = -perk.value("penalty") if period == 1 else perk.value("power")
        power.append(("offense", FootballPosition.QB, amount))
        fire(K.WAKES_UP_LATE, offense_side, amount)
    perk = has(offense_perks, K.MOMENTUM)
    if perk is not None and FootballPosition.RB in offense_slots:
        amount = min(
            perk.value("cap"), perk.value("power") * history.first_downs(offense_side, RB_FAMILIES),
        )
        if amount > 0:
            power.append(("offense", FootballPosition.RB, amount))
            fire(K.MOMENTUM, offense_side, amount)
    perk = has(offense_perks, K.HOT_HAND)
    if perk is not None and FootballPosition.QB in offense_slots:
        # +power for each touchdown this game on a play the QB was in on; no cap.
        amount = perk.value("power") * history.touchdowns(offense_side, FootballPosition.QB)
        if amount > 0:
            power.append(("offense", FootballPosition.QB, amount))
            fire(K.HOT_HAND, offense_side, amount)
    perk = has(offense_perks, K.DECOY)
    if perk is not None and FootballPosition.WR in offense_slots:
        for slot in offense_slots:
            if slot is not FootballPosition.WR:
                power.append(("offense", slot, perk.value("power")))
        fire(K.DECOY, offense_side, perk.value("power"))

    # -- defense: power -----------------------------------------------------------
    perk = has(defense_perks, K.EDGE_SET)
    if (
        perk is not None
        and not drive_snaps
        and FootballPosition.D_LINE in defense_slots
        and not history.used(K.EDGE_SET, defense_side, "drive")
    ):
        power.append(("defense", FootballPosition.D_LINE, perk.value("power")))
        fire(K.EDGE_SET, defense_side, perk.value("power"))
    perk = has(defense_perks, K.CAPTAINS_ADJUSTMENT)
    if (
        perk is not None
        and FootballPosition.LINEBACKERS in defense_slots
        and history.used(K.CAPTAINS_ADJUSTMENT, defense_side, "drive")
    ):
        power.append(("defense", FootballPosition.LINEBACKERS, perk.value("power")))
        fire(K.CAPTAINS_ADJUSTMENT, defense_side, perk.value("power"), applied=True)
    perk = has(defense_perks, K.NICKEL_LOCK)
    if perk is not None and down == 3 and FootballPosition.CORNERBACKS in defense_slots:
        power.append(("defense", FootballPosition.CORNERBACKS, perk.value("power")))
        fire(K.NICKEL_LOCK, defense_side, perk.value("power"))
    perk = has(defense_perks, K.DOWNHILL_FILL)
    if (
        perk is not None
        and family is FootballCardFamily.INSIDE_RUN
        and FootballPosition.SAFETIES in defense_slots
    ):
        power.append(("defense", FootballPosition.SAFETIES, perk.value("power")))
        fire(K.DOWNHILL_FILL, defense_side, perk.value("power"))
    perk = has(defense_perks, K.FRESH_LEGS)
    if (
        perk is not None
        and FootballPosition.D_LINE in defense_slots
        and defender_bars(FootballPosition.D_LINE) >= perk.value("bars")
    ):
        power.append(("defense", FootballPosition.D_LINE, perk.value("power")))
        fire(K.FRESH_LEGS, defense_side, perk.value("power"))
    perk = has(defense_perks, K.INSPIRE)
    if perk is not None and defender_bars(FootballPosition.CORNERBACKS) >= perk.value("bars"):
        for slot in defense_slots:
            if slot is not FootballPosition.CORNERBACKS:
                power.append(("defense", slot, perk.value("power")))
        fire(K.INSPIRE, defense_side, perk.value("power"))
    perk = has(defense_perks, K.SIDELINE_HELP)
    if perk is not None and FootballPosition.CORNERBACKS not in defense_slots:
        for slot in defense_slots:
            power.append(("defense", slot, perk.value("power")))
        fire(K.SIDELINE_HELP, defense_side, perk.value("power"))

    # -- counter status: Film Study (Transfer, 1/game) stops the rival's first
    # 3rd-down snap whatever the call; it is spent even when the call already
    # stopped the play, so nothing about the call leaks.
    countered = natural_counter
    if (
        has(defense_perks, K.FILM_STUDY) is not None
        and down == 3
        and not history.used(K.FILM_STUDY, defense_side, "game")
    ):
        countered = True
        fire(K.FILM_STUDY, defense_side)
    if countered != natural_counter:
        counter = countered

    # -- additive yards ---------------------------------------------------------------
    perk = has(offense_perks, K.CHECKDOWN)
    if (
        perk is not None
        and family in RB_FAMILIES
        and previous is not None
        and previous.family in PASS_FAMILIES
        and previous.incomplete
    ):
        yards += perk.value("yards")
        fire(K.CHECKDOWN, offense_side, perk.value("yards"))
    perk = has(offense_perks, K.DOWNHILL)
    if (
        perk is not None
        and family is FootballCardFamily.INSIDE_RUN
        and previous is not None
        and previous.family in RB_FAMILIES
    ):
        bonus = perk.value("run_yards") if previous.family in RUN_FAMILIES else perk.value("yards")
        yards += bonus
        fire(K.DOWNHILL, offense_side, bonus)

    # -- odds -------------------------------------------------------------------------
    perk = has(defense_perks, K.SAFETY_BLITZ)
    if (
        perk is not None
        and pass_play
        and down in (2, 3)
        and defense_family is FootballCardFamily.OPTION
        and FootballPosition.D_LINE in defense_slots
    ):
        incomplete += perk.value("incompletion")
        yards += perk.value("yards")
        fire(K.SAFETY_BLITZ, defense_side, perk.value("yards"))

    return FootballPerkEstimateInputs(
        power=tuple(power),
        counter=counter,
        yards=yards,
        incomplete=incomplete,
        interception=interception,
        activations=tuple(activations),
    )
