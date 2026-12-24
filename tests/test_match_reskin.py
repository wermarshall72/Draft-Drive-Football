"""The retro match screen (plan step 21): end-zone names, STOPS labels in one size,
hand cards that keep every font when selected, shop position names in one size,
and the stepped pixel coin."""

from types import SimpleNamespace

import pygame
import pytest

from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_ai_teams import AI_TEAM_CATALOG
from src.engine.football_card_upgrades import FootballCardUpgrade
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
)
from src.ui import football_match_popups, pixel
from src.ui.football_card_faces import (
    draw_card_face,
    scheme_face,
    shop_face,
)
from src.ui.football_coin_toss import COIN_RADIUS, SPIN_MS, SPIN_STEPS, coin_sprite, draw_coin
from src.ui.football_match_field import END_ZONE_NAME_MARGIN, _end_zone, end_zone_name, field_geometry
from src.ui.football_match_hand import MIN_CARD_WIDTH, MAX_CARD_WIDTH, layout_groups
from src.ui.football_match_layout import FIELD_RECT, HAND_RECT
from src.ui.football_match_piles import pile_cards
from src.ui.football_match_popups import PopupState, draw_pile_popup
from src.ui.football_ui_kit import text_audit
from src.ui.style import STROKE_2
from tests.perk_helpers import roster

LONG_NAMES = (
    "Northern Saskatchewan Polytechnic Huskies",
    "The Extraordinarily Long Named Northern State University Fighting Owls",
    "Mountaineering Thunderhawks",
)
WIDTHS = (MIN_CARD_WIDTH, 80, 90, 100, MAX_CARD_WIDTH)
FAMILIES = sorted({definition.family.label.upper() for definition in DEFENSIVE_SCHEME_CATALOG.values()})


def _hand_height() -> int:
    offense, _defense = layout_groups(HAND_RECT, 3, 2, {})
    return offense.card_rects[0].height


# -- end zones ----------------------------------------------------------------------------

@pytest.mark.parametrize("left", [True, False])
def test_end_zone_names_are_whole_for_the_longest_names(left: bool) -> None:
    geometry = field_geometry(FIELD_RECT)
    zone = geometry.left_end_zone if left else geometry.right_end_zone
    surface = pygame.Surface((1280, 720))
    names = (*LONG_NAMES, *(team.name for team in AI_TEAM_CATALOG))
    for name in names:
        with text_audit() as records:
            _end_zone(surface, zone, pygame.Color("navy"), name, left=left, short="SHRT")
        lines = [text for text, _rect, _container in records]
        assert " ".join(lines) == name.upper(), (name, lines)
        for _text, drawn, _container in records:
            assert zone.contains(drawn), (name, drawn, zone)


def test_end_zone_names_use_big_letters_when_they_fit() -> None:
    zone = field_geometry(FIELD_RECT).left_end_zone
    length = zone.height - 2 * END_ZONE_NAME_MARGIN
    across = zone.width - 2 * END_ZONE_NAME_MARGIN
    font, lines = end_zone_name("Embers", length, across)
    assert lines == ["EMBERS"] and font.get_height() >= 36
    font, lines = end_zone_name(LONG_NAMES[0], length, across)
    assert lines == ["NORTHERN", "SASKATCHEWAN", "POLYTECHNIC", "HUSKIES"]
    assert font.get_height() >= 27


# -- STOPS labels ---------------------------------------------------------------------------


def test_stops_titles_are_one_size_on_every_defense_face() -> None:
    height = _hand_height()
    for width, card_height, gap in (*((width, height, 0) for width in WIDTHS), (196, 194, 40), (198, 243, 44)):
        sizes = set()
        for definition in DEFENSIVE_SCHEME_CATALOG.values():
            for selected in ((False,) if gap else (False, True)):
                rect = pygame.Rect(10, 10, width, card_height)
                surface = pygame.Surface((rect.right + 20, rect.bottom + 20))
                bars = {definition.lead: 4.0}
                with text_audit() as records:
                    draw_card_face(surface, rect,
                                   shop_face(definition) if gap else scheme_face(definition, bars=bars),
                                   edge=pygame.Color("white"), selected=selected, bottom_gap=gap)
                title = f"STOPS {definition.family.label.upper()}"
                pieces = [(text, drawn) for text, drawn, _box in records if text in title and len(text) > 2]
                assert " ".join(text for text, _drawn in pieces) == title, (definition.name, rect.size)
                # STOPS stands above the play it stops, in the narrow font where the play is big.
                sizes |= {drawn.height for text, drawn in pieces if text != "STOPS"}
                assert not any("..." in text for text, _rect, _box in records)
        assert len(sizes) == 1, (width, sizes)


