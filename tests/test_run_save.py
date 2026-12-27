"""The run save: engine round trips, determinism, envelope, atomic writes, migrations."""

from __future__ import annotations

import copy
from dataclasses import replace
import gzip
import json
import os
import random
from datetime import datetime, timezone
from pathlib import Path

import pytest

from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_decks import BONUS_CARD_CATALOG
from src.engine.football_shop_models import FootballShopSection
from src.engine.football_controller import FootballGameController
from src.engine.football_run_state import FootballHumanDecision, FootballRunPhase
from src.engine.save_data import UnsupportedSave
from src.persistence.migrations import (
    CURRENT_SCHEMA_VERSION,
    MIGRATIONS,
    OLDEST_PLAYABLE_VERSION,
    migrate_payload,
)
from src.persistence.run_save import (
    BACKUP_FILE_NAME,
    FORMAT,
    RUN_FILE_NAME,
    LoadStatus,
    RunSaveStore,
    SaveBlocked,
    canonical_json,
    decode_envelope,
    delete_run,
    encode_envelope,
    load_run,
    payload_checksum,
    save_run,
)
from tests.football_run_driver import new_controller, seeds_first, step


# Easy rivals in this file are pushovers, so one seeded Easy run reaches the late
# season and the playoffs (see _deep_run) instead of searching many seeds.
WEAK_EASY_POWER = -20.0


@pytest.fixture(autouse=True)
def _weaker_rivals(monkeypatch):
    """These save tests reach phases deep in a season (a Bye Week, the playoffs)
    with a random test player. What is saved doesn't depend on rival strength,
    so Standard keeps the old held offset and Easy is made very weak."""
    from src.engine import football_ai_settings

    for table in (football_ai_settings.DIFFICULTY_POWER_ADJUSTMENTS, football_ai_settings.WEEK_ONE_POWER_ADJUSTMENTS):
        monkeypatch.setitem(table, FootballAIDifficulty.EASY, WEAK_EASY_POWER)
    monkeypatch.setitem(football_ai_settings.DIFFICULTY_POWER_ADJUSTMENTS, FootballAIDifficulty.STANDARD, -1.5)


FIXED_TIME = datetime(2026, 11, 23, 18, 4, 5, tzinfo=timezone.utc)

# Tests reading the cached deep-run snapshots (_deep_run_snapshots) share one
# worker, so the deep run is played once.
deep_run_group = pytest.mark.xdist_group("deep_run")


def _round_trip(controller: FootballGameController) -> FootballGameController:
    data = controller.to_save_data()
    restored = FootballGameController.from_save_data(json.loads(json.dumps(data)))
    assert restored.to_save_data() == data
    assert restored.state == controller.state
    return restored


def _store(path: Path) -> RunSaveStore:
    return RunSaveStore(path, clock=lambda: FIXED_TIME)


# -- round trip at every phase -------------------------------------------------------


def _shop(controller: FootballGameController) -> bool:
    return controller.state.phase is FootballRunPhase.PRE_MATCH_SHOP


def _match(controller: FootballGameController) -> bool:
    return controller.state.phase is FootballRunPhase.MATCH


def _decision(decision: FootballHumanDecision):
    return lambda controller: controller.state.human_decision is decision


PHASES = {
    "coach draft": _decision(FootballHumanDecision.CHOOSE_COACH),
    "mid player draft": lambda c: (
        c.state.phase is FootballRunPhase.PLAYER_DRAFT
        and 2 <= len(c.state.team_builder.selected_players) <= 6
    ),
    "shop with pending removal": lambda c: _shop(c) and c.state.shop.pending_removal is not None,
    "shop after Next Day": lambda c: _shop(c) and c.state.shop.day > 1,
    "shop with owned coach upgrades": lambda c: (
        _shop(c) and bool(c.state.shop.owned_coach_upgrades)
    ),
    "shop with bonus cards": lambda c: _shop(c) and any(
        card.card_id in BONUS_CARD_CATALOG for card in c.state.shop.offensive_deck
    ),
    "offensive play": _decision(FootballHumanDecision.OFFENSIVE_PLAY),
    "defensive scheme": _decision(FootballHumanDecision.DEFENSIVE_SCHEME),
    "fourth down": _decision(FootballHumanDecision.FOURTH_DOWN),
    "conversion": _decision(FootballHumanDecision.CONVERSION),
    "Challenge prompt": _decision(FootballHumanDecision.CHALLENGE),
    "touchdown Challenge available": lambda c: (
        c.state.human_decision is FootballHumanDecision.CONVERSION
        and c.state.challenge_available
    ),
    "enlarged hand": lambda c: _match(c) and (
        len(c.state.match.team_a_offense_deck.hand) > 3
        or len(c.state.match.team_a_defense_deck.hand) > 2
    ),
    "overtime": lambda c: _match(c) and c.state.match.period >= 3,
    "result screen": _decision(FootballHumanDecision.OPEN_NEXT_SHOP),
    "shop with Bye Week pending": lambda c: _shop(c) and c.state.bye_week_pending,
    "Bye Week screen": lambda c: (
        c.state.human_decision is FootballHumanDecision.OPEN_NEXT_SHOP
        and c.state.game_number in c.state.skipped_games
    ),
    "after a Bye Week": lambda c: _shop(c) and bool(c.state.skipped_games),
}


