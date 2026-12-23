"""Plan step 22G: Late Bloomer (Grows Each Week) and the two card upgrades.

Hot Hand's tests live with the other perks (tests/test_football_player_perks.py) and
the 13 -> 14 migration's with the saves (tests/test_run_save.py).
"""

from __future__ import annotations

import random
from dataclasses import replace

import pygame
import pytest

from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_card_upgrades import (
    CARD_UPGRADE_POWER,
    active_call_copy,
    best_copy,
    upgradable,
)
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballCardUpgrade as U,
    FootballPlayerPerkKind as K,
    FootballPosition,
    FootballTransferTier,
    OffensivePlayAction,
)
from src.engine.football_estimates import calculate_blind_play_estimate, calculate_match_play_estimate
from src.engine.football_fatigue import team_energy
from src.engine.football_player_catalog import (
    PLAYER_TYPES_BY_POSITION,
    grown_after_game,
    player_from_type,
    player_growth,
    player_type_for_id,
    roll_transfer_stats,
    transfer_player,
)
from src.engine.football_roster import FootballPlayer
from src.engine.football_shop import FootballShop
from src.engine.football_shop_models import (
    CARD_UPGRADE_COSTS,
    FootballShopRarity,
    FootballShopSection,
)
from tests.perk_helpers import A, B, roster, simulator, snap

LATE = "lb_s_green_dog_blitzer"
LB = FootballPosition.LINEBACKERS
PLAYS = FootballShopSection.PLAYS_SCHEMES


# -- Late Bloomer -------------------------------------------------------------------------


def test_late_bloomer_starts_six_below_the_other_lb_specialists_and_above_basic() -> None:
    late = player_type_for_id(LATE)
    assert late.name == "Late Bloomer" and late.perk.kind is K.GROWS_EACH_WEEK
    assert late.perk.name == "Grows Each Week"
    others = [item for item in PLAYER_TYPES_BY_POSITION[LB]
              if item.specialist and item.type_id != LATE and item.perk is not None]
    average = sum(item.base_power for item in others) / len(others)
    assert late.base_power == pytest.approx(average - 6, abs=1)
    basic = next(item for item in PLAYER_TYPES_BY_POSITION[LB] if not item.specialist)
    assert late.base_power > basic.base_power


def test_late_bloomer_gains_one_power_for_good_per_game_and_others_do_not() -> None:
    player = player_from_type(player_type_for_id(LATE), name="Late Bloomer")
    grown = player
    for game in range(1, 13):  # a whole season and playoffs: no cap
        grown = grown_after_game(grown)
        assert grown.power == pytest.approx(player.power + game)
        assert grown.games_played == game and player_growth(grown) == game
    basic = player_from_type(next(item for item in PLAYER_TYPES_BY_POSITION[LB]
                                  if not item.specialist), name="Basic")
    assert grown_after_game(basic) == basic


def _late_roster():
    team = roster("Home")
    players = dict(team.players)
    players[LB] = player_from_type(player_type_for_id(LATE), name="Late Bloomer")
    return replace(team, players=players)


def test_the_shop_grows_late_bloomers_on_each_completed_game_and_saves_the_count() -> None:
    shop = FootballShop(_late_roster(), seed=3, game_number=1)
    start = shop.roster.players[LB].power
    for week in range(2, 5):
        shop.finish()
        shop.complete_match()
        shop.open_next_visit(week)
    grown = shop.roster.players[LB]
    assert grown.power == pytest.approx(start + 3) and grown.games_played == 3
    data = shop.to_save_data()
    restored = FootballShop.from_save_data(data)
    assert restored.roster.players[LB] == grown
    assert restored.to_save_data() == data
    assert FootballPlayer.from_save_data(grown.to_save_data()) == grown


