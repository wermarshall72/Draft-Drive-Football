"""Which defense stops which play, at a glance (plan step 31A): the four symbols, a defense's
green and red boxes, the symbols after a rival's play, and how long an upgrade lasts."""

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
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    FootballCardFamily, FootballPosition, FootballStopResult, FootballTeamSide, family_stop_result,
)
from src.engine.football_shop_models import FootballUpgradeDuration
from src.ui import (
    collection_pictures, football_depth_chart, football_inspect, football_match_outcome,
    football_shop_roster, how_to_play, play_symbols, upgrade_symbols,
)
from src.ui.football_card_boxes import card_boxes, draw_card_boxes
from src.ui.football_card_faces import (
    copy_face, draw_card_face, draw_mini_face, play_face, scheme_face, shop_face,
)
from src.ui.football_match_events import outcome, why_line
from src.ui.football_ui_kit import text_audit
from src.ui.play_symbols import (
    card_symbol, draw_matchup_boxes, family_color, flat_symbol, matchup, matchup_boxes,
)
from src.ui.style import CARD_PASS_ART, CARD_RUN_ART, MATCHUP_BEATS, MATCHUP_LOSES, UPGRADE_NEXT_GAME, UPGRADE_WHOLE_RUN
from src.ui.upgrade_symbols import DURATION_COLORS, DURATION_WORDS, duration_symbol
from tests.test_four_plays import _snap_against

F = FootballCardFamily
A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
NEXT, RUN = FootballUpgradeDuration.TEMPORARY, FootballUpgradeDuration.PERMANENT
WHITE = pygame.Color("white")
PLAIN_PLAYS = [card for card in OFFENSIVE_PLAY_CATALOG.values() if card.effect is None]
PLAIN_CALLS = [card for card in DEFENSIVE_SCHEME_CATALOG.values() if card.effect is None]
CALLS = {card.family: card.action for card in PLAIN_CALLS}
SNAPS = {card.family: card.action for card in PLAIN_PLAYS}


@pytest.fixture(autouse=True)
def _fonts() -> None:
    pygame.font.init()


# -- the symbols ----------------------------------------------------------------------------

def test_each_play_has_its_own_symbol_in_its_own_color() -> None:
    assert play_symbols._DRAWINGS == {
        F.INSIDE_RUN: play_symbols._hammer, F.OUTSIDE_RUN: play_symbols._bolt,
        F.SHORT_PASS: play_symbols._target, F.DEEP_PASS: play_symbols._rocket}
    assert [family_color(family) for family in F] == [
        CARD_RUN_ART if family.is_run else CARD_PASS_ART for family in F]


@pytest.mark.parametrize("side", (12, 16, 20, 28, 44))
def test_the_symbols_differ_at_every_size(side: int) -> None:
    """Told apart by shape alone, without their color."""
    shapes = {family: pygame.mask.from_surface(flat_symbol(family, side, WHITE, (0, 0, 0))) for family in F}
    for one, two in combinations(F, 2):
        both = shapes[one].overlap_area(shapes[two], (0, 0))
        assert both / (shapes[one].count() + shapes[two].count() - both) < 0.72, (one, two, side)


def test_every_card_everywhere_shows_its_plays_symbol(monkeypatch) -> None:
    """Hand, active defense and drag (one face), pile top, Playbook, shop, and hover box: a
    play's symbol for a play, and the same one in a shield for the defense that beats it."""
    from src.ui import football_card_boxes, football_lead_scene

    asked = []

    def watched(family, defense, side):
        asked.append((family, defense))
        return card_symbol(family, defense, side)

    monkeypatch.setattr(football_lead_scene, "card_symbol", watched)
    monkeypatch.setattr(football_card_boxes, "card_symbol", watched)
    surface = pygame.Surface((400, 400))
    for card in (*OFFENSIVE_PLAY_CATALOG.values(), *DEFENSIVE_SCHEME_CATALOG.values()):
        defense = card.card_id in DEFENSIVE_SCHEME_CATALOG
        live = scheme_face(card, bars={card.lead: 4.0}) if defense else play_face(
            card, clock="22S", bars={card.lead: 4.0})
        copy = copy_face(FootballCardCopy("copy", card.card_id), not defense)
        for draw in (
            lambda: draw_card_face(surface, pygame.Rect(4, 4, 72, 202), live, edge=WHITE),
            lambda: draw_card_face(surface, pygame.Rect(4, 4, 198, 243), shop_face(card), edge=WHITE, bottom_gap=44),
            lambda: draw_mini_face(surface, pygame.Rect(4, 4, 71, 95), copy, edge=WHITE),
            lambda: draw_card_boxes(surface, card_boxes(card), pygame.Rect(10, 200, 72, 150)),
        ):
            football_lead_scene.lead_scene.cache_clear()
            asked.clear()
            draw()
            assert asked and set(asked) == {(card.family, defense)}, card.card_id


