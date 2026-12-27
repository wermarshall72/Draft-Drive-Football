"""What each player's perk does to a snap, from a match's recorded events.

Nothing here is stored on the simulator: what perks look back at (this drive's snaps, the
last drive's defense call, takeaways) is derived from ``FootballMatchState.match_events``
every time it is needed, so a restored save continues exactly like an uninterrupted match.

Rules this module encodes (docs/rules/perks.md):

* A drive starts at its defensive-scheme event and lasts until the next one.
  A two-point try belongs to its scoring drive. Halftime ends the drive.
* A perk works only on a play, or on a drive's defense call, that its player leads.
* Snaps, takeaways, and everything else here ignore a play a Challenge reversed.
* Bonus-card uses (``used_bonus_copies``: each copy once per half) count every event, a
  Challenge's own included. An event's half is the period *before* it (its recorded
  snapshot is the state after it, which can already be the next period).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import wraps

from src.engine.football import FootballMatchEvent, FootballMatchState, FootballPerkActivation
from src.engine.football_enums import (
    CALL_KEYS,
    DEFENSIVE_SCHEME_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCardEffect,
    FootballCardFamily,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTeamSide,
    OFFENSIVE_PLAY_FAMILIES,
    OffensivePlayAction,
    PLAY_KEYS,
    RUN_FAMILIES,
)
from src.engine.football_player_catalog import (
    FootballPlayerPerk,
    PLAYER_PERKS,
    player_perks,
)

GOAL_LINE_YARDS = 100.0
FIRST_DOWN_YARDS = 10.0


def half_of(period: int) -> int:
    """The half a period belongs to: 1, 2, then each overtime round (period 3,
    4, ...) is its own half, so per-half uses refresh every round."""
    return period


def opponent(side: FootballTeamSide) -> FootballTeamSide:
    return FootballTeamSide.TEAM_B if side is FootballTeamSide.TEAM_A else FootballTeamSide.TEAM_A


def lead_perks(
    state: FootballMatchState, side: FootballTeamSide, position: FootballPosition,
) -> tuple[FootballPlayerPerk, ...]:
    """The perks of ``side``'s player at ``position``: the only ones that can work on a
    card they lead."""
    roster = state.team_a if side is FootballTeamSide.TEAM_A else state.team_b
    return player_perks(roster.players[position])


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
    copy_id: str | None = None  # the exact card copy (None for the basic-run fallback)

    @property
    def lead(self) -> FootballPosition:
        return PLAY_KEYS[self.play].lead


@dataclass(frozen=True)
class FootballPerkHistory:
    """Everything perks need to know about the match so far, for both teams."""

    snaps: tuple[FootballSnapRecord, ...]
    # (event index, activation) for every activation of a play nobody reversed.
    activations: tuple[tuple[int, FootballPerkActivation], ...]
    # (defending team, the play its call stopped as the drive ended or stands) per drive.
    calls: tuple[tuple[FootballTeamSide, FootballCardFamily], ...]
    current_drive: int
    # The team whose current drive its own interception or fumble recovery started.
    takeaway_drive: FootballTeamSide | None = None

    def drive_snaps(self, team: FootballTeamSide) -> tuple[FootballSnapRecord, ...]:
        """The team's non-reversed snaps in the current drive."""
        return tuple(
            snap for snap in self.snaps
            if snap.drive == self.current_drive and snap.team is team and not snap.reversed
        )

    def last_call(self, team: FootballTeamSide) -> FootballCardFamily | None:
        """The play ``team``'s call stopped on its last finished defensive drive this
        game, or None before it has had one."""
        return next((
            family for owner, family in reversed(self.calls[:self.current_drive]) if owner is team
        ), None)

    def past_calls(self, team: FootballTeamSide) -> tuple[FootballCardFamily, ...]:
        """The play each of ``team``'s calls stopped, one per defensive drive finished this
        game, oldest first. Secret from the other team."""
        return tuple(family for owner, family in self.calls[:self.current_drive] if owner is team)

    def bounty(self, team: FootballTeamSide, position: FootballPosition | None = None) -> int:
        """The AP Bounty Hunter has earned ``team`` this game (one player's, if given)."""
        return int(sum(
            activation.value for _index, activation in self.activations
            if activation.kind is FootballPlayerPerkKind.BOUNTY_HUNTER and activation.team is team
            and position in (None, activation.position)
        ))


def perk_history(state: FootballMatchState) -> FootballPerkHistory:
    return _history(state.match_events, state.awaited_action)


