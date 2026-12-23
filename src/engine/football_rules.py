"""Match rule constants, play-family profiles, coach-upgrade math, and small shared helpers."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from types import MappingProxyType

from src.engine.football_coaches import OFFENSIVE_POSITIONS, coaches_for_assignment
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    PASS_FAMILIES,
    DefensiveSchemeAction,
    FootballBonusCardAction,
    FootballCardFamily,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction,
    matchup_for_scheme,
)
from src.engine.football_player_catalog import coached_player_power
from src.engine.football_roster import FootballPlayer, FootballRoster

REGULATION_PERIOD_SECONDS = 720  # 12-minute halves (strategy step 6)
# College overtime (plan step 15) has no clock: every overtime period (one
# round, a drive for each team) holds this nominal value, which never runs.
OVERTIME_PERIOD_SECONDS = 240
# Every overtime drive starts 1st and 10 at the opponent's 25.
OVERTIME_START_YARDS = 75.0
# The coin toss's own stream (seeded from the match seed, saved), so the toss
# never moves the play RNG.
TOSS_RNG_SALT = 0xC014
FIRST_DOWN_YARDS = 10.0
GOAL_LINE_YARDS = 100.0
FIELD_GOAL_DISTANCE_BUFFER = 10.0

# Broad historical distance bands shape this provisional curve; it is not a
# verified 2022-2024 FBS distance-stratified aggregate.
FIELD_GOAL_POINTS = 3
TOUCHDOWN_POINTS = 6
SAFETY_POINTS = 2
INCOMPLETE_PASS_CLOCK_SECONDS = 5
PUNT_CLOCK_SECONDS = 10
FIELD_GOAL_CLOCK_SECONDS = 5
# Appended to a discard bonus card's event description when the opponent's
# defensive hand was already empty (the strip then says so).
NOTHING_TO_DISCARD = "Nothing to discard."
KICKOFF_CLOCK_SECONDS = 10
BONUS_CARD_CLOCK_SECONDS = 10
# The two-minute warning (plan step 14): in each regulation half the first
# clock-using action that starts above 2:00 and would end at or below it stops
# the clock at exactly 2:00 (``run_clock``).
TWO_MINUTE_WARNING_SECONDS = 120
KICKOFF_GROSS_YARDS = 65.0
PUNT_GROSS_MEAN_YARDS = 43.0
PUNT_GROSS_STANDARD_DEVIATION = 5.0
PUNT_RETURN_CHANCE = 0.48
PUNT_RETURN_MEAN_YARDS = 8.0
PUNT_RETURN_STANDARD_DEVIATION = 4.0
PUNT_BLOCK_CHANCE = 0.007
FIELD_GOAL_BLOCK_CHANCE = 0.005
BLOCKED_KICK_RECOVERY_CHANCE = 0.5
BLOCKED_KICK_OWN_RECOVERY_MEAN_YARDS = 4.0
BLOCKED_KICK_OWN_RECOVERY_STANDARD_DEVIATION = 3.0
BLOCKED_KICK_RETURN_MEAN_YARDS = 15.0
BLOCKED_KICK_RETURN_STANDARD_DEVIATION = 8.0
EXTRA_POINT_BLOCK_CHANCE = 0.003
KICKOFF_TOUCHBACK_CHANCE = 0.58
KICKOFF_RETURN_MEAN_YARDS = 25.0
KICKOFF_RETURN_STANDARD_DEVIATION = 6.0
KICKOFF_RETURN_TOUCHDOWN_CHANCE = 0.002
EXTRA_POINT_SUCCESS_CHANCE = 0.94
TWO_POINT_RETURN_TOUCHDOWN_CHANCE = 0.01
TOUCHBACK_START_YARDS = 25.0
MIN_PLAY_YARDAGE_SPREAD = 1.0
VOLATILITY_SPREAD_MULTIPLIER = 6.0
MAX_COACH_POWER_BONUS = 0.20
MAX_COACH_STAMINA_BONUS = 0.30
MAX_COACH_YARDAGE_DELTA = 0.50
MAX_COACH_RISK_REDUCTION = 0.75
MIN_COACH_CLOCK_MULTIPLIER = 0.75
MAX_COACH_CLOCK_MULTIPLIER = 1.25
# Plan step 22F's situational coach upgrades (``football_coach_effects``).
MAX_FAMILY_VARIETY_YARDS = 5.0  # Multiple Looks' cap
IDENTITY_MIN_COPIES = 6  # Identity Offense / Defense: owned copies of a kind to switch on
# Plan step 22K's coaches.
MAX_FIRST_DOWN_YARDS = 3.0  # Keep the Chains' cap
SMALL_PLAYBOOK_MAX_CARDS = 8  # Small Playbook is on at this many offensive cards or fewer
WAR_CHEST_AP_STEP = 5  # War Chest: one step of power per this much saved AP
MAX_WAR_CHEST_POWER = 5.0
MAX_WIN_STREAK_POWER = 5.0
MAX_COACH_OF_THE_YEAR_POWER = 8.0
# Special Teams Coach's other two effects (its magnitude is the return yards).
SPECIAL_TEAMS_FIELD_GOAL_BONUS = 0.05
SPECIAL_TEAMS_BLOCK_REDUCTION = 0.25
MATCHED_SCHEME_DEFENSE_MULTIPLIER = 1.12
MATCHED_SCHEME_OFFENSE_MULTIPLIER = 0.96


PLAY_DEFENSE_BASELINE_YARDAGE_REDUCTION = 0.0
# The one global offense dial: yards added to every card's base yards.
OFFENSIVE_BASELINE_YARDAGE_BONUS = 0.0
POWER_YARDAGE_MULTIPLIER = 0.16


MATCHUP_INCOMPLETE_SENSITIVITY = 0.16
MATCHUP_TURNOVER_SENSITIVITY = 0.04


MIN_PLAY_YARDAGE = -5.0
MAX_PLAY_YARDAGE = 25.0
MAX_NONSCORING_RETURN_FIELD_POSITION = GOAL_LINE_YARDS - 1.0
MIN_INCOMPLETE_PROBABILITY = 0.08
MAX_INCOMPLETE_PROBABILITY = 0.65
MIN_INTERCEPTION_PROBABILITY = 0.005
MAX_INTERCEPTION_PROBABILITY = 0.12
MIN_FUMBLE_PROBABILITY = 0.003
MAX_FUMBLE_PROBABILITY = 0.10


@dataclass(frozen=True)
class FootballFamilyProfile:
    """One play family's risk and big-play model (docs/play-rebalance-proposal.md §1).

    ``spread`` adds to the players' volatility spread on the normal gain. Runs use
    ``fumble``; passes use ``incomplete`` and ``interception``. A clean run (no
    fumble) loses yards with ``loss_chance`` (1 to ``max_loss`` yards); a clean run
    or catch breaks away with ``breakaway_chance``, gaining a uniform roll in
    ``breakaway_yards``. When the defense call stops the family, the normal gain
    drops by ``stopped_yards``, turnovers rise by ``stopped_turnover``, losses by
    ``stopped_loss``, and the breakaway chance is multiplied by
    ``stopped_breakaway``; a stopped pass is sacked with ``stopped_sack`` before
    the throw (1 to ``max_sack`` yards). When the call does not stop the family
    the normal gain rises by ``open_yards`` (docs/strategy-proposal.md §4).
    """

    spread: float
    breakaway_chance: float
    breakaway_yards: tuple[float, float]
    incomplete: float = 0.0
    interception: float = 0.0
    fumble: float = 0.0
    loss_chance: float = 0.0
    max_loss: float = 0.0
    stopped_yards: float = 0.5
    stopped_incomplete: float = 0.04
    stopped_turnover: float = 0.005
    stopped_loss: float = 0.0
    stopped_breakaway: float = 0.5
    open_yards: float = 0.0
    stopped_sack: float = 0.0
    max_sack: float = 0.0

    def sack_probability(self, stopped: bool) -> float:
        return self.stopped_sack if stopped else 0.0

    def loss_probability(self, stopped: bool) -> float:
        return self.loss_chance + (self.stopped_loss if stopped else 0.0)

    def breakaway_probability(self, stopped: bool) -> float:
        return self.breakaway_chance * (self.stopped_breakaway if stopped else 1.0)


FAMILY_PROFILES = MappingProxyType({
    FootballCardFamily.TOSS_RUN: FootballFamilyProfile(
        spread=2.5, breakaway_chance=0.04, breakaway_yards=(15.0, 50.0),
        fumble=0.015, loss_chance=0.08, max_loss=5.0, open_yards=0.5,
        stopped_yards=2.0, stopped_turnover=0.015, stopped_loss=0.17, stopped_breakaway=0.4,
    ),
    FootballCardFamily.OPTION: FootballFamilyProfile(
        spread=3.0, breakaway_chance=0.04, breakaway_yards=(15.0, 55.0),
        fumble=0.02, loss_chance=0.08, max_loss=5.0, open_yards=0.5,
        stopped_yards=3.0, stopped_turnover=0.035, stopped_loss=0.24, stopped_breakaway=0.25,
    ),
    FootballCardFamily.INSIDE_RUN: FootballFamilyProfile(
        spread=1.5, breakaway_chance=0.025, breakaway_yards=(15.0, 45.0),
        fumble=0.012, loss_chance=0.06, max_loss=4.0, open_yards=0.25,
        stopped_yards=1.5, stopped_turnover=0.01, stopped_loss=0.12, stopped_breakaway=0.5,
    ),
    FootballCardFamily.SCREEN_PASS: FootballFamilyProfile(
        spread=3.0, breakaway_chance=0.035, breakaway_yards=(15.0, 50.0),
        incomplete=0.14, interception=0.012, open_yards=0.5,
        stopped_yards=2.0, stopped_incomplete=0.06, stopped_turnover=0.015,
        stopped_breakaway=0.4, stopped_sack=0.16, max_sack=5.0,
    ),
    FootballCardFamily.PA_PASS: FootballFamilyProfile(
        spread=3.0, breakaway_chance=0.05, breakaway_yards=(20.0, 55.0),
        incomplete=0.30, interception=0.025, open_yards=0.5,
        stopped_yards=1.5, stopped_incomplete=0.08, stopped_turnover=0.02,
        stopped_breakaway=0.4, stopped_sack=0.09, max_sack=7.0,
    ),
    FootballCardFamily.DEEP_PASS: FootballFamilyProfile(
        spread=5.0, breakaway_chance=0.09, breakaway_yards=(25.0, 75.0),
        incomplete=0.45, interception=0.045, open_yards=0.75,
        stopped_yards=2.0, stopped_incomplete=0.08, stopped_turnover=0.03,
        stopped_breakaway=0.3, stopped_sack=0.05, max_sack=8.0,
    ),
})


_OFFENSIVE_EXTRA_DRAW_ACTIONS = frozenset(
    (
        FootballBonusCardAction.OFFENSIVE_DRAW,
        FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
    )
)
_PASS_PLAYS = frozenset(
    definition.action
    for definition in OFFENSIVE_PLAY_CATALOG.values()
    if definition.family in PASS_FAMILIES
)
_BASE_YARDAGE = {
    definition.action: definition.base_yards
    for definition in OFFENSIVE_PLAY_CATALOG.values()
}


def coach_upgrade_magnitude(
    upgrades: tuple[FootballCoachUpgradeEffect, ...],
    kind: FootballCoachUpgradeKind,
    *,
    family: FootballCardFamily | None = None,
) -> float:
    # Most teams own no upgrades; answer that without hashing anything.
    if upgrades == () and isinstance(kind, FootballCoachUpgradeKind):
        return 0
    # Cached: it runs for every player of every estimate. The key holds the
    # argument types so a value merely equal to an enum member is still rejected.
    try:
        return _coach_upgrade_magnitude(
            upgrades, kind, family, (type(upgrades), type(kind), type(family)),
        )
    except TypeError:  # unhashable arguments: validate (and reject) uncached
        return _coach_upgrade_magnitude.__wrapped__(upgrades, kind, family, ())


@lru_cache(maxsize=1024)
def _coach_upgrade_magnitude(
    upgrades: tuple[FootballCoachUpgradeEffect, ...],
    kind: FootballCoachUpgradeKind,
    family: FootballCardFamily | None,
    _types: tuple[type, ...],
) -> float:
    if (
        not isinstance(upgrades, tuple)
        or any(not isinstance(upgrade, FootballCoachUpgradeEffect) for upgrade in upgrades)
        or not isinstance(kind, FootballCoachUpgradeKind)
    ):
        raise ValueError("Coach effect lookup requires typed immutable upgrades.")
    return sum(
        upgrade.magnitude
        for upgrade in upgrades
        if upgrade.kind is kind
        and (family is None or upgrade.family is family)
    )


def coach_power_multiplier(
    upgrades: tuple[FootballCoachUpgradeEffect, ...], *, offense: bool
) -> float:
    kind = (FootballCoachUpgradeKind.OFFENSE_POWER_BOOST if offense
            else FootballCoachUpgradeKind.DEFENSE_POWER_BOOST)
    return 1.0 + min(MAX_COACH_POWER_BONUS, coach_upgrade_magnitude(upgrades, kind))


def coach_stamina_bonus(
    upgrades: tuple[FootballCoachUpgradeEffect, ...], *, offense: bool
) -> float:
    kind = (FootballCoachUpgradeKind.OFFENSE_STAMINA_BOOST if offense
            else FootballCoachUpgradeKind.DEFENSE_STAMINA_BOOST)
    return min(MAX_COACH_STAMINA_BONUS, coach_upgrade_magnitude(upgrades, kind))


def coach_power_floor(
    upgrades: tuple[FootballCoachUpgradeEffect, ...], *, offense: bool
) -> float | None:
    """The least share of power a side's tired player keeps (Next Man Up / Deep
    Rotation), or None without one; ``football_fatigue.power_kept`` applies it."""
    kind = (FootballCoachUpgradeKind.OFFENSE_POWER_FLOOR if offense
            else FootballCoachUpgradeKind.DEFENSE_POWER_FLOOR)
    floors = [upgrade.magnitude for upgrade in upgrades if upgrade.kind is kind]
    return max(floors) if floors else None


def effective_player_stamina(player: FootballPlayer, stamina_bonus: float) -> float:
    return min(1.0, player.stamina + min(stamina_bonus, MAX_COACH_STAMINA_BONUS))


def coached_player_baseline_stats(
    roster: FootballRoster,
    position: FootballPosition,
    upgrades: tuple[FootballCoachUpgradeEffect, ...],
) -> tuple[float, float, float]:
    """Power, volatility and stamina without play-specific effects or fatigue."""
    player = roster.players[position]
    offense = position in OFFENSIVE_POSITIONS
    coach = coaches_for_assignment(roster.coach_assignment)[0 if offense else 1]
    modifier = coach.position_modifiers[position] if coach is not None else 0.0
    power = coached_player_power(player, modifier) * coach_power_multiplier(upgrades, offense=offense)
    stamina = effective_player_stamina(player, coach_stamina_bonus(upgrades, offense=offense))
    return power, player.volatility, stamina


def _opponent(side: FootballTeamSide) -> FootballTeamSide:
    return (
        FootballTeamSide.TEAM_B
        if side is FootballTeamSide.TEAM_A
        else FootballTeamSide.TEAM_A
    )


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def _drive_yards_remaining(position: float) -> float:
    return max(0.0, GOAL_LINE_YARDS - position)


def _scheme_matches_play(
    scheme: DefensiveSchemeAction | None, play: OffensivePlayAction
) -> bool:
    return scheme is not None and play in matchup_for_scheme(scheme)[1]