# -- a defense's two boxes --------------------------------------------------------------------

def test_the_boxes_are_the_engines_own_stop_results() -> None:
    for defense in F:
        beats, loses = matchup(defense)
        results = {play: family_stop_result(defense, play) for play in F}
        assert beats == (defense,) and results[defense] is FootballStopResult.BIG_STOP
        assert set(loses) == {play for play in F if results[play] is FootballStopResult.OPEN}
        assert len(loses) == 2 and all(play.is_run is not defense.is_run for play in loses)


def test_real_snaps_agree_with_the_boxes() -> None:
    for defense, call in CALLS.items():
        beats, loses = matchup(defense)
        for play, action in SNAPS.items():
            state, index = _snap_against(call, action, B)
            assert why_line(state, index) == (
                "STOPPED" if play in beats else "" if play in loses else "SLOWED"), (defense, play)


@pytest.mark.parametrize("size", ((64, 38), (106, 38), (186, 26), (93, 42)))
def test_the_boxes_show_a_check_and_an_x_with_the_right_symbols(size, monkeypatch) -> None:
    drawn, marks = [], []
    monkeypatch.setattr(play_symbols, "flat_symbol", lambda play, side, color, detail: (
        drawn.append((play, side, tuple(detail))), flat_symbol(play, side, color, detail))[1])
    mark = play_symbols._mark
    monkeypatch.setattr(play_symbols, "_mark", lambda surface, good, *rest: (
        marks.append(good), mark(surface, good, *rest))[1])
    for family in F:
        drawn.clear(), marks.clear()
        surface = pygame.Surface(size)
        with text_audit() as records:
            draw_matchup_boxes(surface, surface.get_rect(), family)
        assert not list(records)  # no words and no yards
        beats, loses = matchup(family)
        assert [(play, color) for play, _side, color in drawn] == [
            *((play, tuple(MATCHUP_BEATS)) for play in beats), *((play, tuple(MATCHUP_LOSES)) for play in loses)]
        assert marks == [True, False] and min(side for _play, side, _color in drawn) >= 12
        for box, color in zip(matchup_boxes(surface.get_rect()), (MATCHUP_BEATS, MATCHUP_LOSES)):
            assert surface.get_at((box.left + 4, box.top + 1))[:3] == tuple(color)[:3]


def test_every_defense_card_has_boxes_clear_of_its_variants_and_no_play_has() -> None:
    from src.engine.football_enums import FootballCardUpgrade

    surface = pygame.Surface((300, 300))
    for card in DEFENSIVE_SCHEME_CATALOG.values():
        for upgrades in ((), tuple(FootballCardUpgrade)):
            for rect, gap, face in (
                (pygame.Rect(4, 4, 72, 202), 0, scheme_face(card, bars={card.lead: 4.0}, upgrades=upgrades)),
                (pygame.Rect(4, 4, 198, 243), 44, shop_face(card, upgrades=upgrades)),
            ):
                layout = draw_card_face(surface, rect, face, edge=WHITE, bottom_gap=gap)
                assert len(layout.boxes) == 2 and len(layout.variants) == len(face.variants)
                for box in layout.boxes:
                    assert rect.contains(box) and not box.colliderect(layout.scene)
                    assert not any(box.colliderect(mark) for mark in layout.variants)
                    assert layout.lead is None or not box.colliderect(layout.lead)
                assert not any(mark.colliderect(layout.scene) for mark in layout.variants)
    play = draw_card_face(surface, pygame.Rect(4, 4, 72, 202),
                          play_face(PLAIN_PLAYS[0], clock="22S", bars={PLAIN_PLAYS[0].lead: 4.0}), edge=WHITE)
    assert play.boxes == ()


