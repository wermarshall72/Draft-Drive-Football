"""Match flow helpers: periods, overtime rounds, the coin toss winner, possession changes,
defense-call bookkeeping, and event recording."""

from __future__ import annotations

import random
from dataclasses import replace

from src.engine.football import (
    FootballDeckState,
    FootballMatchEvent,
    FootballMatchResult,
    FootballMatchState,
    FootballPerkActivation,
    FootballPlayResult,
)
from src.engine.football_clock import run_clock
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAutomaticAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCoinTossAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballPerkDecision,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_rules import (
    FIRST_DOWN_YARDS,
    GOAL_LINE_YARDS,
    MAX_NONSCORING_RETURN_FIELD_POSITION,
    OVERTIME_PERIOD_SECONDS,
    OVERTIME_START_YARDS,
    REGULATION_PERIOD_SECONDS,
    TOUCHBACK_START_YARDS,
    _clamp,
    _drive_yards_remaining,
    _opponent,
)


def _swapped_scheme(event: FootballMatchEvent) -> DefensiveSchemeAction | None:
    """The call an event put in force mid-drive: Green Dog's swap or a Hard reset."""
    if event.defense_reset is not None:
        return DEFENSIVE_SCHEME_CATALOG[event.defense_reset[0]].action
    if event.action is FootballPerkDecision.GREEN_DOG_SWAP and event.card_id:
        return DEFENSIVE_SCHEME_CATALOG[event.card_id].action
    return None


def active_scheme_copy_id(state: FootballMatchState) -> str | None:
    """The card copy of the call in force: its drive's call, a Green Dog swap, or a
    Hard rival's reset, whichever came last."""
    for event in reversed(state.match_events):
        if event.defense_reset is not None:
            return event.defense_reset[1]
        if event.action is FootballPerkDecision.GREEN_DOG_SWAP:
            return event.card_copy_id
        if isinstance(event.action, DefensiveSchemeAction):
            return event.card_copy_id
    return None


def defense_reset_allowed(state: FootballMatchState) -> bool:
    """Can the defense change its call now (docs/strategy-proposal.md §2.3)?

    Only right after an offensive snap of this drive that left the offense on a
    new first down (no score, turnover, or period change), while it chooses its
    next play with clock left; once per drive; and only when the call in force is
    a card sitting in the defense's discard pile, so the swap leaves every count
    unchanged. Who may use it (Hard AI rivals only) is the AI's rule.
    """
    events = state.match_events
    if (
        state.status is not FootballMatchStatus.IN_PROGRESS
        or state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
        or state.game_clock_seconds <= 0
        or state.down != 1
        or state.current_drive_defensive_scheme is None
        or not events
    ):
        return False
    last = events[-1]
    result = last.play_result
    if (
        not isinstance(last.action, OffensivePlayAction)
        or result is None
        or result.conversion_attempt
        or result.turnover
        or result.points_scored
        or last.possession is not state.possession
        or last.period != state.period
        or last.defense_reset is not None
    ):
        return False
    for event in reversed(events):
        if event.defense_reset is not None:
            return False  # already used this drive
        if isinstance(event.action, DefensiveSchemeAction):
            break
    defense = state.team_b_defense_deck if state.possession is FootballTeamSide.TEAM_A else state.team_a_defense_deck
    if not isinstance(defense, FootballDeckState) or not defense.hand:
        return False
    active = active_scheme_copy_id(state)
    return any(card.copy_id == active for card in defense.discard_pile)


def _complete_match(state: FootballMatchState) -> FootballMatchState:
    if state.team_a_score == state.team_b_score:
        raise ValueError("A completed match cannot end in a tie.")
    winner = (
        FootballTeamSide.TEAM_A
        if state.team_a_score > state.team_b_score
        else FootballTeamSide.TEAM_B
    )
    return replace(
        state,
        status=FootballMatchStatus.COMPLETED,
        awaited_action=None,
        current_drive_defensive_scheme=None,
        conversion_team=None,
        final_result=FootballMatchResult(
            team_a_score=state.team_a_score,
            team_b_score=state.team_b_score,
            winner=winner,
            completed=True,
        ),
    )


