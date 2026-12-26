"""The finished card look (plan step 24C): the lead beside their play's symbol (plan step 31A), at
every size a card is drawn, clear of the symbol and the position tag, TIRED leads, and either team's
colors."""

from __future__ import annotations

import os
from dataclasses import replace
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
    FootballPosition,
    FootballTeamSide,
    FootballTransferTier,
)
from src.ui import football_match_hand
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
    generic_look,
    ground,
    lead_scene,
    place_scene,
    stand_in,
)
from src.ui.football_match_hand import MAX_CARD_WIDTH, MIN_CARD_WIDTH, layout_groups
from src.ui.football_match_layout import HAND_RECT
from src.ui.play_symbols import card_symbol, dark_color
from src.ui.player_art import Headwear, player_sprite
from src.ui.style import MATCH_GOLD, TIRED_ORANGE
from src.ui.surfaces import blit_shrunk
from src.ui.team_colors import _contrast
from tests.perk_helpers import with_hand
from tests.test_football_perk_ui import _scenario, _select, _show

P, F = FootballPosition, FootballCardFamily
A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
BOTH = tuple(FootballCardUpgrade)
WHITE = pygame.Color("white")
# The 32 cards: four plays and four calls, each with its four leads.
CARDS = [card for card in (*OFFENSIVE_PLAY_CATALOG.values(), *DEFENSIVE_SCHEME_CATALOG.values())
         if card.effect is None]
OFFENSE = [card for card in CARDS if card.card_id in OFFENSIVE_PLAY_CATALOG]
MINI_SIZES = ((71, 95), (79, 108), (112, 166))  # a pile's top card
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
    tag = pygame.Rect((SHOP_PICTURE[0] - WIDE_TAG[0], 0), WIDE_TAG)
    seen.add(("shop", SHOP_PICTURE, tuple(tag)))
    for where, size, tag in sorted(seen):
        tag = pygame.Rect(tag)
        yield where, size, tag, place_scene(POSITION_ART[card.lead], size, defense=_stopped(card), tag=tag)


def test_there_are_32_cards() -> None:
    assert len(CARDS) == 32 and len({(card.family, card.lead) for card in CARDS}) == 32


@pytest.mark.slow
@pytest.mark.parametrize("card", CARDS, ids=lambda card: card.card_id)
def test_the_symbol_the_player_and_the_tag_never_touch(card) -> None:
    for where, size, tag, plan in _plans(card):
        room = pygame.Rect((0, 0), size)
        assert room.contains(plan.symbol) and not plan.symbol.colliderect(tag), (where, plan)
        assert plan.symbol.left < size[0] // 4 and tag.topright == room.topright, where
        # Readable at the smallest size, and the same place whoever leads.
        assert plan.symbol.height >= 16, (where, plan)
        assert plan.symbol == place_scene(POSITION_ART[P.QB], size, defense=_stopped(card), tag=tag).symbol
        if plan.player is None:  # only a small picture with a row of variants under it
            assert size[1] < 40, where
            continue
        assert room.contains(plan.player) and plan.player.bottom == size[1] - ground(size), where
        sprite = player_sprite(POSITION_ART[card.lead], (1, 1, 1), (2, 2, 2), (3, 3, 3))
        outline = pygame.mask.from_surface(pygame.transform.smoothscale(sprite, plan.player.size), 90)
        for box in (plan.symbol, tag):
            hidden = outline.overlap_area(pygame.Mask(box.size, fill=True),
                                          (box.x - plan.player.x, box.y - plan.player.y))
            assert hidden == 0, (where, box, plan.player)


@pytest.mark.parametrize("defense", (False, True))
@pytest.mark.parametrize("size", ((66, 111), (65, 26), (65, 38), SHOP_PICTURE, (186, 118)))
def test_a_picture_shows_its_plays_symbol(size, defense: bool) -> None:
    for family in F:
        look = generic_look(P.LINEBACKERS if defense else P.RB)
        plan = place_scene(look.asset_key, size, defense=defense)
        right = pygame.Surface(plan.symbol.size)
        right.fill(dark_color(family))
        blit_shrunk(right, card_symbol(family, defense, plan.symbol.height), (0, 0))
        shown = lead_scene(family, look, size, defense).subsurface(plan.symbol)
        assert pygame.image.tobytes(shown, "RGB") == pygame.image.tobytes(right, "RGB"), (family, size)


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


def test_a_tired_player_is_darker_and_the_symbol_stays_bright() -> None:
    look, size = generic_look(P.RB), (90, 110)
    fresh, tired = (lead_scene(F.INSIDE_RUN, look, size, tired=tired) for tired in (False, True))
    plan = place_scene(look.asset_key, size)
    assert pygame.image.tobytes(fresh.subsurface(plan.symbol), "RGB") == pygame.image.tobytes(
        tired.subsurface(plan.symbol), "RGB")
    average = pygame.transform.average_color
    assert sum(average(tired, plan.player)[:3]) < sum(average(fresh, plan.player)[:3])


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
    scene, plan = lead_scene(family, look, size), place_scene(look.asset_key, size)
    dark = dark_color(family)
    for color in {look.primary, look.secondary}:
        # A shirt as dark as the background still has its own dark outline and a lit face.
        assert _contrast(color, dark) >= 1.05, (color, family)
    inside = scene.subsurface(plan.player)
    colors_seen = {tuple(inside.get_at((x, y))[:3]) for x in range(0, inside.get_width(), 2)
                   for y in range(0, inside.get_height(), 2)}
    assert len(colors_seen) > 60


def test_the_hand_shows_my_player_with_their_head_and_transfer_helmet(tmp_path: Path) -> None:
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
        lead_scene(F.INSIDE_RUN, replace(plain, wear=Headwear(transfer=FootballTransferTier.RARE)), size), "RGB")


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