# -- after a play ------------------------------------------------------------------------------

def _strip(shown, monkeypatch) -> tuple[bytes, list, list[str]]:
    drawn = []
    real = play_symbols.draw_versus
    monkeypatch.setattr(football_match_outcome, "draw_versus", lambda surface, play, defense, *rest: (
        drawn.append((play, defense)), real(surface, play, defense, *rest))[1])
    surface = pygame.Surface((1280, 720))
    with text_audit() as records:
        football_match_outcome.draw_outcome_strip(
            surface, pygame.Rect(16, 404, 1248, 68), shown, prompt="", actions=[],
            playback_label=None, elapsed_ms=5000)
    return pygame.image.tobytes(surface, "RGB"), drawn, [text for text, _rect, _box in records]


def _told(state, index):
    before = state.match_events[index - 1] if index else None
    return outcome(state.match_events[index], before, "Home", "Away", why=why_line(state, index))


def test_a_rival_play_shows_its_symbol_beside_my_defenses(monkeypatch) -> None:
    for defense, call in CALLS.items():
        for play, action in SNAPS.items():
            state, index = _snap_against(call, action, B)
            shown = _told(state, index)
            assert shown.matchup == (play, defense)
            _pixels, drawn, texts = _strip(shown, monkeypatch)
            assert drawn == [(play, defense)]
            words = {FootballStopResult.BIG_STOP: "STOPPED", FootballStopResult.SMALL_STOP: "SLOWED"}
            result = words.get(family_stop_result(defense, play))
            assert (result in texts) if result else not {"STOPPED", "SLOWED"} & set(texts)


def test_my_own_play_never_shows_or_hints_at_the_rivals_call(monkeypatch) -> None:
    for action in SNAPS.values():
        pictures: dict[bool, set] = {}  # by whether the gain made a first down, which is public
        for call in CALLS.values():
            state, index = _snap_against(call, action, A)
            event = state.match_events[index]
            assert event.play_result.defensive_scheme is call  # the engine knows it ...
            shown = _told(state, index)
            assert shown.matchup is None and shown.why == ""
            # ... and the same result makes the same picture whatever it was.
            same = replace(shown, headline="+3 YARDS")
            pixels, drawn, texts = _strip(same, monkeypatch)
            assert drawn == [] and not any(
                word in " ".join(texts) for word in ("DEFENSE", "STOPPED", "SLOWED", "STOPS"))
            pictures.setdefault("FIRST DOWN" in shown.headline, set()).add(pixels)
        assert all(len(same) == 1 for same in pictures.values()), action
        assert sum(map(len, pictures.values())) < len(CALLS)


# -- how long an upgrade lasts --------------------------------------------------------------------

def test_the_two_upgrade_symbols_differ_and_have_their_colors_and_words() -> None:
    assert DURATION_WORDS == {NEXT: "NEXT GAME", RUN: "WHOLE RUN"}
    assert DURATION_COLORS == {NEXT: UPGRADE_NEXT_GAME, RUN: UPGRADE_WHOLE_RUN}
    for side in (16, 22, 60):
        glass, arrow = duration_symbol(NEXT, side), duration_symbol(RUN, side)
        gold, blue = (pygame.transform.average_color(picture, consider_alpha=True) for picture in (glass, arrow))
        assert gold[0] > gold[2] + 40 and blue[2] > blue[0] + 40, (side, gold, blue)


