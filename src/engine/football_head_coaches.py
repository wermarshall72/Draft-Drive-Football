"""What the head coaches do in a match.

A head coach's rule works whoever leads the card, unlike a player's perk, and stacks with
perks and with the shop's assistant coaches. Like perks, what it looks back at comes only
from the match's recorded events (``perk_history``: a play a Challenge reversed doesn't
count), so nothing here is saved, and nothing works on a two-point try.

Same Defense and New Defense reveal whether a team repeated its secret call. ``blind`` leaves
both out, and neither adds a perk activation, event text, or anything else a screen could
show. The other coaches never depend on the call, so every estimate has them.

Big Hand and Hand Raid work in ``football_hands``, Wear Down in ``football_fatigue``, and
4th Down's kicks in ``football_kicking``.
"""

from __future__ import annotations

from dataclasses import replace

from src.engine.football import FootballMatchState
from src.engine.football_coaches import (
    FootballCoachKind,
    FootballCoachProfile,
    coaches_for_assignment,
)
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    OFFENSIVE_PLAY_FAMILIES,
    PLAY_KEYS,
    RUN_FAMILIES,
    DefensiveSchemeAction,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_perk_context import (
    GOAL_LINE_YARDS,
    FootballPerkEstimateInputs,
    opponent,
    perk_history,
)

# The most that Takeaways, Ball Hawk, and a Ball Hunter call add to a turnover chance together.
MAX_TAKEAWAY_BONUS = 0.06
OFFENSE_HAND_SIZE = 3
DEFENSE_HAND_SIZE = 2


def head_coaches(
    state: FootballMatchState, side: FootballTeamSide,
) -> tuple[FootballCoachProfile | None, FootballCoachProfile | None]:
    """``side``'s offense and defense coach."""
    roster = state.team_a if side is FootballTeamSide.TEAM_A else state.team_b
    return coaches_for_assignment(roster.coach_assignment)


