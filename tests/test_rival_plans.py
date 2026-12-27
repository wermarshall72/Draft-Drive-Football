"""Rivals built around their head coaches (plan step 32, docs/rival-plans.md): the plans, how
well each difficulty follows them, and that nothing the human can see gives one away."""

from __future__ import annotations

import inspect
import json
import os
import random
from collections import Counter
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from perk_helpers import B, match, simulator
from src.engine import football_ai_plan_values, football_ai_shop, football_rival_plans
from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_ai import FootballAI
from src.engine.football_ai_draft import draft_roster
from src.engine.football_ai_plan_values import draft_perk_power, plan_deck
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import FootballRivalTeam, build_rival, rival_plans, rival_staff
from src.engine.football_ai_teams import AI_TEAM_CATALOG
from src.engine.football_coaches import (
    DEFENSIVE_POSITIONS,
    HEAD_COACHES,
    OFFENSIVE_POSITIONS,
    FootballCoachPair,
    coach_for_id,
)
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import FootballCardFamily as F, OffensivePlayAction
from src.engine.football_estimates import calculate_preview_play_estimate
from src.engine.football_player_catalog import PLAYER_PERKS
from src.engine.football_rival_plans import DEFENSE_PLANS, OFFENSE_PLANS, RIVAL_PLANS, RivalPlans
from src.engine.football_roster import FootballCoachAssignment
from src.engine.football_run_state import FootballRunPhase
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG
from src.ui import frame_clock
from tests import test_playtest_log as playtest_log
from tests.football_run_driver import new_controller, step
from tests.test_football_desktop import _new_desktop, _start_run, _surface

D = FootballAIDifficulty
ROOT = Path(__file__).resolve().parents[1]
PLANS = OFFENSE_PLANS + DEFENSE_PLANS
TEAM = AI_TEAM_CATALOG[3].team_id
shares_plan_rivals = pytest.mark.xdist_group("plan_rivals")


@lru_cache(maxsize=None)
def _rival(seed: int, difficulty: D, week: int = 11) -> FootballRivalTeam:
    return build_rival(seed, AI_TEAM_CATALOG[seed % len(AI_TEAM_CATALOG)].team_id, week, difficulty)


def _plans(seed: int) -> RivalPlans:
    return rival_plans(seed, AI_TEAM_CATALOG[seed % len(AI_TEAM_CATALOG)].team_id)


def _shares(rival: FootballRivalTeam, offense: bool) -> dict:
    deck, catalog = ((rival.offensive_deck, OFFENSIVE_PLAY_CATALOG) if offense
                     else (rival.defensive_deck, DEFENSIVE_SCHEME_CATALOG))
    families = [catalog[card.card_id].family for card in deck if card.card_id in catalog]
    return {family: families.count(family) / len(families) for family in F}


# -- the table ----------------------------------------------------------------------------

def test_every_head_coach_has_at_least_two_different_plans() -> None:
    assert {coach.kind for coach in HEAD_COACHES} == set(RIVAL_PLANS)
    assert len({plan.plan_id for plan in PLANS}) == len(PLANS)
    for plans in RIVAL_PLANS.values():
        assert len(plans) >= 2
        assert len({tuple(plan.plays.values()) for plan in plans}) == len(plans)


@pytest.mark.parametrize("plan", PLANS, ids=lambda plan: plan.plan_id)
def test_every_plan_names_real_things_of_its_own_side(plan) -> None:
    offense = plan in OFFENSE_PLANS
    assert sum(plan.plays.values()) == pytest.approx(1.0) and plan.leaders in (1, 2, 4)
    assert all(PLAYER_PERKS[perk].offense is offense for perk in plan.perks) and len(plan.perks) >= 2
    assert set(plan.coaches) <= {coach.card_id for coach in COACH_UPGRADE_CATALOG}
    catalog = OFFENSIVE_PLAY_CATALOG if offense else DEFENSIVE_SCHEME_CATALOG
    assert set(plan.cards) <= {card.effect for card in catalog.values()}
    # An offense that ran one play all game would be easy to stop.
    assert max(plan.plays.values()) <= (0.55 if offense else 0.70)


