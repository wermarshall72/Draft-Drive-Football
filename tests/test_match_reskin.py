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
    ROW_STEP,
    STOPS_SHORT,
    FACT,
    draw_card_face,
    scheme_face,
    shop_face,
)
from src.ui.football_card_variants import SIDE
from src.ui.football_coin_toss import COIN_RADIUS, SPIN_MS, SPIN_STEPS, coin_sprite, draw_coin
from src.ui.football_display import _POSITION_LABELS
from src.ui.football_match_field import END_ZONE_NAME_MARGIN, _end_zone, end_zone_name, field_geometry
from src.ui.football_match_hand import MIN_CARD_WIDTH, MAX_CARD_WIDTH, layout_groups
from src.ui.football_match_layout import FIELD_RECT, HAND_RECT
from src.ui.football_match_piles import pile_cards
from src.ui.football_match_popups import PopupState, draw_pile_popup
from src.ui.football_shop_card_paint import position_name_font
from src.ui.football_ui_kit import plain_font, text_audit
from src.ui.style import STROKE_2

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

def _stops_heights(records, family_lines: list[str]) -> set[int]:
    """Heights of STOPS and the family lines under it (not the card's name)."""
    stops = next(drawn for text, drawn, _container in records if text == "STOPS")
    return {drawn.height for text, drawn, _container in records
            if drawn.top >= stops.top and (text == "STOPS" or text in family_lines)}


def _family_words(family: str) -> list[str]:
    """Every piece a family may wrap into (words, and PLAY- / ACTION at its hyphen)."""
    pieces = {family, *family.split(" ")}
    for word in family.split(" "):
        if "-" in word:
            head, tail = word.split("-", 1)
            pieces |= {f"{head}-", tail, f"{head}-{tail}"}
    words = family.replace("-", "- ").split(" ")
    pieces |= {" ".join(words[i:j]).replace("- ", "-") for i in range(len(words))
               for j in range(i + 1, len(words) + 1)}
    return sorted(pieces)


def test_stops_labels_are_one_size_on_every_defense_face() -> None:
    expected = plain_font(FACT).get_height()
    height = _hand_height()
    for definition in DEFENSIVE_SCHEME_CATALOG.values():
        family = definition.family.label.upper()
        pieces = _family_words(family)
        faces = []
        for width in WIDTHS:
            for selected in (False, True):
                faces.append((pygame.Rect(10, 10, width, height), selected, 0))
        for width, card_height, gap in ((196, 194, 40), (198, 243, 44)):
            faces.append((pygame.Rect(10, 10, width, card_height), False, gap))
        for rect, selected, gap in faces:
            surface = pygame.Surface((rect.right + 20, rect.bottom + 20))
            with text_audit() as records:
                bars = {position: 4.0 for position in definition.contributors}
                draw_card_face(surface, rect, shop_face(definition) if gap else scheme_face(definition, bars=bars),
                               edge=pygame.Color("white"), selected=selected, bottom_gap=gap)
            drawn = [text for text, _rect, _container in records]
            if gap:  # one line on a wide card
                assert any(text in (f"STOPS {family}", "STOPS PLAY-ACTION") for text in drawn), (definition.name, drawn)
                continue
            assert "STOPS" in drawn, (definition.name, rect.size)
            assert any(text in pieces for text in drawn), (definition.name, rect.size, drawn)
            assert _stops_heights(records, pieces) == {expected}, (definition.name, rect.size)
            assert not any("..." in text for text in drawn)


def _pile_records(monkeypatch, pile_id: str, cards, used=frozenset()) -> dict[str, tuple]:
    """Each card of a pile popup by copy id (all rows): its box and its (text, rect)s."""
    monkeypatch.setattr(football_match_popups, "used_bonus_copies", lambda *_args: used)
    pile = "draw_pile" if pile_id.endswith("_draw") else "discard_pile"
    deck = FootballDeckState(cards, **{pile: cards})
    offensive = pile_id.startswith("offense")
    match = SimpleNamespace(team_a_offense_deck=deck if offensive else None,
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
def test_pile_popups_keep_every_stops_line(monkeypatch, pile_id: str) -> None:
    cards = tuple(FootballCardCopy(card_id, card_id) for card_id in DEFENSIVE_SCHEME_CATALOG)
    tiles = _pile_tiles(monkeypatch, pile_id, cards)
    for card_id, scheme in DEFENSIVE_SCHEME_CATALOG.items():
        family = scheme.family.label.upper()
        after = " ".join(tiles[card_id]).split("STOPS ", 1)[1]
        assert after == STOPS_SHORT.get(family, family), (card_id, tiles[card_id])


@pytest.mark.parametrize("pile_id", ("defense_draw", "defense_discard"))
def test_pile_popup_stops_lines_are_close_and_clear_of_the_border(monkeypatch, pile_id: str) -> None:
    both = tuple(FootballCardUpgrade)
    cards = tuple(FootballCardCopy(card_id, card_id, both) for card_id in DEFENSIVE_SCHEME_CATALOG)
    records = _pile_records(monkeypatch, pile_id, cards)
    assert set(records) == set(DEFENSIVE_SCHEME_CATALOG)
    for card_id, (box, texts) in records.items():
        start = next(i for i, (text, _rect) in enumerate(texts) if text.startswith("STOPS"))
        under = [rect for text, rect in texts[start:] if not text.startswith("+")]
        steps = {below.top - above.top for above, below in zip(under, under[1:])}
        assert steps <= {ROW_STEP}, (card_id, texts)
        # Clear of the variants under them, which are clear of the frame.
        assert under[-1].bottom <= box.bottom - SIDE - 2 * STROKE_2, (card_id, box, texts)


def test_pile_popup_says_stops_in_the_one_stops_size(monkeypatch) -> None:
    cards = tuple(FootballCardCopy(f"d{index}", card_id)
                  for index, card_id in enumerate(DEFENSIVE_SCHEME_CATALOG))
    expected = plain_font(FACT).get_height()
    for copy_id, (_box, texts) in _pile_records(monkeypatch, "defense_draw", cards).items():
        assert not any(text.startswith("VS ") for text, _rect in texts)
        start = next(i for i, (text, _rect) in enumerate(texts) if text.startswith("STOPS"))
        assert {rect.height for _text, rect in texts[start:]} == {expected}, (copy_id, texts)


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


def test_hand_card_rows_show_the_position_beside_its_pips() -> None:
    from test_whole_text import _hand_faces

    rect = pygame.Rect(10, 10, MIN_CARD_WIDTH, _hand_height())
    for face in _hand_faces():
        if not face.rows:
            continue
        surface = pygame.Surface((rect.right + 20, rect.bottom + 20))
        with text_audit() as records:
            layout = draw_card_face(surface, rect, face, edge=pygame.Color("white"))
        for row, box in zip(face.rows, layout.rows):
            code = next(drawn for text, drawn, _c in records if text == row.code and box.inflate(0, 6).contains(drawn))
            assert code.height == plain_font(FACT).get_height()
            assert box.left < code.left and code.right < box.centerx


# -- shop position names --------------------------------------------------------------------

@pytest.mark.parametrize("width", [150, 172, 184])
def test_shop_position_names_share_one_size_and_stay_whole(width: int) -> None:
    font = position_name_font(width)
    for label in _POSITION_LABELS.values():
        assert font.size(label.upper())[0] <= width, (label, width)
    assert position_name_font(width).get_height() == font.get_height()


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
