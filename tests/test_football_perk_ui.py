"""Perks on the match screens: badges, Play Log, previews, gold titles, the tray, and the
Depth Chart."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from src.engine.football import FootballDeckState, FootballMatchState
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballPlayerPerkKind as K,
    FootballPosition as P,
    FootballTeamSide,
    FootballTransferTier,
)
from src.engine.football_player_catalog import PLAYER_PERKS, player_name, player_perks
from src.engine.football_simulator import FootballMatchSimulator
from src.ui import frame_clock
from src.engine.football_effect_lines import EffectLine, perk_line
from src.ui.football_card_boxes import LIT
from src.ui.football_match_badges import PERK_BADGE_VARIANT
from src.ui.football_match_perks import draw_perk_popup, tray_perks
from src.ui.football_match_replay import snapshot_state
from tests.effect_words import shown, tells
from src.ui.football_ui_kit import text_audit
from src.ui.motion import TitleWaves
from src.ui.style import TITLE_WAVE_EVERY_MS
from tests.perk_helpers import ScriptedRNG, ensure_in_hand, full_decks, perk_places, snap, with_hand
from tests.test_football_desktop import (
    _assert_text_fits, _new_desktop, _skip_match_playback, _start_match, _surface,
)

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B


def _with_perks(roster, *perks):
    """The roster with these perks in place of its players' own (``perk_places``)."""
    players = dict(roster.players)
    for position, kinds in perk_places(*perks).items():
        players[position] = replace(
            players[position], perks=kinds, name=player_name(position, kinds),
            transfer=FootballTransferTier.VERY_RARE if len(kinds) == 2 else None)
    return replace(roster, players=players)


def _without_perks(roster):
    """The same players with no perks, so only the scenario's perks work."""
    return replace(roster, players={
        position: replace(player, perks=(), transfer=None) for position, player in roster.players.items()
    })


