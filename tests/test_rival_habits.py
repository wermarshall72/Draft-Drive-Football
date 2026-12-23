"""Strategy build step 2 (docs/strategy-proposal.md §2): the rival learns your habits.

Every AI defense leans its drive-start call toward your last 6 snaps (Easy barely,
Hard strongly). Only Hard may change its call mid-drive: once, silently, right
after one of your first downs. Nothing about it is shown to the human.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballFourthDownAction,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_match_save import match_state_from_save_data, match_state_to_save_data
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty, HABIT_WEIGHTS
from src.engine.football_habits import blend_guess, habit_shares, recent_families
from src.engine.football_match_flow import active_scheme_copy_id, defense_reset_allowed
from src.engine.football_simulator import FootballMatchSimulator
from src.persistence.migrations import MIGRATIONS
from src.ui.football_match_events import outcome, why_line

from test_football_simulator import SequenceRNG, _match_state, _roster

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
F = FootballCardFamily
D = DefensiveSchemeAction
P = OffensivePlayAction
DIFF = FootballAIDifficulty


def _card(card_id: str, side: str = "b") -> FootballCardCopy:
    return FootballCardCopy(f"{side}:defense:{card_id}", card_id)


def _human_drive(
    plays: tuple[P, ...],
    *,
    rival_hand: tuple[str, ...] = ("rb_run", "deep_pass", "screen_pass"),
    opening: D = D.RB_RUN,
    home_power: float = 10.0,
) -> FootballMatchSimulator:
    """The human (Team A) runs ``plays`` against the rival's ``opening`` call.

    Every catch is caught and every gain is the normal centre, so a Deep Pass
    against a run call makes a first down.
    """
    cards = tuple(_card(card_id) for card_id in rival_hand)
    spare = (_card("pa_pass"), _card("short_pass"))  # so the opening call is not reshuffled back
    sim = FootballMatchSimulator(_match_state(
        team_a=_roster("Home", power=home_power),
        team_b_defense_deck=FootballDeckState(cards + spare, hand=cards, draw_pile=spare),
    ))
    sim.rng = SequenceRNG((0.99,) * 200, (0.0,) * 200)
    sim.select_defensive_scheme(opening)
    for play in plays:
        if sim.state.awaited_action is FootballAwaitedAction.FOURTH_DOWN_DECISION:
            sim.resolve_fourth_down(FootballFourthDownAction.GO_FOR_IT)
        sim.resolve_offensive_play(play)
    return sim


# -- the memory ---------------------------------------------------------------------------


def test_the_memory_is_the_offense_s_last_six_snaps_oldest_first() -> None:
    sim = _human_drive((P.DEEP_PASS,) * 4 + (P.RB_RUN,) * 4)
    families = recent_families(sim.state.match_events, A)
    assert families == (F.DEEP_PASS, F.DEEP_PASS, F.INSIDE_RUN, F.INSIDE_RUN, F.INSIDE_RUN,
                        F.INSIDE_RUN)
    assert recent_families(sim.state.match_events, B) == ()
    assert recent_families(sim.state.match_events, A, window=2) == (F.INSIDE_RUN,) * 2


def test_habit_shares_are_smoothed() -> None:
    assert habit_shares(()) == pytest.approx({family: 1 / 6 for family in F})
    shares = habit_shares((F.DEEP_PASS,) * 6)
    assert shares[F.DEEP_PASS] == pytest.approx(6.5 / 9)
    assert shares[F.TOSS_RUN] == pytest.approx(0.5 / 9)
    assert sum(shares.values()) == pytest.approx(1.0)


def test_blend_guess_mixes_situation_and_habits_and_honors_read_keys() -> None:
    situation = {family: (5.0 if family is F.INSIDE_RUN else 1.0) for family in F}
    habits = habit_shares((F.DEEP_PASS,) * 6)
    guess = blend_guess(situation, habits, 0.5)
    assert guess[F.DEEP_PASS] == pytest.approx(0.5 * 0.1 + 0.5 * 6.5 / 9)
    assert guess[F.INSIDE_RUN] == pytest.approx(0.5 * 0.5 + 0.5 * 0.5 / 9)
    limited = blend_guess(situation, habits, 0.5, frozenset({F.TOSS_RUN, F.SCREEN_PASS}))
    assert set(family for family, value in limited.items() if value) == {F.TOSS_RUN, F.SCREEN_PASS}
    assert sum(limited.values()) == pytest.approx(1.0)


def test_habit_weights_rise_with_difficulty() -> None:
    assert HABIT_WEIGHTS[DIFF.EASY] < HABIT_WEIGHTS[DIFF.STANDARD] < HABIT_WEIGHTS[DIFF.HARD]


# -- the drive-start call -----------------------------------------------------------------


def _next_drive(sim: FootballMatchSimulator, hand: tuple[str, ...]):
    """The rival picks a new drive's call from ``hand`` after the human's snaps."""
    cards = tuple(_card(card_id, "n") for card_id in hand)
    return replace(
        sim.state, awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        current_drive_defensive_scheme=None, down=1, yards_to_go=10.0,
        offense_field_position=25.0,
        team_b_defense_deck=FootballDeckState(cards, hand=cards),
    )


@pytest.mark.parametrize("difficulty", (DIFF.STANDARD, DIFF.HARD))
def test_a_habit_pulls_the_call_toward_it(difficulty: FootballAIDifficulty) -> None:
    # Six straight Deep Passes on 1st and 10: the deep call wins over the run call.
    deep = _next_drive(_human_drive((P.DEEP_PASS,) * 6), ("rb_run", "deep_pass"))
    assert FootballAI(B, difficulty, 1).choose_action(deep) is D.DEEP_PASS
    # Six straight Inside Runs: the run call wins.
    # A strong offense keeps converting despite the repeat penalty (step 3).
    runs = _next_drive(_human_drive((P.RB_RUN,) * 6, home_power=40.0), ("deep_pass", "rb_run"))
    assert FootballAI(B, difficulty, 1).choose_action(runs) is D.RB_RUN


def test_easy_leans_only_slightly_and_stays_random() -> None:
    state = _next_drive(_human_drive((P.DEEP_PASS,) * 6), ("rb_run", "deep_pass"))
    picks = [FootballAI(B, DIFF.EASY, seed).choose_action(state) for seed in range(400)]
    deep_share = picks.count(D.DEEP_PASS) / len(picks)
    assert 0.5 < deep_share < 0.8  # leans deep, but often doesn't


def test_hard_without_habits_is_the_old_hard() -> None:
    # With no habit weight, Hard's call value is exactly its old matchup score.
    from src.engine import football_ai_settings

    state = _next_drive(_human_drive((P.DEEP_PASS,) * 6), ("rb_run", "deep_pass"))
    ai = FootballAI(B, DIFF.HARD, 1)
    old = {
        scheme: ai._hard_defensive_scheme_score(state, scheme, state.team_a, state.team_b)
        for scheme in (D.RB_RUN, D.DEEP_PASS)
    }
    weights = dict(football_ai_settings.HABIT_WEIGHTS)
    try:
        football_ai_settings.HABIT_WEIGHTS[DIFF.HARD] = 0.0
        guess = ai.offense_guess(state)
        for scheme, value in old.items():
            assert ai._call_value(state, guess, scheme) == pytest.approx(value)
    finally:
        football_ai_settings.HABIT_WEIGHTS.update(weights)


def test_read_keys_limits_the_guess_to_the_revealed_hand() -> None:
    state = _next_drive(_human_drive((P.DEEP_PASS,) * 6), ("rb_run", "deep_pass"))
    ai = FootballAI(B, DIFF.HARD, 1)
    ai.revealed_rival_plays = lambda _state: (P.RB_RUN, P.GOAL_LINE_PLUNGE)
    guess = ai.offense_guess(state)
    assert guess[F.INSIDE_RUN] == pytest.approx(1.0)
    assert ai.choose_action(state) is D.RB_RUN


# -- Hard's one change per drive ----------------------------------------------------------


def test_only_hard_changes_and_only_after_a_first_down() -> None:
    sim = _human_drive((P.DEEP_PASS,))  # +12.95 against a run call: a first down
    assert defense_reset_allowed(sim.state)
    assert FootballAI(B, DIFF.STANDARD, 1).choose_defense_reset(sim.state) is None
    assert FootballAI(B, DIFF.EASY, 1).choose_defense_reset(sim.state) is None
    choice = FootballAI(B, DIFF.HARD, 1).choose_defense_reset(sim.state)
    assert choice in {card.copy_id for card in sim.state.team_b_defense_deck.hand}

    short = _human_drive((P.SCREEN_PASS,))  # a normal Screen gain is short of 10
    assert short.state.down == 2 and not defense_reset_allowed(short.state)
    assert FootballAI(B, DIFF.HARD, 1).choose_defense_reset(short.state) is None


def test_the_change_swaps_cards_and_leaves_every_count_alone() -> None:
    sim = _human_drive((P.DEEP_PASS,))
    before = sim.state
    deck_before = before.team_b_defense_deck
    after = sim.reset_defense("b:defense:deep_pass")
    deck = after.team_b_defense_deck
    assert after.current_drive_defensive_scheme is D.DEEP_PASS
    assert (len(deck.hand), len(deck.draw_pile), len(deck.discard_pile)) == (
        len(deck_before.hand), len(deck_before.draw_pile), len(deck_before.discard_pile)
    )
    assert "b:defense:rb_run" in {card.copy_id for card in deck.hand}  # the old call is back
    assert "b:defense:deep_pass" in {card.copy_id for card in deck.discard_pile}
    assert active_scheme_copy_id(after) == "b:defense:deep_pass"
    # Recorded on the snap itself: no new event.
    assert len(after.match_events) == len(before.match_events)
    assert after.match_events[-1].defense_reset == ("deep_pass", "b:defense:deep_pass")


def test_once_per_drive() -> None:
    sim = _human_drive((P.DEEP_PASS,))
    sim.reset_defense("b:defense:deep_pass")
    assert not defense_reset_allowed(sim.state)
    sim.resolve_offensive_play(P.RB_RUN)
    sim.resolve_offensive_play(P.DEEP_PASS)  # another first down
    assert sim.state.down == 1
    assert not defense_reset_allowed(sim.state)
    assert FootballAI(B, DIFF.HARD, 1).choose_defense_reset(sim.state) is None
    with pytest.raises(ValueError):
        sim.reset_defense("b:defense:screen_pass")


def test_hard_keeps_its_call_when_nothing_beats_it() -> None:
    sim = _human_drive((P.DEEP_PASS,))  # a run call is in force
    ai = FootballAI(B, DIFF.HARD, 1)
    ai.offense_guess = lambda _state: {family: float(family is F.INSIDE_RUN) for family in F}
    assert defense_reset_allowed(sim.state)
    assert ai.choose_defense_reset(sim.state) is None


def test_the_new_call_resolves_the_next_snap() -> None:
    sim = _human_drive((P.DEEP_PASS,))
    sim.reset_defense("b:defense:deep_pass")
    sim.resolve_offensive_play(P.DEEP_PASS)
    result = sim.state.match_events[-1].play_result
    assert result.defensive_scheme is D.DEEP_PASS


# -- secrecy and saves --------------------------------------------------------------------


def test_nothing_the_human_sees_changes() -> None:
    plain = _human_drive((P.DEEP_PASS,))
    changed = _human_drive((P.DEEP_PASS,))
    changed.reset_defense("b:defense:deep_pass")
    events_plain, events_changed = plain.state.match_events, changed.state.match_events
    assert len(events_plain) == len(events_changed)
    index = len(events_plain) - 1
    shown = outcome(events_plain[index], events_plain[index - 1], "Home", "Away")
    assert outcome(events_changed[index], events_changed[index - 1], "Home", "Away") == shown
    assert why_line(plain.state, index) == why_line(changed.state, index) == ""
    for field in ("hand", "draw_pile", "discard_pile"):
        assert len(getattr(plain.state.team_b_defense_deck, field)) == len(
            getattr(changed.state.team_b_defense_deck, field)
        )


def test_a_change_survives_a_save() -> None:
    sim = _human_drive((P.DEEP_PASS,))
    sim.reset_defense("b:defense:deep_pass")
    data = json.loads(json.dumps(match_state_to_save_data(sim.state)))
    restored = match_state_from_save_data(data)
    assert restored == sim.state
    assert restored.match_events[-1].defense_reset == ("deep_pass", "b:defense:deep_pass")
    assert not defense_reset_allowed(restored)


def test_version_10_migration_changes_nothing() -> None:
    payload = {"run": {"phase": "match", "rival_builder": 1}, "other": [1, 2]}
    assert MIGRATIONS[9](json.loads(json.dumps(payload))) == payload


def test_a_hard_controller_match_plays_through_with_resets() -> None:
    """Seeded AI-vs-AI games with a Hard defense: resets happen, at most one a drive."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from measure_football_balance import _full_game

    resets = 0
    for seed in (3, 4):
        state, _ = _full_game(seed, DIFF.HARD)
        drive_resets = 0
        for event in state.match_events:
            if isinstance(event.action, DefensiveSchemeAction):
                drive_resets = 0
            if event.defense_reset is not None:
                drive_resets += 1
                resets += 1
                assert drive_resets == 1
                assert event.possession is A  # Team B (Hard) changes on Team A's drive
    assert resets > 0


