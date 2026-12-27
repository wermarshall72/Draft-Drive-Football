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


# How far a defense's random call leans toward the offense's last 6 plays
# (``football_habits.call_weights``); the rest of it is even.
HABIT_LEANS = {
    FootballAIDifficulty.EASY: 0.25,
    FootballAIDifficulty.STANDARD: 0.50,
    FootballAIDifficulty.HARD: 0.75,
}

# A rival with a Same Defense or New Defense head coach makes the calls it rewards this many
# times as likely, at every difficulty.
COACH_CALL_LEAN = 2.0
# A Same Defense or New Defense card that would work this drive is this many times as likely as
# another call in its hand (plan step 29).
CARD_CALL_LEAN = 1.5
# 4th down: go for it with this many yards to go or fewer. A 4th Down head coach goes for it
# with more to go, once past its own ``COACH_GO_FOR_IT_FROM``.
GO_FOR_IT_YARDS = 2.0
COACH_GO_FOR_IT_YARDS = 5.0
COACH_GO_FOR_IT_FROM = 40.0

# How an offense picks a card, in bars of its lead's energy (plan step 24A;
# ``AIOffenseMixin._sensible_play_score``): it wants a safe play when little is needed
# and a risky one when a lot is, and otherwise the freshest lead.
THIRD_DOWN_SHORT = 5.0  # 3rd or 4th down, this many yards or fewer: wants a safe play
THIRD_DOWN_LONG = 7.0  # 3rd or 4th down, this many yards or more: wants a risky play
SECOND_DOWN_LONG = 12.0  # 2nd down, this many yards or more: wants a risky play
RIGHT_KIND_BARS = 3.0
CLOCK_KIND_BARS = 1.5  # late: a pass when behind, a run when ahead
# A card effect's or upgrade's expected yards this snap, as bars: about what a bar costs
# an average lead (50 power, 50 stamina: 2 yards).
BARS_PER_YARD = 0.5
PERK_PLAY_BARS = 0.3  # the least a working perk of the lead's is worth to Easy and Standard
FREE_SNAP_BARS = 0.2  # what a snap that does not tire its lead is worth (Run It Back): more teaches the rival
# What a play sets up for the next snap (Same Play, Star Player), beside the yards it gains now:
# the drive may end first, and the rival may stop it.
FOLLOW_UP_WEIGHT = 0.4
DRAWS_BARS = 0.1  # a Draws card: a card only if it makes a first down (0.3 lost games)
# Easy is looser: a random amount up to this many bars on every card.
EASY_PLAY_NOISE_BARS = 3.0


# Additive power offsets applied to every rival player after its shopping
# (docs/ai-shopping-proposal.md §6.4, §8 #2). Plan step 32 lowered only Easy's, so the
# greedy stand-in (``measure_football_balance.py --season --proxy greedy``) wins about 75%
# against it (docs/rival-plans.md); Standard's and Hard's are from strategy step 6. A rival
# has shopped little early on, so each offset eases in: it starts at the week-1 value and moves linearly to the tuned value by
# ``POWER_OFFSET_FULL_WEEK`` (``difficulty_power_offset``). One point of power moves Easy's
# win rate about 2 points.
EASY_POWER_ADJUSTMENT = -8.0
STANDARD_POWER_ADJUSTMENT = 0.5
HARD_POWER_ADJUSTMENT = 0.25
EASY_WEEK_ONE_POWER_ADJUSTMENT = -16.0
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
# a card as its plain card's value plus share x the effect's yards per snap there;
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


# Plan step 22E, the same way (first guesses for step 23): the share of rival
# snaps that convert a first down, and that repeat the play of their previous snap
# this drive; the count a Grows copy (its own, plan step 22H) averages when
# it is called; and
# the typical rival lead a Tires call drains.
AI_FIRST_DOWN_SHARE = 0.30
AI_REPEAT_SHARE = 0.25
AI_GROWS_RUNS = 2.0
AI_TYPICAL_POWER = 50.0
AI_TYPICAL_STAMINA = 0.5
# Plan step 29, part 2, the same way. The share of snaps where: a play has not been run yet
# this drive; a pass was completed; a rival play starts inside the defense's 30; and a drive
# starts with a takeaway. A Draws card's extra card, in yards over the rest of the drive.
AI_NEW_PLAY_SHARE = 0.5
AI_COMPLETION_SHARE = 0.6
AI_GOAL_LINE_SHARE = 0.25
AI_TAKEAWAY_DRIVE_SHARE = 0.12
AI_DRAWN_CARD_YARDS = 2.0
# How much oftener than its deck alone would, a team repeats what it wants to repeat.
AI_REPEAT_LEAN = 1.3
# What a lost gain is worth when a rival run loses yards, a rival pass falls incomplete, or
# the passer is sacked.
AI_LOST_RUN_YARDS = 7.5
AI_INCOMPLETE_YARDS = 8.5
AI_SACK_YARDS = 12.0
# Extra cards in hand (Card Counter), and cards missing from the rival's (Empty Hands): what
# a normal team has, and what each card or player that draws or discards adds.
AI_HAND_CHANGE = 0.05
AI_HAND_CHANGE_PER_SOURCE = 0.12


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


def tires_extra_bars_lost() -> float:
    """How many more bars the average rival lead is down, on the snaps they lead,
    under a Tires call."""
    from src.engine.football_fatigue import OFFENSE_BAR_COST, TIRES_EXTRA_BARS, average_drive_bars

    return average_drive_bars() - average_drive_bars(cost=OFFENSE_BAR_COST + TIRES_EXTRA_BARS)


def expected_call_effect_power(effect) -> float:
    """The power a defense call's effect adds to its lead per rival snap,
    on average over a drive (or its power equivalent): strong early on the first 3
    of about ``AVERAGE_DRIVE_SNAPS`` snaps, 3rd down on the late-down share; stays
    up and stronger when they convert by their expected counts; punishes repeats'
    yards on the repeat share; tires the rival's typical lead's lost power."""
    from src.engine.football_card_effects import (
        FIRST_DOWN_POWER,
        GOAL_LINE_STOP_YARDS,
        REPEAT_YARDS,
        STAYS_UP_POWER_PER_SNAP,
        STRONG_EARLY_POWER,
        STRONG_EARLY_SNAPS,
        THIRD_DOWN_POWER,
    )
    from src.engine.football_enums import FootballCardEffect
    from src.engine.football_fatigue import AVERAGE_DRIVE_SNAPS, BAR_POWER_STEP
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
        # Yards as power (yards = power gap x 0.16).
        return AI_REPEAT_SHARE * -REPEAT_YARDS / POWER_YARDAGE_MULTIPLIER
    if effect is FootballCardEffect.GOAL_LINE:
        return AI_GOAL_LINE_SHARE * -GOAL_LINE_STOP_YARDS / POWER_YARDAGE_MULTIPLIER
    if effect is FootballCardEffect.TIRES:
        return AI_TYPICAL_POWER * tires_extra_bars_lost() * BAR_POWER_STEP * (1.0 - AI_TYPICAL_STAMINA)
    return 0.0
