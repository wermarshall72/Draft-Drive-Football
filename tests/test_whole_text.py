"""Card and draft text is drawn whole: every real play, defense call, bonus card,
family, and coach name, at every hand card width, never shortened with "..."."""

from dataclasses import replace
from types import SimpleNamespace
from pathlib import Path

import pygame
import pytest

from src.engine.football_card_upgrades import FootballCardCopy, FootballCardUpgrade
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
    UPGRADE_ROW_HEIGHT,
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
from src.ui.football_match_piles import card_tag
from src.ui.football_ui_kit import text_audit

from test_football_result_screen import finished  # noqa: F401  (fixture)

HAND_WIDTHS = range(MIN_CARD_WIDTH, MAX_CARD_WIDTH + 1)
QUICK_WIDTHS = (MIN_CARD_WIDTH, 80, 90, 100, MAX_CARD_WIDTH)
SHOP_SIZES = ((196, 194, 40), (198, 243, 44))  # shop offer and Playbook cards, and their bottom gaps
LONG_TEAM = "Northern Saskatchewan Polytechnic Huskies"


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
    from src.ui.football_card_faces import draw_shop_card

    catalog = (*OFFENSIVE_PLAY_CATALOG.values(), *DEFENSIVE_SCHEME_CATALOG.values(),
               *BONUS_CARD_CATALOG.values())
    for width, height, gap in SHOP_SIZES:
        for definition in catalog:
            face = shop_face(definition)
            rect = pygame.Rect(10, 10, width, height)
            for selected in (False, True):
                surface = pygame.Surface((rect.right + 20, rect.bottom + 20))
                with text_audit() as records:
                    draw_shop_card(surface, rect, face, edge=pygame.Color("white"),
                                   selected=selected, bottom_gap=gap)
                _assert_face_whole("shop", face, list(records), rect)


def _assert_records_whole(records, where) -> list[str]:
    texts = []
    for text, drawn, container in records:
        assert "..." not in text and "\u2026" not in text, (where, text)
        assert container.inflate(2, 2).contains(drawn), (where, text, drawn, container)
        texts.append(text)
    return texts


def _long_shop(tmp_path: Path):
    from test_football_shop_screens import _shop_desktop

    return _shop_desktop(tmp_path, team_name=LONG_TEAM, primary="navy", secondary="gold")


@pytest.mark.slow
@pytest.mark.usefixtures("tips_seen")
def test_every_shop_offer_and_upgrade_is_whole(tmp_path: Path) -> None:
    """Every player upgrade, coach upgrade, play, defense call, and bonus card, on its
    shop card and selected (raised), at the longest team name."""
    from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG, PLAYER_UPGRADE_CATALOG
    from src.engine.football_shop_models import FootballShopSection as S
    from test_football_shop_screens import PLAYS, _cards, _draw, _key, _set_slots, _slot

    desktop = _long_shop(tmp_path)
    groups = []
    players = list(PLAYER_UPGRADE_CATALOG)
    for start in range(0, len(players), 4):
        groups.append(([_slot(S.PLAYER_UPGRADES, i + 1, card, can=True)
                        for i, card in enumerate(players[start:start + 4])], [], []))
    coaches = list(COACH_UPGRADE_CATALOG)
    for start in range(0, len(coaches), 2):
        groups.append(([], [_slot(S.COACH_UPGRADES, i + 1, card, can=True)
                            for i, card in enumerate(coaches[start:start + 2])], []))
    plays = list(PLAYS)
    for start in range(0, len(plays), 6):
        groups.append(([], [], [_slot(S.PLAYS_SCHEMES, i + 1, card, can=True)
                                for i, card in enumerate(plays[start:start + 6])]))
    from src.ui.football_display import _POSITION_LABELS

    positions = {label.upper() for label in _POSITION_LABELS.values()}
    position_heights = set()
    for players_, coaches_, plays_ in groups:
        _set_slots(desktop, players_, coaches_, plays_)
        for selected in range(len(players_ + coaches_ + plays_) + 1):
            with text_audit() as records:
                _draw(desktop)
            texts = _assert_records_whole(records, selected)
            cards = [card.card_rect for card in _cards(desktop) if card.section is S.PLAYER_UPGRADES]
            position_heights |= {drawn.height for text, drawn, _c in records
                                 if text in positions and any(card.contains(drawn) for card in cards)}
            joined = _whole("".join(texts))
            for slot in coaches_ + plays_:
                assert _whole(slot.card.name.upper()) in joined.upper(), (slot.card.name, texts)
            _key(desktop, pygame.K_TAB)
        assert len(_cards(desktop)) == len(players_ + coaches_ + plays_)
    # Every position name on an upgrade card is one size (SAFETIES as CORNERBACKS).
    assert len(position_heights) == 1, position_heights


