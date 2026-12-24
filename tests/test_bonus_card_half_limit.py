"""Each bonus-card copy is once per half (overtime is one half).

A played copy stays in the discard pile and is left out of every draw and
reshuffle until the halftime or overtime redeal; a second copy of the same card
is still playable. Uses are rebuilt from the match events
(``used_bonus_copies``), never stored, so a restored match keeps them; a
Challenge's own event counts even though it reverses earlier events, and a bonus
card played before a challenged play stays used.
"""

from __future__ import annotations

import json
import random

from tests.football_run_driver import receive_opening_kickoff
from dataclasses import replace

import pytest

from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    OffensivePlayAction,
)
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import AI_BONUS_HOLD_UNTIL_SECONDS, FootballAIDifficulty
from src.engine.football_controller import FootballGameController
from src.engine.football_run_state import FootballHumanDecision
from src.engine.football_decks import starting_defensive_deck
from src.engine.football_perk_context import used_bonus_copies
from src.engine.football_simulator import FootballMatchSimulator
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER

from perk_helpers import A, B, full_decks, match

NON_CHALLENGE = tuple(
    action for action in FootballBonusCardAction if action is not FootballBonusCardAction.CHALLENGE
)


class _NoTurnoverRng(random.Random):
    def random(self) -> float:
        super().random()
        return 0.99

    def uniform(self, low: float, high: float) -> float:
        return (low + high) / 2


class _TurnoverRng(random.Random):
    def random(self) -> float:
        super().random()
        return 0.0

    def uniform(self, low: float, high: float) -> float:
        return (low + high) / 2


def _plays(prefix: str, count: int = 6) -> tuple[FootballCardCopy, ...]:
    actions = (
        OffensivePlayAction.INSIDE_RUN_RB, OffensivePlayAction.SHORT_PASS_WR, OffensivePlayAction.DEEP_PASS_OL,
        OffensivePlayAction.OUTSIDE_RUN_QB, OffensivePlayAction.DEEP_PASS_QB, OffensivePlayAction.OUTSIDE_RUN_WR,
    )
    return tuple(
        FootballCardCopy(f"{prefix}:play:{index}", actions[index % len(actions)].value)
        for index in range(count)
    )


def _bonus(prefix: str, action: FootballBonusCardAction, index: int = 0) -> FootballCardCopy:
    return FootballCardCopy(f"{prefix}:bonus:{action.value}:{index}", action.value)


def _offense(prefix: str, hand_bonus, *, draw_bonus=(), plays_in_hand: int = 2):
    plays = _plays(prefix)
    hand = tuple(hand_bonus) + plays[:plays_in_hand]
    draw = tuple(draw_bonus) + plays[plays_in_hand:]
    return FootballDeckState(hand + tuple(draw_bonus) + plays[plays_in_hand:], draw, hand), plays


def _defense(prefix: str) -> FootballDeckState:
    cards = starting_defensive_deck(prefix)
    return FootballDeckState(cards, cards[2:], cards[:2])


def _sim(a_offense=None, b_offense=None, *, possession=A, period=1, clock=800):
    a_offense = a_offense or _offense("human", ())[0]
    b_offense = b_offense or _offense("ai:t", ())[0]
    state = match(
        possession=possession,
        a_decks={"offense": a_offense, "defense": _defense("human")},
        b_decks={"offense": b_offense, "defense": _defense("ai:t")},
        period=period,
        game_clock_seconds=clock,
    )
    sim = FootballMatchSimulator(state)
    defending = state.team_b_defense_deck if possession is A else state.team_a_defense_deck
    sim.select_defensive_scheme(defending.hand[0].copy_id)
    return sim


def _force_into_hand(sim, card, side=A) -> None:
    field = f"{side.value}_offense_deck"
    deck = getattr(sim.state, field)
    sim.state = replace(sim.state, **{field: replace(
        deck,
        owned=deck.owned if card in deck.owned else deck.owned + (card,),
        hand=deck.hand + (card,),
        draw_pile=tuple(c for c in deck.draw_pile if c != card),
        discard_pile=tuple(c for c in deck.discard_pile if c != card),
    )})


