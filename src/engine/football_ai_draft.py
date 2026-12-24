"""Seeded AI drafting."""

from __future__ import annotations

import random
from dataclasses import replace

from src.engine.football_coaches import COACH_PAIR_OFFERS
from src.engine.football_enums import FootballPlayerPerkKind, FootballPosition
from src.engine.football_player_catalog import draft_offer
from src.engine.football_roster import FootballCoach, FootballRoster, FootballSpecialTeams


def draft_roster(rng: random.Random, team_name: str) -> FootballRoster:
    """An AI team's draft on ``rng``: a seeded coach pair, then an even
    pick from each position's offer, made by the human's own draft rules (``draft_offer``).
    No difficulty offset is applied."""
    if not isinstance(rng, random.Random):
        raise ValueError("An AI draft requires a random.Random instance.")
    if not isinstance(team_name, str) or not team_name.strip():
        raise ValueError("Opponent team name must be a non-empty string.")
    coach_pair = rng.choice(COACH_PAIR_OFFERS)
    players = {}
    drafted: list[FootballPlayerPerkKind] = []
    for position in FootballPosition:
        player = rng.choice(draft_offer(position, rng, drafted))
        players[position] = replace(player, name=f"{team_name} {player.name}")
        drafted += player.perks
    return FootballRoster(
        team_name=team_name,
        players=players,
        coach=FootballCoach(f"{coach_pair.offense.name} / {coach_pair.defense.name}"),
        special_teams=FootballSpecialTeams(f"{team_name} Special Teams"),
        coach_assignment=coach_pair.assignment,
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