def _pile_records(monkeypatch, pile_id: str, cards, used=frozenset()) -> dict[str, tuple]:
    """Each card of a pile popup by copy id (all rows): its box and its (text, rect)s."""
    monkeypatch.setattr(football_match_popups, "used_bonus_copies", lambda *_args: used)
    pile = "draw_pile" if pile_id.endswith("_draw") else "discard_pile"
    deck = FootballDeckState(cards, **{pile: cards})
    offensive = pile_id.startswith("offense")
    match = SimpleNamespace(team_a=roster("Owls"), team_a_coach_upgrades=(), team_a_offense_deck=deck if offensive else None,
                            team_a_defense_deck=None if offensive else deck)
    order = pile_cards(deck, pile_id, offensive=offensive)
    popup = PopupState()
    popup.show("pile", pile_id)
    tiles: dict[str, tuple] = {}
    row = 0
    while True:
        popup.pile_scroll = row
        with text_audit() as records:
            buttons = draw_pile_popup(pygame.Surface((1280, 720)), match, popup, lambda: None)
        for index, button in enumerate(buttons[1:]):  # after CLOSE, one per card shown
            tiles[order[row * 6 + index].copy_id] = (button.rect, [
                (text, drawn) for text, drawn, _box in records if button.rect.colliderect(drawn)])
        if row >= popup.pile_max_scroll:
            return tiles
        row += 1


def _pile_tiles(monkeypatch, pile_id: str, cards, used=frozenset()) -> dict[str, list[str]]:
    """Every text drawn on each card of a pile popup, by copy id (all rows)."""
    return {copy_id: [text for text, _rect in texts]
            for copy_id, (_box, texts) in _pile_records(monkeypatch, pile_id, cards, used).items()}


@pytest.mark.parametrize("pile_id", ("offense_draw", "offense_discard"))
def test_pile_popups_never_repeat_a_plays_name(monkeypatch, pile_id: str) -> None:
    both = tuple(FootballCardUpgrade)
    cards = tuple(FootballCardCopy(card_id, card_id, both) for card_id in OFFENSIVE_PLAY_CATALOG) \
        + tuple(FootballCardCopy(card_id, card_id) for card_id in BONUS_CARD_CATALOG)
    used_id = next(iter(BONUS_CARD_CATALOG))
    draw = pile_id.endswith("_draw")
    tiles = _pile_tiles(monkeypatch, pile_id, cards, frozenset() if draw else frozenset({used_id}))
    assert set(tiles) == {card.copy_id for card in cards}
    for card_id, play in OFFENSIVE_PLAY_CATALOG.items():
        texts = tiles[card_id]
        name = play.name.upper().replace("-", "- ").replace(" ", "")
        assert "".join(texts).replace(" ", "").count(name) == 1, (card_id, texts)
        assert f"{play.clock_seconds}S" in " ".join(texts), (card_id, texts)
    for card_id in BONUS_CARD_CATALOG:
        used = card_id == used_id and not draw
        assert ("BACK AT HALFTIME" in tiles[card_id]) is used, (card_id, tiles[card_id])


@pytest.mark.parametrize("pile_id", ("defense_draw", "defense_discard"))
def test_pile_popups_keep_every_stops_title(monkeypatch, pile_id: str) -> None:
    cards = tuple(FootballCardCopy(card_id, card_id) for card_id in DEFENSIVE_SCHEME_CATALOG)
    tiles = _pile_tiles(monkeypatch, pile_id, cards)
    for card_id, scheme in DEFENSIVE_SCHEME_CATALOG.items():
        assert f"STOPS {scheme.family.label.upper()}" in " ".join(tiles[card_id]), tiles[card_id]