def _give_challenge(controller: FootballGameController) -> None:
    """Buy one Challenge in the first shop through the real purchase path.

    Challenge is Very Rare, offered only from the shop before week 7 (plan step
    10), so the random player rarely owns one in time to reach its prompts.
    """
    if not (_shop(controller) and controller.state.game_number == 1
            and not controller.state.shop.finished):
        return
    shop = controller._shop
    if any(card.card_id == "challenge" for card in shop.offensive_deck):
        return
    section = FootballShopSection.PLAYBOOK
    card = next(c for c in shop._catalogs[section]
                if c.bonus_card is not None and c.bonus_card.card_id == "challenge")
    shop._offers[section][0] = card
    shop._play_slots_purchased.discard(0)
    shop._remaining_ap += card.cost
    controller.buy_shop_card(section, card.card_id)


def _give_bye_week(controller: FootballGameController) -> None:
    """Buy Bye Week in the week-7 shop (its first: it is Very Rare) through the
    real unlock and purchase paths, so the "after a Bye Week" phase is reached."""
    state = controller.state
    if not (_shop(controller) and state.game_number == 7 and not state.shop.finished
            and not state.skipped_games and state.shop.pending_removal is None):
        return
    shop = controller._shop
    section = FootballShopSection.TEAM
    card = next((c for c in shop._catalogs[section] if c.card_id == "bye_week"), None)
    if card is None or state.shop.bye_week is not None:
        return
    shop._remaining_ap += 20
    shop._team_offer_purchased.discard(card.card_id)
    shop._offers[section][0] = card
    controller.buy_shop_card(section, card.card_id)


@pytest.mark.slow
def test_round_trip_at_every_phase_and_decision() -> None:
    reached: dict[str, int] = {}
    # Challenge and Bye Week are Very Rare (week 7 on), so the run is given one
    # of each (above); the search stops as soon as every phase is reached.
    for seed in seeds_first((0, 1, 5, 11), 400):
        controller = new_controller(seed)
        rng = random.Random(seed)
        while True:
            _give_challenge(controller)
            _give_bye_week(controller)
            for name, predicate in PHASES.items():
                if name not in reached and predicate(controller):
                    restored = _round_trip(controller)
                    assert restored.state.human_decision is controller.state.human_decision
                    reached[name] = seed
            if not step(controller, rng):
                break
        if len(reached) == len(PHASES):
            break
    assert set(reached) == set(PHASES)


@pytest.mark.slow
def test_round_trip_preserves_challenge_snapshot_and_rng_state() -> None:
    # Random runs rarely own and hold a Challenge at a turnover; search enough
    # seeds that a rival-shopping change does not leave none.
    for seed in range(128):
        controller = new_controller(seed)
        rng = random.Random(seed)
        while step(controller, rng):
            _give_challenge(controller)
            if controller.state.human_decision is FootballHumanDecision.CHALLENGE:
                restored = _round_trip(controller)
                assert restored._simulator._challenge_snapshot == (
                    controller._simulator._challenge_snapshot
                )
                assert restored._simulator.rng.getstate() == controller._simulator.rng.getstate()
                return
    pytest.fail("No Challenge prompt was reached.")


def test_ended_runs_round_trip_too() -> None:
    controller = new_controller(1)
    rng = random.Random(1)
    while step(controller, rng):
        pass
    assert controller.state.phase in (
        FootballRunPhase.FIRED, FootballRunPhase.ELIMINATED, FootballRunPhase.CHAMPION,
    )
    _round_trip(controller)


# -- determinism ---------------------------------------------------------------------


def _signature(controller: FootballGameController) -> tuple:
    state = controller.state
    return (
        state.phase, state.human_decision, state.game_number, state.wins, state.losses,
        state.match.match_events if state.match is not None else None,
    )


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(24))
def test_restored_run_continues_identically_to_the_original(seed: int) -> None:
    """Play N steps, save, load into a new controller, and continue both alike."""
    controller = new_controller(seed)
    rng = random.Random(seed * 7919)
    for _ in range(rng.randrange(20, 160)):
        if not step(controller, rng):
            break
    data = json.loads(json.dumps(controller.to_save_data()))
    restored = FootballGameController.from_save_data(data)

    original_choices = random.Random(seed)
    restored_choices = random.Random(seed)
    start_game = controller.state.game_number
    reached_next_shop = False
    for _ in range(5000):
        assert _signature(restored) == _signature(controller)
        if _shop(controller) and controller.state.game_number > start_game:
            reached_next_shop = True
        more = step(controller, original_choices)
        assert step(restored, restored_choices) is more
        if not more or (reached_next_shop and not _shop(controller)):
            break
    assert restored.to_save_data() == controller.to_save_data()
    assert restored.state == controller.state


def _continues_identically(controller: FootballGameController, seed: int, steps: int = 400) -> None:
    restored = FootballGameController.from_save_data(json.loads(json.dumps(controller.to_save_data())))
    original_choices, restored_choices = random.Random(seed), random.Random(seed)
    for _ in range(steps):
        assert _signature(restored) == _signature(controller)
        more = step(controller, original_choices)
        assert step(restored, restored_choices) is more
        if not more:
            break
    assert restored.to_save_data() == controller.to_save_data()


