"""Plan step 24A: scripts/check_four_play_fairness.py, on a few real matches.

The real check needs thousands of games (docs/four-play-fairness.md has the results); this
keeps the tool working and catches a play that has become wildly strong or weak.
"""

from __future__ import annotations

from collections import Counter

import pytest

from scripts import check_four_play_fairness as check
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import OFFENSIVE_LEADS, PASS_FAMILIES, RUN_FAMILIES


def test_the_tested_decks_are_eight_plain_cards_with_even_leads():
    for name, deck in check.DECKS.items():
        plays = [OFFENSIVE_PLAY_CATALOG[card_id] for card_id in deck]
        assert len(plays) == 8 and all(play.effect is None for play in plays), name
        assert Counter(play.lead for play in plays) == dict.fromkeys(OFFENSIVE_LEADS, 2), name
    families = {name: {OFFENSIVE_PLAY_CATALOG[card].family for card in deck}
                for name, deck in check.DECKS.items()}
    assert families["All runs"] == set(RUN_FAMILIES)
    assert families["All passes"] == set(PASS_FAMILIES)


@pytest.mark.slow
def test_no_basic_deck_is_wildly_strong_or_weak():
    """60 games each: 4 standard deviations is 26 points either side of a fair 50%."""
    matchups = [(deck, "even") for deck in ("All runs", "All passes", "All risky plays")]
    results = check.measure(matchups, 60, seed=7)
    assert all(24 <= result.win_rate <= 76 for result in results.values()), results