def test_win_loss_and_playoffs_grow_but_a_bye_week_does_not(monkeypatch) -> None:
    from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG
    from tests.test_football_controller import (
        _complete_forced_match, _controller, _draft_to_shop, _force_match_result,
    )

    controller = _controller()
    _draft_to_shop(controller)
    shop = controller._shop
    shop._roster = _late_roster()
    start = shop.roster.players[LB].power
    for week, winner in enumerate((A, B), start=1):  # a win, then a loss
        _force_match_result(monkeypatch, controller, winner)
        controller.finish_shop()
        _complete_forced_match(controller)
        controller.enter_next_shop()
        assert controller.state.shop.roster.players[LB].games_played == week
    bye = next(card for card in COACH_UPGRADE_CATALOG if card.card_id == "bye_week")
    shop._owned_coach_upgrades.append(bye)  # bought Bye Week (build the state directly)
    controller.finish_shop()
    controller.enter_next_shop()
    assert controller.state.skipped_games == (3,)
    late = controller.state.shop.roster.players[LB]
    assert late.games_played == 2 and late.power == pytest.approx(start + 2)
    # A playoff game completes through the same shop step.
    shop.finish()
    shop.complete_match()
    assert shop.roster.players[LB].games_played == 3


def test_a_transferred_late_bloomer_joins_at_zero_growth() -> None:
    stats = roll_transfer_stats(LB, FootballTransferTier.RARE, random.Random(1))
    player = transfer_player(LB, FootballTransferTier.RARE, LATE, stats)
    assert player.player_type_id == LATE and player.games_played == 0
    assert player_growth(player) == 0


def test_rival_late_bloomers_grow_one_per_game_the_rival_played(monkeypatch) -> None:
    import src.engine.football_ai_shop as ai_shop
    from src.engine.football_ai_settings import FootballAIDifficulty
    from src.engine.football_ai_teams import AI_TEAM_CATALOG

    original = ai_shop.draft_roster

    def draft(rng, name):
        team = original(rng, name)
        players = dict(team.players)
        players[LB] = player_from_type(player_type_for_id(LATE), name=f"{name} Late Bloomer")
        return replace(team, players=players)

    monkeypatch.setattr(ai_shop, "draft_roster", draft)
    team_id = AI_TEAM_CATALOG[0].team_id
    for week in (1, 4):
        rival = ai_shop.build_rival(7, team_id, week, FootballAIDifficulty.STANDARD)
        assert rival.roster.players[LB].games_played == week - 1


# -- card upgrades: helpers ---------------------------------------------------------------


def _upgrade_copy(sim, side, copy_id: str, upgrade: U, *, offensive: bool) -> FootballCardCopy:
    """Give ``copy_id`` (in every zone of its deck) the upgrade, as a bought one is."""
    field = f"{side.value}_{'offense' if offensive else 'defense'}_deck"
    deck: FootballDeckState = getattr(sim.state, field)
    swap = lambda cards: tuple(card.with_upgrade(upgrade) if card.copy_id == copy_id else card  # noqa: E731
                               for card in cards)
    sim.state = replace(sim.state, **{field: FootballDeckState(
        swap(deck.owned), swap(deck.draw_pile), swap(deck.hand), swap(deck.discard_pile))})
    return next(card for card in getattr(sim.state, field).owned if card.copy_id == copy_id)


def _hand_copy(sim, side, card_id: str, *, offensive: bool = True) -> FootballCardCopy:
    field = f"{side.value}_{'offense' if offensive else 'defense'}_deck"
    return next(card for card in getattr(sim.state, field).hand if card.card_id == card_id)


# -- card upgrades: the match -------------------------------------------------------------


def test_a_power_upgrade_lifts_only_its_own_copy_of_a_play() -> None:
    sim = simulator(scheme="deep_pass")
    plain = _hand_copy(sim, A, "rb_run")
    other = next(card for card in sim.state.team_a_offense_deck.draw_pile if card.card_id == "rb_run")
    upgraded = _upgrade_copy(sim, A, other.copy_id, U.POWER, offensive=True)
    action = OffensivePlayAction.RB_RUN
    base = calculate_match_play_estimate(sim.state, action, offense_copy=plain)
    lifted = calculate_match_play_estimate(sim.state, action, offense_copy=upgraded)
    assert lifted.matchup.offense > base.matchup.offense
    assert lifted.matchup.defense == pytest.approx(base.matchup.defense)
    assert lifted.expected_yards > base.expected_yards
    # The human's own (blind) estimate includes its own copy's upgrade.
    blind = calculate_blind_play_estimate(sim.state, action, offense_copy=upgraded)
    assert blind.expected_yards > calculate_blind_play_estimate(sim.state, action).expected_yards