def _perk_state_reached(controller: FootballGameController) -> str | None:
    """'bounty' when a team has Bounty Hunter AP on the way (paid after the game); 'last
    call' when Stubborn or Shapeshifter just looked back at an earlier drive."""
    from src.engine.football_enums import FootballPlayerPerkKind as K, FootballTeamSide
    from src.engine.football_perk_context import perk_history

    match = controller.state.match
    if not _match(controller) or match is None:
        return None
    if not match.match_events:
        return None
    history = perk_history(match)
    if any(history.bounty(side) for side in FootballTeamSide):
        return "bounty"
    if any(item.kind in (K.STUBBORN, K.SHAPESHIFTER) for item in match.match_events[-1].perk_activations):
        return "last call"
    return None


@pytest.mark.slow
def test_runs_continue_identically_while_perks_look_back_at_the_match() -> None:
    found: set[str] = set()
    for seed in range(20):
        controller = new_controller(seed)
        rng = random.Random(seed)
        while step(controller, rng):
            reached = _perk_state_reached(controller)
            if reached is not None and reached not in found:
                found.add(reached)
                _continues_identically(controller, seed)
                break
        if found == {"bounty", "last call"}:
            break
    assert found == {"bounty", "last call"}


@pytest.mark.slow
def test_a_run_with_a_two_perk_transfer_continues_identically() -> None:
    from src.engine.football_enums import FootballPosition, FootballTransferTier
    from src.engine.football_player_catalog import roll_transfer

    controller, rng = new_controller(1), random.Random(1)
    while not _shop(controller):
        assert step(controller, rng)
    player = roll_transfer(FootballPosition.QB, FootballTransferTier.VERY_RARE, random.Random(4))
    shop = controller._shop
    shop._roster = replace(shop.roster, players={**shop.roster.players, FootballPosition.QB: player})
    while not (_match(controller) and len(controller.state.match.match_events) > 15):
        assert step(controller, rng)
    assert _round_trip(controller).state.match.team_a.players[FootballPosition.QB].perks == player.perks
    _continues_identically(controller, seed=1)


@pytest.mark.slow
def test_restored_run_through_the_file_store_continues_identically(tmp_path: Path) -> None:
    controller = new_controller(5)
    rng = random.Random(5)
    while not (_match(controller) and len(controller.state.match.match_events) > 40):
        assert step(controller, rng)
    store = _store(tmp_path)
    store.save(controller)
    result = RunSaveStore(tmp_path).load()
    assert result.status is LoadStatus.OK
    restored = result.controller
    first, second = random.Random(99), random.Random(99)
    while step(controller, first):
        assert step(restored, second)
    assert not step(restored, second)
    assert restored.to_save_data() == controller.to_save_data()


@pytest.mark.slow
def test_a_shop_with_bye_week_pending_restores_pending_and_continues_identically() -> None:
    """Saved mid-shop after buying Bye Week (its own record): still pending, the rest of the visit and
    the skip continue alike."""
    controller = new_controller(0, FootballAIDifficulty.EASY)  # very weak here: no third loss
    rng = random.Random(0)
    while not (_shop(controller) and controller.state.game_number == 4):
        assert step(controller, rng)
    shop = controller._shop
    section = FootballShopSection.TEAM
    card = next(c for c in shop._catalogs[section] if c.card_id == "bye_week")
    shop._remaining_ap += 10  # placed directly: Bye Week is Very Rare (week 7 on)
    shop._team_offer_purchased.discard(card.card_id)
    shop._offers[section][0] = card
    controller.buy_shop_card(section, card.card_id)
    controller.move_to_next_day()
    assert controller.state.bye_week_pending and controller.state.shop.remaining_ap > 0

    restored = _round_trip(controller)
    assert restored.state.bye_week_pending and restored.state.skipped_games == ()
    skipped = restored.finish_shop()
    assert skipped.phase is FootballRunPhase.READY_FOR_NEXT_GAME and skipped.skipped_games == (4,)
    assert skipped.games_played == 3 and skipped.season_history[-1].outcome.value == "BYE"
    assert controller.finish_shop() == skipped
    assert not _round_trip(controller).state.bye_week_pending
    _continues_identically(controller, 0, steps=150)


# -- envelope ------------------------------------------------------------------------


def _saved_controller(steps: int = 30, seed: int = 3) -> FootballGameController:
    controller = new_controller(seed)
    rng = random.Random(seed)
    for _ in range(steps):
        step(controller, rng)
    return controller


def test_envelope_fields_and_readable_payload(tmp_path: Path) -> None:
    controller = _saved_controller()
    _store(tmp_path).save(controller)
    text = (tmp_path / RUN_FILE_NAME).read_text(encoding="utf-8")
    envelope = json.loads(text)
    assert list(envelope) == [
        "format", "schema_version", "game_version", "saved_at", "checksum", "payload",
    ]
    assert envelope["format"] == FORMAT
    assert envelope["schema_version"] == CURRENT_SCHEMA_VERSION
    assert envelope["game_version"] == "0.1.0"
    assert envelope["saved_at"] == "2026-11-23T18:04:05Z"
    assert envelope["checksum"] == payload_checksum(envelope["payload"])
    assert envelope["payload"]["run"] == json.loads(json.dumps(controller.to_save_data()))
    assert text.count("\n") > 100  # indented for reading
    assert str(tmp_path) not in text and os.path.expanduser("~") not in text


