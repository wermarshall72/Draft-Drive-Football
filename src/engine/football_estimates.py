"""Play estimates: the real-call estimate used by resolution and the blind estimate used by
previews and AI offense."""

from __future__ import annotations

from collections import Counter
from copy import copy
from dataclasses import dataclass
from functools import lru_cache
from math import isfinite
from typing import Mapping

from src.engine.football import (
    FootballCardCopy,
    FootballDeckState,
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
from src.engine.football_coach_effects import (
    NO_SNAP_CHANGES,
    FootballSnapChanges,
    coach_flat_power,
    coach_play_yards,
    main_lead_power,
    secret_strategy_yards,
    snap_changes,
)
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    OFFENSIVE_PLAY_FAMILIES,
    PASS_FAMILIES,
    DefensiveSchemeAction,
    FootballCardFamily,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction,
    plain_call,
)
from src.engine.football_fatigue import match_energy
from src.engine.football_head_coaches import add_head_coaches
from src.engine.football_matchup import FootballMatchupPower, calculate_matchup_power
from src.engine.football_perk_context import (
    NO_PERK_INPUTS,
    FootballPerkEstimateInputs,
    estimate_perk_inputs,
)
from src.engine.football_player_catalog import (
    PLAYER_BASE_POWER,
    PLAYER_BASE_STAMINA,
    PLAYER_BASE_BIG_PLAY,
)
from src.engine.football_roster import (
    MAX_BIG_PLAY,
    FootballCoach,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)
