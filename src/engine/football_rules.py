"""Match rule constants, play-family profiles, coach-upgrade math, and small shared helpers."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from types import MappingProxyType

from src.engine.football_coaches import OFFENSIVE_POSITIONS
from src.engine.football_enums import (
    FootballBonusCardAction,
    FootballCardFamily,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPosition,
    FootballTeamSide,
)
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
# Plan step 29, part 2: the strategy coaches' caps and thresholds. What one step of each is
# worth is its magnitude in the shop catalog (docs/shop-build-balance.md).
MAX_RUN_STREAK_YARDS = 1.5  # Ground Game
MAIN_LEAD_MIN_CARDS = 5  # Star Treatment: offense cards led by one player
HAND_COUNT_START = 3  # Card Counter and Empty Hands: a full hand
MAX_HAND_COUNT_YARDS = 1.5  # Card Counter
MAX_CALL_STREAK_YARDS = 1.5  # Film Loop
MAX_CALL_VARIETY_YARDS = 1.5  # Disguise
MAX_ALLOWED_FIRST_DOWN_YARDS = 1.5  # Bend Don't Break


# The one global offense dial: yards added to every play's normal gain.
OFFENSIVE_BASELINE_YARDAGE_BONUS = 0.0
# Yards per point of power between the play's lead and the call's lead.
POWER_YARDAGE_MULTIPLIER = 0.16
# Incompletion chance per 100 points of power between the leads.
MATCHUP_INCOMPLETE_SENSITIVITY = 0.16


# Limits on the middle of the normal gain, before the roll. A gain never rolls below 0.
MIN_PLAY_YARDAGE = -5.0
MAX_PLAY_YARDAGE = 25.0
MAX_NONSCORING_RETURN_FIELD_POSITION = GOAL_LINE_YARDS - 1.0
MIN_INCOMPLETE_PROBABILITY = 0.01
MAX_INCOMPLETE_PROBABILITY = 0.65
MAX_TURNOVER_PROBABILITY = 0.12
# Big Play (docs/big-play-balance.md). A lead with the average one plays exactly by
# ``FAMILY_PROFILES``. The play's lead scales its breakaway chance (9% is half again an
# average player's 6%). Each point the call's lead has over or under the average moves the
# rival's chance of a loss or sack, and of a turnover, by this many points.
BIG_PLAY_LOSS_SHARE = 0.45
BIG_PLAY_TURNOVER_SHARE = 0.045
MAX_BREAKAWAY_PROBABILITY = 0.50
MAX_LOSS_PROBABILITY = 0.50


@dataclass(frozen=True)
class FootballFamilyProfile:
    """One play's numbers (docs/four-play-fairness.md). Each triple is (open, small
    stop, big stop), read with ``FootballStopResult.level``.

    One roll picks the snap's result: a turnover, a loss (a run stuffed or a pass
    sacked, 1 to ``max_loss`` yards), an incomplete pass, or a gain of ``gain`` give or
    take ``spread``. A gain breaks away with ``breakaway``,
    for a uniform roll in ``breakaway_yards`` if that is longer.
    """

    gain: tuple[float, float, float]
    spread: float
    breakaway: tuple[float, float, float]
    breakaway_yards: tuple[float, float]
    turnover: tuple[float, float, float]
    loss: tuple[float, float, float]
    max_loss: float
    incomplete: tuple[float, float, float] = (0.0, 0.0, 0.0)


# Gains sit within 0.4 yards of step 23's: the real AI goes for it on 4th and short, which
# the prototype never did, and that favors safe plays, Inside Run most of all.
FAMILY_PROFILES = MappingProxyType({
    FootballCardFamily.INSIDE_RUN: FootballFamilyProfile(
        gain=(6.9, 4.0, 1.5), spread=3.5,
        breakaway=(0.06, 0.035, 0.01), breakaway_yards=(15.0, 42.0),
        turnover=(0.011, 0.016, 0.026), loss=(0.08, 0.10, 0.14), max_loss=3.0,
    ),
    FootballCardFamily.OUTSIDE_RUN: FootballFamilyProfile(
        gain=(9.4, 6.9, 6.2), spread=8.0,
        breakaway=(0.06, 0.035, 0.01), breakaway_yards=(18.0, 65.0),
        turnover=(0.013, 0.019, 0.032), loss=(0.105, 0.21, 0.355), max_loss=4.0,
    ),
    FootballCardFamily.SHORT_PASS: FootballFamilyProfile(
        gain=(8.3, 5.3, 3.8), spread=4.0,
        breakaway=(0.06, 0.035, 0.01), breakaway_yards=(15.0, 38.0),
        turnover=(0.011, 0.016, 0.026), loss=(0.01, 0.03, 0.06), max_loss=5.0,
        incomplete=(0.15, 0.22, 0.31),
    ),
    FootballCardFamily.DEEP_PASS: FootballFamilyProfile(
        gain=(12.35, 9.95, 6.35), spread=4.5,
        breakaway=(0.04, 0.02, 0.01), breakaway_yards=(25.0, 75.0),
        turnover=(0.014, 0.020, 0.034), loss=(0.03, 0.05, 0.09), max_loss=6.0,
        incomplete=(0.28, 0.31, 0.36),
    ),
})


_OFFENSIVE_EXTRA_DRAW_ACTIONS = frozenset(
    (
        FootballBonusCardAction.OFFENSIVE_DRAW,
        FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
    )
)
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
    """Power, Big Play, and stamina without play-specific effects or fatigue."""
    player = roster.players[position]
    offense = position in OFFENSIVE_POSITIONS
    power = player.power * coach_power_multiplier(upgrades, offense=offense)
    stamina = effective_player_stamina(player, coach_stamina_bonus(upgrades, offense=offense))
    return power, player.big_play, stamina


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