def test_checksum_detects_a_single_changed_byte(tmp_path: Path) -> None:
    _store(tmp_path).save(_saved_controller())
    data = bytearray((tmp_path / RUN_FILE_NAME).read_bytes())
    position = data.index(b'"wins": 0') + len(b'"wins": ')
    data[position] = ord("7")  # still valid JSON, but altered
    with pytest.raises(Exception, match="checksum"):
        decode_envelope(bytes(data))


def test_a_changed_byte_with_a_backup_restores_the_backup(tmp_path: Path) -> None:
    store = _store(tmp_path)
    controller = _saved_controller(20)
    store.save(controller)
    previous = controller.to_save_data()
    step(controller, random.Random(1))
    store.save(controller)
    path = tmp_path / RUN_FILE_NAME
    data = bytearray(path.read_bytes())
    data[data.index(b'"losses": ') + len(b'"losses": ')] = ord("2")
    path.write_bytes(bytes(data))

    result = _store(tmp_path).load()

    assert result.status is LoadStatus.RESTORED_FROM_BACKUP
    assert result.controller.to_save_data() == previous
    assert not path.exists()
    assert [moved.name for moved in result.moved_aside] == [
        "run.damaged-20261123T180405Z.json"
    ]


def test_truncated_file_falls_back_to_the_backup(tmp_path: Path) -> None:
    store = _store(tmp_path)
    controller = _saved_controller(20)
    store.save(controller)
    expected = controller.to_save_data()
    step(controller, random.Random(2))
    store.save(controller)
    path = tmp_path / RUN_FILE_NAME
    path.write_bytes(path.read_bytes()[:500])

    result = _store(tmp_path).load()

    assert result.status is LoadStatus.RESTORED_FROM_BACKUP
    assert result.message
    assert result.controller.to_save_data() == expected


def test_both_files_damaged_are_moved_aside_and_reported(tmp_path: Path) -> None:
    store = _store(tmp_path)
    controller = _saved_controller(20)
    store.save(controller)
    step(controller, random.Random(3))
    store.save(controller)
    (tmp_path / RUN_FILE_NAME).write_text("{not json", encoding="utf-8")
    (tmp_path / BACKUP_FILE_NAME).write_bytes(b"")

    result = _store(tmp_path).load()

    assert result.status is LoadStatus.DAMAGED and result.controller is None
    names = sorted(path.name for path in tmp_path.iterdir())
    assert names == [
        "run.backup.damaged-20261123T180405Z.json",
        "run.damaged-20261123T180405Z.json",
    ]
    assert (tmp_path / "run.damaged-20261123T180405Z.json").read_text() == "{not json"
    # A fresh run can save again afterwards.
    store.save(controller)
    assert (tmp_path / RUN_FILE_NAME).exists()


def test_missing_save_reports_none(tmp_path: Path) -> None:
    assert _store(tmp_path).load().status is LoadStatus.NONE
    assert load_run(tmp_path).status is LoadStatus.NONE


def test_save_rotates_the_previous_good_file_to_the_backup(tmp_path: Path) -> None:
    store = _store(tmp_path)
    controller = _saved_controller(10)
    store.save(controller)
    first = (tmp_path / RUN_FILE_NAME).read_bytes()
    step(controller, random.Random(4))
    store.save(controller)
    assert (tmp_path / BACKUP_FILE_NAME).read_bytes() == first
    assert decode_envelope((tmp_path / RUN_FILE_NAME).read_bytes())


def test_a_damaged_current_file_is_not_rotated_over_the_backup(tmp_path: Path) -> None:
    store = _store(tmp_path)
    controller = _saved_controller(10)
    store.save(controller)
    step(controller, random.Random(4))
    store.save(controller)
    good_backup = (tmp_path / BACKUP_FILE_NAME).read_bytes()
    (tmp_path / RUN_FILE_NAME).write_text("garbage", encoding="utf-8")
    _store(tmp_path).save(controller)
    assert (tmp_path / BACKUP_FILE_NAME).read_bytes() == good_backup


def test_delete_removes_the_save_and_its_backup(tmp_path: Path) -> None:
    controller = _saved_controller(10)
    save_run(controller, tmp_path)
    save_run(controller, tmp_path)
    assert (tmp_path / BACKUP_FILE_NAME).exists()
    delete_run(tmp_path)
    assert list(tmp_path.iterdir()) == []


@deep_run_group
@pytest.mark.slow
def test_save_is_well_under_fifty_milliseconds_late_in_a_match(tmp_path: Path) -> None:
    """Measured in CPU time (process_time), so parallel test workers sharing the
    cores can't make it flaky; the median of 10 saves keeps one hiccup out."""
    import time

    controller = FootballGameController.from_save_data(_deep_run_snapshots()["late match"])
    store = _store(tmp_path)
    durations = []
    for _ in range(10):
        started = time.process_time()
        store.save(controller)
        durations.append(time.process_time() - started)
    assert sorted(durations)[5] < 0.05


