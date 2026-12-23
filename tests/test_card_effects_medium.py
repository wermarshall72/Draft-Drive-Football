"""Plan step 22E: the medium card cycles (6 Grows plays, 24 defense calls) and their
effects, rebuilt from match events like energy (nothing saved)."""

from __future__ import annotations

import copy
import json
import random
from collections import Counter
from dataclasses import replace

import pygame
import pytest

from src.engine.football import FootballCardCopy, FootballDeckState, FootballMatchStatus
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty, expected_call_effect_power
from src.engine.football_card_effects import SCHEME_KEYED_CARD_EFFECTS, hand_play_copy, snap_situation
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DefensiveSchemeAction as D,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCardEffect as E,
    FootballCardFamily,
    FootballConversionAction,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction as P,
)
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
)
from src.engine.football_fatigue import team_energy
from src.engine.football_perk_context import scheme_keyed_card_effect
from src.engine.football_shop import FootballShop
from src.engine.football_shop_catalog import PLAYBOOK_CARD_RARITIES
from src.engine.football_shop_models import FootballShopRarity as R
from src.engine.football_simulator import FootballMatchSimulator
from tests.test_card_effects import _deck, _power_gain, _state, _try, card_slug

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
MEDIUM = (E.GROWS, E.PUNISHES_REPEATS, E.STAYS_UP, E.FIRST_DOWNS, E.TIRES)
CALL_EFFECTS = (E.PUNISHES_REPEATS, E.STAYS_UP, E.FIRST_DOWNS, E.TIRES)
NEW_PLAYS = tuple(d for d in OFFENSIVE_PLAY_CATALOG.values() if d.effect in MEDIUM)
NEW_CALLS = tuple(d for d in DEFENSIVE_SCHEME_CATALOG.values() if d.effect in MEDIUM)

# Working names, which the ids still spell (``card_slug``); on screen each card has its
# family's plain name (plan step 22H).
PLAY_NAMES = {
    FootballCardFamily.TOSS_RUN: "Staple Toss",
    FootballCardFamily.OPTION: "Staple Option",
    FootballCardFamily.INSIDE_RUN: "Staple Dive",
    FootballCardFamily.SCREEN_PASS: "Staple Screen",
    FootballCardFamily.PA_PASS: "Staple Play Fake",
    FootballCardFamily.DEEP_PASS: "Staple Shot",
}
CALL_WORDS = {
    FootballCardFamily.TOSS_RUN: "Edge", FootballCardFamily.OPTION: "Spy",
    FootballCardFamily.INSIDE_RUN: "Front", FootballCardFamily.SCREEN_PASS: "Screen",
    FootballCardFamily.PA_PASS: "Robber", FootballCardFamily.DEEP_PASS: "Shell",
}
CALL_PREFIXES = {E.PUNISHES_REPEATS: "Scouted", E.STAYS_UP: "Iron", E.FIRST_DOWNS: "Grudge",
                 E.TIRES: "Grind"}


def _card(name: str):
    slug = card_slug(name)
    return next(d.action for d in (*NEW_PLAYS, *NEW_CALLS) if d.card_id == slug)


def _numbered_deck(prefix: str, card_ids) -> FootballDeckState:
    """A deck whose hand holds every card (copy ids ``prefix:card:n``)."""
    seen = Counter()
    cards = []
    for card_id in card_ids:
        seen[card_id] += 1
        cards.append(FootballCardCopy(f"{prefix}:{card_id}:{seen[card_id]}", card_id))
    return FootballDeckState(tuple(cards), hand=tuple(cards))


class _Drive:
    """A drive whose snaps end exactly as a test says: each snap is resolved for
    real, then its result is set (yards, incompletion) and the field reset to
    1st and 10 at the 40, so the next snap is the same drive."""

    def __init__(self, offense: FootballTeamSide, call: D, *, offense_cards=None) -> None:
        overrides = {"possession": offense}
        if offense_cards is not None:
            key = "team_a_offense_deck" if offense is A else "team_b_offense_deck"
            overrides[key] = _numbered_deck(f"{offense.value}:o", offense_cards)
        self.sim = FootballMatchSimulator(_state(**overrides))
        self._decks = {key: getattr(self.sim.state, key) for key in (
            "team_a_offense_deck", "team_a_defense_deck", "team_b_offense_deck", "team_b_defense_deck")}
        self.offense = offense
        self.call = call
        self.sim.select_defensive_scheme(call)

    @property
    def state(self):
        return self.sim.state

    def snap(self, card, yards: float, *, incomplete: bool = False):
        """Resolve ``card`` (an action or a copy id), then make it gain ``yards``."""
        resolved = self.sim.resolve_offensive_play(card)
        events = list(resolved.match_events)
        last = events[-1]
        result = replace(last.play_result, yards_gained=float(yards), incomplete=incomplete,
                         turnover=False, possession_changed=False, points_scored=0,
                         turnover_type=None, turnover_on_downs=False)
        events[-1] = replace(last, play_result=result, possession=self.offense, points_scored=0,
                             scoring_team=None, down=1, yards_to_go=10.0,
                             offense_field_position=40.0, game_clock_seconds=600, period=1,
                             status=FootballMatchStatus.IN_PROGRESS)
        self.sim.state = replace(
            resolved, match_events=tuple(events), possession=self.offense, down=1,
            yards_to_go=10.0, offense_field_position=40.0, game_clock_seconds=600, period=1,
            team_a_score=0, team_b_score=0, conversion_team=None,
            status=FootballMatchStatus.IN_PROGRESS,
            awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
            current_drive_defensive_scheme=self.call, **self._decks,
        )
        return result

    def new_drive(self, call: D) -> None:
        """The same offense starts a new drive against ``call``."""
        self.sim.state = replace(self.sim.state, awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
                                 current_drive_defensive_scheme=None)
        self.call = call
        self.sim.select_defensive_scheme(call)


