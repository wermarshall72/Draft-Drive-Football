"""Matchup power: the two leads' power after energy, coaches, and perks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from src.engine.football_coaches import coaches_for_assignment
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballCoachUpgradeEffect,
    FootballPosition,
    FootballStopResult,
    OffensivePlayAction,
    stop_result,
)
from src.engine.football_fatigue import FULL_BARS, MIN_BARS, power_kept
from src.engine.football_perk_context import NO_PERK_INPUTS, FootballPerkEstimateInputs
from src.engine.football_player_catalog import player_contribution_modifier
from src.engine.football_roster import FootballPlayer, FootballRoster
from src.engine.football_rules import (
    coach_power_floor,
    coach_power_multiplier,
    coach_stamina_bonus,
    effective_player_stamina,
)


@dataclass(frozen=True)
class FootballMatchupPower:
    offense: float
    defense: float
    result: FootballStopResult

    @property
    def edge(self) -> float:
        """The offense lead's power less the defense lead's."""
        return self.offense - self.defense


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
    """The play's lead against the call's lead. ``offense_energy`` and
    ``defense_energy`` give players' bars by position (missing means fresh).
    ``offense_card_power`` / ``defense_card_power`` are a card effect's flat power
    for that card's lead (``football_card_effects``), added with the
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

    def lead_power(roster, position, energy, upgrades, card_power, *, offense: bool) -> float:
        side = "offense" if offense else "defense"
        coach = coaches_for_assignment(roster.coach_assignment)[0 if offense else 1]
        return (
            _adjusted_player_power(
                roster.players[position],
                energy.get(position, FULL_BARS),
                stamina_bonus=coach_stamina_bonus(upgrades, offense=offense),
                power_delta=perk_inputs.power_delta(side, position) + card_power,
                power_floor=coach_power_floor(upgrades, offense=offense),
            )
            * player_contribution_modifier(
                coach.position_modifiers[position] if coach is not None else 0.0,
            )
            * coach_power_multiplier(upgrades, offense=offense)
        )

    return FootballMatchupPower(
        lead_power(
            offense_roster, OFFENSIVE_PLAY_CATALOG[play.value].lead, offense_energy,
            offense_coach_upgrades, offense_card_power, offense=True,
        ),
        lead_power(
            defense_roster, DEFENSIVE_SCHEME_CATALOG[scheme.value].lead, defense_energy,
            defense_coach_upgrades, defense_card_power, offense=False,
        ),
        perk_inputs.result if perk_inputs.result is not None else stop_result(scheme, play),
    )