@pytest.mark.usefixtures("tips_seen")
@pytest.mark.parametrize("week", (7, 9, 10))
def test_bye_week_shop_box_hint_and_finish_are_whole(tmp_path: Path, week: int) -> None:
    """With Bye Week pending: the gray box, the hint, and the main button's
    "FINISH SHOP / SKIP TO ..." whole in the pixel font inside the bottom bar."""
    from src.ui.football_shop_view import FINISH_RECT, bye_finish_label, bye_rival_lines, saving_hint
    from src.ui.football_ui_kit import plain_font
    from src.ui.style import TEXT_16, TEXT_18
    from test_football_shop_screens import _draw

    desktop = _long_shop(tmp_path)
    screen = desktop.run_screen
    screen.state = replace(screen.state, game_number=week, bye_week_pending=True,
                           shop=replace(screen.state.shop, game_number=week))
    with text_audit() as records:
        _draw(desktop)
    texts = _assert_records_whole(records, week)
    finish = bye_finish_label(week)
    top, bottom = bye_rival_lines(week)
    hint = saving_hint(screen.state.shop)
    assert {top, bottom, hint, finish} <= set(texts)
    assert finish.endswith("PLAYOFFS" if week == 10 else f"WEEK {week + 1}")
    assert bottom == ("NEXT: PLAYOFFS" if week == 10 else f"NEXT SHOP: WEEK {week + 1:02d}")
    heights = {text: drawn.height for text, drawn, _c in records}
    assert heights[finish] == plain_font(TEXT_18).get_height()
    for text in (top, bottom, hint):
        assert heights[text] == plain_font(TEXT_16).get_height(), text
    drawn = next(rect for text, rect, _c in records if text == finish)
    assert FINISH_RECT.contains(drawn)


@pytest.mark.slow
@pytest.mark.usefixtures("tips_seen")
def test_every_transfer_card_and_its_confirm_popup_are_whole(tmp_path: Path) -> None:
    from src.engine.football_shop_catalog import TRANSFER_CATALOG
    from src.ui.football_transfer_view import draw_transfer_confirm
    from test_football_shop_screens import _draw
    from test_transfers import PLAYERS, TRANSFER_BASE_STATS, _shop_with_transfer

    desktop = _long_shop(tmp_path)
    for card in TRANSFER_CATALOG:
        _shop_with_transfer(desktop, card.transfer.tier, card.transfer.position)
        shop = desktop.football_controller._shop
        shop._offers[PLAYERS][0] = card
        shop._transfer_offer_stats = {card.card_id: TRANSFER_BASE_STATS[card.transfer.position][card.transfer.tier]}
        desktop.run_screen.state = desktop.football_controller.state
        with text_audit() as records:
            _draw(desktop)
            surface = pygame.Surface((1280, 720))
            draw_transfer_confirm(surface, desktop.run_screen.state.shop, card, lambda: None, lambda: None)
        texts = _assert_records_whole(records, card.card_id)
        assert any(text.startswith("Are you sure") for text in texts), texts


@pytest.mark.slow
@pytest.mark.usefixtures("tips_seen")
def test_every_depth_chart_card_is_whole_front_and_modified(tmp_path: Path) -> None:
    """Every real player type on its Depth Chart card, with the longest team name, in
    STARTING STATS and MODIFIED STATS; eight cards share one name size."""
    from src.engine.football_player_catalog import player_from_type
    from test_football_desktop import _activate
    from test_football_shop_screens import _draw

    desktop = _long_shop(tmp_path)
    _activate(desktop, "DEPTH CHART")
    screen = desktop.run_screen
    by_position = {}
    for player_type in PLAYER_TYPES:
        by_position.setdefault(player_type.position, []).append(player_type)
    for index in range(max(len(types) for types in by_position.values())):
        chosen = {position: types[index % len(types)] for position, types in by_position.items()}
        state = screen.state
        roster = replace(state.shop.roster, players={
            position: player_from_type(player_type) for position, player_type in chosen.items()})
        screen.state = replace(state, shop=replace(state.shop, roster=roster))
        for modified in (False, True):
            screen.shop_review.modified_stats = modified
            with text_audit() as records:
                _draw(desktop)
            texts = _assert_records_whole(records, (index, modified))
            for player_type in chosen.values():
                assert player_type.name.upper() in texts or player_type.name in texts, (player_type.name, texts)


