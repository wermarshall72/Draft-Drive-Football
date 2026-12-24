"""What the head coaches do to a snap.

A head coach's rule works whoever leads the card, unlike a player's perk, and stacks with
perks and with the shop's assistant coaches. Like perks, what it looks back at comes only
from the match's recorded events (``perk_history``: a play a Challenge reversed doesn't
count), so nothing here is saved, and nothing works on a two-point try.

Same Call reveals whether a team repeated its secret call. ``blind`` leaves it out, and it
adds no perk activation, event text, or anything else a screen could show.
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
    RUN_FAMILIES,
    DefensiveSchemeAction,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_perk_context import FootballPerkEstimateInputs, opponent, perk_history

# The most that Takeaways and Ball Hawk add to a turnover chance together.
MAX_TAKEAWAY_BONUS = 0.06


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
    family = OFFENSIVE_PLAY_FAMILIES[play]
    works = {
        FootballCoachKind.RUN_HEAVY: lambda: family in RUN_FAMILIES,
        FootballCoachKind.MANY_PLAYS: lambda: all(
            snap.family is not family for snap in perk_history(state).drive_snaps(side)
        ),
    }[coach.kind]()
    return coach.value if works else 0.0


def repeats_last_call(
    state: FootballMatchState, side: FootballTeamSide, scheme: DefensiveSchemeAction,
) -> bool:
    """Whether ``scheme`` stops the same play as ``side``'s call on its previous defensive
    drive this game, whoever leads either."""
    return perk_history(state).last_call(side) is DEFENSIVE_SCHEME_FAMILIES[scheme]


def defense_coach_yards(
    state: FootballMatchState, side: FootballTeamSide, scheme: DefensiveSchemeAction,
) -> float:
    """The yards ``side``'s defense coach takes from every rival play into ``scheme``.
    Secret from the offense."""
    coach = head_coaches(state, side)[1]
    if coach is None or coach.kind is not FootballCoachKind.SAME_CALL:
        return 0.0
    return coach.value if repeats_last_call(state, side, scheme) else 0.0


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
) -> FootballPerkEstimateInputs:
    """The leads' perks plus both teams' head coaches. ``blind`` is the offense's view."""
    if is_conversion:
        return inputs
    defense_side = opponent(offense_side)
    yards = offense_coach_yards(state, offense_side, play)
    if not blind:
        yards -= defense_coach_yards(state, defense_side, scheme)
    turnover = min(MAX_TAKEAWAY_BONUS, inputs.turnover + takeaway_chance(state, defense_side))
    return replace(inputs, yards=inputs.yards + yards, turnover=turnover)