def test_a_defense_coach_the_human_can_see_never_says_what_the_defense_stops() -> None:
    for plans in (RIVAL_PLANS[plan.coach] for plan in DEFENSE_PLANS):
        favorites = [max(plan.plays, key=plan.plays.get) if len(set(plan.plays.values())) > 1 else None
                     for plan in plans]
        assert len(set(favorites)) == len(plans)


# -- picking one --------------------------------------------------------------------------

def test_plans_match_the_head_coaches_and_use_their_own_stream(monkeypatch) -> None:
    before = random.getstate()
    seen = Counter()
    for seed in range(200):
        plans, staff = rival_plans(seed, TEAM), rival_staff(seed, TEAM)
        assert (plans.offense.coach, plans.defense.coach) == (staff.offense.kind, staff.defense.kind)
        seen.update((plans.offense.plan_id, plans.defense.plan_id))
    assert random.getstate() == before and set(seen) == {plan.plan_id for plan in PLANS}
    parts = []
    real = football_ai_shop.stable_seed
    monkeypatch.setattr(football_ai_shop, "stable_seed", lambda *key: parts.append(key) or real(*key))
    rival_plans.__wrapped__(987, TEAM)
    assert (987, TEAM, "plans") in parts and len(parts) <= 2  # and its coaches', if not known yet


@pytest.mark.slow
def test_a_team_keeps_its_plans_all_run_and_at_every_difficulty(monkeypatch) -> None:
    asked = []
    real = rival_plans
    monkeypatch.setattr(football_ai_shop, "rival_plans", lambda *key: asked.append(real(*key)) or asked[-1])
    for difficulty in D:
        first = build_rival(8, TEAM, 5, difficulty)
        rematch = build_rival(8, TEAM, 13, difficulty)  # the playoffs
        assert rematch.purchases[:len(first.purchases)] == first.purchases
        assert build_rival(8, TEAM, 5, difficulty) == first
    assert len(asked) == 9 and len(set(map(id, asked))) == 1


# -- what a plan does to a team -------------------------------------------------------------

@pytest.mark.parametrize("difficulty", list(D))
def test_the_draft_prefers_perks_that_fit_but_still_takes_much_better_players(difficulty) -> None:
    fits = Counter()
    for plan in OFFENSE_PLANS:
        for seed in range(12):
            for name, style in (("plan", dict(perk_power=lambda position, perk: draft_perk_power(
                    plan, perk, difficulty) if position in OFFENSIVE_POSITIONS else 0.0, taste=4.0)), ("none", {})):
                team = draft_roster(random.Random(seed), "Herons", **style)
                fits[name] += sum(perk in plan.perks for position in OFFENSIVE_POSITIONS
                                  for perk in team.players[position].perks)
    assert fits["plan"] > 1.2 * fits["none"]
    # A perk is never worth more than an outstanding player.
    assert max(draft_perk_power(plan, perk, difficulty) for plan in PLANS for perk in PLAYER_PERKS
               if PLAYER_PERKS[perk].offense is (plan in OFFENSE_PLANS)) < 25


