"""A snap looks exactly the same whatever the rival called, and whoever leads the call.

The same snap, with the same yards, is replayed once for each of eight rival calls: each of
the four plays stopped twice, by two leads, each lead twice (plan steps 24A and 25). Every
rival defender has two perks, and the call's lead has theirs fire on the snap. Every frame
(the choice before it with a card's hover box open, the replay, the screen after it, and the
Play Log) must match pixel for pixel, so no word, color, or timing gives the call away.

The two deliberate exceptions, Pickpocket and Bruiser, are left out of the pictures: they
have their own tests in tests/test_secret_defense.py.
"""

from __future__ import annotations

import os
import random
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.engine.football import FootballPerkActivation
from src.engine.football_coaches import FootballCoachPair, coach_for_id
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    CALL_KEYS,
    DefensiveSchemeAction,
    FootballPlayerPerkKind as K,
    FootballPosition,
    FootballTeamSide,
    FootballTransferTier,
)
from src.engine.football_estimates import calculate_match_play_estimate
from src.engine.football_head_coaches import secret_coach_yards
from src.engine.football_perk_context import perk_history
from src.engine.football_player_catalog import PLAYER_PERKS
from src.engine.football_roster import FootballCoachAssignment, FootballPlayer
from src.engine.football_run_state import FootballHumanDecision, FootballRunPhase
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG
from src.ui import football_match_field, frame_clock, player_art
from src.ui.football_ai_team_colors import NEUTRAL_OPPONENT, opponent_colors
from src.ui.football_lead_scene import look_head, rival_look
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.football_shop_header import RIVAL_RECT
from src.ui.player_art import PLAIN_HELMET, player_sprite
from tests.football_run_driver import new_controller, step
from tests.test_football_desktop import _new_desktop, _start_run, _surface

DEFENDERS = (FootballPosition.D_LINE, FootballPosition.LINEBACKERS,
             FootballPosition.CORNERBACKS, FootballPosition.SAFETIES)
SHOWN_BY_NOTHING = (  # each defender's two perks: every one but Pickpocket and Bruiser
    (K.BRICK_WALL, K.NO_FLY), (K.STUBBORN, K.SHAPESHIFTER), (K.CLOSER, K.LAST_STAND), (K.BOUNTY_HUNTER, K.BALL_HAWK))


def _calls() -> list[DefensiveSchemeAction]:
    """Eight plain calls: every play twice, every lead twice."""
    plain = {(key.family, key.lead): call for call, key in CALL_KEYS.items() if key.effect is None}
    families = list(dict.fromkeys(family for family, _lead in plain))
    return [plain[family, DEFENDERS[(index + shift) % 4]]
            for shift in (0, 1) for index, family in enumerate(families)]


def _a_human_snap(ready=lambda state: True):
    """The states around one of the human's snaps, a few plays into a real match."""
    controller, rng = new_controller(1), random.Random(1)
    while True:
        before = controller.state
        assert step(controller, rng)
        after = controller.state
        count = len(before.match.match_events) if before.match else 0
        if (before.human_decision is FootballHumanDecision.OFFENSIVE_PLAY and count > 8 and ready(before)
                and after.match is not None and len(after.match.match_events) > count
                and after.match.match_events[count].play_result is not None):
            return controller, before, after, count


def _frames(folder: Path, monkeypatch, controller, before, after, *, chip: bool = False) -> list[bytes]:
    """``chip`` also points at the rival's defense coach."""
    now = [100_000]
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now[0])
    desktop = _new_desktop(folder)
    _start_run(desktop)
    run = desktop.run_screen
    run.controller, run.state, run.buttons = controller, before, []
    run.match_screen.clock = lambda: now[0]
    frames = []

    def draw(count: int, ms: int) -> None:
        for _ in range(count):
            surface = _surface()
            desktop.router.draw(surface)
            frames.append(pygame.image.tobytes(surface, "RGB"))
            now[0] += ms

    draw(1, 60_000)  # past the replay of what came before
    run.tips.dismiss()
    draw(2, 400)
    card = next(button for button in run.buttons if button.variant == "hand-card")
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=card.rect.center))
    draw(3, 400)  # its hover box: the estimate, my lead's perk, and "Rival call: secret"
    assert run.match_screen.card_tip_rect is not None
    if chip:
        run.match_screen.perk_tip.clock = lambda: now[0]
        spot = next(rect for item, rect in run.match_screen._tray if item.key == ("rival-coach", "defense"))
        desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=spot.center))
        draw(3, 400)
        assert run.match_screen.perk_tip_rect is not None
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(2, 2)))
    run.state = after
    draw(20, 250)
    run.match_screen.open_play_log()
    draw(2, 1000)
    return frames


