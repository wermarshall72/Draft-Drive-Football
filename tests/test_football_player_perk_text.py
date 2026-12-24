"""Player-perk wording: one plain sentence per perk, exact numbers only in the rules."""

from __future__ import annotations

import re

import pytest

from src.engine.football import FootballPerkActivation
from src.engine.football_enums import FootballPlayerPerkKind as K, FootballPosition, FootballTeamSide
from src.engine.football_player_catalog import PLAYER_PERKS
from src.ui import football_player_perks as wording
from tests.perk_helpers import roster

PERKS = pytest.mark.parametrize("perk", PLAYER_PERKS.values(), ids=lambda perk: perk.kind.value)


@PERKS
def test_every_perk_has_one_plain_sentence_of_five_to_ten_words(perk) -> None:
    sentence = wording.perk_sentence(perk)
    assert 5 <= len(sentence.split()) <= 10 and sentence.endswith(".") and sentence.count(".") == 1
    # Numbers and caps are only in the Collection's rules ("4th down" and "20" are places).
    assert not re.search(r"\d", re.sub(r"\b(3rd|4th|own 20)\b|3rd-down", "", sentence))
    assert "counter" not in sentence.lower() and "power" not in sentence.lower()


@PERKS
def test_the_rules_hold_the_perks_own_numbers(perk) -> None:
    rules = wording.perk_rules(perk)
    assert rules != wording.perk_sentence(perk) and rules.endswith(".")
    for key, value in perk.values.items():
        shown = f"{value * 100:g}%" if key == "chance" else "a card" if key == "cards" else f"{value:g}"
        if key == "bars":
            assert "half" in rules or shown in rules
        else:
            assert shown in rules, (perk.name, key, rules)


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