@pytest.mark.slow
@shares_plan_rivals
def test_each_plan_shapes_its_deck_perks_and_coaches(monkeypatch) -> None:
    """The same team and seeds, built toward each of a coach's plans."""
    for coach in ("run_heavy", "pass_heavy", "star_player", "same_call", "pass_wall"):
        plans = RIVAL_PLANS[coach_for_id(coach).kind]
        offense = plans[0] in OFFENSE_PLANS
        staff = FootballCoachPair(coach_for_id(coach if offense else "run_heavy"),
                                  coach_for_id("takeaways" if offense else coach))
        monkeypatch.setattr(football_ai_shop, "rival_staff", lambda *_: staff)
        for plan in plans[:2]:
            built = RivalPlans(plan, DEFENSE_PLANS[0]) if offense else RivalPlans(OFFENSE_PLANS[0], plan)
            monkeypatch.setattr(football_ai_shop, "rival_plans", lambda *_: built)
            rivals = [build_rival(seed, TEAM, 11, D.HARD) for seed in range(3)]
            shares = [_shares(rival, offense) for rival in rivals]
            mean = {family: sum(share[family] for share in shares) / 3 for family in F}
            # A starting deck has two of each play: every plan moves well away from it, its own way.
            closeness = {other.plan_id: sum(abs(mean[f] - other.plays[f]) for f in F) for other in plans}
            assert min(closeness, key=closeness.get) == plan.plan_id
            assert sum(abs(mean[f] - plan.plays[f]) for f in F) < 0.7 * sum(abs(0.25 - plan.plays[f]) for f in F)
            positions = OFFENSIVE_POSITIONS if offense else DEFENSIVE_POSITIONS
            assert sum(perk in plan.perks for rival in rivals for position in positions
                       for perk in rival.roster.players[position].perks) >= 3
            assert sum(effect.upgrade_id in plan.coaches for rival in rivals for effect in rival.coach_upgrades) >= 3


@pytest.mark.slow
@shares_plan_rivals
def test_hard_follows_its_plan_better_than_standard_and_standard_better_than_easy() -> None:
    off_plan, coaches = Counter(), Counter()
    seeds = range(24)
    for difficulty in D:
        for seed in seeds:
            rival, plans = _rival(seed, difficulty), _plans(seed)
            for plan, offense in ((plans.offense, True), (plans.defense, False)):
                shares = _shares(rival, offense)
                off_plan[difficulty] += sum(abs(shares[f] - plan.plays[f]) for f in F) / 2
                coaches[difficulty] += sum(e.upgrade_id in plan.coaches for e in rival.coach_upgrades)
    assert off_plan[D.HARD] < off_plan[D.STANDARD] < off_plan[D.EASY]
    assert coaches[D.HARD] > coaches[D.EASY] and coaches[D.STANDARD] > coaches[D.EASY]


@pytest.mark.slow
@shares_plan_rivals
def test_savers_save_and_easy_wastes_little() -> None:
    kept = {True: [], False: []}
    easy = []
    for seed in range(24):
        kept[bool(_plans(seed).offense.saved_ap)].append(_rival(seed, D.HARD).unspent_ap)
        easy.append(_rival(seed, D.EASY).unspent_ap)
    assert kept[True] and sum(kept[True]) / len(kept[True]) > 8 > 6 > sum(kept[False]) / len(kept[False])
    # Easy's leftovers were about 50 before, which War Chest and Moneybags could have paid for.
    assert sum(easy) / len(easy) < 10


def test_a_finished_plans_deck_has_its_plays_and_leaders() -> None:
    for plan in PLANS:
        positions = OFFENSIVE_POSITIONS if plan in OFFENSE_PLANS else DEFENSIVE_POSITIONS
        cards = plan_deck(plan, tuple(positions))
        for family in F:
            assert abs(sum(c.family is family for c in cards) / len(cards) - plan.plays[family]) < 0.1
        leads = Counter(card.lead for card in cards).most_common(plan.leaders)
        assert sum(count for _lead, count in leads) >= {1: 0.45, 2: 0.7, 4: 1.0}[plan.leaders] * len(cards)


def test_building_never_learns_anything_about_the_human() -> None:
    assert list(inspect.signature(build_rival).parameters) == ["ai_seed", "team_id", "game_number", "difficulty"]
    for module in (football_ai_plan_values, football_rival_plans):
        source = inspect.getsource(module)
        assert "FootballMatchState" not in source and "team_a" not in source and "recent_families" not in source


@pytest.mark.slow
def test_the_same_run_meets_the_same_rival_whatever_the_human_built() -> None:
    controller, rng = new_controller(5), random.Random(5)
    while controller.state.phase is not FootballRunPhase.PRE_MATCH_SHOP:
        assert step(controller, rng)
    other, rng = new_controller(5), random.Random(77)  # other draft picks and purchases
    while other.state.phase is not FootballRunPhase.PRE_MATCH_SHOP:
        assert step(other, rng)
    first, second = controller.finish_shop().match, other.finish_shop().match
    assert first.team_a != second.team_a
    assert (first.team_b, first.team_b_offense_deck.owned, first.team_b_defense_deck.owned) == (
        second.team_b, second.team_b_offense_deck.owned, second.team_b_defense_deck.owned)


