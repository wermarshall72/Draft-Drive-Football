"""Step-by-step upgrades of older run-save payloads.

Each entry in ``MIGRATIONS`` upgrades a payload from ``schema_version`` N to
N + 1 and works only on plain dicts (never on engine objects, which change
over time). To change the save format:

1. Bump ``CURRENT_SCHEMA_VERSION``.
2. Register ``MIGRATIONS[old] = _migrate_old_to_new`` that rewrites the old
   payload into the new shape (e.g. map a retired card ID to its replacement).
3. Add a fixture-based test next to ``test_migration_template`` in
   ``tests/test_run_save.py``.

A migration may raise ``UnsupportedSave`` when an old save cannot be carried
forward; the player is then offered to abandon it.
"""

from __future__ import annotations

import copy
import random
from collections.abc import Callable, MutableMapping
from typing import Any

from src.engine.save_data import UnsupportedSave

CURRENT_SCHEMA_VERSION = 11

Migration = Callable[[dict[str, Any]], dict[str, Any]]


def _opening_possession(match: dict[str, Any]) -> str:
    """The opening receiver: the first event's possession (the opening drive's offense)."""
    events = match.get("match_events")
    if isinstance(events, list) and events and isinstance(events[0], dict):
        possession = events[0].get("possession")
        if isinstance(possession, str):
            return possession
    possession = match.get("possession")
    return possession if isinstance(possession, str) else "team_a"


def _migrate_1_to_2(payload: dict[str, Any]) -> dict[str, Any]:
    """Player perks became active (version 2).

    Match states gain ``opening_possession`` (the team that received the opening
    kickoff and so kicks to start period 2). Events and play results gain
    ``perk_activations``, which is omitted while empty, so old histories need no
    change: they simply recorded no activations.
    """
    run = payload.get("run")
    simulator = run.get("simulator") if isinstance(run, dict) else None
    if not isinstance(simulator, dict):
        return payload
    state = simulator.get("state")
    if isinstance(state, dict):
        state.setdefault("opening_possession", _opening_possession(state))
        snapshot = simulator.get("challenge_snapshot")
        if isinstance(snapshot, dict):
            # A snapshot may store only its history length; its opening receiver
            # is the live match's.
            snapshot.setdefault("opening_possession", state["opening_possession"])
    return payload


def _migrate_2_to_3(payload: dict[str, Any]) -> dict[str, Any]:
    """Playoff games arrived (version 3).

    Runs gain ``playoffs`` (the bracket, null until the regular season ends).
    The old ended ``playoffs`` phase, reached by finishing or skipping game 10,
    becomes ``ready_for_next_game`` at game 10; loading seeds its bracket.
    """
    run = payload.get("run")
    if not isinstance(run, dict):
        return payload
    run.setdefault("playoffs", None)
    if run.get("phase") == "playoffs":
        run["phase"] = "ready_for_next_game"
    return payload


# Version 4 tables. They are frozen copies of catalog ids and names (never
# looked up in the live catalog) so this step keeps working as the game changes.
# Runs saved before AI teams existed get this fixed draw: 20 teams, skipping one
# named like the human team (the 21st is the spare).
_V4_LEGACY_RUN_TEAMS: tuple[tuple[str, str], ...] = (
    ("wildcats", "Wildcats"), ("hawks", "Hawks"), ("tigers", "Tigers"),
    ("falcons", "Falcons"), ("cougars", "Cougars"), ("sharks", "Sharks"),
    ("knights", "Knights"), ("panthers", "Panthers"), ("embers", "Embers"),
    ("griffins", "Griffins"), ("hornets", "Hornets"), ("foxes", "Foxes"),
    ("dragons", "Dragons"), ("stallions", "Stallions"), ("typhoons", "Typhoons"),
    ("wolves", "Wolves"), ("cardinals", "Cardinals"), ("otters", "Otters"),
    ("pioneers", "Pioneers"), ("vipers", "Vipers"), ("kestrels", "Kestrels"),
)
# Each old placeholder playoff name becomes a catalog team; the spare replaces
# one that is named like the human team.
_V4_PLACEHOLDER_TEAMS: dict[str, tuple[str, str]] = {
    "Ridgeline": ("bighorns", "Bighorns"),
    "Harbor City": ("navigators", "Navigators"),
    "Prairie State": ("bison", "Bison"),
    "Iron Valley": ("anvils", "Anvils"),
    "Lakeshore": ("herons", "Herons"),
    "Red Mesa": ("scorpions", "Scorpions"),
    "Pine Hollow": ("lumberjacks", "Lumberjacks"),
    "Summit Tech": ("yetis", "Yetis"),
    "Bayou A&M": ("crocodiles", "Crocodiles"),
    "Granite Falls": ("golems", "Golems"),
    "Coastal State": ("ospreys", "Ospreys"),
    "Northfield": ("blizzards", "Blizzards"),
}
_V4_PLACEHOLDER_SPARE = ("comets", "Comets")


