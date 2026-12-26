"""Solid pictures stay solid on macOS, and shrinking player art adds no dark edge.

macOS gives a plain ``pygame.Surface(size)`` an alpha channel; the dummy driver does not,
so ``mac_format`` makes plain surfaces the way macOS does (see ``test_present.py``)."""

from __future__ import annotations

import ast
import os
from collections import Counter
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.engine.football_appearance import FootballPlayerAppearance
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import FootballCardFamily, FootballPosition
from src.ui import football_lead_scene, football_match_field, football_match_plate, main_menu_art, pixel, player_art
from src.ui.football_lead_scene import (
    _dimmed, lead_scene, place_scene, stand_in, symbols_picture,
)
from src.ui.play_symbols import card_symbol, dark_color, draw_matchup_boxes, family_color
from src.ui.player_art import player_head, player_sprite
from src.ui.surfaces import blit_shrunk, opaque_surface, shrink
from tests.test_present import MAC_MASKS

F, P = FootballCardFamily, FootballPosition
UI = Path(__file__).resolve().parent.parent / "src" / "ui"
OFFENSE = {card.lead for card in OFFENSIVE_PLAY_CATALOG.values()}
DEFENSE = {card.lead for card in DEFENSIVE_SCHEME_CATALOG.values()}
LIGHT = ((255, 255, 255), (250, 250, 200))
SIZE = (84, 116)
Surface = pygame.Surface  # the real one, while a test replaces it
MODULES = (football_lead_scene, football_match_field, football_match_plate, main_menu_art, pixel, player_art)


def _clear_pictures() -> None:
    for module in MODULES:
        for value in vars(module).values():
            if hasattr(value, "cache_clear"):
                value.cache_clear()


def _mac_surface(size, flags=0, *rest):
    return Surface(size, flags, *rest) if flags or rest else Surface(size, 0, 32, MAC_MASKS)


@pytest.fixture
def mac_format(monkeypatch):
    """Call it to switch plain surfaces to macOS's format, with no picture kept from before."""
    pygame.font.init()

    def switch() -> None:
        _clear_pictures()
        monkeypatch.setattr(pygame, "Surface", _mac_surface)

    _clear_pictures()
    yield switch
    monkeypatch.undo()
    _clear_pictures()


def _pixels(picture) -> bytes:
    return pygame.image.tobytes(picture, "RGB")


def _scenes():
    for lead in P:
        assert (lead in OFFENSE) != (lead in DEFENSE)
        for family in F:
            for tired in (False, True):
                yield family, stand_in(lead, *LIGHT), lead in DEFENSE, tired


@pytest.mark.slow
def test_only_the_player_covers_a_cards_background_and_symbol_on_macos(mac_format) -> None:
    normal = [_pixels(lead_scene(family, look, SIZE, stopped, None, tired))
              for family, look, stopped, tired in _scenes()]
    mac_format()
    assert pygame.Surface((2, 2)).get_masks() == Surface((2, 2), 0, 32, MAC_MASKS).get_masks()
    assert len(normal) == 8 * 4 * 2
    for before, (family, look, stopped, tired) in zip(normal, _scenes()):
        where = (family, look.asset_key, tired)
        scene = lead_scene(family, look, SIZE, stopped, None, tired)
        plan = place_scene(look.asset_key, SIZE, defense=stopped)
        empty = opaque_surface(SIZE)
        empty.fill(dark_color(family))
        blit_shrunk(empty, card_symbol(family, stopped, plan.symbol.height), plan.symbol)
        sprite = player_sprite(look.asset_key, look.primary, look.secondary, look.skin)
        small = shrink(sprite, plan.player.size)
        player = pygame.mask.from_surface(small, 0)
        outside = pygame.Mask(SIZE, fill=True)
        outside.erase(player, plan.player.topleft)
        assert outside.count() > SIZE[0] * SIZE[1] // 3, where
        wrong = [(x, y) for x in range(SIZE[0]) for y in range(SIZE[1])
                 if outside.get_at((x, y)) and scene.get_at((x, y))[:3] != empty.get_at((x, y))[:3]]
        assert not wrong, (where, len(wrong), wrong[:3])
        # Inside, it is the cleanly shrunk player and nothing else.
        blit_shrunk(empty, _dimmed(small) if tired else small, plan.player)
        assert _pixels(scene) == _pixels(empty) and scene.get_masks()[3] == 0, where
        assert _pixels(scene) == before, where


def _solid_pictures():
    yield "turf", football_match_field._turf_surface((400, 180))
    yield "end zone", football_match_field._stripes((60, 180), (0, 0, 95), (200, 180, 0))
    yield "perk tag", football_match_plate._tag_picture(("ORBIT", "+8 YDS"))
    yield "background", pixel.turf_field((320, 180))
    yield "menu", main_menu_art._scene((0, 0, 95), (255, 215, 0), "N")
    for index, group in enumerate(main_menu_art._crowd_groups((1280, 720), (0, 0, 95), (255, 215, 0), "N")):
        yield f"crowd {index}", group
    for family in F:
        yield family.value, symbols_picture((family,), True, (78, 90))
        boxes = opaque_surface((96, 42))
        draw_matchup_boxes(boxes, boxes.get_rect(), family)
        yield f"{family.value} boxes", boxes


