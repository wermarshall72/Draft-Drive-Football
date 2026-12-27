"""The strategy coaches and card versions on screen: their one line in the shop, and which tags
are gold on the human's own cards in a match."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_effect_lines import CARD_LINES, coach_line
from src.engine.football_enums import FootballCardEffect as E
from src.engine.football_shop import FootballShop
from src.ui.football_card_boxes import LIT, shop_facts
from src.ui.football_live_lines import staff_lines
from tests.effect_words import tells
from tests.perk_helpers import A, B, simulator, snap, with_hand
from tests.test_football_coaches import _drive
from tests.test_football_desktop import _assert_text_fits
from tests.test_football_shop_screens import _cards, _shop_desktop, _texts
from tests.test_shop_builds import COACHES, _attack, _defend, _own
from tests.test_team_shop_screen import _set

NEW = ("ground_game", "air_show", "open_field", "bombs_away", "run_it_back", "star_treatment", "card_counter",
       "run_stuffers", "pass_blanket", "run_blitz", "pass_rush", "film_loop", "disguise", "takeaway_spark",
       "empty_hands", "heavy_legs", "bend_dont_break")
VERSIONS = (E.COPIES, E.NEW_PLAY, E.SAME_LEAD, E.DRAWS, E.BALL_HUNTER, E.SAME_CALL, E.NEW_CALL, E.GOAL_LINE)


def _staff(sim, card) -> dict[str, bool]:
    """Each assistant coach in the card's box, and whether its tag is gold."""
    lines = staff_lines(sim.state, card)
    return {name: tone == LIT for (name, _gold), (_line, tone) in zip(lines[::2], lines[1::2])}


def test_my_plays_tags_are_gold_for_the_coaches_that_count() -> None:
    sim = _attack(A, "ground_game", "air_show", "run_it_back", "card_counter", "open_field", "film_loop")
    run, throw = OFFENSIVE_PLAY_CATALOG["inside_run_rb"], OFFENSIVE_PLAY_CATALOG["short_pass_wr"]
    with_hand(sim, A, ("inside_run_rb", "inside_run_wr", "short_pass_wr"))
    assert _staff(sim, run) == {"GROUND GAME": False, "AIR SHOW": False, "RUN IT BACK": False,
                                "CARD COUNTER": False, "OPEN FIELD": True}  # a defense coach isn't there
    snap(sim, "inside_run_rb", yards=2.0)
    with_hand(sim, A, ("inside_run_wr", "inside_run_rb", "deep_pass_wr", "short_pass_wr"))
    assert _staff(sim, run) == {"GROUND GAME": True, "AIR SHOW": False, "RUN IT BACK": True,
                                "CARD COUNTER": True, "OPEN FIELD": True}
    snap(sim, "short_pass_wr", yards=2.0)
    assert _staff(sim, throw)["AIR SHOW"] and not _staff(sim, throw)["OPEN FIELD"]


def test_my_calls_tags_are_gold_for_the_coaches_that_count() -> None:
    sim = _defend(A, "film_loop", "disguise", "empty_hands", "run_blitz", scheme=None)
    _drive(sim, A, "stop_deep_pass_s", "stop_deep_pass_dl")
    with_hand(sim, B, ("inside_run_rb",))
    assert _staff(sim, DEFENSIVE_SCHEME_CATALOG["stop_deep_pass_dl"]) == {
        "FILM LOOP": True, "DISGUISE": False, "EMPTY HANDS": True, "RUN BLITZ": False}  # only once they run
    assert _staff(sim, DEFENSIVE_SCHEME_CATALOG["stop_inside_run_cb"]) == {
        "FILM LOOP": False, "DISGUISE": True, "EMPTY HANDS": True, "RUN BLITZ": False}


def test_a_rivals_coaches_are_never_in_my_boxes() -> None:
    sim = _own(_attack(A), B, "film_loop", "disguise", "bend_dont_break")
    assert staff_lines(sim.state, OFFENSIVE_PLAY_CATALOG["inside_run_rb"]) == ()


@pytest.mark.slow
def test_the_shop_reads_every_new_coach_and_version(tmp_path: Path) -> None:
    from src.engine.football_shop_catalog import _play_scheme_catalog
    from src.engine.football_shop_models import FootballShopSection
    from tests.test_team_shop_screen import _hover

    desktop = _shop_desktop(tmp_path)
    plays = {card.card_id: card for card in _play_scheme_catalog()}
    for effects, card in ((VERSIONS[:4], "play:deep_pass_wr"), (VERSIONS[4:], "scheme:stop_deep_pass_s")):
        _set(desktop, plays=[plays[f"{card}_{effect.value}"] for effect in effects])
        for button, effect in zip(_cards(desktop, FootballShopSection.PLAYBOOK), effects):
            assert tells(_hover(desktop, button), CARD_LINES[effect])
    for at in range(0, len(NEW), 4):
        _set(desktop, team=[COACHES[card_id] for card_id in NEW[at:at + 4]])
        records = _texts(desktop)
        _assert_text_fits(records)
        for button, card_id in zip(_cards(desktop, FootballShopSection.TEAM), NEW[at:at + 4]):
            line = coach_line(COACHES[card_id].coach_upgrade_effect)
            assert tells(_hover(desktop, button), line), card_id


def test_a_copies_card_says_what_it_is_worth_or_how_many_more_it_needs() -> None:
    shop = FootballShop(simulator().state.team_a, seed=3, game_number=8)
    card = OFFENSIVE_PLAY_CATALOG["inside_run_rb_copies"]
    state = shop.state
    copies = [copy for copy in state.offensive_deck if copy.card_id.startswith("inside_run")]
    for count, said in ((2, "With it you own 3 Inside Runs: 1 more for +1 yard."),
                        (3, "With it you own 4 Inside Runs: +1 yard.")):
        deck = tuple(copies[:1]) * count
        assert shop_facts(card, replace(state, offensive_deck=deck), offered=True)["extra"] == (said,)