# -- playing ------------------------------------------------------------------------------

def _hired(state, offense: str):
    return replace(state, team_b=replace(
        state.team_b, coach_assignment=FootballCoachAssignment(offense, "takeaways")))


def _offense_deck(ids, hand: int) -> FootballDeckState:
    cards = tuple(FootballCardCopy(f"b:{index}:{card}", card) for index, card in enumerate(ids))
    return FootballDeckState(cards, draw_pile=cards[hand:], hand=cards[:hand])


def test_same_play_and_star_player_set_up_their_next_snap() -> None:
    ids = ("short_pass_wr", "short_pass_wr", "inside_run_rb", "deep_pass_te")
    state = match(possession=B, team_b_offense_deck=_offense_deck(ids, 3))
    ai = FootballAI(B, D.STANDARD, 1)
    P = OffensivePlayAction
    for coach in ("same_play", "star_player"):
        hired = _hired(state, coach)
        assert ai._follow_up_yards(hired, P.SHORT_PASS_WR) > ai._follow_up_yards(hired, P.INSIDE_RUN_RB) > 0
    assert ai._follow_up_yards(_hired(state, "run_heavy"), P.SHORT_PASS_WR) == 0


# -- what the human must never see ----------------------------------------------------------

def test_only_building_a_rival_may_ask_for_its_plan() -> None:
    allowed = {"football_rival_plans.py", "football_ai_plan_values.py", "football_ai_shop.py"}
    for path in (ROOT / "src").rglob("*.py"):
        if path.name not in allowed:
            text = path.read_text(encoding="utf-8")
            assert "rival_plans" not in text and "RivalPlan" not in text, path
    assert not [name for name in FootballRivalTeam.__dataclass_fields__ if "plan" in name]


@pytest.mark.slow
def test_no_save_or_playtest_log_names_a_plan(tmp_path) -> None:
    desktop = playtest_log._desktop(tmp_path, playtest_log.FakeClock(), playtest=True)
    desktop.start_new_run(D.HARD)
    rng = random.Random(3)
    playtest_log._play_until(desktop, rng, playtest_log._mid_match)
    save = json.dumps(desktop.run_screen.controller.to_save_data())
    playtest_log._play_until(desktop, rng, playtest_log._in_second_shop)
    desktop.run_screen._quit_run()
    log = playtest_log._log_files(tmp_path)[0].read_text(encoding="utf-8")
    assert '"event": "match"' in log or '"event":"match"' in log
    for text in (save, log):
        assert "plan_id" not in text and "rival_plan" not in text
        assert not [plan.plan_id for plan in PLANS if f'"{plan.plan_id}"' in text]
    match_event = next(event for event in map(json.loads, log.splitlines()) if event["event"] == "match")
    assert set(match_event["teams"]["rival"]) == set(match_event["teams"]["human"])  # only the box score


def _preview(state, play: str):
    estimate = calculate_preview_play_estimate(state, OFFENSIVE_PLAY_CATALOG[play].action)
    return (estimate.expected_yards, estimate.first_down_probability(10.0), estimate.incomplete_probability,
            estimate.turnover_probability, estimate.loss_probability)


