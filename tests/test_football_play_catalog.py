from __future__ import annotations

import random
from collections import Counter

import pytest

from src.engine.football_enums import SAFE_FAMILIES, FootballStopResult
from src.engine.football import FootballCardCopy, FootballDeckState, FootballMatchState
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballConversionAction,
    FootballPosition,
    FootballTeamSide,
    OFFENSIVE_PLAY_FAMILIES,
    OffensivePlayAction,
)
from src.engine.football_roster import (
    FootballCoach,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)
from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    STARTING_DEFENSIVE_ACTIONS,
    STARTING_OFFENSIVE_ACTIONS,
)
from src.engine.football_shop import FootballShop
from src.engine.football_shop_models import (
    FootballShopCard,
    FootballShopRarity,
    FootballShopSection,
)
from src.engine.football_estimates import (
    calculate_play_estimate,
    calculate_standardized_play_estimate,
)
from src.engine.football_simulator import FootballMatchSimulator


class CenteredRng(random.Random):
    def random(self) -> float:
        return 0.99

    def uniform(self, low: float, high: float) -> float:
        return (low + high) / 2


class CommonShopRng(random.Random):
    def random(self) -> float:
        super().random()
        return 0.1


def _roster(name: str, *, power: float = 10.0) -> FootballRoster:
    return FootballRoster(
        team_name=name,
        players={
            position: FootballPlayer(
                name=f"{name} {position.value}",
                position=position,
                power=power,
                big_play=0.06,
                stamina=1.0,
            )
            for position in FootballPosition
        },
        coach=FootballCoach(f"{name} Coach"),
        special_teams=FootballSpecialTeams(f"{name} Special Teams"),
    )


def _shop_card(definition, *, kind: str) -> FootballShopCard:
    return FootballShopCard(
        card_id=f"{kind}:{definition.card_id}",
        name=definition.name,
        description=definition.description,
        section=FootballShopSection.PLAYBOOK,
        rarity=FootballShopRarity.COMMON,
        cost=2,
        eligible=lambda _roster: True,
        effect=lambda roster: roster,
        football_card=definition,
    )


def _match_state(**overrides) -> FootballMatchState:
    values = {
        "team_a": _roster("Home"),
        "team_b": _roster("Away"),
        "random_seed": 71,
        "team_a_score": 0,
        "team_b_score": 0,
        "possession": FootballTeamSide.TEAM_A,
        "down": 1,
        "yards_to_go": 10.0,
        "offense_field_position": 30.0,
        "game_clock_seconds": 900,
        "period": 1,
        "awaited_action": FootballAwaitedAction.DEFENSIVE_SCHEME,
    }
    values.update(overrides)
    return FootballMatchState(**values)


def test_every_card_has_its_familys_name_and_a_matching_catalog_entry() -> None:
    for catalog, actions, families in (
        (OFFENSIVE_PLAY_CATALOG, OffensivePlayAction, OFFENSIVE_PLAY_FAMILIES),
        (DEFENSIVE_SCHEME_CATALOG, DefensiveSchemeAction, DEFENSIVE_SCHEME_FAMILIES),
    ):
        assert set(catalog) == {action.value for action in actions}
        assert set(families) == set(actions)
        for action in actions:
            definition = catalog[action.value]
            assert definition.action is action and definition.card_id == action.value
            assert definition.family is families[action]
        # The name, the lead, and the tag together name one card.
        assert len({(d.name, d.lead, d.effect) for d in catalog.values()}) == len(catalog)
        assert len({d.name for d in catalog.values()}) == len(FootballCardFamily)
    for definition in OFFENSIVE_PLAY_CATALOG.values():
        assert definition.clock_seconds > 0
        assert calculate_standardized_play_estimate(definition.action).expected_yards > 0
    assert {action.value for action in STARTING_OFFENSIVE_ACTIONS} <= set(OFFENSIVE_PLAY_CATALOG)
    assert {action.value for action in STARTING_DEFENSIVE_ACTIONS} <= set(DEFENSIVE_SCHEME_CATALOG)