def _zones(deck: FootballDeckState, card: FootballCardCopy) -> str:
    return "hand" if card in deck.hand else "draw" if card in deck.draw_pile else (
        "discard" if card in deck.discard_pile else "missing")


@pytest.mark.parametrize("action", NON_CHALLENGE)
def test_each_copy_is_once_per_half_and_a_second_copy_still_plays(action) -> None:
    for prefix, side in (("human", A), ("ai:t", B)):
        first, second = _bonus(prefix, action, 0), _bonus(prefix, action, 1)
        deck = _offense(prefix, (first, second))[0]
        sim = _sim(deck, possession=A) if side is A else _sim(b_offense=deck, possession=B)
        sim.resolve_bonus_card(first.copy_id)
        assert used_bonus_copies(sim.state, side) == {first.copy_id}
        # The other copy is not used: it plays too.
        sim.resolve_bonus_card(second.copy_id)
        assert used_bonus_copies(sim.state, side) == {first.copy_id, second.copy_id}
        offense = getattr(sim.state, f"{side.value}_offense_deck")
        assert _zones(offense, first) == _zones(offense, second) == "discard"
        # A used copy can never be played again this half.
        _force_into_hand(sim, first, side)
        with pytest.raises(ValueError, match="once per half"):
            sim.resolve_bonus_card(first.copy_id)


def test_different_cards_can_be_played_in_the_same_half() -> None:
    cards = tuple(_bonus("human", action) for action in NON_CHALLENGE)
    sim = _sim(_offense("human", cards)[0])
    for card in cards:
        sim.resolve_bonus_card(card.copy_id)
    assert used_bonus_copies(sim.state, A) == {card.copy_id for card in cards}
    assert used_bonus_copies(sim.state, B) == frozenset()


def test_the_rivals_use_does_not_block_mine() -> None:
    action = FootballBonusCardAction.OPPONENT_DISCARD
    mine, theirs = _bonus("human", action), _bonus("ai:t", action)
    sim = _sim(_offense("human", (mine,))[0], _offense("ai:t", (theirs,))[0], possession=B)
    sim.resolve_bonus_card(theirs.copy_id)
    assert used_bonus_copies(sim.state, B) == {theirs.copy_id}
    assert used_bonus_copies(sim.state, A) == frozenset()
    sim.state = replace(sim.state, possession=A, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY)
    sim.resolve_bonus_card(mine.copy_id)
    assert used_bonus_copies(sim.state, A) == {mine.copy_id}


def test_a_used_copy_stays_out_of_reshuffles_but_an_unplayed_one_comes_back() -> None:
    action = FootballBonusCardAction.OFFENSIVE_DRAW
    played, trimmed = _bonus("human", action, 0), _bonus("human", action, 1)
    plays = _plays("human", 3)
    # Draw pile empty; the other copy sits in the discard pile without being played.
    offense = FootballDeckState((played, trimmed) + plays, (), (played,) + plays[:2], (trimmed, plays[2]))
    sim = _sim(offense)
    sim.resolve_bonus_card(played.copy_id)
    sim.rng = _NoTurnoverRng(4)
    for _ in range(6):  # every snap reshuffles the small discard pile
        hand = sim.state.team_a_offense_deck.hand
        play = next(card for card in hand if card in plays)
        sim.resolve_offensive_play(play.copy_id)
        deck = sim.state.team_a_offense_deck
        assert _zones(deck, played) == "discard"
        if sim.state.possession is not A or sim.state.period != 1:
            break
    deck = sim.state.team_a_offense_deck
    # The unplayed copy was reshuffled in like any other card.
    assert _zones(deck, trimmed) in ("hand", "draw")