def _yards_gain(state, play: P, scheme: D | None = None, *, conversion=False) -> float:
    """The yards the cards' effects add to the snap's centre gain."""
    with_effects = calculate_match_play_estimate(state, play, scheme=scheme, is_conversion=conversion)
    without = calculate_match_play_estimate(state, play, scheme=scheme, is_conversion=conversion,
                                            card_effects=False)
    return with_effects.yards_on_success - without.yards_on_success


# -- the catalog ---------------------------------------------------------------------


def test_the_new_cards_are_the_named_cycles_with_new_stable_ids() -> None:
    assert len(NEW_PLAYS) == 6 and len(NEW_CALLS) == 24
    for family, name in PLAY_NAMES.items():
        (play,) = [d for d in NEW_PLAYS if d.family is family]
        assert (play.card_id, play.effect) == (card_slug(name), E.GROWS)
    for family, word in CALL_WORDS.items():
        cards = {d.effect: d for d in NEW_CALLS if d.family is family}
        assert {effect: d.card_id for effect, d in cards.items()} == {
            effect: card_slug(f"{prefix} {word}") for effect, prefix in CALL_PREFIXES.items()}
    assert _card("Staple Play Fake").value == "staple_play_fake"
    assert _card("Grind Shell").value == "grind_shell"
    # Every card id is unique and 22D's are unchanged.
    assert len(OFFENSIVE_PLAY_CATALOG) == 36 and len(DEFENSIVE_SCHEME_CATALOG) == 42
    assert OFFENSIVE_PLAY_CATALOG["hail_mary"].effect is E.COMEBACK
    assert DEFENSIVE_SCHEME_CATALOG["opening_shell"].effect is E.STRONG_EARLY


def test_new_cards_are_normal_cards_of_their_family_at_its_average_yards_and_clock() -> None:
    for definition in NEW_PLAYS:
        commons = [d for d in OFFENSIVE_PLAY_CATALOG.values()
                   if d.family is definition.family and d.effect is None]
        assert definition.contributors == commons[0].contributors
        assert definition.base_yards == round(sum(d.base_yards for d in commons) / len(commons), 1)
        assert definition.clock_seconds == int(sum(d.clock_seconds for d in commons) / len(commons) + 0.5)
    for definition in NEW_CALLS:
        common = next(d for d in DEFENSIVE_SCHEME_CATALOG.values()
                      if d.family is definition.family and d.effect is None)
        assert (definition.contributors, definition.counters) == (common.contributors, common.counters)
        assert definition.description.endswith(".") and definition.description.count(".") == 1


def test_new_card_rarities() -> None:
    rarity = {d.effect: PLAYBOOK_CARD_RARITIES[d.card_id] for d in (*NEW_PLAYS, *NEW_CALLS)}
    assert rarity == {E.GROWS: R.RARE, E.PUNISHES_REPEATS: R.UNCOMMON, E.STAYS_UP: R.RARE,
                      E.FIRST_DOWNS: R.RARE, E.TIRES: R.VERY_RARE}


# -- Grows ---------------------------------------------------------------------------


def _count(drive: _Drive, card: P | str) -> int:
    """A copy id's count, or the count of the copy the engine plays for an action."""
    copy_id = card if type(card) is str else hand_play_copy(drive.state, card, drive.offense).copy_id
    return snap_situation(drive.state, drive.offense).grow_counts.get(copy_id, 0)