@pytest.mark.slow
@pytest.mark.usefixtures("tips_seen")
def test_unlock_and_player_popups_are_whole(tmp_path: Path) -> None:
    from src.engine.football_enums import FootballPosition
    from src.engine.football_shop_models import FootballShopRarity
    from src.ui.football_player_popup import PlayerPopup, draw_player_popup
    from src.ui.football_shop_unlock import draw_unlock_popup, unlock_title

    desktop = _long_shop(tmp_path)
    state = desktop.run_screen.state
    surface = pygame.Surface((1280, 720))
    for rarity in FootballShopRarity:
        with text_audit() as records:
            draw_unlock_popup(surface, rarity, lambda: None)
        texts = _assert_records_whole(records, rarity)
        assert unlock_title(rarity) in texts
    popup = PlayerPopup()
    for position in FootballPosition:
        popup.open(position)
        with text_audit() as records:
            draw_player_popup(surface, state, popup, pygame.Color("navy"), lambda _d: None, lambda: None)
        _assert_records_whole(records, position)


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


MINI_SIZES = ((79, 108), (108, 160), (112, 166))  # a pile top; Read Keys cards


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


@pytest.mark.parametrize("size", MINI_SIZES)
def test_a_special_cards_tag_is_whole_under_its_name_on_small_faces(size) -> None:
    """The tag is all that tells a special card from its plain card (plan step 22H)."""
    rect = pygame.Rect((10, 10), size)
    surface = pygame.Surface((200, 220))
    both = tuple(FootballCardUpgrade)
    for card_id, offensive in _mini_cards():
        card = FootballCardCopy("copy", card_id, both if card_id not in BONUS_CARD_CATALOG else ())
        tag = card_tag(card, offensive)
        with text_audit() as records:
            draw_mini_face(surface, rect, card_identity(card_id, offensive), upgrades=card.upgrades, tag=tag)
        texts = " ".join(text for text, _drawn, _container in records)
        assert "..." not in texts, (card_id, size, texts)
        assert tag is None or tag.text in texts, (card_id, size, texts)
        boxes = [drawn for _text, drawn, _container in records]
        assert all(rect.contains(box) for box in boxes), (card_id, size, records)
        # Wrapped lines share the font's empty leading, so compare the letters.
        letters = [box.inflate(0, -6) for box in boxes]
        assert not any(box.colliderect(other) for i, box in enumerate(letters) for other in letters[i + 1:]), \
            (card_id, size, records)
        if card.upgrades:  # and the letters stay below the marks' row
            marks = rect.top + 4 + 18 + 1 + UPGRADE_ROW_HEIGHT
            names = [box for text, box, container in records if container == rect]
            assert all(box.top + 4 >= marks - 1 for box in names), (card_id, size, marks, records)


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


def _source_strings(path: Path) -> list[tuple[int, str]]:
    import ast
    import tokenize

    strings = []
    with tokenize.open(path) as source:
        for token in tokenize.generate_tokens(source.readline):
            if token.type == tokenize.STRING:
                try:
                    value = ast.literal_eval(token.string)
                except (ValueError, SyntaxError):  # an f-string piece: keep its raw text
                    value = token.string
                if isinstance(value, str):
                    strings.append((token.start[0], value))
    return strings


def test_no_text_says_partner_or_partnership() -> None:
    """Partners are gone (plan step 22B): no string in the game's code, and so no
    label, tooltip, callout, Play Log line, tip, or How to Play paragraph, says
    "partner" or "partnership"."""
    root = Path(__file__).resolve().parents[1] / "src"
    found = [
        (str(path.relative_to(root)), line, text)
        for path in sorted(root.rglob("*.py"))
        for line, text in _source_strings(path)
        if "partner" in text.lower()
    ]
    assert found == []


