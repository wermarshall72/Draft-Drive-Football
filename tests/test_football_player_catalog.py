import random
from dataclasses import replace

import pytest

from src.engine.football_enums import FootballPosition
from src.engine.football_roster import FootballPlayer
from src.engine import football_player_catalog as player_catalog
from src.engine.football_player_catalog import (
    BASIC_PLAYER_TYPES,
    DEFENSIVE_POSITIONS,
    OFFENSIVE_POSITIONS,
    PLAYER_TYPES,
    PLAYER_TYPES_BY_POSITION,
    TRANSFER_PLAYER_TYPES,
    FootballPlayerPerk,
    player_contribution_modifier,
    player_from_type,
    player_type_for_id,
    player_type_offer,
)

# Player perks are paused in the game until step 25; their code is kept working here.
pytestmark = pytest.mark.usefixtures("player_perks_on")


def test_catalog_has_six_specialists_and_one_basic_per_position() -> None:
    assert len(PLAYER_TYPES) == 56
    assert len(BASIC_PLAYER_TYPES) == 8
    for position, player_types in PLAYER_TYPES_BY_POSITION.items():
        specialists = tuple(item for item in player_types if item.specialist)
        basics = tuple(item for item in player_types if not item.specialist)
        assert len(specialists) == 6
        assert len(basics) == 1
        assert basics[0].perk is None and basics[0].type_id.startswith("basic_")
        assert all(item.perk is not None for item in specialists)
    assert all(item.specialist for item in TRANSFER_PLAYER_TYPES)


def test_specialist_marker_must_match_the_perk() -> None:
    specialist = PLAYER_TYPES_BY_POSITION[FootballPosition.QB][0]
    basic = BASIC_PLAYER_TYPES[0]
    with pytest.raises(ValueError, match="Basic player types cannot have perks"):
        replace(basic, own_perk=specialist.own_perk)
    with pytest.raises(ValueError, match="Specialist player types require a typed perk"):
        replace(specialist, own_perk=None)
    with pytest.raises(ValueError, match="specialist marker must be a boolean"):
        replace(specialist, specialist=1)


def test_player_types_have_no_partner() -> None:
    assert not any(hasattr(item, "partner_position") for item in PLAYER_TYPES + TRANSFER_PLAYER_TYPES)
    assert not any(hasattr(item.perk, "partner_required")
                   for item in PLAYER_TYPES + TRANSFER_PLAYER_TYPES if item.perk is not None)


def test_perks_are_distinct_within_each_side_and_typed() -> None:
    for positions in (OFFENSIVE_POSITIONS, DEFENSIVE_POSITIONS):
        perks = [
            item.perk
            for item in PLAYER_TYPES
            if item.position in positions and item.perk is not None
        ]
        assert len(perks) == 24
        assert len({perk.name for perk in perks}) == 24
        assert all(isinstance(perk, FootballPlayerPerk) for perk in perks)
    kinds = [item.perk.kind for item in PLAYER_TYPES if item.perk is not None]
    assert len(kinds) == len(set(kinds)) == 48


def test_player_type_validation_rejects_unknown_and_wrong_position_ids() -> None:
    qb_type = PLAYER_TYPES_BY_POSITION[FootballPosition.QB][0]
    with pytest.raises(ValueError, match="Unknown player type"):
        player_type_for_id("missing")
    with pytest.raises(ValueError, match="must match"):
        FootballPlayer(
            "Wrong position",
            FootballPosition.RB,
            50,
            0.1,
            0.5,
            qb_type.type_id,
        )


def test_offer_has_three_distinct_types_from_the_position() -> None:
    for position in FootballPosition:
        offer = player_type_offer(position, random.Random(23))
        assert len(offer) == 3 and len({item.type_id for item in offer}) == 3
        assert all(item.position is position for item in offer)


def test_contribution_modifier_is_the_coach_alone_with_an_upper_only_cap() -> None:
    """No partnership term: the multiplier is 1 + the coach's position modifier."""
    assert not hasattr(player_catalog, "PARTNERSHIP_BONUS")
    assert player_contribution_modifier(0.0) == 1.0
    assert player_contribution_modifier(0.20) == pytest.approx(1.20)
    assert player_contribution_modifier(0.50) == pytest.approx(1.30)
    assert player_contribution_modifier(-0.10) == pytest.approx(0.90)


def test_play_power_has_no_partnership_term() -> None:
    """A play's lead contributes the same power whether or not they are a specialist
    whose old partner is also on the team (the old +10%)."""
    from src.engine.football_enums import DefensiveSchemeAction, OffensivePlayAction
    from src.engine.football_matchup import calculate_matchup_power
    from src.engine.football_roster import FootballCoach, FootballRoster, FootballSpecialTeams

    def roster(types: dict) -> FootballRoster:
        players = {
            position: player_from_type(types.get(position, BASIC_BY_POSITION[position]), power=50.0)
            for position in FootballPosition
        }
        return FootballRoster("Team", players, FootballCoach("Coach"), FootballSpecialTeams("Kickers"))

    by_id = player_catalog.PLAYER_TYPES_BY_ID
    basic = roster({})
    paired = roster({FootballPosition.QB: by_id["qb_rb_mesh_reader"],
                     FootballPosition.RB: by_id["rb_qb_checkdown_back"]})
    play, scheme = OffensivePlayAction.OUTSIDE_RUN_QB, DefensiveSchemeAction.STOP_INSIDE_RUN_DL
    assert calculate_matchup_power(paired, basic, play, scheme) == calculate_matchup_power(basic, basic, play, scheme)
    assert calculate_matchup_power(paired, basic, play, scheme).offense == pytest.approx(50.0)  # the lead alone


BASIC_BY_POSITION = {item.position: item for item in BASIC_PLAYER_TYPES}
