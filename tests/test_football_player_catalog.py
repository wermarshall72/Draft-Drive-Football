"""The 20 player perks, and the draft's and Transfers' players."""

import random
from collections import Counter

import pytest

from src.engine import football_player_catalog as catalog
from src.engine.football_enums import FootballPlayerPerkKind, FootballPosition, FootballTransferTier
from src.engine.football_player_catalog import (
    DEFENSE_PERKS,
    DEFENSIVE_POSITIONS,
    DRAFT_BASE_STATS,
    OFFENSE_PERKS,
    PLAYER_PERKS,
    STAT_SPREAD,
    draft_offer,
    perks_for_position,
    player_contribution_modifier,
)
from src.engine.football_roster import FootballPlayer

STATS = dict(power=50.0, volatility=0.1, stamina=0.5)


def test_ten_perks_a_side_shared_by_every_position() -> None:
    assert len(OFFENSE_PERKS) == len(DEFENSE_PERKS) == 10
    assert set(PLAYER_PERKS) == set(FootballPlayerPerkKind)
    assert len({perk.name for perk in PLAYER_PERKS.values()}) == 20
    for position in FootballPosition:
        assert perks_for_position(position) == (
            DEFENSE_PERKS if position in DEFENSIVE_POSITIONS else OFFENSE_PERKS)


@pytest.mark.parametrize("position", list(FootballPosition))
def test_offers_have_three_different_perks_at_even_odds_and_one_base(position) -> None:
    rng, trials = random.Random(12), 2000
    perks, spreads = Counter(), [set(), set(), set()]
    for _ in range(trials):
        offer = draft_offer(position, rng)
        kinds = [kind for player in offer for kind in player.perks]
        assert len(set(kinds)) == 3 and all(player.position is position for player in offer)
        perks.update(kinds)
        for player in offer:
            assert player.transfer is None and player.name == catalog.player_name(position, player.perks)
            stats = (player.power, round(player.volatility * 100), round(player.stamina * 100))
            for seen, value, base in zip(spreads, stats, DRAFT_BASE_STATS):
                seen.add(value - base)
    assert set(perks) == {perk.kind for perk in perks_for_position(position)}
    assert all(count / trials == pytest.approx(0.3, abs=0.045) for count in perks.values())
    # Every position and perk rolls around the same base, over the whole spread.
    assert spreads == [set(range(-spread, spread + 1)) for spread in STAT_SPREAD]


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


def test_contribution_modifier_is_the_coach_alone_with_an_upper_only_cap() -> None:
    assert player_contribution_modifier(0.0) == 1.0
    assert player_contribution_modifier(0.20) == pytest.approx(1.20)
    assert player_contribution_modifier(0.50) == pytest.approx(1.30)
    assert player_contribution_modifier(-0.10) == pytest.approx(0.90)
