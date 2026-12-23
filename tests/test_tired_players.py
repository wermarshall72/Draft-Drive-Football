"""Strategy build step 4 (docs/strategy-proposal.md §7): tired players.

Four bars per player, rebuilt from match events (docs/card-energy-redesign-proposal.md
§2); power kept = 1 - bars lost x 0.5 x (1 - effective stamina);
the blind estimate treats the rival's defenders as rested; your players' energy
on cards, the tooltip, and the in-match Depth Chart; "THEIR RB TIRED" on rival
snaps; and nothing that reveals the rival's defense call.
"""

from __future__ import annotations

import json
import random
from dataclasses import replace

import pygame
import pytest

from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballConversionAction,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_match_save import match_state_from_save_data, match_state_to_save_data
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_controller import FootballGameController
from src.engine.football_fatigue import (
    DEFENSE_BAR_COST,
    FULL_BARS,
    MIN_BARS,
    OFFENSE_BAR_COST,
    REST_BARS,
    average_drive_power,
    bars_text,
    energy_label,
    match_energy,
    player_power_kept,
    power_kept,
    team_energy,
)
from src.engine.football_perk_context import FootballPerkEstimateInputs
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
    defense_call_weights,
)
from src.engine.football_matchup import calculate_matchup_power
from src.engine.football_simulator import FootballMatchSimulator
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.ui.football_match_energy import tooltip_energy_line
from src.ui.football_match_events import outcome, why_line

from football_run_driver import new_controller, step
from test_football_simulator import SequenceRNG, _match_state, _roster

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
D = DefensiveSchemeAction
P = OffensivePlayAction
QB, RB, WR, OL = (FootballPosition.QB, FootballPosition.RB, FootballPosition.WR,
                  FootballPosition.O_LINE)
DL, LB, CB, S = (FootballPosition.D_LINE, FootballPosition.LINEBACKERS,
                 FootballPosition.CORNERBACKS, FootballPosition.SAFETIES)


def _sim(scheme: D = D.RB_RUN, *, stamina: float = 0.75, **overrides) -> FootballMatchSimulator:
    sim = FootballMatchSimulator(_match_state(
        team_a=_roster("Home", stamina=stamina), team_b=_roster("Away", stamina=stamina),
        **overrides,
    ))
    sim.rng = SequenceRNG((0.99,) * 200, (0.0,) * 200)
    sim.select_defensive_scheme(scheme)
    return sim


# -- the numbers --------------------------------------------------------------------------


def test_power_kept_by_bars_and_stamina() -> None:
    # A 50-stamina player: 100% / 75% / 50% / 25% at 4 / 3 / 2 / 1 bars.
    assert [power_kept(bars, 0.5) for bars in (4, 3, 2, 1)] == pytest.approx([1.0, 0.75, 0.5, 0.25])
    assert [power_kept(bars, 0.6) for bars in (4, 3, 2, 1)] == pytest.approx([1.0, 0.8, 0.6, 0.4])
    assert power_kept(2.5, 0.5) == pytest.approx(0.625)  # half bars count half
    assert power_kept(1.0, 1.0) == 1.0  # full stamina never tires
    assert power_kept(1.0, 0.0) == pytest.approx(0.10)  # never below 10%
    assert power_kept(0.0, 0.5) == pytest.approx(0.25)  # below the last bar counts as it


def test_labels_and_bar_text() -> None:
    assert [energy_label(bars) for bars in (4.0, 3.5, 2.0, 1.5, 1.0)] == ["FRESH", "", "", "TIRED", "TIRED"]
    assert [bars_text(bars) for bars in (4.0, 2.5, 1.0, 1.5)] == ["4 bars", "2½ bars", "1 bar", "1½ bars"]


def test_a_snap_costs_a_bar_and_rests_the_others() -> None:
    sim = _sim(D.RB_RUN)  # Run Fit: D-line + LB, a quarter bar
    sim.resolve_offensive_play(P.DEEP_PASS)
    energy = match_energy(sim.state)
    assert energy[(A, QB)] == energy[(A, WR)] == FULL_BARS - OFFENSE_BAR_COST
    assert energy[(A, RB)] == energy[(A, OL)] == FULL_BARS  # rest, capped at 4
    assert energy[(B, DL)] == energy[(B, LB)] == FULL_BARS - DEFENSE_BAR_COST
    assert energy[(B, CB)] == energy[(B, S)] == FULL_BARS