def test_resolution_plays_the_selected_copy_with_its_upgrade(monkeypatch) -> None:
    import src.engine.football_play_resolution as resolution

    sim = simulator(scheme="deep_pass")
    copy = _hand_copy(sim, A, "rb_run")
    _upgrade_copy(sim, A, copy.copy_id, U.POWER, offensive=True)
    seen = []
    real = resolution.calculate_match_play_estimate

    def spy(*args, **kwargs):
        seen.append(kwargs.get("offense_copy"))
        return real(*args, **kwargs)

    monkeypatch.setattr(resolution, "calculate_match_play_estimate", spy)
    snap(sim, "rb_run")
    assert seen and seen[0] is not None and seen[0].copy_id == copy.copy_id
    assert U.POWER in seen[0].upgrades


def test_a_rival_calls_power_upgrade_counts_only_at_resolution() -> None:
    """The secret rule: the human's blind estimate never sees the rival's call or its
    upgrades; resolution uses both."""
    sim = simulator(scheme="deep_pass")
    action = OffensivePlayAction.RB_RUN
    blind_before = calculate_blind_play_estimate(sim.state, action)
    real_before = calculate_match_play_estimate(sim.state, action)
    call = active_call_copy(sim.state)
    assert call is not None and call.card_id == "deep_pass"
    _upgrade_copy(sim, B, call.copy_id, U.POWER, offensive=False)
    assert U.POWER in active_call_copy(sim.state).upgrades
    blind_after = calculate_blind_play_estimate(sim.state, action)
    real_after = calculate_match_play_estimate(sim.state, action)
    assert blind_after.expected_yards == pytest.approx(blind_before.expected_yards)
    assert blind_after.player_perks == blind_before.player_perks
    assert real_after.matchup.defense > real_before.matchup.defense
    assert real_after.expected_yards < real_before.expected_yards


def test_no_tire_plays_and_calls_cost_their_players_no_bars() -> None:
    def bars_after(upgrade_play: bool, upgrade_call: bool):
        sim = simulator(scheme="rb_run")
        copy = _hand_copy(sim, A, "rb_run")
        if upgrade_play:
            _upgrade_copy(sim, A, copy.copy_id, U.NO_TIRE, offensive=True)
        if upgrade_call:
            _upgrade_copy(sim, B, active_call_copy(sim.state).copy_id, U.NO_TIRE, offensive=False)
        before_a, before_b = team_energy(sim.state, A), team_energy(sim.state, B)
        state = snap(sim, "rb_run", yards=3.0)
        return before_a, team_energy(state, A), before_b, team_energy(state, B)

    plain = bars_after(False, False)
    tired_a = [p for p in (FootballPosition.O_LINE, FootballPosition.RB) if plain[1][p] < plain[0][p]]
    tired_b = [p for p in FootballPosition if plain[3][p] < plain[2][p]]
    assert tired_a and tired_b  # without upgrades the snap costs both sides bars
    play = bars_after(True, False)
    for position in tired_a:
        assert play[1][position] == play[0][position]  # the play's players lose nothing
    assert play[3] == plain[3]  # the defense is unchanged
    call = bars_after(False, True)
    for position in tired_b:
        assert call[3][position] == call[2][position]  # the call's defenders lose nothing
    assert call[1] == plain[1]


def test_one_copy_can_hold_both_upgrades_once_each_and_saves_them() -> None:
    card = FootballCardCopy("a:o:1", "rb_run")
    both = card.with_upgrade(U.POWER).with_upgrade(U.NO_TIRE)
    assert both.upgrades == (U.POWER, U.NO_TIRE)
    assert not upgradable(both, U.POWER) and not upgradable(both, U.NO_TIRE)
    with pytest.raises(ValueError):
        both.with_upgrade(U.POWER)
    assert FootballCardCopy.from_save_data(both.to_save_data()) == both
    assert card.to_save_data() == ["a:o:1", "rb_run"]  # old decks keep their format
    assert not upgradable(FootballCardCopy("a:o:2", "draw_2"), U.POWER)  # never a bonus card


