"""AI difficulty, its tuning constants, the rival power offsets, and the energy-card rule."""

from __future__ import annotations

from enum import Enum

from src.engine.football_coaches import OFFENSIVE_POSITIONS
from src.engine.football_enums import FootballBonusCardAction
from src.engine.football_fatigue import FULL_BARS


class FootballAIDifficulty(str, Enum):
    EASY = "easy"
    STANDARD = "standard"
    HARD = "hard"


# How strongly a defense leans on the offense's last 6 calls rather than the
# situation (docs/strategy-proposal.md §2.2): Easy barely, Hard strongly.
HABIT_WEIGHTS = {
    FootballAIDifficulty.EASY: 0.25,
    FootballAIDifficulty.STANDARD: 0.60,
    FootballAIDifficulty.HARD: 0.90,
}
# Easy picks at random, weighted by its guess plus this floor.
EASY_GUESS_FLOOR = 0.15
# Hard's defense knows the setup chains: this much guess goes to the families the
# offense's previous snap sets up (docs/strategy-proposal.md §2.2, §5).
HARD_CHAIN_GUESS = 0.15
# Standard's offense nudges its play score toward set-up plays (and away from
# repeats) by this much per yard-equivalent of setup (Hard sees it in its estimate).
STANDARD_SETUP_WEIGHT = 0.35
# Easy and Standard's nudge toward a plan step 22D play whose effect helps this
# snap (and away from one whose effect hurts): this times the yards the effect
# adds to the blind estimate, plus a two-minute play's saved clock when it matters.
STANDARD_CARD_EFFECT_WEIGHT = 0.35
# Standard's offense steers away from a card whose most tired contributor has lost
# bars: 0.35 x (-3 x bars lost) (docs/card-energy-redesign-proposal.md §2.3).
STANDARD_FATIGUE_WEIGHT = 0.35
FATIGUE_NUDGE_PER_BAR = 3.0


# Additive power offsets applied to every rival player after its shopping
# (docs/ai-shopping-proposal.md §6.4, §8 #2), retuned in strategy step 6 so the
# greedy stand-in (``measure_football_balance.py --season --proxy greedy``)
# wins about 75% / 60% / 45% against Easy / Standard / Hard: Easy plays and
# shops loosely, so it gets the most power; Hard plays best and gets the
# least. A rival has shopped little early on, so each offset eases in: it
# starts at the week-1 value and moves linearly to the tuned value by
# ``POWER_OFFSET_FULL_WEEK`` (``difficulty_power_offset``). Win rates are
# gentle here: one point of power moves a win rate about 3-7 points.
EASY_POWER_ADJUSTMENT = 3.75
STANDARD_POWER_ADJUSTMENT = 0.5
HARD_POWER_ADJUSTMENT = 0.25
EASY_WEEK_ONE_POWER_ADJUSTMENT = -1.0
STANDARD_WEEK_ONE_POWER_ADJUSTMENT = -0.5
HARD_WEEK_ONE_POWER_ADJUSTMENT = -1.0
POWER_OFFSET_FULL_WEEK = 3

AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY = 0.5  # "reliable"
# A "real chance" (plan step 16): the last-chance kick that ties or wins.
AI_REAL_FIELD_GOAL_CHANCE = 0.10
# Overtime, second team, 4th down: kick at this make chance or better when
# tied or down 1-3, else go for it.
AI_OVERTIME_FIELD_GOAL_CHANCE = 0.30
# Overtime, first team, in reliable range: go for it on 4th and this or less.
AI_OVERTIME_GO_FOR_IT_YARDS = 4.0
LATE_GAME_SECONDS = 120


