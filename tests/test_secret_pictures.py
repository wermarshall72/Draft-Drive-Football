"""Plan step 24A: a snap looks exactly the same whatever the rival called.

The same snap, with the same yards, is replayed once for each of the rival's four calls (a
big stop, a small stop, or open). Every frame of the replay, the screen after it, and the
Play Log must match pixel for pixel, so no word, color, timing, or energy bar gives it away.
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

from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import CALL_KEYS, DefensiveSchemeAction, FootballPosition
from src.engine.football_run_state import FootballHumanDecision
from src.ui import football_match_field
from src.ui.football_player_perks import POSITION_SHORT
from tests.football_run_driver import new_controller, step
from tests.test_football_desktop import _new_desktop, _start_run, _surface

PLAIN_CALLS = [call for call in DefensiveSchemeAction
               if CALL_KEYS[call].effect is None and CALL_KEYS[call].lead is FootballPosition.LINEBACKERS]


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

    draw(2, 400)
    run.state = after
    draw(20, 250)
    run.match_screen.open_play_log()
    draw(2, 1000)
    return frames


@pytest.mark.slow
def test_a_snap_draws_the_same_pictures_whatever_the_rival_called(tmp_path, monkeypatch) -> None:
    assert len(PLAIN_CALLS) == 4
    controller, before, after, index = _a_human_snap()
    shown, plates = [], []
    draw_plate = football_match_field.draw_plate
    monkeypatch.setattr(football_match_field, "draw_plate",
                        lambda surface, plate, *rest: (plates[-1].append(plate), draw_plate(surface, plate, *rest)))
    for call in PLAIN_CALLS:
        events = list(after.match.match_events)
        events[index] = replace(events[index], play_result=replace(
            events[index].play_result, defensive_scheme=call))
        state = replace(after, match=replace(after.match, match_events=tuple(events)))
        plates.append([])
        shown.append(_frames(tmp_path / call.value, monkeypatch, controller, before, state))
    assert len(set(shown[0])) > 5  # the replay really moved
    assert all(frames == shown[0] for frames in shown[1:])
    # The pictures compared hold the yards plate with its lead (plan step 24C), and that
    # lead is the human's own player.
    lead = OFFENSIVE_PLAY_CATALOG[after.match.match_events[index].play_result.offensive_play.value].lead
    faces = controller.state.player_appearances
    assert any(plate.lead == POSITION_SHORT[lead] and plate.face is not None
               and plate.face.skin == faces[lead].skin for plate in plates[0])
    assert all(told == plates[0] for told in plates[1:])
