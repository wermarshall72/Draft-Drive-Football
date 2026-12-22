"""Matchup power: player power after energy, coaches, perks, and stops."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from src.engine.football_coaches import coaches_for_assignment
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballCoachUpgradeEffect,
    FootballPosition,
    OffensivePlayAction,
)
from src.engine.football_fatigue import FULL_BARS, MIN_BARS, power_kept
from src.engine.football_perk_context import NO_PERK_INPUTS, FootballPerkEstimateInputs
from src.engine.football_player_catalog import player_contribution_modifier
from src.engine.football_roster import FootballPlayer, FootballRoster
from src.engine.football_rules import (
    MATCHED_SCHEME_DEFENSE_MULTIPLIER,
    MATCHED_SCHEME_OFFENSE_MULTIPLIER,
    _scheme_matches_play,
    coach_power_floor,
    coach_power_multiplier,
    coach_stamina_bonus,
    effective_player_stamina,
)


@dataclass(frozen=True)
class FootballMatchupPower:
    offense: float
    defense: float
    scheme_matches_play: bool


def _adjusted_player_power(
    player: FootballPlayer,
    bars: float = FULL_BARS,
    *,
    stamina_bonus: float = 0.0,
    power_delta: float = 0.0,
    power_floor: float | None = None,
) -> float:
    """Base power plus flat perk power (floor 0), then the player's energy: each
    lost bar costs 0.5 x (1 - effective stamina), never below the side's coach power
    floor (``football_fatigue.power_kept``)."""
    return max(0.0, player.power + power_delta) * power_kept(
        bars, effective_player_stamina(player, stamina_bonus), power_floor,
    )


def _energy_map(energy: Mapping[FootballPosition, float] | None, what: str) -> Mapping:
    if energy is None:
        return {}
    if not isinstance(energy, Mapping) or any(
        not isinstance(position, FootballPosition)
        or isinstance(value, bool) or not isinstance(value, (int, float))
        or not MIN_BARS <= value <= FULL_BARS
        for position, value in energy.items()
    ):
        raise ValueError(f"{what} energy must map positions to 1-4 bars.")
    return energy


def calculate_matchup_power(
    offense_roster: FootballRoster,
    defense_roster: FootballRoster,
    play: OffensivePlayAction,
    scheme: DefensiveSchemeAction,
    *,
    offense_energy: Mapping[FootballPosition, float] | None = None,
    defense_energy: Mapping[FootballPosition, float] | None = None,
    offense_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = (),
    defense_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = (),
    perk_inputs: FootballPerkEstimateInputs = NO_PERK_INPUTS,
    offense_card_power: float = 0.0,
    defense_card_power: float = 0.0,
) -> FootballMatchupPower:
    """Both sides' power for a play into a call. ``offense_energy`` and
    ``defense_energy`` give players' bars by position (missing means fresh).
    ``offense_card_power`` / ``defense_card_power`` are a card effect's flat power
    for each of that card's players (``football_card_effects``), added with the
    perks' before energy."""
    if not isinstance(offense_roster, FootballRoster) or not isinstance(
        defense_roster, FootballRoster
    ):
        raise ValueError("Matchup power requires two football rosters.")
    if not isinstance(play, OffensivePlayAction):
        raise ValueError("Matchup power requires an offensive play.")
    if not isinstance(scheme, DefensiveSchemeAction):
        raise ValueError("Matchup power requires a defensive scheme.")
    offense_energy = _energy_map(offense_energy, "Offense")
    defense_energy = _energy_map(defense_energy, "Defense")

    offense_positions = OFFENSIVE_PLAY_CATALOG[play.value].contributors
    defense_positions = DEFENSIVE_SCHEME_CATALOG[scheme.value].contributors
    offense_players = [offense_roster.players[position] for position in offense_positions]
    defense_players = [defense_roster.players[position] for position in defense_positions]
    offense_coach, _ = coaches_for_assignment(offense_roster.coach_assignment)
    _, defense_coach = coaches_for_assignment(defense_roster.coach_assignment)
    offense_stamina_bonus = coach_stamina_bonus(offense_coach_upgrades, offense=True)
    defense_stamina_bonus = coach_stamina_bonus(defense_coach_upgrades, offense=False)
    offense_floor = coach_power_floor(offense_coach_upgrades, offense=True)
    defense_floor = coach_power_floor(defense_coach_upgrades, offense=False)
    offense_power = sum([
        _adjusted_player_power(
            player,
            offense_energy.get(player.position, FULL_BARS),
            stamina_bonus=offense_stamina_bonus,
            power_delta=perk_inputs.power_delta("offense", player.position) + offense_card_power,
            power_floor=offense_floor,
        )
        * player_contribution_modifier(
            offense_coach.position_modifiers[player.position]
            if offense_coach is not None
            else 0.0,
        )
        for player in offense_players
    ])
    defense_power = sum([
        _adjusted_player_power(
            player,
            defense_energy.get(player.position, FULL_BARS),
            stamina_bonus=defense_stamina_bonus,
            power_delta=perk_inputs.power_delta("defense", player.position) + defense_card_power,
            power_floor=defense_floor,
        )
        * player_contribution_modifier(
            defense_coach.position_modifiers[player.position]
            if defense_coach is not None
            else 0.0,
        )
        for player in defense_players
    ])
    matches = (
        _scheme_matches_play(scheme, play)
        if perk_inputs.counter is None
        else perk_inputs.counter
    )
    if matches:
        defense_power *= MATCHED_SCHEME_DEFENSE_MULTIPLIER
        offense_power *= MATCHED_SCHEME_OFFENSE_MULTIPLIER
    offense_power *= coach_power_multiplier(offense_coach_upgrades, offense=True)
    defense_power *= coach_power_multiplier(defense_coach_upgrades, offense=False)
    return FootballMatchupPower(offense_power, defense_power, matches)
