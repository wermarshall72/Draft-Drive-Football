"""Plan step 24A: head coach perks (until step 26) and Small Playbook are switched off in one
place, ``football_pauses``. Nothing paused is offered or named on any screen."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pytest

from src.engine import football_pauses
from src.engine.football_coaches import COACH_PAIR_OFFERS
from src.engine.football_enums import FootballCoachUpgradeKind, FootballPosition
from src.engine.football_shop import FootballShop
from src.engine.football_shop_models import FootballShopSection
from src.ui.football_ui_kit import text_audit
from tests.football_run_driver import receive_opening_kickoff
from tests.perk_helpers import roster
from tests.test_football_desktop import _activate, _new_desktop, _start_run, _surface
from tests.test_shop_odds import item_chances

# Each paused perk's own words, which no screen may say.
PERK_NAMES = {coach.own_perk.effect.upper() for pair in COACH_PAIR_OFFERS
              for coach in (pair.offense, pair.defense) if coach.own_perk is not None}


def test_everything_the_step_pauses_is_off() -> None:
    assert not hasattr(football_pauses, "PLAYER_PERKS_ON")  # player perks are back (step 25)
    assert football_pauses.HEAD_COACH_PERKS_ON is False
    assert football_pauses.PAUSED_SHOP_COACHES == {FootballCoachUpgradeKind.SMALL_PLAYBOOK_YARDS}
    assert all(coach.perk is None for pair in COACH_PAIR_OFFERS for coach in (pair.offense, pair.defense))


def test_small_playbook_is_never_offered() -> None:
    for week in (3, 7, 13):
        shop = FootballShop(roster("Shop"), seed=1, game_number=week)
        chances = item_chances(shop, FootballShopSection.TEAM)
        assert "keep_the_chains" in chances and "small_playbook" not in chances


def _assert_no_paused_perk(texts: list[str], where: str) -> None:
    assert texts, where
    for name in PERK_NAMES:
        assert name not in " ".join(texts).upper(), (where, name)


@pytest.mark.slow
def test_no_screen_names_a_head_coachs_perk(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)

    def look(where: str) -> None:
        with text_audit() as records:
            desktop.router.draw(_surface())
        _assert_no_paused_perk([text for text, _rect, _clip in records], where)

    look("menu")
    _start_run(desktop)
    look("coaches")
    _activate(desktop, "CHOOSE STAFF 01")
    screen = desktop.run_screen
    for pick in range(len(FootballPosition)):
        look(f"draft {pick}")
        builder = screen.state.team_builder
        desktop.football_controller.choose_player(builder.required_position, 0)
        screen.state = desktop.football_controller.state
    look("shop")
    popup = screen._shop_view().player_popup
    for position in FootballPosition:
        popup.open(position)
        look(f"popup {position.value}")
        popup.close()
    _activate(desktop, "DEPTH CHART")
    look("depth chart")
    review = screen.shop_review
    review.clock = lambda: 10**7
    review.flips.update({("player", code): (True, 0) for code in ("QB", "RB", "WR", "OL", "DL", "LB", "CB", "S")})
    review.flips.update({("coach", side): (True, 0) for side in ("OFFENSE", "DEFENSE")})
    look("depth chart backs")
    review.mode = None
    desktop.football_controller.finish_shop()
    screen.state = desktop.football_controller.state
    receive_opening_kickoff(desktop.football_controller)
    screen.state = desktop.football_controller.state
    look("match")


def test_the_collection_promises_no_head_coach_perk() -> None:
    from src.ui.collection_items import HEAD_GROUP, all_items

    heads = [item for item in all_items() if item.group == HEAD_GROUP]
    assert len(heads) == 10
    for item in heads:
        assert "perk" not in " ".join((item.name, item.sentence, item.kind, *item.facts)).lower(), item.key
