"""The head coach catalog: one simple rule each, and nothing else.

To add a coach (plan step 28): add its kind, a row in its side's tuple, its rule in
``football_head_coaches``, its sentence in ``src/ui/football_head_coaches.py``, and its
portrait in ``src/ui/coach_art.py``. Every offer, screen, and rival reads these tuples.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum
from math import isfinite
from types import MappingProxyType

from src.engine.football_enums import FootballPosition
from src.engine.football_roster import FootballCoachAssignment


class FootballCoachSide(str, Enum):
    OFFENSE = "offense"
    DEFENSE = "defense"


class FootballCoachKind(str, Enum):
    """Each coach's rule. The value is the coach's ID, which saves store."""

    RUN_HEAVY = "run_heavy"
    MANY_PLAYS = "many_plays"
    TAKEAWAYS = "takeaways"
    SAME_CALL = "same_call"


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
    # What the rule is worth: yards, or an added turnover chance (Takeaways).
    value: float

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

    @property
    def coach_id(self) -> str:
        return self.kind.value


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


OFFENSIVE_COACHES = (
    FootballCoachProfile(FootballCoachKind.RUN_HEAVY, "Run Heavy", FootballCoachSide.OFFENSE, 2.0),
    FootballCoachProfile(FootballCoachKind.MANY_PLAYS, "Many Plays", FootballCoachSide.OFFENSE, 2.0),
)
DEFENSIVE_COACHES = (
    FootballCoachProfile(FootballCoachKind.TAKEAWAYS, "Takeaways", FootballCoachSide.DEFENSE, 0.01),
    FootballCoachProfile(FootballCoachKind.SAME_CALL, "Same Call", FootballCoachSide.DEFENSE, 2.0),
)
HEAD_COACHES = OFFENSIVE_COACHES + DEFENSIVE_COACHES
COACHES_BY_ID = MappingProxyType({coach.coach_id: coach for coach in HEAD_COACHES})


@dataclass(frozen=True)
class FootballCoachOffer:
    """The coaches a run may hire, side by side: one is picked from each."""

    offense: tuple[FootballCoachProfile, ...] = OFFENSIVE_COACHES
    defense: tuple[FootballCoachProfile, ...] = DEFENSIVE_COACHES

    def __post_init__(self) -> None:
        for side, coaches in ((FootballCoachSide.OFFENSE, self.offense), (FootballCoachSide.DEFENSE, self.defense)):
            if not coaches or any(coach.side is not side for coach in coaches):
                raise ValueError(f"A staff offer needs {side.value} coaches on that side.")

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


def random_staff(rng: random.Random) -> FootballCoachPair:
    """One coach per side, each as likely as the others."""
    return FootballCoachPair(rng.choice(OFFENSIVE_COACHES), rng.choice(DEFENSIVE_COACHES))