def test_every_defense_call_costs_a_quarter_bar() -> None:
    assert DEFENSE_BAR_COST == 0.25
    for call in D:  # plain and special calls alike (plan step 22H)
        sim = _sim(call)
        sim.resolve_offensive_play(P.DEEP_PASS)
        energy = match_energy(sim.state)
        contributors = DEFENSIVE_SCHEME_CATALOG[call.value].contributors
        assert {energy[(B, position)] for position in contributors} == {3.75}, call


def test_resting_gives_half_a_bar_and_nobody_drops_below_the_last() -> None:
    sim = _sim(D.RB_RUN, stamina=0.0)
    for _ in range(5):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
        sim.resolve_offensive_play(P.DEEP_PASS)
    assert team_energy(sim.state, A)[QB] == MIN_BARS
    sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
    sim.resolve_offensive_play(P.RB_RUN)  # the QB and WR sit out: +½ bar each
    energy = team_energy(sim.state, A)
    assert energy[QB] == energy[WR] == MIN_BARS + REST_BARS


def test_every_new_drive_starts_fresh() -> None:
    sim = _sim(D.RB_RUN, stamina=0.0)
    for _ in range(3):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
        sim.resolve_offensive_play(P.DEEP_PASS)
    assert team_energy(sim.state, A)[QB] == 1.0
    sim.state = replace(sim.state, awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
                        current_drive_defensive_scheme=None, down=1, yards_to_go=10.0)
    sim.select_defensive_scheme(D.SCREEN_PASS)
    assert set(match_energy(sim.state).values()) == {FULL_BARS}


def test_halftime_and_overtime_reset_everyone() -> None:
    sim = _sim(D.RB_RUN, stamina=0.0, game_clock_seconds=20)
    sim.resolve_offensive_play(P.DEEP_PASS)  # 28 s: the half ends on this snap
    assert sim.state.period == 2
    assert set(match_energy(sim.state).values()) == {FULL_BARS}
    tied = _sim(D.RB_RUN, stamina=0.0, game_clock_seconds=20, period=2)
    tied.resolve_offensive_play(P.DEEP_PASS)  # no score, still tied: overtime
    assert tied.state.period == 3
    assert set(match_energy(tied.state).values()) == {FULL_BARS}


def test_kicks_and_two_point_tries_cost_nothing_and_bonus_cards_give_a_bar() -> None:
    draw = FootballCardCopy("home:bonus:draw", FootballBonusCardAction.OFFENSIVE_DRAW.value)
    plays = tuple(FootballCardCopy(f"home:play:{i}", P.RB_RUN.value) for i in range(6))
    sim = _sim(D.RB_RUN, team_a_offense_deck=FootballDeckState(
        (draw,) + plays, hand=(draw,) + plays[:2], draw_pile=plays[2:],
    ))
    sim.resolve_offensive_play(P.RB_RUN)
    before = dict(match_energy(sim.state))
    sim.resolve_bonus_card(draw.copy_id)
    # A bonus card is not a snap: it costs nothing, but nobody plays during the
    # break, so every player on both teams gets a bar back (capped at four).
    assert dict(match_energy(sim.state)) == {
        key: min(FULL_BARS, bars + 1) for key, bars in before.items()
    }
    conversion = _sim(D.RB_RUN)
    conversion.resolve_offensive_play(P.DEEP_PASS)
    before = dict(match_energy(conversion.state))
    conversion.state = replace(
        conversion.state, awaited_action=FootballAwaitedAction.CONVERSION, conversion_team=A,
        offense_field_position=98.0, yards_to_go=2.0,
    )
    conversion.resolve_conversion(FootballConversionAction.TWO_POINT, P.DEEP_PASS)
    assert dict(match_energy(conversion.state)) == before


