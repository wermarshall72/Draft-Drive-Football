"""Play estimates: the real-call estimate used by resolution and the blind estimate used by
previews and AI offense."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from math import isfinite
from typing import Mapping

from src.engine.football import (
    FootballCardCopy,
    FootballDeckState,
    FootballMatchEvent,
    FootballMatchState,
    FootballPerkActivation,
)
from src.engine.football_card_effects import (
    NO_READING,
    hand_play_copy,
    play_reading,
    scheme_reading,
    snap_situation,
)
from src.engine.football_card_upgrades import active_call_copy, copy_power_bonus
from src.engine.football_coach_effects import coach_play_yards, coach_flat_power
from src.engine.football_coaches import FootballCoachPerkKind, coaches_for_assignment
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    OFFENSIVE_PLAY_FAMILIES,
    PASS_FAMILIES,
    RUN_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPosition,
    FootballTeamSide,
    FootballStopResult,
    OffensivePlayAction,
    plain_call,
    stop_result,
)
from src.engine.football_fatigue import match_energy
from src.engine.football_matchup import FootballMatchupPower, calculate_matchup_power
from src.engine.football_perk_context import (
    NO_PERK_INPUTS,
    FootballPerkEstimateInputs,
    estimate_perk_inputs,
    scheme_keyed_defense,
)
from src.engine.football_player_catalog import (
    PLAYER_BASE_POWER,
    PLAYER_BASE_STAMINA,
    PLAYER_BASE_VOLATILITY,
)
from src.engine.football_roster import (
    FootballCoach,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)
from src.engine.football_rules import (
    FAMILY_PROFILES,
    MATCHUP_INCOMPLETE_SENSITIVITY,
    MAX_COACH_RISK_REDUCTION,
    MAX_COACH_YARDAGE_DELTA,
    MAX_INCOMPLETE_PROBABILITY,
    MAX_PLAY_YARDAGE,
    MAX_TURNOVER_PROBABILITY,
    MIN_INCOMPLETE_PROBABILITY,
    MIN_PLAY_YARDAGE,
    OFFENSIVE_BASELINE_YARDAGE_BONUS,
    POWER_YARDAGE_MULTIPLIER,
    VOLATILITY_SPREAD_MULTIPLIER,
    _clamp,
    _opponent,
    coach_upgrade_magnitude,
)


@dataclass(frozen=True)
class FootballPlayEstimate:
    """One play into one call: the exact chances resolution rolls on.

    A snap is a turnover, a loss (a run stuffed or a pass sacked), an incomplete pass, or
    a gain, one roll for all four, so their chances never overlap. A gain breaks away
    with ``breakaway_probability``; otherwise it lands evenly within ``yardage_spread``
    of ``yards_on_success``, never below 0.
    """

    matchup: FootballMatchupPower
    family: FootballCardFamily
    yards_on_success: float
    yardage_spread: float
    turnover_probability: float
    loss_probability: float
    incomplete_probability: float
    breakaway_probability: float
    interception_return_yards: float = 0.0
    active_perks: frozenset[FootballCoachPerkKind] = frozenset()
    # Player perks that shaped this estimate (power, the call's result, yards, odds).
    player_perks: tuple[FootballPerkActivation, ...] = ()

    @property
    def gain_probability(self) -> float:
        return max(0.0, 1.0 - (
            self.turnover_probability + self.loss_probability + self.incomplete_probability
        ))

    @property
    def gain_yards(self) -> float:
        """Expected yards of a gain, breakaways included."""
        lower = self.yards_on_success - self.yardage_spread
        upper = self.yards_on_success + self.yardage_spread
        if upper <= 0:
            normal = 0.0
        elif lower >= 0:
            normal = self.yards_on_success
        else:
            normal = upper * upper / (4.0 * self.yardage_spread)
        breakaway = max(normal, sum(FAMILY_PROFILES[self.family].breakaway_yards) / 2.0)
        return normal + self.breakaway_probability * (breakaway - normal)

    @property
    def expected_yards(self) -> float:
        loss = (1.0 + FAMILY_PROFILES[self.family].max_loss) / 2.0
        return self.gain_probability * self.gain_yards - self.loss_probability * loss

    def first_down_probability(self, yards_to_go: float) -> float:
        if yards_to_go <= 0:
            raise ValueError("First-down distance must be positive.")
        if self.yardage_spread > 0:
            normal = _clamp(
                (self.yards_on_success + self.yardage_spread - yards_to_go)
                / (2 * self.yardage_spread), 0.0, 1.0,
            )
        else:
            normal = float(self.yards_on_success >= yards_to_go)
        low, high = FAMILY_PROFILES[self.family].breakaway_yards
        breakaway = _clamp((high - yards_to_go) / (high - low), 0.0, 1.0)
        return self.gain_probability * (
            normal + self.breakaway_probability * (1.0 - normal) * breakaway
        )


def _active_play_perks(
    offense_roster: FootballRoster,
    defense_roster: FootballRoster,
    play: OffensivePlayAction,
    scheme: DefensiveSchemeAction,
    *,
    down: int,
    drive_events: tuple[FootballMatchEvent, ...],
    is_conversion: bool,
) -> tuple[float, float, float, float, frozenset[FootballCoachPerkKind]]:
    offense_coach, _ = coaches_for_assignment(offense_roster.coach_assignment)
    _, defense_coach = coaches_for_assignment(defense_roster.coach_assignment)
    offense_perk = offense_coach.perk if offense_coach is not None else None
    defense_perk = defense_coach.perk if defense_coach is not None else None
    family = OFFENSIVE_PLAY_CATALOG[play.value].family
    is_run = family in RUN_FAMILIES
    active: set[FootballCoachPerkKind] = set()
    yardage_bonus = 0.0
    incomplete_bonus = 0.0
    turnover_bonus = 0.0
    interception_return_yards = 0.0

    if (
        is_run
        and offense_perk is not None
        and offense_perk.kind is FootballCoachPerkKind.FIRST_RUN_YARDS
        and not any(
            isinstance(event.action, OffensivePlayAction)
            and OFFENSIVE_PLAY_CATALOG[event.action.value].family
            in RUN_FAMILIES
            for event in drive_events
        )
    ):
        active.add(offense_perk.kind)
        yardage_bonus += offense_perk.value
    if (
        not is_run
        and offense_perk is not None
        and offense_perk.kind is FootballCoachPerkKind.FIRST_COMPLETED_PASS_YARDS
        and not any(
            event.play_result is not None
            and isinstance(event.action, OffensivePlayAction)
            and OFFENSIVE_PLAY_CATALOG[event.action.value].family
            in PASS_FAMILIES
            and not event.play_result.incomplete
            and not event.play_result.turnover
            for event in drive_events
        )
    ):
        active.add(offense_perk.kind)
        yardage_bonus += offense_perk.value
    if (
        not is_run
        and not is_conversion
        and down == 1
        and offense_perk is not None
        and offense_perk.kind is FootballCoachPerkKind.FIRST_DOWN_PASS_YARDS
    ):
        active.add(offense_perk.kind)
        yardage_bonus += offense_perk.value
    if (
        is_run
        and stop_result(scheme, play) is FootballStopResult.BIG_STOP
        and defense_perk is not None
        and defense_perk.kind is FootballCoachPerkKind.MATCHED_RUN_YARDS_REDUCTION
    ):
        active.add(defense_perk.kind)
        yardage_bonus -= defense_perk.value
    if (
        not is_conversion
        and down == 4
        and offense_perk is not None
        and offense_perk.kind is FootballCoachPerkKind.FOURTH_DOWN_PLAY_YARDS
    ):
        active.add(offense_perk.kind)
        yardage_bonus += offense_perk.value
    if (
        not is_run
        and defense_perk is not None
        and stop_result(scheme, play) is FootballStopResult.BIG_STOP
        and defense_perk.kind
        is FootballCoachPerkKind.MATCHED_PASS_INCOMPLETE_BONUS
    ):
        active.add(defense_perk.kind)
        incomplete_bonus += defense_perk.value
    if (
        not is_run
        and defense_perk is not None
        and stop_result(scheme, play) is FootballStopResult.BIG_STOP
        and defense_perk.kind
        is FootballCoachPerkKind.MATCHED_PASS_INTERCEPTION_BONUS
    ):
        active.add(defense_perk.kind)
        turnover_bonus += defense_perk.value
    if (
        not is_run
        and defense_perk is not None
        and defense_perk.kind is FootballCoachPerkKind.INTERCEPTION_RETURN_YARDS
    ):
        active.add(defense_perk.kind)
        interception_return_yards = defense_perk.value

    return (
        yardage_bonus,
        incomplete_bonus,
        turnover_bonus,
        interception_return_yards,
        frozenset(active),
    )


def calculate_play_estimate(
    offense_roster: FootballRoster,
    defense_roster: FootballRoster,
    play: OffensivePlayAction,
    scheme: DefensiveSchemeAction,
    *,
    offense_energy: Mapping[FootballPosition, float] | None = None,
    defense_energy: Mapping[FootballPosition, float] | None = None,
    down: int = 1,
    drive_events: tuple[FootballMatchEvent, ...] = (),
    is_conversion: bool = False,
    yardage_bonus: float = 0.0,
    completion_bonus: float = 0.0,
    offense_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = (),
    defense_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = (),
    perk_inputs: FootballPerkEstimateInputs = NO_PERK_INPUTS,
    offense_card_power: float = 0.0,
    defense_card_power: float = 0.0,
    offense_volatility_scale: float = 1.0,
) -> FootballPlayEstimate:
    """The estimate for ``play`` into ``scheme``. The ``*_card_power`` and
    ``offense_volatility_scale`` arguments are the cards' situational effects
    (``football_card_effects``): flat power for the card's lead, and a
    multiplier on the offense lead's volatility."""
    if not isinstance(perk_inputs, FootballPerkEstimateInputs):
        raise ValueError("Player-perk inputs must be FootballPerkEstimateInputs.")
    if not (
        isfinite(yardage_bonus) and isfinite(completion_bonus)
        and isfinite(offense_card_power) and isfinite(defense_card_power)
        and isfinite(offense_volatility_scale) and offense_volatility_scale >= 0
    ):
        raise ValueError("Play bonuses must be finite numbers.")
    for upgrades in (offense_coach_upgrades, defense_coach_upgrades):
        if upgrades != () and (
            not isinstance(upgrades, tuple)
            or any(not isinstance(upgrade, FootballCoachUpgradeEffect) for upgrade in upgrades)
        ):
            raise ValueError("Play estimates require typed immutable coach upgrades.")
    matchup = calculate_matchup_power(
        offense_roster,
        defense_roster,
        play,
        scheme,
        offense_energy=offense_energy,
        defense_energy=defense_energy,
        offense_coach_upgrades=offense_coach_upgrades,
        defense_coach_upgrades=defense_coach_upgrades,
        perk_inputs=perk_inputs,
        offense_card_power=offense_card_power,
        defense_card_power=defense_card_power,
    )
    (
        contextual_yardage_bonus,
        incomplete_bonus,
        turnover_bonus,
        interception_return_yards,
        active_perks,
    ) = _active_play_perks(
        offense_roster,
        defense_roster,
        play,
        scheme,
        down=down,
        drive_events=drive_events,
        is_conversion=is_conversion,
    )
    definition = OFFENSIVE_PLAY_CATALOG[play.value]
    profile = FAMILY_PROFILES[definition.family]
    level = matchup.result.level
    # The two leads' volatility, on top of the play's own swing.
    spread = profile.spread + VOLATILITY_SPREAD_MULTIPLIER * (
        offense_roster.players[definition.lead].volatility * offense_volatility_scale
        + defense_roster.players[DEFENSIVE_SCHEME_CATALOG[scheme.value].lead].volatility
    )
    yards = (
        profile.gain[level]
        + OFFENSIVE_BASELINE_YARDAGE_BONUS
        + matchup.edge * POWER_YARDAGE_MULTIPLIER
        + yardage_bonus
        + completion_bonus
        + contextual_yardage_bonus
        + perk_inputs.yards
    )
    family_yardage_delta = coach_upgrade_magnitude(
        offense_coach_upgrades,
        FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
        family=definition.family,
    )
    yards *= _clamp(
        1.0 + (family_yardage_delta if yards >= 0.0 else -family_yardage_delta),
        1.0 - MAX_COACH_YARDAGE_DELTA,
        1.0 + MAX_COACH_YARDAGE_DELTA,
    )
    turnover = profile.turnover[level] + turnover_bonus + perk_inputs.interception
    incomplete = 0.0
    if definition.family in PASS_FAMILIES:
        turnover *= 1.0 - min(MAX_COACH_RISK_REDUCTION, coach_upgrade_magnitude(
            offense_coach_upgrades, FootballCoachUpgradeKind.INTERCEPTION_RISK_REDUCTION,
        ))
        incomplete = _clamp(
            profile.incomplete[level]
            - matchup.edge * MATCHUP_INCOMPLETE_SENSITIVITY / 100.0
            + incomplete_bonus + perk_inputs.incomplete,
            MIN_INCOMPLETE_PROBABILITY,
            MAX_INCOMPLETE_PROBABILITY,
        )
    return FootballPlayEstimate(
        matchup,
        definition.family,
        _clamp(yards, MIN_PLAY_YARDAGE, MAX_PLAY_YARDAGE),
        spread,
        _clamp(turnover, 0.0, MAX_TURNOVER_PROBABILITY),
        profile.loss[level],
        incomplete,
        profile.breakaway[level],
        interception_return_yards,
        active_perks,
        perk_inputs.activations,
    )


