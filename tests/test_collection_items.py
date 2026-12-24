"""The Collection's lists, plain sentences, and ownership marks (plan step 22N)."""

import random
import re
from dataclasses import replace

import pytest

from src.engine.football_card_upgrades import FootballCardUpgrade
from src.engine.football_coaches import DEFENSIVE_COACHES, OFFENSIVE_COACHES
from src.engine.football_decks import (
    FOOTBALL_NAMES,
    OFFENSIVE_PLAY_CATALOG,
    FootballCardCopy,
)
from src.engine.football_enums import FootballCardEffect, FootballCardFamily, FootballPosition
from src.engine.football_player_catalog import PLAYER_PERKS
from src.engine.football_rules import FAMILY_PROFILES
from src.engine.football_shop_catalog import (
    BYE_WEEK_CARD,
    COACH_UPGRADE_CATALOG,
    PLAYER_UPGRADE_CATALOG,
    TEAM_CATALOG,
    TRANSFER_CATALOG,
    _play_scheme_catalog,
)
from src.engine.football_shop_models import (
    RARITY_UNLOCK_WEEKS,
    FootballByeWeek,
    FootballShopRarity,
    FootballUpgradeDuration,
    FootballUpgradeStat,
)
from src.ui import collection_items as items_module
from src.ui.collection_items import (
    BONUS,
    COACHES,
    DEFENSE_PERK_GROUP,
    HEAD_GROUP,
    OFFENSE_PERK_GROUP,
    PLAYERS,
    PLAYS,
    SPECIAL_GROUP,
    UPGRADES,
    Owned,
    all_items,
    owned_marks,
    tab_items,
)
from src.ui.collection_text import SENTENCES

from football_run_driver import new_controller, step

ITEMS = {item.key: item for item in all_items()}
WORDS = {"one": 1, "a": 1, "an": 1, "two": 2, "both": 2, "second": 2, "third": 3, "first": 1,
         "three": 3, "four": 4, "fourth": 4, "five": 5, "turnover on downs": 4}


def _numbers(text: str) -> set[str]:
    found = set(re.findall(r"\d+(?:\.\d+)?", text.replace("2:00", " ").replace("3:00", " ")))
    return found | {str(value) for word, value in WORDS.items() if re.search(rf"\b{word}\b", text.lower())}


def test_every_obtainable_thing_is_in_exactly_one_place() -> None:
    obtainable = [card.card_id for card in (*_play_scheme_catalog(), *TEAM_CATALOG, BYE_WEEK_CARD)]
    obtainable += [kind.value for kind in PLAYER_PERKS]
    obtainable += [f"head:{coach.coach_id}" for coach in (*OFFENSIVE_COACHES, *DEFENSIVE_COACHES)]
    covered = [name for item in all_items() for name in item.covers]
    obtainable = [card_id for card_id in obtainable if card_id != "small_playbook"]  # paused
    # Any Transfer can have any perk: each perk's page tells what the Transfers cost.
    obtainable = [card_id for card_id in obtainable if not card_id.startswith("transfer_")]
    assert len(covered) == len(set(covered))
    assert set(covered) == set(obtainable)
    assert len(ITEMS) == len(all_items())


def test_the_tabs_hold_what_the_plan_says() -> None:
    assert {tab: len(tab_items(tab)) for tab in (PLAYS, BONUS, PLAYERS, COACHES, UPGRADES)} == {
        PLAYS: 4 + 4 + 11, BONUS: 17, PLAYERS: 20, COACHES: 10 + 20, UPGRADES: 7}
    assert sum(item.group == SPECIAL_GROUP for item in tab_items(PLAYS)) == len(FootballCardEffect)
    assert sum(item.group == HEAD_GROUP for item in tab_items(COACHES)) == 10
    sides = [item.group for item in tab_items(PLAYERS)]
    assert sides == [OFFENSE_PERK_GROUP] * 10 + [DEFENSE_PERK_GROUP] * 10


def test_every_item_has_a_plain_sentence_and_none_is_left_over() -> None:
    perks = {f"perk:{kind.value}" for kind in PLAYER_PERKS}  # said in football_player_perks.py
    assert set(SENTENCES) == {*ITEMS, "small_playbook"} - perks  # Small Playbook is paused
    for item in ITEMS.values():
        assert item.sentence and item.sentence.endswith(".")
        assert len(item.sentence.split()) <= 16, item.key
        # Shown once when it is the game's own text.
        assert item.shown_rules is None or item.shown_rules != item.sentence
        assert not re.search(r"\bcounter|\bscheme", item.sentence, re.IGNORECASE)


