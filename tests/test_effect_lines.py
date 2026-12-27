"""The one line of every coach, perk, card, and service (``football_effect_lines``): its exact
approved words, its triggers, its numbers, and that a match's tag is gold exactly when the
effect counts (``football_effect_live``)."""

from __future__ import annotations

import re
from dataclasses import replace

import pygame
import pytest

from src.engine.football_card_effects import effect_reading, snap_situation
from src.engine.football_coaches import DEFENSIVE_COACHES, HEAD_COACHES, OFFENSIVE_COACHES, FootballCoachKind
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_effect_lines import (
    BYE_WEEK_LINE,
    CARD_LINES,
    CARD_UPGRADE_LINES,
    REMOVAL_LINE,
    RIVAL_TRIGGERS,
    TRIGGERS,
    bonus_line,
    coach_line,
    head_coach_line,
    payday_line,
    perk_line,
    player_upgrade_line,
    sponsor_line,
)
from src.engine.football_effect_live import (
    defense_coach_counts,
    defense_head_coach_counts,
    offense_coach_counts,
    offense_head_coach_counts,
    offense_perk_counts,
)
from src.engine.football_enums import (
    DefensiveSchemeAction as S,
    FootballBonusCardAction,
    FootballCardEffect,
    FootballCoachUpgradeKind as CK,
    FootballPlayerPerkKind as K,
    FootballPosition as Pos,
    OffensivePlayAction as P,
)
from src.engine.football_estimates import calculate_match_play_estimate
from src.engine.football_player_catalog import PLAYER_PERKS
from src.engine.football_roster import FootballCoachAssignment
from src.engine.football_rules import POWER_YARDAGE_MULTIPLIER
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG, PLAYER_UPGRADE_CATALOG
from src.ui import how_to_play
from src.ui.football_live_lines import live_facts
from tests.perk_helpers import A, B, simulator, snap, with_hand
from tests.test_football_coaches import _drive, _hired

COACHES = {card.card_id: card for card in COACH_UPGRADE_CATALOG}

HEAD_LINES = {
    "run_heavy": "RUN: +2 yards", "pass_heavy": "PASS: +2 yards", "many_plays": "NEW PLAY: +2 yards",
    "same_play": "REPEAT: +4 yards", "star_player": "SAME LEADER: +5 yards",
    "big_hand": "START OF DRIVE: Hold 4 cards, not 3",
    "big_saver": "START OF GAME: Every 6 unspent AP gives +1 yard a play (max +2)",
    "fourth_down": "4TH DOWN: +4 yards. Punts +5 yards. Field goals +5%",
    "run_wall": "RIVAL RUN: -1 yard", "pass_wall": "RIVAL PASS: -2 yards",
    "many_calls": "NEW DEFENSE: Rival plays -1 yard", "same_call": "SAME DEFENSE: Rival plays -2 yards",
    "takeaways": "RIVAL PLAY: +1% takeaway chance", "hand_raid": "RIVAL DRIVE: They hold 1 fewer card",
    "wear_down": "RIVAL PLAY: Their leader loses 1 extra energy", "last_line": "GOAL LINE: Rival plays -3 yards",
}
PERK_LINES = {
    K.BULLDOZER: "RUN: +2 yards", K.SKY_HIGH: "PASS: +2 yards", K.CLUTCH: "4TH DOWN: +6 yards",
    K.SPARK_PLUG: "FIRST DOWN: Draw 1 card", K.IRON_MAN: "ALWAYS: Never gets tired",
    K.HOME_RUN: "ALWAYS: +8% big play chance", K.CLOCK_KILLER: "AHEAD: Burn 12 extra seconds",
    K.BROKEN_RECORD: "REPEAT: +3 yards (max +6)", K.WILD_CARD: "NEW PLAY: +2 yards",
    K.MONEYBAGS: "START OF GAME: Every 2 unspent AP gives +1 yard (max +4)",
    K.BRICK_WALL: "RIVAL RUN: -3 yards", K.NO_FLY: "RIVAL PASS: -3 yards", K.CLOSER: "AHEAD: Rival plays -3 yards",
    K.PICKPOCKET: "3RD-DOWN STOP: Rival discards 1 card",
    K.BRUISER: "RIVAL PLAY: Their leader loses 1 extra energy", K.BALL_HAWK: "RIVAL PLAY: +3% takeaway chance",
    K.LAST_STAND: "GOAL LINE: Rival plays -3 yards", K.STUBBORN: "SAME DEFENSE: Rival plays -2 yards",
    K.SHAPESHIFTER: "NEW DEFENSE: Rival plays -3 yards",
    K.BOUNTY_HUNTER: "TAKEAWAY: +3 AP after the game (max +6)",
}