def _drive_events_for_state(
    state: FootballMatchState,
    possession: FootballTeamSide,
) -> tuple[FootballMatchEvent, ...]:
    if state.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
        return ()  # the next drive has not started yet
    for index in range(len(state.match_events) - 1, -1, -1):
        event = state.match_events[index]
        if (
            isinstance(event.action, DefensiveSchemeAction)
            and event.possession is possession
        ):
            return state.match_events[index + 1 :]
    return ()


def current_drive_events(
    state: FootballMatchState, side: FootballTeamSide,
) -> tuple[FootballMatchEvent, ...]:
    """The events of ``side``'s drive in progress since its defense call (none
    while a new drive's call is awaited)."""
    return _drive_events_for_state(state, side)


def calculate_match_play_estimate(
    state: FootballMatchState,
    play: OffensivePlayAction,
    *,
    scheme: DefensiveSchemeAction | None = None,
    offense_side: FootballTeamSide | None = None,
    is_conversion: bool = False,
    rested_defense: bool = False,
    card_effects: bool = True,
    offense_copy: FootballCardCopy | None = None,
    defense_copy: FootballCardCopy | None = None,
    from_hand: bool = True,
) -> FootballPlayEstimate:
    """The estimate for ``play`` against ``scheme`` (default: the call in force),
    with every player's real energy and both cards' situational effects;
    ``rested_defense`` is the blind estimate's view: the defenders count as fresh
    (their energy would reveal past calls) and the call's own effect is left out
    (it would reveal the call). The play's effect is always in, unless
    ``card_effects`` is False (the AI's measure of what an effect adds).

    ``offense_copy`` is the copy looked at or played: its Power Upgrade and its own
    Grows count are in. When only ``play`` is named, it is the copy the engine
    would play from the offense's hand (``hand_play_copy``); ``from_hand=False``
    leaves that out, for a defense guessing a play without seeing the hand.
    ``defense_copy`` is the call's copy; when left out and
    the estimate is not blind, the copy of the call in force is used whenever
    ``scheme`` is that call. A blind estimate never reads the call's copy."""
    if not isinstance(state, FootballMatchState):
        raise ValueError("Play estimate requires a FootballMatchState.")
    if not isinstance(play, OffensivePlayAction):
        raise ValueError("Play estimate requires an offensive play.")
    side = offense_side or state.possession
    active_scheme = scheme or state.current_drive_defensive_scheme
    if active_scheme is None:
        raise ValueError("Play estimate requires a defensive scheme.")
    offense = state.team_a if side is FootballTeamSide.TEAM_A else state.team_b
    defense = state.team_b if side is FootballTeamSide.TEAM_A else state.team_a
    energy = match_energy(state)
    defending = _opponent(side)
    situation = snap_situation(state, side, is_conversion=is_conversion)
    if offense_copy is None and from_hand:
        offense_copy = hand_play_copy(state, play, side, is_conversion=is_conversion)
    offense_effect = play_reading(play, situation, offense_copy) if card_effects else NO_READING
    defense_effect = (
        None if rested_defense or not card_effects
        else scheme_reading(active_scheme, situation, play)
    )
    # The coaches' yards and power read only public facts (score, down, this
    # drive, owned decks), never the call, so the blind estimate has them too.
    coach_yards = coach_play_yards(state, play, side, is_conversion=is_conversion)
    # Card upgrades: the played copy's always; the call's only when not blind.
    if rested_defense:
        defense_copy = None
    elif defense_copy is None and active_scheme is state.current_drive_defensive_scheme:
        defense_copy = active_call_copy(state)
    return calculate_play_estimate(
        offense,
        defense,
        play,
        active_scheme,
        offense_energy={
            position: value for (owner, position), value in energy.items() if owner is side
        },
        defense_energy=None if rested_defense else {
            position: value for (owner, position), value in energy.items() if owner is defending
        },
        down=state.down,
        drive_events=_drive_events_for_state(state, side),
        is_conversion=is_conversion,
        perk_inputs=estimate_perk_inputs(
            state, side, play, active_scheme, is_conversion=is_conversion,
            rested_defense=rested_defense,
        ),
        offense_coach_upgrades=(
            state.team_a_coach_upgrades
            if side is FootballTeamSide.TEAM_A
            else state.team_b_coach_upgrades
        ),
        defense_coach_upgrades=(
            state.team_b_coach_upgrades
            if side is FootballTeamSide.TEAM_A
            else state.team_a_coach_upgrades
        ),
        # Yards from the cards' effects (plan step 22E: Grows +, Punishes repeats -).
        yardage_bonus=(
            offense_effect.yards + (defense_effect.yards if defense_effect is not None else 0.0)
            + coach_yards
        ),
        # The coaches' flat power (Halftime Adjustments, War Chest, ...) rides with the cards' (before energy).
        offense_card_power=(
            offense_effect.power + coach_flat_power(state, side) + copy_power_bonus(offense_copy)
        ),
        defense_card_power=(
            (defense_effect.power if defense_effect is not None else 0.0)
            + coach_flat_power(state, defending)
            + copy_power_bonus(defense_copy)
        ),
        offense_volatility_scale=offense_effect.volatility_scale,
    )


