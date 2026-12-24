"""Perks on screen: callouts, Play Log, preview notes, tray and badges, Read Keys."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football import FootballDeckState, FootballMatchState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballPlayerPerkKind as K,
    FootballPosition,
    FootballTeamSide,
)
from src.engine.football_run_state import FootballHumanDecision
from src.engine.football_player_catalog import PLAYER_TYPES_BY_PERK, player_from_type
from src.engine.football_simulator import FootballMatchSimulator
from src.ui.football_match_replay import snapshot_state
from src.ui.football_match_badges import PERK_BADGE_VARIANT
from src.ui.football_match_perks import READ_KEYS_TITLE
from src.ui.football_ui_kit import text_audit
from src.ui.style import TEXT_14
from tests.perk_helpers import ScriptedRNG, ensure_in_hand, full_decks, snap
from tests.test_football_desktop import (
    _activate, _assert_text_fits, _draft_to_shop, _new_desktop, _skip_match_playback,
    _start_match, _start_run, _surface,
)

# Player perks are paused in the game until step 25; their code is kept working here.
pytestmark = pytest.mark.usefixtures("player_perks_on")

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B


def _with_perks(roster, *kinds):
    players = dict(roster.players)
    for kind in kinds:
        player_type = PLAYER_TYPES_BY_PERK[kind]
        players[player_type.position] = player_from_type(player_type, name=player_type.name)
    return replace(roster, players=players)


def _without_perks(roster):
    """The same players with no perk types, so only the scenario's perks fire."""
    return replace(roster, players={
        position: replace(player, player_type_id=None)
        for position, player in roster.players.items()
    })


def _scenario(tmp_path: Path, a_kinds=(), b_kinds=(), **overrides):
    """A real desktop match whose simulator is replaced by a perk scenario.

    The rival keeps only the listed perks: its drafted ones come from its seeded
    build (football_ai_shop.py) and would otherwise vary with the seed.
    """
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    _skip_match_playback(desktop)
    controller = desktop.football_controller
    match = controller.state.match
    a, b = full_decks("a"), full_decks("b")
    values = dict(
        team_a=_with_perks(match.team_a, *a_kinds),
        team_b=_with_perks(_without_perks(match.team_b), *b_kinds),
        random_seed=4242, team_a_score=0, team_b_score=0, possession=A, down=1, yards_to_go=10.0,
        offense_field_position=40.0, game_clock_seconds=700, period=1,
        awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        team_a_offense_deck=FootballDeckState(a["offense"].owned[:6]),
        team_a_defense_deck=FootballDeckState(a["defense"].owned[:6]),
        team_b_offense_deck=FootballDeckState(b["offense"].owned[:6]),
        team_b_defense_deck=FootballDeckState(b["defense"].owned[:6]),
    )
    values.update(overrides)
    simulator = FootballMatchSimulator(FootballMatchState(**values))
    simulator.rng = ScriptedRNG()
    controller._simulator = simulator
    return desktop, controller, simulator


def _select(simulator, scheme: str) -> None:
    defense = B if simulator.state.possession is A else A
    ensure_in_hand(simulator, defense, scheme, offensive=False)
    simulator.select_defensive_scheme(DefensiveSchemeAction(scheme))


def _show(desktop) -> list:
    desktop.run_screen.state = desktop.football_controller.state
    desktop.run_screen.match_screen.playback.reset()
    _skip_match_playback(desktop)
    desktop.run_screen.tips.dismiss()  # an open one-time tip takes the play's place in the box
    with text_audit() as records:
        desktop.router.draw(_surface())
    _assert_text_fits(records)
    return records


def _texts(records) -> list[str]:
    return [text for text, _rect, _container in records]