@pytest.mark.usefixtures("coach_perks_on")
def test_every_number_in_a_sentence_is_in_the_games_rules() -> None:
    tab_items.cache_clear()  # it was built with the perks paused
    items = all_items()
    tab_items.cache_clear()
    for item in items:
        sentence = SENTENCES.get(item.key)  # (the perks': test_football_player_perk_text.py)
        if sentence is None:
            continue
        digits = set(re.findall(r"\d+(?:\.\d+)?", re.sub(r"\b[23]:00", "", sentence)))
        known = _numbers(item.rules)
        assert digits <= known, (item.key, digits - known)
        for clock in re.findall(r"\b\d:\d\d", sentence):
            assert clock in item.rules, item.key


def test_the_play_sentences_match_the_play_rules() -> None:
    F = FootballCardFamily
    rules = FAMILY_PROFILES

    def average(triple) -> float:
        return sum(triple) / len(triple)

    # "The safe run: small, steady gains that rarely lose yards." / "bigger gains, but it
    # loses yards more often."
    inside, outside = rules[F.INSIDE_RUN], rules[F.OUTSIDE_RUN]
    assert inside.spread < outside.spread and average(inside.gain) < average(outside.gain)
    assert average(inside.loss) < average(outside.loss)
    # "caught often, for medium gains" / "your biggest gains and the most incompletions"
    short, deep = rules[F.SHORT_PASS], rules[F.DEEP_PASS]
    assert average(short.incomplete) < average(deep.incomplete) == max(
        average(profile.incomplete) for profile in rules.values())
    assert average(deep.gain) == max(average(profile.gain) for profile in rules.values())
    assert average(inside.gain) < average(short.gain) < average(deep.gain)


def test_prices_rarities_and_weeks_come_from_the_catalog() -> None:
    for card in (*_play_scheme_catalog(), *COACH_UPGRADE_CATALOG, BYE_WEEK_CARD):
        if card.card_id == "small_playbook":
            continue  # paused
        item = next(item for item in ITEMS.values() if card.card_id in item.covers)
        assert (item.rarity, item.cost) == (card.rarity, card.cost)
        assert item.week == (1 if card.is_removal else RARITY_UNLOCK_WEEKS[card.rarity])
    for card in TRANSFER_CATALOG:
        for item in tab_items(PLAYERS):  # any Transfer can have any perk
            line = next(line for line in item.stats if line.rarity is card.rarity)
            assert (line.cost, line.week) == (card.cost, RARITY_UNLOCK_WEEKS[card.rarity])
    for card in PLAYER_UPGRADE_CATALOG:
        item = next(item for item in ITEMS.values() if card.card_id in item.covers)
        row = next(row for row in item.rarity_rows if row.rarity is card.rarity)
        amount = card.upgrade.amount * (1 if card.upgrade.stat is FootballUpgradeStat.POWER else 100)
        assert re.sub(r"\D", "", row.amount) == str(round(abs(amount))), card.card_id
        assert item.cost == card.cost
    head = ITEMS["head:air_raid"]
    assert (head.rarity, head.cost, head.week) == (None, None, None)


def test_a_play_and_its_defense_call_name_each_other() -> None:
    partner = {"Inside Run": "Outside Run", "Outside Run": "Inside Run",
               "Short Pass": "Deep Pass", "Deep Pass": "Short Pass"}
    for family in FootballCardFamily:
        other = partner[family.label]
        play, call = ITEMS[f"play:{family.value}"], ITEMS[f"scheme:{family.value}"]
        assert f"Stopped by Stop {family.label}, slowed by Stop {other}." in play.facts
        assert f"Stops {family.label}, slows {other}." in call.facts
        # Football names appear here and in the hover box only.
        assert [lead.football_name for lead in play.leads] == list(FOOTBALL_NAMES[family])
        assert not any(name in " ".join((*play.facts, *call.facts)) for name in FOOTBALL_NAMES[family])
        assert len({lead.lead for lead in play.leads}) == len({lead.lead for lead in call.leads}) == 4


# -- ownership ----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def shop_state():
    """A drafted run standing in its first shop."""
    controller, rng = new_controller(7), random.Random(7)
    while controller.state.shop is None:
        step(controller, rng)
    return controller.state


def _with_shop(state, **changes):
    return replace(state, shop=replace(state.shop, **changes))


def test_no_run_means_no_marks() -> None:
    assert owned_marks(None) == {}