def test_the_ai_plays_its_most_upgraded_copy() -> None:
    cards = (FootballCardCopy("x:1", "rb_run"),
             FootballCardCopy("x:2", "rb_run").with_upgrade(U.NO_TIRE),
             FootballCardCopy("x:3", "rb_run").with_upgrade(U.POWER))
    assert best_copy(cards, OffensivePlayAction.RB_RUN).copy_id == "x:3"
    assert best_copy(cards[:2], OffensivePlayAction.RB_RUN).copy_id == "x:2"
    assert best_copy(cards, OffensivePlayAction.DEEP_PASS) is None


# -- card upgrades: the shop ----------------------------------------------------------------


def _upgrade_card(shop: FootballShop, upgrade: U):
    return next(card for card in shop._catalogs[PLAYS] if card.card_upgrade is upgrade)


def _offering(upgrade: U, *, game_number: int = 7) -> FootballShop:
    shop = FootballShop(roster("Shop"), seed=5, game_number=game_number)
    shop._offers[PLAYS][0] = _upgrade_card(shop, upgrade)
    return shop


@pytest.mark.parametrize("upgrade", tuple(U))
def test_buying_an_upgrade_opens_a_pick_that_can_be_cancelled_or_confirmed(upgrade) -> None:
    shop = _offering(upgrade)
    card = _upgrade_card(shop, upgrade)
    assert card.cost == CARD_UPGRADE_COSTS[upgrade]
    assert card.rarity is (FootballShopRarity.RARE if upgrade is U.POWER else FootballShopRarity.VERY_RARE)
    initial = shop.state
    shop.buy_card(PLAYS, 0)
    assert shop.state.pending_removal is card and shop.remaining_ap == initial.remaining_ap
    shop.cancel_card_removal()
    assert shop.state == initial
    shop.buy_card(PLAYS, 0)
    bonus = FootballCardCopy("bonus:x", "draw_2")
    with pytest.raises(ValueError):
        shop.upgrade_owned_card("no-such-copy")
    target = shop.defensive_deck[1]
    state = shop.pick_owned_card(target.copy_id)
    assert state.remaining_ap == initial.remaining_ap - card.cost
    assert state.pending_removal is None
    upgraded = next(c for c in state.defensive_deck if c.copy_id == target.copy_id)
    assert upgraded.upgrades == (upgrade,)
    # Every other copy is untouched, even another copy of the same card.
    for before, after in zip(initial.defensive_deck, state.defensive_deck):
        if before.copy_id != target.copy_id:
            assert after == before
    assert state.offensive_deck == initial.offensive_deck
    assert not upgradable(bonus, upgrade)
    slot = state.section(PLAYS).slots[0]
    assert slot.card is card and slot.purchased
    restored = FootballShop.from_save_data(shop.to_save_data())
    assert restored.state == shop.state


def test_a_pending_upgrade_pick_is_saved_and_restored() -> None:
    shop = _offering(U.POWER)
    shop.buy_card(PLAYS, 0)
    restored = FootballShop.from_save_data(shop.to_save_data())
    assert restored.state.pending_removal is not None
    assert restored.state.pending_removal.card_upgrade is U.POWER
    copy_id = shop.offensive_deck[0].copy_id
    assert restored.pick_owned_card(copy_id) == shop.pick_owned_card(copy_id)