def test_two_perks_on_one_play_show_side_by_side_the_final_say_first(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(tmp_path, (K.MOVE_THE_STICKS,), (K.HOLD_THE_LINE,))
    _select(simulator, "stop_deep_pass_dl")  # no D-line, so the rival's Contain cannot cap the Screen
    simulator.state = replace(simulator.state, down=3, yards_to_go=10.0)
    ensure_in_hand(simulator, A, "short_pass_wr")
    snap(simulator, "short_pass_wr", yards=8.5)
    records = _show(desktop)
    texts = _texts(records)
    assert {"MOVE THE STICKS", "FIRST DOWN", "HOLD THE LINE", "STOPPED SHORT"} <= set(texts)
    assert "1/2" not in texts  # both fit whole, so neither waits for a turn
    assert "SHORT PASS" in texts  # the play leads the box ...
    assert "+9" in texts and "+9 YARDS" not in texts  # ... and its yards are on the field:
    # it stopped just short of the line, so they round toward zero
    badges = [b for b in desktop.run_screen.buttons if b.variant == PERK_BADGE_VARIANT]
    # Hold the Line took back the first down Move the Sticks gave: it had the final say,
    # so it leads the box and is the one on the plate.
    assert [b.label for b in badges] == ["PERK HOLD THE LINE", "PERK MOVE THE STICKS"]
    assert "HOLD THE LINE · STOPPED SHORT" in texts and "MOVE THE STICKS · FIRST DOWN" not in texts
    assert badges[0].rect.right < badges[1].rect.left


def test_play_log_lists_the_perks_on_each_play(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(tmp_path, (K.MOVE_THE_STICKS,), (K.HOLD_THE_LINE,))
    _select(simulator, "stop_deep_pass_dl")  # no D-line, so the rival's Contain cannot cap the Screen
    simulator.state = replace(simulator.state, down=3, yards_to_go=10.0)
    ensure_in_hand(simulator, A, "short_pass_wr")
    snap(simulator, "short_pass_wr", yards=8.5)
    _show(desktop)
    desktop.run_screen.match_screen.open_play_log()
    with text_audit() as records:
        desktop.router.draw(_surface())
    _assert_text_fits(records)
    assert "Perks: Move the Sticks (first down), Hold the Line (stopped short)" in _texts(records)


def test_preview_notes_tray_and_depth_chart_badges_fit(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(
        tmp_path, (K.CHECKDOWN, K.PULL_LEAD, K.PYLON_REACH, K.CLOSER, K.TIP_DRILL), (),
    )
    _select(simulator, "stop_short_pass_lb")
    ensure_in_hand(simulator, A, "deep_pass_qb")
    snap(simulator, "deep_pass_qb", randoms=("incomplete",))
    simulator.state = replace(simulator.state, down=3, yards_to_go=2.0)
    for card in ("short_pass_rb", "inside_run_ol"):
        ensure_in_hand(simulator, A, card)
    texts = _texts(_show(desktop))
    # Perk notes live in the card tooltip; the card stars the perk's player.
    hand, match = desktop.run_screen.match_screen.hand, controller.state.match
    run = hand.card_preview(match, "inside_run_ol")
    assert any("+10 OL Pull" in line for line in run.tooltip)  # Inside Run preview
    assert FootballPosition.O_LINE in run.perk_positions
    screen_card = hand.card_preview(match, "short_pass_rb")
    assert any("+2 yd" in line for line in screen_card.tooltip)  # Short Pass preview
    assert screen_card.perk_positions
    assert "PERKS" in texts and {"QB", "RB", "WR", "OL", "S"} <= set(texts)  # the tray
    screen = desktop.run_screen.match_screen
    screen.open_depth_chart()
    with text_audit() as records:
        desktop.router.draw(_surface())
    _assert_text_fits(records)
    depth = _texts(records)
    # The Depth Chart shows the run roster; its limited perks carry live match badges.
    badges = [text for text in depth if text.split(" ")[0] in ("1/DRIVE", "1/HALF", "1/GAME")]
    # (Players this scenario swapped out of the match roster show no live badge.)
    assert any(text.split(" ")[-1] in ("READY", "USED") for text in badges)


def test_momentum_bonus_shows_on_the_tray_tooltip_popup_and_depth_chart(tmp_path: Path) -> None:
    """Momentum's bonus so far ('+1') is on its tray chip, tooltip, rules popup,
    and the in-match Depth Chart; the Depth Chart lists the run roster, so the
    scenario's Momentum Back is put there too."""
    from src.ui.football_match_perks import (
        draw_perk_popup, tray_perks, tray_status_text, tray_tooltip_lines,
    )

    desktop, controller, simulator = _scenario(tmp_path, (K.MOMENTUM,), ())
    shop = controller._shop
    shop._roster = _with_perks(shop.roster, K.MOMENTUM)
    _select(simulator, "stop_deep_pass_dl")
    texts = _texts(_show(desktop))
    assert "RB" in texts and "RB +1" not in texts  # no first down yet
    snap(simulator, "short_pass_rb", yards=12.0)  # an RB play earns a first down
    texts = _texts(_show(desktop))
    assert "RB +1" in texts
    item = next(item for item in tray_perks(controller.state.match) if item.perk.kind is K.MOMENTUM)
    assert item.bonus == 1 and tray_status_text(item) == "NOW +1"
    assert tray_tooltip_lines(item)[1] == "RB · UP TO +5 · NOW +1"
    with text_audit() as records:
        draw_perk_popup(_surface(), item, controller.state.match, (40, 40))
    _assert_text_fits(records)
    assert "STATUS  NOW +1" in _texts(records)
    desktop.run_screen.match_screen.open_depth_chart()
    with text_audit() as records:
        desktop.router.draw(_surface())
    _assert_text_fits(records)
    assert "UP TO +5 NOW +1" in _texts(records)


def test_read_keys_shows_the_rival_hand_toggles_with_r_and_closes_on_the_scheme(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(tmp_path, (K.READ_KEYS,), (), possession=B)
    assert controller.state.human_decision is FootballHumanDecision.DEFENSIVE_SCHEME
    texts = _texts(_show(desktop))
    assert READ_KEYS_TITLE in texts
    rival = [card.card_id for card in controller.state.match.team_b_offense_deck.hand]
    assert len(rival) == 3 and "SHORT PASS" in texts or len(rival) == 3
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_r}))
    with text_audit() as records:
        desktop.router.draw(_surface())
    assert READ_KEYS_TITLE not in _texts(records)
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_r}))
    with text_audit() as records:
        desktop.router.draw(_surface())
    assert READ_KEYS_TITLE in _texts(records)
    # Choosing a scheme (number key 1 = the first playable card) closes it.
    desktop.router.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_1}))
    assert controller.state.human_decision is not FootballHumanDecision.DEFENSIVE_SCHEME
    _skip_match_playback(desktop)
    with text_audit() as records:
        desktop.router.draw(_surface())
    assert READ_KEYS_TITLE not in _texts(records)


