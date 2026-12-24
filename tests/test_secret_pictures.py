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
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    CALL_KEYS,
    DefensiveSchemeAction,
    FootballPlayerPerkKind as K,
    FootballPosition,
    FootballTeamSide,
    FootballTransferTier,
)
from src.engine.football_run_state import FootballHumanDecision
from src.ui import football_match_field
from src.ui.football_player_perks import POSITION_SHORT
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


def _a_human_snap():
    """The states around one of the human's snaps, a few plays into a real match."""
    controller, rng = new_controller(1), random.Random(1)
    while True:
        before = controller.state
        assert step(controller, rng)
        after = controller.state
        count = len(before.match.match_events) if before.match else 0
        if (before.human_decision is FootballHumanDecision.OFFENSIVE_PLAY and count > 8
                and after.match is not None and len(after.match.match_events) > count
                and after.match.match_events[count].play_result is not None):
            return controller, before, after, count


def _frames(folder: Path, monkeypatch, controller, before, after) -> list[bytes]:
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
