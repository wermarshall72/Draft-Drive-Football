"""Project plan step 9: energy from bonus cards, and three energy cards.

Every bonus card played gives every player on both teams a bar (1 stamina) back,
capped at four; Breather, Water Break, and Second Wind give all eight players of
the team that played it 1 / 2 / 3 more. Energy stays rebuilt from match events
(no save change). The human sees "+N STA" on their own strip and Play Log lines
and their refilled bars flash green (after either team's bonus card); a rival's
lines never mention stamina.
"""

from __future__ import annotations

import random
from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football_enums import FootballBonusCardAction, FootballPosition
from src.engine.football_match_save import match_state_from_save_data, match_state_to_save_data
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import (
    AI_BONUS_HOLD_UNTIL_SECONDS,
    energy_card_restores,
    FootballAIDifficulty,
)
from src.engine.football_ai_shop import _TeamValues
from src.engine.football_ai_teams import AI_TEAM_CATALOG
from src.engine.football_coaches import OFFENSIVE_POSITIONS
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    ENERGY_BONUS_ACTIONS,
    bonus_offense_bars,
)
from src.engine.football_fatigue import FULL_BARS, match_energy, restored_drive_power, team_energy
from src.engine.football_shop import FootballShop
from src.engine.football_shop_models import FootballShopRarity, FootballShopSection
from src.engine.football_simulator import FootballMatchSimulator
from src.ui import football_card_faces as faces
from src.ui.football_card_faces import bonus_face, draw_card_face, draw_energy_bar, draw_play_card_face
from src.ui.style import REFILL_GREEN
from src.ui.football_match_events import outcome
from src.ui.football_match_hand import REFILL_FLASH_MS, HandView, layout_groups
from src.ui.football_match_layout import HAND_RECT
from tests.rival_cache import shares_week13_rivals, week13_rival

from perk_helpers import A, B, simulator, snap, with_hand

D = FootballAIDifficulty
BA = FootballBonusCardAction
QB, RB, WR, OL = (FootballPosition.QB, FootballPosition.RB, FootballPosition.WR,
                  FootballPosition.O_LINE)
ENERGY = (BA.BREATHER, BA.WATER_BREAK, BA.SECOND_WIND)
OWN_BARS = {BA.BREATHER: 1, BA.WATER_BREAK: 2, BA.SECOND_WIND: 3}
NON_CHALLENGE = tuple(action for action in BA if action is not BA.CHALLENGE)


@pytest.fixture(autouse=True)
def _fonts() -> None:
    pygame.font.init()


def _tired(offense=A, hand=("breather", "rb_run", "pa_pass"), snaps=("rb_run", "rb_run")):
    """A drive two snaps in: the played pair is down two bars, the call's
    defenders a little; then ``hand`` replaces the offense's hand."""
    sim = simulator(offense=offense)
    for play in snaps:
        snap(sim, play, yards=4.0)  # three snaps make a first down
    with_hand(sim, offense, hand)
    return sim


def _copy(sim: FootballMatchSimulator, side, card_id: str) -> str:
    deck = sim.state.team_a_offense_deck if side is A else sim.state.team_b_offense_deck
    return next(card.copy_id for card in deck.hand if card.card_id == card_id)


def _gain(action: BA, side, owner) -> int:
    return 1 + (OWN_BARS.get(action, 0) if owner is side else 0)


# -- the energy rule -------------------------------------------------------------------


@pytest.mark.parametrize("action", NON_CHALLENGE)
@pytest.mark.parametrize("side", (A, B))
def test_every_bonus_card_gives_both_teams_a_bar_and_energy_cards_more_to_their_team(
        action, side) -> None:
    sim = _tired(offense=side, hand=(action.value, "rb_run", "pa_pass"))
    before = dict(match_energy(sim.state))
    assert before[(side, RB)] == before[(side, OL)] == 2.0  # two snaps in
    assert any(bars < FULL_BARS for (owner, _p), bars in before.items() if owner is not side)
    sim.resolve_bonus_card(_copy(sim, side, action.value))
    after = match_energy(sim.state)
    for (owner, position), bars in before.items():
        assert after[(owner, position)] == min(FULL_BARS, bars + _gain(action, side, owner))