def test_grows_counts_only_its_own_copy_with_no_cap_and_its_yards_follow() -> None:
    toss = _card("Staple Toss")
    first, second = "team_a:o:staple_toss:1", "team_a:o:staple_toss:2"
    # Another family in between, so the repeat penalty never pins the yards at -5.
    drive = _Drive(A, D.SCREEN_PASS, offense_cards=(toss.value, toss.value, P.TOSS_RUN.value,
                                                     P.DEEP_PASS.value))
    cards = {card.copy_id: card for card in drive.state.team_a_offense_deck.hand}

    def gain(copy_id: str) -> float:
        with_effects, without = (
            calculate_match_play_estimate(drive.state, toss, offense_copy=cards[copy_id], **kwargs)
            for kwargs in ({}, {"card_effects": False})
        )
        return with_effects.yards_on_success - without.yards_on_success

    for index in range(12):
        assert (_count(drive, first), _count(drive, second)) == (index, min(index, 1))
        assert gain(first) == pytest.approx(index)  # +1 yard per earlier run of that copy
        assert gain(second) == pytest.approx(min(index, 1))
        # Only the action named: the engine plays the copy that has grown most.
        assert _yards_gain(drive.state, toss) == pytest.approx(index)
        drive.snap(first, 3.0)
        drive.snap(P.DEEP_PASS, 4.0)  # another card in between changes nothing
        if index == 0:
            drive.snap(second, 3.0)
            drive.snap(P.DEEP_PASS, 4.0)
    assert (_count(drive, first), _count(drive, second)) == (12, 1)
    # A bad run resets only its own copy.
    drive.snap(second, 0.0)
    assert (_count(drive, first), _count(drive, second)) == (12, 0)
    assert _yards_gain(drive.state, P.TOSS_RUN) == 0.0  # only the Grows card itself
    # It counts across drives: the whole game.
    drive.new_drive(D.SHORT_PASS)
    assert _count(drive, toss) == 12


def test_estimate_tag_ai_and_resolution_agree_on_the_copy_played(monkeypatch) -> None:
    """Two Grows copies with different counts: what the hand shows for a copy is what
    that copy does, and an action alone means the copy the engine then plays."""
    from src.engine import football_play_resolution
    from src.ui.football_card_tags import play_tag

    toss = _card("Staple Toss")
    first, second = "team_a:o:staple_toss:1", "team_a:o:staple_toss:2"
    drive = _Drive(A, D.SCREEN_PASS, offense_cards=(toss.value, toss.value, P.DEEP_PASS.value))
    for _ in range(3):
        drive.snap(second, 3.0)
        drive.snap(P.DEEP_PASS, 4.0)
    drive.snap(first, 3.0)
    drive.snap(P.DEEP_PASS, 4.0)
    state = drive.state
    cards = {card.copy_id: card for card in state.team_a_offense_deck.hand}
    definition = OFFENSIVE_PLAY_CATALOG[toss.value]
    assert play_tag(definition, state, cards[first]).text == "GROWS +1"
    assert play_tag(definition, state, cards[second]).text == "GROWS +3"
    assert play_tag(definition, state).text == "GROWS +3"
    used = []
    real = football_play_resolution.calculate_match_play_estimate
    monkeypatch.setattr(football_play_resolution, "calculate_match_play_estimate",
                        lambda *args, **kwargs: used.append(real(*args, **kwargs)) or used[-1])
    for card, copy_id in ((first, first), (second, second), (toss, second)):
        drive.sim.state = state
        shown = calculate_match_play_estimate(state, toss, offense_copy=cards[copy_id])
        drive.sim.resolve_offensive_play(card)
        assert drive.sim.state.match_events[-1].card_copy_id == copy_id
        assert used[-1].yards_on_success == pytest.approx(shown.yards_on_success)
    ai = FootballAI(A, FootballAIDifficulty.HARD, 1, "Rival")
    assert ai._own_copy(state, toss).copy_id == second


def test_a_challenged_run_never_counts() -> None:
    """The event stays in the log marked reversed, so the count drops it."""
    toss = _card("Staple Toss")
    drive = _Drive(A, D.SCREEN_PASS, offense_cards=(toss.value,))
    drive.snap(toss, 3.0)
    drive.snap(toss, 3.0)
    assert _count(drive, toss) == 2
    events = drive.state.match_events
    challenge = replace(events[-1], sequence=events[-1].sequence + 1, play_result=None,
                        action=FootballBonusCardAction.CHALLENGE, card_id="challenge",
                        card_copy_id="a:o:challenge", reverses_event_sequences=(events[-1].sequence,))
    drive.sim.state = replace(drive.state, match_events=(*events, challenge))
    assert _count(drive, toss) == 1