@pytest.mark.slow
def test_both_upgrade_symbols_show_everywhere(tmp_path: Path, monkeypatch) -> None:
    from src.engine.football_shop_catalog import PLAYER_UPGRADE_CATALOG
    from src.ui.collection_items import UPGRADES
    from src.engine.football_shop_models import FootballShopSection
    from src.ui.collection_view import tab_pages, tile_rects
    from tests.test_football_shop_screens import _shop_desktop
    from tests.test_football_desktop import _activate, _surface

    shown: set = set()
    for module in (upgrade_symbols, football_depth_chart, football_shop_roster, collection_pictures):
        monkeypatch.setattr(module, "duration_symbol", lambda duration, side: (
            shown.add(duration), duration_symbol(duration, side))[1])

    def seen(draw) -> tuple[set, set]:
        shown.clear()
        with text_audit() as records:
            draw()
        texts = {text for text, _rect, _box in records}
        return set(shown), {words for words in DURATION_WORDS.values() if words in texts}

    both = ({NEXT, RUN}, {"NEXT GAME", "WHOLE RUN"})
    cards = {duration: next(card for card in PLAYER_UPGRADE_CATALOG if card.upgrade.duration is duration
                            and card.upgrade.position is FootballPosition.QB) for duration in (NEXT, RUN)}
    desktop = _shop_desktop(tmp_path)
    controller = desktop.football_controller
    offers = controller._shop._offers[FootballShopSection.TEAM]
    offers[0], offers[1] = cards[NEXT], cards[RUN]
    desktop.run_screen.state = controller.state
    surface = _surface()
    draw = lambda: desktop.router.draw(surface)  # noqa: E731
    assert seen(draw) == both  # the shop cards
    for duration, card in cards.items():  # the hover box
        content = football_inspect.player_upgrade_inspect(card, desktop.run_screen.state.shop)
        box = lambda: football_inspect.draw_inspect_panel(  # noqa: E731
            surface, pygame.Rect(20, 100, 180, 150), content, surface.get_rect())
        assert seen(box) == ({duration}, {DURATION_WORDS[duration]})
    for card in cards.values():
        controller.buy_shop_card(FootballShopSection.TEAM, card.card_id)
    desktop.run_screen.state = controller.state
    popup = desktop.run_screen._shop_view().player_popup
    popup.open(FootballPosition.QB)
    assert both[0] <= seen(draw)[0] and seen(draw)[1] == both[1]  # the player popup
    popup.close()
    _activate(desktop, "DEPTH CHART")
    review = desktop.run_screen.shop_review
    review.clock = lambda: 10 ** 7
    assert NEXT in seen(draw)[0]  # the chip on the card's front
    review.flips[("player", "QB")] = (True, 0)
    assert seen(draw) == both  # its back
    desktop.navigate("collection")
    view = desktop.collection_screen.view
    view._show_tab(UPGRADES)
    view._show_page(next(page for page in tab_pages(UPGRADES) if any(
        item.duration for item, _rect, _number in tile_rects(UPGRADES, page))))
    assert seen(draw) == both  # the Collection


# -- HOW TO PLAY -------------------------------------------------------------------------------------

def test_how_to_play_shows_the_real_rule_in_pictures(monkeypatch) -> None:
    drawn = []
    monkeypatch.setattr(how_to_play, "draw_versus", lambda surface, play, defense, *_rest: drawn.append((play, defense)))
    with text_audit() as records:
        how_to_play.HowToPlayScreen(None, lambda *_: None, lambda: None).draw(pygame.Surface((1280, 720)))
    texts = [text for text, _rect, _box in records]
    said = {FootballStopResult.BIG_STOP: ("STOPPED", "SAME SYMBOL"), FootballStopResult.SMALL_STOP: ("SLOWED", "SAME COLOR"),
            FootballStopResult.OPEN: ("WIDE OPEN", "OTHER COLOR")}
    assert len(drawn) == 3
    for (play, defense), (shown, result, why, _ink) in zip(drawn, how_to_play.MATCHES):
        assert shown is play and said[family_stop_result(defense, play)] == (result, why)
        assert result in texts and why in texts
    assert {heading for column in how_to_play.COLUMNS for heading in column} == {
        how_to_play.MATCH_HEADING, *(heading for heading, _text in how_to_play.SECTIONS)}