def test_bars_stop_at_four() -> None:
    sim = _tired(hand=("second_wind", "offensive_draw", "rb_run"))
    sim.resolve_bonus_card(_copy(sim, A, "second_wind"))
    energy = team_energy(sim.state, A)
    assert all(energy[position] == FULL_BARS for position in OFFENSIVE_POSITIONS)
    assert max(energy.values()) == FULL_BARS


@pytest.mark.parametrize("action", ENERGY)
def test_each_energy_card_gives_its_team_its_bars_and_the_rival_one(action) -> None:
    # The human's played pair is down to 1 bar, the others rested at 4; the
    # rival's call defenders are a little down.
    sim = _tired(hand=(action.value, "rb_run", "pa_pass"), snaps=("rb_run",) * 3)
    before = team_energy(sim.state, A)
    rival_before = team_energy(sim.state, B)
    assert before[RB] == before[OL] == 1.0 and before[QB] == FULL_BARS
    sim.resolve_bonus_card(_copy(sim, A, action.value))
    after = team_energy(sim.state, A)
    rival_after = team_energy(sim.state, B)
    assert after[RB] == after[OL] == min(FULL_BARS, 1.0 + 1 + OWN_BARS[action])
    assert all(after[p] == min(FULL_BARS, before[p] + 1 + OWN_BARS[action]) for p in FootballPosition)
    assert all(rival_after[p] == min(FULL_BARS, rival_before[p] + 1) for p in FootballPosition)
    assert BONUS_CARD_CATALOG[action.value].offense_bars == OWN_BARS[action]
    assert bonus_offense_bars(action) == 1 + OWN_BARS[action]


@pytest.mark.parametrize("action", ENERGY)
def test_an_energy_card_costs_10_seconds_replaces_itself_and_is_once_per_half(action) -> None:
    second = f"extra:team_a_offense_deck:9:{action.value}"
    sim = _tired(hand=(action.value, "rb_run", "pa_pass"))
    from src.engine.football import FootballCardCopy, FootballDeckState

    deck = sim.state.team_a_offense_deck
    spare = FootballCardCopy(second, action.value)
    sim.state = replace(sim.state, team_a_offense_deck=FootballDeckState(
        deck.owned + (spare,), draw_pile=deck.draw_pile, hand=deck.hand + (spare,),
        discard_pile=deck.discard_pile,
    ))
    copy_id = _copy(sim, A, action.value)
    clock = sim.state.game_clock_seconds
    hand_size = len(sim.state.team_a_offense_deck.hand)
    sim.resolve_bonus_card(copy_id)
    deck = sim.state.team_a_offense_deck
    assert sim.state.game_clock_seconds == clock - 10
    assert sim.state.match_events[-1].clock_seconds_used == 10
    assert len(deck.hand) == hand_size  # replaced itself, nothing extra
    assert deck.discard_pile[-1].copy_id == copy_id
    assert copy_id not in {card.copy_id for card in deck.hand}  # never its own copy back
    with pytest.raises(ValueError):
        sim.resolve_bonus_card(copy_id)  # once per half
    sim.resolve_bonus_card(second)  # a second copy is its own use


def test_playing_an_energy_card_with_a_full_offense_is_allowed_and_changes_nothing() -> None:
    sim = simulator()
    with_hand(sim, A, ("water_break", "rb_run", "pa_pass"))
    before = dict(match_energy(sim.state))
    assert set(before.values()) == {FULL_BARS}
    sim.resolve_bonus_card(_copy(sim, A, "water_break"))
    assert dict(match_energy(sim.state)) == before
    assert sim.state.match_events[-1].action is BA.WATER_BREAK


def test_a_restored_match_rebuilds_the_same_energy() -> None:
    sim = _tired(hand=("breather", "offensive_draw", "rb_run"))
    sim.resolve_bonus_card(_copy(sim, A, "breather"))
    snap(sim, "rb_run", yards=4.0)
    restored = match_state_from_save_data(match_state_to_save_data(sim.state))
    assert dict(match_energy(restored)) == dict(match_energy(sim.state))
    # ...and the rebuilt copy plays on identically.
    twin = FootballMatchSimulator(restored)
    for each in (sim, twin):
        each.resolve_bonus_card(_copy(each, A, "offensive_draw"))
    assert dict(match_energy(twin.state)) == dict(match_energy(sim.state))