def test_uses_refresh_at_halftime() -> None:
    action = FootballBonusCardAction.OFFENSIVE_DRAW
    first = _bonus("human", action, 0)
    offense, plays = _offense("human", (first,))
    sim = _sim(offense, clock=15)
    sim.resolve_bonus_card(first.copy_id)  # 10 s
    sim.rng = _NoTurnoverRng(3)
    sim.resolve_offensive_play(plays[0].copy_id)  # the clock runs out: halftime
    assert sim.state.period == 2
    assert used_bonus_copies(sim.state, A) == frozenset()
    # The redeal brought the copy back into the deck (hand or draw pile).
    assert _zones(sim.state.team_a_offense_deck, first) in ("hand", "draw")
    deck = sim.state.team_a_offense_deck
    sim.state = replace(
        sim.state, possession=A, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
        current_drive_defensive_scheme=DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
        team_a_offense_deck=deck,
    )
    if first not in deck.hand:
        _force_into_hand(sim, first)
    sim.resolve_bonus_card(first.copy_id)
    assert used_bonus_copies(sim.state, A) == {first.copy_id}


def test_each_overtime_round_is_its_own_half() -> None:
    action = FootballBonusCardAction.DEFENSIVE_DRAW
    first, second = (_bonus("human", action, index) for index in range(2))
    # A use late in period 2 does not carry into overtime (the game is tied 0-0).
    offense, plays = _offense("human", (first,))
    sim = _sim(offense, period=2, clock=15)
    sim.resolve_bonus_card(first.copy_id)
    sim.rng = _NoTurnoverRng(3)
    sim.resolve_offensive_play(plays[0].copy_id)  # the clock runs out: overtime
    assert sim.state.period == 3
    assert used_bonus_copies(sim.state, A) == frozenset()
    # A use in overtime round 1 counts for the rest of that round only.
    offense, plays = _offense("human", (second,))
    sim = _sim(offense, period=3, clock=240)
    sim.resolve_bonus_card(second.copy_id)
    assert sim.state.match_events[-1].clock_seconds_used == 0  # no clock in overtime
    assert used_bonus_copies(sim.state, A) == {second.copy_id}
    _force_into_hand(sim, second)
    with pytest.raises(ValueError, match="once per half"):
        sim.resolve_bonus_card(second.copy_id)
    sim.state = replace(sim.state, period=4)  # round 2
    assert used_bonus_copies(sim.state, A) == frozenset()
    sim.resolve_bonus_card(second.copy_id)


def test_draws_never_bring_a_used_copy_back() -> None:
    action = FootballBonusCardAction.OFFENSIVE_DRAW
    bonus = _bonus("human", action)
    plays = _plays("human", 3)
    offense = FootballDeckState((bonus,) + plays, (), (bonus,) + plays[:2], plays[2:])
    sim = _sim(offense)
    sim.resolve_bonus_card(bonus.copy_id)  # replacement: the last play; extra: nothing
    deck = sim.state.team_a_offense_deck
    assert deck.hand == plays and deck.discard_pile == (bonus,) and deck.draw_pile == ()
    # Defensive Draw & Discard style extras or a later empty-hand fallback can't
    # pull it either: nothing is drawable, so the draw does nothing.
    assert not sim._draw_one_into_hand(A, offensive=True)
    assert sim.state.team_a_offense_deck == deck


def _controller_with_two_challenges():
    controller = FootballGameController(
        "Home", difficulty=FootballAIDifficulty.EASY,
        builder_seed=11, shop_seed=12, ai_seed=13, match_seed=14,
    )
    controller.hire_staff("run_heavy", "takeaways")
    for position in PLAYER_DRAFT_ORDER:
        controller.choose_player(position, 0)
    controller.finish_shop()
    receive_opening_kickoff(controller)
    simulator = controller._simulator
    deck = simulator.state.team_a_offense_deck
    run = next(card for card in deck.owned if card.card_id == OffensivePlayAction.INSIDE_RUN_RB.value)
    challenges = tuple(
        FootballCardCopy(f"human:prompt:challenge:{index}", FootballBonusCardAction.CHALLENGE.value)
        for index in range(2)
    )
    others = tuple(card for card in deck.owned if card != run)
    simulator.state = replace(simulator.state, team_a_offense_deck=FootballDeckState(
        deck.owned + challenges, others, (run,) + challenges,
    ))
    simulator.rng = _TurnoverRng(14)
    return controller, run, challenges