def _approved_tables() -> dict[str, str]:
    """Name -> line from the approved wording (docs/step31-wording-draft.md), without its stars."""
    from pathlib import Path

    text = (Path(__file__).parents[1] / "docs" / "step31-wording-draft.md").read_text()
    found: dict[str, str] = {}
    for row in text[text.index("## Assistant coaches"):text.index("## Bonus cards")].splitlines():
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        if len(cells) == 3 and cells[0].isdigit() and cells[2]:
            found[re.sub(r" \(was .*\)", "", cells[1])] = cells[2].removesuffix(" *")
    return found


def every_line() -> dict[str, object]:
    lines = {f"head {coach.coach_id}": head_coach_line(coach) for coach in HEAD_COACHES}
    lines |= {f"perk {kind.value}": perk_line(kind) for kind in PLAYER_PERKS}
    lines |= {f"coach {card.card_id}": coach_line(card.coach_upgrade_effect) for card in COACH_UPGRADE_CATALOG}
    lines |= {f"card {effect.value}": CARD_LINES[effect] for effect in FootballCardEffect}
    lines |= {f"bonus {action.value}": bonus_line(action) for action in FootballBonusCardAction}
    lines |= {f"upgrade {kind.value}": line for kind, line in CARD_UPGRADE_LINES.items()}
    lines |= {f"player {card.card_id}": player_upgrade_line(card.upgrade) for card in PLAYER_UPGRADE_CATALOG}
    return lines | {"removal": REMOVAL_LINE, "bye week": BYE_WEEK_LINE, "payday": payday_line(),
                    "sponsor": sponsor_line()}


# -- the words --------------------------------------------------------------------------------


def test_every_line_is_the_approved_one() -> None:
    assert {coach.coach_id: str(head_coach_line(coach)) for coach in HEAD_COACHES} == HEAD_LINES
    assert {kind: str(perk_line(kind)) for kind in PLAYER_PERKS} == PERK_LINES
    approved = _approved_tables()
    for card in COACH_UPGRADE_CATALOG:
        if card.card_id != "small_playbook":  # paused, and not in the document
            assert str(coach_line(card.coach_upgrade_effect)) == approved[card.name], card.name
    names = {
        FootballCardEffect.LATER_DOWNS: "3rd & 4th Down play", FootballCardEffect.THIRD_DOWN: "3rd & 4th Down defense",
        FootballCardEffect.SAME_LEAD: "Same Leader", FootballCardEffect.STRONG_EARLY: "1st 3 Snaps",
        FootballCardEffect.PUNISHES_REPEATS: "Repeats", FootballCardEffect.SAME_CALL: "Same Defense",
        FootballCardEffect.NEW_CALL: "New Defense", FootballCardEffect.TWO_MINUTE: "Last 2:00",
        FootballCardEffect.COMEBACK: "When Behind", FootballCardEffect.FIRST_DOWNS: "1st Downs",
    }
    for effect, line in CARD_LINES.items():
        assert str(line) == approved[names.get(effect, effect.value.replace("_", " ").title())], effect
    assert (str(payday_line()), str(sponsor_line())) == (
        "BUY: +1 AP for every 2 matching cards you own", "SHOP: +1 AP")


def test_every_line_uses_an_allowed_trigger_and_no_fraction_or_banned_word() -> None:
    used = set()
    for name, line in every_line().items():
        assert line.effect and not line.effect.endswith("."), name
        used.add(line.trigger)
        text = str(line)
        assert not re.search(r"\d\.\d|½|¼|\bcounter|\bscheme|\bSTA\b", text, re.IGNORECASE), (name, text)
        assert ("%" not in text or "power" not in text) or name in ("coach next_man_up", "coach deep_rotation"), text
    assert used - {None} == set(TRIGGERS)  # every trigger in How to Play is really used, and no other
    listed = [trigger for _heading, group in how_to_play.TRIGGER_GROUPS for trigger in group]
    assert sorted(listed) == sorted(TRIGGERS)


