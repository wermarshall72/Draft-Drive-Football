"""Plan step 22F's coach upgrades: Halftime Adjustments, Go-For-It Coach, Next Man Up,
Deep Rotation, Multiple Looks, Identity Offense and Identity Defense (and the two
removed ones)."""

from __future__ import annotations

import random
from dataclasses import replace
from pathlib import Path

import pytest

from perk_helpers import A, B, deck, simulator, snap, with_hand
from rival_cache import shares_week13_rivals, week13_rival
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import _TeamValues
from src.engine.football_coach_effects import (
    coach_play_yards,
    drive_families_run,
    halftime_power,
)
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballPosition,
    OffensivePlayAction,
)
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
)
from src.engine.football_fatigue import (
    FULL_BARS,
    MIN_POWER_KEPT,
    match_energy,
    player_power_kept,
    power_kept,
)
from src.engine.football_matchup import calculate_matchup_power
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG
from src.engine.football_shop_models import FootballShopRarity, FootballShopSection

CARDS = {card.card_id: card for card in COACH_UPGRADE_CATALOG}
NEW = ("halftime_adjustments", "go_for_it_coach", "next_man_up", "deep_rotation",
       "multiple_looks", "identity_offense", "identity_defense")
RB, QB, OL, WR = (FootballPosition.RB, FootballPosition.QB, FootballPosition.O_LINE,
                  FootballPosition.WR)
RUNS = ("toss_run", "read_option", "rb_run")
PASSES = ("screen_pass", "pa_pass", "deep_pass")


def _fx(*ids):
    return tuple(CARDS[i].coach_upgrade_effect for i in ids)


def _yards(state, play, side=None, **kwargs) -> float:
    return calculate_match_play_estimate(state, OffensivePlayAction(play), offense_side=side,
                                         **kwargs).yards_on_success


# -- the catalog -------------------------------------------------------------------------


def test_the_catalog_has_23_upgrades_without_the_two_removed() -> None:
    assert len(COACH_UPGRADE_CATALOG) == 23
    assert "huddle_up" not in CARDS and "pattern_match" not in CARDS
    assert all(i in CARDS for i in NEW)
    rarities = [card.rarity for card in COACH_UPGRADE_CATALOG]
    assert rarities.count(FootballShopRarity.UNCOMMON) == 9
    assert rarities.count(FootballShopRarity.RARE) == 13
    assert rarities.count(FootballShopRarity.VERY_RARE) == 1
    for card in COACH_UPGRADE_CATALOG:
        text = card.description.lower()
        assert "counter" not in text and "scheme" not in text


def test_the_shop_never_offers_the_removed_upgrades() -> None:
    from tests.test_football_coach_upgrades import _roster

    seen = set()
    for seed in range(6):
        shop = FootballShop(_roster("Shop"), seed, game_number=12)
        shop._remaining_ap = 99
        shop.unlock_slot(FootballShopSection.COACH_UPGRADES, 1)
        shop.unlock_slot(FootballShopSection.COACH_UPGRADES, 2)
        for _day in range(8):
            for slot in shop.state.section(FootballShopSection.COACH_UPGRADES).slots:
                if slot.card is not None:
                    seen.add(slot.card.card_id)
            shop.move_to_next_day()
    assert not seen & {"huddle_up", "pattern_match"}
    assert seen & set(NEW)


# -- Halftime Adjustments ----------------------------------------------------------------


def _at_halftime(a_score: int, b_score: int, owner=A):
    """A snap that ends the 1st half at ``a_score``-``b_score``; ``owner`` has the upgrade."""
    field = "team_a_coach_upgrades" if owner is A else "team_b_coach_upgrades"
    sim = simulator(team_a_score=a_score, team_b_score=b_score, game_clock_seconds=5,
                    **{field: _fx("halftime_adjustments")})
    state = snap(sim, "rb_run", yards=3)
    assert state.period == 2
    return state


