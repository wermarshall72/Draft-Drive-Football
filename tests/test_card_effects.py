"""Plan step 22D: the easy card cycles (24 plays, 12 defense calls) and their effects."""

from __future__ import annotations

import copy
import json
import random
from collections import Counter
from dataclasses import replace
from math import ceil

import pygame
import pytest

from src.engine.football import (
    FootballCardCopy,
    FootballDeckState,
    FootballMatchState,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_card_effects import (
    SCHEME_KEYED_CARD_EFFECTS,
    effect_reading,
    play_clock_seconds,
    snap_situation,
)
from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    STARTING_DEFENSIVE_ACTIONS,
    STARTING_OFFENSIVE_ACTIONS,
)
from src.engine.football_enums import (
    DefensiveSchemeAction as D,
    FootballAwaitedAction,
    FootballCardEffect as E,
    FootballCardFamily,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction as P,
)
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
)
from src.engine.football_perk_context import scheme_keyed_card_effect
from src.engine.football_roster import FootballCoach, FootballPlayer, FootballRoster, FootballSpecialTeams
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import PLAYBOOK_CARD_RARITIES
from src.engine.football_shop_models import (
    FootballShopRarity as R,
)
from src.engine.football_simulator import FootballMatchSimulator

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
# Plan step 22D's six effects (22E's are in test_card_effects_medium.py).
EASY_EFFECTS = frozenset((E.LATER_DOWNS, E.TWO_MINUTE, E.RED_ZONE, E.COMEBACK,
                          E.STRONG_EARLY, E.THIRD_DOWN))
NEW_PLAYS = tuple(d for d in OFFENSIVE_PLAY_CATALOG.values() if d.effect in EASY_EFFECTS)
NEW_CALLS = tuple(d for d in DEFENSIVE_SCHEME_CATALOG.values() if d.effect in EASY_EFFECTS)

# (family, later downs, two-minute, red zone, comeback): each card's working name,
# which its id still spells. On screen it has its family's plain name (plan step 22H).
PLAY_NAMES = {
    FootballCardFamily.TOSS_RUN: ("Third-Down Toss", "Hurry-Up Sweep", "Goal-Line Pitch", "Comeback Sweep"),
    FootballCardFamily.OPTION: ("Short-Yardage Keeper", "Hurry-Up Option", "Goal-Line Option", "Rally Option"),
    FootballCardFamily.INSIDE_RUN: ("Fourth-Down Dive", "Hurry-Up Draw", "Goal-Line Plunge", "Rally Run"),
    FootballCardFamily.SCREEN_PASS: ("Third-Down Screen", "Hurry-Up Screen", "Red-Zone Screen", "Comeback Screen"),
    FootballCardFamily.PA_PASS: ("Third-Down Play-Action", "Hurry-Up Boot", "Red-Zone Play-Action",
                                 "Comeback Play-Action"),
    FootballCardFamily.DEEP_PASS: ("Third-and-Long Shot", "Two-Minute Bomb", "Fade Route", "Hail Mary"),
}
CALL_NAMES = {
    FootballCardFamily.TOSS_RUN: ("Opening Edge", "Third-Down Edge"),
    FootballCardFamily.OPTION: ("Opening Spy", "Third-Down Spy"),
    FootballCardFamily.INSIDE_RUN: ("Opening Front", "Short-Yardage Front"),
    FootballCardFamily.SCREEN_PASS: ("Opening Screen Jump", "Third-Down Screen Jump"),
    FootballCardFamily.PA_PASS: ("Opening Robber", "Third-Down Robber"),
    FootballCardFamily.DEEP_PASS: ("Opening Shell", "Third-and-Long Shell"),
}
PLAY_EFFECTS = (E.LATER_DOWNS, E.TWO_MINUTE, E.RED_ZONE, E.COMEBACK)
CALL_EFFECTS = (E.STRONG_EARLY, E.THIRD_DOWN)


def card_slug(name: str) -> str:
    return name.lower().replace("-", "_").replace(" ", "_")


def _play(name: str) -> P:
    return P(card_slug(name))


def _call(name: str) -> D:
    return D(card_slug(name))


