"""Play estimates: the real-call estimate used by resolution and the blind estimate used by
previews and AI offense."""

from __future__ import annotations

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
from src.engine.football_coach_effects import coach_play_yards, halftime_power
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
    OffensivePlayAction,
    matchup_for_scheme,
)
from src.engine.football_fatigue import match_energy
from src.engine.football_matchup import FootballMatchupPower, calculate_matchup_power
from src.engine.football_perk_context import (
    NO_PERK_INPUTS,
    FootballPerkEstimateInputs,
    estimate_perk_inputs,
    scheme_keyed_defense,
)
from src.engine.football_roster import (
    FootballCoach,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)
from src.engine.football_rules import (
    _BASE_YARDAGE,
    FAMILY_PROFILES,
    MATCHUP_INCOMPLETE_SENSITIVITY,
    MATCHUP_TURNOVER_SENSITIVITY,
    MAX_COACH_RISK_REDUCTION,
    MAX_COACH_YARDAGE_DELTA,
    MAX_FUMBLE_PROBABILITY,
    MAX_INCOMPLETE_PROBABILITY,
    MAX_INTERCEPTION_PROBABILITY,
    MAX_PLAY_YARDAGE,
    MIN_FUMBLE_PROBABILITY,
    MIN_INCOMPLETE_PROBABILITY,
    MIN_INTERCEPTION_PROBABILITY,
    MIN_PLAY_YARDAGE,
    MIN_PLAY_YARDAGE_SPREAD,
    OFFENSIVE_BASELINE_YARDAGE_BONUS,
    PLAY_DEFENSE_BASELINE_YARDAGE_REDUCTION,
    POWER_YARDAGE_MULTIPLIER,
    VOLATILITY_SPREAD_MULTIPLIER,
    _clamp,
    _opponent,
    coach_upgrade_magnitude,
    coach_volatility_multiplier,
)
from src.engine.football_setups import NO_SETUP, setup_effect


@dataclass(frozen=True)
class FootballPlayEstimate:
    """Expected play result from the same matchup and risk model as resolution."""

    matchup: FootballMatchupPower
    family: FootballCardFamily
    yards_on_success: float
    yardage_spread: float
    incomplete_probability: float
    turnover_probability: float
    interception_return_yards: float = 0.0
    active_perks: frozenset[FootballCoachPerkKind] = frozenset()
    # Player perks that shaped this estimate (power, counters, yards, odds).
    player_perks: tuple[FootballPerkActivation, ...] = ()
    # A stopped pass is sacked before the throw with this chance (never on a 2-pt try).
    sack_probability: float = 0.0
    # Setups (docs/strategy-proposal.md §5) multiply the breakaway chance.
    breakaway_scale: float = 1.0

    def big_play_chances(self) -> tuple[float, float]:
        """(loss chance, breakaway chance) on a clean run or catch."""
        profile = FAMILY_PROFILES[self.family]
        stopped = self.matchup.scheme_matches_play
        loss = profile.loss_probability(stopped)
        return loss, min(1.0 - loss, profile.breakaway_probability(stopped) * self.breakaway_scale)

    @property
    def clean_yards(self) -> float:
        """Expected yards of a clean run or catch, losses and breakaways included."""
        profile = FAMILY_PROFILES[self.family]
        loss, breakaway = self.big_play_chances()
        low, high = profile.breakaway_yards
        return (
            (1.0 - loss - breakaway) * self.yards_on_success
            - loss * (1.0 + profile.max_loss) / 2.0
            + breakaway * max(self.yards_on_success, (low + high) / 2.0)
        )

    @property
    def expected_yards(self) -> float:
        if self.family in PASS_FAMILIES:
            thrown = (
                self.clean_yards
                * (1.0 - self.incomplete_probability)
                * (1.0 - self.turnover_probability)
            )
            sack_yards = -(1.0 + FAMILY_PROFILES[self.family].max_sack) / 2.0
            return (1.0 - self.sack_probability) * thrown + self.sack_probability * sack_yards
        lower = self.yards_on_success - self.yardage_spread
        upper = self.yards_on_success + self.yardage_spread
        if upper <= 0:
            fumble_yards = self.yards_on_success
        elif lower >= 0:
            fumble_yards = 0.0
        else:
            fumble_yards = -(lower * lower) / (4.0 * self.yardage_spread)
        return (
            self.clean_yards * (1.0 - self.turnover_probability)
            + fumble_yards * self.turnover_probability
        )

    def first_down_probability(self, yards_to_go: float) -> float:
        if yards_to_go <= 0:
            raise ValueError("First-down distance must be positive.")
        if yards_to_go <= self.yards_on_success - self.yardage_spread:
            normal_probability = 1.0
        elif yards_to_go >= self.yards_on_success + self.yardage_spread:
            normal_probability = 0.0
        else:
            normal_probability = (
                self.yards_on_success + self.yardage_spread - yards_to_go
            ) / (2 * self.yardage_spread)
        loss, breakaway = self.big_play_chances()
        low, high = FAMILY_PROFILES[self.family].breakaway_yards
        breakaway_probability = (
            1.0 if yards_to_go <= low else _clamp((high - yards_to_go) / (high - low), 0.0, 1.0)
        )
        yardage_probability = (
            (1.0 - loss - breakaway) * normal_probability
            + breakaway * max(normal_probability, breakaway_probability)
        )
        return (1.0 - self.sack_probability) * yardage_probability * (
            1.0
            - self.incomplete_probability
            - (1.0 - self.incomplete_probability) * self.turnover_probability
        )


