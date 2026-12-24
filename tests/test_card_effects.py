"""Plan step 22D: the easy card cycles (24 plays, 12 defense calls) and their effects."""

from __future__ import annotations

import copy
import json
import random
from collections import Counter
from dataclasses import replace

import pytest

from src.engine.football import (
    FootballCardCopy,
    FootballDeckState,
    FootballMatchState,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_card_effects import (
    OUTSIDE_RED_ZONE_BIG_PLAY,
    RED_ZONE_BIG_PLAY,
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
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction as P,
    plain_call,
    plain_play,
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

PLAY_EFFECTS = (E.LATER_DOWNS, E.TWO_MINUTE, E.RED_ZONE, E.COMEBACK)
CALL_EFFECTS = (E.STRONG_EARLY, E.THIRD_DOWN)


def _roster(name: str, big_play: float = 0.06) -> FootballRoster:
    return FootballRoster(
        team_name=name,
        players={
            position: FootballPlayer(f"{name} {position.value}", position, 10.0, big_play, 1.0)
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


def _snap_ready(scheme: D = D.STOP_INSIDE_RUN_DL, **overrides) -> FootballMatchSimulator:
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


def test_every_play_and_call_has_each_of_these_versions_with_every_lead() -> None:
    assert len(NEW_PLAYS) == 4 * 4 * 4 and len(NEW_CALLS) == 4 * 4 * 2
    assert Counter(d.effect for d in NEW_PLAYS) == dict.fromkeys(PLAY_EFFECTS, 16)
    assert Counter(d.effect for d in NEW_CALLS) == dict.fromkeys(CALL_EFFECTS, 16)
    # Starting decks hold only plain cards.
    assert all(OFFENSIVE_PLAY_CATALOG[a.value].effect is None for a in STARTING_OFFENSIVE_ACTIONS)
    assert all(DEFENSIVE_SCHEME_CATALOG[a.value].effect is None for a in STARTING_DEFENSIVE_ACTIONS)


def test_a_special_card_is_its_plain_card_apart_from_its_effect() -> None:
    for definition in NEW_PLAYS:
        plain = OFFENSIVE_PLAY_CATALOG[plain_play(definition.action).value]
        assert plain.effect is None
        assert (definition.family, definition.lead, definition.name, definition.clock_seconds) == (
            plain.family, plain.lead, plain.name, plain.clock_seconds)
    for definition in NEW_CALLS:
        plain = DEFENSIVE_SCHEME_CATALOG[plain_call(definition.action).value]
        assert plain.effect is None
        assert (definition.family, definition.lead, definition.name) == (plain.family, plain.lead, plain.name)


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
    play = P.OUTSIDE_RUN_RB_LATER_DOWNS
    gains = {down: _power_gain(play, D.STOP_INSIDE_RUN_DL, _at(sim, down=down))[0] for down in (1, 2, 3, 4)}
    assert gains == {1: pytest.approx(-5.0), 2: pytest.approx(-5.0),
                     3: pytest.approx(5.0), 4: pytest.approx(5.0)}  # the lead only
    assert _power_gain(play, D.STOP_INSIDE_RUN_DL, _try(sim.state), conversion=True)[0] == 0.0


def test_two_minute_plays_halve_the_clock_in_the_last_two_minutes_of_either_half() -> None:
    play = P.DEEP_PASS_QB_TWO_MINUTE  # 28 s
    sim = _snap_ready()
    seconds = {
        (period, clock): play_clock_seconds(play, (), snap_situation(_at(sim, period=period,
                                                                          game_clock_seconds=clock)))
        for period in (1, 2, 3) for clock in (121, 120, 30)
    }
    assert seconds[(1, 121)] == seconds[(2, 121)] == 28
    assert seconds[(1, 120)] == seconds[(2, 30)] == 14
    assert seconds[(3, 120)] == 28  # not in overtime
    short = P.SHORT_PASS_RB_TWO_MINUTE  # 24 s
    assert play_clock_seconds(short, (), snap_situation(_at(sim, game_clock_seconds=100))) == 12
    # Resolution uses it: a completed snap at 1:40 runs 12 seconds.
    late = _snap_ready(game_clock_seconds=100)
    after = late.resolve_offensive_play(short)
    result = after.match_events[-1].play_result
    if not result.incomplete:
        assert result.clock_seconds_used == 12


def test_red_zone_plays_steady_inside_the_twenty_and_wild_outside() -> None:
    play = P.INSIDE_RUN_RB_RED_ZONE
    sim = _snap_ready()

    def chance(position: float, conversion=False) -> float:
        state = _at(sim, offense_field_position=position)
        if conversion:
            state = _try(state)
        return calculate_match_play_estimate(
            state, play, scheme=D.STOP_DEEP_PASS_CB, is_conversion=conversion).breakaway_probability

    def plain(position: float) -> float:
        return calculate_match_play_estimate(
            _at(sim, offense_field_position=position), play, scheme=D.STOP_DEEP_PASS_CB,
            card_effects=False).breakaway_probability

    reading = {pos: effect_reading(E.RED_ZONE, snap_situation(_at(sim, offense_field_position=pos)))
               for pos in (79.9, 80.0)}
    assert reading[80.0].active and reading[80.0].big_play == RED_ZONE_BIG_PLAY > 0
    assert not reading[79.9].active and reading[79.9].big_play == OUTSIDE_RED_ZONE_BIG_PLAY < 0
    assert chance(80.0) == pytest.approx(plain(80.0) + RED_ZONE_BIG_PLAY)
    assert chance(79.0) == pytest.approx(plain(79.0) + OUTSIDE_RED_ZONE_BIG_PLAY)
    assert chance(98.0, True) == pytest.approx(0.06)  # tries keep an average player's


@pytest.mark.parametrize(("trailing", "power"), [(0, 0.0), (1, 1.0), (21, 21.0), (-7, 0.0)])
def test_comeback_plays_gain_a_point_of_power_per_point_behind(trailing, power) -> None:
    sim = _snap_ready()
    state = _at(sim, team_a_score=max(0, -trailing), team_b_score=max(0, trailing))
    assert _power_gain(P.DEEP_PASS_QB_COMEBACK, D.STOP_INSIDE_RUN_DL, state)[0] == pytest.approx(power)


def _rival_drive(scheme: D, snaps: int) -> FootballMatchSimulator:
    """Team B has the ball against Team A's ``scheme`` after ``snaps`` snaps."""
    sim = FootballMatchSimulator(_state(possession=B, offense_field_position=20.0))
    sim.select_defensive_scheme(scheme)
    sim.rng = random.Random(0)
    for _ in range(snaps):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=20.0)
        sim.resolve_offensive_play(P.INSIDE_RUN_RB)
        assert sim.state.possession is B
    return sim


def test_strong_early_calls_help_on_the_first_three_snaps_only() -> None:
    scheme = D.STOP_INSIDE_RUN_DL_STRONG_EARLY
    gains = []
    for snaps in range(4):
        sim = _rival_drive(scheme, snaps)
        gains.append(_power_gain(P.OUTSIDE_RUN_QB, scheme, sim.state)[1])
    assert gains == [pytest.approx(3.0)] * 3 + [0.0]  # the lead, snaps 1-3
    sim = _rival_drive(scheme, 1)
    assert _power_gain(P.INSIDE_RUN_RB, scheme, _try(sim.state, B), conversion=True)[1] == 0.0


def test_third_down_calls_help_on_third_and_fourth_down_only() -> None:
    scheme = D.STOP_INSIDE_RUN_DL_THIRD_DOWN
    sim = _rival_drive(scheme, 4)  # past strong early's snaps, nothing else changes
    gains = {down: _power_gain(P.OUTSIDE_RUN_QB, scheme, replace(sim.state, down=down))[1]
             for down in (1, 2, 3, 4)}
    assert gains == {1: 0.0, 2: 0.0, 3: pytest.approx(3.0), 4: pytest.approx(3.0)}
    assert _power_gain(P.INSIDE_RUN_RB, scheme, _try(sim.state, B), conversion=True)[1] == 0.0


# -- estimate = resolution, and the secret ----------------------------------------------


@pytest.mark.parametrize("play", [
    P.OUTSIDE_RUN_RB_LATER_DOWNS, P.INSIDE_RUN_RB_RED_ZONE, P.SHORT_PASS_WR_COMEBACK, P.DEEP_PASS_QB_COMEBACK,
])
def test_play_effects_are_in_the_blind_estimate_and_resolution_alike(play) -> None:
    """YDS LIVE (the blind estimate) includes the play's effect, and resolution
    uses the very same estimate (power, Big Play) against the real call."""
    sim = _snap_ready(down=3, offense_field_position=85.0)
    state = sim.state
    if OFFENSIVE_PLAY_CATALOG[play.value].effect is E.COMEBACK:
        state = replace(state, team_b_score=10)  # the snap is not resolved: no score event
    blind = calculate_blind_play_estimate(state, play)
    plain_blind = calculate_blind_play_estimate(state, play, card_effects=False)
    with_effect = [estimate for _weight, estimate in blind.components]
    without = [estimate for _weight, estimate in plain_blind.components]
    assert any(  # power (later downs, comeback) or Big Play (red zone)
        (a.matchup.offense, a.breakaway_probability) != (b.matchup.offense, b.breakaway_probability)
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
        and component.breakaway_probability == pytest.approx(estimate.breakaway_probability)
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
    for scheme in (D.STOP_DEEP_PASS_S, D.STOP_DEEP_PASS_S_STRONG_EARLY, D.STOP_DEEP_PASS_S_THIRD_DOWN):
        sim = _snap_ready(scheme, down=3)  # both new calls' effects apply on this snap
        state = sim.state
        yards = {play: calculate_blind_play_estimate(state, play).expected_yards
                 for play in (P.DEEP_PASS_QB, P.OUTSIDE_RUN_QB, P.DEEP_PASS_QB_LATER_DOWNS)}
        after = sim.resolve_offensive_play(P.DEEP_PASS_QB)
        event = after.match_events[-1]
        assert event.play_result.perk_activations == () and shown_activations(event) == ()
        text = " ".join((outcome(event, after.match_events[-2], "Owls", "Hawks").headline,
                         outcome(event, after.match_events[-2], "Owls", "Hawks").detail)).upper()
        assert DEFENSIVE_SCHEME_CATALOG[scheme.value].name.upper() not in text
        assert "1ST 3" not in text and "3RD & 4TH" not in text
        shown[scheme] = yards
    first = next(iter(shown.values()))
    assert all(values == first for values in shown.values())


@pytest.mark.slow
def test_ai_offense_is_blind_to_the_humans_new_call() -> None:
    """The AI's blind estimate and its play choice ignore Team A's real call."""
    picks, yards = set(), set()
    for scheme in (D.STOP_INSIDE_RUN_DL, D.STOP_INSIDE_RUN_DL_STRONG_EARLY, D.STOP_INSIDE_RUN_DL_THIRD_DOWN):
        sim = FootballMatchSimulator(_state(possession=B))
        sim.select_defensive_scheme(scheme)
        sim.state = replace(sim.state, down=3)
        ai = FootballAI(B, FootballAIDifficulty.HARD, 3, "Rival")
        picks.add(ai.choose_action(sim.state))
        yards.add(round(calculate_blind_play_estimate(sim.state, P.INSIDE_RUN_RB).expected_yards, 9))
    assert len(picks) == 1 and len(yards) == 1


# -- the AI plays them ----------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize("difficulty", list(FootballAIDifficulty))
def test_the_ai_calls_a_later_downs_play_late_and_avoids_it_early(difficulty) -> None:
    """Every difficulty adds some noise, so this counts choices over seeded rivals."""
    late = P.OUTSIDE_RUN_RB_LATER_DOWNS
    hand = (P.OUTSIDE_RUN_RB.value, late.value)
    easy = difficulty is FootballAIDifficulty.EASY
    rivals = 400 if easy else 40
    picked = {}
    for down in (1, 3):
        sim = FootballMatchSimulator(_state(possession=B, team_b_offense_deck=_deck("b:o", hand)))
        sim.select_defensive_scheme(D.STOP_DEEP_PASS_S)
        sim.state = replace(sim.state, down=down, yards_to_go=5.0)
        picked[down] = sum(
            FootballAI(B, difficulty, seed, "Rival")._choose_offensive_play(
                sim.state, (P.OUTSIDE_RUN_RB, late)) is late
            for seed in range(rivals)
        )
    if easy:  # its scores carry the most noise, so it only leans
        assert picked[1] < 200 < picked[3] and picked[3] - picked[1] > 30
    else:
        assert picked == {1: 0, 3: 40}


def test_ai_shopping_tells_a_good_buy_from_a_bad_one() -> None:
    from src.engine.football_ai_shop import _TeamValues

    from src.engine.football_ai_draft import draft_roster

    # A real draft (a 10-power test roster pins most yards at the -5 floor).
    shop = FootballShop(draft_roster(random.Random(3), "Rival"), seed=4, game_number=7)
    values = _TeamValues(shop, FootballAIDifficulty.STANDARD)
    assert values.scheme_value[D.STOP_OUTSIDE_RUN_CB_STRONG_EARLY.value] > values.scheme_value[D.STOP_OUTSIDE_RUN_CB.value]
    assert values.scheme_value[D.STOP_OUTSIDE_RUN_CB_THIRD_DOWN.value] > values.scheme_value[D.STOP_OUTSIDE_RUN_CB.value]
    assert values.scheme_value[D.STOP_OUTSIDE_RUN_CB_STRONG_EARLY.value] > values.scheme_value[D.STOP_OUTSIDE_RUN_CB_THIRD_DOWN.value]
    # Same base yards: comeback's power beats two-minute's clock; later downs costs
    # power off its downs.
    comeback, two_minute, later = (values.play_value[play.value] for play in (
        P.OUTSIDE_RUN_WR_COMEBACK, P.OUTSIDE_RUN_WR_TWO_MINUTE, P.OUTSIDE_RUN_WR_LATER_DOWNS))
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
        R.UNCOMMON: 64, R.RARE: 32}


# -- saves ---------------------------------------------------------------------------


def test_a_match_holding_the_new_cards_round_trips_and_continues_identically() -> None:
    """New ids need no save-format change: a run whose decks hold them saves,
    loads, and plays on exactly like the original."""
    from src.engine.football_controller import FootballGameController
    from tests.football_run_driver import new_controller, step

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
    late = OFFENSIVE_PLAY_CATALOG[P.OUTSIDE_RUN_RB_LATER_DOWNS.value]
    comeback = OFFENSIVE_PLAY_CATALOG[P.INSIDE_RUN_RB_COMEBACK.value]
    assert play_tag(late, sim.state).state == ON
    assert play_tag(late, _at(sim, down=1)).state == OFF
    assert play_tag(comeback, _at(sim, team_b_score=7)).text == "WHEN BEHIND +7"
    assert play_tag(comeback, sim.state) == play_tag(comeback, sim.state).__class__("WHEN BEHIND", OFF, E.COMEBACK)
    assert plain_tag(late).state == PLAIN and plain_tag(OFFENSIVE_PLAY_CATALOG["outside_run_qb"]) is None
    # Your own call while you defend: strong early is gold on the rival's first snap.
    rival = _rival_drive(D.STOP_OUTSIDE_RUN_CB_STRONG_EARLY, 0)
    assert scheme_tag(DEFENSIVE_SCHEME_CATALOG[D.STOP_OUTSIDE_RUN_CB_STRONG_EARLY.value], rival.state).state == ON
    assert scheme_tag(DEFENSIVE_SCHEME_CATALOG[D.STOP_OUTSIDE_RUN_CB_THIRD_DOWN.value], rival.state).state == OFF
    # While you have the ball your calls' tags are dim (it is not their snap).
    assert scheme_tag(DEFENSIVE_SCHEME_CATALOG[D.STOP_OUTSIDE_RUN_CB_STRONG_EARLY.value], sim.state).state == OFF


def _tagged_faces():
    from src.ui.football_card_faces import play_face, scheme_face
    from src.ui.football_card_tags import ON, TAG_TEXT, CardTag

    for definition in (*NEW_PLAYS, *NEW_CALLS):
        counts = (0, 21) if definition.effect is E.COMEBACK else (0,)
        bars = {position: 4.0 for position in (definition.lead,)}
        for count in counts:
            tag = CardTag(TAG_TEXT[definition.effect], ON, definition.effect, count)
            if definition in NEW_PLAYS:
                yield count, play_face(definition, clock="22S", bars=bars, tag=tag, live=True)
            else:
                yield count, scheme_face(definition, bars=bars, tag=tag, live=True)


@pytest.mark.slow
def test_tagged_hand_shop_and_playbook_faces_are_whole() -> None:
    """Names, the variant with its count, and captions drawn whole at the real 1280x720
    hand card widths, normal and selected, and on shop and Playbook cards."""
    from test_whole_text import (
        QUICK_WIDTHS,
        SHOP_SIZES,
        _assert_face_whole,
        _hand_records,
    )
    from src.ui.football_card_faces import shop_face
    from test_whole_text import _shop_records

    for count, face in _tagged_faces():
        assert len(face.variants) == 1 and face.variants[0].active
        for width in QUICK_WIDTHS:
            for selected in (False, True):
                records, layout, rect = _hand_records(face, width, selected=selected)
                _assert_face_whole(face, records, layout, rect)
                texts = [text for text, _rect, _container in records]
                assert (f"+{count}" in texts) is bool(count), (face.name, width)
    for definition in (*NEW_PLAYS, *NEW_CALLS):
        face = shop_face(definition)
        assert len(face.variants) == 1 and not face.variants[0].active
        for size in SHOP_SIZES:
            records, layout, rect = _shop_records(face, size)
            _assert_face_whole(face, records, layout, rect)
            assert len(layout.variants) == 1


def test_inspect_and_tooltip_explain_the_effect_in_one_sentence() -> None:
    from src.ui.football_card_tags import EFFECT_TEXT
    from src.ui.football_card_boxes import card_boxes
    from src.ui.football_card_tags import plain_tag
    from src.ui.football_card_variants import card_variants

    for effect, sentence in EFFECT_TEXT.items():
        assert sentence.count(".") == 1 and sentence.endswith(".")
        for word in ("counter", "scheme"):
            assert word not in sentence.lower()
    for definition, title, effect in (
        (OFFENSIVE_PLAY_CATALOG[P.DEEP_PASS_QB_COMEBACK.value], "WHEN BEHIND", E.COMEBACK),
        (DEFENSIVE_SCHEME_CATALOG[D.STOP_DEEP_PASS_S_STRONG_EARLY.value], "1ST 3 SNAPS", E.STRONG_EARLY),
    ):
        _card, box = card_boxes(definition, card_variants(plain_tag(definition)))
        assert (box.title, box.lines) == (title, ((EFFECT_TEXT[effect], "text"),))