def test_challenging_the_first_down_keeps_the_swapped_call_consistent() -> None:
    from src.engine.football_enums import FootballBonusCardAction

    deep = FootballCardCopy("a:play:deep", P.DEEP_PASS.value)
    challenge = FootballCardCopy("a:bonus:challenge", FootballBonusCardAction.CHALLENGE.value)
    spares = tuple(FootballCardCopy(f"a:play:spare{i}", P.RB_RUN.value) for i in range(3))
    cards = tuple(_card(card_id) for card_id in ("rb_run", "deep_pass", "screen_pass"))
    spare_calls = (_card("pa_pass"), _card("short_pass"))
    sim = FootballMatchSimulator(_match_state(
        team_a_offense_deck=FootballDeckState(
            (deep, challenge) + spares, hand=(deep, challenge), draw_pile=spares,
        ),
        team_b_defense_deck=FootballDeckState(
            cards + spare_calls, hand=cards, draw_pile=spare_calls,
        ),
    ))
    sim.rng = SequenceRNG((0.99,) * 50, (0.0,) * 50)
    sim.select_defensive_scheme(D.RB_RUN)
    sim.resolve_offensive_play(deep.copy_id)
    sim.reset_defense("b:defense:deep_pass")
    restored = sim.resolve_bonus_card(challenge.copy_id)
    # The play is undone but the card swap stays, so the swapped-in call stays in force.
    assert restored.down == 1 and restored.offense_field_position == 25.0
    assert restored.current_drive_defensive_scheme is D.DEEP_PASS
    assert active_scheme_copy_id(restored) == "b:defense:deep_pass"
    deck = restored.team_b_defense_deck
    assert "b:defense:rb_run" in {card.copy_id for card in deck.hand}