def _put_in_hand(controller, card) -> None:
    simulator = controller._simulator
    deck = simulator.state.team_a_offense_deck
    if card in deck.hand:
        return
    simulator.state = replace(simulator.state, team_a_offense_deck=replace(
        deck,
        hand=deck.hand + (card,),
        draw_pile=tuple(c for c in deck.draw_pile if c != card),
        discard_pile=tuple(c for c in deck.discard_pile if c != card),
    ))


def test_two_challenge_copies_challenge_twice_in_a_half_and_each_use_counts() -> None:
    controller, run, challenges = _controller_with_two_challenges()
    prompt = controller.choose_offensive_play(run.copy_id)
    assert prompt.human_decision is FootballHumanDecision.CHALLENGE
    resumed = controller.respond_to_challenge(True)
    assert resumed.human_decision is FootballHumanDecision.OFFENSIVE_PLAY
    # The use counts after the restore, though the Challenge event reverses the play.
    assert resumed.match.match_events[-1].reverses_event_sequences
    assert used_bonus_copies(resumed.match, A) == {challenges[0].copy_id}
    assert challenges[1] in resumed.match.team_a_offense_deck.hand

    _put_in_hand(controller, run)
    controller._simulator.rng = _TurnoverRng(15)
    again = controller.choose_offensive_play(run.copy_id)
    assert again.human_decision is FootballHumanDecision.CHALLENGE  # the second copy
    resumed = controller.respond_to_challenge(True)
    assert used_bonus_copies(resumed.match, A) == {c.copy_id for c in challenges}

    # Both copies are used: the next turnover gets no prompt.
    _put_in_hand(controller, run)
    controller._simulator.rng = _TurnoverRng(16)
    after = controller.choose_offensive_play(run.copy_id)
    assert after.match.match_events[-1].play_result.turnover
    assert after.human_decision is not FootballHumanDecision.CHALLENGE
    assert not after.challenge_available
    deck = after.match.team_a_offense_deck
    assert all(_zones(deck, c) == "discard" for c in challenges)


def test_a_bonus_card_played_before_a_challenged_play_stays_used() -> None:
    controller, run, challenges = _controller_with_two_challenges()
    draw = FootballCardCopy("human:prompt:draw", FootballBonusCardAction.OFFENSIVE_DRAW.value)
    simulator = controller._simulator
    deck = simulator.state.team_a_offense_deck
    simulator.state = replace(simulator.state, team_a_offense_deck=replace(
        deck, owned=deck.owned + (draw,), hand=deck.hand + (draw,)))
    controller.choose_offensive_play(draw.copy_id)
    _put_in_hand(controller, run)
    controller._simulator.rng = _TurnoverRng(14)
    controller.choose_offensive_play(run.copy_id)
    resumed = controller.respond_to_challenge(True)
    used = used_bonus_copies(resumed.match, A)
    assert draw.copy_id in used
    assert len(used & {c.copy_id for c in challenges}) == 1 and len(used) == 2


def _rival_sim(hand_ids, **overrides):
    hand = tuple(FootballCardCopy(f"ai:t:bonus:{i}:{card}", card) for i, card in enumerate(hand_ids))
    rest = full_decks("b")["offense"]
    offense = FootballDeckState(hand + rest.owned, draw_pile=rest.owned, hand=hand)
    state = match(possession=B, b_decks={"offense": offense, "defense": full_decks("b")["defense"]},
                  **overrides)
    sim = FootballMatchSimulator(state)
    sim.select_defensive_scheme(DefensiveSchemeAction.STOP_INSIDE_RUN_DL)
    return sim