# Who has the ball when a trigger happens. Every trigger is in exactly one set.
MY_BALL = {"START OF DRIVE", "RUN", "PASS", "DEEP PASS", "REPEAT", "SWITCH", "NEW PLAY", "SAME LEADER", "EACH USE",
           "FIRST DOWN", "RED ZONE"}
RIVAL_BALL = {"RIVAL DRIVE", "RIVAL PLAY", "RIVAL RUN", "RIVAL PASS", "RIVAL REPEAT", "RIVAL FIRST DOWN",
              "3RD-DOWN STOP", "TAKEAWAY", "SAME DEFENSE", "NEW DEFENSE", "GOAL LINE"}
EITHER_BALL = {"ALWAYS", "START OF GAME", "HALFTIME", "SHOP", "BUY", "4TH DOWN", "3RD OR 4TH DOWN", "LAST 2:00",
               "AHEAD", "BEHIND", "TIRED"}
# The assistant coaches by the side that sets them off. Takeaway Spark is earned on defense (its
# words say it pays on your next drive).
DEFENSE_STAFF = {
    CK.DEFENSE_POWER_BOOST, CK.DEFENSE_STAMINA_BOOST, CK.DEFENSE_POWER_FLOOR, CK.DEFENSIVE_IDENTITY_YARDS,
    CK.RIVAL_RUN_LOSS, CK.RIVAL_PASS_INCOMPLETE, CK.RIVAL_RUN_FUMBLE, CK.RIVAL_PASS_SACK, CK.SAME_CALL_STREAK_YARDS,
    CK.CALL_VARIETY_YARDS, CK.TAKEAWAY_DRIVE_YARDS, CK.SHORT_HAND_YARDS, CK.TIRED_LEAD_YARDS,
    CK.ALLOWED_FIRST_DOWN_YARDS,
}
BOTH_STAFF = {CK.HALFTIME_TRAILING_POWER, CK.MAIN_LEAD_POWER, CK.SPECIAL_TEAMS, CK.SAVED_AP_POWER,
              CK.WIN_STREAK_POWER, CK.OTHER_COACHES_POWER}
OFFENSE_STAFF = {
    CK.OFFENSE_POWER_BOOST, CK.OFFENSE_STAMINA_BOOST, CK.OFFENSE_POWER_FLOOR, CK.OFFENSIVE_IDENTITY_YARDS,
    CK.OFFENSIVE_PLAY_CLOCK_DELTA, CK.OFFENSIVE_FAMILY_YARDAGE_DELTA, CK.INTERCEPTION_RISK_REDUCTION,
    CK.FOURTH_DOWN_PLAY, CK.FAMILY_VARIETY_YARDS, CK.FAMILY_SWITCH_YARDS, CK.DRIVE_FIRST_DOWN_YARDS,
    CK.SMALL_PLAYBOOK_YARDS, CK.RUN_STREAK_YARDS, CK.AFTER_COMPLETION_YARDS, CK.RUN_BIG_PLAY, CK.PASS_BIG_PLAY,
    CK.REPEAT_PLAY_ENERGY, CK.HAND_COUNT_YARDS,
}


