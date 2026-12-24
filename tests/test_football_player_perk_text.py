"""Typed player-perk catalog and its single-source wording."""

from __future__ import annotations

import pytest

from src.engine.football_enums import FootballPlayerPerkKind, FootballTeamSide
from src.engine.football_player_catalog import (
    PLAYER_TYPES,
    PLAYER_TYPES_BY_ID,
    PLAYER_TYPES_BY_PERK,
    FootballPerkLimit,
    player_perk,
)
from src.ui.football_player_perks import (
    CARD_LINE_LIMIT,
    activation_callout,
    activation_preview_note,
    limit_label,
    perk_card_line,
    perk_rules,
)
from src.engine.football import FootballPerkActivation

# Player perks are paused in the game until step 25; their code is kept working here.
pytestmark = pytest.mark.usefixtures("player_perks_on")

SPECIALISTS = [item for item in PLAYER_TYPES if item.own_perk is not None]


@pytest.mark.parametrize("player_type", SPECIALISTS, ids=lambda item: item.type_id)
def test_every_card_line_fits_and_rules_are_sentences(player_type) -> None:
    perk = player_type.perk
    line = perk_card_line(perk)
    assert 0 < len(line) <= CARD_LINE_LIMIT
    rules = perk_rules(perk)
    assert rules.endswith(".") and len(rules) > len(line)
    assert "planned" not in (line + rules).lower() and "inactive" not in (line + rules).lower()


def test_catalog_has_one_typed_perk_per_specialist() -> None:
    assert len(SPECIALISTS) == 48
    assert set(PLAYER_TYPES_BY_PERK) == set(FootballPlayerPerkKind)
    assert all(item.specialist for item in SPECIALISTS)
    assert all(item.perk is None for item in PLAYER_TYPES if not item.specialist)


def test_renames_keep_type_ids() -> None:
    assert PLAYER_TYPES_BY_ID["wr_qb_vertical_threat"].name == "Field Stretcher"
    assert PLAYER_TYPES_BY_ID["wr_rb_screen_outlet"].name == "Chain Mover"


def test_card_lines_come_from_perk_values() -> None:
    assert perk_card_line(player_perk(FootballPlayerPerkKind.PULL_LEAD)) == (
        "3rd/4th & 3 or less, O-line play: O-line +10 power"
    )
    assert perk_card_line(player_perk(FootballPlayerPerkKind.RANGE_DENIAL)) == (
        "Rival field goals kick as if 7 yards longer"
    )
    assert "−8 power" in perk_card_line(player_perk(FootballPlayerPerkKind.SCREEN_WALL))


def test_limit_tags_and_no_partner_wording() -> None:
    import src.ui.football_player_perks as wording

    assert not hasattr(wording, "partner_tag")
    pylon = player_perk(FootballPlayerPerkKind.PYLON_REACH)
    assert limit_label(pylon) == "1/GAME"
    motion = player_perk(FootballPlayerPerkKind.MOTION_JUMP)
    assert limit_label(motion) == "1/DRIVE"
    for item in SPECIALISTS:
        text = perk_card_line(item.perk) + " " + perk_rules(item.perk)
        assert "partner" not in text.lower() and "WITH " not in text
    assert player_perk(FootballPlayerPerkKind.CONTAIN).limit is FootballPerkLimit.EVERY
    assert limit_label(player_perk(FootballPlayerPerkKind.CONTAIN)) is None


# Plan step 22C: the seven power perks, their types' new names, and their tags.
NEW_PERKS = {
    FootballPlayerPerkKind.CLOSER: ("qb_oline_silent_count", "Clutch Passer", "Closer", "LAST 2:00"),
    FootballPlayerPerkKind.WAKES_UP_LATE: (
        "qb_wr_vertical_architect", "Slow Starter", "Wakes Up Late", "2ND HALF",
    ),
    FootballPlayerPerkKind.MOMENTUM: ("rb_qb_option_keeper", "Momentum Back", "Momentum", "UP TO +5"),
    FootballPlayerPerkKind.DECOY: ("wr_qb_route_technician", "Decoy Receiver", "Decoy", "WR PLAYS"),
    FootballPlayerPerkKind.FRESH_LEGS: ("dline_lb_a_gap_plug", "Sprint Rusher", "Fresh Legs", "3+ BARS"),
    FootballPlayerPerkKind.INSPIRE: ("cb_s_trail_corner", "Captain Corner", "Inspire", "3+ BARS"),
    FootballPlayerPerkKind.SIDELINE_HELP: (
        "cb_dline_force_corner", "Coaching Corner", "Sideline Help", "SIDELINE",
    ),
}


def test_new_perks_keep_type_ids_with_new_names_and_tags() -> None:
    from src.ui.football_player_perks import activation_log_text, activation_result

    for kind, (type_id, name, perk_name, tag) in NEW_PERKS.items():
        player_type = PLAYER_TYPES_BY_ID[type_id]
        assert player_type.name == name and player_type.perk.kind is kind
        assert player_type.perk.name == perk_name
        assert limit_label(player_type.perk) == tag
        line = perk_card_line(player_type.perk)
        assert len(line) <= 60
        for text in (line, perk_rules(player_type.perk)):
            assert "partner" not in text.lower() and "stamina" not in text.lower()
        activation = FootballPerkActivation(kind, FootballTeamSide.TEAM_A, 3.0)
        assert activation_result(activation).endswith("POWER")
        assert activation_log_text(activation).startswith(f"{perk_name} (")
    assert "Last 2:00 of each half" in perk_card_line(player_perk(FootballPlayerPerkKind.CLOSER))
    late = FootballPerkActivation(FootballPlayerPerkKind.WAKES_UP_LATE, FootballTeamSide.TEAM_A, -3.0)
    assert activation_callout(late) == "WAKES UP LATE · Slow Starter · QB −3 POWER"
    assert activation_preview_note(late) == "−3 QB Wakes Up Late"
    grown = FootballPerkActivation(FootballPlayerPerkKind.MOMENTUM, FootballTeamSide.TEAM_A, 3.0)
    assert activation_callout(grown) == "MOMENTUM · Momentum Back · RB +3 POWER"


def test_callout_and_preview_note_text() -> None:
    activation = FootballPerkActivation(FootballPlayerPerkKind.PYLON_REACH, FootballTeamSide.TEAM_A)
    assert activation_callout(activation) == "PYLON REACH · Boundary Route · TD"
    pull = FootballPerkActivation(FootballPlayerPerkKind.PULL_LEAD, FootballTeamSide.TEAM_A, 10)
    assert activation_preview_note(pull) == "+10 OL Pull Lead"
    checkdown = FootballPerkActivation(FootballPlayerPerkKind.CHECKDOWN, FootballTeamSide.TEAM_A, 2)
    assert activation_preview_note(checkdown) == "+2 yd Checkdown"
    for kind in FootballPlayerPerkKind:
        text = activation_callout(FootballPerkActivation(kind, FootballTeamSide.TEAM_B, 1.0))
        assert text.count(" · ") == 2