def _scenario(tmp_path: Path, a_kinds=(), b_kinds=(), **overrides):
    """A real desktop match whose simulator is replaced by a perk scenario.

    The teams have only the listed perks and no head coach: their own vary with the seed.
    """
    desktop = _new_desktop(tmp_path)
    _start_match(desktop)
    _skip_match_playback(desktop)
    controller = desktop.football_controller
    match = controller.state.match
    a, b = full_decks("a"), full_decks("b")
    values = dict(
        team_a=replace(_with_perks(_without_perks(match.team_a), *a_kinds), coach_assignment=None),
        team_b=replace(_with_perks(_without_perks(match.team_b), *b_kinds), coach_assignment=None),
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


def _boxes(desktop, match, card_id: str) -> str:
    """Every word in a hand card's hover boxes."""
    hand = desktop.run_screen.match_screen.hand
    card = next(card for card in hand.hover_cards if card.card.card_id == card_id)
    return " | ".join(text for box in hand.hover_boxes(match, card) for text in (
        box.title, *(shown(line) if isinstance(line, EffectLine) else line for line, _tone in box.lines)) if text)


def _gold(desktop, match, card_id: str, line: EffectLine) -> bool:
    """Whether the tag of ``line`` is gold in a hand card's hover boxes."""
    hand = desktop.run_screen.match_screen.hand
    card = next(card for card in hand.hover_cards if card.card.card_id == card_id)
    tone, = (tone for box in hand.hover_boxes(match, card) for said, tone in box.lines if said == line)
    return tone == LIT


def test_two_perks_on_one_play_get_badges_and_a_play_log_line(tmp_path: Path) -> None:
    desktop, _controller, simulator = _scenario(tmp_path, ((P.WR, K.CLUTCH, K.SPARK_PLUG),))
    _select(simulator, "stop_deep_pass_dl")
    simulator.state = replace(simulator.state, down=4, yards_to_go=5.0)
    ensure_in_hand(simulator, A, "short_pass_wr")
    snap(simulator, "short_pass_wr", yards=9.0)
    texts = _texts(_show(desktop))
    assert {"CLUTCH", "+6 YDS", "SPARK PLUG", "DREW 1"} <= set(texts)
    badges = [b.label for b in desktop.run_screen.buttons if b.variant == PERK_BADGE_VARIANT]
    assert badges == ["PERK CLUTCH", "PERK SPARK PLUG"]
    assert "CLUTCH · +6 YDS" in texts  # the plate's line
    desktop.run_screen.match_screen.open_play_log()
    with text_audit() as records:
        desktop.router.draw(_surface())
    _assert_text_fits(records)
    assert "Perks: Clutch (+6 yds), Spark Plug (drew 1)" in _texts(records)


# -- gold titles --------------------------------------------------------------------------


@pytest.mark.parametrize(("kind", "situation", "gold"), [
    (K.BULLDOZER, {}, {"inside_run_wr"}),
    (K.SKY_HIGH, {}, {"short_pass_wr"}),
    (K.CLUTCH, {"down": 3}, set()),
    (K.CLUTCH, {"down": 4, "yards_to_go": 2.0}, {"inside_run_wr", "short_pass_wr"}),
    (K.MONEYBAGS, {}, set()),
    (K.MONEYBAGS, {"team_a_saved_ap": 4}, {"inside_run_wr", "short_pass_wr"}),
    (K.SPARK_PLUG, {}, {"inside_run_wr", "short_pass_wr"}),
    (K.HOME_RUN, {}, {"inside_run_wr", "short_pass_wr"}),
    (K.IRON_MAN, {}, set()),
])
def test_a_title_is_gold_only_when_the_leads_perk_works_now(tmp_path, kind, situation, gold) -> None:
    desktop, controller, simulator = _scenario(tmp_path, ((P.WR, kind),))
    _select(simulator, "stop_deep_pass_dl")
    simulator.state = replace(simulator.state, **situation)
    hand = ("inside_run_wr", "short_pass_wr", "inside_run_rb")  # the RB has no perk
    with_hand(simulator, A, hand)
    _show(desktop)
    match, screen = controller.state.match, desktop.run_screen.match_screen
    assert {card for card in hand if screen.hand.card_preview(match, card).perks_on} == gold
    for card in hand[:2]:
        words = _boxes(desktop, match, card)
        assert PLAYER_PERKS[kind].name.upper() in words and tells(words, perk_line(kind))
        # Iron Man always counts, though it adds nothing to a play that would turn a title gold.
        assert _gold(desktop, match, card, perk_line(kind)) == (card in gold or kind is K.IRON_MAN)
    assert not tells(_boxes(desktop, match, "inside_run_rb"), perk_line(kind))


def test_broken_record_turns_gold_only_for_the_repeated_play(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(tmp_path, ((P.WR, K.BROKEN_RECORD),))
    _select(simulator, "stop_deep_pass_dl")
    snap(simulator, "inside_run_rb", yards=3.0)
    with_hand(simulator, A, ("inside_run_wr", "short_pass_wr"))
    _show(desktop)
    preview = desktop.run_screen.match_screen.hand.card_preview
    assert preview(controller.state.match, "inside_run_wr").perks_on
    assert not preview(controller.state.match, "short_pass_wr").perks_on


def _wave_rig(tmp_path: Path, monkeypatch, *perks, **overrides):
    """A hand on a clock the test moves, the gold title lines it drew, and the letters' lifts."""
    from src.ui import football_card_faces

    desktop, controller, simulator = _scenario(tmp_path, perks, **overrides)
    screen, now, faces, waves = desktop.run_screen.match_screen, [100_000], [], []
    screen.clock = lambda: now[0]
    monkeypatch.setattr(frame_clock, "now", lambda: now[0])
    monkeypatch.setattr(frame_clock, "visible", lambda: True)
    draw = football_card_faces._draw_gold_line
    lifts = TitleWaves.lifts
    monkeypatch.setattr(TitleWaves, "lifts", lambda *args: (waves.append(lifts(*args)), waves[-1])[1])
    monkeypatch.setattr(football_card_faces, "_draw_gold_line", lambda *args, **rest: (
        faces.append(args), draw(*args, **rest))[1])
    return desktop, controller, simulator, now, faces, waves


def test_the_wave_is_short_comes_back_every_three_seconds_and_sleeps_between(tmp_path, monkeypatch) -> None:
    desktop, _controller, simulator, now, lines, waves = _wave_rig(tmp_path, monkeypatch, (P.RB, K.BULLDOZER))
    _select(simulator, "stop_deep_pass_dl")
    with_hand(simulator, A, ("inside_run_rb", "short_pass_wr"))
    _show(desktop)
    now[0] += 60_000  # everything else has settled
    desktop.router.draw(_surface())
    frame_clock.begin_frame()
    desktop.router.draw(_surface())
    start, waving, frames = now[0], [], 0
    while now[0] < start + 2 * TITLE_WAVE_EVERY_MS:  # drawn only when the screen asks, as in the game
        now[0] += 10
        if not frame_clock.due(now[0]):
            continue
        frame_clock.begin_frame()
        lines.clear()
        waves.clear()
        desktop.router.draw(_surface())
        frames += 1
        assert 1 <= len(lines) <= 2  # only the RB's card, its title over at most two lines
        if any(map(any, waves)):
            waving.append(now[0] - start)
    gaps = [later - earlier for earlier, later in zip(waving, waving[1:]) if later - earlier > 500]
    assert 1 <= len(gaps) <= 2 and all(gap > TITLE_WAVE_EVERY_MS / 2 for gap in gaps)
    assert frames < 2 * TITLE_WAVE_EVERY_MS / 16 / 2  # asleep for most of it


def test_a_gold_card_you_cannot_play_now_does_not_wave(tmp_path, monkeypatch) -> None:
    desktop, _controller, simulator, now, _lines, waves = _wave_rig(
        tmp_path, monkeypatch, (P.RB, K.BULLDOZER), awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        possession=B)
    with_hand(simulator, A, ("inside_run_rb",))
    _show(desktop)  # you are choosing a defense call: the offense cards can't be played
    for _ in range(20):
        now[0] += 50
        desktop.router.draw(_surface())
    assert not waves


def test_defense_cards_are_never_gold_and_their_tag_waits_for_the_rivals_play(tmp_path, monkeypatch) -> None:
    desktop, controller, simulator, _now, faces, _waves = _wave_rig(
        tmp_path, monkeypatch, K.BRICK_WALL, K.NO_FLY, K.CLOSER, K.BALL_HAWK, possession=B, team_a_score=7)
    cards = ("stop_inside_run_dl", "stop_deep_pass_lb", "stop_deep_pass_cb", "stop_deep_pass_s")
    with_hand(simulator, A, cards, offensive=False)
    _show(desktop)
    assert faces == []
    # RIVAL RUN and RIVAL PASS stay gray until they run one: only the play they chose could tell.
    for card, kind, gold in zip(cards, (K.BRICK_WALL, K.NO_FLY, K.CLOSER, K.BALL_HAWK), (False, False, True, True)):
        words = _boxes(desktop, controller.state.match, card)
        assert PLAYER_PERKS[kind].name.upper() in words and tells(words, perk_line(kind))
        assert _gold(desktop, controller.state.match, card, perk_line(kind)) is gold


# -- the tray and the Depth Chart -----------------------------------------------------------


def test_what_a_perk_is_worth_shows_on_the_tray_popup_and_depth_chart(tmp_path: Path) -> None:
    kinds = ((P.WR, K.MONEYBAGS, K.CLUTCH), (P.SAFETIES, K.BOUNTY_HUNTER))
    desktop, controller, simulator = _scenario(tmp_path, kinds, team_a_saved_ap=4, possession=B)
    shop = controller._shop
    shop._roster = _with_perks(_without_perks(shop.roster), *kinds)
    _select(simulator, "stop_deep_pass_s")
    snap(simulator, "deep_pass_qb", randoms=("turnover",))
    _show(desktop)
    moneybags, bounty = tray_perks(controller.state.match)
    assert moneybags.title == "MONEYBAGS + CLUTCH" and moneybags.progress == ("+2 YDS THIS GAME", None)
    assert bounty.progress == ("+3 AP SO FAR",)
    for item in (moneybags, bounty):
        with text_audit() as records:
            draw_perk_popup(_surface(), item, (40, 40))
        _assert_text_fits(records)
        words = " ".join(_texts(records))
        assert all(perk.name.upper() in words and tells(words, perk_line(perk.kind)) for perk in item.perks)
    desktop.run_screen.match_screen.open_depth_chart()
    with text_audit() as records:
        desktop.router.draw(_surface())
    _assert_text_fits(records)
    words = " ".join(_texts(records))
    for player in shop.roster.players.values():
        for perk in player_perks(player):
            assert perk.name.upper() in words
    assert "+2 YDS THIS GAME" in words and "+3 AP SO FAR" in words


def test_replay_snapshots_show_each_events_perks_and_the_final_hands(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(tmp_path, ((P.WR, K.SKY_HIGH),), ((P.D_LINE, K.NO_FLY),))
    _select(simulator, "stop_inside_run_dl")
    ensure_in_hand(simulator, A, "short_pass_wr")
    snap(simulator, "short_pass_wr", yards=3.0)
    ensure_in_hand(simulator, A, "inside_run_rb")
    snap(simulator, "inside_run_rb", randoms=("turnover",))  # a fumble ends the drive
    match = controller.state.match
    first_play = next(index for index, event in enumerate(match.match_events) if event.play_result)
    snapshot = snapshot_state(match, first_play + 1)
    assert {a.kind for a in snapshot.match_events[-1].perk_activations} == {K.SKY_HIGH, K.NO_FLY}
    # Events carry no deck snapshots: mid-replay hands are the final, trimmed ones.
    assert snapshot.team_a_offense_deck == match.team_a_offense_deck


def test_the_offense_catalog_has_no_perk_words() -> None:
    names = {perk.name.lower() for perk in PLAYER_PERKS.values()}
    assert not any(name in card.name.lower() for card in OFFENSIVE_PLAY_CATALOG.values() for name in names)