@dataclass(frozen=True)
class FootballBlindPlayEstimate:
    """The offense's expected result when it cannot see the defense's call.

    ``components`` pairs each defense call the defending team owns (the play it stops
    and its lead) with its share of that team's whole owned defensive deck and the
    ordinary estimate against it. Every figure is the weighted average of those estimates.
    ``player_perks`` keeps only perks whose firing does not depend on the call.
    """

    family: FootballCardFamily
    components: tuple[tuple[float, FootballPlayEstimate], ...]
    player_perks: tuple[FootballPerkActivation, ...] = ()

    def _average(self, value) -> float:
        return sum(weight * value(estimate) for weight, estimate in self.components)

    @property
    def expected_yards(self) -> float:
        return self._average(lambda estimate: estimate.expected_yards)

    @property
    def yards_on_success(self) -> float:
        return self._average(lambda estimate: estimate.yards_on_success)

    @property
    def incomplete_probability(self) -> float:
        return self._average(lambda estimate: estimate.incomplete_probability)

    @property
    def turnover_probability(self) -> float:
        return self._average(lambda estimate: estimate.turnover_probability)

    @property
    def loss_probability(self) -> float:
        return self._average(lambda estimate: estimate.loss_probability)

    def first_down_probability(self, yards_to_go: float) -> float:
        return self._average(lambda estimate: estimate.first_down_probability(yards_to_go))


