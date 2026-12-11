"""Card and draft text is drawn whole: every real play, defense call, bonus card,
family, and coach name, at every hand card width, never shortened with "..."."""

from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football_coaches import DEFENSIVE_COACHES, OFFENSIVE_COACHES
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
)
from src.engine.football_player_catalog import PLAYER_TYPES
from src.engine.football_coaches import FootballCoachPair
from src.ui import football_match_perks, football_player_draft_view as draft_view
from src.ui.football_card_faces import (
    SOFT_BREAKS,
    bonus_face,
    card_identity,
    draw_card_face,
    draw_mini_face,
    play_face,
    scheme_face,
    shop_face,
)
from src.ui.football_match_hand import MAX_CARD_WIDTH, MIN_CARD_WIDTH, layout_groups
from src.ui.football_match_layout import FIELD_RECT, HAND_RECT
from src.ui.football_ui_kit import text_audit

HAND_WIDTHS = range(MIN_CARD_WIDTH, MAX_CARD_WIDTH + 1)
QUICK_WIDTHS = (MIN_CARD_WIDTH, 80, 90, 100, MAX_CARD_WIDTH)
SHOP_SIZES = ((195, 209), (198, 252))  # shop offer and Playbook cards (bottom gap 44)


def _hand_height() -> int:
    offense, _defense = layout_groups(HAND_RECT, 3, 2, {})
    return offense.card_rects[0].height


def _whole(text: str) -> str:
    """Text without spaces, and with a name's soft break ('QUARTER-BACK') undone."""
    for word, broken in SOFT_BREAKS.items():
        text = text.replace(broken, word)
    return text.replace(" ", "")


def _face_records(face, rect, *, border=2, bottom_gap=6):
    surface = pygame.Surface((rect.right + 20, rect.bottom + 20))
    with text_audit() as records:
        layout = draw_card_face(surface, rect, face, border=border, bottom_gap=bottom_gap)
    return list(records), layout


def _hand_faces():
    for definition in OFFENSIVE_PLAY_CATALOG.values():
        bars = {position: 4.0 for position in definition.contributors}
        yield "live", play_face(definition, cells=(("7", "EST YDS"), ("22s", "CLOCK")), bars=bars)
        yield "base", play_face(definition, cells=(("7", "BASE YDS"), ("22s", "BASE CLOCK")), bars=bars)
    for definition in DEFENSIVE_SCHEME_CATALOG.values():
        yield "scheme", scheme_face(definition, bars={position: 4.0 for position in definition.contributors})
    for definition in BONUS_CARD_CATALOG.values():
        yield "bonus", bonus_face(definition)


def _assert_face_whole(kind, face, records, rect) -> None:
    texts = [text for text, _rect, _container in records]
    for text, drawn, _container in records:
        assert "..." not in text and "…" not in text, (face.name, rect.size, text)
        assert rect.left <= drawn.left and drawn.right <= rect.right, (face.name, rect.size, text, drawn)
    joined = _whole("".join(texts))
    assert _whole(face.name) in joined, (face.name, rect.size, texts)
    if face.stops is not None:
        assert _whole(face.stops[0]) in joined, (face.name, rect.size, texts)
    if kind == "base":
        assert any("BASE" in text for text in texts), (face.name, rect.size, texts)
    if kind == "live":
        assert "EST YDS" in " ".join(texts), (face.name, rect.size, texts)


def _check_hand_widths(widths) -> None:
    height = _hand_height()
    for width in widths:
        for kind, face in _hand_faces():
            for border in (2, 4):  # normal, then selected or active
                rect = pygame.Rect(10, 10, width, height)
                records, _layout = _face_records(face, rect, border=border)
                _assert_face_whole(kind, face, records, rect)


def test_hand_cards_show_names_stops_and_captions_whole_quick() -> None:
    _check_hand_widths(QUICK_WIDTHS)


@pytest.mark.slow
def test_hand_cards_show_names_stops_and_captions_whole_at_every_width() -> None:
    _check_hand_widths(HAND_WIDTHS)


def test_shop_and_playbook_faces_are_whole() -> None:
    catalog = (*OFFENSIVE_PLAY_CATALOG.values(), *DEFENSIVE_SCHEME_CATALOG.values(),
               *BONUS_CARD_CATALOG.values())
    for size in SHOP_SIZES:
        for definition in catalog:
            face = shop_face(definition)
            rect = pygame.Rect((10, 10), size)
            records, _layout = _face_records(face, rect, border=4, bottom_gap=44)
            _assert_face_whole("shop", face, records, rect)


def _name_lines(records, layout, rect):
    return [(text, drawn.size, drawn.left - rect.left) for text, drawn, _container in records
            if layout.name.top <= drawn.top and drawn.bottom <= layout.middle.top + 4]


@pytest.mark.parametrize("width", QUICK_WIDTHS)
def test_selecting_a_hand_card_keeps_its_name_font_and_lines(width: int) -> None:
    rect = pygame.Rect(10, 10, width, _hand_height())
    for _kind, face in _hand_faces():
        normal, layout = _face_records(face, rect, border=2)
        selected, selected_layout = _face_records(face, rect, border=4)
        assert layout.name == selected_layout.name
        assert _name_lines(normal, layout, rect) == _name_lines(selected, selected_layout, rect), face.name