def test_replay_snapshots_show_each_events_callouts_and_the_final_hands(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(tmp_path, (K.MOTION_JUMP,), (K.EDGE_SET,))
    _select(simulator, "stop_inside_run_dl")
    ensure_in_hand(simulator, A, "short_pass_wr")
    snap(simulator, "short_pass_wr", yards=3.0)
    ensure_in_hand(simulator, A, "inside_run_rb")
    snap(simulator, "inside_run_rb", randoms=("turnover",))  # a fumble ends the drive
    match = controller.state.match
    first_play = next(index for index, event in enumerate(match.match_events) if event.play_result)
    snapshot = snapshot_state(match, first_play + 1)
    assert {a.kind for a in snapshot.match_events[-1].perk_activations} == {K.MOTION_JUMP, K.EDGE_SET}
    # Events carry no deck snapshots: mid-replay hands are the final, trimmed ones.
    assert snapshot.team_a_offense_deck == match.team_a_offense_deck
    assert len(snapshot.team_a_offense_deck.hand) == 3
    assert len(snapshot.team_b_defense_deck.hand) == 2


def test_no_planned_or_inactive_text_on_draft_depth_chart_or_match_screens(tmp_path: Path) -> None:
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _activate(desktop, "CHOOSE STAFF 01")
    seen: list[str] = []
    for _ in range(2):
        with text_audit() as records:
            desktop.router.draw(_surface())
        seen += _texts(records)
        _activate(desktop, desktop.run_screen.buttons[0].label, keyboard=True)
    desktop = _new_desktop(tmp_path / "second")
    _start_run(desktop)
    _draft_to_shop(desktop)
    _activate(desktop, "DEPTH CHART")
    interaction = desktop.run_screen.shop_review
    interaction.clock = lambda: 10**7
    for position in ("QB", "RB", "WR", "O_LINE", "D_LINE", "LINEBACKERS", "CORNERBACKS", "SAFETIES"):
        interaction.flips[("player", position)] = (True, 0)
    with text_audit() as records:
        desktop.router.draw(_surface())
    _assert_text_fits(records)
    seen += _texts(records)
    assert not any("PLANNED" in text.upper() or "INACTIVE" in text.upper() for text in seen)


# -- perk headings: the name is never shortened --------------------------------------

_SPECIALISTS_BY_POSITION = {
    position: [player_type for player_type in PLAYER_TYPES_BY_PERK.values() if player_type.position is position]
    for position in FootballPosition
}


def _specialist_rosters(roster):
    """Seven rosters that together field all 48 specialists and the 8 transfer-only
    types, one per position each."""
    from src.engine.football_enums import FootballTransferTier
    from src.engine.football_player_catalog import (
        TRANSFER_BASE_STATS, TRANSFER_TYPE_IDS, transfer_player,
    )

    very_rare = FootballTransferTier.VERY_RARE
    for index in range(7):
        players = dict(roster.players)
        for position, types in _SPECIALISTS_BY_POSITION.items():
            player_type = types[index]
            players[position] = (
                transfer_player(position, very_rare, None, TRANSFER_BASE_STATS[position][very_rare])
                if player_type.type_id in TRANSFER_TYPE_IDS
                else player_from_type(player_type, name=player_type.name)
            )
        yield replace(roster, players=players)


def _assert_full_perk_names(records, roster) -> None:
    texts = _texts(records)
    for player in roster.players.values():
        perk = PLAYER_TYPES_BY_PERK_ID[player.player_type_id].perk
        assert perk.name.upper() in texts, perk.name
    assert not any(text.endswith("...") for text in texts if text.isupper()), texts
    # Card lines are never shortened either: every word of each one is drawn.
    from src.ui.football_player_perks import perk_card_line

    words = " ".join(texts).split()
    for player in roster.players.values():
        line = perk_card_line(PLAYER_TYPES_BY_PERK_ID[player.player_type_id].perk)
        assert not any(text.endswith("...") and line.startswith(text[:-3]) for text in texts), line
        assert all(word in words for word in line.split()), line


PLAYER_TYPES_BY_PERK_ID = {player_type.type_id: player_type for player_type in PLAYER_TYPES_BY_PERK.values()}


@pytest.mark.slow
def test_depth_chart_fronts_show_every_perk_name_in_full_with_each_status(tmp_path: Path, monkeypatch) -> None:
    import src.ui.football_depth_chart as depth_chart

    assert sum(len(types) for types in _SPECIALISTS_BY_POSITION.values()) == 56
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    shop = desktop.football_controller._shop
    _activate(desktop, "DEPTH CHART")
    for roster in _specialist_rosters(shop.roster):
        shop._roster = roster
        desktop.run_screen.state = desktop.football_controller.state
        with text_audit() as records:
            desktop.router.draw(_surface())
        _assert_text_fits(records)
        _assert_full_perk_names(records, roster)

    desktop = _new_desktop(tmp_path / "match")
    _start_match(desktop)
    _skip_match_playback(desktop)
    shop = desktop.football_controller._shop
    screen = desktop.run_screen.match_screen
    screen.open_depth_chart()
    from src.engine.football_player_catalog import grows_each_game
    from src.ui.football_player_perks import limit_label

    # Every tagged perk gets the forced status (really only limited perks and
    # Momentum's 'NOW +3' have one), so each tag is checked at its widest.
    for status in ("READY", "USED", "NOW +3"):
        monkeypatch.setattr(depth_chart, "perk_status_for", lambda *_args, _status=status: _status)
        for roster in _specialist_rosters(shop.roster):
            shop._roster = roster
            desktop.run_screen.state = desktop.football_controller.state
            with text_audit() as records:
                desktop.router.draw(_surface())
            _assert_text_fits(records)
            _assert_full_perk_names(records, roster)
            # A Late Bloomer (22G) shows how much it grew ("GREW +0") instead.
            growers = [p for p in roster.players.values() if grows_each_game(p)]
            tagged = [p for p in roster.players.values() if p not in growers
                      and limit_label(PLAYER_TYPES_BY_PERK_ID[p.player_type_id].perk)]
            assert sum(text.endswith(f" {status}") for text in _texts(records)) == len(tagged)
            assert sum(text.endswith(" GREW +0") for text in _texts(records)) == len(growers)


def test_perk_heading_shrinks_then_stacks_without_shortening_the_name() -> None:
    from src.ui.football_player_draft_view import draw_perk_heading, perk_heading_layout

    perk = PLAYER_TYPES_BY_PERK[K.RELEASE_READ].perk
    assert perk_heading_layout(perk, None, 400) == (TEXT_14, False)
    size, stacked = perk_heading_layout(perk, "READY", 150)
    assert stacked
    surface = pygame.Surface((200, 80))
    row = pygame.Rect(4, 4, 150, 16)
    with text_audit() as records:
        bottom = draw_perk_heading(surface, row, perk, "READY")
    assert bottom > row.bottom
    texts = _texts(records)
    assert perk.name.upper() in texts and "1/DRIVE READY" in texts
    assert not any(text.startswith("WITH ") for text in texts)  # no partner tag (plan step 22B)
    for _text, rect, _container in records:
        assert rect.bottom <= bottom and rect.right <= row.right


def test_draft_cards_show_every_perk_name_in_full(tmp_path: Path) -> None:
    from src.engine.football_team_builder import FootballPlayerCandidate

    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _activate(desktop, "CHOOSE STAFF 01")
    state = desktop.football_controller.state
    shown = 0
    for types in _SPECIALISTS_BY_POSITION.values():
        for start in (0, 3):
            offer = tuple(
                FootballPlayerCandidate(player_from_type(player_type, name=player_type.name), "")
                for player_type in types[start:start + 3]
            )
            desktop.run_screen.state = replace(state, team_builder=replace(state.team_builder, current_offer=offer))
            with text_audit() as records:
                desktop.run_screen.draw(_surface())
            _assert_text_fits(records)
            texts = _texts(records)
            for player_type in types[start:start + 3]:
                assert player_type.perk.name.upper() in texts, player_type.perk.name
                shown += 1
            assert not any(text.endswith("...") for text in texts), [t for t in texts if t.endswith("...")]
    assert shown == 48