@pytest.mark.slow
def test_a_snap_draws_the_same_pictures_whatever_the_rival_called(tmp_path, monkeypatch) -> None:
    calls = _calls()
    assert len(set(calls)) == 8 and {CALL_KEYS[call].lead for call in calls} == set(DEFENDERS)
    controller, before, after, index = _a_human_snap()
    drive = next(at for at in range(index, -1, -1)
                 if isinstance(after.match.match_events[at].action, DefensiveSchemeAction))
    perks = dict(zip(DEFENDERS, SHOWN_BY_NOTHING))
    rival = replace(after.match.team_b, players={
        position: replace(player, perks=perks.get(position, player.perks),
                          transfer=FootballTransferTier.VERY_RARE if position in perks else player.transfer)
        for position, player in after.match.team_b.players.items()})
    shown, plates = [], []
    draw_plate = football_match_field.draw_plate
    monkeypatch.setattr(football_match_field, "draw_plate",
                        lambda surface, plate, *rest: (plates[-1].append(plate), draw_plate(surface, plate, *rest)))

    def called(state, call):
        """The state as if the rival had made ``call``, with its lead's perks at work."""
        events = list(state.match.match_events)
        events[drive] = replace(events[drive], action=call, card_id=call.value)
        if len(events) > index:
            snap = events[index]
            fired = tuple(FootballPerkActivation(kind, FootballTeamSide.TEAM_B, CALL_KEYS[call].lead, 3.0)
                          for kind in perks[CALL_KEYS[call].lead])
            fired += tuple(item for item in snap.perk_activations if item.team is FootballTeamSide.TEAM_A)
            events[index] = replace(snap, perk_activations=fired, play_result=replace(
                snap.play_result, defensive_scheme=call, perk_activations=fired))
        scheme = call if state.match.current_drive_defensive_scheme is not None else None
        return replace(state, match=replace(state.match, match_events=tuple(events), team_b=rival,
                                            current_drive_defensive_scheme=scheme))

    for call in calls:
        plates.append([])
        shown.append(_frames(tmp_path / call.value, monkeypatch, controller,
                             called(before, call), called(after, call)))
    snap = called(after, calls[0]).match.match_events[index]  # its perks really are on the snap
    assert {item.kind for item in snap.perk_activations} >= set(SHOWN_BY_NOTHING[0])
    assert len(set(shown[0])) > 5  # the replay really moved
    assert all(frames == shown[0] for frames in shown[1:])
    # The pictures compared hold the yards plate with its lead (plan step 24C), and that
    # lead is the human's own player.
    lead = OFFENSIVE_PLAY_CATALOG[after.match.match_events[index].play_result.offensive_play.value].lead
    faces = controller.state.player_appearances
    assert any(plate.lead == POSITION_SHORT[lead] and plate.face is not None
               and plate.face.skin == faces[lead].skin for plate in plates[0])
    assert all(told == plates[0] for told in plates[1:])