DIFFICULTY_POWER_ADJUSTMENTS = {
    FootballAIDifficulty.EASY: EASY_POWER_ADJUSTMENT,
    FootballAIDifficulty.STANDARD: STANDARD_POWER_ADJUSTMENT,
    FootballAIDifficulty.HARD: HARD_POWER_ADJUSTMENT,
}
WEEK_ONE_POWER_ADJUSTMENTS = {
    FootballAIDifficulty.EASY: EASY_WEEK_ONE_POWER_ADJUSTMENT,
    FootballAIDifficulty.STANDARD: STANDARD_WEEK_ONE_POWER_ADJUSTMENT,
    FootballAIDifficulty.HARD: HARD_WEEK_ONE_POWER_ADJUSTMENT,
}


def difficulty_power_offset(difficulty: FootballAIDifficulty, game_number: int) -> float:
    """The power offset for a rival met in week ``game_number``: the week-1
    value, moving linearly to the tuned value by ``POWER_OFFSET_FULL_WEEK``."""
    start = WEEK_ONE_POWER_ADJUSTMENTS[difficulty]
    end = DIFFICULTY_POWER_ADJUSTMENTS[difficulty]
    progress = min(1.0, max(0.0, (game_number - 1) / (POWER_OFFSET_FULL_WEEK - 1)))
    return start + (end - start) * progress


# Bonus cards the AI plays at its own offensive decisions (never Challenge),
# only while more than this much time is left in the period.
AI_BONUS_CARD_MIN_SECONDS = 10
AI_DISCARD_ACTIONS = frozenset((
    FootballBonusCardAction.OPPONENT_DISCARD,
    FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
    FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
))
AI_OFFENSIVE_DRAW_ACTIONS = frozenset((
    FootballBonusCardAction.OFFENSIVE_DRAW,
    FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
))
# A Draw card (each copy once per half) is held for a moment that matters and
# spent anyway once this little of the period remains: unused, it is wasted at
# halftime. Overtime has no clock, so it never holds there.
AI_BONUS_HOLD_UNTIL_SECONDS = 240  # a third of a 12-minute half
# Offensive Draw's moment: 3rd down, or inside the rival's 40.
AI_OFFENSIVE_DRAW_FIELD_POSITION = 60.0


def energy_card_restores(energy, card_bars: float) -> float:
    """Bars an energy card giving ``card_bars`` to each offensive player would
    actually restore (each player capped at four)."""
    return sum(min(card_bars, FULL_BARS - energy[position]) for position in OFFENSIVE_POSITIONS)


# Plan step 22D card effects, as the AI values them: the share of a team's snaps
# where each situation holds (first guesses; step 23 tunes them). Shopping values
# a card as its family's value plus share x the effect's yards per snap there;
# an effect that hurts off its situation (later downs' -5) counts at
# AI_OFF_SITUATION_WEIGHT, because the AI's play choice (the blind estimate, which
# includes the effect) mostly calls another card then.
AI_LATE_DOWN_SHARE = 0.25  # snaps on 3rd or 4th down
AI_TWO_MINUTE_SHARE = 0.12  # snaps in the last 2:00 of a half
AI_RED_ZONE_SHARE = 0.12  # snaps inside the rival's 20
AI_BEHIND_SHARE = 0.40  # snaps while trailing
AI_BEHIND_MARGIN = 7.0  # the average deficit then
AI_OFF_SITUATION_WEIGHT = 0.5
# Yards one saved second of clock is worth (a two-minute play saves half its clock).
AI_CLOCK_SECOND_YARDS = 0.05
# Standard's defense call breaks near-ties toward a call whose effect helps: this
# times the effect's expected power per snap of the drive
# (``expected_call_effect_power``) is added to its guess.
STANDARD_CALL_EFFECT_WEIGHT = 0.01


# Plan step 22E, the same way (first guesses for step 23): the share of rival
# snaps that convert a first down, and that repeat the family of their previous
# snap this drive; the count a Grows copy (its own, plan step 22H) averages when
# it is called; and
# the typical rival contributor a Tires call drains.
AI_FIRST_DOWN_SHARE = 0.30
AI_REPEAT_SHARE = 0.10
AI_GROWS_RUNS = 1.0
AI_TYPICAL_POWER = 50.0
AI_TYPICAL_STAMINA = 0.5
# Hard's defense adds this x the yards a drive-long 22E call effect is expected to
# save per snap (``expected_call_effect_power`` as yards), which its one-snap
# matchup estimate can't see at the drive's start.
HARD_CALL_EFFECT_YARDS_WEIGHT = 1.2


