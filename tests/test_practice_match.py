"""The practice match's rules (docs/rules/practice-match.md): the numbers shown are the numbers used."""

from collections import Counter
from dataclasses import replace
from random import Random

import pytest

from src.engine.football_enums import FootballCardFamily as F, FootballPosition as P
from src.engine.practice_match import DriveEnd, Event, Matchup, Phase, PracticeMatch, Result, Side
from src.engine.practice_rules import (
    DEFENDERS, EFFECTS, LEADS, OPPOSITES, PLAYS, PracticeCard, PracticeEffect as E, Rating, Situation, box,
    effect_line, play_rating, pushed, read_card, read_scheme, scheme_rating, scheme_yards,
)
from src.engine.practice_teams import BALANCED, PASS, RUN, TEAMS, pick_rival

FAMILIES = tuple(F)


def now(**changes) -> Situation:
    return Situation(**{"spot": 40, "clock": 400, "last_play": None, "uses": 0, "copies": 3, **changes})


def reading(family=F.INSIDE_RUN, effect=None, *, half_bars=8, scheme=None, power=50, against=50, **changes):
    return read_card(PracticeCard(1, family, effect), now(**changes), power=power, against=against,
                     half_bars=half_bars, scheme=scheme)


def fresh(family, **changes):
    return read_scheme(family, **{"used_last_drive": False, "wear_down": 0, **changes})


def step(match: PracticeMatch, rng: Random) -> list[Event]:
    """One decision, picked by ``rng``."""
    if match.phase is Phase.KICK:
        return match.kick()
    if match.phase is Phase.SCHEME:
        return match.choose_scheme(rng.choice(FAMILIES))
    if match.can_field_goal() and match.down == 4:
        return match.field_goal()
    if match.can_punt() and match.to_go > 5:
        return match.punt()
    return match.play(rng.choice(match.hand()).card.copy_id)


def play_out(seed: int, team=BALANCED) -> PracticeMatch:
    match, rng = PracticeMatch(team, pick_rival(seed), seed), Random(seed)
    while match.phase is not Phase.OVER:
        step(match, rng)
    return match


# -- schemes ---------------------------------------------------------------------------------------


def test_opposites_are_the_two_pairs():
    assert OPPOSITES[F.INSIDE_RUN] is F.DEEP_PASS and OPPOSITES[F.OUTSIDE_RUN] is F.SHORT_PASS
    assert all(OPPOSITES[OPPOSITES[play]] is play for play in FAMILIES)
    assert {LEADS[play]: DEFENDERS[play] for play in FAMILIES} == {
        P.O_LINE: P.D_LINE, P.RB: P.LINEBACKERS, P.QB: P.SAFETIES, P.WR: P.CORNERBACKS}


@pytest.mark.parametrize("family", FAMILIES)
def test_every_matrix_has_one_good_two_ok_and_one_bad_and_both_sides_agree(family):
    for ratings in ([play_rating(family, other) for other in FAMILIES],
                    [scheme_rating(family, other) for other in FAMILIES]):
        assert Counter(ratings) == {Rating.GOOD: 1, Rating.OK: 2, Rating.BAD: 1}
    assert play_rating(family, family) is Rating.BAD and scheme_rating(family, family) is Rating.GOOD
    assert play_rating(family, OPPOSITES[family]) is Rating.GOOD
    for other in FAMILIES:
        change = scheme_yards(fresh(other), family)
        assert play_rating(family, other) is (Rating.BAD if change < 0 else Rating.GOOD if change else Rating.OK)


@pytest.mark.parametrize("family", FAMILIES)
def test_each_scheme_stops_its_play_gives_to_the_opposite_and_is_even_with_the_rest(family):
    scheme = fresh(family)
    for play in FAMILIES:
        change = -5 if play is family else 4 if play is OPPOSITES[family] else 0
        assert scheme_yards(scheme, play) == change
        assert reading(play, scheme=scheme).push == change


def test_a_scheme_used_last_drive_is_two_bars_and_two_yards_weaker_until_rested():
    assert (fresh(F.DEEP_PASS).bars, fresh(F.DEEP_PASS).stops) == (4, 5)
    tired = read_scheme(F.DEEP_PASS, used_last_drive=True, wear_down=0)
    assert (tired.bars, tired.stops) == (2, 3)
    match = PracticeMatch(BALANCED, pick_rival(3), 3)
    for side in Side:
        team = match._teams[side]
        match._set_scheme(side, team.schemes()[0])
        assert [scheme.bars for scheme in team.schemes()] == [2, 4, 4, 4]
        match._set_scheme(side, team.schemes()[1])
        assert [scheme.bars for scheme in team.schemes()] == [4, 2, 4, 4]