@pytest.mark.parametrize(("a_score", "b_score", "on"), ((0, 7, True), (7, 7, False), (10, 7, False)))
def test_halftime_adjustments_turns_on_only_for_a_team_trailing_at_the_half(a_score, b_score, on) -> None:
    state = _at_halftime(a_score, b_score)
    assert halftime_power(state, A) == (5.0 if on else 0.0)
    assert halftime_power(state, B) == 0.0  # B doesn't own it


def test_halftime_adjustments_stays_on_after_taking_the_lead_and_into_overtime() -> None:
    state = _at_halftime(0, 7)
    ahead = replace(state, team_a_score=21)
    assert halftime_power(ahead, A) == 5.0
    assert halftime_power(replace(ahead, period=3, game_clock_seconds=240), A) == 5.0
    # Not in the 1st half, even when trailing.
    first_half = simulator(team_a_score=0, team_b_score=14,
                           team_a_coach_upgrades=_fx("halftime_adjustments")).state
    assert halftime_power(first_half, A) == 0.0


@pytest.mark.parametrize("owner_offense", (True, False))
def test_halftime_power_is_flat_per_player_before_energy_on_either_side(owner_offense) -> None:
    state = _at_halftime(0, 7)
    state = replace(state, possession=A if owner_offense else B,
                    awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
                    current_drive_defensive_scheme=DefensiveSchemeAction.DEEP_PASS)
    without = replace(state, team_a_coach_upgrades=())
    play = OffensivePlayAction.RB_RUN
    side = A if owner_offense else B
    on = calculate_match_play_estimate(state, play, offense_side=side).matchup
    off = calculate_match_play_estimate(without, play, offense_side=side).matchup
    offense, defense = (state.team_a, state.team_b) if owner_offense else (state.team_b, state.team_a)
    flat = dict(offense_card_power=5.0) if owner_offense else dict(defense_card_power=5.0)
    expected = calculate_matchup_power(offense, defense, play, DefensiveSchemeAction.DEEP_PASS, **flat)
    plain = calculate_matchup_power(offense, defense, play, DefensiveSchemeAction.DEEP_PASS)
    if owner_offense:
        assert on.offense - off.offense == pytest.approx(expected.offense - plain.offense)
        assert on.offense > off.offense and on.defense == off.defense
    else:
        assert on.defense - off.defense == pytest.approx(expected.defense - plain.defense)
        assert on.defense > off.defense and on.offense == off.offense


# -- Go-For-It Coach ---------------------------------------------------------------------


