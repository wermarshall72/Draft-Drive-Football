"""Player-perk names and results (each perk's one line: test_effect_lines.py)."""

from __future__ import annotations

import pytest

from src.engine.football import FootballPerkActivation
from src.engine.football_enums import FootballPlayerPerkKind as K, FootballPosition, FootballTeamSide
from src.engine.football_player_catalog import PLAYER_PERKS
from src.ui import football_player_perks as wording
from tests.perk_helpers import roster

PERKS = pytest.mark.parametrize("perk", PLAYER_PERKS.values(), ids=lambda perk: perk.kind.value)


def test_names_with_one_and_two_perks() -> None:
    players = roster("Owls", (FootballPosition.RB, K.BULLDOZER), (FootballPosition.WR, K.CLUTCH, K.HOME_RUN)).players
    assert players[FootballPosition.RB].name == "Bulldozer RB"
    assert players[FootballPosition.WR].name == "Dual-Threat WR"
    assert wording.perk_names(players[FootballPosition.WR]) == "Clutch + Home Run"


@PERKS
def test_every_activation_has_a_result_and_a_log_line(perk) -> None:
    activation = FootballPerkActivation(perk.kind, FootballTeamSide.TEAM_A, FootballPosition.QB, 1.0)
    assert wording.activation_result(activation)
    assert wording.activation_log_text(activation).startswith(f"{perk.name} (")