def _rename_team_b(match: Any, new_name: str) -> None:
    """Give a saved match's AI roster (team, players, special teams) its new name."""
    roster = match.get("team_b") if isinstance(match, dict) else None
    if not isinstance(roster, dict):
        return
    old_name = roster.get("team_name")
    if not isinstance(old_name, str) or old_name == new_name:
        return
    roster["team_name"] = new_name

    def renamed(value: Any) -> Any:
        if isinstance(value, str) and value.startswith(f"{old_name} "):
            return f"{new_name} {value[len(old_name) + 1:]}"
        return value

    roster["special_teams"] = renamed(roster.get("special_teams"))
    for player in roster.get("players") or ():
        if isinstance(player, dict):
            player["name"] = renamed(player.get("name"))


def _migrate_3_to_4(payload: dict[str, Any]) -> dict[str, Any]:
    """AI opponents gained catalog identities (version 4).

    Runs drop ``opponent_name`` and gain ``ai_teams`` (ten scheduled rivals,
    then ten playoff reserves); older runs get a fixed draw. A bracket's
    placeholder names become catalog ids (``team_ids``, None at the human seed)
    plus ``human_name``. A match in progress renames its AI roster to the
    current opponent.
    """
    run = payload.get("run")
    if not isinstance(run, dict) or "ai_teams" in run:
        # Already in the version 4 shape (only possible for a hand-built payload).
        return payload
    builder = run.get("builder")
    human = builder.get("team_name") if isinstance(builder, dict) else None
    if not isinstance(human, str) or not human.strip():
        raise UnsupportedSave("The saved run has no team name.")
    folded = human.strip().casefold()
    run.pop("opponent_name", None)
    schedule = [team for team in _V4_LEGACY_RUN_TEAMS if team[1].casefold() != folded][:20]
    run["ai_teams"] = [team_id for team_id, _name in schedule]
    current_name = None
    game_number = run.get("game_number")
    if isinstance(game_number, int) and 1 <= game_number <= 10:
        current_name = schedule[game_number - 1][1]

    bracket = run.get("playoffs")
    if isinstance(bracket, dict):
        names = bracket.pop("teams", None)
        human_seed = bracket.get("human_seed")
        if not isinstance(names, list) or not isinstance(human_seed, int) or not (
            1 <= human_seed <= len(names)
        ):
            raise UnsupportedSave("The saved playoff bracket is malformed.")
        bracket["human_name"] = names[human_seed - 1]
        teams: list[tuple[str, str] | None] = []
        for seed, name in enumerate(names, start=1):
            if seed == human_seed:
                teams.append(None)
                continue
            if name not in _V4_PLACEHOLDER_TEAMS:
                raise UnsupportedSave(f"Unknown playoff team: {name!r}.")
            team = _V4_PLACEHOLDER_TEAMS[name]
            teams.append(_V4_PLACEHOLDER_SPARE if team[1].casefold() == folded else team)
        bracket["team_ids"] = [team[0] if team is not None else None for team in teams]
        if isinstance(game_number, int) and game_number > 10:
            for game in bracket.get("games") or ():
                if (
                    isinstance(game, dict) and game.get("round") == game_number - 10
                    and human_seed in (game.get("high_seed"), game.get("low_seed"))
                ):
                    other = game["low_seed"] if game["high_seed"] == human_seed else game["high_seed"]
                    if isinstance(other, int) and 1 <= other <= len(teams) and teams[other - 1]:
                        current_name = teams[other - 1][1]

    simulator = run.get("simulator")
    if isinstance(simulator, dict) and current_name is not None:
        _rename_team_b(simulator.get("state"), current_name)
        _rename_team_b(simulator.get("challenge_snapshot"), current_name)
    return payload