@pytest.mark.parametrize(("name", "yards", "incomplete", "stopped"), [
    ("Staple Toss", 0.0, False, False),  # no gain
    ("Staple Toss", -2.0, False, True),  # a stopped run for a loss
    ("Staple Shot", 0.0, True, False),  # an incompletion
    ("Staple Shot", -6.0, False, True),  # a sack (only stopped passes are sacked)
])
def test_a_run_of_it_for_zero_or_fewer_yards_resets_its_count(name, yards, incomplete, stopped) -> None:
    play = _card(name)
    family = OFFENSIVE_PLAY_CATALOG[play.value].family
    stopping = next(d.action for d in DEFENSIVE_SCHEME_CATALOG.values()
                    if d.family is family and d.effect is None)
    other = next(d.action for d in DEFENSIVE_SCHEME_CATALOG.values()
                 if d.family is not family and d.effect is None)
    drive = _Drive(A, stopping if stopped else other)
    drive.snap(play, 5.0)
    drive.snap(play, 2.0)
    assert _count(drive, play) == 2
    drive.snap(play, yards, incomplete=incomplete)
    assert _count(drive, play) == 0 and _yards_gain(drive.state, play) == 0.0
    drive.snap(play, 1.0)
    assert _count(drive, play) == 1


def test_a_stopped_run_that_still_gains_keeps_counting() -> None:
    """A gain keeps the count even into a call that stops it: the count must never
    tell the human whether the rival's secret call stopped their play."""
    drive = _Drive(A, D.SHORT_PASS)  # Edge Force stops Toss Run
    toss = _card("Staple Toss")
    drive.snap(toss, 2.0)
    drive.snap(toss, 0.5)
    assert _count(drive, toss) == 2


def test_tries_add_no_count_reset_nothing_and_get_no_bonus() -> None:
    toss = _card("Staple Toss")
    drive = _Drive(A, D.DEEP_PASS)
    for _ in range(3):
        drive.snap(toss, 4.0)
    trying = _try(drive.state)
    assert _yards_gain(trying, toss, conversion=True) == 0.0  # no bonus on the try
    drive.sim.state = trying
    after = drive.sim.resolve_conversion(FootballConversionAction.TWO_POINT, toss)
    assert any(event.action is FootballConversionAction.TWO_POINT for event in after.match_events)
    assert snap_situation(after, A).grow_counts["a:o:staple_toss"] == 3  # not 4, and not reset


def test_grows_estimate_equals_resolution(monkeypatch) -> None:
    """Grows reads only what both teams know: YDS LIVE (the blind estimate), every
    AI offensive choice, and resolution all add the same yards."""
    from src.engine import football_play_resolution

    shot = _card("Staple Shot")
    drive = _Drive(A, D.RB_RUN)
    for _ in range(4):
        drive.snap(shot, 9.0)
    blind = calculate_blind_play_estimate(drive.state, shot)
    plain = calculate_blind_play_estimate(drive.state, shot, card_effects=False)
    assert blind.yards_on_success - plain.yards_on_success == pytest.approx(4.0)
    for (_w, a), (_v, b) in zip(blind.components, plain.components):
        assert a.yards_on_success - b.yards_on_success == pytest.approx(4.0)
    used = []
    real = football_play_resolution.calculate_match_play_estimate
    monkeypatch.setattr(football_play_resolution, "calculate_match_play_estimate",
                        lambda *args, **kwargs: used.append(real(*args, **kwargs)) or used[-1])
    expected = calculate_match_play_estimate(drive.state, shot)
    drive.sim.resolve_offensive_play(shot)
    assert used[0].yards_on_success == pytest.approx(expected.yards_on_success)
    # The blind component against the real call's family is the same estimate.
    assert any(c.yards_on_success == pytest.approx(expected.yards_on_success) for _w, c in blind.components)


# -- Punishes repeats ----------------------------------------------------------------


def test_scouted_takes_4_yards_from_every_repeat_in_a_row_but_not_a_new_family() -> None:
    call = _card("Scouted Front")  # stops Inside Run
    drive = _Drive(B, call)
    assert _yards_gain(drive.state, P.RB_RUN) == 0.0  # no previous snap this drive
    drive.snap(P.RB_RUN, 3.0)
    gains = []
    for _ in range(3):  # the 2nd, 3rd, and 4th Inside Run in a row
        gains.append(_yards_gain(drive.state, P.RB_RUN))
        drive.snap(P.RB_RUN, 3.0)
    assert gains == [pytest.approx(-4.0)] * 3  # -4 each, never more
    # Another family: no penalty; then a repeat of that family is punished.
    assert _yards_gain(drive.state, P.TOSS_RUN) == 0.0
    drive.snap(P.TOSS_RUN, 3.0)
    assert _yards_gain(drive.state, P.TOSS_RUN) == pytest.approx(-4.0)
    assert _yards_gain(drive.state, P.RB_RUN) == 0.0
    # Two-point tries: nothing.
    assert _yards_gain(_try(drive.state, B), P.TOSS_RUN, conversion=True) == 0.0


