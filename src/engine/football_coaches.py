"""The head coach catalog: one simple rule each, and nothing else.

To add a coach: add its kind, a row in its side's tuple, its rule in
``football_head_coaches``, its sentence in ``src/ui/football_head_coaches.py``, and its
portrait in ``src/ui/coach_art.py``. Every offer, screen, and rival reads these tuples.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum
from math import isfinite
from types import MappingProxyType
from typing import Mapping

from src.engine.football_enums import FootballPosition
from src.engine.football_roster import FootballCoachAssignment


class FootballCoachSide(str, Enum):
    OFFENSE = "offense"
    DEFENSE = "defense"


class FootballCoachKind(str, Enum):
    """Each coach's rule. The value is the coach's ID, which saves store."""

    RUN_HEAVY = "run_heavy"
    MANY_PLAYS = "many_plays"
    PASS_HEAVY = "pass_heavy"
    SAME_PLAY = "same_play"
    STAR_PLAYER = "star_player"
    BIG_HAND = "big_hand"
    BIG_SAVER = "big_saver"
    FOURTH_DOWN = "fourth_down"
    TAKEAWAYS = "takeaways"
    SAME_CALL = "same_call"
    RUN_WALL = "run_wall"
    PASS_WALL = "pass_wall"
    MANY_CALLS = "many_calls"
    HAND_RAID = "hand_raid"
    WEAR_DOWN = "wear_down"
    LAST_LINE = "last_line"


# These two work or not by whether a team repeats its secret defense call. A rival's is never
# named, counted, or recorded anywhere the human could see: it shows only as "SECRET".
SECRET_COACHES = frozenset((FootballCoachKind.SAME_CALL, FootballCoachKind.MANY_CALLS))


OFFENSIVE_POSITIONS = (
    FootballPosition.QB,
    FootballPosition.RB,
    FootballPosition.WR,
    FootballPosition.O_LINE,
)
DEFENSIVE_POSITIONS = (
    FootballPosition.D_LINE,
    FootballPosition.LINEBACKERS,
    FootballPosition.CORNERBACKS,
    FootballPosition.SAFETIES,
)


@dataclass(frozen=True)
class FootballCoachProfile:
    kind: FootballCoachKind
    name: str
    side: FootballCoachSide
    # What the rule is worth: yards, an added turnover chance (Takeaways), cards (Big Hand,
    # Hand Raid), or bars of energy (Wear Down).
    value: float
    # The rule's other numbers, by name.
    extra: Mapping[str, float] = field(default_factory=dict, hash=False)

    def __post_init__(self) -> None:
        if not isinstance(self.kind, FootballCoachKind):
            raise ValueError("Coach kind must be a FootballCoachKind.")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("A coach needs a name.")
        if not isinstance(self.side, FootballCoachSide):
            raise ValueError("Coach profile side must be a FootballCoachSide.")
        if (
            isinstance(self.value, bool) or not isinstance(self.value, (int, float))
            or not isfinite(self.value) or self.value <= 0
        ):
            raise ValueError("A coach's value must be a positive number.")
        object.__setattr__(self, "extra", MappingProxyType(dict(self.extra)))

    @property
    def coach_id(self) -> str:
        return self.kind.value

    @property
    def secret(self) -> bool:
        return self.kind in SECRET_COACHES


@dataclass(frozen=True)
class FootballCoachPair:
    offense: FootballCoachProfile
    defense: FootballCoachProfile

    def __post_init__(self) -> None:
        if (
            not isinstance(self.offense, FootballCoachProfile)
            or self.offense.side is not FootballCoachSide.OFFENSE
        ):
            raise ValueError("The offense coach must be an offensive profile.")
        if (
            not isinstance(self.defense, FootballCoachProfile)
            or self.defense.side is not FootballCoachSide.DEFENSE
        ):
            raise ValueError("The defense coach must be a defensive profile.")

    @property
    def assignment(self) -> FootballCoachAssignment:
        return FootballCoachAssignment(self.offense.coach_id, self.defense.coach_id)


def _coach(
    kind: FootballCoachKind, name: str, side: FootballCoachSide, value: float, **extra: float,
) -> FootballCoachProfile:
    return FootballCoachProfile(kind, name, side, value, extra)


_KIND, _OFFENSE, _DEFENSE = FootballCoachKind, FootballCoachSide.OFFENSE, FootballCoachSide.DEFENSE
OFFENSIVE_COACHES = (
    _coach(_KIND.RUN_HEAVY, "Run Heavy", _OFFENSE, 2.0),
    _coach(_KIND.MANY_PLAYS, "Many Plays", _OFFENSE, 2.0),
    _coach(_KIND.PASS_HEAVY, "Pass Heavy", _OFFENSE, 2.0),
    _coach(_KIND.SAME_PLAY, "Same Play", _OFFENSE, 4.0),
    _coach(_KIND.STAR_PLAYER, "Star Player", _OFFENSE, 5.0),
    _coach(_KIND.BIG_HAND, "Big Hand", _OFFENSE, 1),
    # +value yards for every ``step`` AP left when the shop closed, up to ``cap`` yards.
    _coach(_KIND.BIG_SAVER, "Big Saver", _OFFENSE, 1.0, step=6, cap=2.0),
    # Yards on 4th down, field-goal chance, and punt yards.
    _coach(_KIND.FOURTH_DOWN, "4th Down", _OFFENSE, 4.0, field_goal=0.05, punt=5.0),
)
DEFENSIVE_COACHES = (
    _coach(_KIND.TAKEAWAYS, "Takeaways", _DEFENSE, 0.01),
    _coach(_KIND.SAME_CALL, "Same Defense", _DEFENSE, 2.0),
    _coach(_KIND.RUN_WALL, "Run Wall", _DEFENSE, 1.0),
    _coach(_KIND.PASS_WALL, "Pass Wall", _DEFENSE, 2.0),
    _coach(_KIND.MANY_CALLS, "New Defense", _DEFENSE, 1.0),
    _coach(_KIND.HAND_RAID, "Hand Raid", _DEFENSE, 1),
    _coach(_KIND.WEAR_DOWN, "Wear Down", _DEFENSE, 1.0),
    # Plays that start ``zone`` yards or fewer from the defense's own goal line.
    _coach(_KIND.LAST_LINE, "Last Line", _DEFENSE, 3.0, zone=30.0),
)
HEAD_COACHES = OFFENSIVE_COACHES + DEFENSIVE_COACHES
COACHES_BY_ID = MappingProxyType({coach.coach_id: coach for coach in HEAD_COACHES})
OFFERED_PER_SIDE = 3  # how many of each side's coaches one run may choose from


@dataclass(frozen=True)
class FootballCoachOffer:
    """The coaches a run may hire, side by side: one is picked from each."""

    offense: tuple[FootballCoachProfile, ...]
    defense: tuple[FootballCoachProfile, ...]

    def __post_init__(self) -> None:
        for side, coaches in ((FootballCoachSide.OFFENSE, self.offense), (FootballCoachSide.DEFENSE, self.defense)):
            if not coaches or any(coach.side is not side for coach in coaches):
                raise ValueError(f"A staff offer needs {side.value} coaches on that side.")
            if len(set(coach.kind for coach in coaches)) < len(coaches):
                raise ValueError("A staff offer can't list a coach twice.")

    @property
    def coaches(self) -> tuple[FootballCoachProfile, ...]:
        """Every offered coach, offense first, as the staff screen shows them."""
        return self.offense + self.defense


def coach_for_id(coach_id: str) -> FootballCoachProfile:
    try:
        return COACHES_BY_ID[coach_id]
    except KeyError as error:
        raise ValueError(f"Unknown coach identifier: {coach_id!r}.") from error


def coaches_for_assignment(
    assignment: FootballCoachAssignment | None,
) -> tuple[FootballCoachProfile | None, FootballCoachProfile | None]:
    if assignment is None:
        return None, None
    offense = coach_for_id(assignment.offensive_coach_id)
    defense = coach_for_id(assignment.defensive_coach_id)
    if offense.side is not FootballCoachSide.OFFENSE:
        raise ValueError("Assigned offensive coach must have an offensive profile.")
    if defense.side is not FootballCoachSide.DEFENSE:
        raise ValueError("Assigned defensive coach must have a defensive profile.")
    return offense, defense


def random_offer(rng: random.Random) -> FootballCoachOffer:
    """``OFFERED_PER_SIDE`` different coaches a side, in the order drawn."""
    return FootballCoachOffer(
        tuple(rng.sample(OFFENSIVE_COACHES, OFFERED_PER_SIDE)),
        tuple(rng.sample(DEFENSIVE_COACHES, OFFERED_PER_SIDE)),
    )


def random_staff(rng: random.Random) -> FootballCoachPair:
    """One coach per side, each as likely as the others."""
    return FootballCoachPair(rng.choice(OFFENSIVE_COACHES), rng.choice(DEFENSIVE_COACHES))