def _fourth(down=4, upgrades=("go_for_it_coach",), offense=A, **kwargs):
    """A drive in progress on ``down`` (and 2 to go)."""
    field = "team_a_coach_upgrades" if offense is A else "team_b_coach_upgrades"
    sim = simulator(offense=offense, **{field: _fx(*upgrades)}, **kwargs)
    if down == 4:  # the real flow: 4th down, then GO FOR IT
        sim.state = replace(sim.state, down=4, yards_to_go=2.0,
                            awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
        sim.resolve_fourth_down(FootballFourthDownAction.GO_FOR_IT)
    else:
        sim.state = replace(sim.state, down=down, yards_to_go=2.0)
    return sim


def test_go_for_it_adds_two_yards_on_fourth_down_only() -> None:
    for down in (1, 2, 3, 4):
        with_coach = _yards(_fourth(down).state, "rb_run")
        without = _yards(_fourth(down, ()).state, "rb_run")
        assert with_coach - without == pytest.approx(2.0 if down == 4 else 0.0)
    # Not on a try (a conversion), even from a 4th-down snapshot.
    state = _fourth().state
    assert coach_play_yards(state, OffensivePlayAction.RB_RUN, A, is_conversion=True) == 0.0


def test_go_for_it_resolution_matches_its_estimate_and_its_players_lose_no_bars() -> None:
    for upgrades in ((), ("go_for_it_coach",)):
        sim = _fourth(upgrades=upgrades)
        estimate = calculate_match_play_estimate(sim.state, OffensivePlayAction.RB_RUN)
        sim.rng.uniform = lambda low, high: (low + high) / 2
        state = sim.resolve_offensive_play(OffensivePlayAction.RB_RUN)
        result = state.match_events[-1].play_result
        assert result.yards_gained == pytest.approx(estimate.yards_on_success)
        energy = match_energy(state)
        lost = 0.0 if upgrades else 1.0
        assert energy[(A, RB)] == FULL_BARS - lost and energy[(A, OL)] == FULL_BARS - lost
        assert energy[(A, QB)] == FULL_BARS  # rests as usual
    # The rival's 4th-down play still costs its players (only the owner's are free).
    sim = _fourth(offense=B, upgrades=())
    sim.state = replace(sim.state, team_a_coach_upgrades=_fx("go_for_it_coach"))
    state = snap(sim, "rb_run", yards=3)
    assert match_energy(state)[(B, RB)] == FULL_BARS - 1


def test_go_for_it_leaves_punts_and_field_goals_unchanged() -> None:
    """Same rolls, same kick result, with or without the upgrade."""
    for kick in (FootballFourthDownAction.PUNT, FootballFourthDownAction.FIELD_GOAL):
        results = []
        for upgrades in ((), ("go_for_it_coach",)):
            sim = _fourth(down=3, upgrades=upgrades, offense_field_position=70.0)
            sim.state = replace(sim.state, down=4,
                                awaited_action=FootballAwaitedAction.FOURTH_DOWN_DECISION)
            sim.rng = random.Random(5)
            after = sim.resolve_fourth_down(kick)
            event = after.match_events[-1]
            results.append((event.points_scored, event.gross_yards, after.offense_field_position,
                            dict(match_energy(after))))
        assert results[0] == results[1]


def test_go_for_it_rebuilt_energy_survives_a_restore() -> None:
    from src.engine.football_match_save import match_state_from_save_data, match_state_to_save_data

    sim = _fourth()
    state = snap(sim, "rb_run", yards=3)
    restored = match_state_from_save_data(match_state_to_save_data(state))
    assert dict(match_energy(restored)) == dict(match_energy(state))


# -- Next Man Up / Deep Rotation ----------------------------------------------------------


def test_power_floor_keeps_the_higher_of_floor_and_stamina() -> None:
    assert power_kept(1.0, 0.0) == pytest.approx(MIN_POWER_KEPT)
    assert power_kept(1.0, 0.0, 0.75) == pytest.approx(0.75)
    assert power_kept(2.0, 0.5, 0.75) == pytest.approx(0.75)  # 0.5 without
    assert power_kept(1.0, 0.9, 0.75) == pytest.approx(0.85)  # stamina already higher
    assert power_kept(4.0, 0.0, 0.75) == 1.0


@pytest.mark.parametrize(("upgrade", "offense"), (("next_man_up", True), ("deep_rotation", False)))
def test_the_floor_applies_to_its_own_side_only_with_and_without_a_stamina_upgrade(upgrade, offense) -> None:
    sim = simulator(scheme=None, offense_field_position=10.0)
    with_hand(sim, B, ["short_pass"], offensive=False)  # ¼ bar a snap for its defenders
    sim.select_defensive_scheme(DefensiveSchemeAction("short_pass"))
    for _ in range(7):
        snap(sim, "rb_run", yards=11)  # RB and O-line at 1 bar, the call's defenders at 2¼
    stamina_upgrade = "fourth_quarter_conditioning" if offense else "iron_lungs"
    base = sim.state
    defender = DEFENSIVE_SCHEME_CATALOG["short_pass"].contributors[0]
    tired = (A, RB) if offense else (B, defender)
    assert match_energy(base)[tired] < 2.5
    other = (B, defender) if offense else (A, RB)
    for extra in ((), (stamina_upgrade,)):
        plain = replace(base, team_a_coach_upgrades=_fx(*extra) if offense else (),
                        team_b_coach_upgrades=() if offense else _fx(*extra))
        floored = replace(base, team_a_coach_upgrades=_fx(upgrade, *extra) if offense else (),
                          team_b_coach_upgrades=() if offense else _fx(upgrade, *extra))
        kept = player_power_kept(plain, *tired)
        assert player_power_kept(floored, *tired) == pytest.approx(max(0.75, kept))
        assert player_power_kept(floored, *other) == player_power_kept(plain, *other)
    # In the matchup: the floor lifts the tired side's power, nothing else.
    play = OffensivePlayAction.RB_RUN
    plain_est = calculate_match_play_estimate(base, play)
    floor_fx = dict(team_a_coach_upgrades=_fx(upgrade)) if offense else dict(team_b_coach_upgrades=_fx(upgrade))
    floored_est = calculate_match_play_estimate(replace(base, **floor_fx), play)
    if offense:
        assert floored_est.matchup.offense > plain_est.matchup.offense
        assert floored_est.matchup.defense == plain_est.matchup.defense
    else:
        assert floored_est.matchup.defense > plain_est.matchup.defense
        assert floored_est.matchup.offense == plain_est.matchup.offense


# -- Multiple Looks ----------------------------------------------------------------------


def _looks(**kwargs):
    return simulator(team_a_coach_upgrades=_fx("multiple_looks"), **kwargs)


def _looks_bonus(state, play="rb_run", **kwargs) -> float:
    return coach_play_yards(state, OffensivePlayAction(play), A, **kwargs)


def test_multiple_looks_counts_distinct_families_this_drive_and_caps_at_five() -> None:
    sim = _looks(offense_field_position=10.0)
    assert _looks_bonus(sim.state) == 0.0
    expected = []
    for play in ("rb_run", "rb_run", "toss_run", "deep_pass", "read_option", "screen_pass", "pa_pass",
                 "rb_run"):
        snap(sim, play, yards=11)  # always a first down, never a touchdown
        expected.append(min(5.0, drive_families_run(sim.state, A)))
        assert _looks_bonus(sim.state) == expected[-1]
    assert expected == [1, 1, 2, 3, 4, 5, 5, 5]
    assert drive_families_run(sim.state, A) == 6
    # In the estimate and the resolution alike.
    without = replace(sim.state, team_a_coach_upgrades=())
    assert _yards(sim.state, "rb_run") - _yards(without, "rb_run") == pytest.approx(5.0)


def test_multiple_looks_resets_each_drive_and_skips_overturned_snaps_and_tries() -> None:
    sim = _looks()
    snap(sim, "rb_run", yards=3)
    snap(sim, "deep_pass", yards=4)
    assert _looks_bonus(sim.state) == 2.0
    with_hand(sim, A, ["challenge"])
    copy_id = next(c.copy_id for c in sim.state.team_a_offense_deck.hand if c.card_id == "challenge")
    sim.resolve_bonus_card(copy_id)  # overturns the deep pass
    assert sim.state.match_events[-1].reverses_event_sequences
    assert _looks_bonus(sim.state) == 1.0
    # A touchdown, then a two-point try: the try gets the drive's bonus but adds no family.
    sim = _looks(offense_field_position=90.0)
    snap(sim, "rb_run", yards=3)
    snap(sim, "rb_run", yards=15)  # touchdown
    assert sim.state.awaited_action is FootballAwaitedAction.CONVERSION
    assert _looks_bonus(sim.state, "deep_pass", is_conversion=True) == 1.0
    sim.rng.uniform = lambda low, high: (low + high) / 2
    sim.resolve_conversion(FootballConversionAction.TWO_POINT, OffensivePlayAction.DEEP_PASS)
    assert drive_families_run(sim.state, A) <= 1
    # A new drive starts at 0.
    sim = _looks()
    snap(sim, "rb_run", yards=3)
    sim.state = replace(sim.state, awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
                        down=1, yards_to_go=10.0, current_drive_defensive_scheme=None)
    sim.select_defensive_scheme(DefensiveSchemeAction.RB_RUN)
    assert _looks_bonus(sim.state) == 0.0


# -- Identity Offense / Defense ----------------------------------------------------------


def _decks(runs: int, passes: int, prefix: str):
    cards = [RUNS[i % 3] for i in range(runs)] + [PASSES[i % 3] for i in range(passes)]
    return deck(prefix, cards + ["breather", "challenge"], 3)


def _identity_state(off_runs, off_passes, def_runs=0, def_passes=0):
    from perk_helpers import full_decks, match

    calls_run = ("rb_run",) * def_runs  # an RB Run call stops Inside Run
    calls_pass = ("deep_pass",) * def_passes
    b = full_decks("b")
    b["defense"] = deck("b:d", calls_run + calls_pass or ("short_pass",), 2)
    a = full_decks("a")
    a["offense"] = _decks(off_runs, off_passes, "a:o")
    return match(a_decks=a, b_decks=b, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
                 current_drive_defensive_scheme=DefensiveSchemeAction.SHORT_PASS,
                 team_a_coach_upgrades=_fx("identity_offense"),
                 team_b_coach_upgrades=_fx("identity_defense"))


@pytest.mark.parametrize(("runs", "passes", "run_bonus", "pass_bonus"), (
    (5, 5, 0, 0), (6, 5, 2, 0), (5, 6, 0, 2), (6, 6, 2, 2), (3, 3, 0, 0),
))
def test_identity_offense_switches_on_at_six_copies_of_a_kind(runs, passes, run_bonus, pass_bonus) -> None:
    state = _identity_state(runs, passes)  # no Identity Defense half on (0 calls)
    for play, bonus in (("rb_run", run_bonus), ("toss_run", run_bonus), ("read_option", run_bonus),
                        ("screen_pass", pass_bonus), ("pa_pass", pass_bonus), ("deep_pass", pass_bonus)):
        assert coach_play_yards(state, OffensivePlayAction(play), A) == bonus
        assert coach_play_yards(state, OffensivePlayAction(play), A, is_conversion=True) == bonus


@pytest.mark.parametrize(("runs", "passes", "run_cut", "pass_cut"), (
    (5, 5, 0, 0), (6, 5, 2, 0), (5, 6, 0, 2), (6, 6, 2, 2),
))
def test_identity_defense_switches_on_at_six_calls_and_ignores_the_current_call(
        runs, passes, run_cut, pass_cut) -> None:
    state = replace(_identity_state(3, 3, runs, passes), team_a_coach_upgrades=())
    for call in (DefensiveSchemeAction.SHORT_PASS, DefensiveSchemeAction.RB_RUN,
                 DefensiveSchemeAction.DEEP_PASS):
        current = replace(state, current_drive_defensive_scheme=call)
        assert coach_play_yards(current, OffensivePlayAction.RB_RUN, A) == -run_cut
        assert coach_play_yards(current, OffensivePlayAction.DEEP_PASS, A) == -pass_cut


def test_identity_counts_every_owned_copy_not_the_hand() -> None:
    state = _identity_state(6, 0)
    deck_state = state.team_a_offense_deck
    moved = replace(deck_state, hand=(), draw_pile=(), discard_pile=deck_state.owned)
    assert coach_play_yards(replace(state, team_a_offense_deck=moved), OffensivePlayAction.RB_RUN, A) == 2


# -- estimates, secrecy, and resolution --------------------------------------------------


def _everything_state():
    state = _identity_state(6, 6, 6, 6)
    every = _fx(*NEW)
    return replace(state, team_a_coach_upgrades=every, team_b_coach_upgrades=every, down=4,
                   yards_to_go=3.0)


def test_the_blind_estimate_includes_them_and_never_depends_on_the_call() -> None:
    state = _everything_state()
    for play in OffensivePlayAction:
        if play.value not in RUNS + PASSES:
            continue
        values = {
            round(calculate_blind_play_estimate(
                replace(state, current_drive_defensive_scheme=call), play).expected_yards, 9)
            for call in (DefensiveSchemeAction.RB_RUN, DefensiveSchemeAction.DEEP_PASS,
                         DefensiveSchemeAction.SHORT_PASS)
        }
        assert len(values) == 1, play
    # Every blind component carries the same coach yards as the real-call estimate
    # for that call: 4th down +2, Identity Offense +2, Identity Defense -2.
    play = OffensivePlayAction.RB_RUN
    assert coach_play_yards(state, play, A) == 2.0
    plain = replace(state, team_a_coach_upgrades=(), team_b_coach_upgrades=())
    blind = calculate_blind_play_estimate(state, play)
    blind_plain = calculate_blind_play_estimate(plain, play)
    for (_w, component), (_p, base) in zip(blind.components, blind_plain.components):
        assert component.yards_on_success - base.yards_on_success == pytest.approx(2.0)
    real = calculate_match_play_estimate(state, play)
    real_plain = calculate_match_play_estimate(plain, play)
    assert real.yards_on_success - real_plain.yards_on_success == pytest.approx(2.0)


def test_resolution_uses_the_same_coach_yards_as_the_estimate() -> None:
    sim = simulator(team_a_coach_upgrades=_fx("go_for_it_coach", "multiple_looks"))
    snap(sim, "toss_run", yards=2)
    sim.state = replace(sim.state, down=4)
    estimate = calculate_match_play_estimate(sim.state, OffensivePlayAction.RB_RUN)
    sim.rng.uniform = lambda low, high: (low + high) / 2
    result = sim.resolve_offensive_play(OffensivePlayAction.RB_RUN).match_events[-1].play_result
    assert result.yards_gained == pytest.approx(estimate.yards_on_success)


def test_no_new_code_reads_the_opposing_call() -> None:
    root = Path(__file__).resolve().parents[1] / "src" / "engine"
    assert "current_drive_defensive_scheme" not in (root / "football_coach_effects.py").read_text()
    assert "current_drive_defensive_scheme" not in (root / "football_fatigue.py").read_text()


# -- rivals buy them ---------------------------------------------------------------------


def _values(offense_ids, defense_ids, difficulty=FootballAIDifficulty.HARD):
    from src.engine.football import FootballCardCopy
    from tests.test_football_coach_upgrades import _roster

    shop = FootballShop(_roster("Rival", stamina=0.3), 3, game_number=6)
    shop._offensive_deck = tuple(FootballCardCopy(f"o{i}", c) for i, c in enumerate(offense_ids))
    shop._defensive_deck = tuple(FootballCardCopy(f"d{i}", c) for i, c in enumerate(defense_ids))
    return _TeamValues(shop, difficulty)


def test_rival_values_tell_a_good_buy_from_a_bad_one() -> None:
    balanced = _values(RUNS + PASSES, ("rb_run", "deep_pass") * 3)
    run_heavy = _values(RUNS * 2 + PASSES, ("rb_run",) * 6 + ("deep_pass",))
    one_family = _values(("rb_run",) * 8, ("rb_run",) * 6)
    value = lambda values, i: values.coach_value(CARDS[i].coach_upgrade_effect)  # noqa: E731
    assert value(balanced, "identity_offense") == 0.0
    assert value(run_heavy, "identity_offense") > 0.0
    assert value(balanced, "identity_defense") == 0.0
    assert value(run_heavy, "identity_defense") > 0.0
    assert value(balanced, "multiple_looks") > value(one_family, "multiple_looks") > 0.0
    for upgrade in ("halftime_adjustments", "go_for_it_coach", "next_man_up", "deep_rotation"):
        assert value(balanced, upgrade) > 0.0
    # A fresh-legged roster gains nothing from the power floor.
    fresh = _values(RUNS + PASSES, ("rb_run",) * 6)
    from tests.test_football_coach_upgrades import _roster

    fresh.roster = _roster("Iron", stamina=1.0)
    assert value(fresh, "next_man_up") == 0.0


@shares_week13_rivals
@pytest.mark.slow
def test_rivals_buy_the_new_upgrades_in_their_simulated_shopping() -> None:
    from src.engine.football_ai_teams import AI_TEAM_CATALOG

    bought: dict[str, int] = {}
    for difficulty in (FootballAIDifficulty.STANDARD, FootballAIDifficulty.HARD):
        for seed in range(4):
            rival = week13_rival(seed, AI_TEAM_CATALOG[seed].team_id, difficulty)
            for effect in rival.coach_upgrades:
                bought[effect.upgrade_id] = bought.get(effect.upgrade_id, 0) + 1
            assert not {"huddle_up", "pattern_match"} & set(bought)
    assert set(bought) & set(NEW), bought