def test_my_cards_numbers_never_depend_on_the_defense_the_rival_built() -> None:
    """A deck almost all in on short passes used to lower my short pass's shown yards."""
    calls = {family: next(c for c, d in DEFENSIVE_SCHEME_CATALOG.items() if d.family is family and d.effect is None)
             for family in F}
    one_kind = tuple(c.coach_upgrade_effect for c in COACH_UPGRADE_CATALOG if c.card_id in (
        "run_stuffers", "run_blitz", "pass_blanket", "pass_rush", "identity_defense"))
    assert len(one_kind) == 5
    state = simulator(scheme="stop_deep_pass_s").state
    for play in ("inside_run_rb", "outside_run_rb", "short_pass_wr", "deep_pass_qb"):
        shown = set()
        for favorite in F:
            ids = [calls[favorite]] * 7 + [calls[family] for family in F]
            cards = tuple(FootballCardCopy(f"b:{index}", card) for index, card in enumerate(ids))
            for coaches in ((), one_kind):
                shown.add(_preview(replace(
                    state, team_b_defense_deck=FootballDeckState(cards, draw_pile=cards[2:], hand=cards[:2]),
                    team_b_coach_upgrades=coaches), play))
        assert len(shown) == 1


@pytest.mark.slow
def test_the_shop_looks_the_same_whatever_the_rivals_plans(tmp_path, monkeypatch) -> None:
    """Every frame of the shop, NEXT OPPONENT's hover box included, while its idle moments
    build the rival toward one plan or another."""
    from src.ui.football_shop_header import RIVAL_RECT

    now = [100_000]
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now[0])
    monkeypatch.setattr(frame_clock, "now", lambda: now[0])
    controller, rng = new_controller(1), random.Random(1)
    while controller.state.phase is not FootballRunPhase.PRE_MATCH_SHOP or controller.state.game_number < 3:
        assert step(controller, rng)
    coaches = rival_plans(*controller._rival_args()[:2])
    shown, built = [], []
    for index in (0, 1):
        plans = RivalPlans(RIVAL_PLANS[coaches.offense.coach][index], RIVAL_PLANS[coaches.defense.coach][index])
        monkeypatch.setattr(football_ai_shop, "rival_plans", lambda *_: plans)
        controller._prepared_rival = None
        now[0] = 100_000
        desktop = _new_desktop(tmp_path / str(index))
        _start_run(desktop)
        run = desktop.run_screen
        run.controller, run.state, run.buttons = controller, controller.state, []
        run._shop_view().inspect.clock = lambda: now[0]
        frames = []
        for at in ((2, 2), RIVAL_RECT.center):
            desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=at))
            for _ in range(6):
                controller.prepare_rival()
                surface = _surface()
                desktop.router.draw(surface)
                frames.append(pygame.image.tobytes(surface, "RGB"))
                now[0] += 1000
        shown.append(frames)
        built.append(controller._prepared_rival.finish())
    assert built[0] != built[1] and shown[0] == shown[1]


@pytest.mark.slow
def test_my_snap_looks_the_same_whatever_defense_the_rival_built(tmp_path, monkeypatch) -> None:
    """The choice, my card's hover box, the replay, and the Play Log, pixel for pixel."""
    from tests.test_secret_pictures import _a_human_snap, _frames

    controller, before, after, _count = _a_human_snap()
    calls = {family: next(c for c, d in DEFENSIVE_SCHEME_CATALOG.items() if d.family is family and d.effect is None)
             for family in F}
    coaches = {coach.card_id: coach.coach_upgrade_effect for coach in COACH_UPGRADE_CATALOG}

    def built(state, favorite, owned):
        old = state.match.team_b_defense_deck
        size = len(old.owned)
        ids = [calls[favorite]] * (size - 4) + [calls[family] for family in F]
        cards = tuple(FootballCardCopy(copy.copy_id, card) for copy, card in zip(old.owned, ids))
        hand = len(old.hand)
        return replace(state, match=replace(
            state.match, team_b_coach_upgrades=tuple(coaches[one] for one in owned),
            team_b_defense_deck=FootballDeckState(cards, draw_pile=cards[hand:], hand=cards[:hand])))

    shown = [
        _frames(tmp_path / str(index), monkeypatch, controller,
                *(built(state, favorite, owned) for state in (before, after)), chip=True)
        for index, (favorite, owned) in enumerate((
            (F.INSIDE_RUN, ("run_stuffers", "film_loop")), (F.SHORT_PASS, ("pass_blanket", "identity_defense"))))
    ]
    assert shown[0] == shown[1]