@_events_memo(maxsize=64)
def _history(
    events: tuple[FootballMatchEvent, ...],
    awaited: FootballAwaitedAction | None,
) -> FootballPerkHistory:
    reversed_sequences = {
        sequence for event in events for sequence in event.reverses_event_sequences
    }
    snaps: list[FootballSnapRecord] = []
    activations: list[tuple[int, FootballPerkActivation]] = []
    calls: list[tuple[FootballTeamSide, FootballCardFamily]] = []
    drive = -1
    scheme: DefensiveSchemeAction | None = None
    # A takeaway nobody overturned: the team that made it and the period it left the match in.
    # The very next drive is that team's, unless the half (or an overtime round) ended on it.
    taken: tuple[FootballTeamSide, int] | None = None
    takeaway_drive: FootballTeamSide | None = None
    for index, event in enumerate(events):
        previous = events[index - 1] if index else None
        pre_period = previous.period if previous is not None else 1
        if isinstance(event.action, DefensiveSchemeAction):
            drive += 1
            scheme = event.action
            calls.append((opponent(event.possession), DEFENSIVE_SCHEME_FAMILIES[scheme]))
            takeaway_drive = event.possession if taken == (event.possession, event.period) else None
            taken = None
        result = event.play_result
        if result is not None and previous is not None and not result.conversion_attempt:
            family = OFFENSIVE_PLAY_FAMILIES[result.offensive_play]
            team = previous.possession
            line_to_gain = max(0.1, min(
                previous.yards_to_go, GOAL_LINE_YARDS - previous.offense_field_position,
            ))
            if result.turnover and event.sequence not in reversed_sequences:
                taken = (opponent(team), pre_period)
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
                copy_id=event.card_copy_id,
            ))
        if event.defense_reset is not None:
            scheme = DefensiveSchemeAction(event.defense_reset[0])
            calls[-1] = (calls[-1][0], DEFENSIVE_SCHEME_FAMILIES[scheme])
        if event.sequence not in reversed_sequences:
            activations.extend((index, activation) for activation in event.perk_activations)
    current_drive = max(drive, 0)
    if awaited is FootballAwaitedAction.DEFENSIVE_SCHEME:
        # A new drive is about to start: nothing in it has happened yet.
        current_drive = drive + 1
        takeaway_drive = taken[0] if taken is not None and events and taken[1] == events[-1].period else None
    return FootballPerkHistory(
        snaps=tuple(snaps),
        activations=tuple(activations),
        calls=tuple(calls),
        current_drive=current_drive,
        takeaway_drive=takeaway_drive,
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


def scheme_keyed_defense(activation: FootballPerkActivation) -> FootballTeamSide | None:
    """The team whose secret defense call this activation would reveal, or None. Every
    defense perk works only for the player leading the call, so all ten do. They never feed
    the offense's blind estimate or anything the offense is shown."""
    return None if PLAYER_PERKS[activation.kind].offense else activation.team


def scheme_keyed_card_effect(effect: FootballCardEffect | None) -> bool:
    """Whether a card effect's firing would reveal the defense's secret call (plan
    step 22D): every defense-call effect (strong early, 3rd down). Like the
    scheme-keyed perks, they work at resolution but nothing about them (a tag, a
    callout, strip text, a Play Log line, a replay, a tooltip hint, YDS LIVE) is
    ever shown to the offense; they add no perk activation at all. Play effects
    depend only on what both sides know, so they are never keyed."""
    from src.engine.football_card_effects import SCHEME_KEYED_CARD_EFFECTS

    return effect in SCHEME_KEYED_CARD_EFFECTS


# -- what the leads' perks do on a snap --------------------------------------------------

_K = FootballPlayerPerkKind
# Perks that only add (offense) or take (defense) yards; they count on a gain.
YARD_PERKS = frozenset((
    _K.BULLDOZER, _K.SKY_HIGH, _K.BROKEN_RECORD, _K.WILD_CARD, _K.MONEYBAGS, _K.CLUTCH,
    _K.BRICK_WALL, _K.NO_FLY, _K.STUBBORN, _K.SHAPESHIFTER, _K.CLOSER, _K.LAST_STAND,
))


def score_margin(state: FootballMatchState, side: FootballTeamSide) -> int:
    margin = state.team_a_score - state.team_b_score
    return margin if side is FootballTeamSide.TEAM_A else -margin


def _offense_value(
    perk: FootballPlayerPerk, state: FootballMatchState, side: FootballTeamSide,
    play: OffensivePlayAction,
) -> float | None:
    """What ``perk`` would do to ``play`` now (yards, seconds, cards, or a chance), or None
    when it would do nothing."""
    kind = perk.kind
    family = OFFENSIVE_PLAY_FAMILIES[play]
    if kind is _K.BULLDOZER:
        return perk.value("yards") if family in RUN_FAMILIES else None
    if kind is _K.SKY_HIGH:
        return None if family in RUN_FAMILIES else perk.value("yards")
    if kind in (_K.BROKEN_RECORD, _K.WILD_CARD):
        ran = [snap.family for snap in perk_history(state).drive_snaps(side)]
        if kind is _K.WILD_CARD:
            return perk.value("yards") if family not in ran else None
        count = next((index for index, before in enumerate(reversed(ran)) if before is not family), len(ran))
        return min(perk.value("cap"), count * perk.value("yards")) or None
    if kind is _K.SPARK_PLUG:
        return perk.value("cards")
    if kind is _K.MONEYBAGS:
        saved = state.team_a_saved_ap if side is FootballTeamSide.TEAM_A else state.team_b_saved_ap
        return min(perk.value("cap"), saved // perk.value("step") * perk.value("yards")) or None
    if kind is _K.CLOCK_KILLER:  # overtime has no clock
        return perk.value("seconds") if state.period <= 2 and score_margin(state, side) > 0 else None
    if kind is _K.CLUTCH:
        return perk.value("yards") if state.down == 4 else None
    if kind is _K.HOME_RUN:
        return perk.value("chance")
    return None  # Iron Man changes no play, only energy (``football_fatigue``)


def offense_perk_effects(
    state: FootballMatchState, side: FootballTeamSide, play: OffensivePlayAction,
) -> tuple[FootballPerkActivation, ...]:
    """The perks of ``play``'s lead that would work on it as things stand now, with what
    each would do. They read only what both teams know. None work on a two-point try."""
    lead = PLAY_KEYS[play].lead
    found = ((perk.kind, _offense_value(perk, state, side, play)) for perk in lead_perks(state, side, lead))
    return tuple(
        FootballPerkActivation(kind, side, lead, float(value)) for kind, value in found if value is not None
    )


def _defense_value(
    perk: FootballPlayerPerk, state: FootballMatchState, side: FootballTeamSide,
    play: OffensivePlayAction, scheme: DefensiveSchemeAction,
) -> float | None:
    kind = perk.kind
    run = OFFENSIVE_PLAY_FAMILIES[play] in RUN_FAMILIES
    works = {
        _K.BRICK_WALL: run,
        _K.NO_FLY: not run,
        _K.CLOSER: score_margin(state, side) > 0,
        _K.LAST_STAND: GOAL_LINE_YARDS - state.offense_field_position <= perk.values.get("zone", 0),
    }.get(kind)
    if kind in (_K.STUBBORN, _K.SHAPESHIFTER):
        last = perk_history(state).last_call(side)
        works = last is not None and (last is DEFENSIVE_SCHEME_FAMILIES[scheme]) is (kind is _K.STUBBORN)
    if works is not None:
        return perk.value("yards") if works else None
    if kind is _K.BALL_HAWK:
        return perk.value("chance")
    if kind is _K.BRUISER:
        return perk.value("bars")
    return None  # Pickpocket and Bounty Hunter wait for the snap's result


def defense_perk_effects(
    state: FootballMatchState, side: FootballTeamSide, play: OffensivePlayAction,
    scheme: DefensiveSchemeAction,
) -> tuple[FootballPerkActivation, ...]:
    """The perks of ``scheme``'s lead that work on the rival's ``play``. Secret from the
    offense: only resolution and the defense's own side may use them."""
    lead = CALL_KEYS[scheme].lead
    found = (
        (perk.kind, _defense_value(perk, state, side, play, scheme))
        for perk in lead_perks(state, side, lead)
    )
    return tuple(
        FootballPerkActivation(kind, side, lead, float(value)) for kind, value in found if value is not None
    )


def defense_result_perk_value(
    state: FootballMatchState, side: FootballTeamSide, position: FootballPosition,
    kind: FootballPlayerPerkKind,
) -> float:
    """What a defense perk that waits for the snap's result would pay on the next one, if
    it goes the defense's way: Pickpocket's cards (3rd down only) and Bounty Hunter's AP
    (up to its limit). 0 when it can't work, and for every other perk."""
    perk = PLAYER_PERKS[kind]
    if kind is _K.PICKPOCKET:
        return perk.value("cards") if state.down == 3 else 0.0
    if kind is _K.BOUNTY_HUNTER:
        left = perk.value("cap") - perk_history(state).bounty(side, position)
        return max(0.0, min(left, perk.value("ap")))
    return 0.0


@dataclass(frozen=True)
class FootballPerkEstimateInputs:
    """Player-perk changes to one play's estimate, all known before the roll: yards on a
    gain, and added chances of a big play and a takeaway. ``activations`` lists every perk
    that would work on the snap, for previews and event records."""

    yards: float = 0.0
    breakaway: float = 0.0
    turnover: float = 0.0
    activations: tuple[FootballPerkActivation, ...] = ()


NO_PERK_INPUTS = FootballPerkEstimateInputs()


def estimate_perk_inputs(
    state: FootballMatchState,
    offense_side: FootballTeamSide,
    play: OffensivePlayAction,
    scheme: DefensiveSchemeAction,
    *,
    is_conversion: bool = False,
    blind: bool = False,
) -> FootballPerkEstimateInputs:
    """The leads' perks for a snap in ``state``. ``blind`` is the offense's view: the
    defense's perks are left out, because they would reveal who leads the call."""
    if is_conversion:
        return NO_PERK_INPUTS
    activations = offense_perk_effects(state, offense_side, play)
    if not blind:
        activations += defense_perk_effects(state, opponent(offense_side), play, scheme)
    if not activations:
        return NO_PERK_INPUTS
    return FootballPerkEstimateInputs(
        yards=sum(
            activation.value if activation.team is offense_side else -activation.value
            for activation in activations if activation.kind in YARD_PERKS
        ),
        breakaway=sum(item.value for item in activations if item.kind is _K.HOME_RUN),
        turnover=sum(item.value for item in activations if item.kind is _K.BALL_HAWK),
        activations=activations,
    )