def test_standardized_yards_rank_the_plays() -> None:
    """The YDS a shop card shows, averaged over the four calls: both risky plays
    gain 1 to 2.5 yards more than either safe one (about 1.5 keeps the plays fair)."""
    yards = {definition.family: calculate_standardized_play_estimate(definition.action).expected_yards
             for definition in OFFENSIVE_PLAY_CATALOG.values()}
    for risky in set(FootballCardFamily) - SAFE_FAMILIES:
        for safe in SAFE_FAMILIES:
            assert 1.0 < yards[risky] - yards[safe] < 2.5


def test_play_and_scheme_offers_are_common_unless_special_without_changing_player_rarity() -> None:
    shop = FootballShop(_roster("Catalog"), seed=23)
    playbook_cards = tuple(
        card
        for card in shop._catalogs[FootballShopSection.PLAYBOOK]
        if card.football_card is not None
    )

    assert len(playbook_cards) == (
        len(OFFENSIVE_PLAY_CATALOG) + len(DEFENSIVE_SCHEME_CATALOG)
    )
    # The plain cards are Common; plan steps 22D and 22E's special cards are Uncommon,
    # Rare, or (22E's Tires calls) Very Rare.
    assert all(
        card.rarity is FootballShopRarity.COMMON
        for card in playbook_cards if card.football_card.effect is None
    )
    assert Counter(
        card.rarity for card in playbook_cards if card.football_card.effect is not None
    ) == {FootballShopRarity.UNCOMMON: 160, FootballShopRarity.RARE: 128,
          FootballShopRarity.VERY_RARE: 16}
    assert all(card.cost == 2 for card in playbook_cards)
    assert any(
        card.rarity is FootballShopRarity.UNCOMMON
        for card in shop._catalogs[FootballShopSection.TEAM]
    )


def test_named_play_stays_purchased_and_can_return_next_day() -> None:
    definition = OFFENSIVE_PLAY_CATALOG["deep_pass_qb"]
    card = _shop_card(definition, kind="play")
    replacement = _shop_card(OFFENSIVE_PLAY_CATALOG["inside_run_rb"], kind="play")

    class FirstCommonShopRng(CommonShopRng):
        def choice(self, sequence):
            return sequence[0]

    shop = FootballShop(
        _roster("Repeat"),
        rng=FirstCommonShopRng(31),
        catalogs={FootballShopSection.PLAYBOOK: (card, replacement)},
    )
    shop._offers[FootballShopSection.PLAYBOOK] = [card, card, card, card]

    shop.buy_card(FootballShopSection.PLAYBOOK, card.card_id)
    slots = shop.state.section(FootballShopSection.PLAYBOOK).slots
    assert all(slot.card is card for slot in slots[:4])
    assert [slot.purchased for slot in slots[:4]] == [True, False, False, False]
    with pytest.raises(ValueError, match="already been purchased"):
        shop.buy_card(FootballShopSection.PLAYBOOK, 0)

    shop.move_to_next_day()
    assert shop.state.section(FootballShopSection.PLAYBOOK).slots[0].card is card
    shop.buy_card(FootballShopSection.PLAYBOOK, card.card_id)

    copies = tuple(
        copy for copy in shop.offensive_deck if copy.card_id == definition.card_id
    )
    assert len(copies) == 3  # the starter and both bought copies
    assert len({copy.copy_id for copy in copies}) == 3


def test_standardized_comparison_ranges_let_runs_and_passes_overlap() -> None:
    estimates = {
        action: calculate_standardized_play_estimate(action)
        for action in OffensivePlayAction
    }

    def successful_range(family: FootballCardFamily) -> tuple[float, float]:
        values = [
            estimates[action]
            for action, card_family in OFFENSIVE_PLAY_FAMILIES.items()
            if card_family is family
        ]
        return (
            min(part.yards_on_success - part.yardage_spread for item in values for _, part in item.components),
            max(part.yards_on_success + part.yardage_spread for item in values for _, part in item.components),
        )

    for left, right in (
        (FootballCardFamily.SHORT_PASS, FootballCardFamily.INSIDE_RUN),
        (FootballCardFamily.DEEP_PASS, FootballCardFamily.OUTSIDE_RUN),
        (FootballCardFamily.OUTSIDE_RUN, FootballCardFamily.SHORT_PASS),
    ):
        left_low, left_high = successful_range(left)
        right_low, right_high = successful_range(right)
        assert max(left_low, right_low) <= min(left_high, right_high)