def _drive_snaps():
    from src.engine.football_fatigue import AVERAGE_DRIVE_SNAPS

    return range(AVERAGE_DRIVE_SNAPS)


def expected_stays_up_count() -> float:
    """A Stays-up call's average count per rival snap over an average drive: the
    expected run of snaps without a first down before each snap, capped."""
    from src.engine.football_card_effects import STAYS_UP_CAP

    miss = 1.0 - AI_FIRST_DOWN_SHARE
    counts = [sum(miss ** run for run in range(1, min(snap, STAYS_UP_CAP) + 1)) for snap in _drive_snaps()]
    return sum(counts) / len(counts)


def expected_first_down_count() -> float:
    """A Stronger-when-they-convert call's average count per rival snap over an
    average drive: the first downs expected before each snap (no cap)."""
    counts = [AI_FIRST_DOWN_SHARE * snap for snap in _drive_snaps()]
    return sum(counts) / len(counts)


def tires_drive_bars() -> tuple[tuple[float, float], ...]:
    """(normal, drained) bars of the average rival contributor (called on every
    other snap of an average drive) at each snap they play, without and with a
    Tires call's extra drain."""
    from src.engine.football_fatigue import OFFENSE_BAR_COST, TIRES_EXTRA_BARS, average_drive_bars

    return tuple(
        (average_drive_bars(snap), average_drive_bars(snap, OFFENSE_BAR_COST + TIRES_EXTRA_BARS))
        for snap in _drive_snaps() if snap % 2 == 0
    )


def expected_call_effect_power(effect) -> float:
    """The power a defense call's effect adds to each of its players per rival snap,
    on average over a drive (or its power equivalent): strong early on the first 3
    of about ``AVERAGE_DRIVE_SNAPS`` snaps, 3rd down on the late-down share; stays
    up and stronger when they convert by their expected counts; punishes repeats'
    yards on the repeat share; tires the rival's typical contributors' lost power."""
    from src.engine.football_card_effects import (
        FIRST_DOWN_POWER,
        REPEAT_YARDS,
        STAYS_UP_POWER_PER_SNAP,
        STRONG_EARLY_POWER,
        STRONG_EARLY_SNAPS,
        THIRD_DOWN_POWER,
    )
    from src.engine.football_enums import FootballCardEffect
    from src.engine.football_fatigue import AVERAGE_DRIVE_SNAPS, power_kept
    from src.engine.football_rules import POWER_YARDAGE_MULTIPLIER

    if effect is FootballCardEffect.STRONG_EARLY:
        return STRONG_EARLY_POWER * min(1.0, STRONG_EARLY_SNAPS / AVERAGE_DRIVE_SNAPS)
    if effect is FootballCardEffect.THIRD_DOWN:
        return THIRD_DOWN_POWER * AI_LATE_DOWN_SHARE
    if effect is FootballCardEffect.STAYS_UP:
        return STAYS_UP_POWER_PER_SNAP * expected_stays_up_count()
    if effect is FootballCardEffect.FIRST_DOWNS:
        return FIRST_DOWN_POWER * expected_first_down_count()
    if effect is FootballCardEffect.PUNISHES_REPEATS:
        # Yards on both players' worth of power (yards = power gap x 0.16).
        return AI_REPEAT_SHARE * -REPEAT_YARDS / (2 * POWER_YARDAGE_MULTIPLIER)
    if effect is FootballCardEffect.TIRES:
        bars = tires_drive_bars()
        return AI_TYPICAL_POWER * sum(
            power_kept(normal, AI_TYPICAL_STAMINA) - power_kept(drained, AI_TYPICAL_STAMINA)
            for normal, drained in bars
        ) / len(bars)
    return 0.0