def _advance_period_if_expired(
    state: FootballMatchState, rng: random.Random
) -> FootballMatchState:
    if (
        state.status is FootballMatchStatus.COMPLETED
        or state.game_clock_seconds > 0
        or state.awaited_action is FootballAwaitedAction.CONVERSION
    ):
        return state
    if state.period == 1:
        # Halftime ends the drive. The team that received the opening kickoff
        # kicks to start period 2 (``_reset_for_period_boundary`` resolves the
        # kickoff); until then the receiving team holds a placeholder spot.
        assert state.opening_possession is not None
        return replace(
            state,
            period=2,
            game_clock_seconds=REGULATION_PERIOD_SECONDS,
            possession=_opponent(state.opening_possession),
            down=1,
            yards_to_go=FIRST_DOWN_YARDS,
            offense_field_position=TOUCHBACK_START_YARDS,
            awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
            current_drive_defensive_scheme=None,
            conversion_team=None,
        )
    if state.period == 2 and state.team_a_score != state.team_b_score:
        return _complete_match(state)
    if state.period == 2:
        # Tied after regulation: college overtime opens with its own coin toss
        # (Team A calls it); the toss winner's choice sets round 1's order.
        return replace(
            state,
            period=3,
            game_clock_seconds=OVERTIME_PERIOD_SECONDS,
            down=1,
            yards_to_go=FIRST_DOWN_YARDS,
            offense_field_position=OVERTIME_START_YARDS,
            possession=FootballTeamSide.TEAM_A,
            awaited_action=FootballAwaitedAction.COIN_TOSS,
            current_drive_defensive_scheme=None,
            conversion_team=None,
        )
    return state  # overtime periods never expire (no clock)


def _redeals_hands(previous_period: int, period: int) -> bool:
    """Halftime and every overtime round's start reshuffle and redeal every hand."""
    return period == previous_period + 1


def toss_winner(state: FootballMatchState) -> FootballTeamSide | None:
    """Who won the coin toss now being decided (awaiting its choice), else None."""
    if state.awaited_action is not FootballAwaitedAction.TOSS_CHOICE or not state.match_events:
        return None
    return state.match_events[-1].toss_winner


def overtime_first_offense(state: FootballMatchState) -> FootballTeamSide | None:
    """The team on offense first in overtime round 1 (from the toss), else None."""
    if state.period < 3:
        return None
    for event in reversed(state.match_events):
        if event.action is FootballCoinTossAction.OFFENSE_FIRST:
            return event.toss_winner
        if event.action is FootballCoinTossAction.DEFENSE_FIRST:
            return _opponent(event.toss_winner)
        if event.period < 3:
            break
    return None


def overtime_round_offense(
    state: FootballMatchState, period: int | None = None
) -> FootballTeamSide | None:
    """Who is on offense first in an overtime round: the toss order in odd
    rounds, reversed in even ones. None before the overtime toss."""
    first = overtime_first_offense(state)
    period = state.period if period is None else period
    if first is None or period < 3:
        return None
    return first if (period - 3) % 2 == 0 else _opponent(first)


def overtime_possession_number(state: FootballMatchState) -> int | None:
    """1 or 2: which of the round's two drives is under way; None outside a round."""
    first = overtime_round_offense(state)
    if first is None or state.awaited_action in (
        FootballAwaitedAction.COIN_TOSS, FootballAwaitedAction.TOSS_CHOICE,
    ) or state.status is FootballMatchStatus.COMPLETED:
        return None
    return 1 if state.possession is first else 2


def _overtime_drive_start(state: FootballMatchState, offense: FootballTeamSide) -> FootballMatchState:
    return replace(
        state,
        possession=offense,
        down=1,
        yards_to_go=FIRST_DOWN_YARDS,
        offense_field_position=OVERTIME_START_YARDS,
        awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        current_drive_defensive_scheme=None,
        conversion_team=None,
    )


def _overtime_after_drive(state: FootballMatchState, drive_team: FootballTeamSide) -> FootballMatchState:
    """An overtime drive just ended (its points already counted).

    After the round's first drive the other team drives from the 25. After the
    second, the leader wins; still tied, the next round starts (period + 1, the
    order reversed). A drive ends on a touchdown's try, a field goal attempt, a
    turnover, a failed fourth down, or a punt.
    """
    first = overtime_round_offense(state)
    if first is None:
        raise RuntimeError("An overtime drive ended before the overtime toss.")
    if drive_team is first:
        return _overtime_drive_start(state, _opponent(drive_team))
    if state.team_a_score != state.team_b_score:
        return _complete_match(state)
    next_period = state.period + 1
    following = overtime_round_offense(state, next_period)
    assert following is not None
    return _overtime_drive_start(replace(state, period=next_period), following)


def _overtime_second_team_leads(state: FootballMatchState, offense: FootballTeamSide) -> bool:
    """The round's second team just took the lead: the game ends at once."""
    first = overtime_round_offense(state)
    if first is None or offense is first:
        return False
    own, other = (
        (state.team_a_score, state.team_b_score)
        if offense is FootballTeamSide.TEAM_A
        else (state.team_b_score, state.team_a_score)
    )
    return own > other


