"""Plan step 24A: player perks (until step 25), head coach perks (until step 26), and
Small Playbook are switched off in one place, ``football_pauses``. Nothing paused fires
for either team, is offered, or is named on any screen."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pytest

from src.engine import football_pauses
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_coaches import COACH_PAIR_OFFERS
from src.engine.football_decks import starting_defensive_deck, starting_offensive_deck
from src.engine.football_enums import FootballCoachUpgradeKind, FootballPosition
from src.engine.football_player_catalog import PLAYER_TYPES, PLAYER_TYPES_BY_ID
from src.engine.football_shop import FootballShop
from src.engine.football_shop_models import FootballShopSection
from src.ui.football_ui_kit import text_audit
from tests.football_run_driver import receive_opening_kickoff
from tests.perk_helpers import A, B, K, roster
from tests.test_football_desktop import _activate, _new_desktop, _start_run, _surface
from tests.test_shop_odds import item_chances

# One specialist per position, all with perks that fired often in their own tests.
STAFF = (K.WAKES_UP_LATE, K.MOMENTUM, K.MOTION_JUMP, K.PULL_LEAD,
         K.FRESH_LEGS, K.CAPTAINS_ADJUSTMENT, K.INSPIRE, K.LAST_LINE)
# "Option Ledger" is also its player type's own name, which stays.
PERK_NAMES = ({item.own_perk.name.upper() for item in PLAYER_TYPES if item.own_perk is not None}
              - {item.name.upper() for item in PLAYER_TYPES})


def _game(seed: int):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from measure_football_balance import _new_match, _play_out

    state = _new_match(
        roster("Home", *STAFF), roster("Away", *STAFF), seed,
        a_decks=(starting_offensive_deck("a"), starting_defensive_deck("a")),
        b_decks=(starting_offensive_deck("b"), starting_defensive_deck("b")))
    return _play_out(state, (FootballAI(A, FootballAIDifficulty.STANDARD, seed),
                             FootballAI(B, FootballAIDifficulty.STANDARD, seed + 100)))


def _fired(state) -> set:
    return {activation.team for event in state.match_events for activation in event.perk_activations}


def test_everything_the_step_pauses_is_off() -> None:
    assert football_pauses.PLAYER_PERKS_ON is False and football_pauses.HEAD_COACH_PERKS_ON is False
    assert football_pauses.PAUSED_SHOP_COACHES == {FootballCoachUpgradeKind.SMALL_PLAYBOOK_YARDS}
    assert all(item.perk is None for item in PLAYER_TYPES)
    assert all(coach.perk is None for pair in COACH_PAIR_OFFERS for coach in (pair.offense, pair.defense))


def test_no_player_perk_fires_for_either_team_in_a_whole_game() -> None:
    assert _fired(_game(3)) == set()


@pytest.mark.usefixtures("player_perks_on")
def test_the_same_game_fires_perks_for_both_teams_once_the_switch_is_on() -> None:
    assert _fired(_game(3)) == {A, B}


def test_small_playbook_is_never_offered() -> None:
    for week in (3, 7, 13):
        shop = FootballShop(roster("Shop"), seed=1, game_number=week)
        chances = item_chances(shop, FootballShopSection.TEAM)
        assert "keep_the_chains" in chances and "small_playbook" not in chances


def _assert_no_perks(texts: list[str], where: str) -> None:
    joined = " ".join(texts).upper()
    assert texts, where
    assert "PERK" not in joined, (where, [text for text in texts if "PERK" in text.upper()])
    for name in PERK_NAMES:
        assert name not in {text.upper() for text in texts}, (where, name)


@pytest.mark.slow
def test_no_screen_names_a_perk(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)

    def look(where: str) -> None:
        with text_audit() as records:
            desktop.router.draw(_surface())
        _assert_no_perks([text for text, _rect, _clip in records], where)

    look("menu")
    _start_run(desktop)
    look("coaches")
    _activate(desktop, "CHOOSE STAFF 01")
    screen = desktop.run_screen
    specialists = 0
    for pick in range(len(FootballPosition)):
        offer = screen.state.team_builder.current_offer
        types = [PLAYER_TYPES_BY_ID[candidate.player.player_type_id] for candidate in offer]
        specialists += sum(item.specialist for item in types)
        look(f"draft {pick}")
        index = next(i for i, item in enumerate(types) if item.specialist)
        desktop.football_controller.choose_player(types[0].position, index)
        screen.state = desktop.football_controller.state
        look(f"draft {pick} chosen")
    assert specialists >= 8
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


def test_the_collection_and_how_to_play_promise_no_perk() -> None:
    from src.ui.collection_items import all_items
    from src.ui.how_to_play import SECTIONS

    all_items_text = {item.key: (item.name, item.sentence, item.kind, *item.facts) for item in all_items()}
    for key, texts in all_items_text.items():
        assert "perk" not in " ".join(texts).lower(), key
    assert all(item.perk is None for item in all_items())
    assert "perk" not in " ".join(text for _title, body in SECTIONS for text in body).lower()