def _play_risk_probabilities(
    play: OffensivePlayAction,
    matchup: FootballMatchupPower,
    *,
    incomplete_bonus: float = 0.0,
    turnover_bonus: float = 0.0,
    interception_risk_reduction: float = 0.0,
) -> tuple[float, float]:
    """(incompletion, conditional turnover) chances from the family profile."""
    power_total = max(1.0, matchup.offense + matchup.defense)
    defensive_edge = (matchup.defense - matchup.offense) / power_total
    family = OFFENSIVE_PLAY_FAMILIES[play]
    profile = FAMILY_PROFILES[family]
    stopped = matchup.scheme_matches_play
    stopped_turnover = profile.stopped_turnover if stopped else 0.0
    if family in RUN_FAMILIES:
        fumble = (
            profile.fumble
            + defensive_edge * MATCHUP_TURNOVER_SENSITIVITY
            + stopped_turnover
            + turnover_bonus
        )
        return 0.0, _clamp(fumble, MIN_FUMBLE_PROBABILITY, MAX_FUMBLE_PROBABILITY)
    incomplete = (
        profile.incomplete
        + defensive_edge * MATCHUP_INCOMPLETE_SENSITIVITY
        + (profile.stopped_incomplete if stopped else 0.0)
        + incomplete_bonus
    )
    interception = (
        profile.interception
        + defensive_edge * MATCHUP_TURNOVER_SENSITIVITY
        + stopped_turnover
        + turnover_bonus
    )
    incomplete = _clamp(incomplete, MIN_INCOMPLETE_PROBABILITY, MAX_INCOMPLETE_PROBABILITY)
    interception = _clamp(interception, MIN_INTERCEPTION_PROBABILITY, MAX_INTERCEPTION_PROBABILITY)
    interception = _clamp(
        interception
        * (1.0 - min(interception_risk_reduction, MAX_COACH_RISK_REDUCTION)),
        0.0,
        MAX_INTERCEPTION_PROBABILITY,
    )
    return incomplete, interception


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
        and play in matchup_for_scheme(scheme)[1]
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
        and play in matchup_for_scheme(scheme)[1]
        and defense_perk.kind
        is FootballCoachPerkKind.MATCHED_PASS_INCOMPLETE_BONUS
    ):
        active.add(defense_perk.kind)
        incomplete_bonus += defense_perk.value
    if (
        not is_run
        and defense_perk is not None
        and play in matchup_for_scheme(scheme)[1]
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
    (``football_card_effects``): flat power for each of the card's players, and a
    multiplier on the offense players' volatility."""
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
    offense_players = [
        offense_roster.players[position]
        for position in OFFENSIVE_PLAY_CATALOG[play.value].contributors
    ]
    defense_players = [
        defense_roster.players[position]
        for position in DEFENSIVE_SCHEME_CATALOG[scheme.value].contributors
    ]
    offense_volatility_multiplier = coach_volatility_multiplier(offense_coach_upgrades, offense=True)
    defense_volatility_multiplier = coach_volatility_multiplier(defense_coach_upgrades, offense=False)
    spread = max(
        MIN_PLAY_YARDAGE_SPREAD,
        (
            sum([player.volatility for player in offense_players])
            * offense_volatility_multiplier
            * offense_volatility_scale
            / len(offense_players)
            + sum([player.volatility for player in defense_players])
            * defense_volatility_multiplier
            / len(defense_players)
        )
        * VOLATILITY_SPREAD_MULTIPLIER,
    ) + FAMILY_PROFILES[OFFENSIVE_PLAY_CATALOG[play.value].family].spread
    offensive_family = OFFENSIVE_PLAY_CATALOG[play.value].family
    # Setups and repeats from this drive's previous snap (§5); never on a 2-pt try.
    setup = NO_SETUP if is_conversion else setup_effect(drive_events, play)
    family_yardage_delta = coach_upgrade_magnitude(
        offense_coach_upgrades,
        FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
        family=offensive_family,
    )
    yards = (
        _BASE_YARDAGE[play]
        - PLAY_DEFENSE_BASELINE_YARDAGE_REDUCTION
        + OFFENSIVE_BASELINE_YARDAGE_BONUS
        + (matchup.offense - matchup.defense) * POWER_YARDAGE_MULTIPLIER
        - (
            FAMILY_PROFILES[offensive_family].stopped_yards
            if matchup.scheme_matches_play
            else -FAMILY_PROFILES[offensive_family].open_yards
        )
        + yardage_bonus
        + completion_bonus
        + contextual_yardage_bonus
        + perk_inputs.yards
        + setup.yards
    )
    family_yardage_multiplier = _clamp(
        1.0 + (
            family_yardage_delta
            if yards >= 0.0
            else -family_yardage_delta
        ),
        1.0 - MAX_COACH_YARDAGE_DELTA,
        1.0 + MAX_COACH_YARDAGE_DELTA,
    )
    yards *= family_yardage_multiplier
    yards = _clamp(yards, MIN_PLAY_YARDAGE, MAX_PLAY_YARDAGE)
    interception_risk_reduction = coach_upgrade_magnitude(
        offense_coach_upgrades,
        FootballCoachUpgradeKind.INTERCEPTION_RISK_REDUCTION,
    )
    incomplete, conditional_turnover = _play_risk_probabilities(
        play,
        matchup,
        incomplete_bonus=incomplete_bonus + perk_inputs.incomplete + setup.incomplete,
        turnover_bonus=turnover_bonus + perk_inputs.interception,
        interception_risk_reduction=interception_risk_reduction,
    )
    return FootballPlayEstimate(
        matchup,
        OFFENSIVE_PLAY_CATALOG[play.value].family,
        yards,
        spread,
        incomplete,
        conditional_turnover,
        interception_return_yards,
        active_perks,
        perk_inputs.activations,
        sack_probability=(
            0.0 if is_conversion
            else FAMILY_PROFILES[offensive_family].sack_probability(matchup.scheme_matches_play)
        ),
        breakaway_scale=setup.breakaway,
    )


@lru_cache(maxsize=None)
def calculate_standardized_play_estimate(
    play: OffensivePlayAction,
) -> FootballPlayEstimate:
    """Estimate a card against equal, rested, uncoached players and a non-counter."""
    if not isinstance(play, OffensivePlayAction):
        raise ValueError("Standardized play estimate requires an OffensivePlayAction.")

    def neutral_roster(name: str) -> FootballRoster:
        players = {
            position: FootballPlayer(
                name=f"{name} {position.value}",
                position=position,
                power=10.0,
                volatility=0.0,
                stamina=1.0,
            )
            for position in FootballPosition
        }
        return FootballRoster(
            team_name=name,
            players=players,
            coach=FootballCoach(f"{name} Coach"),
            special_teams=FootballSpecialTeams(f"{name} Special Teams"),
        )

    family = OFFENSIVE_PLAY_FAMILIES[play]
    scheme = next(
        scheme
        for scheme, scheme_family in DEFENSIVE_SCHEME_FAMILIES.items()
        if scheme_family is not family
    )
    return calculate_play_estimate(
        neutral_roster("Neutral Offense"),
        neutral_roster("Neutral Defense"),
        play,
        scheme,
        down=1,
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
    # Plan step 22F's coach upgrades read only public facts (score, down, this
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
        # Halftime Adjustments' flat power rides with the cards' (before energy).
        offense_card_power=(
            offense_effect.power + halftime_power(state, side) + copy_power_bonus(offense_copy)
        ),
        defense_card_power=(
            (defense_effect.power if defense_effect is not None else 0.0)
            + halftime_power(state, defending)
            + copy_power_bonus(defense_copy)
        ),
        offense_volatility_scale=offense_effect.volatility_scale,
    )


@dataclass(frozen=True)
class FootballBlindPlayEstimate:
    """The offense's expected result when it cannot see the defense's call.

    ``components`` pairs each defense-call family the defending team owns with its
    share of that team's whole owned defensive deck and the ordinary estimate
    against that family. Every figure is the weighted average of those estimates.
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
    def sack_probability(self) -> float:
        return self._average(lambda estimate: estimate.sack_probability)

    def first_down_probability(self, yards_to_go: float) -> float:
        return self._average(lambda estimate: estimate.first_down_probability(yards_to_go))


def defense_call_weights(
    state: FootballMatchState, defense_side: FootballTeamSide
) -> tuple[tuple[DefensiveSchemeAction, float], ...]:
    """One representative call per family the defense owns, weighted by its copies.

    Counts every owned scheme copy in the defending team's deck (never its hand or
    its active call). Without a deck, each family counts once.
    """
    deck = getattr(state, f"{defense_side.value}_defense_deck")
    counts: dict[FootballCardFamily, int] = {}
    representative: dict[FootballCardFamily, DefensiveSchemeAction] = {}
    if isinstance(deck, FootballDeckState):
        for card in deck.owned:
            definition = DEFENSIVE_SCHEME_CATALOG.get(card.card_id)
            if definition is None:
                continue
            family = DEFENSIVE_SCHEME_FAMILIES[definition.action]
            counts[family] = counts.get(family, 0) + 1
            representative.setdefault(family, definition.action)
    if not counts:
        for scheme, family in DEFENSIVE_SCHEME_FAMILIES.items():
            if family not in counts:
                counts[family] = 1
                representative[family] = scheme
    total = sum(counts.values())
    return tuple(
        (representative[family], counts[family] / total)
        for family in FootballCardFamily
        if family in counts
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
