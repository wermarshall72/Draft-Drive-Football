"""The 20 player perks: each works on what its player leads, only there, under its own
condition, up to its cap, and for both teams. Then what ends a drive and a half."""

from __future__ import annotations

import json
import random
from dataclasses import replace

import pytest

from src.engine.football_enums import (
    CALL_KEYS,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballConversionAction,
    FootballMatchStatus,
    FootballPosition,
    OffensivePlayAction,
    PLAY_KEYS,
)
from src.engine.football import FootballCardCopy, FootballMatchResult, FootballPerkActivation
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_estimates import calculate_blind_play_estimate, calculate_match_play_estimate
from src.engine.football_fatigue import team_energy
from src.engine.football_perk_context import offense_perk_effects, opponent, perk_history
from src.engine.football_player_catalog import DEFENSE_PERKS, OFFENSE_PERKS, PLAYER_PERKS
from src.engine.football_run_state import FootballRunPhase
from tests.football_run_driver import new_controller, step
from tests.perk_helpers import (
    A, B, K, ScriptedRNG, ensure_in_hand, fired, last_play, simulator, snap,
)

P, S, Pos = OffensivePlayAction, DefensiveSchemeAction, FootballPosition
SIDES = pytest.mark.parametrize("team", (A, B))


def _offense(team, *perks, scheme="stop_deep_pass_s", **overrides):
    """``team`` has the ball and the perks; the rival's safeties lead its call."""
    return simulator(perks if team is A else (), perks if team is B else (), offense=team, scheme=scheme, **overrides)


def _defense(team, *perks, scheme="stop_deep_pass_dl", **overrides):
    """``team`` defends with the perks; its D-line (the first defense perk) leads the call."""
    return simulator(perks if team is A else (), perks if team is B else (), offense=opponent(team),
                     scheme=scheme, **overrides)


def _yards(sim, play: str) -> float:
    """What the perks add to (or take from) the play's yards on a gain."""
    estimate = calculate_match_play_estimate(sim.state, P(play))
    bare = replace(sim.state, team_a=_bare(sim.state.team_a), team_b=_bare(sim.state.team_b))
    return round(estimate.yards_on_success - calculate_match_play_estimate(bare, P(play)).yards_on_success, 6)


def _bare(team):
    return replace(team, players={position: replace(player, perks=(), transfer=None)
                                  for position, player in team.players.items()})


def _ahead(team, points: int) -> dict:
    return {"team_a_score": points if team is A else 0, "team_b_score": points if team is B else 0}


def _v(kind, key="yards") -> float:
    return PLAYER_PERKS[kind].value(key)


# -- the main rule --------------------------------------------------------------------------


def _busy_state(sim):
    """A state in which every perk's own condition holds for whoever has it."""
    return replace(sim.state, down=4, yards_to_go=2.0, offense_field_position=85.0,
                   team_a_saved_ap=8, team_b_saved_ap=8)


@SIDES
@pytest.mark.parametrize("perk", OFFENSE_PERKS, ids=lambda perk: perk.kind.value)
def test_an_offense_perk_only_works_on_plays_its_player_leads(perk, team) -> None:
    sim = _offense(team, (Pos.RB, perk.kind), **_ahead(team, 3))
    snap(sim, "inside_run_wr", yards=3.0)
    state = _busy_state(sim)
    worked = {play for play in P if offense_perk_effects(state, team, play)}
    assert all(PLAY_KEYS[play].lead is Pos.RB for play in worked)
    assert bool(worked) is (perk.kind is not K.IRON_MAN)  # Iron Man changes no play
    for play in worked:
        [activation] = offense_perk_effects(state, team, play)
        assert (activation.kind, activation.team, activation.position) == (perk.kind, team, Pos.RB)
    assert not any(offense_perk_effects(state, opponent(team), play) for play in P)


