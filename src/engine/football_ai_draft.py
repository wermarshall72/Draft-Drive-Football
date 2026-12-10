"""Seeded AI drafting: partner- and coach-aware draft weights."""

from __future__ import annotations

import random
from dataclasses import replace

from src.engine.football_coaches import COACH_PAIR_OFFERS, FootballCoachPair
from src.engine.football_enums import (
    FOOTBALL_PLAY_MATCHUPS,
    FOOTBALL_SCHEME_MATCHUPS,
    FootballCardFamily,
    FootballPosition,
)
from src.engine.football_player_catalog import FootballPlayerType, player_type_offer, roll_prospect
from src.engine.football_roster import FootballCoach, FootballRoster, FootballSpecialTeams

# Draft weights for one offered player (two specialists and a basic player).
DRAFT_BASE_WEIGHT = 1.0
DRAFT_BASIC_WEIGHT = 0.6
DRAFT_PARTNER_WEIGHT = 1.5  # the candidate is the partner of an already-drafted player
DRAFT_MUTUAL_WEIGHT = 0.5  # ...and that player is the candidate's own partner too
DRAFT_DECK_FIT_WEIGHT = 1.0  # the perk's families are among the coach's three best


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
    drafted: list[FootballPlayerType] = []
    for position in FootballPosition:
        offer = player_type_offer(position, rng)
        weights = [draft_weight(item, drafted, coach_pair) for item in offer]
        selected_type = rng.choices(offer, weights)[0]
        drafted.append(selected_type)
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


def _perk_families(player_type: FootballPlayerType) -> frozenset[FootballCardFamily]:
    """The families where a specialist's perk can matter.

    Partner-required perks need the pair's own family; the rest work in every
    family the player contributes to.
    """
    perk = player_type.perk
    if perk is None:
        return frozenset()
    offense = player_type.position in (
        FootballPosition.QB, FootballPosition.RB, FootballPosition.WR, FootballPosition.O_LINE,
    )
    families = []
    for family in FootballCardFamily:
        contributors = (
            FOOTBALL_PLAY_MATCHUPS[family][0] if offense else FOOTBALL_SCHEME_MATCHUPS[family][0]
        )
        if player_type.position not in contributors:
            continue
        if perk.partner_required and player_type.partner_position not in contributors:
            continue
        families.append(family)
    return frozenset(families)


def _coach_families(pair: FootballCoachPair, offense: bool) -> frozenset[FootballCardFamily]:
    """The three families whose contributors this coach pair boosts most (deck tilt)."""
    coach = pair.offense if offense else pair.defense
    scored = []
    for index, family in enumerate(FootballCardFamily):
        contributors = (
            FOOTBALL_PLAY_MATCHUPS[family][0] if offense else FOOTBALL_SCHEME_MATCHUPS[family][0]
        )
        scored.append((sum(coach.position_modifiers[position] for position in contributors), -index, family))
    scored.sort(reverse=True)
    return frozenset(family for _, _, family in scored[:3])


def draft_weight(
    candidate: FootballPlayerType,
    drafted: list[FootballPlayerType],
    coach_pair: FootballCoachPair,
) -> float:
    """How much the AI likes one offered player, given its picks so far.

    It favors partners of players it already drafted (more when the link is
    mutual) and perks that fit the families its coach pair tilts its deck
    toward. The pick itself is a seeded weighted choice, so drafts still vary.
    """
    if candidate.partner_position is None:
        return DRAFT_BASIC_WEIGHT
    weight = DRAFT_BASE_WEIGHT
    for player in drafted:
        if player.partner_position is candidate.position:
            weight += DRAFT_PARTNER_WEIGHT
            if candidate.partner_position is player.position:
                weight += DRAFT_MUTUAL_WEIGHT
            break
    offense = candidate.position in (
        FootballPosition.QB, FootballPosition.RB, FootballPosition.WR, FootballPosition.O_LINE,
    )
    if _perk_families(candidate) & _coach_families(coach_pair, offense):
        weight += DRAFT_DECK_FIT_WEIGHT
    return weight