def test_scouted_never_counts_across_drives() -> None:
    call = _card("Scouted Shell")
    drive = _Drive(B, call)
    drive.snap(P.DEEP_PASS, 12.0)
    assert _yards_gain(drive.state, P.DEEP_PASS) == pytest.approx(-4.0)
    drive.new_drive(call)
    assert _yards_gain(drive.state, P.DEEP_PASS) == 0.0


# -- Stays up and Stronger when they convert -----------------------------------------


def _defense_power(drive: _Drive, call: D) -> float:
    """Power the call's effect adds to its two players on a play it doesn't stop
    (a stop multiplies by 1.12)."""
    family = DEFENSIVE_SCHEME_CATALOG[call.value].family
    play = P.DEEP_PASS if family is not FootballCardFamily.DEEP_PASS else P.RB_RUN
    return _power_gain(play, call, drive.state)[1]


def test_iron_counts_snaps_since_the_last_first_down_up_to_five() -> None:
    call = _card("Iron Front")
    drive = _Drive(B, call)
    seen = []
    for _ in range(7):
        seen.append(_defense_power(drive, call))
        drive.snap(P.TOSS_RUN, 2.0)  # short of the line to gain
    assert seen == [pytest.approx(2.0 * n) for n in (0, 1, 2, 3, 4, 5, 5)]  # 2 players
    drive.snap(P.TOSS_RUN, 12.0)  # a first down resets it
    assert _defense_power(drive, call) == 0.0
    drive.snap(P.TOSS_RUN, 1.0)
    assert _defense_power(drive, call) == pytest.approx(2.0)
    assert _power_gain(P.DEEP_PASS, call, _try(drive.state, B), conversion=True)[1] == 0.0
    drive.new_drive(call)
    assert _defense_power(drive, call) == 0.0


def test_grudge_counts_every_rival_first_down_this_drive_with_no_cap() -> None:
    call = _card("Grudge Spy")
    drive = _Drive(B, call)
    for first_downs in range(8):
        assert _defense_power(drive, call) == pytest.approx(2.0 * first_downs)
        drive.snap(P.RB_RUN, 3.0)  # no first down: no change
        assert _defense_power(drive, call) == pytest.approx(2.0 * first_downs)
        drive.snap(P.RB_RUN, 11.0)
    assert _defense_power(drive, call) == pytest.approx(16.0)
    assert _power_gain(P.RB_RUN, call, _try(drive.state, B), conversion=True)[1] == 0.0
    drive.new_drive(call)
    assert _defense_power(drive, call) == 0.0


# -- Tires the rival -----------------------------------------------------------------


def test_grind_drains_an_extra_half_bar_never_below_one() -> None:
    def bars(call: D) -> list[float]:
        drive = _Drive(B, call)
        seen = []
        for _ in range(3):
            drive.snap(P.RB_RUN, 3.0)  # O-line and RB
            energy = team_energy(drive.state, B)
            seen.append((energy[FootballPosition.O_LINE], energy[FootballPosition.RB],
                         energy[FootballPosition.QB]))
        return seen

    assert bars(_card("Grind Front")) == [(2.5, 2.5, 4.0), (1.0, 1.0, 4.0), (1.0, 1.0, 4.0)]
    assert bars(D.RB_RUN) == [(3.0, 3.0, 4.0), (2.0, 2.0, 4.0), (1.0, 1.0, 4.0)]
    # Its own defenders pay the usual quarter bar.
    drive = _Drive(B, _card("Grind Front"))
    drive.snap(P.RB_RUN, 3.0)
    assert team_energy(drive.state, A)[FootballPosition.D_LINE] == 3.75


def test_grind_drains_nothing_on_a_try() -> None:
    drive = _Drive(A, _card("Grind Shell"))
    drive.snap(P.DEEP_PASS, 12.0)
    before = dict(team_energy(drive.state, A))
    drive.sim.state = _try(drive.state)
    after = drive.sim.resolve_conversion(FootballConversionAction.TWO_POINT, P.DEEP_PASS)
    assert dict(team_energy(after, A)) == before


# -- the secret ------------------------------------------------------------------------


def _all_four(family_word: str = "Front") -> tuple[D, ...]:
    return tuple(_card(f"{prefix} {family_word}") for prefix in CALL_PREFIXES.values())


