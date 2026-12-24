"""The finished card look (plan step 24C): the lead in front of their play's arrow, at every
size a card is drawn, with the position tag off their face, TIRED leads, and either team's
colors."""

from __future__ import annotations

import os
from dataclasses import replace
from itertools import combinations
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.engine.football import FootballCardCopy
from src.engine.football_appearance import POSITION_ART
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    FootballCardFamily,
    FootballCardUpgrade,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTeamSide,
)
from src.ui import football_match_hand, football_match_perks
from src.ui.football_card_faces import (
    WIDE_TAG,
    copy_face,
    draw_card_face,
    draw_lead_picture,
    draw_mini_face,
    play_face,
    scheme_face,
    shop_face,
)
from src.ui.football_lead_scene import (
    ACROSS_SHOWN,
    TIP_SHOWN,
    TURN_SHOWN,
    _seen,
    arrow_picture,
    generic_look,
    ground,
    lead_scene,
    place_scene,
    scene_colors,
    stand_in,
)
from src.ui.football_match_hand import MAX_CARD_WIDTH, MIN_CARD_WIDTH, layout_groups
from src.ui.football_match_layout import HAND_RECT
from src.ui.player_art import helmet_box, player_sprite
from src.ui.style import MATCH_GOLD, TIRED_ORANGE
from src.ui.team_colors import _contrast
from tests.perk_helpers import with_hand
from tests.test_football_desktop import _surface
from tests.test_football_perk_ui import _scenario, _select, _show

P, F = FootballPosition, FootballCardFamily
A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
BOTH = tuple(FootballCardUpgrade)
WHITE = pygame.Color("white")
# The 32 cards: four plays and four calls, each with its four leads.
CARDS = [card for card in (*OFFENSIVE_PLAY_CATALOG.values(), *DEFENSIVE_SCHEME_CATALOG.values())
         if card.effect is None]
OFFENSE = [card for card in CARDS if card.card_id in OFFENSIVE_PLAY_CATALOG]
MINI_SIZES = ((71, 95), (79, 108), (112, 166))  # a pile's top card; Read Keys
SHOP_PICTURE = (78, 90)  # a wide shop card's


@pytest.fixture(autouse=True)
def _fonts() -> None:
    pygame.font.init()


def _stopped(card) -> bool:
    return card.card_id in DEFENSIVE_SCHEME_CATALOG


def _match_face(card, bars: float = 4.0, upgrades=()):
    make = scheme_face if _stopped(card) else play_face
    clock = {} if _stopped(card) else {"clock": "22S"}
    return make(card, bars={card.lead: bars}, upgrades=upgrades, live=True, **clock)


def _pictures(card):
    """(where, picture size, tag in the picture) for a card everywhere it is drawn."""
    surface = pygame.Surface((240, 280))
    height = layout_groups(HAND_RECT, 3, 2, {})[0].card_rects[0].height
    for upgrades in ((), BOTH):
        face = _match_face(card, upgrades=upgrades)
        for width in (MIN_CARD_WIDTH, 76, 82, 90, 100, MAX_CARD_WIDTH):
            yield f"hand {width}", draw_card_face(surface, pygame.Rect(4, 4, width, height), face, edge=WHITE)
        copy = copy_face(FootballCardCopy("copy", card.card_id, upgrades), not _stopped(card))
        for size in MINI_SIZES:
            yield f"mini {size}", draw_mini_face(surface, pygame.Rect((4, 4), size), copy, edge=WHITE)
        for size, gap in (((198, 243), 44), ((125, 200), 0)):  # the Playbook, a pile popup
            yield f"plain {size}", draw_card_face(surface, pygame.Rect((4, 4), size),
                                                  shop_face(card, upgrades=upgrades), edge=WHITE, bottom_gap=gap)


def _plans(card):
    seen = set()
    for where, layout in _pictures(card):
        seen.add((where, layout.scene.size, tuple(layout.tag.move(-layout.scene.x, -layout.scene.y))))
    tag = pygame.Rect((SHOP_PICTURE[0] - WIDE_TAG[0] if _stopped(card) else 0, 0), WIDE_TAG)
    seen.add(("shop", SHOP_PICTURE, tuple(tag)))
    for where, size, tag in sorted(seen):
        tag = pygame.Rect(tag)
        yield where, size, tag, place_scene(card.family, POSITION_ART[card.lead], size,
                                            stopped=_stopped(card), tag=tag)


def test_there_are_32_cards() -> None:
    assert len(CARDS) == 32 and len({(card.family, card.lead) for card in CARDS}) == 32