from src.engine.football_rules import (
    BIG_PLAY_LOSS_SHARE,
    BIG_PLAY_TURNOVER_SHARE,
    MAX_BREAKAWAY_PROBABILITY,
    MAX_LOSS_PROBABILITY,
    FAMILY_PROFILES,
    MATCHUP_INCOMPLETE_SENSITIVITY,
    MAX_COACH_RISK_REDUCTION,
    MAX_INCOMPLETE_PROBABILITY,
    MAX_PLAY_YARDAGE,
    MAX_TURNOVER_PROBABILITY,
    MIN_INCOMPLETE_PROBABILITY,
    MIN_PLAY_YARDAGE,
    OFFENSIVE_BASELINE_YARDAGE_BONUS,
    POWER_YARDAGE_MULTIPLIER,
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
    # How much of the turnover and loss chances the call's lead adds by having more Big Play
    # than an average player.
    big_play_turnover: float = 0.0
    big_play_loss: float = 0.0
    # Player perks that would work on this snap.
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


def calculate_play_estimate(
    offense_roster: FootballRoster,
    defense_roster: FootballRoster,
    play: OffensivePlayAction,
    scheme: DefensiveSchemeAction,
    *,
    offense_energy: Mapping[FootballPosition, float] | None = None,
    defense_energy: Mapping[FootballPosition, float] | None = None,
    yardage_bonus: float = 0.0,
    completion_bonus: float = 0.0,
    offense_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = (),
    defense_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = (),
    perk_inputs: FootballPerkEstimateInputs = NO_PERK_INPUTS,
    offense_card_power: float = 0.0,
    defense_card_power: float = 0.0,
    offense_card_big_play: float = 0.0,
    average_offense_big_play: bool = False,
    average_defense_big_play: bool = False,
    changes: FootballSnapChanges = NO_SNAP_CHANGES,
) -> FootballPlayEstimate:
    """The estimate for ``play`` into ``scheme``. The ``*_card_power`` and
    ``offense_card_big_play`` arguments are the cards' situational effects
    (``football_card_effects``): flat power for the card's lead, and Big Play for the
    play's. The ``average_*`` flags count that side's lead as having average Big Play: both
    on a try, and the defense's whenever the call is secret. ``changes`` is what both teams'
    coaches do to the snap's chances; its Big Play works like the lead's own, within the
    stat's limit."""
    if not isinstance(perk_inputs, FootballPerkEstimateInputs):
        raise ValueError("Player-perk inputs must be FootballPerkEstimateInputs.")
    if not (
        isfinite(yardage_bonus) and isfinite(completion_bonus)
        and isfinite(offense_card_power) and isfinite(defense_card_power)
        and isfinite(offense_card_big_play)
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
        offense_card_power=offense_card_power,
        defense_card_power=defense_card_power,
    )
    definition = OFFENSIVE_PLAY_CATALOG[play.value]
    profile = FAMILY_PROFILES[definition.family]
    level = matchup.result.level
    # Each lead's Big Play against an average player's.
    offense_big_play = PLAYER_BASE_BIG_PLAY if average_offense_big_play else max(
        0.0,
        _coached_big_play(offense_roster.players[definition.lead].big_play, changes.offense_big_play)
        + offense_card_big_play,
    )
    wrecks = (
        PLAYER_BASE_BIG_PLAY if average_defense_big_play
        else defense_roster.players[DEFENSIVE_SCHEME_CATALOG[scheme.value].lead].big_play
    ) - PLAYER_BASE_BIG_PLAY
    yards = (
        profile.gain[level]
        + OFFENSIVE_BASELINE_YARDAGE_BONUS
        + matchup.edge * POWER_YARDAGE_MULTIPLIER
        + yardage_bonus
        + completion_bonus
        + perk_inputs.yards
    )
    turnover_scale = 1.0
    incomplete = 0.0
    if definition.family in PASS_FAMILIES:
        turnover_scale = 1.0 - min(MAX_COACH_RISK_REDUCTION, coach_upgrade_magnitude(
            offense_coach_upgrades, FootballCoachUpgradeKind.INTERCEPTION_RISK_REDUCTION,
        ))
        incomplete = _clamp(
            profile.incomplete[level]
            - matchup.edge * MATCHUP_INCOMPLETE_SENSITIVITY / 100.0
            + changes.incomplete,
            MIN_INCOMPLETE_PROBABILITY,
            MAX_INCOMPLETE_PROBABILITY,
        )

    def turnover(extra: float) -> float:
        return _clamp((profile.turnover[level] + perk_inputs.turnover + changes.turnover + extra) * turnover_scale,
                      0.0, MAX_TURNOVER_PROBABILITY)

    def loss(extra: float) -> float:
        return _clamp(profile.loss[level] + changes.loss + extra, 0.0, MAX_LOSS_PROBABILITY)

    turnover_chance = turnover(BIG_PLAY_TURNOVER_SHARE * wrecks)
    loss_chance = loss(BIG_PLAY_LOSS_SHARE * wrecks)
    return FootballPlayEstimate(
        matchup,
        definition.family,
        _clamp(yards, MIN_PLAY_YARDAGE, MAX_PLAY_YARDAGE),
        profile.spread,
        turnover_chance,
        loss_chance,
        incomplete,
        _clamp(
            profile.breakaway[level] * offense_big_play / PLAYER_BASE_BIG_PLAY + perk_inputs.breakaway,
            0.0, MAX_BREAKAWAY_PROBABILITY,
        ),
        max(0.0, turnover_chance - turnover(0.0)),
        max(0.0, loss_chance - loss(0.0)),
        perk_inputs.activations,
    )


def _coached_big_play(stat: float, bonus: float) -> float:
    """A lead's Big Play with a coach's on top: it can't lift the stat past its limit."""
    return min(MAX_BIG_PLAY, stat + bonus) if bonus else stat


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
    (their energy would reveal past calls) with average Big Play, and the call's own
    effect and its lead's perks are left out, and so are
    the coaches that look back at its calls: Same Defense, New Defense, Film Loop, and Disguise (they would
    reveal the call). The play's effect is always in, unless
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
    if not (rested_defense or is_conversion):
        coach_yards -= secret_strategy_yards(state, defending, active_scheme)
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
        perk_inputs=add_head_coaches(
            estimate_perk_inputs(
                state, side, play, active_scheme, is_conversion=is_conversion, blind=rested_defense,
            ),
            state, side, play, active_scheme, is_conversion=is_conversion, blind=rested_defense,
            card_turnover=defense_effect.turnover if defense_effect is not None else 0.0,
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
            + main_lead_power(state, side, OFFENSIVE_PLAY_CATALOG[play.value].lead)
        ),
        defense_card_power=(
            (defense_effect.power if defense_effect is not None else 0.0)
            + coach_flat_power(state, defending)
            + copy_power_bonus(defense_copy)
        ),
        offense_card_big_play=offense_effect.big_play,
        # Tries ignore Big Play; the offense's view never reads the secret call's lead's.
        average_offense_big_play=is_conversion,
        average_defense_big_play=is_conversion or rested_defense,
        changes=snap_changes(state, play, side, is_conversion=is_conversion),
    )