@pytest.mark.slow
def test_every_solid_picture_is_the_same_on_macos_and_has_no_alpha_channel(mac_format) -> None:
    normal = {name: _pixels(picture) for name, picture in _solid_pictures()}
    mac_format()
    for name, picture in _solid_pictures():
        assert picture.get_masks()[3] == 0, name
        assert _pixels(picture) == normal[name], name


# Plain surfaces that are allowed: (file, function) -> (how many, why).
ALLOWED = {
    ("surfaces.py", "opaque_surface"): (1, "the one definition; it spells out a format with no alpha"),
    ("scaling.py", "__init__"): (3, "SharpScaler copies its source's own format, and never blends onto it"),
}


def _plain_surfaces(source: str) -> list[str]:
    """The function around each ``pygame.Surface(...)`` made without SRCALPHA."""
    found = []

    def visit(node: ast.AST, function: str) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function = node.name
        if isinstance(node, ast.Call) and ast.unparse(node.func) in ("pygame.Surface", "Surface"):
            given = [ast.unparse(value) for value in (*node.args[1:], *(word.value for word in node.keywords))]
            if not any("SRCALPHA" in text for text in given):
                found.append(function)
        for child in ast.iter_child_nodes(node):
            visit(child, function)

    visit(ast.parse(source), "")
    return found


@pytest.mark.slow
def test_solid_pictures_come_only_from_opaque_surface() -> None:
    assert _plain_surfaces("def f():\n  pygame.Surface(size)\n  pygame.Surface(size, pygame.SRCALPHA)") == ["f"]
    found = Counter((path.relative_to(UI).as_posix(), function) for path in UI.rglob("*.py")
                    for function in _plain_surfaces(path.read_text(encoding="utf-8")))
    assert found == {place: count for place, (count, _why) in ALLOWED.items()}, (
        "use src.ui.surfaces.opaque_surface for a solid picture, or pygame.SRCALPHA for a see-through one")


# -- soft edges ---------------------------------------------------------------------------

def _blended(sprite: pygame.Surface, size, back) -> pygame.Surface:
    """The right answer: put the full-size art on the background first, then shrink both."""
    whole = opaque_surface(sprite.get_size())
    whole.fill(back)
    whole.blit(sprite, (0, 0))
    return pygame.transform.smoothscale(whole, size)


def _too_dark(small: pygame.Surface, right: pygame.Surface, back, draw=blit_shrunk) -> int:
    """How much darker than right the worst soft edge pixel is, in any color."""
    drawn = opaque_surface(small.get_size())
    drawn.fill(back)
    draw(drawn, small, (0, 0))
    soft = [(x, y) for x in range(small.get_width()) for y in range(small.get_height())
            if 0 < small.get_at((x, y)).a < 255]
    assert len(soft) > 50
    return max(right.get_at(at)[channel] - drawn.get_at(at)[channel] for at in soft for channel in range(3))


@pytest.mark.parametrize("position", P)
def test_a_shrunk_players_soft_edges_are_not_darkened(position) -> None:
    look = stand_in(position, *LIGHT)
    sprite = player_sprite(look.asset_key, look.primary, look.secondary, look.skin)
    size = place_scene(look.asset_key, SIZE).player.size
    back = family_color(F.INSIDE_RUN)
    right = _blended(sprite, size, back)
    assert _too_dark(shrink(sprite, size), right, back) <= 4
    # What this catches: the plain way.
    assert _too_dark(pygame.transform.smoothscale(sprite, size), right, back, pygame.Surface.blit) > 8
    # A TIRED player: gray, and just as clean. (pygame's grayscale garbles a subsurface of
    # odd width, as the full-size art can be; the game only dims shrunk copies.)
    tired = _dimmed(shrink(sprite, size))
    assert _too_dark(tired, _blended(_dimmed(sprite.copy()), size, back), back) <= 4
    assert pygame.mask.from_surface(tired, 0).count() == pygame.mask.from_surface(shrink(sprite, size), 0).count()


@pytest.mark.parametrize("position", P)
def test_heads_have_clean_edges_too(position, monkeypatch) -> None:
    look, crops = stand_in(position, *LIGHT), []
    monkeypatch.setattr(player_art, "shrink", lambda sprite, size: (crops.append(sprite), shrink(sprite, size))[1])
    player_art._player_head.cache_clear()
    head = player_head(FootballPlayerAppearance(look.asset_key, look.skin, look.primary, look.secondary), 44, rival=True)
    assert _too_dark(head, _blended(crops[0], head.get_size(), LIGHT[0]), LIGHT[0]) <= 4


def test_every_screen_draws_shrunk_heads_with_blit_shrunk() -> None:
    """A plain blit would bring the dark edge back."""
    for path in UI.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if path.name not in ("player_art.py", "football_lead_scene.py") and ("player_head(" in text or "look_head(" in text):
            assert "blit_shrunk(" in text, path.name