def offense_coach_yards(
    state: FootballMatchState, side: FootballTeamSide, play: OffensivePlayAction,
) -> float:
    """The yards ``side``'s offense coach adds to ``play`` as things stand now."""
    coach = head_coaches(state, side)[0]
    if coach is None:
        return 0.0
    kind, family = coach.kind, OFFENSIVE_PLAY_FAMILIES[play]
    if kind is FootballCoachKind.BIG_SAVER:
        saved = state.team_a_saved_ap if side is FootballTeamSide.TEAM_A else state.team_b_saved_ap
        return min(coach.extra["cap"], saved // coach.extra["step"] * coach.value)
    if kind is FootballCoachKind.RUN_HEAVY:
        works = family in RUN_FAMILIES
    elif kind is FootballCoachKind.PASS_HEAVY:
        works = family not in RUN_FAMILIES
    elif kind is FootballCoachKind.FOURTH_DOWN:
        works = state.down == 4
    elif kind in (FootballCoachKind.MANY_PLAYS, FootballCoachKind.SAME_PLAY, FootballCoachKind.STAR_PLAYER):
        ran = perk_history(state).drive_snaps(side)
        if kind is FootballCoachKind.MANY_PLAYS:
            works = all(snap.family is not family for snap in ran)
        elif kind is FootballCoachKind.SAME_PLAY:
            works = bool(ran) and ran[-1].family is family
        else:
            works = bool(ran) and ran[-1].lead is PLAY_KEYS[play].lead
    else:
        works = False  # Big Hand changes the hand, not the play
    return coach.value if works else 0.0


def repeats_last_call(
    state: FootballMatchState, side: FootballTeamSide, scheme: DefensiveSchemeAction,
) -> bool | None:
    """Whether ``scheme`` stops the same play as ``side``'s call on its previous defensive
    drive this game, whoever leads either; None before it has had one."""
    last = perk_history(state).last_call(side)
    return None if last is None else last is DEFENSIVE_SCHEME_FAMILIES[scheme]


def near_own_goal(state: FootballMatchState, coach: FootballCoachProfile) -> bool:
    """Whether the next play starts in Last Line's zone, in front of the defense's goal."""
    return GOAL_LINE_YARDS - state.offense_field_position <= coach.extra["zone"]


def defense_coach_yards(
    state: FootballMatchState, side: FootballTeamSide, play: OffensivePlayAction,
) -> float:
    """The yards ``side``'s defense coach takes from the rival's ``play`` whatever the call:
    both teams may know it."""
    coach = head_coaches(state, side)[1]
    if coach is None:
        return 0.0
    run = OFFENSIVE_PLAY_FAMILIES[play] in RUN_FAMILIES
    works = (
        run if coach.kind is FootballCoachKind.RUN_WALL
        else not run if coach.kind is FootballCoachKind.PASS_WALL
        else coach.kind is FootballCoachKind.LAST_LINE and near_own_goal(state, coach)
    )
    return coach.value if works else 0.0


def secret_coach_yards(
    state: FootballMatchState, side: FootballTeamSide, scheme: DefensiveSchemeAction,
) -> float:
    """The yards ``side``'s Same Defense or New Defense coach takes from every rival play into
    ``scheme``. Secret from the offense: only the real play and the defense's own screen use it."""
    coach = head_coaches(state, side)[1]
    if coach is None or not coach.secret:
        return 0.0
    wanted = coach.kind is FootballCoachKind.SAME_CALL
    return coach.value if repeats_last_call(state, side, scheme) is wanted else 0.0


def offense_hand_size(state: FootballMatchState, side: FootballTeamSide) -> int:
    """The offense cards ``side`` is dealt, and keeps at a drive's end: 3, one more with its
    own Big Hand, one fewer against the other team's Hand Raid, and never below 1."""
    own, theirs = head_coaches(state, side)[0], head_coaches(state, opponent(side))[1]
    size = OFFENSE_HAND_SIZE
    if own is not None and own.kind is FootballCoachKind.BIG_HAND:
        size += round(own.value)
    if theirs is not None and theirs.kind is FootballCoachKind.HAND_RAID:
        size -= round(theirs.value)
    return max(1, size)


def wear_down_bars(state: FootballMatchState, side: FootballTeamSide) -> float:
    """The bars ``side``'s defense coach takes from the lead of every rival play, on top of
    what the play costs."""
    coach = head_coaches(state, side)[1]
    return coach.value if coach is not None and coach.kind is FootballCoachKind.WEAR_DOWN else 0.0


def kicking_coach(state: FootballMatchState, side: FootballTeamSide) -> FootballCoachProfile | None:
    """``side``'s 4th Down coach, whose kicks go farther, or None."""
    coach = head_coaches(state, side)[0]
    return coach if coach is not None and coach.kind is FootballCoachKind.FOURTH_DOWN else None


def takeaway_chance(state: FootballMatchState, side: FootballTeamSide) -> float:
    """What ``side``'s defense coach adds to every rival play's turnover chance, whatever
    the call: it reveals nothing about it."""
    coach = head_coaches(state, side)[1]
    return coach.value if coach is not None and coach.kind is FootballCoachKind.TAKEAWAYS else 0.0


def add_head_coaches(
    inputs: FootballPerkEstimateInputs,
    state: FootballMatchState,
    offense_side: FootballTeamSide,
    play: OffensivePlayAction,
    scheme: DefensiveSchemeAction,
    *,
    is_conversion: bool = False,
    blind: bool = False,
    card_turnover: float = 0.0,
) -> FootballPerkEstimateInputs:
    """The leads' perks plus both teams' head coaches. ``blind`` is the offense's view.
    ``card_turnover`` is the real call's own (Ball Hunter), under the same limit."""
    if is_conversion:
        return inputs
    defense_side = opponent(offense_side)
    yards = offense_coach_yards(state, offense_side, play) - defense_coach_yards(state, defense_side, play)
    if not blind:
        yards -= secret_coach_yards(state, defense_side, scheme)
    turnover = min(MAX_TAKEAWAY_BONUS, inputs.turnover + card_turnover + takeaway_chance(state, defense_side))
    return replace(inputs, yards=inputs.yards + yards, turnover=turnover)