@pytest.mark.slow
@pytest.mark.parametrize("card", CARDS, ids=lambda card: card.card_id)
def test_the_arrow_the_player_and_the_tag_never_hide_each_other(card) -> None:
    for where, size, tag, plan in _plans(card):
        room = pygame.Rect((0, 0), size)
        sprite = player_sprite(POSITION_ART[card.lead], (1, 1, 1), (2, 2, 2), (3, 3, 3))
        outline = pygame.mask.from_surface(pygame.transform.smoothscale(sprite, plan.player.size), 90)
        at, arrow = plan.player.topleft, plan.arrow
        assert room.contains(plan.player) and room.contains(arrow.tip), (where, plan)
        assert plan.player.bottom == size[1] - ground(size), where  # everyone on the same line
        assert _seen(outline, at, (arrow.tip,), tag) >= TIP_SHOWN, where
        assert not arrow.turn or _seen(outline, at, arrow.turn, tag) >= TURN_SHOWN, where
        assert not arrow.across or _seen(outline, at, arrow.across, tag) >= ACROSS_SHOWN, where
        scale = plan.player.width / sprite.get_width()
        face = helmet_box(POSITION_ART[card.lead], scale).move(at)
        hidden = face.clip(tag)
        assert hidden.width * hidden.height == 0, (where, face, tag)
        # The tag is at the top left for a play and the top right for a defense call.
        assert tag.top == 0 and (tag.right == size[0] if _stopped(card) else tag.left == 0), where


@pytest.mark.parametrize("stopped", (False, True))
@pytest.mark.parametrize("size", ((66, 111), (65, 26), (65, 38), SHOP_PICTURE, (186, 118)))
def test_the_four_plays_look_different_with_the_same_lead(size, stopped: bool) -> None:
    """Even without color: the arrows alone tell them apart."""
    leads = {card.lead for card in CARDS if _stopped(card) == stopped}
    for lead in leads:
        shapes = {}
        for family in F:
            scene = lead_scene(family, generic_look(lead), size, stopped)
            arrow = scene_colors(family)[1]
            shapes[family] = pygame.mask.from_threshold(scene, arrow, (3, 3, 3, 255))
            assert shapes[family].count() > 20, (lead, family)
        for one, two in combinations(F, 2):
            both = shapes[one].overlap_area(shapes[two], (0, 0))
            either = shapes[one].count() + shapes[two].count() - both
            assert both / either < 0.75, (lead, one, two, size)


def test_only_a_defense_calls_arrow_has_a_bar() -> None:
    for family in F:
        play, call = (arrow_picture(family, stopped, (90, 90)) for stopped in (False, True))
        assert pygame.image.tobytes(play, "RGB") != pygame.image.tobytes(call, "RGB")
        plan = place_scene(family, POSITION_ART[P.QB],
                           (90, 90), stopped=True)
        assert plan.arrow.tip.contains(plan.arrow.bar)


# -- TIRED leads --------------------------------------------------------------------------

def _tag_color(card, bars: float | None):
    surface = pygame.Surface((140, 230))
    face = _match_face(card, bars) if bars is not None else shop_face(card)
    layout = draw_card_face(surface, pygame.Rect(4, 4, 100, 202), face, edge=WHITE)
    picture = pygame.image.tobytes(surface.subsurface(layout.scene), "RGB")
    return tuple(surface.get_at((layout.tag.left + 1, layout.tag.top + 1))[:3]), picture


@pytest.mark.parametrize("card", (CARDS[0], CARDS[-1]), ids=lambda card: card.card_id)
def test_a_lead_is_dimmed_and_tagged_orange_from_one_and_a_half_bars(card) -> None:
    fresh, tired = _tag_color(card, 4.0), _tag_color(card, 0.0)
    assert fresh[0] == tuple(MATCH_GOLD[:3]) and tired[0] == tuple(TIRED_ORANGE[:3])
    assert fresh[1] != tired[1]
    assert _tag_color(card, 2.0) == fresh and _tag_color(card, 1.5) == tired
    assert _tag_color(card, None)[0] == fresh[0]  # never in the shop or Playbook


def test_a_tired_player_stays_whole_and_the_arrow_stays_bright() -> None:
    look, size = generic_look(P.RB), (90, 110)
    fresh, tired = (lead_scene(F.INSIDE_RUN, look, size, tired=tired) for tired in (False, True))
    arrow = scene_colors(F.INSIDE_RUN)[1]
    shapes = [pygame.mask.from_threshold(scene, arrow, (2, 2, 2, 255)).count() for scene in (fresh, tired)]
    assert abs(shapes[0] - shapes[1]) < 12  # nothing shows through the player
    player = place_scene(F.INSIDE_RUN, look.asset_key, size).player
    assert sum(pygame.transform.average_color(tired, player)[:3]) < sum(pygame.transform.average_color(fresh, player)[:3])