@lru_cache(maxsize=None)
def calculate_standardized_play_estimate(play: OffensivePlayAction) -> FootballBlindPlayEstimate:
    """A card between equal, rested, average players, averaged over one of each call."""
    if not isinstance(play, OffensivePlayAction):
        raise ValueError("Standardized play estimate requires an OffensivePlayAction.")
    roster = FootballRoster(
        team_name="Average",
        players={
            position: FootballPlayer(
                name=position.value, position=position, power=PLAYER_BASE_POWER,
                volatility=PLAYER_BASE_VOLATILITY, stamina=PLAYER_BASE_STAMINA,
            )
            for position in FootballPosition
        },
        coach=FootballCoach("Average Coach"),
        special_teams=FootballSpecialTeams("Average Special Teams"),
    )
    calls = _one_call_each()
    return FootballBlindPlayEstimate(OFFENSIVE_PLAY_FAMILIES[play], tuple(
        (1.0 / len(calls), calculate_play_estimate(roster, roster, play, call)) for call in calls
    ))


def _one_call_each() -> tuple[DefensiveSchemeAction, ...]:
    """The first plain call that stops each play."""
    return tuple(
        next(call for call, stopped in DEFENSIVE_SCHEME_FAMILIES.items() if stopped is family)
        for family in FootballCardFamily
    )