# -- the shop --------------------------------------------------------------------------


def test_energy_cards_are_in_the_plays_and_schemes_shop_at_their_rarity_for_2_ap() -> None:
    from perk_helpers import roster

    shop = FootballShop(roster("Shop"), seed=7)
    cards = {card.card_id: card for card in shop._catalogs[FootballShopSection.PLAYS_SCHEMES]}
    for action, rarity in ((BA.BREATHER, FootballShopRarity.UNCOMMON),
                           (BA.WATER_BREAK, FootballShopRarity.RARE),
                           (BA.SECOND_WIND, FootballShopRarity.VERY_RARE)):
        card = cards[f"bonus:{action.value}"]
        assert card.rarity is rarity and card.cost == 2
        assert card.bonus_card is BONUS_CARD_CATALOG[action.value]
    assert ENERGY_BONUS_ACTIONS == frozenset(ENERGY)


@pytest.mark.slow
@shares_week13_rivals
def test_rivals_buy_energy_cards_but_never_challenge() -> None:
    bought = set()
    for seed in range(8):
        for difficulty in D:
            rival = week13_rival(seed, AI_TEAM_CATALOG[seed].team_id, difficulty)
            ids = {card.card_id for card in rival.offensive_deck}
            assert "challenge" not in ids
            bought |= ids & {action.value for action in ENERGY}
    assert bought == {action.value for action in ENERGY}


def test_energy_card_values_come_from_the_energy_model_and_owned_ones_diminish() -> None:
    from src.engine.football import FootballCardCopy
    from src.engine.football_ai_draft import draft_roster

    # A bar back is worth more to a more tired player, and nothing to a fresh one.
    assert restored_drive_power(0.5, 0.0, 1.0) == 0.0
    assert 0 < restored_drive_power(0.5, 1.0, 1.0) < restored_drive_power(0.5, 2.0, 2.0)
    assert restored_drive_power(1.0, 2.0, 2.0) == 0.0  # full stamina loses nothing to fatigue
    shop = FootballShop(draft_roster(random.Random(4), "Herons"), seed=4, deck_owner="ai:herons")
    values = _TeamValues(shop, D.STANDARD)
    worth = {action: values.bonus_value(action) for action in ENERGY}
    assert 0 < worth[BA.BREATHER] < worth[BA.WATER_BREAK] < worth[BA.SECOND_WIND]
    # The +1 every bonus card gives goes to both teams, so it is not valued: a
    # Draw keeps its pre-energy value.
    draw = values.bonus_value(BA.OFFENSIVE_DRAW)
    shop._offensive_deck = shop.offensive_deck + (FootballCardCopy("ai:herons:x", "breather"),)
    values.rescore()
    for action in (BA.WATER_BREAK, BA.SECOND_WIND):
        assert values.bonus_value(action) == pytest.approx(worth[action] / 2)  # owned ones diminish
    assert values.bonus_value(BA.OFFENSIVE_DRAW) == pytest.approx(draw)


# -- AI timing -------------------------------------------------------------------------


def test_the_ai_never_plays_an_energy_card_at_a_drives_first_snap() -> None:
    sim = simulator(offense=B)
    with_hand(sim, B, ("second_wind", "breather", "rb_run"))
    ai = FootballAI(B, D.STANDARD, 3)
    assert ai.choose_bonus_card(sim.state) is None
    late = replace(sim.state, game_clock_seconds=AI_BONUS_HOLD_UNTIL_SECONDS)
    assert ai.choose_bonus_card(late) is None  # everyone is fresh