def _roster(name: str, volatility: float = 0.2) -> FootballRoster:
    return FootballRoster(
        team_name=name,
        players={
            position: FootballPlayer(f"{name} {position.value}", position, 10.0, volatility, 1.0)
            for position in FootballPosition
        },
        coach=FootballCoach(f"{name} Coach"),
        special_teams=FootballSpecialTeams(),
    )


def _deck(prefix: str, card_ids) -> FootballDeckState:
    cards = tuple(FootballCardCopy(f"{prefix}:{card_id}", card_id) for card_id in card_ids)
    return FootballDeckState(cards, hand=cards)


def _state(**overrides) -> FootballMatchState:
    """Team A has the ball; every play and call (plain and special) in both teams' hands."""
    plays = tuple(OFFENSIVE_PLAY_CATALOG)
    calls = tuple(DEFENSIVE_SCHEME_CATALOG)
    values = dict(
        team_a=_roster("Home"), team_b=_roster("Away"), random_seed=5,
        team_a_score=0, team_b_score=0, possession=A, down=1, yards_to_go=10.0,
        offense_field_position=40.0, game_clock_seconds=600, period=1,
        awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        team_a_offense_deck=_deck("a:o", plays), team_a_defense_deck=_deck("a:d", calls),
        team_b_offense_deck=_deck("b:o", plays), team_b_defense_deck=_deck("b:d", calls),
    )
    values.update(overrides)
    return FootballMatchState(**values)


def _snap_ready(scheme: D = D.RB_RUN, **overrides) -> FootballMatchSimulator:
    """Team A to snap against ``scheme``, then the situation changed (``overrides``)."""
    sim = FootballMatchSimulator(_state())
    sim.select_defensive_scheme(scheme)
    sim.state = replace(sim.state, **overrides)
    return sim


def _try(state: FootballMatchState, team: FootballTeamSide = A) -> FootballMatchState:
    """``state`` as ``team``'s two-point try (from the 2)."""
    return replace(state, possession=team, down=1, yards_to_go=2.0, offense_field_position=98.0,
                   conversion_team=team, awaited_action=FootballAwaitedAction.CONVERSION)


def _at(sim: FootballMatchSimulator, **changes) -> FootballMatchState:
    """The simulator's snap-ready state with the situation changed (no new events)."""
    return replace(sim.state, **changes)


# -- the catalog ---------------------------------------------------------------------


def test_the_new_cards_are_the_named_cycles_with_new_stable_ids() -> None:
    assert len(NEW_PLAYS) == 24 and len(NEW_CALLS) == 12
    for family, names in PLAY_NAMES.items():
        cards = {d.effect: d.card_id for d in NEW_PLAYS if d.family is family}
        assert cards == dict(zip(PLAY_EFFECTS, map(card_slug, names)))
    for family, names in CALL_NAMES.items():
        cards = {d.effect: d.card_id for d in NEW_CALLS if d.family is family}
        assert cards == dict(zip(CALL_EFFECTS, map(card_slug, names)))
    assert P("toss_run") is P.TOSS_RUN and D("rb_run") is D.RB_RUN
    assert _play("Hail Mary").value == "hail_mary"
    assert _call("Opening Shell").value == "opening_shell"
    # Starting decks hold only plain cards.
    assert all(OFFENSIVE_PLAY_CATALOG[a.value].effect is None for a in STARTING_OFFENSIVE_ACTIONS)
    assert all(DEFENSIVE_SCHEME_CATALOG[a.value].effect is None for a in STARTING_DEFENSIVE_ACTIONS)


def test_each_new_play_uses_its_familys_plain_cards_yards_and_clock() -> None:
    for family in FootballCardFamily:
        commons = [d for d in OFFENSIVE_PLAY_CATALOG.values() if d.family is family and d.effect is None]
        yards = round(sum(d.base_yards for d in commons) / len(commons), 1)
        clock = int(sum(d.clock_seconds for d in commons) / len(commons) + 0.5)
        for definition in NEW_PLAYS:
            if definition.family is family:
                assert (definition.base_yards, definition.clock_seconds) == (yards, clock)