@pytest.mark.slow
def test_a_snap_draws_the_same_pictures_with_either_secret_coach_on_or_off(tmp_path, monkeypatch) -> None:
    """Plan steps 26 and 28: the rival's Same Call works when it repeats its secret call, its
    Many Calls when it changes it. The same snap is drawn with each, with its rule off and at
    work, for different calls: not a pixel may differ, the "SECRET" chip and its hover box
    included."""
    rival = FootballTeamSide.TEAM_B
    controller, before, after, index = _a_human_snap(
        # Not a drive's first snap: a finished rival drive's result box would cover the hand.
        lambda state: perk_history(state.match).last_call(rival) is not None
        and perk_history(state.match).drive_snaps(FootballTeamSide.TEAM_A))
    # Where the rival made the call of this drive and of its defensive drive before.
    *_, last, drive = [at for at, event in enumerate(before.match.match_events)
                       if isinstance(event.action, DefensiveSchemeAction) and event.possession is not rival]
    play = after.match.match_events[index].play_result.offensive_play

    def staffed(state, coach, previous, call):
        events = list(state.match.match_events)
        for at, action in ((last, previous), (drive, call)):
            events[at] = replace(events[at], action=action, card_id=action.value)
        if len(events) > index:
            events[index] = replace(events[index], play_result=replace(
                events[index].play_result, defensive_scheme=call))
        scheme = call if state.match.current_drive_defensive_scheme is not None else None
        staff = FootballCoachAssignment("run_heavy", coach)
        return replace(state, match=replace(
            state.match, match_events=tuple(events), current_drive_defensive_scheme=scheme,
            team_b=replace(state.match.team_b, coach_assignment=staff)))

    deep, other_lead, inside = (DefensiveSchemeAction(name) for name in (
        "stop_deep_pass_cb", "stop_deep_pass_dl", "stop_inside_run_s"))
    shown, worked = [], []
    for coach, previous, call in (
        ("same_call", inside, other_lead), ("same_call", deep, other_lead), ("same_call", inside, inside),
        ("many_calls", inside, other_lead), ("many_calls", deep, other_lead),
    ):
        first, then = (staffed(state, coach, previous, call) for state in (before, after))
        worked.append(secret_coach_yards(first.match, rival, call) > 0)
        real, plain = (calculate_match_play_estimate(match, play).yards_on_success for match in (
            first.match, replace(first.match, team_b=replace(first.match.team_b, coach_assignment=None))))
        assert (real < plain) is worked[-1]  # the play itself really changes
        shown.append(_frames(tmp_path / str(len(shown)), monkeypatch, controller, first, then, chip=True))
    assert worked == [False, True, True, True, False]
    assert len(set(shown[0])) > 5
    assert all(frames == shown[0] for frames in shown[1:])


@pytest.mark.slow
def test_a_snap_draws_the_same_pictures_with_the_secret_assistants_and_new_calls(tmp_path, monkeypatch) -> None:
    """Plan step 29, part 2: a rival's Film Loop and Disguise, and its Ball Hunter, Same Call,
    New Call, and Goal Line calls, depend on its secret calls. The same snap is drawn with
    each off and at work: not a pixel may differ, before the play or after it."""
    rival = FootballTeamSide.TEAM_B
    controller, before, after, index = _a_human_snap(
        lambda state: perk_history(state.match).last_call(rival) is not None
        and perk_history(state.match).drive_snaps(FootballTeamSide.TEAM_A)
        and state.match.offense_field_position >= 70)
    *_, last, drive = [at for at, event in enumerate(before.match.match_events)
                       if isinstance(event.action, DefensiveSchemeAction) and event.possession is not rival]
    play = after.match.match_events[index].play_result.offensive_play
    coaches = {card.card_id: card.coach_upgrade_effect for card in COACH_UPGRADE_CATALOG}

    def staffed(state, staff, previous, call):
        previous, call = DefensiveSchemeAction(previous), DefensiveSchemeAction(call)
        events = list(state.match.match_events)
        for at, action in ((last, previous), (drive, call)):
            events[at] = replace(events[at], action=action, card_id=action.value)
        if len(events) > index:
            events[index] = replace(events[index], play_result=replace(
                events[index].play_result, defensive_scheme=call))
        scheme = call if state.match.current_drive_defensive_scheme is not None else None
        return replace(state, match=replace(
            state.match, match_events=tuple(events), current_drive_defensive_scheme=scheme,
            team_b_coach_upgrades=tuple(coaches[card_id] for card_id in staff)))

    deep, inside = "stop_deep_pass_cb", "stop_inside_run_cb"
    shown = []
    for staff, previous, call, works in (
        ((), inside, deep, False), (("film_loop",), deep, deep, True), (("disguise",), inside, deep, True),
        (("film_loop", "disguise"), inside, inside, True),
        ((), deep, f"{deep}_ball_hunter", True), ((), deep, f"{deep}_same_call", True),
        ((), inside, f"{deep}_same_call", False), ((), inside, f"{deep}_new_call", True),
        ((), inside, f"{deep}_goal_line", True),
    ):
        first, then = (staffed(state, staff, previous, call) for state in (before, after))
        plain = staffed(before, (), previous, "_".join(call.split("_")[:4]))
        real, bare = (calculate_match_play_estimate(state.match, play) for state in (first, plain))
        assert (real != bare) is works, (staff, call)  # the play itself really changes
        shown.append(_frames(tmp_path / str(len(shown)), monkeypatch, controller, first, then, chip=True))
    assert len(set(shown[0])) > 5
    assert all(frames == shown[0] for frames in shown[1:])