def test_variants_keep_yardage_and_clock_through_purchase_draw_resolution_and_reshuffle() -> None:
    variants = (
        OFFENSIVE_PLAY_CATALOG["short_pass_wr"],
        OFFENSIVE_PLAY_CATALOG["short_pass_wr_comeback"],
    )
    scheme_variants = (
        DEFENSIVE_SCHEME_CATALOG["stop_deep_pass_s_strong_early"],
        DEFENSIVE_SCHEME_CATALOG["stop_deep_pass_s_stays_up"],
    )
    offered_cards = tuple(
        _shop_card(definition, kind=kind)
        for kind, definitions in (
            ("play", variants),
            ("scheme", scheme_variants),
        )
        for definition in definitions
    )
    shop = FootballShop(
        _roster("Shop"),
        rng=CommonShopRng(29),
        catalogs={
            FootballShopSection.PLAYBOOK: offered_cards
        },
    )
    shop._offers[FootballShopSection.PLAYBOOK] = list(offered_cards)

    for card in offered_cards:
        shop.buy_card(
            FootballShopSection.PLAYBOOK,
            card.card_id,
        )
    copies = tuple(
        card
        for card in shop.offensive_deck
        if card.card_id in {definition.card_id for definition in variants}
    )
    assert {card.card_id for card in copies} == {
        definition.card_id for definition in variants
    }
    assert len(shop.offensive_deck) == len(STARTING_OFFENSIVE_ACTIONS) + 2
    assert len(shop.defensive_deck) == len(STARTING_DEFENSIVE_ACTIONS) + 2
    assert {
        card.card_id for card in shop.defensive_deck
    } >= {definition.card_id for definition in scheme_variants}

    first, second = (
        next(card for card in copies if card.card_id == definition.card_id)
        for definition in variants
    )
    other_cards = tuple(
        card for card in shop.offensive_deck if card not in (first, second)
    )
    deck = FootballDeckState(
        owned=shop.offensive_deck,
        hand=(first,),
        draw_pile=(second,),
        discard_pile=other_cards,
    )
    defense_card = next(
        card
        for card in shop.defensive_deck
        if card.card_id == scheme_variants[0].card_id
    )
    other_scheme = next(
        card
        for card in shop.defensive_deck
        if card.card_id == scheme_variants[1].card_id
    )
    defense_deck = FootballDeckState(
        owned=shop.defensive_deck,
        hand=(defense_card,),
        draw_pile=(other_scheme,),
        discard_pile=tuple(
            card
            for card in shop.defensive_deck
            if card not in (defense_card, other_scheme)
        ),
    )
    simulator = FootballMatchSimulator(
        _match_state(
            team_a_offense_deck=deck,
            team_b_defense_deck=defense_deck,
        )
    )
    simulator.rng = CenteredRng()
    scheme_state = simulator.select_defensive_scheme(defense_card.copy_id)
    assert scheme_state.current_drive_defensive_scheme is scheme_variants[0].action
    assert scheme_state.match_events[-1].card_id == scheme_variants[0].card_id
    assert scheme_state.match_events[-1].card_copy_id == defense_card.copy_id

    for card, definition in zip((first, second), variants, strict=True):
        if card is second:
            before_reshuffle = simulator.state.team_a_offense_deck
            assert before_reshuffle is not None
            assert not before_reshuffle.draw_pile
            assert first in before_reshuffle.discard_pile
        state = simulator.resolve_offensive_play(card.copy_id)
        event = state.match_events[-1]
        assert event.action is definition.action
        assert event.card_id == definition.card_id
        assert event.card_copy_id == card.copy_id
        assert event.play_result is not None
        assert event.play_result.offensive_play is definition.action
        assert event.play_result.clock_seconds_used == definition.clock_seconds
        assert event.clock_seconds_used == definition.clock_seconds
        assert state.team_a_offense_deck is not None
        zones = (
            state.team_a_offense_deck.hand
            + state.team_a_offense_deck.draw_pile
            + state.team_a_offense_deck.discard_pile
        )
        assert sum(zone_card == card for zone_card in zones) == 1
        if card is first:
            assert second in state.team_a_offense_deck.hand
            assert first in state.team_a_offense_deck.discard_pile
        else:
            assert state.team_a_offense_deck.draw_pile


