"""Player draft redesign: coached power, tracker rows, partner links, names, and text fit."""

from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football_enums import FootballPosition
from src.engine.football_coaches import OFFENSIVE_POSITIONS
from src.engine.football_run_state import FootballRunPhase
from src.engine.football_player_catalog import (
    BASIC_PLAYER_TYPES, player_contribution_modifier,
)
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui import football_player_draft_view as draft_view
from src.ui.football_coach_perks import modifier_text
from src.ui.stat_text import format_power, format_power_change
from src.ui.football_depth_chart import _comparison, modified_player_stats
from src.ui.football_ui_kit import text_audit
from src.ui.style import CYAN
from src.ui.football_run_screen import COACH_ERROR_RECT
from test_football_desktop import _activate, _new_desktop, _start_run, _surface


def _to_draft(tmp_path: Path, **kwargs):
    desktop = _new_desktop(tmp_path, **kwargs)
    _start_run(desktop)
    _activate(desktop, "CHOOSE STAFF 01")
    return desktop


def _state(desktop):
    return desktop.football_controller.state


def _pick(desktop, index: int) -> None:
    position = _state(desktop).team_builder.required_position
    _activate(desktop, f"DRAFT {position.value}", index=index)


def _draw(desktop):
    with text_audit() as records:
        desktop.router.draw(_surface())
    return list(records)


def _hover_card(desktop, index: int) -> None:
    desktop.router.draw(_surface())
    card = desktop.run_screen.player_inspection.card_rects[index]
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, {"pos": (card.centerx, card.top + 120)}))


def _engine_power(player, modifier: float) -> float:
    return player.power * player_contribution_modifier(modifier)


def _with_modifier(builder, position: FootballPosition, value: float):
    pair = builder.selected_coach_pair
    side = "offense" if position in OFFENSIVE_POSITIONS else "defense"
    coach = getattr(pair, side)
    modifiers = dict(coach.position_modifiers)
    # Swap values so the coach keeps its valid +10/+10/0/0 spread.
    other = next(p for p, v in modifiers.items() if v == value)
    modifiers[other], modifiers[position] = modifiers[position], value
    coach = replace(coach, position_modifiers=modifiers)
    return replace(builder, selected_coach_pair=replace(pair, **{side: coach}))


@pytest.mark.parametrize("value", [0.1, 0.0])
def test_coached_power_on_cards_and_tracker_matches_engine_math(tmp_path: Path, value: float) -> None:
    desktop = _to_draft(tmp_path)
    screen = desktop.run_screen
    state = _state(desktop)
    builder = _with_modifier(state.team_builder, FootballPosition.QB, value)
    offer = builder.current_offer[0]
    expected = _engine_power(offer.player, value)
    assert draft_view.draft_coached_power(builder, offer.player) == expected
    screen.state = replace(state, team_builder=builder)
    records = _draw(desktop)
    card = screen.player_inspection.card_rects[0]
    texts = [text for text, rect, _ in records if card.contains(rect)]
    assert f"{modifier_text(value)} COACH" in texts
    base = format_power(offer.player.power)
    coached = format_power(expected)
    assert base in texts
    if value == 0:
        assert coached == base and texts.count(base) == 1
    else:
        assert coached in texts and coached != base
    # The drafted tracker row uses the same math.
    drafted = replace(builder, selected_players={FootballPosition.QB: offer.player},
                      required_position=FootballPosition.RB)
    row = draft_view.tracker_row(drafted, FootballPosition.QB)
    assert row.power == coached
    assert row.chip == modifier_text(value)


