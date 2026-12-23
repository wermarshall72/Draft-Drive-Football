"""AI rivals built from a simulated shopping history (docs/ai-shopping-proposal.md)."""

from __future__ import annotations

import json
import random
import subprocess
import sys
import time
from dataclasses import replace

import pytest

from src.engine import football_ai_shop
from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCoachUpgradeKind,
    FootballMatchStatus,
    OffensivePlayAction,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_draft import draft_roster
from src.engine.football_ai_settings import (
    AI_BONUS_HOLD_UNTIL_SECONDS,
    DIFFICULTY_POWER_ADJUSTMENTS,
    difficulty_power_offset,
    FootballAIDifficulty,
    POWER_OFFSET_FULL_WEEK,
    WEEK_ONE_POWER_ADJUSTMENTS,
)
from src.engine.football_ai_shop import (
    FootballAIShopPolicy,
    RIVAL_BUILDER_VERSION,
    build_rival,
    expected_best,
    stable_seed,
)
from src.engine.football_ai_teams import AI_TEAM_CATALOG, ai_team
from src.engine.football_controller import FootballGameController
from src.engine.football_run_state import FootballRunPhase
from src.engine.football_decks import BONUS_CARD_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG
from src.engine.football_shop_models import (
    FootballShopSection,
    MAX_FUTURE_SHOP_AP_BONUS,
    MIN_PLAYBOOK_DECK_SIZE,
)
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
)
from src.engine.football_simulator import FootballMatchSimulator
from src.persistence.migrations import CURRENT_SCHEMA_VERSION, migrate_payload
from src.engine.save_data import UnsupportedSave
from tests.rival_cache import shares_week13_rivals, week13_rival

from perk_helpers import A, B, deck, full_decks, match, roster
from football_run_driver import new_controller, step

D = FootballAIDifficulty
TEAM = AI_TEAM_CATALOG[3].team_id


def _owned_kinds(rival):
    return [effect.kind for effect in rival.coach_upgrades]


# -- the builder ---------------------------------------------------------------------------

