"""The 20 player perks, and the draft's and Transfers' players."""

import random
from collections import Counter

import pytest

from src.engine import football_player_catalog as catalog
from src.engine.football_enums import FootballPlayerPerkKind, FootballPosition, FootballTransferTier
from src.engine.football_player_catalog import (
    DEFENSE_PERKS,
    DEFENSIVE_POSITIONS,
    OFFENSE_PERKS,
    PLAYER_PERKS,
    draft_offer,
    perks_for_position,
)
from src.engine.football_roster import FootballPlayer

STATS = dict(power=50.0, big_play=0.06, stamina=0.5)


def test_ten_perks_a_side_shared_by_every_position() -> None:
    assert len(OFFENSE_PERKS) == len(DEFENSE_PERKS) == 10
    assert set(PLAYER_PERKS) == set(FootballPlayerPerkKind)
    assert len({perk.name for perk in PLAYER_PERKS.values()}) == 20
    for position in FootballPosition:
        assert perks_for_position(position) == (
            DEFENSE_PERKS if position in DEFENSIVE_POSITIONS else OFFENSE_PERKS)


@pytest.mark.parametrize("position", list(FootballPosition))
def test_offers_have_three_different_perks_at_even_odds(position) -> None:
    rng, trials = random.Random(12), 2000
    perks = Counter()
    for _ in range(trials):
        offer = draft_offer(position, rng)
        kinds = [kind for player in offer for kind in player.perks]
        assert len(set(kinds)) == 3 and all(player.position is position for player in offer)
        perks.update(kinds)
        for player in offer:
            assert player.transfer is None and player.name == catalog.player_name(position, player.perks)
    assert set(perks) == {perk.kind for perk in perks_for_position(position)}
    assert all(count / trials == pytest.approx(0.3, abs=0.045) for count in perks.values())


def test_an_offer_leaves_out_drafted_perks() -> None:
    drafted = [perk.kind for perk in DEFENSE_PERKS[:7]]
    offer = draft_offer(FootballPosition.SAFETIES, random.Random(3), drafted)
    assert {kind for player in offer for kind in player.perks} == {perk.kind for perk in DEFENSE_PERKS[7:]}


@pytest.mark.parametrize("perks", (
    (FootballPlayerPerkKind.BRICK_WALL,), (FootballPlayerPerkKind.CLUTCH,) * 2, ("clutch",),
))
def test_a_player_rejects_another_sides_repeated_and_unknown_perks(perks) -> None:
    with pytest.raises(ValueError):
        FootballPlayer("Nobody", FootballPosition.RB, perks=perks, transfer=FootballTransferTier.VERY_RARE, **STATS)