def test_coached_power_matches_depth_chart_modified_stats_after_draft(tmp_path: Path) -> None:
    desktop = _to_draft(tmp_path)
    shown: dict[FootballPosition, str] = {}
    for position in PLAYER_DRAFT_ORDER:
        builder = _state(desktop).team_builder
        offer = builder.current_offer[0]
        records = _draw(desktop)
        card = desktop.run_screen.player_inspection.card_rects[0]
        texts = [text for text, rect, _ in records if card.contains(rect)]
        shown[position] = format_power(draft_view.draft_coached_power(builder, offer.player))
        assert shown[position] in texts
        _pick(desktop, 0)
    state = _state(desktop)
    assert state.phase is FootballRunPhase.PRE_MATCH_SHOP
    for position in PLAYER_DRAFT_ORDER:
        power = modified_player_stats(state, position)[0]
        displayed, _color = _comparison(power, state.drafted_players[position].power,
                                        lower_is_better=False, percentage=False)
        assert displayed == shown[position]
        assert draft_view.tracker_row(state.team_builder, position).power == shown[position]


def test_every_tracker_row_shows_its_side_coach_chip(tmp_path: Path) -> None:
    desktop = _to_draft(tmp_path)
    builder = _state(desktop).team_builder
    pair = builder.selected_coach_pair
    records = _draw(desktop)
    rows = draft_view.tracker_row_rects()
    for position in PLAYER_DRAFT_ORDER:
        coach = pair.offense if position in OFFENSIVE_POSITIONS else pair.defense
        expected = modifier_text(coach.position_modifiers[position])
        assert draft_view.tracker_row(builder, position).chip == expected
        texts = [text for text, rect, _ in records if rows[position].contains(rect)]
        assert expected in texts
    # Both sides include a non-zero chip, so the side mapping is actually exercised.
    assert {draft_view.tracker_row(builder, p).modifier for p in OFFENSIVE_POSITIONS} != {0.0}


def test_drafted_rows_show_name_and_power_with_no_partner_text(tmp_path: Path) -> None:
    desktop = _to_draft(tmp_path)
    for _ in PLAYER_DRAFT_ORDER[:-1]:
        _pick(desktop, 0)
        builder = _state(desktop).team_builder
        records = _draw(desktop)
        rows = draft_view.tracker_row_rects()
        assert not any("partner" in text.lower() for text, _rect, _ in records)
        for position, player in builder.selected_players.items():
            row = draft_view.tracker_row(builder, position)
            assert row.status == "drafted" and row.name == player.name
            assert row.power == format_power(draft_view.draft_coached_power(builder, player))
            texts = [text for text, rect, _ in records if rows[position].contains(rect)]
            assert f"PWR {row.power}" in texts
            # The name is whole: never shortened.
            assert player.name in texts and not any("..." in text for text in texts)


def test_draft_perk_box_takes_the_old_partner_block() -> None:
    """The perk box starts right under the stat box, and every perk's card line and
    full rules fit at the largest size without squeezing the lines."""
    from src.engine.football_player_catalog import PLAYER_TYPES
    from src.ui.football_ui_kit import plain_font

    assert draft_view._PERK_TOP == draft_view._STATS_TOP + draft_view._STATS_HEIGHT + 8
    assert not hasattr(draft_view, "partner_box")
    card = draft_view.pair_card_rects(3)[0]
    largest = draft_view._PERK_SIZES[0]
    for player_type in PLAYER_TYPES:
        rect = draft_view._perk_text_rect(card, player_type.perk)
        assert draft_view._perk_size(player_type, rect) == largest, player_type.type_id
        assert draft_view._perk_line_height(player_type, rect, largest) == plain_font(largest).get_height()


def test_hovering_a_card_lights_no_tracker_row(tmp_path: Path) -> None:
    desktop = _to_draft(tmp_path)
    offers = _state(desktop).team_builder.current_offer
    rows = draft_view.tracker_row_rects()
    for index in range(len(offers)):
        _hover_card(desktop, index)
        canvas = _surface()
        desktop.router.draw(canvas)
        for position, row in rows.items():
            assert canvas.get_at((row.left + 4, row.centery)) != CYAN


def test_basic_player_display_names() -> None:
    assert {t.type_id: t.name for t in BASIC_PLAYER_TYPES} == {
        "basic_qb": "Basic QB", "basic_rb": "Basic RB", "basic_wr": "Basic WR",
        "basic_o_line": "Basic O-Line", "basic_d_line": "Basic D-Line",
        "basic_linebackers": "Basic Linebackers", "basic_cornerbacks": "Basic Cornerbacks",
        "basic_safeties": "Basic Safeties",
    }