def test_the_ai_plays_an_energy_card_when_it_would_restore_enough() -> None:
    ai = FootballAI(B, D.STANDARD, 3)
    # One snap: RB and OL down a bar. Breather (+2 each) restores 2 >= 1 + 1.
    sim = _tired(offense=B, hand=("water_break", "breather", "rb_run"), snaps=("rb_run",))
    energy = team_energy(sim.state, B)
    assert energy_card_restores(energy, 2) == 2 and energy_card_restores(energy, 3) == 2
    assert ai.choose_bonus_card(sim.state).endswith("breather")
    # Water Break alone (+3 each) restores 2 < 2 + 1: it waits.
    sim = _tired(offense=B, hand=("water_break", "rb_run", "pa_pass"), snaps=("rb_run",))
    assert ai.choose_bonus_card(sim.state) is None
    # Two snaps of the same pair: RB and OL down two bars each.
    sim = _tired(offense=B, hand=("water_break", "breather", "rb_run"))
    # Both qualify; the bigger card goes first.
    assert ai.choose_bonus_card(sim.state).endswith("water_break")
    copy_id = ai.choose_bonus_card(sim.state)
    sim.resolve_bonus_card(copy_id)
    assert ai.choose_bonus_card(sim.state) is None  # one bonus card per snap


def test_the_ai_spends_a_held_energy_card_in_the_late_window() -> None:
    ai = FootballAI(B, D.STANDARD, 3)
    sim = _tired(offense=B, hand=("second_wind", "rb_run", "pa_pass"), snaps=("rb_run",))
    assert ai.choose_bonus_card(sim.state) is None  # restores 2 < 3 + 1
    late = replace(sim.state, game_clock_seconds=AI_BONUS_HOLD_UNTIL_SECONDS)
    assert ai.choose_bonus_card(late).endswith("second_wind")
    overtime = replace(sim.state, period=3, game_clock_seconds=240)
    assert ai.choose_bonus_card(overtime).endswith("second_wind")


def test_a_discard_still_goes_before_an_energy_card() -> None:
    ai = FootballAI(B, D.STANDARD, 3)
    sim = _tired(offense=B, hand=("breather", "opponent_discard", "rb_run"))
    assert ai.choose_bonus_card(sim.state).endswith("opponent_discard")


# -- what you see ----------------------------------------------------------------------


@pytest.mark.parametrize("action", NON_CHALLENGE)
def test_the_strip_and_play_log_add_stamina_only_on_the_humans_lines(action) -> None:
    expected = {BA.BREATHER: "+2 STA", BA.WATER_BREAK: "+3 STA", BA.SECOND_WIND: "+4 STA"}.get(
        action, "+1 STA")
    for side in (A, B):
        sim = _tired(offense=side, hand=(action.value, "rb_run", "pa_pass"))
        sim.resolve_bonus_card(_copy(sim, side, action.value))
        events = sim.state.match_events
        result = outcome(events[-1], events[-2], "Owls", "Herons")
        assert result.headline == BONUS_CARD_CATALOG[action.value].name.upper()
        text = f"{result.headline} {result.detail}"
        if side is A:
            assert expected in result.detail and result.detail.startswith(
                "OWLS" if action not in (BA.OPPONENT_DISCARD, BA.OFFENSIVE_DRAW_DISCARD,
                                         BA.DEFENSIVE_DRAW_DISCARD) else "")
        else:
            assert "STA" not in text and "BAR" not in text, text


def test_the_nominal_bars_show_even_when_capped() -> None:
    sim = simulator()  # everyone fresh
    with_hand(sim, A, ("second_wind", "rb_run", "pa_pass"))
    sim.resolve_bonus_card(_copy(sim, A, "second_wind"))
    events = sim.state.match_events
    assert "+4 STA" in outcome(events[-1], events[-2], "Owls", "Herons").detail


