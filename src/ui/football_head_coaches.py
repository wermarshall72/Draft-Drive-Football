"""Head coach wording: one plain sentence each (used everywhere), and the exact rule that
only the Collection shows. The numbers come from the coach's own values, so they can't
drift from the engine.

A rival's coach is told from the human's side (``rival_coach_sentence``). A rival's Same
Call or Many Calls is only ever ``SECRET_COACH``: nothing may tell the two apart."""

from __future__ import annotations

from src.engine.football_coaches import FootballCoachKind, FootballCoachProfile
from src.engine.football_fatigue import bars_text
from src.engine.football_head_coaches import MAX_TAKEAWAY_BONUS, OFFENSE_HAND_SIZE

_SENTENCES = {
    FootballCoachKind.RUN_HEAVY: "Every run gains more yards.",
    FootballCoachKind.MANY_PLAYS: "A play you haven't run this drive gains more yards.",
    FootballCoachKind.PASS_HEAVY: "Every pass gains more yards.",
    FootballCoachKind.SAME_PLAY: "Running the same play again gains more yards.",
    FootballCoachKind.STAR_PLAYER: "Leading two plays in a row gains more yards.",
    FootballCoachKind.BIG_HAND: "You start every offensive drive with more cards.",
    FootballCoachKind.BIG_SAVER: "Unspent AP makes every play gain more yards.",
    FootballCoachKind.FOURTH_DOWN: "4th-down plays gain more, and kicks go farther.",
    FootballCoachKind.TAKEAWAYS: "Your defense takes the ball away more often.",
    FootballCoachKind.SAME_CALL: "Repeating your last defense call makes it stronger.",
    FootballCoachKind.RUN_WALL: "Rival runs gain less, whatever your call.",
    FootballCoachKind.PASS_WALL: "Rival passes gain less, whatever your call.",
    FootballCoachKind.MANY_CALLS: "Changing your defense call each drive makes it stronger.",
    FootballCoachKind.HAND_RAID: "Rivals start every drive with fewer cards.",
    FootballCoachKind.WEAR_DOWN: "Every rival play tires its lead more.",
    FootballCoachKind.LAST_LINE: "Rival plays near your end zone gain less.",
}
# The same rules when the rival has the coach, told from the human's side.
_RIVAL_SENTENCES = {
    FootballCoachKind.RUN_HEAVY: "Every run they call gains more yards.",
    FootballCoachKind.MANY_PLAYS: "A play they haven't run this drive gains more yards.",
    FootballCoachKind.PASS_HEAVY: "Every pass they call gains more yards.",
    FootballCoachKind.SAME_PLAY: "Running the same play again gains them more yards.",
    FootballCoachKind.STAR_PLAYER: "Their player gains more when leading two plays in a row.",
    FootballCoachKind.BIG_HAND: "They start every offensive drive with more cards.",
    FootballCoachKind.BIG_SAVER: "Their unspent AP makes every play gain more yards.",
    FootballCoachKind.FOURTH_DOWN: "Their 4th-down plays gain more, and their kicks go farther.",
    FootballCoachKind.TAKEAWAYS: "Their defense takes the ball away more often.",
    FootballCoachKind.RUN_WALL: "Your runs gain less, whatever their call.",
    FootballCoachKind.PASS_WALL: "Your passes gain less, whatever their call.",
    FootballCoachKind.HAND_RAID: "You start every drive with fewer cards.",
    FootballCoachKind.WEAR_DOWN: "Every play you run tires its lead more.",
    FootballCoachKind.LAST_LINE: "Your plays near their end zone gain less.",
}
SECRET_COACH = "SECRET"
SECRET_COACH_SENTENCE = "Their defense coach is secret."


def coach_sentence(coach: FootballCoachProfile) -> str:
    return _SENTENCES[coach.kind]


def rival_coach_name(coach: FootballCoachProfile) -> str:
    """What the human may read as the name of a rival's coach."""
    return SECRET_COACH if coach.secret else coach.name.upper()


def rival_coach_sentence(coach: FootballCoachProfile) -> str:
    return SECRET_COACH_SENTENCE if coach.secret else _RIVAL_SENTENCES[coach.kind]


def _count(value: float, thing: str) -> str:
    return f"{value:g} {thing}" + ("" if value == 1 else "s")


def _yards(value: float) -> str:
    return _count(value, "yard")


def _points(chance: float) -> str:
    points = f"{round(chance * 100, 4):g}"
    return f"{points} percentage point{'' if points == '1' else 's'}"


def coach_rule(coach: FootballCoachProfile) -> str:
    """The exact rule, for the Collection."""
    value, extra = coach.value, coach.extra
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
        FootballCoachKind.PASS_HEAVY: f"+{_yards(value)} on every completed pass, whoever leads it.",
        FootballCoachKind.SAME_PLAY:
            f"+{_yards(value)} when your last play this drive was the same play type, whoever leads either.",
        FootballCoachKind.STAR_PLAYER:
            f"+{_yards(value)} when the same player also led your last play this drive.",
        FootballCoachKind.BIG_HAND:
            f"Your offense hand is {_count(OFFENSE_HAND_SIZE + value, 'card')} instead of {OFFENSE_HAND_SIZE}.",
        FootballCoachKind.BIG_SAVER:
            f"+{_yards(value)} on every play for each {extra.get('step', 0):g} AP left when the shop closed, "
            f"up to +{extra.get('cap', 0):g}.",
        FootballCoachKind.FOURTH_DOWN:
            f"+{_yards(value)} on 4th-down plays, +{_points(extra.get('field_goal', 0))} on field goals in "
            f"range, and punts go {_yards(extra.get('punt', 0))} farther.",
        FootballCoachKind.RUN_WALL: f"Every rival run that gains gets {_yards(value)} less.",
        FootballCoachKind.PASS_WALL: f"Every rival pass that is caught gets {_yards(value)} less.",
        FootballCoachKind.MANY_CALLS:
            f"Rival plays gain {_yards(value)} less when your call stops a different play than your "
            "last defensive drive's call this game. Your first defensive drive doesn't count.",
        FootballCoachKind.HAND_RAID: f"The rival's offense hand is {_count(value, 'card')} smaller, never below 1.",
        FootballCoachKind.WEAR_DOWN:
            f"The lead of every rival play loses {bars_text(value)} more. It adds to Bruiser and Tires. "
            "Iron Man is immune.",
        FootballCoachKind.LAST_LINE:
            f"Rival plays that start inside your {extra.get('zone', 0):g} gain {_yards(value)} less.",
    }[coach.kind]