# -- atomic write --------------------------------------------------------------------


def test_failed_replace_leaves_the_save_and_backup_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _store(tmp_path)
    controller = _saved_controller(10)
    store.save(controller)
    step(controller, random.Random(5))
    store.save(controller)
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    step(controller, random.Random(6))

    def fail_replace(_source: object, _destination: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", fail_replace)
    with pytest.raises(OSError, match="disk full"):
        store.save(controller)
    monkeypatch.undo()

    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before


# -- migrations ----------------------------------------------------------------------


def _write_envelope(path: Path, payload: dict, version: int) -> None:
    envelope = json.loads(encode_envelope(payload, FIXED_TIME))
    envelope["schema_version"] = version
    path.write_text(json.dumps(envelope), encoding="utf-8")


def test_migration_template(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Template for future migrations: write an old-format save, load it upgraded.

    A real migration test should load a checked-in fixture saved by the old
    build instead of building the old payload by hand.
    """
    controller = _saved_controller(25)
    expected = json.loads(json.dumps(controller.to_save_data()))
    # A pretend next format that calls the run "season" today and "run" later.
    old_payload = {"season": expected}
    old = CURRENT_SCHEMA_VERSION

    monkeypatch.setitem(MIGRATIONS, old, lambda payload: {"run": payload.pop("season")})
    assert migrate_payload(old_payload, old, to_version=old + 1) == {"run": expected}
    assert old_payload == {"season": expected}


def test_every_playable_format_has_a_registered_step() -> None:
    assert set(MIGRATIONS) == set(range(OLDEST_PLAYABLE_VERSION, CURRENT_SCHEMA_VERSION))


# -- runs from before the new plays (plan step 24A) -------------------------------------


def _format_16_run() -> bytes:
    """A real run.json written by the last build with the old plays, mid-match in week 2."""
    return gzip.decompress((Path(__file__).parent / "fixtures" / "format_16_run.json.gz").read_bytes())


def test_a_run_with_the_old_plays_is_set_aside_whole_once(tmp_path: Path) -> None:
    old = _format_16_run()
    envelope = json.loads(old)
    assert envelope["schema_version"] == 16 and "toss_run" in json.dumps(envelope["payload"])
    (tmp_path / RUN_FILE_NAME).write_bytes(old)
    (tmp_path / BACKUP_FILE_NAME).write_bytes(old)
    others = {"profile.json": b"{\"a\": 1}", "settings.json": b"{}"}
    for name, data in others.items():
        (tmp_path / name).write_bytes(data)

    store = _store(tmp_path)
    result = store.load()

    assert result.status is LoadStatus.OLD_RULES and result.controller is None and not result.blocked
    assert len(result.moved_aside) == 2
    assert {path.name.split("-2")[0] for path in result.moved_aside} == {"run.old-rules", "run.backup.old-rules"}
    assert all(path.read_bytes() == old for path in result.moved_aside)
    assert not (tmp_path / RUN_FILE_NAME).exists() and not (tmp_path / BACKUP_FILE_NAME).exists()
    assert {name: (tmp_path / name).read_bytes() for name in others} == others
    # Once: the next launch finds no run. A new run saves, and never touches the old files.
    assert _store(tmp_path).load().status is LoadStatus.NONE
    controller = _saved_controller(10)
    for _ in range(3):
        store.save(controller)
    assert _store(tmp_path).load().status is LoadStatus.OK
    store.delete()
    assert all(path.read_bytes() == old for path in result.moved_aside)


def test_a_save_without_loading_first_never_overwrites_an_old_run(tmp_path: Path) -> None:
    old = _format_16_run()
    (tmp_path / RUN_FILE_NAME).write_bytes(old)
    store = _store(tmp_path)
    controller = _saved_controller(10)
    store.save(controller)
    store.save(controller)
    kept = [path for path in tmp_path.iterdir() if path.read_bytes() == old]
    assert [path.name.startswith("run.old-rules-") for path in kept] == [True]
    assert _store(tmp_path).load().status is LoadStatus.OK


def test_an_old_run_that_cannot_be_moved_blocks_saving(tmp_path: Path, monkeypatch) -> None:
    old = _format_16_run()
    (tmp_path / RUN_FILE_NAME).write_bytes(old)
    store = _store(tmp_path)
    monkeypatch.setattr(RunSaveStore, "_move_aside", lambda _self, path, _reason: path)
    assert store.load().blocked
    with pytest.raises(SaveBlocked):
        store.save(_saved_controller(10))
    assert (tmp_path / RUN_FILE_NAME).read_bytes() == old


# -- runs from before the player perks (plan step 25) -----------------------------------


@pytest.mark.parametrize("where", ("shop", "match"))
def test_a_run_with_the_old_players_is_set_aside_whole(tmp_path: Path, where: str) -> None:
    """A real run.json from before the 20 perks, in week 2: its players had other perks and
    stats, so it can't be converted fairly."""
    old = gzip.decompress((Path(__file__).parent / "fixtures" / f"format_17_{where}.json.gz").read_bytes())
    assert json.loads(old)["schema_version"] == 17 < OLDEST_PLAYABLE_VERSION
    (tmp_path / RUN_FILE_NAME).write_bytes(old)
    result = _store(tmp_path).load()
    assert result.status is LoadStatus.OLD_RULES and result.controller is None and not result.blocked
    assert [path.read_bytes() for path in result.moved_aside] == [old]
    assert not (tmp_path / RUN_FILE_NAME).exists()


# -- runs from before the four head coaches (plan step 26) --------------------------------


@pytest.mark.parametrize("where", ("shop", "match"))
def test_a_run_with_the_old_head_coaches_is_set_aside_whole(tmp_path: Path, where: str) -> None:
    """A real run.json from the build before, in week 2: its staff had other rules, and power
    bonuses that no longer exist, so it can't be converted fairly."""
    old = gzip.decompress((Path(__file__).parent / "fixtures" / f"format_19_{where}.json.gz").read_bytes())
    assert json.loads(old)["schema_version"] == 19 < OLDEST_PLAYABLE_VERSION == 20
    (tmp_path / RUN_FILE_NAME).write_bytes(old)
    result = _store(tmp_path).load()
    assert result.status is LoadStatus.OLD_RULES and result.controller is None and not result.blocked
    assert [path.read_bytes() for path in result.moved_aside] == [old]
    assert not (tmp_path / RUN_FILE_NAME).exists()


# -- runs from before the 16 head coaches (plan step 28) -----------------------------------


@pytest.mark.parametrize("where", ("staff", "shop", "match"))
def test_a_run_with_the_first_four_head_coaches_carries_on(tmp_path: Path, where: str) -> None:
    """Real saves from the build before: none of the first four coaches changed."""
    old = gzip.decompress((Path(__file__).parent / "fixtures" / f"format_20_{where}.json.gz").read_bytes())
    envelope = json.loads(old)
    assert envelope["schema_version"] == 20
    before = migrate_payload(envelope["payload"], 21)["run"]  # only format 22's own change
    (tmp_path / RUN_FILE_NAME).write_bytes(old)
    result = _store(tmp_path).load()
    assert result.status is LoadStatus.OK and not result.moved_aside
    run = json.loads(json.dumps(result.controller.to_save_data()))
    offer = result.controller.state.team_builder.coach_offer
    if where == "staff":  # nobody hired yet: three a side, the same three every time
        assert [len(offer.offense), len(offer.defense)] == [3, 3]
        again = migrate_payload(envelope["payload"], 20)["run"]
        assert FootballGameController.from_save_data(again).state.team_builder.coach_offer == offer
        before["builder"]["coach_offer"] = run["builder"]["coach_offer"]
    assert run == before
    rng = random.Random(1)
    for _ in range(12):
        assert step(result.controller, rng)


@pytest.mark.parametrize("where", ("shop", "match"))
def test_a_run_with_volatility_carries_on_with_big_play(tmp_path: Path, where: str) -> None:
    """Real saves from the build before: a permanent QB and a next-game safeties volatility
    upgrade bought, another on offer."""
    old = gzip.decompress((Path(__file__).parent / "fixtures" / f"format_21_{where}.json.gz").read_bytes())
    envelope = json.loads(old)
    assert envelope["schema_version"] == 21
    before = envelope["payload"]["run"]
    (tmp_path / RUN_FILE_NAME).write_bytes(old)
    result = _store(tmp_path).load()
    assert result.status is LoadStatus.OK and not result.moved_aside
    controller = result.controller
    run = json.loads(json.dumps(controller.to_save_data()))
    assert "volatil" not in json.dumps(run)
    for key in ("builder", "drafted_players", "opponent"):
        assert key not in before or key in run

    def players(value, found):
        """Every saved player in order, wherever they are."""
        if isinstance(value, dict):
            if "stamina" in value and "position" in value:
                found.append(value)
            for item in value.values():
                players(item, found)
        elif isinstance(value, list):
            for item in value:
                players(item, found)
        return found

    was, now = players(before, []), players(run, [])
    assert len(was) == len(now) > 8
    for one, other in zip(was, now):
        # The old average of 10% is the new 6%, and lower was better.
        assert other["big_play"] == pytest.approx(0.16 - one["volatility"])
        assert {key: one[key] for key in one if key != "volatility"} == {
            key: other[key] for key in other if key != "big_play"}
    shop = controller._shop
    assert [upgrade.stat.value for upgrade in shop.purchased_upgrades] == ["big_play", "big_play"]
    twin = FootballGameController.from_save_data(run)
    one, two = random.Random(3), random.Random(3)
    for _ in range(60):
        assert step(controller, one) == step(twin, two)
    assert controller.to_save_data() == twin.to_save_data()


@pytest.mark.parametrize("where", ("shop", "match"))
def test_an_open_shop_keeps_its_offers_and_gets_the_coach_slot_next_time(tmp_path: Path, where: str) -> None:
    """Real saves from the build before the assistant coach slot (plan step 29, part 2)."""
    old = gzip.decompress((Path(__file__).parent / "fixtures" / f"format_22_{where}.json.gz").read_bytes())
    envelope = json.loads(old)
    assert envelope["schema_version"] == 22 and '"coach_slot"' not in json.dumps(envelope["payload"])
    before = envelope["payload"]["run"]
    (tmp_path / RUN_FILE_NAME).write_bytes(old)
    result = _store(tmp_path).load()
    assert result.status is LoadStatus.OK and not result.moved_aside
    controller = result.controller
    run = json.loads(json.dumps(controller.to_save_data()))
    # Nothing but the flag is new, and it is off.
    assert run["shop"].pop("coach_slot") is False
    assert {key: value for key, value in run["shop"].items()} == before["shop"]
    assert not any(slot.coach_slot for section in controller._shop.state.sections for slot in section.slots)
    data = json.loads(json.dumps(controller.to_save_data()))
    twin, other = (FootballGameController.from_save_data(data) for _ in range(2))
    one, two = random.Random(3), random.Random(3)
    for _ in range(60):
        assert step(controller, one) == step(twin, two)
    assert controller.to_save_data() == twin.to_save_data()
    shop = other._shop
    if where == "shop":
        shop._remaining_ap = 9
        shop.move_to_next_day()
    else:
        shop.open_next_visit(shop.game_number + 1)
    first = shop.state.section(FootballShopSection.TEAM).slots[0]
    assert first.coach_slot and first.card.coach_upgrade_effect is not None


@pytest.mark.parametrize("where", ("shop", "match"))
def test_a_run_from_before_the_one_line_rules_loads_and_continues(tmp_path: Path, where: str) -> None:
    """Real saves from the build before plan step 31B, owning coaches whose rules changed. Every
    id is still good, so the format is the same and nothing in the file changes."""
    old = gzip.decompress((Path(__file__).parent / "fixtures" / f"format_23_{where}.json.gz").read_bytes())
    envelope = json.loads(old)
    assert envelope["schema_version"] == 23 == CURRENT_SCHEMA_VERSION
    (tmp_path / RUN_FILE_NAME).write_bytes(old)
    result = _store(tmp_path).load()
    assert result.status is LoadStatus.OK and not result.moved_aside
    controller = result.controller
    assert json.loads(json.dumps(controller.to_save_data())) == envelope["payload"]["run"]
    owned = {card.card_id: card for card in controller.state.shop.owned_coach_upgrades}
    assert {"two_minute_drill", "run_blitz", "bend_dont_break", "air_show", "empty_hands"} <= set(owned)
    assert owned["two_minute_drill"].coach_upgrade_effect.magnitude == 3  # today's rule
    twin = FootballGameController.from_save_data(json.loads(json.dumps(controller.to_save_data())))
    one, two = random.Random(3), random.Random(3)
    for _ in range(60):
        assert step(controller, one) == step(twin, two)
    assert controller.to_save_data() == twin.to_save_data()


def _mid_match_controller() -> FootballGameController:
    for seed in range(40):
        controller = new_controller(seed)
        rng = random.Random(seed)
        while step(controller, rng):
            if _match(controller) and controller._simulator._challenge_snapshot is not None:
                return controller
    raise AssertionError("No mid-match state with a Challenge snapshot was reached.")


DEEP_RUN_SEED = 0

# Points of the one deep Easy run that the playoff, migration, and timing tests use.
DEEP_RUN_POINTS = {
    "late match": lambda state: state.phase is FootballRunPhase.MATCH
    and state.game_number >= 9 and state.match.period >= 2,
    "bracket": lambda state: state.playoffs is not None
    and state.phase is FootballRunPhase.READY_FOR_NEXT_GAME and state.game_number == 10,
    "quarterfinal shop": lambda state: state.playoffs is not None
    and state.phase is FootballRunPhase.PRE_MATCH_SHOP and state.game_number == 11,
    "semifinal match": lambda state: state.playoffs is not None
    and state.phase is FootballRunPhase.MATCH and state.game_number == 12
    and len(state.match.match_events) > 20,
}


def _deep_run_start() -> FootballGameController:
    """An Easy run whose drafted players all get +40 power before the first shop, so
    that random choices win it. The boost is part of the run's own state and its saves."""
    controller = new_controller(DEEP_RUN_SEED, FootballAIDifficulty.EASY)
    rng = random.Random(DEEP_RUN_SEED)
    while controller.state.human_decision is not FootballHumanDecision.SHOP:
        assert step(controller, rng)
    roster = controller._shop._roster
    controller._shop._roster = replace(roster, players={
        position: replace(player, power=player.power + 40) for position, player in roster.players.items()})
    return controller


def _deep_run(point: str) -> FootballGameController:
    """The live controller where the seeded Easy run (weak rivals) first reaches ``point``.

    One run takes about 1.5 s to win the title, where searching seeded runs at
    normal strength took about 35 s. Replaying it keeps the original controller
    live, so restored runs are compared with a run that was never saved.
    """
    controller = _deep_run_start()
    rng = random.Random(DEEP_RUN_SEED)
    predicate = DEEP_RUN_POINTS[point]
    while not predicate(controller.state):
        if not step(controller, rng):
            pytest.fail(f"The deep run never reached {point!r}.")
    return controller


_DEEP_RUN_CACHE: dict[str, dict] = {}


def _deep_run_snapshots() -> dict[str, dict]:
    """Save data at every point of the deep run, from one pass (cached per worker)."""
    if not _DEEP_RUN_CACHE:
        controller = _deep_run_start()
        rng = random.Random(DEEP_RUN_SEED)
        while True:
            for name, predicate in DEEP_RUN_POINTS.items():
                if name not in _DEEP_RUN_CACHE and predicate(controller.state):
                    _DEEP_RUN_CACHE[name] = json.loads(json.dumps(controller.to_save_data()))
            if len(_DEEP_RUN_CACHE) == len(DEEP_RUN_POINTS) or not step(controller, rng):
                break
        assert set(_DEEP_RUN_CACHE) == set(DEEP_RUN_POINTS)
    return copy.deepcopy(_DEEP_RUN_CACHE)


@pytest.mark.slow
@deep_run_group
def test_a_run_in_the_playoffs_without_a_bracket_is_unsupported() -> None:
    data = _deep_run_snapshots()["quarterfinal shop"]
    data["playoffs"] = None
    with pytest.raises(UnsupportedSave, match="bracket"):
        FootballGameController.from_save_data(data)


@pytest.mark.slow
@pytest.mark.parametrize("where", ("bracket", "quarterfinal shop", "semifinal match"))
def test_runs_continue_identically_from_the_playoffs(where: str) -> None:
    controller = _deep_run(where)
    _round_trip(controller)
    _continues_identically(controller, DEEP_RUN_SEED, steps=3000)


def test_migrations_apply_in_order_without_changing_the_input() -> None:
    steps = {
        0: lambda payload: {**payload, "log": payload["log"] + ["0->1"]},
        1: lambda payload: {**payload, "log": payload["log"] + ["1->2"]},
    }
    original = {"log": []}
    assert migrate_payload(original, 0, to_version=2, migrations=steps) == {
        "log": ["0->1", "1->2"]
    }
    assert original == {"log": []}
    with pytest.raises(UnsupportedSave, match="too old"):
        migrate_payload(original, 0, to_version=3, migrations=steps)


def test_newer_schema_version_is_reported_and_never_overwritten(tmp_path: Path) -> None:
    controller = _saved_controller(10)
    path = tmp_path / RUN_FILE_NAME
    _write_envelope(path, {"run": controller.to_save_data()}, CURRENT_SCHEMA_VERSION + 1)
    original = path.read_bytes()

    store = _store(tmp_path)
    result = store.load()

    assert result.status is LoadStatus.UNSUPPORTED_VERSION and result.blocked
    assert "newer version" in result.message
    with pytest.raises(SaveBlocked):
        store.save(controller)
    # A store that never loaded it refuses as well.
    with pytest.raises(SaveBlocked):
        _store(tmp_path).save(controller)
    assert path.read_bytes() == original
    assert not (tmp_path / BACKUP_FILE_NAME).exists()

    moved = store.abandon()
    assert [item.name for item in moved] == ["run.abandoned-20261123T180405Z.json"]
    assert moved[0].read_bytes() == original
    store.save(controller)
    assert path.exists()


def test_unknown_card_id_is_an_unsupported_save(tmp_path: Path) -> None:
    controller = _saved_controller(30)
    payload = {"run": json.loads(json.dumps(controller.to_save_data()))}
    payload["run"]["shop"]["offensive_deck"][0][1] = "mystery_play"
    _write_envelope(tmp_path / RUN_FILE_NAME, payload, CURRENT_SCHEMA_VERSION)
    with pytest.raises(UnsupportedSave, match="mystery_play"):
        FootballGameController.from_save_data(payload["run"])

    store = _store(tmp_path)
    result = store.load()

    assert result.status is LoadStatus.UNSUPPORTED and result.blocked
    assert "mystery_play" in result.message
    with pytest.raises(SaveBlocked):
        store.save(controller)


@pytest.mark.parametrize(
    ("path", "value", "fragment"),
    [
        (("builder", "selected_coach_pair"), ["no_such_coach", "same_call"], "Unknown coach"),
        (("phase",), "season_ten", "run phase"),
        (("shop", "owned_coach_upgrades"), ["retired-upgrade"], "team card"),
        (("builder", "rng"), [3, [1, 2], None], "draft RNG"),
    ],
)
def test_unknown_ids_and_bad_shapes_raise_unsupported_save(path, value, fragment) -> None:
    data = json.loads(json.dumps(_saved_controller(30).to_save_data()))
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(UnsupportedSave, match=fragment):
        FootballGameController.from_save_data(data)


def test_canonical_checksum_ignores_formatting() -> None:
    payload = {"b": [1, 2], "a": {"z": 1.5, "y": "é"}}
    assert canonical_json(payload) == '{"a":{"y":"é","z":1.5},"b":[1,2]}'.encode()


def test_persistence_package_does_not_import_pygame() -> None:
    import subprocess
    import sys

    code = (
        "import sys; import src.persistence, src.persistence.run_save, src.profile; "
        "print('pygame' in sys.modules)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True,
        cwd=Path(__file__).resolve().parents[1],
    )
    assert result.stdout.strip() == "False"