def test_refilled_segments_flash_green_then_fade() -> None:
    sim = _tired(hand=("breather", "rb_run", "pa_pass"))
    view = HandView()
    view._update_flash(sim.state, 1000)  # the first frame never flashes
    assert view._flash is None
    before = team_energy(sim.state, A)
    sim.resolve_bonus_card(_copy(sim, A, "breather"))
    view._update_flash(sim.state, 2000)
    assert view._flash is not None
    assert {position: bars for position, (bars, _s) in view._flash.items()} == {
        position: before[position] for position in FootballPosition
        if team_energy(sim.state, A)[position] > before[position]
    }
    assert view._flash[RB] == (2.0, 1.0)
    view._update_flash(sim.state, 2000 + REFILL_FLASH_MS // 2)
    assert view._flash[RB][1] == pytest.approx(0.5)
    view._update_flash(sim.state, 2000 + REFILL_FLASH_MS)
    assert view._flash is None
    # A rival's bonus card gives the human's players a bar too: those flash.
    rival = _tired(offense=B, hand=("breather", "rb_run", "pa_pass"))
    view = HandView()
    view._update_flash(rival.state, 0)
    before = team_energy(rival.state, A)
    rival.resolve_bonus_card(_copy(rival, B, "breather"))
    view._update_flash(rival.state, 10)
    assert view._flash is not None
    assert all(bars == before[p] and team_energy(rival.state, A)[p] == min(FULL_BARS, bars + 1)
               for p, (bars, _s) in view._flash.items())
    # Nothing to refill: no flash.
    fresh = simulator()
    with_hand(fresh, A, ("offensive_draw", "rb_run", "pa_pass"))
    view = HandView()
    view._update_flash(fresh.state, 0)
    fresh.resolve_bonus_card(_copy(fresh, A, "offensive_draw"))
    view._update_flash(fresh.state, 10)
    assert view._flash is None


def test_the_flash_tints_only_the_refilled_part_of_the_bar() -> None:
    surface = pygame.Surface((120, 20))
    rect = pygame.Rect(0, 0, 120, 8)
    surface.fill((0, 0, 0))
    draw_energy_bar(surface, rect, 4.0, flash_from=2.0, flash=1.0)
    first, last = surface.get_at((10, 4)), surface.get_at((110, 4))
    assert last[:3] == REFILL_GREEN[:3] and first[:3] != REFILL_GREEN[:3]
    surface.fill((0, 0, 0))
    draw_energy_bar(surface, rect, 4.0)
    assert surface.get_at((110, 4))[:3] != REFILL_GREEN[:3]


def _body_fits(monkeypatch):
    """Record every bonus box: no word split or cut, every line inside the box."""
    records = []
    real = faces._fit_body

    def recording(text, width, height):
        font, lines = real(text, width, height)
        records.append((text, width, height, font, lines))
        return font, lines

    monkeypatch.setattr(faces, "_fit_body", recording)
    return records


def _assert_bodies(records, expected: int) -> None:
    assert len(records) >= expected
    for text, width, height, font, lines in records:
        assert " ".join(lines).split() == text.split(), (text, lines)
        assert all(font.size(line)[0] <= width for line in lines), (text, lines)
        assert len(lines) * faces.BODY_LINE_HEIGHT <= height, (text, lines)


@pytest.mark.slow
def test_bonus_card_text_fits_every_hand_size_and_the_shop(monkeypatch, tmp_path: Path) -> None:
    records = _body_fits(monkeypatch)
    surface = pygame.Surface((1280, 720))
    widths = set()
    for count in range(3, 13):
        for defense in (2, 5):
            offense, _ = layout_groups(HAND_RECT, count, defense, {})
            for rect in offense.card_rects:
                widths.add(rect.width)
                for definition in BONUS_CARD_CATALOG.values():
                    draw_card_face(surface, rect, bonus_face(definition))
    assert min(widths) == 72
    _assert_bodies(records, len(BONUS_CARD_CATALOG))
    # The shop's Plays & Schemes slot (the real shop screen's card size).
    from tests.test_football_desktop import _draft_to_shop, _new_desktop, _start_run, _surface

    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    desktop.router.draw(_surface())
    from src.engine.football_shop_models import FootballShopSection
    from src.ui.football_shop_card_paint import PLAY_BOTTOM_GAP

    slots = [b.card_rect for b in desktop.run_screen.buttons
             if b.variant == "shop-card" and b.section is FootballShopSection.PLAYS_SCHEMES]
    assert slots
    records.clear()
    for rect in {(r.width, r.height) for r in slots}:
        for definition in BONUS_CARD_CATALOG.values():
            for selected in (False, True):
                draw_play_card_face(surface, pygame.Rect((0, 0), rect), definition,
                                    FootballShopRarity.UNCOMMON, bottom_gap=PLAY_BOTTOM_GAP,
                                    selected=selected)
    _assert_bodies(records, len(BONUS_CARD_CATALOG))