def test_the_ai_plays_each_copy_once_one_per_snap() -> None:
    sim = _rival_sim(["opponent_discard", "opponent_discard", "inside_run_rb"])
    ai = FootballAI(B, FootballAIDifficulty.HARD, 3)
    first = ai.choose_bonus_card(sim.state)
    sim.resolve_bonus_card(first)
    assert ai.choose_bonus_card(sim.state) is None  # one per snap
    sim.rng = _NoTurnoverRng(8)
    sim.resolve_offensive_play(ai.choose_action(sim.state))
    assert sim.state.possession is B
    assert sim.state.awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY
    second = ai.choose_bonus_card(sim.state)  # the other copy is not used yet
    assert second is not None and second != first
    sim.resolve_bonus_card(second)
    assert used_bonus_copies(sim.state, B) == {first, second}
    assert not any(c.card_id == "opponent_discard" for c in sim.state.team_b_offense_deck.hand)


def test_the_ai_times_each_type() -> None:
    ai = FootballAI(B, FootballAIDifficulty.STANDARD, 3)
    # A discard goes at once (early in the half lasts longest).
    early = _rival_sim(["offensive_draw", "defensive_draw", "opponent_discard", "inside_run_rb"])
    assert ai.choose_bonus_card(early.state).endswith("opponent_discard")
    # Draws wait: 1st down at its own 40, a full defense hand, plenty of clock.
    held = _rival_sim(["offensive_draw", "defensive_draw", "inside_run_rb"])
    assert ai.choose_bonus_card(held.state) is None
    # Offensive Draw on 3rd down or inside the rival's 40.
    assert ai.choose_bonus_card(replace(held.state, down=3)).endswith("offensive_draw")
    assert ai.choose_bonus_card(
        replace(held.state, offense_field_position=65.0)).endswith("offensive_draw")
    # Defensive Draw once its own defense hand is short.
    defense = held.state.team_b_defense_deck
    short = replace(held.state, team_b_defense_deck=replace(
        defense, hand=defense.hand[:1], discard_pile=defense.discard_pile + defense.hand[1:]))
    assert ai.choose_bonus_card(short).endswith("defensive_draw")
    # Late in the half (or in overtime) a held Draw is spent, not wasted.
    assert ai.choose_bonus_card(replace(held.state, game_clock_seconds=AI_BONUS_HOLD_UNTIL_SECONDS)) is not None
    assert ai.choose_bonus_card(replace(held.state, period=3, game_clock_seconds=230)) is not None


def test_save_and_load_mid_half_keeps_the_uses() -> None:
    action = FootballBonusCardAction.OFFENSIVE_DRAW
    bonus = _bonus("human", action)
    plays = _plays("human", 3)
    offense = FootballDeckState((bonus,) + plays, (), (bonus,) + plays[:2], plays[2:])
    sim = _sim(offense)
    sim.resolve_bonus_card(bonus.copy_id)
    restored = FootballMatchSimulator.from_save_data(json.loads(json.dumps(sim.to_save_data())))
    assert used_bonus_copies(restored.state, A) == {bonus.copy_id}
    for each in (sim, restored):
        each.rng = _NoTurnoverRng(9)
        for _ in range(3):  # each snap reshuffles a discard pile that holds the used copy
            if each.state.possession is not A:
                break
            each.resolve_offensive_play(each.state.team_a_offense_deck.hand[0].copy_id)
            assert _zones(each.state.team_a_offense_deck, bonus) == "discard"
    assert restored.to_save_data() == sim.to_save_data()


def test_the_discard_pile_tags_a_used_copy() -> None:
    import pygame

    from src.ui.football_match_popups import USED_TAG, PopupState, draw_pile_popup

    assert USED_TAG == "USED · BACK AT HALFTIME"
    action = FootballBonusCardAction.OPPONENT_DISCARD
    bonus = _bonus("human", action)
    sim = _sim(_offense("human", (bonus,))[0])
    sim.resolve_bonus_card(bonus.copy_id)
    pygame.init()
    surface = pygame.Surface((1280, 720))
    popup = PopupState()
    popup.show("pile", "offense_discard")
    buttons = draw_pile_popup(surface, sim.state, popup, lambda: None)
    assert buttons and buttons[0].label.startswith("CLOSE")