def _after_possession_change(
    state: FootballMatchState,
    *,
    possession: FootballTeamSide,
    field_position: float,
    clock_cost: int,
) -> FootballMatchState:
    field_position = _clamp(field_position, 0.0, GOAL_LINE_YARDS)
    if field_position == GOAL_LINE_YARDS:
        # A non-scoring drive cannot start on the goal line with positive yards to go.
        field_position = MAX_NONSCORING_RETURN_FIELD_POSITION
    return replace(
        state,
        possession=possession,
        down=1,
        yards_to_go=min(FIRST_DOWN_YARDS, _drive_yards_remaining(field_position)),
        offense_field_position=field_position,
        game_clock_seconds=run_clock(state, clock_cost),
        awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        current_drive_defensive_scheme=None,
    )


def _record_event(
    state: FootballMatchState,
    *,
    action: (
        OffensivePlayAction
        | FootballBonusCardAction
        | DefensiveSchemeAction
        | FootballFourthDownAction
        | FootballConversionAction
        | FootballAutomaticAction
        | FootballPerkDecision
        | FootballCoinTossAction
    ),
    play_result: FootballPlayResult | None = None,
    points_scored: int = 0,
    scoring_team: FootballTeamSide | None = None,
    field_goal_distance: float | None = None,
    clock_seconds_used: int = 0,
    perk_effects: tuple[str, ...] = (),
    description: str | None = None,
    gross_yards: float | None = None,
    return_yards: float | None = None,
    blocked: bool = False,
    card_id: str | None = None,
    card_copy_id: str | None = None,
    reverses_event_sequences: tuple[int, ...] = (),
    perk_activations: tuple[FootballPerkActivation, ...] = (),
    kick_down: int | None = None,
    toss_result: str | None = None,
    toss_winner: FootballTeamSide | None = None,
) -> FootballMatchState:
    event = FootballMatchEvent(
        sequence=len(state.match_events) + 1,
        action=action,
        team_a_score=state.team_a_score,
        team_b_score=state.team_b_score,
        possession=state.possession,
        offense_field_position=state.offense_field_position,
        down=state.down,
        yards_to_go=state.yards_to_go,
        game_clock_seconds=state.game_clock_seconds,
        period=state.period,
        status=state.status,
        clock_seconds_used=clock_seconds_used,
        play_result=play_result,
        points_scored=points_scored,
        scoring_team=scoring_team,
        field_goal_distance=field_goal_distance,
        perk_effects=perk_effects,
        description=description,
        gross_yards=gross_yards,
        return_yards=return_yards,
        blocked=blocked,
        card_id=card_id,
        card_copy_id=card_copy_id,
        reverses_event_sequences=reverses_event_sequences,
        perk_activations=perk_activations,
        kick_down=kick_down,
        toss_result=toss_result,
        toss_winner=toss_winner,
    )
    events = state.match_events + (event,)
    first = events[0]
    score_a = first.team_a_score - (
        first.points_scored if first.scoring_team is FootballTeamSide.TEAM_A else 0
    )
    score_b = first.team_b_score - (
        first.points_scored if first.scoring_team is FootballTeamSide.TEAM_B else 0
    )
    reversed_sequences: set[int] = set()
    for recorded_event in events:
        for sequence in recorded_event.reverses_event_sequences:
            if sequence in reversed_sequences:
                continue
            reversed_event = events[sequence - 1]
            if reversed_event.scoring_team is FootballTeamSide.TEAM_A:
                score_a -= reversed_event.points_scored
            elif reversed_event.scoring_team is FootballTeamSide.TEAM_B:
                score_b -= reversed_event.points_scored
            reversed_sequences.add(sequence)
        if recorded_event.sequence not in reversed_sequences:
            if recorded_event.scoring_team is FootballTeamSide.TEAM_A:
                score_a += recorded_event.points_scored
            elif recorded_event.scoring_team is FootballTeamSide.TEAM_B:
                score_b += recorded_event.points_scored
        if (recorded_event.team_a_score, recorded_event.team_b_score) != (
            score_a,
            score_b,
        ):
            raise ValueError("Match event scores do not reconcile with scoring events.")
    if (state.team_a_score, state.team_b_score) != (score_a, score_b):
        raise ValueError("Match state scores do not match the recorded event history.")
    return replace(state, match_events=events)


def _add_score(
    state: FootballMatchState, team: FootballTeamSide, points: int
) -> FootballMatchState:
    return replace(
        state,
        team_a_score=state.team_a_score + (points if team is FootballTeamSide.TEAM_A else 0),
        team_b_score=state.team_b_score + (points if team is FootballTeamSide.TEAM_B else 0),
    )