def test_new_cards_are_normal_cards_of_their_family() -> None:
    for definition in NEW_PLAYS:
        common = next(d for d in OFFENSIVE_PLAY_CATALOG.values()
                      if d.family is definition.family and d.effect is None)
        assert definition.contributors == common.contributors
    for definition in NEW_CALLS:
        common = next(d for d in DEFENSIVE_SCHEME_CATALOG.values()
                      if d.family is definition.family and d.effect is None)
        assert (definition.contributors, definition.counters) == (common.contributors, common.counters)


# -- the six effects -----------------------------------------------------------------


def _power_gain(play: P, scheme: D, state: FootballMatchState, *, conversion=False) -> tuple[float, float]:
    """(offense, defense) power the cards' effects add, against the same snap
    with effects left out."""
    with_effects = calculate_match_play_estimate(state, play, scheme=scheme, is_conversion=conversion)
    without = calculate_match_play_estimate(state, play, scheme=scheme, is_conversion=conversion,
                                            card_effects=False)
    return (with_effects.matchup.offense - without.matchup.offense,
            with_effects.matchup.defense - without.matchup.defense)


def test_later_downs_plays_are_weak_early_strong_late_and_unchanged_on_a_try() -> None:
    sim = _snap_ready()
    play = _play("Third-Down Toss")
    gains = {down: _power_gain(play, D.RB_RUN, _at(sim, down=down))[0] for down in (1, 2, 3, 4)}
    assert gains == {1: pytest.approx(-10.0), 2: pytest.approx(-10.0),
                     3: pytest.approx(10.0), 4: pytest.approx(10.0)}  # 2 players x 5
    assert _power_gain(play, D.RB_RUN, _try(sim.state), conversion=True)[0] == 0.0


def test_two_minute_plays_halve_the_clock_in_the_last_two_minutes_of_either_half() -> None:
    play = _play("Hurry-Up Boot")  # 30 s
    sim = _snap_ready()
    seconds = {
        (period, clock): play_clock_seconds(play, (), snap_situation(_at(sim, period=period,
                                                                          game_clock_seconds=clock)))
        for period in (1, 2, 3) for clock in (121, 120, 30)
    }
    assert seconds[(1, 121)] == seconds[(2, 121)] == 30
    assert seconds[(1, 120)] == seconds[(2, 30)] == 15
    assert seconds[(3, 120)] == 30  # not in overtime
    odd = _play("Hurry-Up Screen")  # 23 s -> 12, rounded up
    assert play_clock_seconds(odd, (), snap_situation(_at(sim, game_clock_seconds=100))) == ceil(23 / 2)
    # Resolution uses it: a completed snap at 1:40 runs 12 seconds.
    late = _snap_ready(game_clock_seconds=100)
    after = late.resolve_offensive_play(odd)
    result = after.match_events[-1].play_result
    if not result.incomplete:
        assert result.clock_seconds_used == 12


def test_red_zone_plays_steady_inside_the_twenty_and_wild_outside() -> None:
    play = _play("Goal-Line Plunge")
    sim = _snap_ready()

    def spread(position: float, conversion=False) -> float:
        state = _at(sim, offense_field_position=position)
        if conversion:
            state = _try(state)
        return calculate_match_play_estimate(
            state, play, scheme=D.SHORT_PASS, is_conversion=conversion).yardage_spread

    def plain(position: float) -> float:
        return calculate_match_play_estimate(
            _at(sim, offense_field_position=position), play, scheme=D.SHORT_PASS,
            card_effects=False).yardage_spread

    reading = {pos: effect_reading(E.RED_ZONE, snap_situation(_at(sim, offense_field_position=pos)))
               for pos in (79.9, 80.0)}
    assert reading[80.0].active and reading[80.0].volatility_scale == 0.5
    assert not reading[79.9].active and reading[79.9].volatility_scale == 1.25
    assert spread(80.0) < plain(80.0) and spread(79.0) > plain(79.0)
    # Tries are inside the 20.
    assert spread(98.0, True) < plain(98.0)