# Version 5 player-type base stats (power, volatility %, stamina %), frozen here
# so this step never changes if the catalog is retuned later.
_V5_BASE_STATS: dict[str, tuple[int, int, int]] = {
    "qb_rb_mesh_reader": (52, 9, 56),
    "qb_rb_option_ledger": (51, 8, 55),
    "qb_wr_boundary_captain": (52, 10, 60),
    "qb_wr_vertical_architect": (58, 14, 48),
    "qb_oline_pocket_anchor": (53, 7, 52),
    "qb_oline_silent_count": (52, 7, 54),
    "rb_qb_checkdown_back": (50, 8, 58),
    "rb_qb_option_keeper": (53, 11, 54),
    "rb_wr_orbit_runner": (57, 15, 52),
    "rb_wr_slot_outlet": (50, 8, 56),
    "rb_oline_gap_runner": (59, 14, 44),
    "rb_oline_pull_guard_back": (55, 10, 52),
    "wr_qb_route_technician": (51, 7, 55),
    "wr_qb_vertical_threat": (58, 15, 48),
    "wr_rb_screen_outlet": (52, 8, 56),
    "wr_rb_motion_receiver": (54, 10, 55),
    "wr_oline_boundary_route": (56, 12, 50),
    "wr_oline_release_specialist": (53, 9, 57),
    "oline_qb_pass_set_guard": (52, 7, 55),
    "oline_qb_pocket_tempo": (51, 8, 58),
    "oline_rb_drive_blocker": (54, 10, 60),
    "oline_rb_pull_guard": (58, 13, 48),
    "oline_wr_screen_setter": (52, 9, 55),
    "oline_wr_space_creator": (55, 11, 52),
    "dline_lb_a_gap_plug": (57, 9, 46),
    "dline_lb_edge_setter": (55, 10, 54),
    "dline_cb_contain_end": (52, 7, 55),
    "dline_cb_rush_contain": (54, 11, 54),
    "dline_s_interior_rusher": (58, 13, 46),
    "dline_s_stunt_tackle": (56, 14, 50),
    "lb_dline_front_fit_back": (54, 10, 56),
    "lb_dline_run_fit_captain": (54, 9, 54),
    "lb_cb_nickel_rover": (51, 8, 58),
    "lb_cb_hook_curl_reader": (50, 7, 56),
    "lb_s_robber_backer": (53, 11, 56),
    "lb_s_green_dog_blitzer": (58, 15, 50),
    "cb_dline_edge_corner": (52, 8, 56),
    "cb_dline_force_corner": (55, 10, 52),
    "cb_lb_nickel_matcher": (53, 9, 55),
    "cb_lb_underneath_bracket": (51, 7, 54),
    "cb_s_deep_half_corner": (54, 8, 50),
    "cb_s_trail_corner": (57, 15, 50),
    "s_dline_post_safety": (51, 7, 55),
    "s_dline_blitz_safety": (58, 14, 48),
    "s_lb_box_safety": (57, 11, 50),
    "s_lb_robber_safety": (54, 12, 52),
    "s_cb_boundary_safety": (52, 9, 58),
    "s_cb_range_safety": (53, 8, 54),
    "basic_qb": (46, 12, 45),
    "basic_rb": (46, 12, 45),
    "basic_wr": (46, 12, 45),
    "basic_o_line": (46, 12, 45),
    "basic_d_line": (46, 12, 45),
    "basic_linebackers": (46, 12, 45),
    "basic_cornerbacks": (46, 12, 45),
    "basic_safeties": (46, 12, 45),
}


def _migrate_4_to_5(payload: dict[str, Any]) -> dict[str, Any]:
    """Player types gained their own base stats (version 5).

    A mid-draft offer was a list of player type ids; each becomes a prospect
    entry with that type's version 5 base stats and no spread, in the same order
    (so an old offer keeps its Basic in the last slot). Drafted players already
    store their stats and keep them (old runs keep 50 / 10% / 50%).
    """
    run = payload.get("run")
    builder = run.get("builder") if isinstance(run, dict) else None
    offer = builder.get("current_offer") if isinstance(builder, dict) else None
    if not isinstance(offer, list):
        return payload  # the coach offer ("coach_offer") or no run
    entries = []
    for item in offer:
        if isinstance(item, dict):
            entries.append(item)  # already in the version 5 shape
            continue
        if item not in _V5_BASE_STATS:
            raise UnsupportedSave(f"Unknown player type in the saved draft offer: {item!r}.")
        power, volatility, stamina = _V5_BASE_STATS[item]
        entries.append({
            "type_id": item, "power": float(power),
            "volatility": volatility / 100, "stamina": stamina / 100,
        })
    builder["current_offer"] = entries
    return payload


def _migrate_5_to_6(payload: dict[str, Any]) -> dict[str, Any]:
    """Early kicks (version 6): a match event may record ``kick_down``.

    The key marks a punt or field goal kicked on downs 1-3 from the KICK menu
    and is omitted otherwise; no version 5 save had one, so old histories are
    unchanged.
    """
    return payload