@SIDES
@pytest.mark.parametrize("perk", DEFENSE_PERKS, ids=lambda perk: perk.kind.value)
def test_a_defense_perk_only_works_on_calls_its_player_leads(perk, team) -> None:
    """The same snaps, first under a call the D-line leads and then the linebackers'."""
    for scheme, leads in (("stop_deep_pass_dl", True), ("stop_deep_pass_lb", False)):
        found = []
        for play, down, roll in (("inside_run_rb", 1, ()), ("deep_pass_rb", 1, ()), ("inside_run_rb", 3, ()),
                                 ("inside_run_rb", 1, ("turnover",))):
            sim = _defense(team, (Pos.D_LINE, perk.kind), scheme="stop_deep_pass_s", **_ahead(team, 3))
            # A finished drive before this one, so there is a last call to repeat or change.
            snap(sim, "inside_run_rb", randoms=("turnover",))
            last = "stop_deep_pass_s" if perk.kind is K.STUBBORN else "stop_inside_run_s"
            _new_drive(sim, team, last, scheme)
            sim.state = replace(sim.state, down=down, yards_to_go=9.0, offense_field_position=85.0)
            snap(sim, play, yards=1.0, randoms=roll)
            found += fired(last_play(sim.state), perk.kind, team)
        assert bool(found) is leads, (perk.kind, scheme)
        assert all(item.position is Pos.D_LINE for item in found)


def _new_drive(sim, defense, last: str, scheme: str) -> None:
    """Start two rival drives: ``last``'s, then ``scheme``'s."""
    for call in (last, scheme):
        sim.state = replace(sim.state, possession=opponent(defense), current_drive_defensive_scheme=None,
                            awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME)
        ensure_in_hand(sim, defense, call, offensive=False)
        sim.select_defensive_scheme(S(call))


# -- offense --------------------------------------------------------------------------------


@SIDES
@pytest.mark.parametrize(("kind", "works", "not_on"), (
    (K.BULLDOZER, ("inside_run_qb", "outside_run_qb"), ("short_pass_qb", "deep_pass_qb", "inside_run_rb")),
    (K.SKY_HIGH, ("short_pass_qb", "deep_pass_qb"), ("inside_run_qb", "outside_run_qb", "deep_pass_rb")),
))
def test_bulldozer_helps_runs_and_sky_high_helps_passes(team, kind, works, not_on) -> None:
    sim = _offense(team, kind)
    assert [_yards(sim, play) for play in works] == [_v(kind)] * 2
    assert not any(_yards(sim, play) for play in not_on)
    snap(sim, works[0])
    assert [item.value for item in fired(last_play(sim.state), kind, team)] == [_v(kind)]


def test_yard_perks_count_on_a_gain_only() -> None:
    sim = _offense(A, K.SKY_HIGH)
    snap(sim, "short_pass_qb", randoms=("incomplete",))
    assert not fired(last_play(sim.state), K.SKY_HIGH)


@SIDES
def test_broken_record_grows_with_each_repeat_in_a_row_up_to_its_cap(team) -> None:
    sim = _offense(team, K.BROKEN_RECORD)
    step, cap = _v(K.BROKEN_RECORD), _v(K.BROKEN_RECORD, "cap")
    seen = [_yards(sim, "inside_run_qb")]
    for _ in range(3):  # whoever leads it, the play is the same one
        snap(sim, "inside_run_rb", yards=11.0)
        seen.append(_yards(sim, "inside_run_qb"))
    assert seen == [0, step, min(cap, 2 * step), min(cap, 3 * step)] and seen[-1] == cap
    assert _yards(sim, "outside_run_qb") == 0
    snap(sim, "short_pass_wr", yards=11.0)
    assert _yards(sim, "inside_run_qb") == 0  # the run of repeats ended


@SIDES
def test_wild_card_needs_a_play_not_yet_run_this_drive(team) -> None:
    sim = _offense(team, K.WILD_CARD, offense_field_position=20.0)
    assert _yards(sim, "inside_run_qb") == _v(K.WILD_CARD) == 2
    for play in ("outside_run_rb", "short_pass_rb"):
        snap(sim, play, yards=11.0)
        assert _yards(sim, "inside_run_qb") == 2  # it never grows
        assert _yards(sim, play.replace("rb", "qb")) == 0
    snap(sim, "inside_run_rb", yards=11.0)
    assert _yards(sim, "inside_run_qb") == 0