def test_the_rivals_new_calls_are_secret() -> None:
    """With the rival's Scouted, Iron, Grudge, or Grind call in force (each with
    something to apply), the human's YDS LIVE never reads the call (only Grind's
    drain on their bars changes it), resolution adds no perk activation, and no
    strip text names the call or its tag."""
    from src.ui.football_card_tags import play_tag
    from src.ui.football_match_events import outcome, shown_activations

    assert SCHEME_KEYED_CARD_EFFECTS >= frozenset(CALL_EFFECTS)
    assert all(scheme_keyed_card_effect(effect) for effect in CALL_EFFECTS)
    assert not scheme_keyed_card_effect(E.GROWS)
    staple = OFFENSIVE_PLAY_CATALOG[_card("Staple Dive").value]
    tags = set()
    for call in (*_all_four(), D.RB_RUN):
        drive = _Drive(A, call)
        drive.snap(P.RB_RUN, 12.0)  # a first down (Grudge)
        drive.snap(P.RB_RUN, 2.0)  # a snap since it (Iron); Inside Run twice (Scouted)
        state = drive.state
        hidden = replace(state, current_drive_defensive_scheme=D.RB_RUN)
        for play in (P.RB_RUN, P.TOSS_RUN, staple.action):
            assert (calculate_blind_play_estimate(state, play).expected_yards
                    == calculate_blind_play_estimate(hidden, play).expected_yards)
        tags.add(play_tag(staple, state))
        after = drive.sim.resolve_offensive_play(P.RB_RUN)
        event = after.match_events[-1]
        assert event.play_result.perk_activations == () and shown_activations(event) == ()
        line = outcome(event, after.match_events[-2], "Owls", "Hawks")
        text = f"{line.headline} {line.detail}".upper()
        assert DEFENSIVE_SCHEME_CATALOG[call.value].name.upper() not in text
        for word in ("REPEATS", "STAYS UP", "1ST DOWNS", "TIRES", "SCOUTED", "IRON", "GRUDGE", "GRIND"):
            assert word not in text
    assert len(tags) == 1  # the human's own tags never change with the rival's call


def test_only_grind_shows_and_only_on_the_humans_own_bars() -> None:
    """The deliberate exception: under the rival's Grind call the human's bars show
    the real extra drain (energy pips, tooltip line)."""
    from src.ui.football_match_energy import human_energy

    grind = _Drive(A, _card("Grind Edge"))
    common = _Drive(A, D.SHORT_PASS)
    for drive in (grind, common):
        drive.snap(P.TOSS_RUN, 3.0)  # QB and RB
    assert human_energy(grind.state)[FootballPosition.RB] == 2.5
    assert human_energy(common.state)[FootballPosition.RB] == 3.0


def test_ai_offense_is_blind_to_the_humans_new_calls() -> None:
    picks, yards = set(), set()
    for call in (D.RB_RUN, *_all_four()):
        sim = FootballMatchSimulator(_state(possession=B))
        sim.select_defensive_scheme(call)
        sim.state = replace(sim.state, down=3)
        ai = FootballAI(B, FootballAIDifficulty.HARD, 3, "Rival")
        picks.add(ai.choose_action(sim.state))
        yards.add(round(calculate_blind_play_estimate(sim.state, P.RB_RUN).expected_yards, 9))
    assert len(picks) == 1 and len(yards) == 1


# -- the AI ----------------------------------------------------------------------------


@pytest.mark.parametrize("difficulty", list(FootballAIDifficulty))
def test_the_ai_calls_a_grown_staple_over_its_common_twin(difficulty) -> None:
    staple = _card("Staple Toss")
    drive = _Drive(B, D.DEEP_PASS, offense_cards=(P.TOSS_RUN.value, staple.value))
    ai = FootballAI(B, difficulty, 1, "Rival")
    for _ in range(4):
        drive.snap(staple, 5.0)
    assert ai._choose_offensive_play(drive.state, (P.TOSS_RUN, staple)) is staple
    assert ai._choose_offensive_play(drive.state, (staple, P.TOSS_RUN)) is staple


@pytest.mark.parametrize("difficulty", [FootballAIDifficulty.STANDARD, FootballAIDifficulty.HARD])
def test_ai_defense_prefers_each_new_call_over_its_common_twin(difficulty) -> None:
    sim = FootballMatchSimulator(_state(possession=B))
    ai = FootballAI(A, difficulty, 1, "Rival")
    for call in _all_four("Shell"):
        for hand in ((D.DEEP_PASS, call), (call, D.DEEP_PASS)):
            assert ai._choose_defensive_scheme(sim.state, hand) is call


def test_expected_call_values_rank_the_effects() -> None:
    power = {effect: expected_call_effect_power(effect) for effect in CALL_EFFECTS}
    assert all(value > 0 for value in power.values())
    assert power[E.TIRES] == max(power.values())
    assert power[E.STAYS_UP] > power[E.FIRST_DOWNS]