def test_a_copy_cannot_take_the_same_upgrade_twice_and_removing_it_clears_it() -> None:
    shop = _offering(U.POWER)
    shop._remaining_ap = 100
    copy_id = shop.offensive_deck[0].copy_id
    shop.buy_card(PLAYS, 0)
    shop.pick_owned_card(copy_id)
    shop.move_to_next_day()  # a new day: the offer may come again
    shop._offers[PLAYS][0] = _upgrade_card(shop, U.POWER)
    shop._purchased.pop((PLAYS, "power-upgrade"), None)
    shop.buy_card(PLAYS, 0)
    with pytest.raises(ValueError):
        shop.pick_owned_card(copy_id)
    shop.cancel_card_removal()
    # Remove One Card takes the copy and its upgrade with it.
    removal = next(card for card in shop._catalogs[PLAYS] if card.is_removal)
    shop._offers[PLAYS][1] = removal
    shop.buy_card(PLAYS, 1)
    shop.remove_owned_card(copy_id)
    assert all(card.copy_id != copy_id for card in shop.offensive_deck)
    assert all(not card.upgrades for card in shop.offensive_deck)


def test_an_upgrade_is_offered_at_most_once_per_visit() -> None:
    """In one offer it fills one slot at most, and once bought it is gone for the visit
    (its odds are in tests/test_shop_odds.py)."""
    from tests.test_shop_odds import item_chances

    shop = FootballShop(roster("Shop"), seed=1, game_number=7)
    power = _upgrade_card(shop, U.POWER)
    assert power.card_id in item_chances(shop, PLAYS, [None])
    assert power.card_id not in item_chances(shop, PLAYS, [power, None])  # not a second slot
    shop._offers[PLAYS][0] = power
    shop.buy_card(PLAYS, 0)
    shop.pick_owned_card(shop.offensive_deck[0].copy_id)
    assert power.card_id not in item_chances(shop, PLAYS, [None])  # bought this visit


# -- AI -------------------------------------------------------------------------------------


def test_ai_values_upgrades_on_the_copy_that_gains_most_and_buys_them() -> None:
    from src.engine.football_ai_settings import FootballAIDifficulty
    from src.engine.football_ai_shop import FootballAIShopPolicy, _TeamValues

    shop = _offering(U.POWER)
    values = _TeamValues(shop, FootballAIDifficulty.HARD)
    target, gain = values.best_card_upgrade(U.POWER)
    assert gain > 0
    gains = {}
    base = values.deck_value()
    for offense, deck in ((True, shop.offensive_deck), (False, shop.defensive_deck)):
        for index, card in enumerate(deck):
            changed = deck[:index] + (card.with_upgrade(U.POWER),) + deck[index + 1:]
            gains[card.copy_id] = (values.deck_value(offense=values.offense_values(changed)) if offense
                                   else values.deck_value(defense=values.defense_values(changed))) - base
    assert gains[target] == pytest.approx(max(gains.values()))
    assert values.card_value(_upgrade_card(shop, U.POWER)) == pytest.approx(gain * values.horizon())
    # A copy already upgraded is worth less to upgrade again (it can't be).
    no_tire = values.best_card_upgrade(U.NO_TIRE)
    assert no_tire is not None and no_tire[1] > 0

    policy = FootballAIShopPolicy(FootballAIDifficulty.HARD, random.Random(3))
    shop._remaining_ap = 3  # just the upgrade's price: the best buy left
    for index in range(1, len(shop._offers[PLAYS])):
        shop._offers[PLAYS][index] = None
    policy.shop_visit(shop)
    upgraded = [card for card in shop.offensive_deck + shop.defensive_deck if card.upgrades]
    assert [card.copy_id for card in upgraded] == [target]
    assert (shop.game_number, "power-upgrade") in policy.purchases


def test_ai_defense_prefers_its_upgraded_call_on_a_tie() -> None:
    from src.engine.football_ai import FootballAI
    from src.engine.football_ai_settings import FootballAIDifficulty
    from tests.perk_helpers import deck, match

    state = match((), (), possession=A, b_decks={
        "offense": deck("b:o", ("rb_run",), 1),
        "defense": deck("b:d", ("rb_run", "rb_run"), 2),
    })
    hand = state.team_b_defense_deck.hand
    upgraded = hand[1].with_upgrade(U.POWER)
    defense = replace(state.team_b_defense_deck, owned=(hand[0], upgraded), hand=(hand[0], upgraded))
    state = replace(state, team_b_defense_deck=defense)
    ai = FootballAI(B, FootballAIDifficulty.STANDARD, 5)
    guess = ai.offense_guess(state)
    scheme = DefensiveSchemeAction.RB_RUN
    assert ai._call_value(state, guess, scheme, upgraded) > ai._call_value(state, guess, scheme, hand[0])