def test_no_drawn_player_text_says_partner(tmp_path: Path) -> None:
    """Every player's draft card and tracker row, as drawn: no partner word, no "WITH X" tag."""
    from src.engine.football_player_catalog import player_from_type

    desktop = _draft_desktop(tmp_path)
    state = desktop.football_controller.state
    builder = state.team_builder
    view = desktop.run_screen._player_draft_view()
    surface = pygame.Surface((1280, 720))
    others = {}
    for player_type in PLAYER_TYPES:
        others.setdefault(player_type.position, player_from_type(player_type))
    for player_type in PLAYER_TYPES:
        player = player_from_type(player_type)
        candidate = replace(builder.current_offer[0], player=player)
        drafted = dict(others)
        drafted[player_type.position] = player
        changed = replace(state, team_builder=replace(
            builder, selected_players=drafted, current_offer=(candidate,) * 3))
        with text_audit() as records:
            view.draw(surface, pygame.Rect(0, 0, 1280, 720), changed)
        for text, _drawn, _container in records:
            assert "partner" not in text.lower() and not text.startswith("WITH "), text


# -- coach pick and player draft (plan step 19) ----------------------------------------

def _coach_records(view, state, pair, active: int):
    from src.ui import football_coach_view as coach_view

    view.inspection.keyboard = True
    view.focus_index = active
    offer = replace(state, team_builder=replace(state.team_builder, coach_offer=(pair,) * 3))
    surface = pygame.Surface((1280, 720))
    with text_audit() as records:
        view.draw(surface, pygame.Rect(0, 0, 1280, 720), offer)
    cards = [coach_view.raised(card, index == active)
             for index, card in enumerate(coach_view.pair_card_rects(3))]
    return list(records), cards


@pytest.mark.slow
def test_every_coach_pair_is_whole_with_names_in_one_size(tmp_path: Path) -> None:
    from src.engine.football_coaches import COACH_PAIR_OFFERS
    from src.ui import football_coach_view as coach_view
    from src.ui.football_coach_perks import coach_perk_short
    from test_football_desktop import _new_desktop, _start_run

    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    state = desktop.football_controller.state
    view = desktop.run_screen._coach_view()
    name_heights = set()
    for pair in COACH_PAIR_OFFERS:
        records, cards = _coach_records(view, state, pair, active=1)
        for text, drawn, container in records:
            assert "..." not in text and "…" not in text, (pair, text)
            assert container.contains(drawn), (text, drawn, container)
        for card in cards:
            inside = [(text, drawn) for text, drawn, _container in records if card.contains(drawn)]
            for column, coach in zip(coach_view._column_rects(card), (pair.offense, pair.defense)):
                # The name: in the column, under the OFFENSE/DEFENSE label, whole.
                lines = [(text, drawn) for text, drawn in inside if column.contains(drawn)
                         and card.top + coach_view._NAME_TOP <= drawn.top < card.top + coach_view._MODS_TOP]
                assert " ".join(text for text, _drawn in lines) == coach.name, (coach.name, lines)
                assert 1 <= len(lines) <= 2
                name_heights |= {drawn.height for _text, drawn in lines}
            perks = " ".join(text for text, drawn in inside if drawn.top >= card.top + coach_view._PERK_TOP)
            for coach in (pair.offense, pair.defense):
                assert coach_perk_short(coach) in perks, (coach.name, perks)
    # Every coach name uses the big pixel font, never the narrow fallback.
    assert name_heights == {18}