def _wreckers(state, big_play: float, index: int, wrecked: bool):
    """The state with every rival defender at ``big_play``, and its snap marked ``wrecked``."""
    match = state.match
    rival = replace(match.team_b, players={
        position: replace(player, big_play=big_play) if position in DEFENDERS else player
        for position, player in match.team_b.players.items()})
    events = list(match.match_events)
    if len(events) > index:
        events[index] = replace(events[index], play_result=replace(events[index].play_result, wrecked=wrecked))
    return replace(state, match=replace(match, team_b=rival, match_events=tuple(events)))


@pytest.mark.slow
@pytest.mark.parametrize("result", ("loss", "turnover"))
def test_a_snap_draws_the_same_pictures_whatever_the_rival_defenders_big_play(tmp_path, monkeypatch, result) -> None:
    """Plan step 29: the choice before the snap (its preview included), and a loss or a
    takeaway, look the same whether or not a rival defender's Big Play caused it."""
    controller, before, after, index = _a_human_snap()
    events = list(after.match.match_events)
    snap = events[index]
    changes = {"yards_gained": -4.0, "breakaway": False, "incomplete": False, "turnover": False}
    if result == "turnover":
        changes.update(yards_gained=0.0, turnover=True)
    events[index] = replace(snap, play_result=replace(snap.play_result, **changes))
    after = replace(after, match=replace(after.match, match_events=tuple(events)))
    play = snap.play_result.offensive_play
    shown, real = [], []
    for big_play, wrecked in ((0.0, False), (0.06, False), (0.40, True)):
        first, then = (_wreckers(state, big_play, index, wrecked) for state in (before, after))
        real.append(calculate_match_play_estimate(first.match, play).loss_probability)
        shown.append(_frames(tmp_path / str(len(shown)), monkeypatch, controller, first, then))
    assert real[0] < real[1] < real[2]  # the play itself really changes
    assert len(set(shown[0])) > 5
    assert all(frames == shown[0] for frames in shown[1:])


def _defenders(state, perks, transfer, index: int | None = None):
    """The state with every rival defender given ``perks`` and ``transfer``; in its snap at
    ``index``, the first of them fires."""
    match = state.match
    rival = replace(match.team_b, players={
        position: replace(player, perks=perks, transfer=transfer) if position in DEFENDERS else player
        for position, player in match.team_b.players.items()})
    events = list(match.match_events)
    if index is not None:
        fired = tuple(FootballPerkActivation(perks[0], FootballTeamSide.TEAM_B, position) for position in DEFENDERS[:1])
        events[index] = replace(events[index], perk_activations=fired,
                                play_result=replace(events[index].play_result, perk_activations=fired))
    return replace(state, match=replace(match, team_b=rival, match_events=tuple(events)))