@SIDES
def test_spark_plug_draws_a_card_on_a_first_down_its_player_leads(team) -> None:
    for play, yards, draws in (("inside_run_qb", 11.0, 1), ("inside_run_qb", 4.0, 0), ("inside_run_rb", 11.0, 0)):
        sim = _offense(team, K.SPARK_PLUG)
        ensure_in_hand(sim, team, play)
        before = len(_hand(sim.state, team))
        snap(sim, play, yards=yards)
        assert len(_hand(sim.state, team)) == before + draws
        assert len(fired(last_play(sim.state), K.SPARK_PLUG, team)) == draws


@SIDES
def test_moneybags_reads_its_own_teams_unspent_ap_up_to_a_cap(team) -> None:
    step, cap = _v(K.MONEYBAGS, "step"), _v(K.MONEYBAGS, "cap")
    for saved in (0, 1, 2, 5, 8, 40):
        own = {"team_a_saved_ap" if team is A else "team_b_saved_ap": saved,
               "team_b_saved_ap" if team is A else "team_a_saved_ap": 0}
        sim = _offense(team, K.MONEYBAGS, **own)
        assert _yards(sim, "deep_pass_qb") == min(cap, saved // step * _v(K.MONEYBAGS))
        assert _yards(sim, "deep_pass_rb") == 0


@SIDES
@pytest.mark.parametrize(("points", "period", "roll", "works"), (
    (3, 1, (), True), (0, 1, (), False), (-3, 1, (), False), (3, 1, ("incomplete",), False), (3, 3, (), False),
))
def test_clock_killer_burns_time_while_ahead(team, points, period, roll, works) -> None:
    def used(*perks) -> int:
        score = _ahead(team, points) if points >= 0 else _ahead(opponent(team), -points)
        sim = _offense(team, *perks, period=period,
                       game_clock_seconds=800 if period < 3 else 240, **score)
        before = sim.state.game_clock_seconds
        snap(sim, "short_pass_qb", yards=4.0, randoms=roll)
        assert bool(fired(last_play(sim.state), K.CLOCK_KILLER, team)) is (bool(perks) and works)
        return before - sim.state.game_clock_seconds

    assert used(K.CLOCK_KILLER) - used() == (_v(K.CLOCK_KILLER, "seconds") if works else 0)


@SIDES
def test_clutch_is_for_fourth_down(team) -> None:
    sim = _offense(team, K.CLUTCH)
    for down in (1, 2, 3, 4):
        sim.state = replace(sim.state, down=down)
        assert _yards(sim, "inside_run_qb") == (_v(K.CLUTCH) if down == 4 else 0)
        assert _yards(sim, "inside_run_wr") == 0


@SIDES
def test_iron_man_never_loses_energy_and_changes_no_play(team) -> None:
    sim = _offense(team, K.IRON_MAN)
    assert _yards(sim, "inside_run_qb") == 0
    for _ in range(5):
        snap(sim, "inside_run_qb", yards=11.0)
    assert team_energy(sim.state, team)[Pos.QB] == 4.0
    other = _offense(team, (Pos.RB, K.IRON_MAN))
    for _ in range(5):
        snap(other, "inside_run_qb", yards=11.0)
    assert team_energy(other.state, team)[Pos.QB] < 4.0


@SIDES
def test_home_run_makes_big_plays_more_likely(team) -> None:
    sim, plain = _offense(team, K.HOME_RUN), _offense(team)
    for play in ("inside_run_qb", "deep_pass_qb", "inside_run_rb"):
        more = (calculate_match_play_estimate(sim.state, P(play)).breakaway_probability
                - calculate_match_play_estimate(plain.state, P(play)).breakaway_probability)
        assert more == pytest.approx(_v(K.HOME_RUN, "chance") if play.endswith("qb") else 0.0)


# -- defense --------------------------------------------------------------------------------


@SIDES
def test_brick_wall_stops_runs_and_no_fly_stops_passes(team) -> None:
    for kind, hurts, spares in ((K.BRICK_WALL, "outside_run_rb", "short_pass_wr"),
                                (K.NO_FLY, "deep_pass_qb", "inside_run_rb")):
        sim = _defense(team, kind)
        assert _yards(sim, hurts) == -_v(kind) and _yards(sim, spares) == 0
        snap(sim, hurts)
        assert fired(last_play(sim.state), kind, team)


@SIDES
def test_stubborn_and_shapeshifter_compare_this_call_with_the_last_drives(team) -> None:
    assert _v(K.SHAPESHIFTER) > _v(K.STUBBORN)
    for kind in (K.STUBBORN, K.SHAPESHIFTER):
        sim = _defense(team, kind)
        assert _yards(sim, "inside_run_rb") == 0  # no last drive yet
        for last, repeats in (("stop_deep_pass_cb", True), ("stop_short_pass_cb", False)):
            sim = _defense(team, kind)
            _new_drive(sim, team, last, "stop_deep_pass_dl")  # whoever led it, the same play
            works = repeats is (kind is K.STUBBORN)
            assert _yards(sim, "inside_run_rb") == (-_v(kind) if works else 0)
            # The rival's own defense never counts as "your last drive".
            assert perk_history(sim.state).last_call(opponent(team)) is None


@SIDES
@pytest.mark.parametrize(("down", "yards", "roll", "works"), (
    (3, 2.0, (), True), (3, 2.0, ("loss",), True), (3, 12.0, (), False), (2, 2.0, (), False),
    (3, 2.0, ("turnover",), False),
))
def test_pickpocket_takes_a_card_on_a_third_down_stop(team, down, yards, roll, works) -> None:
    sizes = []
    for perks in ((K.PICKPOCKET,), ()):
        sim = _defense(team, *perks)
        sim.state = replace(sim.state, down=down)
        snap(sim, "inside_run_rb", yards=yards, randoms=roll)
        assert bool(fired(last_play(sim.state), K.PICKPOCKET, team)) is (works and bool(perks))
        sizes.append(len(_hand(sim.state, opponent(team))))
    assert sizes[1] - sizes[0] == (1 if works else 0)


@SIDES
def test_bounty_hunter_earns_ap_for_takeaways_up_to_its_cap(team) -> None:
    ap, cap = int(_v(K.BOUNTY_HUNTER, "ap")), int(_v(K.BOUNTY_HUNTER, "cap"))
    sim = _defense(team, K.BOUNTY_HUNTER)
    earned = []
    for _ in range(3):
        snap(sim, "inside_run_rb", randoms=("turnover",))
        earned.append(perk_history(sim.state).bounty(team))
        _new_drive(sim, team, "stop_deep_pass_dl", "stop_deep_pass_dl")
    assert earned == [min(cap, count * ap) for count in (1, 2, 3)] and earned[-1] == cap
    assert perk_history(sim.state).bounty(opponent(team)) == 0


@SIDES
def test_a_fourth_down_stop_pays_no_bounty(team) -> None:
    """TAKEAWAY means an interception or a fumble (plan step 31B)."""
    sim = _defense(team, K.BOUNTY_HUNTER)
    sim.state = replace(sim.state, down=4, yards_to_go=9.0)
    snap(sim, "inside_run_rb", yards=1.0)
    assert last_play(sim.state).play_result.turnover_on_downs
    assert perk_history(sim.state).bounty(team) == 0 and not fired(sim.state, K.BOUNTY_HUNTER)


def test_a_play_a_challenge_reverses_earns_no_bounty() -> None:
    sim = _defense(B, K.BOUNTY_HUNTER)
    card = FootballCardCopy("bonus:challenge", FootballBonusCardAction.CHALLENGE.value)
    deck = sim.state.team_a_offense_deck
    sim.state = replace(sim.state, team_a_offense_deck=replace(
        deck, owned=deck.owned + (card,), hand=deck.hand + (card,)))
    snap(sim, "inside_run_rb", randoms=("turnover",))
    assert perk_history(sim.state).bounty(B) == _v(K.BOUNTY_HUNTER, "ap")
    sim.rng = ScriptedRNG()
    sim.resolve_bonus_card(card.copy_id)
    assert perk_history(sim.state).bounty(B) == 0


@SIDES
def test_closer_needs_the_lead(team) -> None:
    for score, works in ((_ahead(team, 1), True), (_ahead(team, 0), False), (_ahead(opponent(team), 7), False)):
        assert _yards(_defense(team, K.CLOSER, **score), "deep_pass_qb") == (-_v(K.CLOSER) if works else 0)


@SIDES
def test_last_stand_guards_its_own_thirty(team) -> None:
    for position, works in ((69.9, False), (70.0, True), (97.0, True)):
        sim = _defense(team, K.LAST_STAND, offense_field_position=position, yards_to_go=3.0)
        assert _yards(sim, "inside_run_rb") == (-_v(K.LAST_STAND) if works else 0)


@SIDES
def test_bruiser_tires_the_rivals_lead_faster(team) -> None:
    left = []
    for scheme in ("stop_deep_pass_dl", "stop_deep_pass_lb"):
        sim = _defense(team, K.BRUISER, scheme=scheme)
        snap(sim, "inside_run_rb", yards=3.0)
        left.append(team_energy(sim.state, opponent(team))[Pos.RB])
    assert left[1] - left[0] == pytest.approx(_v(K.BRUISER, "bars"))


@SIDES
def test_ball_hawk_makes_takeaways_more_likely(team) -> None:
    sim, plain = _defense(team, K.BALL_HAWK), _defense(team)
    for play in ("inside_run_rb", "deep_pass_qb"):
        more = (calculate_match_play_estimate(sim.state, P(play)).turnover_probability
                - calculate_match_play_estimate(plain.state, P(play)).turnover_probability)
        assert more == pytest.approx(_v(K.BALL_HAWK, "chance"))
    snap(sim, "inside_run_rb", randoms=("turnover",))
    assert fired(last_play(sim.state), K.BALL_HAWK, team)


# -- two perks, duplicates, tries, and previews -------------------------------------------------


def test_a_transfers_two_perks_both_work_and_duplicates_stay_on_their_own_cards() -> None:
    sim = _offense(A, (Pos.WR, K.BULLDOZER, K.CLUTCH), (Pos.QB, K.BULLDOZER))
    sim.state = replace(sim.state, down=4)
    assert _yards(sim, "inside_run_wr") == _v(K.BULLDOZER) + _v(K.CLUTCH)
    assert _yards(sim, "inside_run_qb") == _v(K.BULLDOZER)
    snap(sim, "inside_run_wr", yards=11.0)
    assert {(item.kind, item.position) for item in last_play(sim.state).perk_activations} == {
        (K.BULLDOZER, Pos.WR), (K.CLUTCH, Pos.WR)}


def test_no_perk_works_on_a_two_point_try() -> None:
    sim = simulator((K.SKY_HIGH, K.HOME_RUN), (K.NO_FLY, K.BALL_HAWK), scheme="stop_deep_pass_dl")
    for play in ("short_pass_qb", "inside_run_rb"):
        estimate = calculate_match_play_estimate(sim.state, P(play), is_conversion=True)
        assert estimate.player_perks == ()


def test_the_blind_estimate_has_your_perks_and_never_the_defenses() -> None:
    rival = tuple((position, first.kind, second.kind) for position, first, second in zip(
        (Pos.D_LINE, Pos.LINEBACKERS, Pos.CORNERBACKS, Pos.SAFETIES), DEFENSE_PERKS, DEFENSE_PERKS[4:]))
    sim, plain = _offense(A, K.SKY_HIGH, *rival), _offense(A, K.SKY_HIGH)
    sim = simulator((K.SKY_HIGH,), rival, scheme="stop_deep_pass_s")
    blind = calculate_blind_play_estimate(sim.state, P.DEEP_PASS_QB)
    assert [item.kind for item in blind.player_perks] == [K.SKY_HIGH]
    assert blind == calculate_blind_play_estimate(plain.state, P.DEEP_PASS_QB)
    assert calculate_blind_play_estimate(sim.state, P.DEEP_PASS_RB).player_perks == ()


def test_every_call_and_play_has_a_lead_a_perk_can_sit_on() -> None:
    assert {keys.lead for keys in CALL_KEYS.values()} | {keys.lead for keys in PLAY_KEYS.values()} == set(Pos)
    assert set(PLAYER_PERKS) == set(K) and len(OFFENSE_PERKS) == len(DEFENSE_PERKS) == 10
    assert all(OFFENSIVE_PLAY_CATALOG[play.value].lead is PLAY_KEYS[play].lead for play in P)


def _hand(state, side, offensive=True):
    return getattr(state, f"{side.value}_{'offense' if offensive else 'defense'}_deck").hand


# -- end-of-drive hand reset ---------------------------------------------------------------


def test_drive_end_trims_oversized_hands_at_random_into_the_discard() -> None:
    sim = simulator(scheme="stop_inside_run_dl")
    offense_before = _hand(sim.state, A)
    defense_before = _hand(sim.state, B, offensive=False)
    assert len(offense_before) == 6 and len(defense_before) == 6
    state = snap(sim, "deep_pass_qb", randoms=("turnover",))  # interception ends Team A's drive
    offense, defense = state.team_a_offense_deck, state.team_b_defense_deck
    assert len(offense.hand) == 3 and len(defense.hand) == 2
    # Six cards (the played one was replaced) trimmed to three: three go to the discard.
    trimmed = offense.discard_pile[1:]
    assert offense.discard_pile[0].card_id == "deep_pass_qb" and len(trimmed) == 3
    # Untouched hands (Team A defense, Team B offense) keep their size.
    assert len(state.team_a_defense_deck.hand) == 6 and len(state.team_b_offense_deck.hand) == 6
    again = simulator(scheme="stop_inside_run_dl")
    assert snap(again, "deep_pass_qb", randoms=("turnover",)).team_a_offense_deck == offense  # seeded


def test_drive_end_never_tops_up_a_short_hand() -> None:
    from tests.perk_helpers import deck

    tiny = deck("a:o", ("inside_run_rb", "deep_pass_qb", "short_pass_wr"), 1)
    sim = simulator(scheme="stop_inside_run_dl", a_decks={"offense": tiny, "defense": deck("a:d", ("stop_inside_run_dl",), 1)})
    state = snap(sim, "inside_run_rb", randoms=("turnover",))  # fumble
    # The played card replaced itself; the short hand is trimmed only, never refilled.
    assert len(state.team_a_offense_deck.hand) == 1 and len(state.team_a_offense_deck.draw_pile) == 1


def test_conversion_ends_the_scoring_drive_and_normalizes_both_hands() -> None:
    sim = simulator(scheme="stop_inside_run_dl", offense_field_position=90.0)
    state = snap(sim, "short_pass_wr", yards=12.0)
    assert state.awaited_action is FootballAwaitedAction.CONVERSION
    assert len(_hand(state, A)) == 6  # the try still belongs to the drive
    sim.rng = ScriptedRNG()
    state = sim.resolve_conversion(FootballConversionAction.EXTRA_POINT)
    assert len(_hand(state, A)) == 3 and len(_hand(state, B, offensive=False)) == 2


def test_draw_bonus_cards_and_kept_cards_only_last_for_the_drive() -> None:
    from src.engine.football_enums import FootballBonusCardAction
    from src.engine.football import FootballCardCopy

    sim = simulator((K.SPARK_PLUG,), scheme="stop_inside_run_dl")
    draw = FootballCardCopy("bonus:draw", FootballBonusCardAction.OFFENSIVE_DRAW.value)
    deck = sim.state.team_a_offense_deck
    sim.state = replace(sim.state, team_a_offense_deck=replace(
        deck, owned=deck.owned + (draw,), hand=deck.hand + (draw,)))
    sim.rng = ScriptedRNG()
    state = sim.resolve_bonus_card(draw.copy_id)
    assert len(_hand(state, A)) == 8  # replaced itself plus one extra
    state = snap(sim, "short_pass_qb", yards=11.0)  # a first down: Spark Plug draws one
    assert len(_hand(state, A)) >= 8
    state = snap(sim, "deep_pass_qb", randoms=("turnover",))  # the drive ends
    assert len(_hand(state, A)) == 3


# -- halftime: the drive ends and the second half opens with a kickoff -----------------------


def test_halftime_ends_the_drive_redeals_and_refreshes_half_limits() -> None:
    sim = simulator(scheme="stop_inside_run_dl", game_clock_seconds=40)
    snap(sim, "short_pass_wr", yards=8.0)
    state = snap(sim, "short_pass_wr", yards=3.0)  # the clock runs out
    kickoff = state.match_events[-1]
    assert state.period == 2 and kickoff.action.value == "kickoff"
    # Team A had the opening possession, so it kicks; Team B receives.
    assert kickoff.possession is B and state.possession is B
    assert state.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME
    assert state.current_drive_defensive_scheme is None
    assert len(_hand(state, A)) == 3 and len(_hand(state, B, offensive=False)) == 2


def test_the_team_that_did_not_receive_the_opening_kickoff_gets_the_second_half_ball() -> None:
    sim = simulator(scheme="stop_inside_run_dl", offense=B, game_clock_seconds=20, opening_possession=B)
    snap(sim, "inside_run_rb", yards=1.0)
    assert sim.state.period == 2 and sim.state.possession is A


def test_a_conversion_pending_at_the_end_of_the_half_still_resolves_first() -> None:
    sim = simulator(scheme="stop_inside_run_dl", offense_field_position=95.0, game_clock_seconds=10)
    state = snap(sim, "short_pass_wr", yards=12.0)
    assert state.period == 1 and state.awaited_action is FootballAwaitedAction.CONVERSION
    sim.rng = ScriptedRNG()
    state = sim.resolve_conversion(FootballConversionAction.EXTRA_POINT)
    actions = [event.action.value for event in state.match_events[-2:]]
    assert actions == ["extra_point", "kickoff"]
    # Only the halftime kickoff: Team A (the opening receiver) kicks to Team B.
    assert sum(event.action.value == "kickoff" for event in state.match_events) == 1
    assert state.period == 2 and state.possession is B


def test_a_perks_amount_is_saved_the_same_before_and_after_a_load() -> None:
    first = FootballPerkActivation(K.WILD_CARD, A, Pos.RB, 1)  # a whole number, however it is given
    data = json.dumps(first.to_save_data())
    assert json.dumps(FootballPerkActivation.from_save_data(json.loads(data)).to_save_data()) == data


def test_bounty_hunters_ap_arrives_once_after_the_game() -> None:
    controller, rng = new_controller(3), random.Random(3)
    while controller.state.phase is not FootballRunPhase.MATCH or not controller.state.match.match_events:
        step(controller, rng)
    shop, match = controller._require_shop(), controller.state.match
    ap, event = shop.remaining_ap, match.match_events[-1]
    bounty = FootballPerkActivation(K.BOUNTY_HUNTER, A, Pos.SAFETIES, 3)
    rivals = replace(bounty, team=B)
    match = replace(match, match_events=match.match_events + (
        replace(event, sequence=event.sequence + 1, perk_activations=(bounty, rivals)),), team_a_score=7, team_b_score=0,
        status=FootballMatchStatus.COMPLETED, awaited_action=None, current_drive_defensive_scheme=None,
        final_result=FootballMatchResult(7, 0, A, True))
    assert shop.remaining_ap == ap  # nothing during the game
    controller._record_match_result(match)
    assert shop.remaining_ap == ap + 3
    controller.enter_next_shop()
    assert controller._require_shop().remaining_ap == ap + 3 + 12