# -- cards -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("effect, changes, bonus", [
    (E.GROWS, {"uses": 0}, 0), (E.GROWS, {"uses": 3}, 3),
    (E.COPIES, {"copies": 5}, 2), (E.COPIES, {"copies": 1}, 0),
    (E.REPEAT, {"last_play": F.INSIDE_RUN}, 2), (E.REPEAT, {"last_play": F.OUTSIDE_RUN}, 0), (E.REPEAT, {}, 0),
    (E.SWITCH, {"last_play": F.DEEP_PASS}, 2), (E.SWITCH, {"last_play": F.OUTSIDE_RUN}, 0), (E.SWITCH, {}, 0),
    (E.RED_ZONE, {"spot": 80}, 3), (E.RED_ZONE, {"spot": 79}, 0),
    (E.LAST_TWO, {"clock": 60}, 0), (E.WEAR_DOWN, {}, 0), (E.FRESH_LEGS, {}, 0),
])
def test_a_bonus_is_in_the_yards_as_soon_as_it_applies(effect, changes, bonus):
    card = reading(effect=effect, **changes)
    assert card.push == bonus and (card.low, card.high) == box(card.play, bonus)


def test_last_two_minutes_card_uses_half_the_clock():
    assert [reading(effect=E.LAST_TWO, clock=clock).seconds for clock in (121, 120, 5)] == [30, 15, 15]


def test_each_lost_bar_costs_ten_power_which_is_a_yard():
    for half_bars, lost in ((8, 0), (7, 0), (6, 1), (4, 2), (0, 4)):
        card = reading(half_bars=half_bars)
        assert (card.push, card.power, card.full_power) == (-lost, 50 - 10 * lost, 50)
    assert (reading(half_bars=4).low, reading(half_bars=4).high) == (2, 4)


def test_the_boxes_agreed_for_an_inside_run():
    def land(**changes):
        card = reading(**changes)
        return card.low, card.high

    assert land() == (4, 6)
    assert land(scheme=fresh(F.INSIDE_RUN)) == (1, 2)
    assert land(scheme=fresh(F.DEEP_PASS)) == (8, 9)
    assert land(power=50, against=100) == (1, 2) and land(power=100, against=50) == (8, 9)
    assert reading(power=100, against=100).push == 0  # only the gap counts


@pytest.mark.parametrize("family", FAMILIES)
def test_nothing_pushes_a_play_outside_its_range_and_the_chances_follow_the_box(family):
    play, cards = PLAYS[family], [pushed(reading(family), push) for push in range(-40, 41)]
    for card in cards:
        assert play.low <= card.low < card.high <= play.high
        assert card.turnover >= 1 and card.loss >= 1 and card.big_play >= 1
        assert card.turnover + card.miss + card.loss + card.big_play <= 100
        assert bool(card.miss) is not family.is_run
    for worse, better in zip(cards, cards[1:]):
        assert worse.low <= better.low and worse.high <= better.high and worse.big_play <= better.big_play
        assert all(getattr(worse, name) >= getattr(better, name) for name in ("turnover", "miss", "loss"))
    even, low, high = cards[40], cards[35], cards[45]
    assert (even.big_play, even.turnover, even.miss, even.loss) == (
        play.big_play, play.turnover, play.miss, play.loss)
    assert low.turnover > even.turnover > high.turnover and low.big_play < even.big_play < high.big_play


def test_the_plays_go_from_narrow_to_wide():
    inside, outside, short, deep = (PLAYS[play] for play in FAMILIES)
    widths = [play.high - play.low for play in (inside, outside, short, deep)]
    assert min(widths) == widths[0] and max(widths) == widths[3]
    assert short.low > outside.low and deep.low > inside.low and deep.high > short.high > outside.high > inside.high


def test_the_eight_effects_each_have_a_name_and_one_line():
    assert len(E) == 8 and set(EFFECTS) == set(E)
    assert effect_line(PracticeCard(1, F.DEEP_PASS, E.SWITCH)) == "+2 after a run"
    assert effect_line(PracticeCard(1, F.INSIDE_RUN, E.SWITCH)) == "+2 after a pass"


@pytest.mark.parametrize("effect, left", [(None, 4), (E.FRESH_LEGS, 6)])
def test_a_play_tires_its_player_one_bar_and_rests_the_others_half(effect, left):
    team = PracticeMatch(BALANCED, pick_rival(1), 1)._teams[Side.YOU]
    card = PracticeCard(99, F.INSIDE_RUN, effect)
    team.new_drive()
    team.hand[0], team.half_bars = card, dict.fromkeys(FAMILIES, 6)
    team.half_bars[F.DEEP_PASS] = 8
    team.use(card)
    assert team.half_bars == {F.INSIDE_RUN: left, F.OUTSIDE_RUN: 7, F.SHORT_PASS: 7, F.DEEP_PASS: 8}
    assert team.uses[99] == 1 and card not in team.hand and len(team.hand) == 4