def test_stable_seed_is_the_same_in_every_process() -> None:
    code = ("import sys; sys.path.insert(0, '.');"
            "from src.engine.football_ai_shop import stable_seed;"
            "print(stable_seed(7, 'herons', 'draft'))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert int(out.stdout) == stable_seed(7, "herons", "draft")
    assert stable_seed(7, "herons", "draft") != stable_seed(7, "herons", "shop")


@pytest.mark.parametrize("difficulty", [
    d if d is D.EASY else pytest.param(d, marks=pytest.mark.slow) for d in D
])
def test_a_rival_rebuilds_identically_and_continues_its_own_season(difficulty) -> None:
    first = build_rival(5, TEAM, 12, difficulty)
    assert build_rival(5, TEAM, 12, difficulty) == first
    assert build_rival(6, TEAM, 12, difficulty) != first
    earlier = build_rival(5, TEAM, 6, difficulty)
    # The week-6 rival's five shops are the first five of the week-12 rival.
    assert first.purchases[:len(earlier.purchases)] == earlier.purchases
    assert all(week <= 5 for week, _card in earlier.purchases)
    assert (earlier.shops, first.shops) == (5, 11)


def test_building_reads_and_advances_no_other_stream() -> None:
    state = random.getstate()
    ai = FootballAI(B, D.HARD, 5)
    before = ai._rng.getstate()
    build_rival(5, TEAM, 13, D.HARD)
    assert random.getstate() == state and ai._rng.getstate() == before


def test_week_one_is_a_fresh_draft_with_the_difficulty_offset() -> None:
    rival = build_rival(9, TEAM, 1, D.HARD)
    draft = draft_roster(random.Random(stable_seed(9, TEAM, "draft")), ai_team(TEAM).name)
    assert rival.shops == 0 and rival.purchases == () and rival.coach_upgrades == ()
    for position, player in rival.roster.players.items():
        assert player.power == pytest.approx(
            draft.players[position].power + WEEK_ONE_POWER_ADJUSTMENTS[D.HARD])
    assert len(rival.offensive_deck) == len(rival.defensive_deck) == 6
    assert all(card.copy_id.startswith(f"ai:{TEAM}:") for card in rival.offensive_deck)


@pytest.mark.slow  # plan step 22E's cards add rival valuation work
def test_playoff_rivals_add_the_power_step_after_shopping(monkeypatch) -> None:
    with_step = build_rival(3, TEAM, 13, D.STANDARD)
    monkeypatch.setattr(football_ai_shop, "PLAYOFF_POWER_STEP", 0.0)
    without = build_rival(3, TEAM, 13, D.STANDARD)
    assert with_step.purchases == without.purchases
    for position, player in with_step.roster.players.items():
        assert player.power == pytest.approx(without.roster.players[position].power + 0.75)


@pytest.mark.slow
@shares_week13_rivals
def test_rivals_follow_every_shop_rule_and_never_buy_bye_week_or_challenge() -> None:
    challenge = {card_id for card_id, d in BONUS_CARD_CATALOG.items()
                 if d.action is FootballBonusCardAction.CHALLENGE}
    transfers = coach = 0
    for seed in range(12):
        for difficulty in D:
            team = AI_TEAM_CATALOG[seed % len(AI_TEAM_CATALOG)].team_id
            rival = week13_rival(seed, team, difficulty)
            kinds = _owned_kinds(rival)
            assert FootballCoachUpgradeKind.BYE_WEEK not in kinds
            ids = [effect.upgrade_id for effect in rival.coach_upgrades]
            assert len(ids) == len(set(ids))  # unique for the run
            assert kinds.count(FootballCoachUpgradeKind.FUTURE_SHOP_AP) <= MAX_FUTURE_SHOP_AP_BONUS
            assert not any(c.card_id in challenge for c in rival.offensive_deck)
            assert len(rival.offensive_deck) >= MIN_PLAYBOOK_DECK_SIZE
            assert len(rival.defensive_deck) >= MIN_PLAYBOOK_DECK_SIZE
            ids = [c.copy_id for c in rival.offensive_deck + rival.defensive_deck]
            assert len(ids) == len(set(ids)) and all(i.startswith(f"ai:{team}:") for i in ids)
            assert not any(card.startswith("transfer") and week < 5 for week, card in rival.purchases)
            bought = [c for _w, c in rival.purchases if c.startswith("transfer")]
            positions = [p for p, player in rival.roster.players.items() if player.transfer]
            assert len(positions) <= len(bought)  # one per position (a later one can't replace it)
            transfers += bool(positions)
            if difficulty is D.EASY:
                assert rival.coach_upgrades == () and rival.unlocks == 0  # never opens a slot
                assert rival.removals == 0  # never removes a card (§8 #5)
                assert all(card_id != "remove-one-card" for _w, card_id in rival.purchases)
            coach += len(rival.coach_upgrades)
    assert transfers and coach


@pytest.mark.slow
def test_easy_rivals_never_remove_a_card() -> None:
    # §8 #5: neither Easy's random pick nor its scored pick may choose Remove One Card.
    for index in range(40):
        rival = build_rival(1000 + index, AI_TEAM_CATALOG[index].team_id, 13, D.EASY)
        assert rival.removals == 0
        assert not any(card_id == "remove-one-card" for _week, card_id in rival.purchases)


def test_power_offsets_ease_in_from_week_one_to_the_tuned_values() -> None:
    for difficulty in D:
        assert difficulty_power_offset(difficulty, 1) == WEEK_ONE_POWER_ADJUSTMENTS[difficulty]
        for week in range(POWER_OFFSET_FULL_WEEK, 14):
            assert difficulty_power_offset(difficulty, week) == pytest.approx(
                DIFFICULTY_POWER_ADJUSTMENTS[difficulty])
    assert WEEK_ONE_POWER_ADJUSTMENTS == {D.EASY: -1.0, D.STANDARD: -0.5, D.HARD: -1.0}
    assert POWER_OFFSET_FULL_WEEK == 3
    assert difficulty_power_offset(D.HARD, 2) == pytest.approx(-0.375)
    assert DIFFICULTY_POWER_ADJUSTMENTS == {D.EASY: 3.75, D.STANDARD: 0.5, D.HARD: 0.25}
    # Week 1: no shopping yet, so the offset alone orders the difficulties.
    for seed in range(5):
        team = AI_TEAM_CATALOG[seed].team_id
        easy = build_rival(seed, team, 1, D.EASY).roster.players
        hard = build_rival(seed, team, 1, D.HARD).roster.players
        for position, player in easy.items():
            assert player.power <= hard[position].power


@pytest.mark.slow
@shares_week13_rivals
def test_easy_leaves_ap_unspent_and_hard_does_not() -> None:
    # What each rival still holds after its last shop, never spent.
    easy = sum(week13_rival(s, TEAM, D.EASY).saved_ap[-1] for s in range(4)) / 4
    hard = sum(week13_rival(s, TEAM, D.HARD).saved_ap[-1] for s in range(4)) / 4
    assert easy > 10 and hard <= 3


def test_expected_best_of_a_hand() -> None:
    assert expected_best([1.0, 2.0, 3.0], 3) == 3.0
    assert expected_best([1.0, 3.0], 1) == 2.0
    assert expected_best([0.0, 0.0, 6.0, 6.0], 2) == pytest.approx(5.0)
    assert expected_best([], 3) == 0.0


@pytest.mark.slow  # plan step 22E's cards add rival valuation work
def test_a_week_13_rival_builds_within_the_budget() -> None:
    # Budget: 100 ms on the development Mac; CI gets a generous margin. CPU time
    # (process_time), so parallel test workers sharing the cores can't make it flaky.
    start = time.process_time()
    build_rival(1, TEAM, 13, D.HARD)
    assert time.process_time() - start < 1.0


# -- the shop's owner prefix ---------------------------------------------------------------

def test_shop_deck_owner_prefixes_copy_ids_and_survives_a_save() -> None:
    roster_ = draft_roster(random.Random(1), "Herons")
    human = FootballShop(roster_, seed=1)
    assert human.offensive_deck[0].copy_id.startswith("human:")
    assert "deck_owner" not in human.to_save_data()
    rival = FootballShop(roster_, seed=1, deck_owner="ai:herons")
    assert all(c.copy_id.startswith("ai:herons:") for c in rival.offensive_deck)
    restored = FootballShop.from_save_data(json.loads(json.dumps(rival.to_save_data())))
    assert restored.to_save_data() == rival.to_save_data()
    with pytest.raises(ValueError):
        FootballShop(roster_, seed=1, deck_owner=" ")


@pytest.mark.parametrize("difficulty", [D.STANDARD, D.HARD])
def test_rivals_can_buy_both_copies_of_a_duplicate_offer(monkeypatch, difficulty) -> None:
    roster_ = draft_roster(random.Random(2), "Herons")
    shop = FootballShop(roster_, seed=2, deck_owner="ai:herons")
    card = next(c for c in shop._catalogs[FootballShopSection.PLAYS_SCHEMES]
                if c.card_id == "bonus:offensive_draw")
    shop._offers[FootballShopSection.PLAYER_UPGRADES] = [None] * len(
        shop._offers[FootballShopSection.PLAYER_UPGRADES])
    shop._offers[FootballShopSection.PLAYS_SCHEMES] = [card, None, card, None]
    monkeypatch.setattr(football_ai_shop._TeamValues, "card_value",
                        lambda self, offered: 50.0 if offered is card else None)
    policy = FootballAIShopPolicy(difficulty, random.Random(3))
    # No Next Day: the visit ends once nothing worth buying is left.
    monkeypatch.setitem(football_ai_shop.NEXT_DAYS_PER_VISIT, difficulty, 0)
    policy.shop_visit(shop)
    assert [card_id for _week, card_id in policy.purchases] == [card.card_id] * 2
    copies = [c for c in shop.offensive_deck if c.card_id == "offensive_draw"]
    assert len(copies) == 2 and len({c.copy_id for c in copies}) == 2


# -- AI bonus cards ------------------------------------------------------------------------

def _rival_offense_state(hand_ids, *, clock=800):
    hand = tuple(FootballCardCopy(f"b:bonus:{i}:{card}", card) for i, card in enumerate(hand_ids))
    rest = full_decks("b")["offense"]
    offense = FootballDeckState(hand + rest.owned, draw_pile=rest.owned, hand=hand)
    state = match(possession=B, b_decks={"offense": offense, "defense": full_decks("b")["defense"]},
                  game_clock_seconds=clock)
    sim = FootballMatchSimulator(state)
    sim.select_defensive_scheme(DefensiveSchemeAction.RB_RUN)
    return sim


def test_team_b_may_own_bonus_cards_but_never_challenge() -> None:
    _rival_offense_state(["offensive_draw", "defensive_draw_discard"])
    with pytest.raises(ValueError, match="unknown card"):
        _rival_offense_state(["challenge"])


@pytest.mark.parametrize(("card", "offense_extra", "defense_extra", "discards"), [
    ("offensive_draw", 1, 0, False),
    ("defensive_draw", 0, 1, False),
    ("opponent_discard", 0, 0, True),
    ("offensive_draw_discard", 1, 0, True),
    ("defensive_draw_discard", 0, 1, True),
])
def test_the_ai_plays_its_bonus_cards_on_its_own_offense(card, offense_extra, defense_extra,
                                                         discards) -> None:
    # The late-half line: the AI spends even the Draw cards it holds for a moment.
    sim = _rival_offense_state([card, "rb_run", "pa_pass"], clock=AI_BONUS_HOLD_UNTIL_SECONDS)
    ai = FootballAI(B, D.STANDARD, 3)
    before = sim.state
    copy_id = ai.choose_bonus_card(before)
    assert copy_id is not None and copy_id.endswith(card)
    after = sim.resolve_bonus_card(copy_id)
    assert after.match_events[-1].action is BONUS_CARD_CATALOG[card].action
    assert after.game_clock_seconds == before.game_clock_seconds - 10
    assert len(after.team_b_offense_deck.hand) == 3 + offense_extra
    assert len(after.team_b_defense_deck.hand) == len(before.team_b_defense_deck.hand) + defense_extra
    assert len(after.team_a_defense_deck.hand) == len(before.team_a_defense_deck.hand) - discards
    assert after.team_a_offense_deck == before.team_a_offense_deck


def test_a_rival_bonus_card_is_credited_to_the_rival() -> None:
    from src.ui.football_match_events import outcome

    sim = _rival_offense_state(["offensive_draw", "rb_run"], clock=AI_BONUS_HOLD_UNTIL_SECONDS)
    sim.resolve_bonus_card(FootballAI(B, D.STANDARD, 1).choose_bonus_card(sim.state))
    events = sim.state.match_events
    result = outcome(events[-1], events[-2], "Owls", "Herons")
    assert result.headline == "OFFENSIVE DRAW"
    assert result.detail.startswith("HERONS · +1 EXTRA PLAY") and "OWLS" not in result.detail


def test_the_ai_never_plays_challenge_or_bonus_cards_late_or_on_defense() -> None:
    ai = FootballAI(B, D.HARD, 3)
    assert ai.choose_bonus_card(_rival_offense_state(["rb_run"]).state) is None
    assert ai.choose_bonus_card(
        _rival_offense_state(["offensive_draw", "rb_run"], clock=10).state
    ) is None
    defending = FootballMatchSimulator(match(possession=A))
    assert ai.choose_bonus_card(defending.state) is None
    challenge = FootballCardCopy("a:challenge", "challenge")
    sim = _rival_offense_state(["rb_run"])
    with pytest.raises(ValueError):
        sim.resolve_bonus_card("missing")
    assert challenge.card_id not in {c.card_id for c in sim.state.team_b_offense_deck.hand}


def test_ai_play_choice_skips_bonus_cards_and_must_play_one_from_an_all_bonus_hand() -> None:
    ai = FootballAI(B, D.HARD, 3)
    sim = _rival_offense_state(["offensive_draw", "pa_pass"])
    assert ai._hand_plays(sim.state) == (OffensivePlayAction.PA_PASS,)
    sim = _rival_offense_state(["offensive_draw", "defensive_draw"])
    # Plan step 13: no fallback while a playable bonus card is in hand.
    with pytest.raises(ValueError, match="playable bonus card"):
        sim.resolve_offensive_play(OffensivePlayAction.RB_RUN)
    assert ai.choose_bonus_card(sim.state) == "b:bonus:0:offensive_draw"


def test_a_controller_rival_plays_its_bought_bonus_cards(monkeypatch) -> None:
    from src.engine import football_controller as controller_module

    real = controller_module.build_rival

    def with_draws(*args):
        rival = real(*args)
        extra = tuple(FootballCardCopy(f"ai:test:draw:{i}", "offensive_draw") for i in range(4))
        return replace(rival, offensive_deck=rival.offensive_deck + extra)

    monkeypatch.setattr(controller_module, "build_rival", with_draws)
    controller = new_controller(4)
    rng = random.Random(4)
    played = False
    for _ in range(3000):
        match_state = controller.state.match
        if match_state is not None and any(
            event.action is FootballBonusCardAction.OFFENSIVE_DRAW and event.possession is B
            for event in match_state.match_events
        ):
            played = True
            break
        if not step(controller, rng):
            break
    assert played


# -- Team B coach upgrades -----------------------------------------------------------------

def _effect(upgrade_id):
    return next(c.coach_upgrade_effect for c in COACH_UPGRADE_CATALOG if c.card_id == upgrade_id)


def test_team_b_coach_upgrades_change_its_own_plays() -> None:
    base = match(possession=B, current_drive_defensive_scheme=DefensiveSchemeAction.RB_RUN,
                 awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY)
    boosted = replace(base, team_b_coach_upgrades=(_effect("two_minute_drill"),))
    play = OffensivePlayAction.PA_PASS
    assert (calculate_match_play_estimate(boosted, play).yards_on_success
            > calculate_match_play_estimate(base, play).yards_on_success)
    defending = replace(base, possession=A)
    walled = replace(defending, team_b_coach_upgrades=(_effect("front_seven_film"),))
    assert (calculate_match_play_estimate(walled, play).yards_on_success
            < calculate_match_play_estimate(defending, play).yards_on_success)


# -- secret defense ------------------------------------------------------------------------

def test_a_rival_identity_defense_leaves_the_blind_estimate_independent_of_its_call() -> None:
    option = next(d.action for d in OFFENSIVE_PLAY_CATALOG.values() if d.family.value == "option")
    state = match(possession=A, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
                  current_drive_defensive_scheme=DefensiveSchemeAction.RB_RUN,
                  team_b_coach_upgrades=(_effect("identity_defense"),))
    yards = {
        calculate_blind_play_estimate(
            replace(state, current_drive_defensive_scheme=call), option).yards_on_success
        for call in (DefensiveSchemeAction.RB_RUN, DefensiveSchemeAction.DEEP_PASS)
    }
    assert len(yards) == 1


@pytest.mark.slow
def test_a_fully_shopped_rival_reveals_nothing(tmp_path) -> None:
    from test_football_perk_ui import _scenario, _select, _show, _texts
    from test_secret_defense import RUN_ONLY_SCHEMES, _assert_no_reveal
    from perk_helpers import ensure_in_hand, snap
    from src.ui.football_match_events import outcome, perk_log_text, shown_perk_effects
    from src.ui.football_tips import TIP_IDS

    # Not a Film-Room Backer's team: Film Study is public (it stops the first 3rd down
    # whatever the call), so its "STOPPED" callout is allowed and would trip the check.
    rival = next(rival for rival in (build_rival(seed, TEAM, 13, D.HARD) for seed in range(2, 12))
                 if not any(player.player_type_id == "transfer_lb_film_room_backer"
                            for player in rival.roster.players.values()))
    every_upgrade = tuple(c.coach_upgrade_effect for c in COACH_UPGRADE_CATALOG
                          if c.coach_upgrade_effect.kind is not FootballCoachUpgradeKind.BYE_WEEK)
    desktop, controller, sim = _scenario(
        tmp_path,
        team_a=roster("Test Owls"),
        team_b=rival.roster,
        team_b_coach_upgrades=every_upgrade,
        team_a_defense_deck=FootballDeckState(deck("ad", RUN_ONLY_SCHEMES, 0).owned),
    )
    desktop.run_screen.tips.seen.update(TIP_IDS)
    desktop.run_screen.tips.dismiss()
    _select(sim, "deep_pass")
    for card in ("deep_pass", "screen_pass", "rb_run"):
        ensure_in_hand(sim, A, card)
    _assert_no_reveal(_texts(_show(desktop)))
    for play in ("deep_pass", "screen_pass", "rb_run"):
        if sim.state.possession is not A or sim.state.status is not FootballMatchStatus.IN_PROGRESS:
            break
        snap(sim, play)
        _assert_no_reveal(_texts(_show(desktop)))
    events = sim.state.match_events
    log = []
    for index, event in enumerate(events):
        previous = events[index - 1] if index else None
        result = outcome(event, previous, "Test Owls", rival.roster.team_name)
        log += [result.headline, result.detail, perk_log_text(event),
                *shown_perk_effects(event, previous)]
    _assert_no_reveal(log)


# -- saves ---------------------------------------------------------------------------------

def test_the_run_records_its_rival_builder_and_rejects_unknown_ones() -> None:
    controller = new_controller(3)
    data = json.loads(json.dumps(controller.to_save_data()))
    assert data["rival_builder"] == RIVAL_BUILDER_VERSION == 1
    data["rival_builder"] = 2
    with pytest.raises(UnsupportedSave):
        FootballGameController.from_save_data(data)
    del data["rival_builder"]
    with pytest.raises(UnsupportedSave):
        FootballGameController.from_save_data(data)


def test_version_8_runs_migrate_to_the_shopping_builder() -> None:
    assert CURRENT_SCHEMA_VERSION == 15
    controller = new_controller(5)
    current = {"run": json.loads(json.dumps(controller.to_save_data()))}
    old = json.loads(json.dumps(current))
    del old["run"]["rival_builder"]
    assert migrate_payload(old, 8) == current


def test_a_save_just_before_the_match_builds_the_identical_rival() -> None:
    controller = new_controller(6)
    rng = random.Random(6)
    while controller.state.phase is not FootballRunPhase.PRE_MATCH_SHOP:
        assert step(controller, rng)
    restored = FootballGameController.from_save_data(
        json.loads(json.dumps(controller.to_save_data())))
    first, second = controller.finish_shop().match, restored.finish_shop().match
    assert first.team_b == second.team_b
    assert first.team_b_offense_deck.owned == second.team_b_offense_deck.owned
    assert first.team_b_coach_upgrades == second.team_b_coach_upgrades
    assert restored.to_save_data() == controller.to_save_data()


def test_a_mid_match_save_keeps_its_rival() -> None:
    controller = new_controller(7)
    rng = random.Random(7)
    while controller.state.match is None or len(controller.state.match.match_events) < 20:
        assert step(controller, rng)
    data = json.loads(json.dumps(controller.to_save_data()))
    restored = FootballGameController.from_save_data(data)
    assert restored.state.match.team_b == controller.state.match.team_b
    rng_a, rng_b = random.Random(1), random.Random(1)
    for _ in range(40):
        moved = step(controller, rng_a)
        assert step(restored, rng_b) == moved
        if not moved:
            break
    assert restored.to_save_data() == controller.to_save_data()


def test_the_ai_plays_at_most_one_bonus_card_per_snap() -> None:
    sim = _rival_offense_state(["opponent_discard", "offensive_draw", "rb_run"], clock=AI_BONUS_HOLD_UNTIL_SECONDS)
    ai = FootballAI(B, D.STANDARD, 3)
    sim.resolve_bonus_card(ai.choose_bonus_card(sim.state))
    # The Draw card is still in hand and playable, but not before this snap.
    assert any(c.card_id == "offensive_draw" for c in sim.state.team_b_offense_deck.hand)
    assert ai.choose_bonus_card(sim.state) is None
    sim.resolve_offensive_play(ai.choose_action(sim.state))
    if sim.state.possession is B and sim.state.awaited_action.value == "offensive_play":
        assert ai.choose_bonus_card(sim.state) is not None  # the next snap may play one


def test_the_ai_keeps_the_clock_when_trailing_late() -> None:
    from dataclasses import replace as _replace

    sim = _rival_offense_state(["offensive_draw", "rb_run"])
    ai = FootballAI(B, D.STANDARD, 3)
    late = _replace(sim.state, period=2, game_clock_seconds=100, team_a_score=7)
    assert ai.choose_bonus_card(late) is None
    assert ai.choose_bonus_card(_replace(late, team_a_score=0, team_b_score=7)) is not None


def test_the_ai_plays_a_discard_first_while_the_opponent_holds_a_call() -> None:
    from dataclasses import replace as _replace

    sim = _rival_offense_state(["offensive_draw", "opponent_discard", "rb_run"])
    ai = FootballAI(B, D.STANDARD, 3)
    assert ai.choose_bonus_card(sim.state).endswith("opponent_discard")
    empty = _replace(sim.state, team_a_defense_deck=_replace(
        sim.state.team_a_defense_deck, hand=(),
        discard_pile=sim.state.team_a_defense_deck.discard_pile + sim.state.team_a_defense_deck.hand))
    # With nothing to discard, Offensive Draw waits for its moment (3rd down here).
    assert ai.choose_bonus_card(empty) is None
    assert ai.choose_bonus_card(_replace(empty, down=3)).endswith("offensive_draw")


def test_each_bonus_copy_plays_twice_a_game_and_like_effects_diminish() -> None:
    from src.engine.football_ai_shop import _TeamValues, bonus_plays_per_game

    # Each copy is once per half: two plays a game when it is seen every half
    # (decks of 24 cards or fewer), fewer in a bigger deck.
    assert bonus_plays_per_game(0, 12) == 0.0
    assert bonus_plays_per_game(1, 12) == 2.0 and bonus_plays_per_game(2, 12) == 4.0
    assert bonus_plays_per_game(1, 48) == 1.0
    shop = FootballShop(draft_roster(random.Random(4), "Herons"), seed=4, deck_owner="ai:herons")
    values = _TeamValues(shop, D.STANDARD)

    discard = FootballBonusCardAction.OPPONENT_DISCARD
    first = values.bonus_value(discard)
    draw = values.bonus_value(FootballBonusCardAction.DEFENSIVE_DRAW)
    shop._offensive_deck = shop.offensive_deck + (FootballCardCopy("ai:herons:x", discard.value),)
    values.rescore()
    # A second discard card (any of the three) is worth half; a draw is untouched.
    # (The bar every bonus card gives goes to both teams, so it is not valued.)
    assert first > 0 and values.bonus_value(discard) == pytest.approx(first / 2)
    assert values.bonus_value(FootballBonusCardAction.DEFENSIVE_DRAW) == pytest.approx(draw)
    shop._offensive_deck = shop.offensive_deck + (
        FootballCardCopy("ai:herons:y", FootballBonusCardAction.DEFENSIVE_DRAW.value),)
    values.rescore()
    assert values.bonus_value(FootballBonusCardAction.DEFENSIVE_DRAW) == pytest.approx(draw / 2)