def test_ai_shopping_tells_a_good_buy_from_a_bad_one() -> None:
    from src.engine.football_ai_shop import _TeamValues

    from src.engine.football_ai_draft import draft_roster

    # A real draft (a 10-power test roster pins most yards at the -5 floor).
    shop = FootballShop(draft_roster(random.Random(3), "Rival"), seed=4, game_number=7)
    values = _TeamValues(shop, FootballAIDifficulty.STANDARD)
    for family, word in CALL_WORDS.items():
        common = next(d.card_id for d in DEFENSIVE_SCHEME_CATALOG.values()
                      if d.family is family and d.effect is None)
        new = {prefix: values.scheme_value[f"{prefix.lower()}_{word.lower()}"]
               for prefix in CALL_PREFIXES.values()}
        assert all(value > values.scheme_value[common] for value in new.values()), family
        assert new["Grind"] == max(new.values())
        assert new["Iron"] > new["Grudge"]
    for definition in NEW_PLAYS:
        commons = [values.play_value[d.card_id] for d in OFFENSIVE_PLAY_CATALOG.values()
                   if d.family is definition.family and d.effect is None]
        # The plain card's yards plus its growth.
        assert values.play_value[definition.card_id] > sum(commons) / len(commons)


@pytest.mark.slow
def test_rivals_buy_the_new_cards() -> None:
    from src.engine.football_ai_shop import build_rival
    from tests.football_run_driver import seeds_first

    ids = {d.card_id for d in (*NEW_PLAYS, *NEW_CALLS)}
    bought = Counter()
    for seed in seeds_first((1, 2, 3), 8):
        rival = build_rival(seed, "antelopes", 13, FootballAIDifficulty.STANDARD)
        bought.update(card_id.split(":")[-1] for _week, card_id in rival.purchases
                      if card_id.split(":")[-1] in ids)
        if bought:
            break
    assert bought, "no rival bought a new card"


def test_rivals_play_the_new_cards_in_a_match() -> None:
    """A rival whose decks hold only the new cards plays them through a drive."""
    plays = tuple(d.card_id for d in NEW_PLAYS)
    calls = tuple(d.card_id for d in NEW_CALLS)
    sim = FootballMatchSimulator(_state(
        possession=B, team_b_offense_deck=_deck("b:o", plays), team_a_defense_deck=_deck("a:d", calls),
        team_b_defense_deck=_deck("b:d", calls),
    ))
    rival = FootballAI(B, FootballAIDifficulty.STANDARD, 1, "Rival")
    sim.select_defensive_scheme(NEW_CALLS[0].action)
    played = set()
    for _ in range(6):
        if sim.state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY or sim.state.possession is not B:
            break
        action = rival.choose_action(sim.state)
        sim.resolve_offensive_play(action)
        played.add(sim.state.match_events[-1].play_result.offensive_play)
    assert played and played <= {d.action for d in NEW_PLAYS}
    # And its defense picks one of the new calls at a drive start.
    defender = FootballAI(B, FootballAIDifficulty.HARD, 1, "Rival")
    state = _state(possession=A, team_b_defense_deck=_deck("b:d", calls))
    pick = defender._choose_defensive_scheme(state, tuple(DEFENSIVE_SCHEME_CATALOG[c].action for c in calls[:2]))
    assert pick in {d.action for d in NEW_CALLS}


# -- saves ---------------------------------------------------------------------------


@pytest.mark.slow
def test_a_mid_match_save_with_the_new_cards_continues_identically() -> None:
    """Counts rebuild from events: a run saved mid-match, with Grows counts and the
    new calls in play, loads and plays on exactly like the original."""
    from src.engine.football_controller import FootballGameController
    from src.persistence.migrations import CURRENT_SCHEMA_VERSION
    from tests.football_run_driver import new_controller, step

    assert CURRENT_SCHEMA_VERSION == 15  # 22E saved nothing new; later steps bumped it
    controller = new_controller(5)
    rng = random.Random(5)
    while controller.state.match is None:
        assert step(controller, rng)
    match = controller.state.match

    def new_deck(prefix: str, ids) -> FootballDeckState:
        cards = tuple(FootballCardCopy(f"{prefix}:{card_id}:1", card_id) for card_id in ids)
        return FootballDeckState(cards, draw_pile=cards[3:], hand=cards[:3])

    plays = [d.card_id for d in NEW_PLAYS]
    calls = [d.card_id for d in NEW_CALLS]
    controller._simulator.state = replace(
        match,
        team_a_offense_deck=new_deck("human:offense", plays),
        team_b_offense_deck=new_deck("ai:1:offense", plays),
        team_a_defense_deck=new_deck("human:defense", calls),
        team_b_defense_deck=new_deck("ai:1:defense", calls),
    )
    for _ in range(40):
        if controller.state.match is None or not step(controller, rng):
            break
    live = controller.state.match
    assert live is not None and live.status is FootballMatchStatus.IN_PROGRESS
    assert any(snap_situation(live, A).grow_counts.values()) or any(
        snap_situation(live, B).grow_counts.values())
    data = json.loads(json.dumps(controller.to_save_data()))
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