# Version 7 play-family rebalance: each retired play converts to the card of the
# family that now owns its contributor pair (docs/play-rebalance-proposal.md §7).
_V7_RETIRED_PLAYS = {
    "short_pass": "toss_run",
    "quick_out": "bubble_screen",
    "slot_slant": "wr_screen",
    "stick_concept": "tunnel_screen",
    "rb_angle": "rb_screen",
    "quick_hitch": "delay_screen",
    "medium_pass": "read_option",
    "dig_route": "zone_read",
    "deep_dig": "speed_option",
    "curl_comeback": "qb_keeper_pa",
    "seam_pass": "bootleg_keeper",
    "crossing_route": "speed_option",
}


def _v7_play(card_id: Any) -> Any:
    return _V7_RETIRED_PLAYS.get(card_id, card_id) if isinstance(card_id, str) else card_id


def _v7_shop_card(card_id: Any) -> Any:
    if isinstance(card_id, str) and card_id.startswith("play:"):
        return "play:" + _v7_play(card_id[len("play:"):])
    return card_id


def _v7_offense_deck(deck: Any) -> None:
    """Rewrite the card ids of an offensive deck's owned copies (copy ids stay)."""
    owned = deck.get("owned") if isinstance(deck, dict) else deck
    if not isinstance(owned, list):
        return
    for copy in owned:
        if isinstance(copy, list) and len(copy) == 2:
            copy[1] = _v7_play(copy[1])


def _v7_match(state: Any) -> None:
    if not isinstance(state, dict):
        return
    for name in ("team_a_offense_deck", "team_b_offense_deck"):
        _v7_offense_deck(state.get(name))
    events = state.get("match_events")
    if not isinstance(events, list):
        return  # a Challenge snapshot may store only a history prefix
    for event in events:
        if not isinstance(event, dict):
            continue
        action = event.get("action")
        if isinstance(action, list) and len(action) == 2 and action[0] == "play":
            action[1] = _v7_play(action[1])
            event["card_id"] = _v7_play(event.get("card_id"))
        result = event.get("play_result")
        if isinstance(result, dict):
            result["offensive_play"] = _v7_play(result.get("offensive_play"))


def _migrate_6_to_7(payload: dict[str, Any]) -> dict[str, Any]:
    """The play-family rebalance (version 7): retired play ids become new ones.

    Offensive decks (the shop's and both match offenses', the Challenge snapshot
    included), shop offers and purchase records, and match events (the play
    action, its card id, and the play result) are rewritten. Copy ids, scheme ids,
    hands, and piles are unchanged, so every deck stays consistent.
    """
    run = payload.get("run")
    if not isinstance(run, dict):
        return payload
    shop = run.get("shop")
    if isinstance(shop, dict):
        _v7_offense_deck(shop.get("offensive_deck"))
        offers = shop.get("offers")
        if isinstance(offers, dict):
            for section, cards in offers.items():
                if isinstance(cards, list):
                    offers[section] = [_v7_shop_card(card) for card in cards]
        purchased = shop.get("purchased")
        if isinstance(purchased, list):
            for entry in purchased:
                if isinstance(entry, list) and len(entry) == 2:
                    entry[1] = _v7_shop_card(entry[1])
            unique = []
            for entry in purchased:
                if entry not in unique:
                    unique.append(entry)
            shop["purchased"] = unique
        today = shop.get("purchased_play_schemes_today")
        if isinstance(today, list):
            shop["purchased_play_schemes_today"] = sorted({_v7_shop_card(card) for card in today})
    simulator = run.get("simulator")
    if isinstance(simulator, dict):
        _v7_match(simulator.get("state"))
        _v7_match(simulator.get("challenge_snapshot"))
    return payload


def _migrate_7_to_8(payload: dict[str, Any]) -> dict[str, Any]:
    """Transfers (version 8, docs/transfers-proposal.md §9).

    A player may record ``transfer`` ("rare" or "very_rare") and use one of the
    eight transfer-only type ids; the shop records ``transfer_offer_stats`` for
    visible Transfer offers; match events may carry the eight new perk kinds. All
    are new and optional, and no version 7 save had any, so nothing changes.
    """
    return payload


def _migrate_8_to_9(payload: dict[str, Any]) -> dict[str, Any]:
    """AI shopping (version 9, docs/ai-shopping-proposal.md §7).

    The run records ``rival_builder`` (1: rivals built from a simulated shopping
    history). Nothing else is stored: a match in progress keeps the rival it
    already has, and later rivals are built the new way.
    """
    run = payload.get("run")
    if isinstance(run, dict):
        run["rival_builder"] = 1
    return payload