@pytest.mark.parametrize(("trailing", "power"), [(0, 0.0), (1, 2.0), (21, 42.0), (-7, 0.0)])
def test_comeback_plays_gain_a_point_of_power_per_point_behind(trailing, power) -> None:
    sim = _snap_ready()
    state = _at(sim, team_a_score=max(0, -trailing), team_b_score=max(0, trailing))
    assert _power_gain(_play("Hail Mary"), D.RB_RUN, state)[0] == pytest.approx(power)


def _rival_drive(scheme: D, snaps: int) -> FootballMatchSimulator:
    """Team B has the ball against Team A's ``scheme`` after ``snaps`` snaps."""
    sim = FootballMatchSimulator(_state(possession=B, offense_field_position=20.0))
    sim.select_defensive_scheme(scheme)
    sim.rng = random.Random(0)
    for _ in range(snaps):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=20.0)
        sim.resolve_offensive_play(P.RB_RUN)
        assert sim.state.possession is B
    return sim


def test_strong_early_calls_help_on_the_first_three_snaps_only() -> None:
    scheme = _call("Opening Front")
    gains = []
    for snaps in range(4):
        sim = _rival_drive(scheme, snaps)
        # A Toss Run, which an Inside Run call does not stop (a stop multiplies by 1.12).
        gains.append(_power_gain(P.TOSS_RUN, scheme, sim.state)[1])
    assert gains == [pytest.approx(6.0)] * 3 + [0.0]  # 2 players x 3, snaps 1-3
    sim = _rival_drive(scheme, 1)
    assert _power_gain(P.RB_RUN, scheme, _try(sim.state, B), conversion=True)[1] == 0.0


def test_third_down_calls_help_on_third_and_fourth_down_only() -> None:
    scheme = _call("Short-Yardage Front")
    sim = _rival_drive(scheme, 4)  # past strong early's snaps, nothing else changes
    gains = {down: _power_gain(P.TOSS_RUN, scheme, replace(sim.state, down=down))[1]
             for down in (1, 2, 3, 4)}
    assert gains == {1: 0.0, 2: 0.0, 3: pytest.approx(6.0), 4: pytest.approx(6.0)}
    assert _power_gain(P.RB_RUN, scheme, _try(sim.state, B), conversion=True)[1] == 0.0


# -- estimate = resolution, and the secret ----------------------------------------------


@pytest.mark.parametrize("name", ["Third-Down Toss", "Goal-Line Plunge", "Comeback Screen", "Hail Mary"])
def test_play_effects_are_in_the_blind_estimate_and_resolution_alike(name) -> None:
    """YDS LIVE (the blind estimate) includes the play's effect, and resolution
    uses the very same estimate (power, volatility) against the real call."""
    play = _play(name)
    sim = _snap_ready(down=3, offense_field_position=85.0)
    state = sim.state
    if OFFENSIVE_PLAY_CATALOG[play.value].effect is E.COMEBACK:
        state = replace(state, team_b_score=10)  # the snap is not resolved: no score event
    blind = calculate_blind_play_estimate(state, play)
    plain_blind = calculate_blind_play_estimate(state, play, card_effects=False)
    with_effect = [estimate for _weight, estimate in blind.components]
    without = [estimate for _weight, estimate in plain_blind.components]
    assert any(  # power (later downs, comeback) or volatility (red zone)
        (a.matchup.offense, a.yardage_spread) != (b.matchup.offense, b.yardage_spread)
        for a, b in zip(with_effect, without)
    )
    estimate = calculate_match_play_estimate(state, play)
    if state is sim.state:
        result = sim.resolve_offensive_play(play).match_events[-1].play_result
        assert (result.offense_power, result.defense_power) == pytest.approx(
            (estimate.matchup.offense, estimate.matchup.defense))
    # The blind component for the real call's family is the same estimate with
    # fresh defenders (they are fresh here).
    assert any(
        component.matchup.offense == pytest.approx(estimate.matchup.offense)
        and component.yardage_spread == pytest.approx(estimate.yardage_spread)
        for component in with_effect
    )