@dataclass(frozen=True)
class FootballBlindPlayEstimate:
    """The offense's expected result when it cannot see the defense's call.

    ``components`` pairs each defense call the defending team owns (the play it stops
    and its lead) with its share of that team's whole owned defensive deck and the
    ordinary estimate against it. Every figure is the weighted average of those estimates.
    ``player_perks`` is the offense's own.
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

    @property
    def breakaway_probability(self) -> float:
        """The chance of a big play, once the play gains at all."""
        return self._average(lambda estimate: estimate.breakaway_probability)

    def first_down_probability(self, yards_to_go: float) -> float:
        return self._average(lambda estimate: estimate.first_down_probability(yards_to_go))


def open_big_play_chance(
    state: FootballMatchState, play: OffensivePlayAction, offense_side: FootballTeamSide,
    *, offense_copy: FootballCardCopy | None = None,
) -> float:
    """The chance ``play`` breaks for a big play when the defense call doesn't stop or slow
    it, with the lead's Big Play, their perks, and the card's effect in. It never reads the
    call in force: the call here is just one that leaves the play open."""
    is_run = OFFENSIVE_PLAY_CATALOG[play.value].family.is_run
    scheme = next(definition.action for definition in DEFENSIVE_SCHEME_CATALOG.values()
                  if definition.family.is_run is not is_run)
    return calculate_match_play_estimate(
        state, play, scheme=scheme, offense_side=offense_side, rested_defense=True,
        offense_copy=offense_copy,
    ).breakaway_probability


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
                big_play=PLAYER_BASE_BIG_PLAY, stamina=PLAYER_BASE_STAMINA,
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
    past calls, and with average Big Play. AI offense uses this; resolution uses the real call
    and everyone's real energy. ``offense_copy`` is the copy to be played (the one
    the engine would play when left out): its own card upgrades and Grows count are
    known to its owner, the call's upgrades never are. The human's previews hide more: see
    ``calculate_preview_play_estimate``.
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
        player_perks=first.player_perks,
    )


# Rival assistant coaches that work against only runs or only passes: a preview that counted
# one would say what the rival built its defense to stop.
_ONE_KIND_DEFENSE_COACHES = frozenset((
    FootballCoachUpgradeKind.DEFENSIVE_IDENTITY_YARDS,
    FootballCoachUpgradeKind.RIVAL_RUN_LOSS, FootballCoachUpgradeKind.RIVAL_RUN_FUMBLE,
    FootballCoachUpgradeKind.RIVAL_PASS_INCOMPLETE, FootballCoachUpgradeKind.RIVAL_PASS_SACK,
))


def calculate_preview_play_estimate(
    state: FootballMatchState,
    play: OffensivePlayAction,
    *,
    is_conversion: bool = False,
    offense_copy: FootballCardCopy | None = None,
) -> FootballBlindPlayEstimate:
    """What the human (Team A) is shown for ``play``: the blind estimate, also blind to what
    defense the rival built (plan step 32). It averages a call on each play evenly, whatever
    the rival's deck holds, and leaves out its assistant coaches that work against only runs or
    only passes."""
    unseen = copy(state)  # not ``replace``: a preview needs no second check of the whole match
    object.__setattr__(unseen, "team_b_defense_deck", None)
    object.__setattr__(unseen, "team_b_coach_upgrades", tuple(
        effect for effect in state.team_b_coach_upgrades if effect.kind not in _ONE_KIND_DEFENSE_COACHES))
    return calculate_blind_play_estimate(
        unseen, play, offense_side=FootballTeamSide.TEAM_A, is_conversion=is_conversion, offense_copy=offense_copy,
    )