def test_effective_stamina_sets_the_power_each_bar_costs() -> None:
    boosts = tuple(
        FootballCoachUpgradeEffect(f"conditioning_{i}", FootballCoachUpgradeKind.OFFENSE_STAMINA_BOOST, 0.10)
        for i in range(5)
    )
    plain = _sim(D.RB_RUN, stamina=0.5)
    boosted = _sim(D.RB_RUN, stamina=0.5, team_a_coach_upgrades=boosts)
    for sim in (plain, boosted):
        sim.resolve_offensive_play(P.DEEP_PASS)
    # The same bars: stamina doesn't change how fast bars go...
    assert team_energy(plain.state, A)[QB] == team_energy(boosted.state, A)[QB] == 3.0
    # ...it changes the power each lost bar costs. +0.10 each, stacked to +0.30: 0.80.
    assert player_power_kept(plain.state, A, QB) == pytest.approx(0.75)
    assert player_power_kept(boosted.state, A, QB) == pytest.approx(power_kept(3.0, 0.80))
    capped = _sim(D.RB_RUN, stamina=0.9, team_a_coach_upgrades=boosts[:3])
    capped.resolve_offensive_play(P.DEEP_PASS)
    assert player_power_kept(capped.state, A, QB) == 1.0  # capped at 1.00 stamina
    # An offensive boost does not help the defense.
    assert player_power_kept(boosted.state, B, DL) == player_power_kept(plain.state, B, DL)


def test_energy_scales_power_after_flat_perk_power_and_before_coach_power() -> None:
    boost = FootballCoachUpgradeEffect(
        "two_minute_drill", FootballCoachUpgradeKind.OFFENSE_POWER_BOOST, 0.10,
    )
    roster = _roster("Home", stamina=0.5)
    inputs = FootballPerkEstimateInputs(power=(("offense", QB, 5.0),))
    matchup = calculate_matchup_power(
        roster, _roster("Away"), P.DEEP_PASS, D.RB_RUN,
        offense_energy={QB: 2.0, WR: FULL_BARS}, offense_coach_upgrades=(boost,), perk_inputs=inputs,
    )
    assert matchup.offense == pytest.approx(((10.0 + 5.0) * 0.5 + 10.0) * 1.10)
    with pytest.raises(ValueError):
        calculate_matchup_power(roster, roster, P.DEEP_PASS, D.RB_RUN, offense_energy={QB: 4.5})


def test_the_ai_shop_model_values_stamina_sensibly() -> None:
    assert average_drive_power(0.4) < average_drive_power(0.6) < average_drive_power(0.8)
    assert average_drive_power(1.0) == 1.0


# -- saves --------------------------------------------------------------------------------


def test_a_restored_match_rebuilds_the_same_energy() -> None:
    sim = _sim(D.RB_RUN, stamina=0.3)
    for play in (P.DEEP_PASS, P.TOSS_RUN, P.DEEP_PASS):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0)
        sim.resolve_offensive_play(play)
    restored = match_state_from_save_data(json.loads(json.dumps(match_state_to_save_data(sim.state))))
    assert dict(match_energy(restored)) == dict(match_energy(sim.state))


def test_a_mid_match_run_save_loads_and_plays_on() -> None:
    controller = new_controller(31)
    rng = random.Random(4)
    while controller.state.match is None or len(controller.state.match.match_events) < 25:
        assert step(controller, rng)
    data = json.loads(json.dumps(controller.to_save_data()))
    restored = FootballGameController.from_save_data(data)
    assert dict(match_energy(restored.state.match)) == dict(match_energy(controller.state.match))
    same = random.Random(9)
    other = random.Random(9)
    for _ in range(30):
        step(controller, same)
        step(restored, other)
    assert restored.to_save_data() == controller.to_save_data()


# -- the AI -------------------------------------------------------------------------------