def defense_call_weights(
    state: FootballMatchState, defense_side: FootballTeamSide
) -> tuple[tuple[DefensiveSchemeAction, float], ...]:
    """The plain calls (play stopped and lead) the defense owns, weighted by copies.

    Counts every owned scheme copy in the defending team's deck (never its hand or
    its active call). Without a deck, one call of each kind counts once.
    """
    deck = getattr(state, f"{defense_side.value}_defense_deck")
    counts = Counter(
        plain_call(DEFENSIVE_SCHEME_CATALOG[card.card_id].action)
        for card in (deck.owned if isinstance(deck, FootballDeckState) else ())
        if card.card_id in DEFENSIVE_SCHEME_CATALOG
    ) or Counter(_one_call_each())
    total = sum(counts.values())
    return tuple(
        (call, counts[call] / total) for call in DefensiveSchemeAction if call in counts
    )


def calculate_blind_play_estimate(
    state: FootballMatchState,
    play: OffensivePlayAction,
    *,
    offense_side: FootballTeamSide | None = None,
    is_conversion: bool = False,
    card_effects: bool = True,
    offense_copy: FootballCardCopy | None = None,
) -> FootballBlindPlayEstimate:
    """The offense's estimate without knowing the defense's real call.

    Averages ``calculate_match_play_estimate`` over the defending team's possible
    calls, weighted by its whole owned defensive deck. It never reads the active
    call (``current_drive_defensive_scheme``), so changing that call leaves the
    result unchanged. The offense's own players use their real energy; the
    defenders count as fully rested, because their real energy depends on their
    past calls. Previews and AI offense use this; resolution uses the real call
    and everyone's real energy. ``offense_copy`` is the copy to be played (the one
    the engine would play when left out): its own card upgrades and Grows count are
    known to its owner, the call's upgrades never are.
    """
    if not isinstance(state, FootballMatchState):
        raise ValueError("Play estimate requires a FootballMatchState.")
    if not isinstance(play, OffensivePlayAction):
        raise ValueError("Play estimate requires an offensive play.")
    side = offense_side or state.possession
    components = tuple(
        (
            weight,
            calculate_match_play_estimate(
                state, play, scheme=scheme, offense_side=side, is_conversion=is_conversion,
                rested_defense=True,  # their defenders' energy would reveal past calls
                card_effects=card_effects,
                offense_copy=offense_copy,
            ),
        )
        for scheme, weight in defense_call_weights(state, _opponent(side))
    )
    first = components[0][1]
    return FootballBlindPlayEstimate(
        family=first.family,
        components=components,
        player_perks=tuple(
            activation for activation in first.player_perks
            if scheme_keyed_defense(activation) is None
        ),
    )