def test_the_rivals_new_call_never_changes_what_the_human_sees() -> None:
    """Team A's blind estimate (YDS LIVE) is the same whatever the rival's call is,
    a new call's effect never adds a perk activation (callout, Play Log, replay),
    and both effects are classed as revealing the call."""
    assert SCHEME_KEYED_CARD_EFFECTS >= frozenset(CALL_EFFECTS)  # 22E's calls too
    assert all(scheme_keyed_card_effect(effect) for effect in CALL_EFFECTS)
    assert not any(scheme_keyed_card_effect(effect) for effect in PLAY_EFFECTS)
    from src.ui.football_match_events import outcome, shown_activations

    shown = {}
    for scheme in (D.DEEP_PASS, _call("Opening Shell"), _call("Third-and-Long Shell")):
        sim = _snap_ready(scheme, down=3)  # both new calls' effects apply on this snap
        state = sim.state
        yards = {play: calculate_blind_play_estimate(state, play).expected_yards
                 for play in (P.DEEP_PASS, P.TOSS_RUN, _play("Third-and-Long Shot"))}
        after = sim.resolve_offensive_play(P.DEEP_PASS)
        event = after.match_events[-1]
        assert event.play_result.perk_activations == () and shown_activations(event) == ()
        text = " ".join((outcome(event, after.match_events[-2], "Owls", "Hawks").headline,
                         outcome(event, after.match_events[-2], "Owls", "Hawks").detail)).upper()
        assert DEFENSIVE_SCHEME_CATALOG[scheme.value].name.upper() not in text
        assert "1ST 3" not in text and "3RD & 4TH" not in text
        shown[scheme] = yards
    first = next(iter(shown.values()))
    assert all(values == first for values in shown.values())


def test_ai_offense_is_blind_to_the_humans_new_call() -> None:
    """The AI's blind estimate and its play choice ignore Team A's real call."""
    picks, yards = set(), set()
    for scheme in (D.RB_RUN, _call("Opening Front"), _call("Short-Yardage Front")):
        sim = FootballMatchSimulator(_state(possession=B))
        sim.select_defensive_scheme(scheme)
        sim.state = replace(sim.state, down=3)
        ai = FootballAI(B, FootballAIDifficulty.HARD, 3, "Rival")
        picks.add(ai.choose_action(sim.state))
        yards.add(round(calculate_blind_play_estimate(sim.state, P.RB_RUN).expected_yards, 9))
    assert len(picks) == 1 and len(yards) == 1


# -- the AI plays them ----------------------------------------------------------------


@pytest.mark.parametrize("difficulty", list(FootballAIDifficulty))
def test_the_ai_calls_a_later_downs_play_late_and_avoids_it_early(difficulty) -> None:
    hand = (P.TOSS_RUN.value, _play("Third-Down Toss").value)
    choices = {}
    for down in (1, 3):
        sim = FootballMatchSimulator(_state(possession=B, team_b_offense_deck=_deck("b:o", hand)))
        sim.select_defensive_scheme(D.DEEP_PASS)
        sim.state = replace(sim.state, down=down, yards_to_go=5.0)
        ai = FootballAI(B, difficulty, 1, "Rival")
        choices[down] = ai._choose_offensive_play(sim.state, (P.TOSS_RUN, _play("Third-Down Toss")))
    assert choices == {1: P.TOSS_RUN, 3: _play("Third-Down Toss")}


def test_standard_defense_prefers_a_strong_early_call_over_its_common_twin() -> None:
    sim = FootballMatchSimulator(_state(possession=B))
    ai = FootballAI(A, FootballAIDifficulty.STANDARD, 1, "Rival")
    pick = ai._choose_defensive_scheme(sim.state, (D.DEEP_PASS, _call("Opening Shell")))
    assert pick is _call("Opening Shell")
    pick = ai._choose_defensive_scheme(sim.state, (_call("Opening Shell"), D.DEEP_PASS))
    assert pick is _call("Opening Shell")