@pytest.mark.parametrize("pile_id", ("defense_draw", "defense_discard"))
def test_pile_popup_stops_titles_are_one_size_and_clear_of_the_border(monkeypatch, pile_id: str) -> None:
    both = tuple(FootballCardUpgrade)
    cards = tuple(FootballCardCopy(card_id, card_id, both) for card_id in DEFENSIVE_SCHEME_CATALOG)
    records = _pile_records(monkeypatch, pile_id, cards)
    assert set(records) == set(DEFENSIVE_SCHEME_CATALOG)
    sizes = set()
    for card_id, (box, texts) in records.items():
        title = f"STOPS {DEFENSIVE_SCHEME_CATALOG[card_id].family.label.upper()}"
        lines = [rect for text, rect in texts if text in title and len(text) > 2 and text != "STOPS"]
        sizes |= {rect.height for rect in lines}
        assert not any(text.startswith("VS ") for text, _rect in texts)
        for _text, rect in texts:  # clear of the frame
            assert box.inflate(-2 * STROKE_2, -2 * STROKE_2).contains(rect.inflate(0, -7)), (card_id, texts)
    assert len(sizes) == 1, sizes


# -- hand cards -----------------------------------------------------------------------------

def test_selecting_a_hand_card_changes_no_text_size_or_line() -> None:
    from test_whole_text import _hand_faces

    height = _hand_height()
    for width in WIDTHS:
        rect = pygame.Rect(10, 10, width, height)
        for face in _hand_faces():
            drawn = []
            for selected in (False, True):
                surface = pygame.Surface((rect.right + 20, rect.bottom + 20))
                with text_audit() as records:
                    draw_card_face(surface, rect, face, edge=pygame.Color("white"), selected=selected)
                drawn.append([(text, box) for text, box, _container in records])
            assert drawn[0] == drawn[1], (face.name, width)


def test_hand_cards_show_the_position_on_a_gold_tag_and_their_bars_below() -> None:
    from test_whole_text import _hand_faces

    rect = pygame.Rect(10, 10, MIN_CARD_WIDTH, _hand_height())
    for face in _hand_faces():
        if face.lead is None:
            continue
        surface = pygame.Surface((rect.right + 20, rect.bottom + 20))
        with text_audit() as records:
            layout = draw_card_face(surface, rect, face, edge=pygame.Color("white"))
        code = next(drawn for text, drawn, _c in records if text == face.lead.code)
        assert layout.tag.contains(code.inflate(0, -7)) and layout.scene.contains(layout.tag)
        assert layout.lead.top >= layout.scene.bottom
        # Top left for a play, top right for a defense call.
        assert layout.tag.right == layout.scene.right if face.kind == "DEFENSE" else layout.tag.left == layout.scene.left


# -- shop position names --------------------------------------------------------------------

# -- the coin -------------------------------------------------------------------------------

def test_the_coin_spins_in_stepped_pixel_frames_without_smoothing(monkeypatch) -> None:
    def no_smoothing(*_args, **_kwargs):
        raise AssertionError("the coin is never smooth-scaled")

    monkeypatch.setattr(pygame.transform, "smoothscale", no_smoothing)
    coin_sprite.cache_clear()
    surface = pygame.Surface((400, 400))
    widths = set()
    original_blit = pygame.Surface.blit
    for elapsed in range(0, SPIN_MS + 100, 25):
        drawn = []

        class Recorder(pygame.Surface):
            def blit(self, source, dest, *args, **kwargs):  # noqa: D401 - a recorder
                drawn.append((source.get_size(), dest))
                return original_blit(self, source, dest, *args, **kwargs)

        canvas = Recorder((400, 400))
        draw_coin(canvas, (200, 200), "heads", elapsed)
        (size, dest), = drawn
        widths.add(size[0])
        assert size[0] % pixel.DOT == 0 and dest[1] % pixel.DOT == (200 - COIN_RADIUS) % pixel.DOT
    assert len(widths) <= len(SPIN_STEPS) and len(widths) >= 3
    draw_coin(surface, (200, 200), "tails", None)  # flat on its face after the spin