def test_wear_down_shows_on_the_next_schemes_and_is_used_up_by_them():
    match = offense(BALANCED)
    team = match._teams[Side.YOU]
    team.hand[0] = card = PracticeCard(99, F.INSIDE_RUN, E.WEAR_DOWN)
    team.use(card)
    assert match.wear_down == 2 and [scheme.stops for scheme in match.schemes()] == [7, 7, 7, 7]
    match._set_scheme(Side.YOU, match.schemes()[0])
    assert match.your_scheme.stops == 7
    assert match.wear_down == 0 and [scheme.stops for scheme in match.schemes()] == [3, 5, 5, 5]


# -- teams and the rival ---------------------------------------------------------------------------------


def test_the_teams_have_ten_cards_and_four_or_five_specials_that_suit_them():
    assert [team.name for team in TEAMS] == ["BALANCED", "RUN", "PASS"]
    for team in TEAMS:
        assert len(team.cards) == 10 and len({card.copy_id for card in team.cards}) == 10
        assert len(team.specials) in (4, 5) and all(team.count(play) for play in FAMILIES)
    assert {card.effect for team in TEAMS for card in team.specials} == set(E)
    assert sum(RUN.count(play) for play in FAMILIES if play.is_run) == 7
    assert sum(PASS.count(play) for play in FAMILIES if not play.is_run) == 7


@pytest.mark.slow
def test_the_rivals_labels_are_true():
    plays, schemes = Counter(), Counter()
    for seed in range(80):
        match = play_out(seed)
        runs = [event.family.is_run for event in match.events if event.kind == "play" and event.side is Side.RIVAL]
        plays[runs.count(match.rival.run_heavy) * 2 >= len(runs)] += 1
        plays["label"] += runs.count(match.rival.run_heavy)
        plays["all"] += len(runs)
        blitzes = [family.is_run for family in match._rival_past]
        schemes["label"] += blitzes.count(match.rival.blitz_heavy)
        schemes["all"] += len(blitzes)
    assert plays[False] == 0
    assert plays["label"] / plays["all"] > 0.6 and schemes["label"] / schemes["all"] > 0.7


def test_the_rival_never_reads_the_users_scheme_or_hand():
    """Its first play of a drive is the same whatever the user picked or holds."""
    firsts = set()
    for family in FAMILIES:
        match = defense()
        match._teams[Side.YOU].hand = [PracticeCard(50 + n, family) for n in range(4)]
        firsts.add(match.choose_scheme(family)[0].family)
    assert len(firsts) == 1
    schemes = set()
    for family in FAMILIES:
        match = defense()
        match._teams[Side.YOU].hand = [PracticeCard(50 + n, family) for n in range(4)]
        match._schemes[Side.YOU] = fresh(family)
        match._new_drive(Side.YOU, 25)
        schemes.add(match._schemes[Side.RIVAL].family)
    assert len(schemes) == 1


# -- the numbers shown are the numbers used ----------------------------------------------------------------


def offense(team=BALANCED, seed=11) -> PracticeMatch:
    match = PracticeMatch(team, pick_rival(seed), seed)
    match._new_drive(Side.YOU, 25)
    return match


def defense(seed=11) -> PracticeMatch:
    match = PracticeMatch(BALANCED, pick_rival(seed), seed)
    match._new_drive(Side.RIVAL, 25)
    return match


@pytest.mark.slow
def test_every_play_lands_in_the_green_box_shown_in_whole_matches():
    checked = 0
    for seed in range(25):
        match, rng = PracticeMatch(TEAMS[seed % 3], pick_rival(seed), seed), Random(seed)
        while match.phase is not Phase.OVER:
            shown = {card.card.copy_id: card for card in match.hand()}
            if match.phase is not Phase.OFFENSE or match.can_punt():
                step(match, rng)
                continue
            before, card = match.scene(), rng.choice(list(shown.values()))
            event, = match.play(card.card.copy_id)
            room = 100 - before.spot
            if event.result is Result.GAIN:
                assert min(room, card.low) <= event.yards <= card.high
                checked += 1
            elif event.result is Result.BIG_PLAY:
                least, most = card.play.big_yards
                assert min(room, card.low + least) <= event.yards <= card.high + most
            elif event.result is Result.LOSS:
                assert max(1 - before.spot, -card.play.loss_yards[1]) <= event.yards <= 0
            else:
                assert event.yards == 0
            if event.result is not Result.MISS and event.after.half == before.half < 3 and before.clock > 200:
                assert before.clock - event.after.clock == card.seconds
    assert checked > 200