def blind_player_perks(
    state: FootballMatchState,
    play: OffensivePlayAction,
    *,
    offense_side: FootballTeamSide | None = None,
    is_conversion: bool = False,
) -> tuple[FootballPerkActivation, ...]:
    """``calculate_blind_play_estimate(...).player_perks`` without the estimates:
    the first possible call's perk activations, keeping those whose firing does
    not depend on the call."""
    side = offense_side or state.possession
    scheme = defense_call_weights(state, _opponent(side))[0][0]
    inputs = estimate_perk_inputs(
        state, side, play, scheme, is_conversion=is_conversion, rested_defense=True,
    )
    return tuple(
        activation for activation in inputs.activations
        if scheme_keyed_defense(activation) is None
    )


# Coach-perk effect lines that fire only when the defense's call stops the play;
# the offense must not see them while the defense's call is secret.
SCHEME_KEYED_COACH_EFFECT_PREFIXES = ("Coverage:", "Pressure / Blitz:", "Run Stop:")


def _play_perk_effect_messages(
    estimate: FootballPlayEstimate,
    play: OffensivePlayAction,
    *,
    incomplete: bool,
    turnover: bool,
) -> tuple[str, ...]:
    active = estimate.active_perks
    effects: list[str] = []
    if FootballCoachPerkKind.MATCHED_PASS_INCOMPLETE_BONUS in active:
        effects.append("Coverage: +5 percentage points to incompletion chance")
    if FootballCoachPerkKind.MATCHED_PASS_INTERCEPTION_BONUS in active:
        effects.append("Pressure / Blitz: +5 percentage points to interception chance")
    if FootballCoachPerkKind.FIRST_RUN_YARDS in active:
        effects.append(
            "Ground and Pound: first run attempt used; turnover prevented the bonus"
            if turnover
            else "Ground and Pound: +3 yards on the first run"
        )
    if not incomplete and not turnover:
        if FootballCoachPerkKind.FIRST_COMPLETED_PASS_YARDS in active:
            effects.append("Air Raid: +3 yards on the first completed pass")
        if FootballCoachPerkKind.FIRST_DOWN_PASS_YARDS in active:
            effects.append("Pro Style: +2 yards on a first-down pass")
        if (
            estimate.family in RUN_FAMILIES
            and FootballCoachPerkKind.MATCHED_RUN_YARDS_REDUCTION in active
        ):
            effects.append("Run Stop: -2 yards on a stopped run")
        if FootballCoachPerkKind.FOURTH_DOWN_PLAY_YARDS in active:
            effects.append("Option / Spread: +1 yard on a fourth-down play")
    return tuple(effects)