# -- a bonus card whose 10 s run out the half ------------------------------------------
# Its event comes before the halftime redeal and the 2nd-half kickoff (or the
# overtime toss), so it is a use of the half it was played in, and its copy goes
# back in the deck at the redeal and is playable again.


def _bonus_index(sim, copy_id: str) -> int:
    events = sim.state.match_events
    return next(i for i, e in enumerate(events) if e.card_copy_id == copy_id
                and isinstance(e.action, FootballBonusCardAction))


@pytest.mark.parametrize("action", NON_CHALLENGE)
def test_a_human_bonus_card_that_runs_out_the_first_half_is_a_first_half_use(action) -> None:
    from src.engine.football_enums import FootballAutomaticAction
    from src.ui.football_match_events import CLOCK_RAN_OUT_NOTE, clock_note, outcome

    bonus = _bonus("human", action)
    offense, _ = _offense("human", (bonus,))
    sim = _sim(offense, clock=8)
    sim.resolve_bonus_card(bonus.copy_id)
    events = sim.state.match_events
    index = _bonus_index(sim, bonus.copy_id)
    assert events[index - 1].period == 1  # the bonus event follows the 1st half's last event
    assert events[index].clock_seconds_used == 8  # its real seconds
    assert events[index + 1].action is FootballAutomaticAction.KICKOFF  # then the 2nd-half kickoff
    assert events[index + 1].period == 2
    assert sim.state.period == 2
    assert used_bonus_copies(sim.state, A) == frozenset()
    assert _zones(sim.state.team_a_offense_deck, bonus) in ("hand", "draw")
    # The strip and the Play Log: "... · CLOCK RAN OUT · HALFTIME".
    note = clock_note(sim.state, index)
    assert note == CLOCK_RAN_OUT_NOTE
    line = outcome(events[index], events[index - 1], "HOME", "AWAY", clock=note)
    assert line.detail.endswith("CLOCK RAN OUT · HALFTIME")
    # Playable again in the 2nd half.
    sim.state = replace(
        sim.state, possession=A, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
        current_drive_defensive_scheme=DefensiveSchemeAction.STOP_INSIDE_RUN_DL,
    )
    if bonus not in sim.state.team_a_offense_deck.hand:
        _force_into_hand(sim, bonus)
    sim.resolve_bonus_card(bonus.copy_id)
    assert used_bonus_copies(sim.state, A) == {bonus.copy_id}


def test_a_bonus_card_that_ends_regulation_tied_comes_before_the_overtime_toss() -> None:
    from src.engine.football_enums import FootballCoinTossAction

    action = FootballBonusCardAction.OFFENSIVE_DRAW
    bonus = _bonus("human", action)
    offense, _ = _offense("human", (bonus,))
    sim = _sim(offense, period=2, clock=6)
    sim.resolve_bonus_card(bonus.copy_id)
    events = sim.state.match_events
    assert isinstance(events[-1].action, FootballBonusCardAction)  # nothing recorded after it yet
    assert events[-2].period == 2 and sim.state.period == 3
    assert sim.state.awaited_action is FootballAwaitedAction.COIN_TOSS
    assert used_bonus_copies(sim.state, A) == frozenset()  # not a round-1 use
    sim.resolve_coin_toss(FootballCoinTossAction.CALL_HEADS)
    assert sim.state.match_events[-1].action is FootballCoinTossAction.CALL_HEADS
    assert used_bonus_copies(sim.state, A) == frozenset()
    assert _zones(sim.state.team_a_offense_deck, bonus) in ("hand", "draw")