@pytest.mark.slow
def test_every_player_is_whole_on_cards_and_roster_rows(tmp_path: Path) -> None:
    """Every real player name, drafted and on a card, whole."""
    from src.engine.football_player_catalog import player_from_type

    desktop = _draft_desktop(tmp_path)
    state = desktop.football_controller.state
    builder = state.team_builder
    view = desktop.run_screen._player_draft_view()
    surface = pygame.Surface((1280, 720))
    rows = draft_view.tracker_row_rects()
    others = {}
    for player_type in PLAYER_TYPES:
        others.setdefault(player_type.position, player_from_type(player_type))
    for player_type in PLAYER_TYPES:
        player = player_from_type(player_type)
        candidate = replace(builder.current_offer[0], player=player)
        # The position before this player's in draft order stays open, so a
        # pick is still to come (none when this player is the first pick).
        order = draft_view.PLAYER_DRAFT_ORDER
        open_pick = order[order.index(player_type.position) - 1] if player_type.position is not order[0] else None
        drafted = {position: other for position, other in others.items() if position is not open_pick}
        drafted[player_type.position] = player
        current = next((p for p in draft_view.PLAYER_DRAFT_ORDER if p not in drafted),
                       builder.required_position)
        changed = replace(state, team_builder=replace(
            builder, selected_players=drafted, required_position=current,
            current_offer=(candidate,) * 3))
        view.player_inspection.hover_index = 1  # the middle card selected
        with text_audit() as records:
            view.draw(surface, pygame.Rect(0, 0, 1280, 720), changed)
        for text, drawn, container in records:
            assert "..." not in text and "…" not in text, (player_type.name, text)
            assert container.inflate(2, 2).contains(drawn), (text, drawn, container)
        # The drafted row: the whole name and its coached power.
        row = draft_view.tracker_row(changed.team_builder, player_type.position)
        row_texts = [text for text, drawn, _c in records if rows[player_type.position].contains(drawn)]
        assert player_type.name in row_texts and f"PWR {row.power}" in row_texts, row_texts
        # Each candidate card: the whole name in its title strip.
        for index, card in enumerate(draft_view.pair_card_rects(3)):
            drawn_card = draft_view.raised(card, index == 1)
            strip = pygame.Rect(drawn_card.left, drawn_card.top, drawn_card.width, 40)
            assert player_type.name in [text for text, drawn, _c in records if strip.contains(drawn)]


def test_stat_box_rows_are_even_and_nothing_touches_for_every_player() -> None:
    """POWER, VOLATILITY, and STAMINA sit evenly; labels, the coach tag, numbers, bars,
    and values never overlap or touch, for every real player at its roll extremes."""
    from src.engine.football_coaches import OFFENSIVE_COACHES as OFFENSE, DEFENSIVE_COACHES as DEFENSE
    from src.engine.football_player_catalog import player_from_type

    pygame.font.init()
    card = draft_view.pair_card_rects(3)[0]
    inner = card.inflate(-2 * draft_view._INSET, 0)
    box = pygame.Rect(inner.left, card.top + draft_view._STATS_TOP, inner.width, draft_view._STATS_HEIGHT)
    for player_type in PLAYER_TYPES:
        base = player_from_type(player_type)
        # Decimal base powers (a rolled 51.25 shows "51.3") are the widest numbers.
        for power, volatility, stamina in ((base.power - 2, base.volatility - 0.01, base.stamina - 0.03),
                                           (base.power + 2, base.volatility + 0.01, base.stamina + 0.03),
                                           (base.power + 2.25, base.volatility, base.stamina)):
            player = replace(base, power=power, volatility=round(volatility, 2), stamina=round(stamina, 2))
            for modifier in (-0.1, 0.0, 0.05, 0.1, 0.2):
                # Only the modifiers matter here (a stand-in pair, not a valid staff).
                pair = SimpleNamespace(
                    offense=SimpleNamespace(position_modifiers={p: modifier for p in OFFENSE[0].position_modifiers}),
                    defense=SimpleNamespace(position_modifiers={p: modifier for p in DEFENSE[0].position_modifiers}))
                layout = draft_view.stat_box_layout(box, player, SimpleNamespace(selected_coach_pair=pair))
                rows = layout.rows
                assert rows[1] - rows[0] == rows[2] - rows[1] >= 22, rows
                assert rows[0] - box.top == box.bottom - (rows[2] + 18), rows  # even margins
                parts = [*layout.icon_rects, *layout.label_rects, layout.tag,
                         *(rect for _t, _c, rect in layout.numbers), *layout.bars,
                         *(rect for _t, rect in layout.values)]
                if layout.arrow is not None:
                    parts.append(layout.arrow)
                for index, part in enumerate(parts):
                    assert box.inflate(-8, -4).contains(part), (player_type.name, part)
                    for other in parts[index + 1:]:
                        # At least 4 pixels apart side by side.
                        assert not part.inflate(8, 0).colliderect(other), (player_type.name, modifier, part, other)
                # Labels keep a clear gap before their bars; the bars use the room left.
                for label, bar in zip(layout.label_rects[1:], layout.bars):
                    assert bar.left - label.right >= draft_view.STAT_LABEL_GAP
                    assert bar.width >= 120, bar
                assert layout.tag_text == f"{draft_view.modifier_text(modifier)} COACH"