def test_a_new_run_marks_its_playbook_players_and_head_coaches(shop_state) -> None:
    marks = owned_marks(shop_state)
    assert set(marks) <= set(ITEMS)
    pair = shop_state.selected_coach_pair
    for coach in (pair.offense, pair.defense):
        assert marks[f"head:{coach.coach_id}"] == Owned("ON YOUR TEAM NOW")
    plain = [key for key in marks if key.startswith(("play:", "scheme:", "effect:", "bonus:"))]
    shop = shop_state.shop
    assert sum(int(marks[key].mark) for key in plain) == len(shop.offensive_deck) + len(shop.defensive_deck)
    perks = {f"perk:{kind.value}" for player in shop.roster.players.values() for kind in player.perks}
    assert {key for key in marks if ITEMS[key].tab == PLAYERS} == perks


def test_marks_count_copies_versions_and_upgrades(shop_state) -> None:
    special = next(card for card in OFFENSIVE_PLAY_CATALOG.values() if card.effect is FootballCardEffect.GROWS)
    others = [card for card in OFFENSIVE_PLAY_CATALOG.values() if card.effect is FootballCardEffect.GROWS][1]
    deck = (
        FootballCardCopy("human:1", "outside_run_qb"),
        FootballCardCopy("human:2", "outside_run_qb", (FootballCardUpgrade.POWER,)),
        FootballCardCopy("human:3", special.card_id),
        FootballCardCopy("human:4", others.card_id),
        FootballCardCopy("human:5", "challenge"),
    )
    marks = owned_marks(_with_shop(shop_state, offensive_deck=deck, defensive_deck=()))
    assert marks["play:outside_run"] == Owned("IN YOUR PLAYBOOK: 2", "2")
    assert marks["effect:grows"] == Owned("IN YOUR PLAYBOOK: 2", "2")
    assert marks["bonus:challenge"].mark == "1"
    power = next(card.card_id for card in _play_scheme_catalog()
                 if card.card_upgrade is FootballCardUpgrade.POWER)
    assert marks[power] == Owned("UPGRADED CARDS IN YOUR PLAYBOOK: 1", "1")
    assert "play:inside_run" not in marks and "no-tire-upgrade" not in marks


def test_marks_for_coaches_sponsors_upgrades_and_the_bye_week(shop_state) -> None:
    def upgrade(duration, position=FootballPosition.QB):
        return next(card.upgrade for card in PLAYER_UPGRADE_CATALOG
                    if card.upgrade.duration is duration and card.upgrade.position is position
                    and card.upgrade.stat is FootballUpgradeStat.POWER
                    and card.rarity is FootballShopRarity.COMMON)

    lasting, short = upgrade(FootballUpgradeDuration.PERMANENT), upgrade(FootballUpgradeDuration.TEMPORARY)
    marks = owned_marks(_with_shop(
        shop_state, owned_coach_upgrades=(COACH_UPGRADE_CATALOG[0],),
        sponsors=(FootballPosition.WR, FootballPosition.QB), bye_week=FootballByeWeek.USED,
        run_purchased_upgrades=(lasting, lasting, upgrade(FootballUpgradeDuration.PERMANENT, FootballPosition.RB),
                                short),  # the shop's list keeps bought one-game upgrades too
        pending_player_upgrades=()))
    assert marks[COACH_UPGRADE_CATALOG[0].card_id] == Owned("ON YOUR TEAM NOW")
    assert marks["sponsor"] == Owned("YOUR SPONSORS: QB, WR", "2")
    assert marks["bye_week"] == Owned("ALREADY USED THIS RUN")
    assert marks["upgrade:power:permanent"] == Owned("YOU HAVE: QB x2, RB", "3")
    assert "upgrade:power:temporary" not in marks  # its game has been played
    pending = owned_marks(_with_shop(shop_state, pending_player_upgrades=(short,), bye_week=FootballByeWeek.PENDING))
    assert pending["upgrade:power:temporary"] == Owned("YOU HAVE: QB", "1")
    assert pending["bye_week"].line == "YOURS: THIS WEEK WILL BE SKIPPED"


def test_marks_never_depend_on_the_rival(shop_state) -> None:
    class Forbidden:
        def __getattr__(self, name):
            raise AssertionError(f"the Collection read the rival's {name}")

    hidden = replace(shop_state)
    for name in ("match", "opponent_team", "opponent_name", "regular_season_teams", "playoffs"):
        object.__setattr__(hidden, name, Forbidden())
    assert owned_marks(hidden) == owned_marks(shop_state)
    assert not hasattr(items_module, "FootballMatchState")