def test_no_trigger_names_the_wrong_teams_ball() -> None:
    """A defense item never waits for your ball, nor an offense item for the rival's: START OF
    DRIVE on a defense card would name drives it does nothing on."""
    groups = (MY_BALL, RIVAL_BALL, EITHER_BALL)
    assert sorted(trigger for group in groups for trigger in group) == sorted(TRIGGERS)
    # A new kind of assistant coach must be put on a side here.
    staff = (OFFENSE_STAFF, DEFENSE_STAFF, BOTH_STAFF)
    assert sorted(kind.value for group in staff for kind in group) == sorted(kind.value for kind in CK)

    offense = {f"head {coach.coach_id}": head_coach_line(coach) for coach in OFFENSIVE_COACHES}
    defense = {f"head {coach.coach_id}": head_coach_line(coach) for coach in DEFENSIVE_COACHES}
    for kind, perk in PLAYER_PERKS.items():
        (offense if perk.offense else defense)[f"perk {kind.value}"] = perk_line(kind)
    for effect, line in CARD_LINES.items():
        used = {definition.effect for definition in (
            DEFENSIVE_SCHEME_CATALOG if effect.defensive else OFFENSIVE_PLAY_CATALOG).values()}
        assert effect in used, effect  # really a card of that side
        (defense if effect.defensive else offense)[f"card {effect.value}"] = line
    for card in COACH_UPGRADE_CATALOG:
        kind, line = card.coach_upgrade_effect.kind, coach_line(card.coach_upgrade_effect)
        if kind not in DEFENSE_STAFF:
            offense[f"coach {card.card_id}"] = line
        if kind not in OFFENSE_STAFF:
            defense[f"coach {card.card_id}"] = line
    assert {name: str(line) for name, line in offense.items() if line.trigger in RIVAL_BALL} == {}
    assert {name: str(line) for name, line in defense.items() if line.trigger in MY_BALL} == {}

    # A rival's public ones, told from your side: their offense works on their ball, their defense on yours.
    mine, theirs = MY_BALL | {"YOUR PLAY", "YOUR RUN", "YOUR PASS"}, RIVAL_BALL | {
        "RIVAL NEW PLAY", "RIVAL SAME LEADER"}
    told = {coach.coach_id: head_coach_line(coach, rival=True) for coach in HEAD_COACHES if not coach.secret}
    wrong = {coach.coach_id: str(told[coach.coach_id]) for coach in HEAD_COACHES if coach.coach_id in told
             and told[coach.coach_id].trigger in (mine if coach in OFFENSIVE_COACHES else theirs)}
    wrong |= {kind.value: str(perk_line(kind, rival=True)) for kind, perk in PLAYER_PERKS.items()
              if perk.offense and perk_line(kind, rival=True).trigger in mine}
    assert wrong == {}


def test_the_words_follow_the_engines_numbers() -> None:
    for card in COACH_UPGRADE_CATALOG:
        effect = card.coach_upgrade_effect
        other = (0.5 if effect.magnitude > 0.5 else effect.magnitude * 2) if abs(effect.magnitude) < 1 else (
            effect.magnitude + 1)
        assert effect.kind is CK.REPEAT_PLAY_ENERGY or (
            coach_line(replace(effect, magnitude=other)) != coach_line(effect)), card.card_id
    for coach in HEAD_COACHES:
        assert head_coach_line(replace(coach, value=coach.value + 1)) != head_coach_line(coach)
    for perk in PLAYER_PERKS.values():
        for key, value in perk.values.items():
            if key == "zone":  # GOAL LINE says where, in How to Play
                assert f"inside your {value:g}" in TRIGGERS["GOAL LINE"]
                continue
            assert re.search(rf"\b{value * 100 if key == 'chance' else value:g}\b", str(perk_line(perk.kind))), (
                perk.name, key)
    with pytest.raises(ValueError):
        coach_line(replace(COACHES["ground_game"].coach_upgrade_effect, magnitude=0.5))


def test_six_power_is_about_a_yard() -> None:
    assert how_to_play.POWER_PER_YARD == 6 and abs(6 * POWER_YARDAGE_MULTIPLIER - 1) < 0.05
    said = " ".join(text for _heading, texts in (*how_to_play.SECTIONS, *how_to_play.WORD_SECTIONS) for text in texts)
    assert said.count("6 power is worth about 1 yard") == 1


# -- a rival's ----------------------------------------------------------------------------------


def test_a_rivals_lines_are_told_from_the_humans_side_and_secret_ones_never() -> None:
    for coach in HEAD_COACHES:
        if coach.secret:
            assert coach.kind in (FootballCoachKind.SAME_CALL, FootballCoachKind.MANY_CALLS)
            with pytest.raises(ValueError):
                head_coach_line(coach, rival=True)
        else:
            line = head_coach_line(coach, rival=True)
            assert line.trigger in {*TRIGGERS, *RIVAL_TRIGGERS.values()}
    for perk in PLAYER_PERKS.values():
        if perk.offense:
            assert perk_line(perk.kind, rival=True)
        else:
            with pytest.raises(ValueError):
                perk_line(perk.kind, rival=True)
    said = {coach.coach_id: str(head_coach_line(coach, rival=True)) for coach in HEAD_COACHES if not coach.secret}
    assert (said["run_wall"], said["run_heavy"]) == ("YOUR RUN: -1 yard", "RIVAL RUN: +2 yards")
    assert said["last_line"] == "YOUR PLAY: Inside their 30, -3 yards"


# -- gold or gray -------------------------------------------------------------------------------