def test_ai_shopping_tells_a_good_buy_from_a_bad_one() -> None:
    from src.engine.football_ai_shop import _TeamValues

    from src.engine.football_ai_draft import draft_roster

    # A real draft (a 10-power test roster pins most yards at the -5 floor).
    shop = FootballShop(draft_roster(random.Random(3), "Rival"), seed=4, game_number=7)
    values = _TeamValues(shop, FootballAIDifficulty.STANDARD)
    assert values.scheme_value[_call("Opening Edge").value] > values.scheme_value[D.SHORT_PASS.value]
    assert values.scheme_value[_call("Third-Down Edge").value] > values.scheme_value[D.SHORT_PASS.value]
    assert values.scheme_value[_call("Opening Edge").value] > values.scheme_value[_call("Third-Down Edge").value]
    # Same base yards: comeback's power beats two-minute's clock; later downs costs
    # power off its downs.
    comeback, two_minute, later = (values.play_value[_play(name).value] for name in (
        "Comeback Sweep", "Hurry-Up Sweep", "Third-Down Toss"))
    assert comeback > two_minute > later


@pytest.mark.slow
def test_rivals_buy_and_play_the_new_cards() -> None:
    from src.engine.football_ai_shop import build_rival
    from tests.football_run_driver import seeds_first

    bought = Counter()
    for seed in seeds_first((1, 2), 6):
        rival = build_rival(seed, "antelopes", 13, FootballAIDifficulty.STANDARD)
        bought.update(card_id for _week, card_id in rival.purchases
                      if card_id.split(":")[-1] in {d.card_id for d in (*NEW_PLAYS, *NEW_CALLS)})
        if bought:
            break
    assert bought, "no rival bought a new card"


# -- the shop ------------------------------------------------------------------------


def test_new_card_rarities() -> None:
    rarity = {d.effect: PLAYBOOK_CARD_RARITIES[d.card_id] for d in (*NEW_PLAYS, *NEW_CALLS)}
    assert rarity == {E.LATER_DOWNS: R.UNCOMMON, E.RED_ZONE: R.UNCOMMON, E.STRONG_EARLY: R.UNCOMMON,
                      E.THIRD_DOWN: R.UNCOMMON, E.TWO_MINUTE: R.RARE, E.COMEBACK: R.RARE}
    assert Counter(PLAYBOOK_CARD_RARITIES[d.card_id] for d in (*NEW_PLAYS, *NEW_CALLS)) == {
        R.UNCOMMON: 24, R.RARE: 12}


# -- saves ---------------------------------------------------------------------------


def test_a_match_holding_the_new_cards_round_trips_and_continues_identically() -> None:
    """New ids need no save-format change: a run whose decks hold them saves,
    loads, and plays on exactly like the original."""
    from src.engine.football_controller import FootballGameController
    from src.persistence.migrations import CURRENT_SCHEMA_VERSION
    from tests.football_run_driver import new_controller, step

    assert CURRENT_SCHEMA_VERSION == 15
    controller = new_controller(3)
    rng = random.Random(3)
    while controller.state.match is None:
        assert step(controller, rng)
    match = controller.state.match
    extra = tuple(FootballCardCopy(f"human:offense:{d.card_id}:1", d.card_id) for d in NEW_PLAYS[:6])
    deck = match.team_a_offense_deck
    patched = replace(match, team_a_offense_deck=replace(deck, owned=deck.owned + extra,
                                                         draw_pile=deck.draw_pile + extra))
    controller._simulator.state = patched
    data = json.loads(json.dumps(controller.to_save_data()))
    assert any(d.card_id in json.dumps(data) for d in NEW_PLAYS[:6])
    restored = FootballGameController.from_save_data(copy.deepcopy(data))
    assert restored.to_save_data() == data
    first, second = random.Random(9), random.Random(9)
    for _ in range(80):
        more = step(controller, first)
        assert step(restored, second) is more
        if not more:
            break
    assert restored.to_save_data() == controller.to_save_data()


# -- card faces ----------------------------------------------------------------------