def test_standard_steers_away_from_a_tired_contributor() -> None:
    sim = _sim(D.RB_RUN, stamina=0.0, possession=B)
    for _ in range(4):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
        sim.resolve_offensive_play(P.DEEP_PASS)
    bars = team_energy(sim.state, B)[QB]
    assert bars < FULL_BARS
    ai = FootballAI(B, FootballAIDifficulty.STANDARD, 1)
    assert ai._fatigue_play_bonus(sim.state, P.DEEP_PASS) == pytest.approx(0.35 * -3 * (FULL_BARS - bars))
    assert ai._fatigue_play_bonus(sim.state, P.RB_RUN) == 0.0  # the O-line and RB are fresh


def test_hard_sees_fatigue_in_its_estimate() -> None:
    fresh = _sim(D.RB_RUN, stamina=0.0, possession=B)
    tired = _sim(D.RB_RUN, stamina=0.0, possession=B)
    for _ in range(4):
        tired.state = replace(tired.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
        tired.resolve_offensive_play(P.DEEP_PASS)
    tired.state = replace(tired.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
    hard = FootballAI(B, FootballAIDifficulty.HARD, 1)
    tired_deep = calculate_blind_play_estimate(tired.state, P.DEEP_PASS, offense_side=B)
    fresh_deep = calculate_blind_play_estimate(fresh.state, P.DEEP_PASS, offense_side=B)
    assert tired_deep.components[0][1].matchup.offense < fresh_deep.components[0][1].matchup.offense
    assert hard._hard_play_score(tired.state, P.DEEP_PASS) < hard._hard_play_score(fresh.state, P.DEEP_PASS)


# -- the blind estimate and secrecy -------------------------------------------------------


def test_the_blind_estimate_treats_the_rivals_defenders_as_rested() -> None:
    sim = _sim(D.RB_RUN, stamina=0.0)
    for _ in range(5):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
        sim.resolve_offensive_play(P.DEEP_PASS)
    assert team_energy(sim.state, B)[DL] < FULL_BARS
    blind = calculate_blind_play_estimate(sim.state, P.RB_RUN)
    for (scheme, weight), (component_weight, component) in zip(
        defense_call_weights(sim.state, B), blind.components,
    ):
        assert weight == component_weight
        rested = calculate_match_play_estimate(sim.state, P.RB_RUN, scheme=scheme, rested_defense=True)
        assert component.matchup.defense == pytest.approx(rested.matchup.defense)
    # Resolution uses the real, tired defenders.
    real = calculate_match_play_estimate(sim.state, P.RB_RUN)
    rested = calculate_match_play_estimate(sim.state, P.RB_RUN, rested_defense=True)
    assert real.matchup.defense < rested.matchup.defense
    # The offense's own energy counts in the blind estimate.
    assert blind.components[0][1].matchup.offense == pytest.approx(
        calculate_match_play_estimate(
            sim.state, P.RB_RUN, scheme=defense_call_weights(sim.state, B)[0][0], rested_defense=True,
        ).matchup.offense
    )


def _swap_rival_calls(state, other: D):
    """The same match where every call the rival made on your drives is ``other``."""
    events = []
    drive_offense = None
    for event in state.match_events:
        if isinstance(event.action, D):
            drive_offense = event.possession
            if drive_offense is A:
                event = replace(event, action=other, card_id=other.value,
                                card_copy_id=f"away:test:defense:{other.value}")
        elif event.play_result is not None and drive_offense is A:
            event = replace(event, play_result=replace(event.play_result, defensive_scheme=other))
        events.append(event)
    swapped = replace(state, match_events=tuple(events))
    if swapped.possession is A and swapped.current_drive_defensive_scheme is not None:
        swapped = replace(swapped, current_drive_defensive_scheme=other)
    return swapped


def test_rival_calls_never_change_what_you_see() -> None:
    sim = _sim(D.RB_RUN, stamina=0.2)
    for play in (P.DEEP_PASS, P.RB_RUN, P.SCREEN_PASS, P.DEEP_PASS, P.TOSS_RUN):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
        sim.resolve_offensive_play(play)
    first = sim.state
    second = _swap_rival_calls(first, D.DEEP_PASS)
    # The rival's defenders really are tired differently...
    assert team_energy(first, B) != team_energy(second, B)
    # ...but nothing you can see changes.
    assert team_energy(first, A) == team_energy(second, A)
    for card_id in ("deep_pass", "rb_run", "screen_pass", "toss_run", "read_option", "pa_pass"):
        play = P(card_id)
        assert calculate_blind_play_estimate(first, play).expected_yards == pytest.approx(
            calculate_blind_play_estimate(second, play).expected_yards
        )
        positions = OFFENSIVE_PLAY_CATALOG[card_id].contributors
        assert tooltip_energy_line(first, positions) == tooltip_energy_line(second, positions)
    for index, (one, two) in enumerate(zip(first.match_events, second.match_events)):
        previous_one = first.match_events[index - 1] if index else None
        previous_two = second.match_events[index - 1] if index else None
        assert outcome(one, previous_one, "Home", "Away") == outcome(two, previous_two, "Home", "Away")
        assert why_line(first, index) == why_line(second, index)


# -- what you see -------------------------------------------------------------------------


def test_the_tooltip_names_the_contributor_keeping_the_least_power() -> None:
    sim = _sim(D.RB_RUN, stamina=0.5)
    for _ in range(2):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
        sim.resolve_offensive_play(P.DEEP_PASS)
    assert team_energy(sim.state, A)[QB] == 2.0
    assert tooltip_energy_line(sim.state, (QB, WR)) == "QB 2 bars: 50% power"  # equal: the first code
    assert tooltip_energy_line(sim.state, (OL, RB)) is None  # both fresh
    sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
    sim.resolve_offensive_play(P.RB_RUN)  # the QB rests half a bar; the RB loses a bar
    assert tooltip_energy_line(sim.state, (QB, RB)) == "QB 2½ bars: 62% power"


def test_the_hand_tooltip_carries_the_energy_line() -> None:
    from src.ui.football_match_hand import SECRET_DEFENSE_LINE, tooltip_lines

    sim = _sim(D.RB_RUN)
    estimate = calculate_blind_play_estimate(sim.state, P.DEEP_PASS)
    lines = tooltip_lines(sim.state, estimate, 28, "WR 2 bars: 50% power", "MOTION JUMP +8")
    assert lines[3:] == ("WR 2 bars: 50% power", "MOTION JUMP +8", SECRET_DEFENSE_LINE)
    assert len(tooltip_lines(sim.state, estimate, 28)) == 4


def _rival_snaps(stamina: float, scheme: D, plays: tuple[P, ...]):
    sim = _sim(scheme, stamina=stamina, possession=B)
    for play in plays:
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
        sim.resolve_offensive_play(play)
    return sim.state, len(sim.state.match_events) - 1


def test_why_names_a_tired_rival_contributor_after_a_stop() -> None:
    state, index = _rival_snaps(0.0, D.RB_RUN, (P.DEEP_PASS,) * 5)
    assert why_line(state, index) == "THEIR QB TIRED"
    # Your call stopping it comes first.
    state, index = _rival_snaps(0.0, D.DEEP_PASS, (P.DEEP_PASS,) * 5)
    assert why_line(state, index) == "RAN INTO YOUR CALL"
    # Energy at the snap: the first snap of a drive is fresh.
    state, index = _rival_snaps(0.0, D.RB_RUN, (P.DEEP_PASS,))
    assert why_line(state, index) == ""
    # Your own snaps still get no reason.
    sim = _sim(D.RB_RUN, stamina=0.0)
    for _ in range(5):
        sim.state = replace(sim.state, down=1, yards_to_go=10.0, offense_field_position=25.0)
        sim.resolve_offensive_play(P.DEEP_PASS)
    assert why_line(sim.state, len(sim.state.match_events) - 1) == ""


def test_the_in_match_depth_chart_draws_energy() -> None:
    from src.ui.football_match_energy import draw_energy_row

    pygame.font.init()
    surface = pygame.Surface((400, 200))
    for bars in (4.0, 2.5, 1.0):
        draw_energy_row(surface, pygame.Rect(10, 10, 200, 14), bars)



def test_a_five_line_hover_box_sits_beside_the_card_and_keeps_name_text_and_secret() -> None:
    """The longest play box with three variant boxes, beside a card anywhere in the hand
    (the narrowest card too): inside the hand, off the strip and the card, with the
    card's name, what it does, and the secret line always drawn whole."""
    from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
    from src.engine.football_enums import FootballCardUpgrade
    from src.ui.football_card_boxes import card_boxes, draw_card_boxes
    from src.ui.football_card_tags import plain_tag
    from src.ui.football_card_variants import card_variants
    from src.ui.football_match_layout import HAND_RECT, STRIP_RECT
    from src.ui.football_ui_kit import text_audit

    pygame.font.init()
    surface = pygame.Surface((1280, 720))
    play = max((definition for definition in OFFENSIVE_PLAY_CATALOG.values() if definition.effect),
               key=lambda definition: len(definition.description))
    lines = ("~2 yds expected", "~1.6% fumble", "21s clock",
             "RB tired (41%): −18% power", "Rival call: secret")
    boxes = card_boxes(play, card_variants(plain_tag(play), tuple(FootballCardUpgrade)), estimate=lines)
    for left, width in ((HAND_RECT.left, 72), (600, 116), (HAND_RECT.right - 72, 72)):
        card = pygame.Rect(left, HAND_RECT.top + 24, width, 202)
        with text_audit() as records:
            rects = draw_card_boxes(surface, boxes, card, area=HAND_RECT)
        assert len(rects) == 4
        for rect in rects:
            assert HAND_RECT.top <= rect.top and rect.bottom <= HAND_RECT.bottom, (left, rect)
            assert surface.get_rect().contains(rect), (left, rect)
            assert not rect.colliderect(STRIP_RECT) and not rect.colliderect(card), (left, rect)
        texts = [text for text, drawn, _container in records if rects[0].contains(drawn)]
        joined = " ".join(texts)
        assert texts[-1] == "Rival call: secret"
        assert all(word in joined for word in play.name.upper().split())
        assert all(word in joined for word in play.description.split()), (play.description, texts)
        for text, drawn, _container in records:
            assert "..." not in text and any(rect.contains(drawn) for rect in rects), (text, drawn)


def test_a_challenged_play_gives_back_the_bars_it_cost() -> None:
    """A human play inside a real drive costs its contributors a bar; accepting a
    Challenge on it puts everyone's bars back to what they were before it, plus
    the Challenge's own bar for everyone."""
    from src.engine.football_run_state import FootballHumanDecision
    from test_bonus_card_half_limit import (
        _NoTurnoverRng,
        _TurnoverRng,
        _controller_with_two_challenges,
        _put_in_hand,
    )

    controller, run, _challenges = _controller_with_two_challenges()
    simulator = controller._simulator
    # A real drive: the rival's defense call is on record before the human's snaps.
    events = simulator.state.match_events
    assert simulator.state.possession is A
    assert any(isinstance(event.action, DefensiveSchemeAction) and event.possession is A
               for event in events)
    # A first snap, so the bars before the challenged play are not all full.
    simulator.rng = _NoTurnoverRng(21)
    first = controller.choose_offensive_play(run.copy_id)
    assert first.human_decision is FootballHumanDecision.OFFENSIVE_PLAY
    before = dict(match_energy(first.match))
    assert before[(A, RB)] == before[(A, OL)] == FULL_BARS - OFFENSE_BAR_COST
    assert before != dict(match_energy(replace(first.match, match_events=())))

    _put_in_hand(controller, run)
    simulator.rng = _TurnoverRng(22)
    prompt = controller.choose_offensive_play(run.copy_id)
    assert prompt.human_decision is FootballHumanDecision.CHALLENGE
    played = match_energy(prompt.match)
    assert played[(A, RB)] == played[(A, OL)] == FULL_BARS - 2 * OFFENSE_BAR_COST
    assert dict(played) != before

    resumed = controller.respond_to_challenge(True)
    assert resumed.human_decision is FootballHumanDecision.OFFENSIVE_PLAY
    assert resumed.match.match_events[-1].reverses_event_sequences
    # The overturned play costs nothing; the Challenge itself, like every bonus
    # card, then gives both teams a bar back.
    assert dict(match_energy(resumed.match)) == {
        key: min(FULL_BARS, bars + 1) for key, bars in before.items()
    }
