"""The draft: three players a pick, no perk twice, no help for the coach, and saves."""

import json
import random

import pytest

from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import STANDARD_POWER_ADJUSTMENT, FootballAIDifficulty
from src.engine.football_controller import FootballGameController
from src.engine.football_enums import FootballPosition, FootballTeamSide
from src.engine.football_player_catalog import DRAFT_BASE_STATS, STAT_SPREAD, perks_for_position
from src.engine.football_run_state import FootballRunPhase
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER, FootballTeamBuilder
from src.engine.save_data import UnsupportedSave
from tests.football_run_driver import new_controller


def _draft(seed: int, coach: int = 0):
    builder = FootballTeamBuilder("Owls", seed)
    builder.hire_staff("run_heavy", "takeaways")
    offers = []
    for index, position in enumerate(PLAYER_DRAFT_ORDER):
        offers.append(tuple(candidate.player for candidate in builder.current_offer))
        builder.choose_player(position, (seed + index) % 3)
    return builder, offers


def test_no_perk_is_offered_again_once_drafted() -> None:
    for seed in range(40):
        builder, offers = _draft(seed)
        taken: set = set()
        for position, offer in zip(PLAYER_DRAFT_ORDER, offers):
            kinds = [kind for player in offer for kind in player.perks]
            assert len(kinds) == len(set(kinds)) == 3 and not taken & set(kinds)
            assert set(kinds) <= {perk.kind for perk in perks_for_position(position)}
            taken.update(builder.state.selected_players[position].perks)
        assert len(taken) == 8


def test_offers_are_deterministic_for_a_seed_and_ignore_the_coach() -> None:
    assert _draft(9)[1] == _draft(9)[1] != _draft(10)[1]
    assert _draft(9)[1] == _draft(9, coach=1)[1] == _draft(9, coach=2)[1]


def test_rivals_draft_by_the_same_rules() -> None:
    def roster(seed):
        return FootballAI(FootballTeamSide.TEAM_B, FootballAIDifficulty.STANDARD, seed,
                          "Rivals").generate_opponent_roster()

    assert roster(3) == roster(3)
    seen = set()
    for seed in range(30):
        players = roster(seed).players
        kinds = [kind for player in players.values() for kind in player.perks]
        assert len(kinds) == len(set(kinds)) == 8
        seen.update(kinds)
        for player in players.values():
            assert abs(player.power - STANDARD_POWER_ADJUSTMENT - DRAFT_BASE_STATS[0]) <= STAT_SPREAD[0]
    assert len(seen) == 20


# -- saves --------------------------------------------------------------------------------


def _mid_draft_controller(seed: int = 4) -> FootballGameController:
    controller = new_controller(seed)
    controller.hire_staff("run_heavy", "takeaways")
    for position in PLAYER_DRAFT_ORDER[:3]:
        controller.choose_player(position, 0)
    assert controller.state.phase is FootballRunPhase.PLAYER_DRAFT
    return controller


def test_a_mid_draft_run_restores_and_finishes_the_same_draft() -> None:
    controller = _mid_draft_controller()
    data = json.loads(json.dumps(controller.to_save_data()))
    offer = data["builder"]["current_offer"]
    assert all(len(item["perks"]) == 1 and isinstance(item["perks"][0], str) for item in offer)
    restored = FootballGameController.from_save_data(data)
    rng = random.Random(8)
    while controller.state.phase is FootballRunPhase.PLAYER_DRAFT:
        assert restored.state.team_builder == controller.state.team_builder
        position, choice = controller.state.team_builder.required_position, rng.randrange(3)
        controller.choose_player(position, choice)
        restored.choose_player(position, choice)
    assert restored.to_save_data() == controller.to_save_data()


def test_an_unknown_or_wrong_sided_perk_in_a_save_is_refused() -> None:
    for perk in ("mesh_reader", "brick_wall"):
        data = json.loads(json.dumps(_mid_draft_controller().to_save_data()))
        assert data["builder"]["current_offer"][0]["position"] == FootballPosition.O_LINE.value
        data["builder"]["current_offer"][0]["perks"] = [perk]
        with pytest.raises(UnsupportedSave):
            FootballGameController.from_save_data(data)