def test_a_lead_tires_on_the_cards_when_the_replay_shows_it(tmp_path: Path, monkeypatch) -> None:
    """The dimmed player reads the same match snapshot as the energy bars."""
    from tests.test_match_popups import Game

    game = Game(tmp_path)
    _select(game.sim, "stop_inside_run_dl")
    with_hand(game.sim, A, ("inside_run_rb", "deep_pass_rb"))
    game.draw()
    shown = len(game.controller.state.match.match_events)
    real = football_match_hand.human_energy
    monkeypatch.setattr(football_match_hand, "human_energy", lambda match: {
        **real(match), P.RB: 4.0 if len(match.match_events) <= shown else 1.0})
    faces = []
    draw = football_match_hand.draw_card_face
    monkeypatch.setattr(football_match_hand, "draw_card_face", lambda surface, rect, face, **rest: (
        faces.append(face), draw(surface, rect, face, **rest))[1])
    game.draw()
    assert faces and not any(face.lead and face.lead.tired for face in faces)
    game.snap(A, "inside_run_rb", 4.0)
    for _frame in range(12):
        faces.clear()
        game.after(250)
        for face in faces:
            if face.lead is not None and face.lead.code == "RB":
                assert face.lead.tired is (face.lead.bars <= 1.5)
    assert any(face.lead and face.lead.tired for face in faces)


# -- whose player it is -------------------------------------------------------------------

@pytest.mark.parametrize("colors", (((0, 0, 0), (10, 10, 30)), ((255, 255, 255), (250, 250, 200)),
                                    ((200, 30, 30), (190, 20, 40)), ((40, 100, 220), (30, 60, 140))))
@pytest.mark.parametrize("family", F)
def test_a_player_stands_out_from_the_picture_in_any_team_colors(family, colors) -> None:
    """Very dark, very light, and card-colored uniforms: a dark edge, or a lighter shirt."""
    look = stand_in(P.QB, *colors)
    size = (90, 110)
    scene, plan = lead_scene(family, look, size), place_scene(family, look.asset_key, size)
    dark, bright = scene_colors(family)
    for color in {look.primary, look.secondary}:
        # A shirt like the background still has its own dark outline around it.
        assert _contrast(color, dark) >= 1.25 or _contrast(color, bright) >= 1.8, (color, family)
    inside = scene.subsurface(plan.player)
    colors_seen = {tuple(inside.get_at((x, y))[:3]) for x in range(0, inside.get_width(), 2)
                   for y in range(0, inside.get_height(), 2)}
    assert len(colors_seen) > 60


def test_the_hand_shows_my_player_with_their_skin_and_transfer_gear(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(tmp_path)
    _select(simulator, "stop_inside_run_dl")
    with_hand(simulator, A, ("inside_run_rb",))
    _show(desktop)
    looks = desktop.run_screen.match_screen.hand.looks
    saved = controller.state.player_appearances
    assert set(looks) == set(saved) == set(P)
    assert all(looks[position].skin == saved[position].skin for position in P)
    plain = looks[P.RB]
    size = (90, 110)
    assert pygame.image.tobytes(lead_scene(F.INSIDE_RUN, plain, size), "RGB") != pygame.image.tobytes(
        lead_scene(F.INSIDE_RUN, replace(plain, transfer=True), size), "RGB")


@pytest.mark.usefixtures("player_perks_on")
def test_read_keys_shows_the_rivals_players_and_no_energy(tmp_path: Path, monkeypatch) -> None:
    desktop, _controller, _simulator = _scenario(tmp_path, (FootballPlayerPerkKind.READ_KEYS,), (), possession=B)
    faces = []
    draw = football_match_perks.draw_mini_face
    monkeypatch.setattr(football_match_perks, "draw_mini_face", lambda surface, rect, face, **rest: (
        faces.append(face), draw(surface, rect, face, **rest))[1])
    _show(desktop)
    desktop.router.draw(_surface())
    own = desktop.run_screen.match_screen.hand.looks
    leads = [face.lead for face in faces if face.lead is not None]
    assert leads and all(lead.bars is None and not lead.tired for lead in leads)
    assert all(lead.look.primary != own[P.QB].primary for lead in leads)


# -- speed --------------------------------------------------------------------------------

def test_finished_pictures_are_cached_and_shared() -> None:
    look = generic_look(P.WR)
    first = lead_scene(F.DEEP_PASS, look, (90, 110), False, (0, 0, 32, 22))
    assert first is lead_scene(F.DEEP_PASS, generic_look(P.WR), (90, 110), False, (0, 0, 32, 22))
    assert first is not lead_scene(F.DEEP_PASS, look, (90, 110), False, (0, 0, 32, 22), True)
    before = pygame.image.tobytes(first, "RGB")
    face = shop_face(OFFENSIVE_PLAY_CATALOG["deep_pass_wr"], looks={P.WR: look})
    draw_lead_picture(pygame.Surface((90, 110)), pygame.Rect(0, 0, 90, 110), face, WIDE_TAG)
    assert pygame.image.tobytes(first, "RGB") == before