def _states(team):
    """``team`` on offense in ordinary spots: (name, simulator)."""
    for name, plays, changes in (
        ("first snap", (), {}),
        ("after a run", ("inside_run_rb",), {}),
        ("after a pass", ("short_pass_wr",), {}),
        ("fourth down", ("outside_run_wr",), {"down": 4, "yards_to_go": 2.0}),
        ("red zone, ahead", ("deep_pass_qb", "inside_run_rb"), {
            "offense_field_position": 85.0, f"{team.value}_score": 7}),
        ("behind, last 2:00", ("short_pass_wr", "short_pass_wr"), {
            "game_clock_seconds": 90, f"{(B if team is A else A).value}_score": 7}),
        ("after a first down", ("inside_run_rb:12",), {}),
        ("tired leaders", ("inside_run_rb", "inside_run_rb", "inside_run_rb"), {}),
    ):
        # Unspent AP before kickoff: 12 on both sides, for Big Saver, War Chest, and Moneybags.
        sim = simulator(offense=team, scheme=None, team_a_saved_ap=12, team_b_saved_ap=12)
        _drive(sim, B if team is A else A, "stop_deep_pass_dl", "stop_deep_pass_s")
        for play in plays:
            card, _colon, gain = play.partition(":")
            snap(sim, card, yards=float(gain or 2))
            sim.state = replace(sim.state, down=1, yards_to_go=10.0)
        sim.state = replace(sim.state, **changes)
        yield name, sim


def _numbers(state, play) -> tuple:
    estimate = calculate_match_play_estimate(state, play)
    return tuple(round(value, 9) for value in (
        estimate.yards_on_success, estimate.turnover_probability, estimate.loss_probability,
        estimate.incomplete_probability, estimate.breakaway_probability, estimate.matchup.offense,
        estimate.matchup.defense))


PLAYS = (P.INSIDE_RUN_RB, P.OUTSIDE_RUN_WR, P.SHORT_PASS_WR, P.DEEP_PASS_QB)
# What these change is not in a play's own numbers: draws, clock, energy, and hands.
ELSEWHERE = {CK.OFFENSIVE_PLAY_CLOCK_DELTA, CK.REPEAT_PLAY_ENERGY, CK.SPECIAL_TEAMS, CK.OFFENSE_STAMINA_BOOST,
             CK.DEFENSE_STAMINA_BOOST, CK.WIN_STREAK_POWER, CK.OTHER_COACHES_POWER, CK.SAVED_AP_POWER,
             CK.HALFTIME_TRAILING_POWER, CK.TAKEAWAY_DRIVE_YARDS}


@pytest.mark.slow
@pytest.mark.parametrize("team", (A, B), ids=("home", "away"))
def test_a_tag_is_gold_exactly_when_the_play_changes(team) -> None:
    """Every perk, head coach, and assistant coach that changes a play's numbers: gold if and
    only if the play's real numbers differ without it."""
    other, seen = (B if team is A else A), set()
    for name, sim in _states(team):
        state = replace(sim.state, team_a_coach_upgrades=(), team_b_coach_upgrades=())
        call = state.current_drive_defensive_scheme
        for play in PLAYS:
            plain = _numbers(state, play)
            for card in COACH_UPGRADE_CATALOG:
                effect = card.coach_upgrade_effect
                if effect.kind in ELSEWHERE:
                    continue
                attack = replace(state, **{f"{team.value}_coach_upgrades": (effect,)})
                gold = offense_coach_counts(attack, team, effect, play)
                assert gold == (_numbers(attack, play) != plain), (name, play, card.card_id)
                defend = replace(state, **{f"{other.value}_coach_upgrades": (effect,)})
                guarded = defense_coach_counts(defend, other, effect, call, play)
                assert guarded == (_numbers(defend, play) != plain), (name, play, card.card_id)
                seen |= {(card.card_id, gold or guarded)}
            for coach in OFFENSIVE_COACHES:
                _hired(sim, team, offense=coach.coach_id)
                hired = replace(state, **{team.value: getattr(sim.state, team.value)})
                gold = offense_head_coach_counts(hired, team, play)
                assert gold == (_numbers(hired, play) != plain), (name, play, coach.coach_id)
                seen.add((coach.coach_id, gold))
            for coach in DEFENSIVE_COACHES:
                hired = replace(state, **{other.value: replace(
                    getattr(state, other.value), coach_assignment=FootballCoachAssignment("big_hand", coach.coach_id))})
                gold = defense_head_coach_counts(hired, other, call, play)
                if coach.kind is not FootballCoachKind.WEAR_DOWN:  # it drains energy instead
                    assert gold == (_numbers(hired, play) != plain), (name, play, coach.coach_id)
                seen.add((coach.coach_id, gold))
            lead = OFFENSIVE_PLAY_CATALOG[play.value].lead
            for kind, perk in PLAYER_PERKS.items():
                if not perk.offense or kind in (K.IRON_MAN, K.SPARK_PLUG, K.CLOCK_KILLER):
                    continue
                roster = getattr(state, team.value)
                gifted = replace(state, **{team.value: replace(roster, players={
                    **roster.players, lead: replace(roster.players[lead], perks=(kind,))})})
                gold = offense_perk_counts(gifted, team, kind, play)
                assert gold == (_numbers(gifted, play) != plain), (name, play, kind)
                seen.add((kind.value, gold))
    # The spots above really tried both answers for the ones that come and go.
    for item in ("ground_game", "keep_the_chains", "vertical_threat", "heavy_legs", "balanced_attack", "same_play",
                 "fourth_down", "last_line", "many_plays", K.CLUTCH.value, K.BROKEN_RECORD.value, K.WILD_CARD.value):
        assert {(item, True), (item, False)} <= seen, item


