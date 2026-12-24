"""Strategy build step 2 (docs/strategy-proposal.md §2): the rival learns your habits.

Every AI defense picks its drive-start call at random from its hand, leaning toward your
last 6 snaps: 25% on Easy, 50% on Standard, 75% on Hard. No difficulty always takes its
best guess. Only Hard may change its call mid-drive: once, silently, right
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
from src.engine.football_ai_settings import FootballAIDifficulty, HABIT_LEANS
from src.engine.football_habits import call_weights, recent_families
from src.engine.football_match_flow import active_scheme_copy_id, defense_reset_allowed
from src.engine.football_simulator import FootballMatchSimulator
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
    rival_hand: tuple[str, ...] = ("stop_inside_run_dl", "stop_deep_pass_s", "stop_short_pass_lb"),
    opening: D = D.STOP_INSIDE_RUN_DL,
    home_power: float = 10.0,
) -> FootballMatchSimulator:
    """The human (Team A) runs ``plays`` against the rival's ``opening`` call.

    Every catch is caught and every gain is the normal centre, so a Deep Pass
    against a run call makes a first down.
    """
    cards = tuple(_card(card_id) for card_id in rival_hand)
    spare = (_card("stop_deep_pass_dl"), _card("stop_outside_run_cb"))  # so the opening call is not reshuffled back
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
    sim = _human_drive((P.DEEP_PASS_QB,) * 4 + (P.INSIDE_RUN_RB,) * 4)
    families = recent_families(sim.state.match_events, A)
    assert families == (F.DEEP_PASS, F.DEEP_PASS, F.INSIDE_RUN, F.INSIDE_RUN, F.INSIDE_RUN,
                        F.INSIDE_RUN)
    assert recent_families(sim.state.match_events, B) == ()
    assert recent_families(sim.state.match_events, A, window=2) == (F.INSIDE_RUN,) * 2


def test_the_lean_is_a_quarter_half_and_three_quarters() -> None:
    assert HABIT_LEANS == {DIFF.EASY: 0.25, DIFF.STANDARD: 0.50, DIFF.HARD: 0.75}


def test_call_weights_follow_the_remembered_plays_and_small_stops() -> None:
    even = dict.fromkeys(F, 0.25)
    assert call_weights((), 0.75) == pytest.approx(even)  # nothing remembered: even
    assert call_weights((F.DEEP_PASS,) * 6, 0.0) == pytest.approx(even)
    # Six Deep Passes, smoothed by half a snap each: shares 6.5/8 and 0.5/8. A call is
    # worth its own play's share plus half the other play of its type.
    weights = call_weights((F.DEEP_PASS,) * 6, 0.75)
    deep, other = 6.5 / 8, 0.5 / 8
    assert weights[F.DEEP_PASS] == pytest.approx(0.0625 + 0.75 * (deep + other / 2) / 1.5)
    assert weights[F.SHORT_PASS] == pytest.approx(0.0625 + 0.75 * (other + deep / 2) / 1.5)
    assert weights[F.INSIDE_RUN] == weights[F.OUTSIDE_RUN] == pytest.approx(0.0625 + 0.75 * other)
    assert sum(weights.values()) == pytest.approx(1.0)
    assert min(weights.values()) > 0  # every call always has a chance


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


@pytest.mark.parametrize("difficulty", tuple(DIFF))
def test_the_call_is_a_weighted_draw_never_the_best_guess(difficulty: FootballAIDifficulty) -> None:
    hand = ("stop_inside_run_dl", "stop_deep_pass_s")
    state = _next_drive(_human_drive((P.DEEP_PASS_QB,) * 6), hand)
    ai = FootballAI(B, difficulty, 1)
    likes = call_weights((F.DEEP_PASS,) * 6, HABIT_LEANS[difficulty])
    expected = likes[F.DEEP_PASS] / (likes[F.DEEP_PASS] + likes[F.INSIDE_RUN])
    picks = [ai.choose_action(state) for _ in range(1000)]
    share = picks.count(D.STOP_DEEP_PASS_S) / len(picks)
    assert share == pytest.approx(expected, abs=0.065)  # 4 standard deviations
    assert 0.5 < share < 1.0


def test_the_call_leans_harder_on_harder_difficulties() -> None:
    likes = [call_weights((F.INSIDE_RUN,) * 6, HABIT_LEANS[d])[F.INSIDE_RUN]
             for d in (DIFF.EASY, DIFF.STANDARD, DIFF.HARD)]
    assert likes == sorted(likes) and likes[0] > 0.25 and likes[-1] < 0.6


def test_read_keys_leans_on_the_revealed_hand_instead() -> None:
    state = _next_drive(_human_drive((P.DEEP_PASS_QB,) * 6), ("stop_inside_run_dl", "stop_deep_pass_s"))
    ai = FootballAI(B, DIFF.HARD, 1)
    ai.revealed_rival_plays = lambda _state: (P.INSIDE_RUN_RB, P.INSIDE_RUN_RB_RED_ZONE)
    assert ai.call_likes(state) == call_weights((F.INSIDE_RUN,) * 2, 0.75)


# -- Hard's one change per drive ----------------------------------------------------------


def test_only_hard_changes_and_only_after_a_first_down() -> None:
    sim = _human_drive((P.DEEP_PASS_QB,))  # open: a first down
    assert defense_reset_allowed(sim.state)
    assert FootballAI(B, DIFF.STANDARD, 1).choose_defense_reset(sim.state) is None
    assert FootballAI(B, DIFF.EASY, 1).choose_defense_reset(sim.state) is None
    ai = FootballAI(B, DIFF.HARD, 1)
    choices = {ai.choose_defense_reset(sim.state) for _ in range(100)}
    # A weighted draw among the hand and the call in force (None: keep it).
    assert choices == {None, *(card.copy_id for card in sim.state.team_b_defense_deck.hand)}

    short = _human_drive((P.SHORT_PASS_WR,))  # a normal gain is short of 10
    assert short.state.down == 2 and not defense_reset_allowed(short.state)
    assert FootballAI(B, DIFF.HARD, 1).choose_defense_reset(short.state) is None


def test_the_change_swaps_cards_and_leaves_every_count_alone() -> None:
    sim = _human_drive((P.DEEP_PASS_QB,))
    before = sim.state
    deck_before = before.team_b_defense_deck
    after = sim.reset_defense("b:defense:stop_deep_pass_s")
    deck = after.team_b_defense_deck
    assert after.current_drive_defensive_scheme is D.STOP_DEEP_PASS_S
    assert (len(deck.hand), len(deck.draw_pile), len(deck.discard_pile)) == (
        len(deck_before.hand), len(deck_before.draw_pile), len(deck_before.discard_pile)
    )
    assert "b:defense:stop_inside_run_dl" in {card.copy_id for card in deck.hand}  # the old call is back
    assert "b:defense:stop_deep_pass_s" in {card.copy_id for card in deck.discard_pile}
    assert active_scheme_copy_id(after) == "b:defense:stop_deep_pass_s"
    # Recorded on the snap itself: no new event.
    assert len(after.match_events) == len(before.match_events)
    assert after.match_events[-1].defense_reset == ("stop_deep_pass_s", "b:defense:stop_deep_pass_s")


def test_once_per_drive() -> None:
    sim = _human_drive((P.DEEP_PASS_QB,))
    sim.reset_defense("b:defense:stop_deep_pass_s")
    assert not defense_reset_allowed(sim.state)
    sim.resolve_offensive_play(P.INSIDE_RUN_RB)
    sim.resolve_offensive_play(P.DEEP_PASS_QB)  # another first down
    assert sim.state.down == 1
    assert not defense_reset_allowed(sim.state)
    assert FootballAI(B, DIFF.HARD, 1).choose_defense_reset(sim.state) is None
    with pytest.raises(ValueError):
        sim.reset_defense("b:defense:stop_short_pass_lb")


def test_the_new_call_resolves_the_next_snap() -> None:
    sim = _human_drive((P.DEEP_PASS_QB,))
    sim.reset_defense("b:defense:stop_deep_pass_s")
    sim.resolve_offensive_play(P.DEEP_PASS_QB)
    result = sim.state.match_events[-1].play_result
    assert result.defensive_scheme is D.STOP_DEEP_PASS_S


# -- secrecy and saves --------------------------------------------------------------------


def test_nothing_the_human_sees_changes() -> None:
    plain = _human_drive((P.DEEP_PASS_QB,))
    changed = _human_drive((P.DEEP_PASS_QB,))
    changed.reset_defense("b:defense:stop_deep_pass_s")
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
    sim = _human_drive((P.DEEP_PASS_QB,))
    sim.reset_defense("b:defense:stop_deep_pass_s")
    data = json.loads(json.dumps(match_state_to_save_data(sim.state)))
    restored = match_state_from_save_data(data)
    assert restored == sim.state
    assert restored.match_events[-1].defense_reset == ("stop_deep_pass_s", "b:defense:stop_deep_pass_s")
    assert not defense_reset_allowed(restored)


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

    deep = FootballCardCopy("a:play:deep", P.DEEP_PASS_QB.value)
    challenge = FootballCardCopy("a:bonus:challenge", FootballBonusCardAction.CHALLENGE.value)
    spares = tuple(FootballCardCopy(f"a:play:spare{i}", P.INSIDE_RUN_RB.value) for i in range(3))
    cards = tuple(_card(card_id) for card_id in ("stop_inside_run_dl", "stop_deep_pass_s", "stop_short_pass_lb"))
    spare_calls = (_card("stop_deep_pass_dl"), _card("stop_outside_run_cb"))
    sim = FootballMatchSimulator(_match_state(
        team_a_offense_deck=FootballDeckState(
            (deep, challenge) + spares, hand=(deep, challenge), draw_pile=spares,
        ),
        team_b_defense_deck=FootballDeckState(
            cards + spare_calls, hand=cards, draw_pile=spare_calls,
        ),
    ))
    sim.rng = SequenceRNG((0.99,) * 50, (0.0,) * 50)
    sim.select_defensive_scheme(D.STOP_INSIDE_RUN_DL)
    sim.resolve_offensive_play(deep.copy_id)
    sim.reset_defense("b:defense:stop_deep_pass_s")
    restored = sim.resolve_bonus_card(challenge.copy_id)
    # The play is undone but the card swap stays, so the swapped-in call stays in force.
    assert restored.down == 1 and restored.offense_field_position == 25.0
    assert restored.current_drive_defensive_scheme is D.STOP_DEEP_PASS_S
    assert active_scheme_copy_id(restored) == "b:defense:stop_deep_pass_s"
    deck = restored.team_b_defense_deck
    assert "b:defense:stop_inside_run_dl" in {card.copy_id for card in deck.hand}