# -- card faces ------------------------------------------------------------------------------


def _marks_and_text(draw):
    from src.ui.football_ui_kit import text_audit

    pygame.font.init()
    surface = pygame.Surface((400, 400))
    with text_audit() as records:
        draw(surface)
    return list(records)


@pytest.mark.parametrize("upgrades", ((U.POWER,), (U.NO_TIRE,), (U.POWER, U.NO_TIRE)))
def test_upgraded_faces_keep_every_text_whole_and_clear_of_the_marks(upgrades) -> None:
    from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
    from src.ui.football_card_faces import (
        UPGRADE_ROW_HEIGHT, card_identity, draw_card_face, draw_mini_face, draw_play_card_face,
        play_face, scheme_face, upgrade_marks_width,
    )
    from src.ui.football_match_hand import MAX_CARD_WIDTH, MIN_CARD_WIDTH
    from tests.test_whole_text import MINI_SIZES, SHOP_SIZES, _assert_face_whole, _hand_height

    assert upgrade_marks_width(upgrades) <= MIN_CARD_WIDTH - 16
    height = _hand_height()
    longest_play = max(OFFENSIVE_PLAY_CATALOG.values(), key=lambda d: len(d.name))
    longest_call = max(DEFENSIVE_SCHEME_CATALOG.values(), key=lambda d: len(d.name))
    faces = (
        ("live", play_face(longest_play, cells=(("7", "EST YDS"), ("22s", "CLOCK")),
                           bars={p: 4.0 for p in longest_play.contributors})),
        ("scheme", scheme_face(longest_call, bars={p: 4.0 for p in longest_call.contributors})),
    )
    for width in (MIN_CARD_WIDTH, 90, MAX_CARD_WIDTH):
        for kind, face in faces:
            face = replace(face, upgrades=upgrades)
            for border in (2, 4):
                rect = pygame.Rect(10, 10, width, height)
                layout = []
                records = _marks_and_text(
                    lambda s, f=face, r=rect, b=border: layout.append(draw_card_face(s, r, f, border=b)))
                _assert_face_whole(kind, face, records, rect)
                marks = pygame.Rect(0, layout[0].band.bottom, rect.width, UPGRADE_ROW_HEIGHT)
                assert all(not marks.colliderect(drawn) or text == "+3" for text, drawn, _c in records), \
                    (width, face.name)
    for width, card_height, gap in SHOP_SIZES:
        for definition in (longest_play, longest_call):
            rect = pygame.Rect(10, 10, width, card_height)
            records = _marks_and_text(lambda s, d=definition, r=rect, g=gap: draw_play_card_face(
                s, r, d, FootballShopRarity.RARE, bottom_gap=g, upgrades=upgrades))
            texts = "".join(text for text, _d, _c in records).replace(" ", "")
            assert definition.name.upper().replace(" ", "") in texts
            assert all(rect.contains(drawn) for _t, drawn, _c in records)
    for width, card_height in MINI_SIZES:
        rect = pygame.Rect(10, 10, width, card_height)
        for card_id, offensive in ((longest_play.card_id, True), (longest_call.card_id, False)):
            records = _marks_and_text(lambda s, c=card_id, o=offensive, r=rect: draw_mini_face(
                s, r, card_identity(c, o), upgrades=upgrades))
            assert all(rect.contains(drawn) for _t, drawn, _c in records)
            assert ("+3" in [t for t, _d, _c in records]) is (U.POWER in upgrades)


def test_the_tooltip_and_inspect_say_one_sentence_per_upgrade() -> None:
    from src.ui.football_card_faces import upgrade_sentences

    sentences = upgrade_sentences((U.POWER, U.NO_TIRE))
    assert sentences == (
        f"Power Upgrade: both its players get +{CARD_UPGRADE_POWER:g} power.",
        "No-Tire Upgrade: its players lose no bars.",
    )
    assert all(sentence.count(".") == 1 for sentence in sentences)
