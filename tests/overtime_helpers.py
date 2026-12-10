"""Settle an overtime coin toss in tests (plan step 15)."""

from __future__ import annotations

from src.engine.football_enums import FootballCoinTossAction, FootballTeamSide
from src.engine.football_simulator import FootballMatchSimulator


def settle_toss(
    simulator: FootballMatchSimulator, first: FootballTeamSide = FootballTeamSide.TEAM_A
) -> None:
    """Call the pending toss and choose so ``first`` gets the ball first
    (the opening receiver, or overtime round 1's first offense)."""
    simulator.resolve_coin_toss(FootballCoinTossAction.CALL_HEADS)
    winner = simulator.state.match_events[-1].toss_winner
    if simulator.state.period >= 3:
        choice = (
            FootballCoinTossAction.OFFENSE_FIRST if winner is first
            else FootballCoinTossAction.DEFENSE_FIRST
        )
    else:
        choice = (
            FootballCoinTossAction.RECEIVE if winner is first
            else FootballCoinTossAction.KICK
        )
    simulator.resolve_toss_choice(choice)