def test_card_tags_read_the_effects_own_reading() -> None:
    from src.ui.football_card_tags import ON, play_tag

    for _name, sim in _states(A):
        for definition in OFFENSIVE_PLAY_CATALOG.values():
            if definition.effect is None or definition.lead is not Pos.RB:
                continue
            reading = effect_reading(definition.effect, snap_situation(sim.state, A), definition.action, None, None)
            if definition.effect not in (FootballCardEffect.GROWS, FootballCardEffect.COPIES):
                assert (play_tag(definition, sim.state).state == ON) == reading.active, definition.card_id


# -- secrecy --------------------------------------------------------------------------------------


def test_no_tag_or_line_of_mine_changes_with_the_rivals_call_or_secret_coach() -> None:
    pygame.init()
    from src.ui.football_card_tags import play_tag

    told = set()
    for call in (S.STOP_INSIDE_RUN_DL, S.STOP_DEEP_PASS_S, S.STOP_DEEP_PASS_DL_SAME_CALL, S.STOP_INSIDE_RUN_CB_TIRES):
        for defense in ("same_call", "many_calls"):
            sim = simulator(((Pos.RB, K.BULLDOZER),), (K.BRICK_WALL, K.STUBBORN, K.CLOSER), offense=A,
                            scheme="stop_deep_pass_dl")
            sim.state = replace(sim.state, team_a_coach_upgrades=tuple(
                COACHES[one].coach_upgrade_effect for one in ("ground_game", "card_counter", "open_field")))
            _hired(sim, A, offense="run_heavy")
            _hired(sim, B, defense=defense)
            sim.state = replace(sim.state, current_drive_defensive_scheme=call)
            with_hand(sim, A, ("inside_run_rb_copies", "deep_pass_qb"))
            told.add(tuple(
                (facts["perks"], facts["coach"], facts["staff"], play_tag(definition, sim.state))
                for definition in (OFFENSIVE_PLAY_CATALOG[card] for card in ("inside_run_rb_copies", "deep_pass_qb"))
                for facts in (live_facts(sim.state, definition),)))
    assert len(told) == 1


def test_my_defense_tags_wait_for_the_rivals_play() -> None:
    """RIVAL RUN and RIVAL PASS stay gray until the rival runs one: a gold tag never says what
    they are about to do."""
    sim = simulator((K.BRICK_WALL, K.NO_FLY), (), offense=B, scheme="stop_deep_pass_dl")
    from src.engine.football_effect_live import defense_perk_counts

    call = S.STOP_DEEP_PASS_DL
    kind = sim.state.team_a.players[DEFENSIVE_SCHEME_CATALOG[call.value].lead].perks
    assert kind == (K.BRICK_WALL,)
    assert not defense_perk_counts(sim.state, A, K.BRICK_WALL, call)
    assert defense_perk_counts(sim.state, A, K.BRICK_WALL, call, P.INSIDE_RUN_RB)
    assert not defense_perk_counts(sim.state, A, K.BRICK_WALL, call, P.DEEP_PASS_QB)