def _star_check(canvas, records, avoid=()):
    """No drawn star comes within the clearance of any text; returns the stars drawn."""
    from src.ui import pixel
    from src.ui.style import MUTED, STAR_CLEARANCE

    drawn = [star for star in pixel.star_rects(canvas.get_size()) if canvas.get_at(star.center) == MUTED
             and canvas.get_at((star.left, star.centery))[:3] == pixel.DIM[:3]]
    for star in drawn:
        room = star.inflate(2 * STAR_CLEARANCE, 2 * STAR_CLEARANCE)
        for text, rect, _ in records:
            assert not room.colliderect(rect), (text, rect, star)
        assert room.collidelist(list(avoid)) == -1, star
    return drawn


@pytest.mark.slow
@pytest.mark.parametrize("team_name", ["Owls", "The Extraordinarily Long Named Northern State University Fighting Owls"])
def test_no_star_touches_the_title_subtitle_or_tracker(tmp_path: Path, team_name: str) -> None:
    """The coach pick, draft, and shop headers, at short and long names: every drawn
    star keeps clear of every text (titles, subtitles, the tracker's label)."""
    from tests.test_football_desktop import _activate, _new_desktop, _start_run
    from src.ui.football_run_screen import TRACKER_POS, TRACKER_SIZE

    desktop = _new_desktop(tmp_path)
    desktop.run_screen.team_name = team_name
    _start_run(desktop)
    seen = 0
    for step in ("coach", "draft"):
        canvas = pygame.Surface((1280, 720))
        with text_audit() as records:
            desktop.router.draw(canvas)
        tracker = pygame.Rect(TRACKER_POS, TRACKER_SIZE)
        seen += len(_star_check(canvas, records, avoid=(tracker,)))
        if step == "coach":
            _activate(desktop, "CHOOSE STAFF 01")
    assert seen >= 6  # most stars still shine


def test_stars_skip_anything_drawn_near_them() -> None:
    from src.ui import pixel
    from src.ui.style import STAR_CLEARANCE

    size = (1280, 720)
    canvas = pygame.Surface(size)
    canvas.blit(pixel.night_field(size), (0, 0))
    stars = pixel.star_rects(size)
    assert len(pixel.draw_stars(canvas.copy())) == len(stars)
    # Text one pixel inside the clearance, beside the first star: that star is skipped.
    near = pygame.Rect(stars[0].right + STAR_CLEARANCE - 1, stars[0].top, 40, 10)
    canvas.fill((255, 255, 0), near)
    drawn = pixel.draw_stars(canvas.copy())
    assert stars[0] not in drawn and len(drawn) == len(stars) - 1
    # Just outside it, the star shines; an avoid rect skips it too.
    canvas = pygame.Surface(size)
    canvas.blit(pixel.night_field(size), (0, 0))
    canvas.fill((255, 255, 0), near.move(1, 0))
    assert stars[0] in pixel.draw_stars(canvas.copy())
    assert stars[0] not in pixel.draw_stars(canvas.copy(), avoid=(stars[0].move(0, 12),))


# -- menu, settings, How to Play, result, bracket, champion (plan step 22) ------------

LONGEST_TEAM = "The Extraordinarily Long Named Northern State University Fighting Owls"


def _widest_rivals(count: int) -> list[str]:
    """The catalog rival names that draw widest in the narrow font, widest first."""
    from src.engine.football_ai_teams import AI_TEAM_CATALOG
    from src.ui.pixel_font import kit_font
    from src.ui.style import TEXT_15

    font = kit_font(TEXT_15)
    return sorted((team.name for team in AI_TEAM_CATALOG),
                  key=lambda name: -font.size(name.upper())[0])[:count]


def _with_rivals(bracket):
    """A bracket whose AI teams carry the widest rival names."""
    names = iter(_widest_rivals(len(bracket.teams)))
    return replace(bracket, teams=tuple(team if team.is_human else replace(team, name=next(names))
                                        for team in bracket.teams))


