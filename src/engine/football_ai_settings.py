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