@pytest.mark.slow
def test_a_rival_defenders_head_never_shows(tmp_path, monkeypatch) -> None:
    """Plan step 30: each perk has its own face and each Transfer his own helmet, so nothing
    may be drawn from a rival defender's: not before the play, in it, after it, or in the log."""
    controller, before, after, index = _a_human_snap()
    looks = [((K.BRICK_WALL,), None), ((K.LAST_STAND,), None), ((K.CLOSER,), FootballTransferTier.RARE),
             ((K.BALL_HAWK, K.STUBBORN), FootballTransferTier.VERY_RARE)]
    shown = [_frames(tmp_path / str(at), monkeypatch, controller, _defenders(before, perks, transfer),
                     _defenders(after, perks, transfer, index))
             for at, (perks, transfer) in enumerate(looks)]
    assert len(set(shown[0])) > 5
    assert all(frames == shown[0] for frames in shown[1:])


def test_every_rival_defender_looks_the_same_and_his_offense_does_not() -> None:
    match = _a_human_snap()[1].match
    colors = opponent_colors(None)
    offense = [kind for kind, perk in PLAYER_PERKS.items() if perk.offense]
    defense = [kind for kind, perk in PLAYER_PERKS.items() if not perk.offense]
    for position, player in match.team_b.players.items():
        kinds = defense if position in DEFENDERS else offense
        looks = [rival_look(replace(player, perks=(kind,), transfer=tier), colors)
                 for kind in kinds for tier in (None, FootballTransferTier.RARE)]
        looks.append(rival_look(replace(player, perks=tuple(kinds[:2]), transfer=FootballTransferTier.VERY_RARE), colors))
        if position in DEFENDERS:
            assert len(set(looks)) == 1 and looks[0].wear == PLAIN_HELMET
        else:  # ten heads and two helmets
            assert len(set(looks)) == 12


def test_a_rival_defenders_picture_is_the_same_whatever_his_perk(monkeypatch) -> None:
    """Whole and in close-up, pixel for pixel, and no perk's picture is even opened."""
    opened = []
    load = player_art._load
    monkeypatch.setattr(player_art, "_load", lambda name: opened.append(name) or load(name))
    for cached in (player_art._body, player_art._worn, player_art._player, player_art._player_head):
        cached.cache_clear()
    defense = [perk.kind for perk in PLAYER_PERKS.values() if not perk.offense]
    for position in DEFENDERS:
        pictures = set()
        for index, kind in enumerate(defense):
            for tier, perks in ((None, (kind,)), (FootballTransferTier.RARE, (kind,)),
                                (FootballTransferTier.VERY_RARE, (kind, defense[index - 1]))):
                look = rival_look(FootballPlayer("Name", position, 53, 0.06, 0.5, perks=perks, transfer=tier), NEUTRAL_OPPONENT)
                whole = player_sprite(look.asset_key, look.primary, look.secondary, look.skin, look.wear)
                pictures.add((pygame.image.tobytes(whole, "RGBA"), pygame.image.tobytes(look_head(look, 40), "RGBA")))
        assert len(pictures) == 1, position
    assert opened and not [name for name in opened if "-" in name and not name.endswith("-plain")]


@pytest.mark.slow
def test_the_shop_draws_the_same_pictures_with_either_secret_coach(tmp_path, monkeypatch) -> None:
    now = [100_000]
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now[0])
    monkeypatch.setattr(frame_clock, "now", lambda: now[0])
    controller, rng = new_controller(1), random.Random(1)
    while controller.state.phase is not FootballRunPhase.PRE_MATCH_SHOP:
        assert step(controller, rng)
    shown = {}
    for coach in ("same_call", "many_calls", "takeaways"):
        now[0] = 100_000
        desktop = _new_desktop(tmp_path / coach)
        _start_run(desktop)
        run = desktop.run_screen
        run.controller, run.buttons = controller, []
        run.state = replace(controller.state, opponent_staff=FootballCoachPair(
            coach_for_id("run_heavy"), coach_for_id(coach)))
        frames = shown.setdefault(coach, [])
        run._shop_view().inspect.clock = lambda: now[0]
        for at in ((2, 2), RIVAL_RECT.center):
            desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=at))
            for _ in range(8):
                surface = _surface()
                desktop.router.draw(surface)
                frames.append(pygame.image.tobytes(surface, "RGB"))
                now[0] += 1000
        assert run._shop_view().inspect.shown_key is not None  # its hover boxes are in the pictures
    assert shown["same_call"] == shown["many_calls"] != shown["takeaways"]
