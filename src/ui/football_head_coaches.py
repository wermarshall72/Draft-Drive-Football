"""Head coach wording: one plain sentence each (used everywhere), and the exact rule that
only the Collection shows. The numbers come from the coach's own value, so they can't
drift from the engine."""

from __future__ import annotations

from src.engine.football_coaches import FootballCoachKind, FootballCoachProfile
from src.engine.football_head_coaches import MAX_TAKEAWAY_BONUS

_SENTENCES = {
    FootballCoachKind.RUN_HEAVY: "Every run gains more yards.",
    FootballCoachKind.MANY_PLAYS: "A play you haven't run this drive gains more yards.",
    FootballCoachKind.TAKEAWAYS: "Your defense takes the ball away more often.",
    FootballCoachKind.SAME_CALL: "Repeating your last defense call makes it stronger.",
}


def coach_sentence(coach: FootballCoachProfile) -> str:
    return _SENTENCES[coach.kind]


def _yards(value: float) -> str:
    return f"{value:g} yard" + ("" if value == 1 else "s")


def _points(chance: float) -> str:
    points = f"{round(chance * 100, 4):g}"
    return f"{points} percentage point{'' if points == '1' else 's'}"


def coach_rule(coach: FootballCoachProfile) -> str:
    """The exact rule, for the Collection."""
    value = coach.value
    return {
        FootballCoachKind.RUN_HEAVY: f"+{_yards(value)} on every run that gains, whoever leads it.",
        FootballCoachKind.MANY_PLAYS:
            f"+{_yards(value)} on a play type you haven't run this drive, whoever leads it. "
            "A drive's first play always counts.",
        FootballCoachKind.TAKEAWAYS:
            f"+{_points(value)} of turnover chance on every rival play, whatever your call. "
            f"With Ball Hawk, {_points(MAX_TAKEAWAY_BONUS)} at most.",
        FootballCoachKind.SAME_CALL:
            f"Rival plays gain {_yards(value)} less when your call stops the same play as your "
            "last defensive drive's call this game, whoever leads it.",
    }[coach.kind]