def test_tags_light_up_with_their_counts() -> None:
    from src.ui.football_card_tags import OFF, ON, PLAIN, CardTag, plain_tag, play_tag, scheme_tag

    staple = OFFENSIVE_PLAY_CATALOG[_card("Staple Toss").value]
    drive = _Drive(A, D.DEEP_PASS)
    assert play_tag(staple, drive.state) == CardTag("GROWS", OFF)
    drive.snap(staple.action, 3.0)
    drive.snap(staple.action, 3.0)
    assert play_tag(staple, drive.state) == CardTag("GROWS +2", ON)
    assert plain_tag(staple) == CardTag("GROWS", PLAIN)
    on_try = play_tag(staple, _try(drive.state))
    assert on_try == CardTag("GROWS +2", OFF)  # a try gets no bonus

    def call(name):
        return DEFENSIVE_SCHEME_CATALOG[_card(name).value]

    # The human defends: their own calls' tags read the rival's drive.
    rival = _Drive(B, _card("Grind Edge"))
    assert scheme_tag(call("Scouted Edge"), rival.state) == CardTag("REPEATS", OFF)
    assert scheme_tag(call("Iron Edge"), rival.state) == CardTag("STAYS UP", OFF)
    assert scheme_tag(call("Grudge Edge"), rival.state) == CardTag("1ST DOWNS", OFF)
    assert scheme_tag(call("Grind Edge"), rival.state, in_force=True) == CardTag("TIRES", ON)
    assert scheme_tag(call("Grind Edge"), rival.state).state == OFF  # a hand copy
    assert scheme_tag(call("Grind Spy"), rival.state, in_force=True).state == OFF  # not in force
    rival.snap(P.RB_RUN, 12.0)
    for _ in range(6):
        rival.snap(P.RB_RUN, 1.0)
    assert scheme_tag(call("Scouted Edge"), rival.state) == CardTag("REPEATS", ON)
    assert scheme_tag(call("Iron Edge"), rival.state) == CardTag("STAYS UP +5", ON)
    assert scheme_tag(call("Grudge Edge"), rival.state) == CardTag("1ST DOWNS +1", ON)
    assert scheme_tag(call("Grind Edge"), _try(rival.state, B), in_force=True).state == OFF
    # While the human has the ball their calls are dim.
    assert scheme_tag(call("Iron Edge"), drive.state).state == OFF


LONGEST_TAGS = {E.GROWS: ("GROWS", "GROWS +12"), E.PUNISHES_REPEATS: ("REPEATS",),
                E.STAYS_UP: ("STAYS UP", "STAYS UP +5"), E.FIRST_DOWNS: ("1ST DOWNS", "1ST DOWNS +12"),
                E.TIRES: ("TIRES",)}


def _tagged_faces():
    from src.ui.football_card_faces import play_face, scheme_face
    from src.ui.football_card_tags import ON, CardTag

    for definition in (*NEW_PLAYS, *NEW_CALLS):
        bars = {position: 4.0 for position in definition.contributors}
        for text in LONGEST_TAGS[definition.effect]:
            tag = CardTag(text, ON)
            if definition in NEW_PLAYS:
                yield text, play_face(definition, cells=(("7", "EST YDS"), ("22s", "CLOCK")),
                                      bars=bars, tag=tag)
            else:
                yield text, scheme_face(definition, bars=bars, tag=tag)


@pytest.mark.slow
def test_tagged_faces_are_whole_at_every_hand_width_and_in_the_shop() -> None:
    """Names, the longest tags, and captions drawn whole (no cut text) at every
    hand card width (normal and selected), the mini size, and shop and Playbook
    cards."""
    from test_whole_text import (
        HAND_WIDTHS,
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
        for width in HAND_WIDTHS:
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


def test_inspect_and_tooltip_explain_each_effect_in_one_plain_sentence() -> None:
    from src.ui.football_card_tags import EFFECT_TEXT, TAG_TEXT
    from src.ui.football_inspect import play_inspect, scheme_inspect

    for effect in MEDIUM:
        sentence = EFFECT_TEXT[effect]
        assert sentence.count(".") == 1 and sentence.endswith(".")
        for word in ("counter", "scheme", "stamina"):
            assert word not in sentence.lower()
    content = play_inspect(OFFENSIVE_PLAY_CATALOG[_card("Staple Shot").value], R.RARE, 2)
    assert ("GROWS", EFFECT_TEXT[E.GROWS]) in content.sections
    for effect in CALL_EFFECTS:
        definition = next(d for d in NEW_CALLS if d.effect is effect)
        content = scheme_inspect(definition, PLAYBOOK_CARD_RARITIES[definition.card_id], 2)
        assert (TAG_TEXT[effect], EFFECT_TEXT[effect]) in content.sections
