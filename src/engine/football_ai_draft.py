"""Seeded AI drafting."""

from __future__ import annotations

import random
from dataclasses import replace

from src.engine.football_coaches import COACH_PAIR_OFFERS
from src.engine.football_enums import FootballPosition
from src.engine.football_player_catalog import FootballPlayerType, player_type_offer, roll_prospect
from src.engine.football_roster import FootballCoach, FootballRoster, FootballSpecialTeams

# Draft weights for one offered player (two specialists and a basic player).
DRAFT_BASE_WEIGHT = 1.0
DRAFT_BASIC_WEIGHT = 0.6


def draft_roster(rng: random.Random, team_name: str) -> FootballRoster:
    """An AI team's draft on ``rng``: a seeded coach pair, then one weighted pick
    from each position's three-type offer, each rolling the draft spread. No
    difficulty offset is applied."""
    if not isinstance(rng, random.Random):
        raise ValueError("An AI draft requires a random.Random instance.")
    if not isinstance(team_name, str) or not team_name.strip():
        raise ValueError("Opponent team name must be a non-empty string.")
    coach_pair = rng.choice(COACH_PAIR_OFFERS)
    players = {}
    for position in FootballPosition:
        offer = player_type_offer(position, rng)
        weights = [draft_weight(item) for item in offer]
        selected_type = rng.choices(offer, weights)[0]
        players[position] = roll_prospect(
            selected_type, rng, name=f"{team_name} {selected_type.name}",
        )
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


def draft_weight(candidate: FootballPlayerType) -> float:
    """How much the AI likes one offered player: a specialist over a Basic one. The pick
    is a seeded weighted choice, so drafts still vary."""
    return DRAFT_BASE_WEIGHT if candidate.specialist else DRAFT_BASIC_WEIGHT
