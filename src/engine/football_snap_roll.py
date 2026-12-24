"""The one roll that decides a snap, shared by offensive plays and two-point tries."""

from __future__ import annotations

import random
from enum import Enum
from typing import NamedTuple

from src.engine.football_estimates import FootballPlayEstimate
from src.engine.football_rules import FAMILY_PROFILES


class SnapKind(str, Enum):
    TURNOVER = "turnover"  # a fumble or an interception
    LOSS = "loss"  # a stuffed run or a sack
    INCOMPLETE = "incomplete"
    GAIN = "gain"


class SnapRoll(NamedTuple):
    kind: SnapKind
    yards: float
    breakaway: bool = False
    # The loss or turnover an average call's lead would not have caused with the same roll.
    wrecked: bool = False


def roll_loss(rng: random.Random, estimate: FootballPlayEstimate) -> float:
    return -rng.uniform(1.0, FAMILY_PROFILES[estimate.family].max_loss)


def roll_snap(rng: random.Random, estimate: FootballPlayEstimate) -> SnapRoll:
    roll = rng.random()
    if roll < estimate.turnover_probability:
        average = estimate.turnover_probability - estimate.big_play_turnover
        return SnapRoll(SnapKind.TURNOVER, 0.0, wrecked=0 < estimate.big_play_turnover and roll >= average)
    roll -= estimate.turnover_probability
    if roll < estimate.loss_probability:
        average = estimate.loss_probability - estimate.big_play_loss
        return SnapRoll(SnapKind.LOSS, roll_loss(rng, estimate),
                        wrecked=0 < estimate.big_play_loss and roll >= average)
    if roll - estimate.loss_probability < estimate.incomplete_probability:
        return SnapRoll(SnapKind.INCOMPLETE, 0.0)
    yards = max(0.0, estimate.yards_on_success + rng.uniform(
        -estimate.yardage_spread, estimate.yardage_spread,
    ))
    if rng.random() < estimate.breakaway_probability:
        long_gain = rng.uniform(*FAMILY_PROFILES[estimate.family].breakaway_yards)
        return SnapRoll(SnapKind.GAIN, max(yards, long_gain), True)
    return SnapRoll(SnapKind.GAIN, yards)