def _screen_records(desktop):
    surface = pygame.Surface((1280, 720))
    for _ in range(2):  # the first draw may settle focus
        with text_audit() as records:
            desktop.router.draw(surface)
    return list(records)


@pytest.mark.parametrize("notice", ["none", "restored", "damaged", "newer", "unsupported"])
def test_main_menu_is_whole_at_the_longest_name(tmp_path: Path, notice: str) -> None:
    from src.ui import application, main_menu
    from test_football_desktop import _new_desktop

    desktop = _new_desktop(tmp_path, team_name=LONGEST_TEAM, primary="navy", secondary="gold")
    menu = desktop.menu_screen
    notices = {
        "none": None, "restored": application.RESTORED_NOTICE,
        "damaged": application.DAMAGED_NOTICE, "newer": application.NEWER_VERSION_NOTICE,
        "unsupported": main_menu.MenuSaveNotice(
            "SAVED RUN CAN'T BE LOADED",
            "This version can't continue it (unknown card id 'zone-blitz-99'). "
            "Abandon it to start over.", abandonable=True),
    }
    menu.save_notice = lambda: notices[notice]
    if notice == "none":
        menu.run_summary = lambda: ("WEEK 07 · 5-1 · STANDARD", "Week 7, 5-1")
    texts = _assert_records_whole(_screen_records(desktop), notice)
    assert " ".join(texts).count(LONGEST_TEAM.upper().split()[-1]) >= 1
    if notices[notice] is not None:
        assert notices[notice].title in texts
        body = " ".join(texts)
        assert _whole(notices[notice].message) in _whole(body), texts


def test_settings_and_how_to_play_are_whole_at_the_longest_name(tmp_path: Path) -> None:
    from src.ui.how_to_play import SECTIONS
    from test_football_desktop import _new_desktop

    desktop = _new_desktop(tmp_path, team_name=LONGEST_TEAM, primary="yellow", secondary="navy")
    desktop.navigate("settings")
    _assert_records_whole(_screen_records(desktop), "settings")
    desktop.navigate("how_to_play")
    texts = _assert_records_whole(_screen_records(desktop), "how to play")
    joined = _whole(" ".join(texts))
    for heading, paragraphs in SECTIONS:
        assert _whole(heading.upper()) in joined.upper(), heading
        for paragraph in paragraphs:
            assert _whole(paragraph) in joined, paragraph


@pytest.mark.parametrize("team", [None, "Northwestern Mountain Ridgeback Thunder", LONGEST_TEAM])
def test_result_bracket_and_champion_are_whole_with_long_names(finished, team) -> None:
    from src.ui.football_champion import FootballChampionView
    from src.ui.football_playoff_bracket import FootballPlayoffBracketView
    from src.ui.football_result import ResultVariant
    from src.ui.theme import Theme
    from src.profile import new_team_profile
    from test_football_result_screen import _draw as draw_result, _variants

    rival = _widest_rivals(1)[0]
    theme = Theme.from_profile(new_team_profile(team or "Test Owls", "navy", "gold"))
    surface = pygame.Surface((1280, 720))
    for variant, state in _variants(finished).items():
        match = replace(state.match, team_b=replace(state.match.team_b, team_name=rival))
        if team is not None:
            match = replace(match, team_a=replace(match.team_a, team_name=team))
        state = replace(state, match=match)
        if state.playoffs is not None:
            state = replace(state, playoffs=_with_rivals(state.playoffs))
        _buttons, _texts, records, _calls, _view = draw_result(state)
        texts = _assert_records_whole(records, variant)
        if variant not in (ResultVariant.BYE_WEEK, ResultVariant.REGULAR_BYE):  # no match drawn
            assert rival.upper() in " ".join(texts), (variant, texts)
        if state.playoffs is not None:
            with text_audit() as records:
                FootballPlayoffBracketView().draw(surface, state.playoffs, theme, record="9-1",
                                                  primary=lambda: None, request_exit=None)
            _assert_records_whole(records, (variant, "bracket"))
        if variant is ResultVariant.CHAMPION:
            with text_audit() as records:
                FootballChampionView(lambda: None, lambda: None, clock=lambda: 2400).draw(
                    surface, state, theme)
            _assert_records_whole(records, "champion")