LONG_TEAM = "The Extraordinarily Long Named Northern State University Fighting Owls"
LONG_PLAYER = "Maximilian Bartholomew-Fitzgerald III"


def _assert_fits(records) -> None:
    for text, rect, container in records:
        assert container.inflate(2, 2).contains(rect), (text, rect, container)


# Text fit is geometry; team colors only tint art. A dark and a light primary.
@pytest.mark.slow
@pytest.mark.parametrize("primary", ["navy", "yellow"])
def test_draft_text_fits_for_team_colors_and_long_names(tmp_path: Path, primary: str) -> None:
    desktop = _to_draft(tmp_path, team_name=LONG_TEAM, primary=primary, secondary="silver"
                        if primary != "silver" else "navy")
    screen = desktop.run_screen
    for pick in range(len(PLAYER_DRAFT_ORDER)):
        state = _state(desktop)
        if pick in (0, 4, 7):
            builder = state.team_builder
            long_offers = tuple(replace(c, player=replace(c.player, name=LONG_PLAYER)) for c in builder.current_offer)
            long_drafted = {p: replace(player, name=LONG_PLAYER) for p, player in builder.selected_players.items()}
            screen.state = replace(state, team_builder=replace(
                builder, current_offer=long_offers, selected_players=long_drafted))
            screen.last_error = "Draft rejected because this very long explanation should still wrap neatly."
            for hover in (None, 0, 1, 2):
                if hover is not None:
                    _hover_card(desktop, hover)
                _assert_fits(_draw(desktop))
            screen.last_error = None
            screen.state = state
        _pick(desktop, 0)


def test_error_banner_sits_in_the_header(tmp_path: Path) -> None:
    desktop = _to_draft(tmp_path)
    desktop.run_screen.last_error = "Draft rejected."
    records = _draw(desktop)
    banner = [rect for text, rect, container in records
              if text == "CHECK: Draft rejected." and container == COACH_ERROR_RECT]
    assert banner and banner[0].bottom < draft_view.BODY_TOP


@pytest.mark.parametrize("index", [0, 1, 2])
def test_each_card_button_drafts_its_player(tmp_path: Path, index: int) -> None:
    desktop = _to_draft(tmp_path)
    for position in PLAYER_DRAFT_ORDER[:3]:
        expected = _state(desktop).team_builder.current_offer[index].player
        _activate(desktop, f"DRAFT {position.value}", index=index)
        assert _state(desktop).team_builder.selected_players[position] is expected


def test_pause_button_moves_to_header(tmp_path: Path) -> None:
    desktop = _to_draft(tmp_path)
    desktop.router.draw(_surface())
    pause = next(b for b in desktop.run_screen.buttons if b.label == "PAUSE")
    assert pause.rect == pygame.Rect(1140, 20, 120, 36)
    assert pause.rect.bottom < draft_view.BODY_TOP


def _key(desktop, key, mod=0):
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=mod, unicode=""))
    desktop.router.draw(_surface())


def _shown(screen):
    return screen.player_inspection.active_index(screen.focus_index)


def test_draft_opens_and_reopens_with_card_1_selected(tmp_path: Path) -> None:
    desktop = _to_draft(tmp_path)
    screen = desktop.run_screen
    desktop.router.handle_event(pygame.event.Event(pygame.WINDOWLEAVE))
    for _pick_number in range(3):
        canvas = _surface()
        desktop.router.draw(canvas)
        offer = _state(desktop).team_builder.current_offer
        assert len(offer) == 3 and _shown(screen) == 0
        # The selected card is raised, with the main button.
        assert screen.buttons[0].rect == draft_view.draft_button_rect(
            draft_view.raised(draft_view.pair_card_rects(3)[0], True))
        _key(desktop, pygame.K_TAB)
        _key(desktop, pygame.K_RETURN)  # drafts card 2; the next pick starts on card 1 again