def test_selected_defensive_variant_stays_active_for_the_drive_and_is_recorded() -> None:
    base = FootballCardCopy("defense:base", "stop_deep_pass_s")
    variant = FootballCardCopy("defense:variant", "stop_deep_pass_s_strong_early")
    defensive_deck = FootballDeckState(
        owned=(base, variant),
        hand=(variant,),
        draw_pile=(base,),
    )
    simulator = FootballMatchSimulator(
        _match_state(
            team_b_defense_deck=defensive_deck,
            current_drive_defensive_scheme=None,
        )
    )

    state = simulator.select_defensive_scheme(variant.copy_id)
    event = state.match_events[-1]
    assert state.current_drive_defensive_scheme is DefensiveSchemeAction.STOP_DEEP_PASS_S_STRONG_EARLY
    assert event.card_id == variant.card_id
    assert event.card_copy_id == variant.copy_id
    assert state.team_b_defense_deck is not None
    assert variant in state.team_b_defense_deck.discard_pile


def test_two_point_attempt_records_selected_variant_and_remains_untimed() -> None:
    first = FootballCardCopy("conversion:first", "deep_pass_qb_red_zone")
    conversion_card = FootballCardCopy("conversion:next", "deep_pass_ol_red_zone")
    deck = FootballDeckState(
        owned=(first, conversion_card),
        hand=(first,),
        draw_pile=(conversion_card,),
    )
    simulator = FootballMatchSimulator(
        _match_state(
            offense_field_position=99.0,
            yards_to_go=1.0,
            awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
            current_drive_defensive_scheme=DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
            team_a_offense_deck=deck,
        )
    )
    simulator.rng = CenteredRng()

    touchdown = simulator.resolve_offensive_play(first.copy_id)
    assert touchdown.awaited_action is FootballAwaitedAction.CONVERSION
    before_conversion_clock = touchdown.game_clock_seconds
    assert touchdown.team_a_offense_deck is not None
    assert conversion_card in touchdown.team_a_offense_deck.hand

    converted = simulator.resolve_conversion(
        FootballConversionAction.TWO_POINT,
        conversion_card.copy_id,
    )
    event = next(
        event
        for event in reversed(converted.match_events)
        if event.action.value == "two_point"
    )
    assert event.card_id == "deep_pass_ol_red_zone"
    assert event.card_copy_id == conversion_card.copy_id
    assert event.clock_seconds_used == 0
    assert event.game_clock_seconds == before_conversion_clock
    assert event.description is not None and "deep pass" in event.description


def test_contextual_matchups_still_change_the_same_variant_estimate() -> None:
    play = OffensivePlayAction.SHORT_PASS_WR_COMEBACK
    offense = _roster("Offense")
    defense = _roster("Defense")
    weak_short_defense = _roster("Weak Defense", power=5.0)

    open_estimate = calculate_play_estimate(
        offense,
        defense,
        play,
        DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
    )
    countered_estimate = calculate_play_estimate(
        offense,
        defense,
        play,
        DefensiveSchemeAction.STOP_SHORT_PASS_LB,
    )
    weak_defense_estimate = calculate_play_estimate(
        offense,
        weak_short_defense,
        play,
        DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
    )

    assert not open_estimate.matchup.result is FootballStopResult.BIG_STOP
    assert countered_estimate.matchup.result is FootballStopResult.BIG_STOP
    assert open_estimate.yards_on_success != countered_estimate.yards_on_success
    assert weak_defense_estimate.yards_on_success > open_estimate.yards_on_success