def test_tags_show_gold_when_the_effect_applies_and_dim_when_not() -> None:
    from src.ui.football_card_tags import OFF, ON, PLAIN, play_tag, plain_tag, scheme_tag

    sim = _snap_ready(down=3)
    late = OFFENSIVE_PLAY_CATALOG[_play("Third-Down Toss").value]
    comeback = OFFENSIVE_PLAY_CATALOG[_play("Rally Run").value]
    assert play_tag(late, sim.state).state == ON
    assert play_tag(late, _at(sim, down=1)).state == OFF
    assert play_tag(comeback, _at(sim, team_b_score=7)).text == "WHEN BEHIND +7"
    assert play_tag(comeback, sim.state) == play_tag(comeback, sim.state).__class__("WHEN BEHIND", OFF)
    assert plain_tag(late).state == PLAIN and plain_tag(OFFENSIVE_PLAY_CATALOG["toss_run"]) is None
    # Your own call while you defend: strong early is gold on the rival's first snap.
    rival = _rival_drive(_call("Opening Edge"), 0)
    assert scheme_tag(DEFENSIVE_SCHEME_CATALOG[_call("Opening Edge").value], rival.state).state == ON
    assert scheme_tag(DEFENSIVE_SCHEME_CATALOG[_call("Third-Down Edge").value], rival.state).state == OFF
    # While you have the ball your calls' tags are dim (it is not their snap).
    assert scheme_tag(DEFENSIVE_SCHEME_CATALOG[_call("Opening Edge").value], sim.state).state == OFF


def _tagged_faces():
    from src.ui.football_card_faces import play_face, scheme_face
    from src.ui.football_card_tags import ON, TAG_TEXT, CardTag

    for definition in (*NEW_PLAYS, *NEW_CALLS):
        texts = [TAG_TEXT[definition.effect]]
        if definition.effect is E.COMEBACK:
            texts.append("WHEN BEHIND +21")
        bars = {position: 4.0 for position in definition.contributors}
        for text in texts:
            tag = CardTag(text, ON)
            if definition in NEW_PLAYS:
                yield text, play_face(definition, cells=(("7", "EST YDS"), ("22s", "CLOCK")),
                                      bars=bars, tag=tag)
            else:
                yield text, scheme_face(definition, bars=bars, tag=tag)


def test_tagged_hand_shop_and_playbook_faces_are_whole() -> None:
    """Names, tags, and captions drawn whole (no cut text) at the real 1280x720 hand
    card widths, normal and selected, and on shop and Playbook cards."""
    from test_whole_text import (
        QUICK_WIDTHS,
        SHOP_SIZES,
        _assert_face_whole,
        _face_records,
        _hand_height,
        _whole,
    )
    from src.ui.football_card_faces import draw_shop_card, shop_face
    from src.ui.football_ui_kit import text_audit

    height = _hand_height()
    for text, face in _tagged_faces():
        for width in QUICK_WIDTHS:
            for border in (2, 4):
                rect = pygame.Rect(10, 10, width, height)
                records, _layout = _face_records(face, rect, border=border)
                _assert_face_whole("live" if face.cells else "scheme", face, records, rect)
                assert _whole(text) in _whole("".join(t for t, _r, _c in records)), (face.name, width)
    for definition in (*NEW_PLAYS, *NEW_CALLS):
        face = shop_face(definition)
        assert face.tag is not None
        for width, card_height, gap in SHOP_SIZES:
            rect = pygame.Rect(10, 10, width, card_height)
            surface = pygame.Surface((rect.right + 20, rect.bottom + 20))
            with text_audit() as records:
                draw_shop_card(surface, rect, face, edge=pygame.Color("white"), bottom_gap=gap)
            drawn = list(records)
            _assert_face_whole("shop", face, drawn, rect)
            assert _whole(face.tag.text) in _whole("".join(t for t, _r, _c in drawn))


def test_inspect_and_tooltip_explain_the_effect_in_one_sentence() -> None:
    from src.ui.football_card_tags import EFFECT_TEXT
    from src.ui.football_inspect import play_inspect, scheme_inspect

    for effect, sentence in EFFECT_TEXT.items():
        assert sentence.count(".") == 1 and sentence.endswith(".")
        for word in ("counter", "scheme"):
            assert word not in sentence.lower()
    content = play_inspect(OFFENSIVE_PLAY_CATALOG[_play("Hail Mary").value], R.RARE, 2)
    assert ("WHEN BEHIND", EFFECT_TEXT[E.COMEBACK]) in content.sections
    content = scheme_inspect(DEFENSIVE_SCHEME_CATALOG[_call("Opening Shell").value], R.UNCOMMON, 2)
    assert ("1ST 3 SNAPS", EFFECT_TEXT[E.STRONG_EARLY]) in content.sections
