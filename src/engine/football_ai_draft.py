"""Seeded AI drafting."""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import replace

from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_coaches import FootballCoachPair
from src.engine.football_enums import FootballPlayerPerkKind, FootballPosition
from src.engine.football_player_catalog import DRAFT_BASE_STATS, draft_offer, stat_trade, stat_worth
from src.engine.football_roster import (
    FootballCoach,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)

# How much a rival's taste varies from pick to pick, in power.
DRAFT_TASTE = 8.0
# The same for a rival with a plan: the better it follows one, the less it varies.
PLAN_DRAFT_TASTE = {
    FootballAIDifficulty.EASY: 8.0, FootballAIDifficulty.STANDARD: 4.0, FootballAIDifficulty.HARD: 1.5,
}


def draft_value(player: FootballPlayer) -> float:
    """What a drafted player's stats are worth to a rival, in power. Every split is worth
    about the same, so only a perk that changes a stat's worth moves it: an Iron Man never
    tires on the plays he leads, so more or less stamina than average is nothing to him."""
    power, big_play, stamina = stat_worth(player)
    if FootballPlayerPerkKind.IRON_MAN in player.perks:
        stamina = DRAFT_BASE_STATS[2] / stat_trade(player.position).stamina
    return power + big_play + stamina


def _worth(player: FootballPlayer, perk_power) -> float:
    if perk_power is None:
        return draft_value(player)
    return sum(stat_worth(player)) + sum(perk_power(player.position, perk) for perk in player.perks)


def draft_roster(
    rng: random.Random, team_name: str, staff: FootballCoachPair | None = None, *,
    perk_power: Callable[[FootballPosition, FootballPlayerPerkKind], float] | None = None,
    taste: float = DRAFT_TASTE,
) -> FootballRoster:
    """An AI team's draft on ``rng`` by the human's own draft rules (``draft_offer``): at each
    position the choice worth most to it (``draft_value``) plus a random ``taste``. With a plan
    a perk counts too, at what ``perk_power`` says it is worth there, so a perk that fits wins
    and otherwise the better player does.
    ``staff`` is its head coaches, chosen by the caller. No difficulty
    offset is applied."""
    if not isinstance(rng, random.Random):
        raise ValueError("An AI draft requires a random.Random instance.")
    if not isinstance(team_name, str) or not team_name.strip():
        raise ValueError("Opponent team name must be a non-empty string.")
    players = {}
    drafted: list[FootballPlayerPerkKind] = []
    for position in FootballPosition:
        offer = draft_offer(position, rng, drafted)
        player = max(offer, key=lambda choice: _worth(choice, perk_power) + rng.uniform(0.0, taste))
        players[position] = replace(player, name=f"{team_name} {player.name}")
        drafted += player.perks
    return FootballRoster(
        team_name=team_name,
        players=players,
        coach=FootballCoach(f"{team_name} Coach"),
        special_teams=FootballSpecialTeams(f"{team_name} Special Teams"),
        coach_assignment=staff.assignment if staff is not None else None,
    )


def with_power_bonus(roster: FootballRoster, bonus: float) -> FootballRoster:
    """Every player's power plus ``bonus`` (difficulty offset, playoff step)."""
    if not bonus:
        return roster
    players = {
        position: replace(player, power=player.power + bonus)
        for position, player in roster.players.items()
    }
    return replace(roster, players=players)