@pytest.mark.parametrize("key, mod, expected", [
    (pygame.K_RIGHT, 0, 1), (pygame.K_TAB, 0, 1), (pygame.K_LEFT, 0, 2), (pygame.K_TAB, pygame.KMOD_SHIFT, 2),
])
def test_draft_keys_move_from_the_shown_card(tmp_path: Path, key, mod, expected) -> None:
    desktop = _to_draft(tmp_path)
    screen = desktop.run_screen
    desktop.router.draw(_surface())
    assert _shown(screen) == 0
    _key(desktop, key, mod)
    assert _shown(screen) == expected


def test_draft_keys_start_from_the_hovered_card_and_enter_drafts_it(tmp_path: Path) -> None:
    desktop = _to_draft(tmp_path)
    screen = desktop.run_screen
    expected = _state(desktop).team_builder.current_offer[1].player
    _hover_card(desktop, 1)
    desktop.router.draw(_surface())
    assert _shown(screen) == 1
    _key(desktop, pygame.K_RETURN)
    assert _state(desktop).team_builder.selected_players[FootballPosition.QB] is expected
    _hover_card(desktop, 1)
    desktop.router.draw(_surface())
    _key(desktop, pygame.K_RIGHT)
    assert _shown(screen) == 2


def test_format_power_shows_at_most_one_decimal() -> None:
    assert format_power(66) == format_power(66.0) == "66"
    assert format_power(51 * 1.05) == "53.6"  # 53.55, halves round up
    assert format_power(53 * 1.05) == "55.7"  # 55.65
    assert format_power(66.99) == "67" and format_power(63.8) == "63.8"
    assert format_power(-0.0) == format_power(0.04) == "0"
    assert (format_power_change(2), format_power_change(0.5), format_power_change(-3)) == ("+2", "+0.5", "-3")


def test_a_five_percent_coach_shows_power_with_one_decimal_on_every_screen(tmp_path: Path) -> None:
    """A +5% (balanced) staff makes coached power like 53.55: the draft card, draft
    roster list, shop strip, Depth Chart, and player popup all show "53.6"."""
    import re

    from src.engine.football_coaches import COACH_PAIR_OFFERS

    two_decimals = re.compile(r"\d\.\d\d")
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    builder = desktop.football_controller._builder
    balanced = next(pair for pair in COACH_PAIR_OFFERS if pair.offense.coach_id == "balanced_offense"
                    and pair.defense.coach_id == "balanced_defense")
    builder._coach_offer = builder._current_offer = (balanced,) + builder._coach_offer[1:]
    _activate(desktop, "CHOOSE STAFF 01")
    texts: list[str] = []
    for index, position in enumerate(PLAYER_DRAFT_ORDER):
        power = 51.0 if index % 2 == 0 else 53.0
        builder._current_offer = tuple(replace(c, player=replace(c.player, power=power))
                                       for c in builder._current_offer)
        desktop.run_screen.state = desktop.football_controller.state
        shown = [text for text, _rect, _ in _draw(desktop)]
        if index == 0:
            assert "+5% COACH" in shown and "51" in shown and "53.6" in shown
        if index == 2:
            assert {"PWR 53.6", "PWR 55.7"} <= set(shown)  # the draft roster list
        texts += shown
        _pick(desktop, 0)
    assert _state(desktop).phase is FootballRunPhase.PRE_MATCH_SHOP
    shop_texts = [text for text, _rect, _ in _draw(desktop)]
    assert "53.6" in shop_texts and "55.7" in shop_texts  # the shop strip
    texts += shop_texts
    view = desktop.run_screen._shop_view()
    for position in (FootballPosition.QB, FootballPosition.RB):
        view.open_player_popup(position)
        texts += [text for text, _rect, _ in _draw(desktop)]
        view.close_player_popup()
    _activate(desktop, "DEPTH CHART")
    depth = [text for text, _rect, _ in _draw(desktop)]
    assert "53.6" in depth and "55.7" in depth
    texts += depth
    assert not [text for text in texts if two_decimals.search(text)]