def _migrate_9_to_10(payload: dict[str, Any]) -> dict[str, Any]:
    """The rival learns your habits (version 10, docs/strategy-proposal.md §14).

    A snap event may now carry ``defense_reset`` (the call a Hard rival switched to
    after that snap's first down). Older events never have one, so nothing is
    rewritten; habits are rebuilt from the events already saved.
    """
    return payload


# Mirrors ``TOSS_RNG_SALT`` and ``OVERTIME_PERIOD_SECONDS`` in
# football_simulator.py; kept literal so this step never changes with the engine.
_V11_TOSS_RNG_SALT = 0xC014
_V11_OVERTIME_CLOCK = 240


def _migrate_10_to_11(payload: dict[str, Any]) -> dict[str, Any]:
    """Coin toss and college overtime (version 11, plan step 15).

    The simulator gains ``toss_rng`` (the coin's own stream, seeded from the
    match seed like a new match's). Toss events (``toss_result``,
    ``toss_winner``) are new and optional. A match in regulation keeps its
    ``opening_possession``: its toss already happened. A match saved during the
    old sudden-death overtime starts a fresh college overtime: round 1 (period
    3) with the overtime toss pending, the score unchanged (it was tied), any
    pending Challenge dropped.
    """
    run = payload.get("run")
    simulator = run.get("simulator") if isinstance(run, dict) else None
    if not isinstance(simulator, dict):
        return payload
    state = simulator.get("state")
    if not isinstance(state, dict):
        raise UnsupportedSave("A saved match has no state.")
    seed = state.get("random_seed")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise UnsupportedSave("A saved match has no random seed.")
    if "toss_rng" not in simulator:
        version, internal, gauss_next = random.Random(seed ^ _V11_TOSS_RNG_SALT).getstate()
        simulator["toss_rng"] = [version, list(internal), gauss_next]
    period = state.get("period")
    events = state.get("match_events")
    # (Only a newer payload run through this step again can hold an overtime toss.)
    tossed = isinstance(events, list) and any(
        isinstance(event, dict) and isinstance(event.get("action"), list)
        and event["action"][:1] == ["toss"] and event.get("period", 1) >= 3
        for event in events
    )
    if (
        state.get("status") == "in_progress"
        and isinstance(period, int)
        and not isinstance(period, bool)
        and period >= 3
        and not tossed
    ):
        state.update({
            "period": 3,
            "game_clock_seconds": _V11_OVERTIME_CLOCK,
            "possession": "team_a",
            "down": 1,
            "yards_to_go": 10.0,
            "offense_field_position": 75.0,
            "awaited_action": "coin_toss",
            "current_drive_defensive_scheme": None,
            "conversion_team": None,
        })
        simulator["challenge_snapshot"] = None
        simulator["challenge_play_copy_id"] = None
        run["challenge_prompt"] = False
    return payload


# schema_version N -> function returning the payload at N + 1.
MIGRATIONS: MutableMapping[int, Migration] = {
    1: _migrate_1_to_2, 2: _migrate_2_to_3, 3: _migrate_3_to_4, 4: _migrate_4_to_5,
    5: _migrate_5_to_6, 6: _migrate_6_to_7, 7: _migrate_7_to_8,
    8: _migrate_8_to_9, 9: _migrate_9_to_10, 10: _migrate_10_to_11,
}


class NewerSaveVersion(UnsupportedSave):
    """The save was written by a newer build (for example via Steam Cloud)."""


def migrate_payload(
    payload: dict[str, Any],
    from_version: int,
    *,
    to_version: int = CURRENT_SCHEMA_VERSION,
    migrations: MutableMapping[int, Migration] | None = None,
) -> dict[str, Any]:
    """Upgrade ``payload`` to ``to_version``; the input is never modified."""
    registry = MIGRATIONS if migrations is None else migrations
    if isinstance(from_version, bool) or not isinstance(from_version, int):
        raise UnsupportedSave("The save has no valid schema version.")
    if from_version > to_version:
        raise NewerSaveVersion(
            f"Saved by a newer version of the game (save format {from_version}, "
            f"this build reads up to {to_version})."
        )
    upgraded = copy.deepcopy(payload) if from_version < to_version else payload
    for version in range(from_version, to_version):
        step = registry.get(version)
        if step is None:
            raise UnsupportedSave(
                f"Save format {from_version} is too old to upgrade (no step from {version})."
            )
        upgraded = step(upgraded)
        if not isinstance(upgraded, dict):
            raise UnsupportedSave(f"Upgrading save format {version} failed.")
    return upgraded