def _forced_sim(side, clock: int, period: int = 1):
    """``side``'s bonus-only hand at its own 20 (no field goal), ``clock`` s left."""
    prefix = "human" if side is A else "ai:t"
    hand = (_bonus(prefix, FootballBonusCardAction.OFFENSIVE_DRAW),
            _bonus(prefix, FootballBonusCardAction.BREATHER))
    offense, _ = _offense(prefix, hand, plays_in_hand=0)
    kwargs = {"a_offense": offense} if side is A else {"b_offense": offense}
    sim = _sim(**kwargs, possession=side, period=period, clock=clock)
    sim.state = replace(sim.state, offense_field_position=20.0)
    return sim, hand


@pytest.mark.parametrize("side", (A, B))
def test_the_ai_forced_bonus_card_at_the_end_of_the_half_works_for_both_teams(side) -> None:
    from src.engine.football_bonus_cards import bonus_card_required

    sim, hand = _forced_sim(side, clock=7)
    assert bonus_card_required(sim.state, side)
    ai = FootballAI(side, FootballAIDifficulty.STANDARD, 5)
    assert not ai.wants_early_field_goal(sim.state)  # a 90-yard try
    copy_id = ai.choose_bonus_card(sim.state)
    assert copy_id in {card.copy_id for card in hand}
    sim.resolve_bonus_card(copy_id)
    assert sim.state.period == 2
    assert used_bonus_copies(sim.state, side) == frozenset()
    deck = getattr(sim.state, f"{side.value}_offense_deck")
    assert all(_zones(deck, card) in ("hand", "draw") for card in hand)


@pytest.mark.slow
def test_a_save_after_a_bonus_card_ends_the_half_continues_identically() -> None:
    sys_path_scripts()
    from measure_football_balance import _play_out

    sim, hand = _forced_sim(A, clock=7)
    sim.resolve_bonus_card(hand[0].copy_id)  # the 1st half ends on the bonus card
    restored = FootballMatchSimulator.from_save_data(json.loads(json.dumps(sim.to_save_data())))
    assert restored.to_save_data() == sim.to_save_data()
    ais = lambda: (FootballAI(A, FootballAIDifficulty.STANDARD, 1),  # noqa: E731
                   FootballAI(B, FootballAIDifficulty.HARD, 2))
    first = _play_out(sim.state, ais())
    second = _play_out(restored.state, ais())
    assert first == second and first.final_result is not None


def sys_path_scripts() -> None:
    import sys
    from pathlib import Path

    scripts = str(Path(__file__).resolve().parents[1] / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)


@pytest.mark.parametrize("side", (A, B))
@pytest.mark.parametrize("opening", (A, B))
@pytest.mark.parametrize("action", (
    FootballBonusCardAction.OFFENSIVE_DRAW,
    FootballBonusCardAction.OPPONENT_DISCARD,
    FootballBonusCardAction.BREATHER,
))
def test_a_bonus_line_that_runs_out_the_half_names_the_team_that_played_it(side, opening, action) -> None:
    from src.ui.football_match_events import bonus_owner, clock_note, outcome

    prefix = "human" if side is A else "ai:t"
    bonus = _bonus(prefix, action)
    offense, _ = _offense(prefix, (bonus,))
    sim = _sim(**({"a_offense": offense} if side is A else {"b_offense": offense}),
               possession=side, clock=8)
    sim.state = replace(sim.state, opening_possession=opening)
    sim.resolve_bonus_card(bonus.copy_id)
    match_state = sim.state
    index = _bonus_index(sim, bonus.copy_id)
    assert bonus_owner(match_state, index) is side
    events = match_state.match_events
    line = outcome(events[index], events[index - 1], "HOME", "AWAY",
                   clock=clock_note(match_state, index), owner=bonus_owner(match_state, index))
    mine, theirs = ("HOME", "AWAY") if side is A else ("AWAY", "HOME")
    assert line.detail.endswith("HALFTIME")
    assert ("STA" in line.detail) is (side is A)  # never on a rival's line
    if action is FootballBonusCardAction.OPPONENT_DISCARD:
        assert line.detail.startswith(f"{theirs} DISCARDED A DEFENSE CALL")
    else:
        assert line.detail.startswith(mine) and theirs not in line.detail