@pytest.mark.slow
@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("half_bars", (8, 2))
def test_the_chances_shown_match_thousands_of_plays(family, half_bars):
    match, card, dice, count = offense(), reading(family, half_bars=half_bars), Random(5), 20_000
    results = Counter(match.roll(card, dice)[0] for _ in range(count))
    for result, chance in ((Result.TURNOVER, card.turnover), (Result.MISS, card.miss), (Result.LOSS, card.loss),
                           (Result.BIG_PLAY, card.big_play)):
        assert 100 * results[result] / count == pytest.approx(chance, abs=1.5)


@pytest.mark.parametrize("family", FAMILIES)
def test_a_play_lands_evenly_on_every_yard_of_its_box(family):
    match, card, dice = offense(), reading(family), Random(3)
    rolls = Counter(yards for result, yards in (match.roll(card, dice) for _ in range(4000)) if result is Result.GAIN)
    assert set(rolls) == set(range(card.low, card.high + 1))
    assert max(rolls.values()) < 1.4 * min(rolls.values())


def test_the_field_goal_chance_shown_is_the_one_rolled():
    match, good = offense(), 0
    match.spot = 70
    distance, chance = match.field_goal_odds()
    assert distance == 40
    for _ in range(3000):
        match.spot, match.down, match.phase = 70, 4, Phase.OFFENSE
        match.game_clock_seconds, match.period, match.ball = 480, 1, Side.YOU
        good += match.field_goal()[0].good
    assert 100 * good / 3000 == pytest.approx(chance, abs=4)


# -- a match -----------------------------------------------------------------------------------------------


def test_the_same_seed_gives_the_same_match():
    assert play_out(7).events == play_out(7).events
    assert play_out(7).events != play_out(8).events


def test_a_match_follows_its_downs_drives_and_score():
    for seed in range(6):
        match = play_out(seed, TEAMS[seed % 3])
        for event, following in zip(match.events, match.events[1:]):
            assert event.after == following.before
        you, rival = match.score
        assert you != rival
        points = Counter()
        for event in match.events:
            points[event.side] += {DriveEnd.TOUCHDOWN: 7, DriveEnd.FIELD_GOAL: 3}.get(event.end, 0)
            if event.end is None:
                assert 1 <= event.after.down <= 4 and 0 < event.after.to_go <= 100 - event.after.spot
        assert (points[Side.YOU], points[Side.RIVAL]) == (you, rival)


def test_only_the_users_own_scheme_is_told_back():
    match = play_out(4)
    for event in match.events:
        assert (event.matchup is None) == (event.side is Side.YOU or event.kind != "play")
    match = defense()
    events = match.choose_scheme(F.INSIDE_RUN)
    words = {F.INSIDE_RUN: Matchup.STOPPED, F.DEEP_PASS: Matchup.BEATEN}
    assert all(event.matchup is words.get(event.family, Matchup.EVEN) for event in events if event.kind == "play")


def test_the_rivals_scheme_is_never_written_anywhere():
    """No event, card, scene, or printed match differs by more than yards when it changes."""
    seen = set()
    for family in FAMILIES:
        match = offense()
        match._schemes[Side.RIVAL] = fresh(family)
        cards = [card.card for card in match.hand()]
        seen.add(repr((cards, match.scene(), match.schemes(), match.your_scheme, match._teams[Side.RIVAL].team.name)))
        assert "SchemeReading" not in repr(match) + repr(match._teams[Side.RIVAL])
    assert len(seen) == 1


def test_a_rivals_defenders_vary_average_out_and_are_never_written():
    rivals = [pick_rival(seed) for seed in range(30)]
    assert len({rival.defense for rival in rivals}) > 8
    for rival in rivals:
        assert sorted(rival.defense) == [30, 40, 60, 70]
        assert "defense" not in repr(rival) and "power" not in repr(rival.team)
        assert [rival.team.power[position] for position in DEFENDERS.values()] == list(rival.defense)


def test_the_box_counts_the_rivals_defender_but_the_rivals_own_guess_does_not_count_yours():
    match, power = offense(), offense().rival.team.power
    match._schemes[Side.RIVAL] = fresh(F.INSIDE_RUN)
    for card in match.hand():
        family = card.card.family
        assert card.push == (50 - power[DEFENDERS[family]]) // 10 + scheme_yards(fresh(F.INSIDE_RUN), family)
    match = defense()
    match._teams[Side.YOU].team = replace(BALANCED, power=dict.fromkeys(BALANCED.power, 90))
    assert match._read_hand(Side.RIVAL, blind=True) == defense()._read_hand(Side.RIVAL, blind=True)


def test_choices_out_of_turn_are_refused():
    match = offense()
    for choice in (match.kick, match.punt, lambda: match.choose_scheme(F.INSIDE_RUN), lambda: match.play(999)):
        with pytest.raises(ValueError):
            choice()
