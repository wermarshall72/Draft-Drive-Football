"""``football_pauses`` holds what is switched off for now: only Small Playbook, until its new
rule is designed. Nothing paused is offered."""

from src.engine import football_pauses
from src.engine.football_enums import FootballCoachUpgradeKind
from src.engine.football_shop import FootballShop
from src.engine.football_shop_models import FootballShopSection
from tests.perk_helpers import roster
from tests.test_shop_odds import item_chances


def test_only_small_playbook_is_paused() -> None:
    assert not hasattr(football_pauses, "PLAYER_PERKS_ON")  # player perks are back (step 25)
    assert not hasattr(football_pauses, "HEAD_COACH_PERKS_ON")  # and head coaches (step 26)
    assert football_pauses.PAUSED_SHOP_COACHES == {FootballCoachUpgradeKind.SMALL_PLAYBOOK_YARDS}


def test_small_playbook_is_never_offered() -> None:
    for week in (3, 7, 13):
        shop = FootballShop(roster("Shop"), seed=1, game_number=week)
        chances = item_chances(shop, FootballShopSection.TEAM)
        assert "keep_the_chains" in chances and "small_playbook" not in chances