def _rejoin(lines: list[str]) -> str:
    """Lines put back together: a line after one ending in its own hyphen joins it."""
    text = lines[0]
    for line in lines[1:]:
        text += line if text.endswith("-") else f" {line}"
    return text


MINI_SIZES = ((79, 108), (108, 160), (112, 166))  # a pile top; Green Dog and Read Keys cards


def _mini_cards():
    for card_id in (*OFFENSIVE_PLAY_CATALOG, *BONUS_CARD_CATALOG):
        yield card_id, True
    for card_id in DEFENSIVE_SCHEME_CATALOG:
        yield card_id, False


@pytest.mark.parametrize("size", MINI_SIZES)
def test_mini_faces_break_names_only_at_spaces_and_hyphens(size) -> None:
    rect = pygame.Rect((10, 10), size)
    surface = pygame.Surface((200, 220))
    for card_id, offensive in _mini_cards():
        identity = card_identity(card_id, offensive)
        with text_audit() as records:
            draw_mini_face(surface, rect, identity)
        lines = [text for _top, text in sorted((drawn.top, text) for text, drawn, container in records
                                                if container == rect)]
        assert all("..." not in line for line in lines), (identity[0], size, lines)
        assert _whole(_rejoin(lines)) == _whole(identity[0].upper()), (identity[0], size, lines)
        assert _rejoin(lines).replace("QUARTER-BACK", "QUARTERBACK") == identity[0].upper()


@pytest.mark.parametrize("count", range(1, 8))
def test_read_keys_header_is_whole(monkeypatch, count: int) -> None:
    cards = tuple(list(OFFENSIVE_PLAY_CATALOG)[:count])
    monkeypatch.setattr(football_match_perks, "read_keys_cards", lambda _match, *_: cards)
    expected = f"Rival's offensive hand · {count} card{'s' if count != 1 else ''} · [R] hide"
    surface = pygame.Surface((1280, 720))
    with text_audit() as records:
        panel = football_match_perks.draw_read_keys_panel(surface, FIELD_RECT, None)
    header = [(text, drawn) for text, drawn, _container in records if text == expected]
    assert header, [text for text, _drawn, _container in records]
    assert panel.contains(header[0][1])


def _draft_desktop(tmp_path: Path):
    from test_player_draft_redesign import _to_draft

    return _to_draft(tmp_path)


@pytest.mark.slow
def test_draft_staff_line_shows_both_coach_names(tmp_path: Path) -> None:
    desktop = _draft_desktop(tmp_path)
    state = desktop.football_controller.state
    view = desktop.run_screen._player_draft_view()
    surface = pygame.Surface((1280, 720))
    for offense in OFFENSIVE_COACHES:
        for defense in DEFENSIVE_COACHES:
            builder = replace(state.team_builder, selected_coach_pair=FootballCoachPair(offense, defense))
            with text_audit() as records:
                view._draw_sidebar(surface, builder)
            texts = [text for text, drawn, _container in records
                     if drawn.bottom <= draft_view.SIDEBAR.top + draft_view._ROWS_TOP]
            for text, drawn, container in records:
                assert "..." not in text and container.inflate(2, 2).contains(drawn), (text, drawn)
            joined = " ".join(texts)
            assert offense.name in joined and defense.name in joined, texts


@pytest.mark.slow
def test_partner_callouts_are_whole_for_every_player_pair(tmp_path: Path) -> None:
    desktop = _draft_desktop(tmp_path)
    state = desktop.football_controller.state
    builder = state.team_builder
    view = desktop.run_screen._player_draft_view()
    candidate = builder.current_offer[0].player
    card = draft_view.pair_card_rects(3)[0]
    inner = card.inflate(-24, 0)
    box = pygame.Rect(inner.left, card.top + draft_view._PARTNER_TOP, inner.width,
                      draft_view._PERK_TOP - draft_view._PARTNER_TOP - 6)
    surface = pygame.Surface((1280, 720))
    by_position = {}
    for player_type in PLAYER_TYPES:
        by_position.setdefault(player_type.position, []).append(player_type)
    checked = set()
    for player_type in PLAYER_TYPES:
        partner = player_type.partner_position
        if partner is None:
            continue
        player = replace(candidate, position=player_type.position, player_type_id=player_type.type_id)
        for mate in by_position[partner]:
            if (partner, mate.name) in checked:
                continue
            checked.add((partner, mate.name))
            drafted = replace(candidate, name=mate.name, position=partner, player_type_id=mate.type_id)
            linked = replace(builder, selected_players={partner: drafted})
            text, _ = draft_view.partner_callout(linked, player)
            with text_audit() as records:
                view._draw_partnership(surface, box, player, linked)
            texts = [t for t, _drawn, _container in records]
            for t, drawn, container in records:
                assert "..." not in t and container.inflate(2, 2).contains(drawn), (t, drawn, container)
                assert drawn.bottom <= card.top + draft_view._PERK_TOP, (t, drawn)
            assert text in " ".join(texts), texts
