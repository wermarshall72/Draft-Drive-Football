"""Plan step 29, part 2, on screen: the sentences word for word, what a coach or a version is
worth right now, and the Big Play the human's own cards show."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from src.engine.football_enums import (
    DefensiveSchemeAction as S,
    FootballCardEffect as E,
    FootballPosition as Pos,
    OffensivePlayAction as P,
)
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG
from src.ui.collection_items import COACHES as COACH_TAB, PLAYS, tab_items
from src.ui.football_card_boxes import card_boxes, shop_facts
from src.ui.football_card_tags import EFFECT_RULES, EFFECT_TEXT
from src.ui.football_coach_upgrade_details import (
    COACH_SENTENCES,
    call_big_plays,
    coach_card_line,
    match_call_lines,
    match_play_lines,
)
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from tests.perk_helpers import A, B, simulator, snap, with_hand
from tests.test_football_coaches import _drive
from tests.test_football_desktop import _assert_text_fits
from tests.test_football_shop_screens import _cards, _shop_desktop, _texts
from tests.test_shop_builds import COACHES, _attack, _defend, _own
from tests.test_team_shop_screen import _set

SENTENCES = {
    "ground_game": "Each run in a row gains more yards.",
    "air_show": "A completed pass makes your next pass gain more.",
    "open_field": "Your runs break big plays more often.",
    "bombs_away": "Your passes break big plays more often.",
    "run_it_back": "Repeating a play costs its lead no energy.",
    "star_treatment": "Own five cards led by one player: they get stronger.",
    "card_counter": "Extra offense cards in hand make plays gain more.",
    "run_stuffers": "Rival runs lose yards more often.",
    "pass_blanket": "Rival passes fall incomplete more often.",
    "run_blitz": "Your defense wrecks rival runs more often.",
    "pass_rush": "Your defense wrecks rival passes more often.",
    "film_loop": "Repeating one defense call gets stronger every drive.",
    "disguise": "Every different defense call this game makes you stronger.",
    "takeaway_spark": "After a takeaway, your next drive gains more.",
    "empty_hands": "Rivals gain less when they hold few cards.",
    "heavy_legs": "Plays led by tired rivals gain less.",
    "bend_dont_break": "Each rival first down makes later plays gain less.",
}
VERSIONS = {
    E.COPIES: "Gains more for each copy of this play you own.",
    E.NEW_PLAY: "Gains more if you haven't run it this drive.",
    E.SAME_LEAD: "Gains more if this player led the last play.",
    E.DRAWS: "A first down draws you a card.",
    E.BALL_HUNTER: "Takeaways are more likely.",
    E.SAME_CALL: "Stronger if you stopped this play last drive.",
    E.NEW_CALL: "Stronger if you stopped a different play last drive.",
    E.GOAL_LINE: "Stronger near your end zone.",
}


def test_the_sentences_are_word_for_word_everywhere() -> None:
    assert COACH_SENTENCES == SENTENCES
    assert {effect: EFFECT_TEXT[effect] for effect in VERSIONS} == VERSIONS
    for card_id, sentence in SENTENCES.items():
        assert coach_card_line(COACHES[card_id]) == sentence
    told = " ".join([*SENTENCES.values(), *VERSIONS.values(), *EFFECT_RULES.values(),
                     *(card.description for card in COACH_UPGRADE_CATALOG)]).lower()
    assert "counter" not in told and "play clock" not in told


def test_the_collection_holds_them_all() -> None:
    items = {item.key: item for tab in (PLAYS, COACH_TAB) for item in tab_items(tab)}
    for effect, sentence in VERSIONS.items():
        assert items[f"effect:{effect.value}"].sentence == sentence
    for card_id, sentence in SENTENCES.items():
        assert next(item for key, item in items.items() if key.endswith(card_id)).sentence == sentence


def _said(lines) -> str:
    return " | ".join(text for text, _tone in lines)


def test_my_plays_say_what_each_coach_adds_now() -> None:
    sim = _attack(A, "ground_game", "air_show", "run_it_back", "card_counter", "open_field")
    said = _said(match_play_lines(sim.state, P.INSIDE_RUN_RB))
    assert "Ground Game: off for this play" in said and "Open Field" not in said
    snap(sim, "inside_run_rb", yards=2.0)
    with_hand(sim, A, ("inside_run_rb",) * 5)
    said = _said(match_play_lines(sim.state, P.INSIDE_RUN_RB))
    assert "Ground Game: +½ yard now" in said and "Card Counter: +1 yard now" in said
    assert "Run It Back: costs no energy now" in said and "Air Show: off for this play" in said


def test_my_calls_say_what_each_coach_takes_now() -> None:
    sim = _defend(A, "film_loop", "disguise", "empty_hands", scheme=None)
    _drive(sim, A, "stop_deep_pass_s", "stop_deep_pass_dl")
    with_hand(sim, B, ("inside_run_rb",))
    said = _said(match_call_lines(sim.state, S.STOP_DEEP_PASS_CB))
    assert "Film Loop: rival plays -" in said and "Disguise: rival plays -" in said and "Empty Hands: rival plays -" in said
    assert "Film Loop: off right now" in _said(match_call_lines(sim.state, S.STOP_INSIDE_RUN_CB))


def test_a_rivals_coaches_are_never_in_my_boxes() -> None:
    sim = _own(_attack(A), B, "film_loop", "disguise", "bend_dont_break")
    assert match_play_lines(sim.state, P.INSIDE_RUN_RB) == ()


def test_a_calls_big_play_has_run_blitz_and_pass_rush_in() -> None:
    lead = _defend(A).state.team_a.players[Pos.D_LINE]
    upgrades = tuple(COACHES[card_id].coach_upgrade_effect for card_id in ("run_blitz",))
    on_runs, on_passes = call_big_plays(lead, upgrades)
    size = COACHES["run_blitz"].coach_upgrade_effect.magnitude
    assert (on_runs, on_passes) == (pytest.approx(lead.big_play + size), pytest.approx(lead.big_play))
    assert call_big_plays(replace(lead, big_play=0.39), upgrades)[0] == 0.40
    box = card_boxes(DEFENSIVE_SCHEME_CATALOG["stop_deep_pass_dl"], lead=lead, big_plays=(on_runs, on_passes))[0]
    assert "on runs" in box.text and "on passes" in box.text


@pytest.mark.slow
def test_the_shop_reads_every_new_coach_and_version(tmp_path: Path) -> None:
    from src.engine.football_shop_catalog import _play_scheme_catalog
    from src.engine.football_shop_models import FootballShopSection
    from tests.test_team_shop_screen import _hover

    desktop = _shop_desktop(tmp_path)
    plays = {card.card_id: card for card in _play_scheme_catalog()}
    ids = [f"play:deep_pass_wr_{effect.value}" for effect in list(VERSIONS)[:4]]
    ids += [f"scheme:stop_deep_pass_s_{effect.value}" for effect in list(VERSIONS)[4:]]
    for at, sentences in ((0, list(VERSIONS.values())[:4]), (4, list(VERSIONS.values())[4:])):
        _set(desktop, plays=[plays[card_id] for card_id in ids[at:at + 4]])
        for button, sentence in zip(_cards(desktop, FootballShopSection.PLAYBOOK), sentences):
            assert "".join(sentence.split()) in "".join(_hover(desktop, button).split())
    names = list(SENTENCES)
    for at in range(0, len(names), 4):
        _set(desktop, team=[COACHES[card_id] for card_id in names[at:at + 4]])
        records = _texts(desktop)
        _assert_text_fits(records)
        for button, card_id in zip(_cards(desktop, FootballShopSection.TEAM), names[at:at + 4]):
            assert "".join(SENTENCES[card_id].split()) in "".join(_hover(desktop, button).split())


def test_a_copies_card_says_what_it_is_worth_or_how_many_more_it_needs() -> None:
    shop = FootballShop(simulator().state.team_a, seed=3, game_number=8)
    card = OFFENSIVE_PLAY_CATALOG["inside_run_rb_copies"]
    state = shop.state
    copies = [copy for copy in state.offensive_deck if copy.card_id.startswith("inside_run")]
    for count, said in ((2, "With it you own 3 Inside Runs: 1 more for +1 yard."),
                        (3, "With it you own 4 Inside Runs: +1 yard.")):
        deck = tuple(copies[:1]) * count
        assert shop_facts(card, replace(state, offensive_deck=deck), offered=True)["extra"] == (said,)
