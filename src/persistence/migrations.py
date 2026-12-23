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

CURRENT_SCHEMA_VERSION = 16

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
    for card in owned:
        if isinstance(card, list) and len(card) == 2:
            card[1] = _v7_play(card[1])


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


# The seven perk kinds plan step 22C removed, and the new default names of the
# player types (same ids) that carried them; literal so this step never changes.
_V12_REMOVED_PERKS = frozenset((
    "silent_count", "shot_setup", "keep_read", "hot_route", "hold_the_front",
    "bait_and_jump", "force_and_fold",
))
_V12_RENAMED_TYPES = {
    "qb_oline_silent_count": ("Silent-Count Caller", "Clutch Passer"),
    "qb_wr_vertical_architect": ("Vertical Architect", "Slow Starter"),
    "rb_qb_option_keeper": ("Toss Keeper", "Momentum Back"),
    "wr_qb_route_technician": ("Route Technician", "Decoy Receiver"),
    "dline_lb_a_gap_plug": ("A-Gap Plug", "Sprint Rusher"),
    "cb_s_trail_corner": ("Trail Corner", "Captain Corner"),
    "cb_dline_force_corner": ("Force Corner", "Coaching Corner"),
}


def _v12_activations(container: Any) -> None:
    activations = container.get("perk_activations") if isinstance(container, dict) else None
    if isinstance(activations, list):
        kept = [
            item for item in activations
            if not (isinstance(item, list) and item and item[0] in _V12_REMOVED_PERKS)
        ]
        if kept:
            container["perk_activations"] = kept
        else:
            del container["perk_activations"]  # saved only while non-empty


def _v12_rename(value: Any) -> None:
    """Every saved player (rosters, drafted players, prospects) of a renamed type
    whose name is still its type's old default ('Route Technician', or a rival's
    'Embers Route Technician') takes the new default."""
    if isinstance(value, list):
        for item in value:
            _v12_rename(item)
        return
    if not isinstance(value, dict):
        return
    renamed = _V12_RENAMED_TYPES.get(value.get("player_type_id"))
    name = value.get("name")
    if renamed is not None and isinstance(name, str):
        old, new = renamed
        if name == old:
            value["name"] = new
        elif name.endswith(f" {old}"):
            value["name"] = name[: -len(old)] + new
    for item in value.values():
        _v12_rename(item)


def _migrate_11_to_12(payload: dict[str, Any]) -> dict[str, Any]:
    """Seven player perks replaced (version 12, plan step 22C).

    The seven player types keep their ids, so a saved player simply carries the
    new perk. Saved match events (the live match and the Challenge snapshot) drop
    activations of the removed perk kinds: nothing reads them any more (their
    limits and charges are gone), and the new perks read only the clock, energy,
    and first downs, all rebuilt from the events. Players still named after their
    type's old name get the new one.
    """
    run = payload.get("run")
    if not isinstance(run, dict):
        return payload
    simulator = run.get("simulator")
    if isinstance(simulator, dict):
        for key in ("state", "challenge_snapshot"):
            match = simulator.get(key)
            events = match.get("match_events") if isinstance(match, dict) else None
            if not isinstance(events, list):
                continue
            for event in events:
                _v12_activations(event)
                if isinstance(event, dict):
                    _v12_activations(event.get("play_result"))
    _v12_rename(run)
    return payload


# The two coach upgrades plan step 22F removed; literal so this step never changes.
_V13_REMOVED_COACH_UPGRADES = frozenset(("huddle_up", "pattern_match"))


def _v13_drop_ids(container: Any, key: str) -> None:
    values = container.get(key) if isinstance(container, dict) else None
    if isinstance(values, list):
        container[key] = [value for value in values if value not in _V13_REMOVED_COACH_UPGRADES]


def _migrate_12_to_13(payload: dict[str, Any]) -> dict[str, Any]:
    """Two coach upgrades removed (version 13, plan step 22F).

    Huddle Up (``huddle_up``) and Option Fit Clinic (``pattern_match``) are gone
    quietly wherever a run saves coach-upgrade IDs: the shop's owned upgrades and
    purchases, a current offer slot (which becomes empty for the visit), and both
    teams' upgrades in the live match and the Challenge snapshot (the rival's come
    from its builder, so this covers rival data too; rivals are otherwise rebuilt
    from seeds). Nothing else is saved for the new upgrades.
    """
    run = payload.get("run")
    if not isinstance(run, dict):
        return payload
    shop = run.get("shop")
    if isinstance(shop, dict):
        _v13_drop_ids(shop, "owned_coach_upgrades")
        purchased = shop.get("purchased")
        if isinstance(purchased, list):
            shop["purchased"] = [
                entry for entry in purchased
                if not (isinstance(entry, list) and len(entry) == 2
                        and entry[0] == "coach_upgrades"
                        and entry[1] in _V13_REMOVED_COACH_UPGRADES)
            ]
        offers = shop.get("offers")
        slots = offers.get("coach_upgrades") if isinstance(offers, dict) else None
        if isinstance(slots, list):
            offers["coach_upgrades"] = [
                None if card_id in _V13_REMOVED_COACH_UPGRADES else card_id for card_id in slots
            ]
    simulator = run.get("simulator")
    if isinstance(simulator, dict):
        for key in ("state", "challenge_snapshot"):
            match = simulator.get(key)
            if isinstance(match, dict):
                _v13_drop_ids(match, "team_a_coach_upgrades")
                _v13_drop_ids(match, "team_b_coach_upgrades")
    return payload


# Plan step 22G replaced two perks on the same type ids; literal so this step
# never changes.
_V14_REMOVED_PERKS = frozenset(("mesh_read", "green_dog"))
_V14_RENAMED_TYPES = {
    "qb_rb_mesh_reader": ("Mesh Reader", "Hot Hand QB"),
    "lb_s_green_dog_blitzer": ("Green-Dog Blitzer", "Late Bloomer"),
}
_V14_LATE_BLOOMER = "lb_s_green_dog_blitzer"


def _v14_activations(container: Any) -> None:
    activations = container.get("perk_activations") if isinstance(container, dict) else None
    if isinstance(activations, list):
        kept = [
            item for item in activations
            if not (isinstance(item, list) and item and item[0] in _V14_REMOVED_PERKS)
        ]
        if kept:
            container["perk_activations"] = kept
        else:
            del container["perk_activations"]  # saved only while non-empty


def _v14_rename(value: Any) -> None:
    """As ``_v12_rename``, for the two types plan step 22G renamed."""
    if isinstance(value, list):
        for item in value:
            _v14_rename(item)
        return
    if not isinstance(value, dict):
        return
    renamed = _V14_RENAMED_TYPES.get(value.get("player_type_id"))
    name = value.get("name")
    if renamed is not None and isinstance(name, str):
        old, new = renamed
        if name == old:
            value["name"] = new
        elif name.endswith(f" {old}"):
            value["name"] = name[: -len(old)] + new
    for item in value.values():
        _v14_rename(item)


def _v14_count_games(roster: Any, games: int) -> None:
    """Every Late Bloomer on ``roster`` has played ``games`` games (its power is
    kept as saved)."""
    players = roster.get("players") if isinstance(roster, dict) else None
    if not isinstance(players, list):
        return
    for player in players:
        if isinstance(player, dict) and player.get("player_type_id") == _V14_LATE_BLOOMER:
            if games > 0:
                player["games_played"] = games
            else:
                player.pop("games_played", None)


def _v14_games(run: dict[str, Any]) -> int:
    """The games the run has played: ``games_played`` counts the regular season
    only, so add the playoff games already finished (week 11 on; a run waiting
    to open its next shop has finished the week in ``game_number``)."""
    games = run.get("games_played")
    week = run.get("game_number")
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (games, week)):
        return 0
    finished_week = week if run.get("phase") == "ready_for_next_game" else week - 1
    return max(0, games) + max(0, finished_week - 10)


def _migrate_13_to_14(payload: dict[str, Any]) -> dict[str, Any]:
    """Hot Hand and Grows Each Week replace Mesh Read and Green Dog; card upgrades
    (version 14, plan step 22G).

    The two player types keep their ids: players still named after the old
    default take the new one. Saved match events (the live match and the
    Challenge snapshot) drop activations of the two removed perks; older Green
    Dog swap and decline events stay (they still change or keep the call). A
    match waiting on a Green Dog decision goes on as if the decision was to
    keep the call: the rival's next play. Each Late Bloomer on the run's roster
    (and on both teams of a live match) gets a games-played count equal to the
    games the run has played; its power stays as saved. Card upgrades, a
    pending upgrade pick, and Late Bloomer counts are new and simply absent
    from older saves.
    """
    run = payload.get("run")
    if not isinstance(run, dict):
        return payload
    simulator = run.get("simulator")
    if isinstance(simulator, dict):
        for key in ("state", "challenge_snapshot"):
            match = simulator.get(key)
            if not isinstance(match, dict):
                continue
            if match.get("awaited_action") == "green_dog_decision":
                match["awaited_action"] = "offensive_play"
            events = match.get("match_events")
            if isinstance(events, list):
                for event in events:
                    _v14_activations(event)
                    if isinstance(event, dict):
                        _v14_activations(event.get("play_result"))
    games = _v14_games(run)
    if games > 0:
        shop = run.get("shop")
        if isinstance(shop, dict):
            _v14_count_games(shop.get("roster"), games)
        if run.get("phase") == "match" and isinstance(simulator, dict):
            for key in ("state", "challenge_snapshot"):
                match = simulator.get(key)
                if isinstance(match, dict):
                    _v14_count_games(match.get("team_a"), games)
                    _v14_count_games(match.get("team_b"), games)
    _v14_rename(run)
    return payload


# Version 15 (plan step 22H): one plain card per play type. Each removed plain play
# or defense call becomes its family's plain card. Plays and calls share some ids
# ("rb_run"), so each side has its own map.
_V15_PLAYS = {
    **dict.fromkeys(("power_toss", "jet_sweep", "pitch_sweep", "stretch_toss", "crack_toss"),
                    "toss_run"),
    **dict.fromkeys(("zone_read", "speed_option", "qb_sneak", "bootleg_keeper", "qb_keeper_pa"),
                    "read_option"),
    **dict.fromkeys(("inside_zone", "counter_run", "power_run", "trap_run", "draw_play"), "rb_run"),
    **dict.fromkeys(("bubble_screen", "tunnel_screen", "rb_screen", "wr_screen", "delay_screen"),
                    "screen_pass"),
    **dict.fromkeys(("boot_flood", "post_wheel", "pa_crosser", "pa_dig", "max_protect_shot"),
                    "pa_pass"),
    **dict.fromkeys(("go_route", "post_route", "corner_route", "double_move", "go_ball"),
                    "deep_pass"),
}
_V15_CALLS = {
    **dict.fromkeys(("nickel_under", "two_man_under", "hot_blitz"), "short_pass"),
    **dict.fromkeys(("fire_zone_blitz", "two_high_pressure", "three_deep_blitz"), "medium_pass"),
    **dict.fromkeys(("goal_line_front", "spill_front", "bear_front"), "rb_run"),
    **dict.fromkeys(("perimeter_check", "man_press", "screen_blitz"), "screen_pass"),
    **dict.fromkeys(("read_react", "robber_coverage", "sinking_zone"), "pa_pass"),
    **dict.fromkeys(("cover_two_shell", "quarters_coverage", "prevent_coverage"), "deep_pass"),
}


def _v15_id(card_id: Any, ids: dict[str, str]) -> Any:
    return ids.get(card_id, card_id) if isinstance(card_id, str) else card_id


def _v15_key(container: Any, key: Any, ids: dict[str, str]) -> None:
    """Rewrite one stored card id in place, when it is there."""
    if isinstance(container, dict) and key in container:
        container[key] = _v15_id(container[key], ids)
    elif isinstance(container, list) and isinstance(key, int) and len(container) > key:
        container[key] = _v15_id(container[key], ids)


def _v15_shop_id(card_id: Any) -> Any:
    if isinstance(card_id, str):
        for prefix, ids in (("play:", _V15_PLAYS), ("scheme:", _V15_CALLS)):
            if card_id.startswith(prefix):
                return prefix + _v15_id(card_id[len(prefix):], ids)
    return card_id


def _v15_deck(deck: Any, ids: dict[str, str]) -> None:
    """A deck's owned copies: the card id changes; the copy id and upgrades stay."""
    owned = deck.get("owned") if isinstance(deck, dict) else deck
    if isinstance(owned, list):
        for card in owned:
            if isinstance(card, list):
                _v15_key(card, 1, ids)


def _v15_match(match: Any) -> None:
    if not isinstance(match, dict):
        return
    for team in ("team_a", "team_b"):
        _v15_deck(match.get(f"{team}_offense_deck"), _V15_PLAYS)
        _v15_deck(match.get(f"{team}_defense_deck"), _V15_CALLS)
    _v15_key(match, "current_drive_defensive_scheme", _V15_CALLS)
    events = match.get("match_events")
    if not isinstance(events, list):
        return  # a Challenge snapshot may store only a history prefix
    for event in events:
        if not isinstance(event, dict):
            continue
        action = event.get("action")
        kind = action[0] if isinstance(action, list) and len(action) == 2 else None
        if kind in ("play", "conversion"):  # a two-point try's card is a play
            ids = _V15_PLAYS
        elif kind in ("scheme", "perk"):  # an old Green Dog swap's card is a call
            ids = _V15_CALLS
        else:
            ids = {}
        if kind in ("play", "scheme"):
            _v15_key(action, 1, ids)
        _v15_key(event, "card_id", ids)
        _v15_key(event.get("defense_reset"), 0, _V15_CALLS)
        result = event.get("play_result")
        _v15_key(result, "offensive_play", _V15_PLAYS)
        _v15_key(result, "defensive_scheme", _V15_CALLS)


def _migrate_14_to_15(payload: dict[str, Any]) -> dict[str, Any]:
    """One plain card per play type (version 15, plan step 22H).

    The 30 other plain plays and 18 other plain calls became their family's plain
    card everywhere they were stored: the shop's decks, offers, purchases, and
    pending pick; both teams' match decks (hands and piles list copy ids, so they
    follow); the call in force; match events; and the Challenge snapshot. Copy
    ids, card upgrades, special cards, and an old event's text stay. Two cards
    bought today that became the same card are one entry in the purchase lists;
    two offer slots may show the same card.
    """
    run = payload.get("run")
    if not isinstance(run, dict):
        return payload
    shop = run.get("shop")
    if isinstance(shop, dict):
        _v15_deck(shop.get("offensive_deck"), _V15_PLAYS)
        _v15_deck(shop.get("defensive_deck"), _V15_CALLS)
        offers = shop.get("offers")
        if isinstance(offers, dict):
            for section, cards in offers.items():
                if isinstance(cards, list):
                    offers[section] = [_v15_shop_id(card) for card in cards]
        purchased = shop.get("purchased")
        if isinstance(purchased, list):
            unique: list[Any] = []
            for entry in purchased:
                if isinstance(entry, list) and len(entry) == 2:
                    entry = [entry[0], _v15_shop_id(entry[1])]
                if entry not in unique:
                    unique.append(entry)
            shop["purchased"] = unique
        today = shop.get("purchased_play_schemes_today")
        if isinstance(today, list):
            shop["purchased_play_schemes_today"] = sorted({_v15_shop_id(card) for card in today})
        if "pending_removal" in shop:
            shop["pending_removal"] = _v15_shop_id(shop["pending_removal"])
    simulator = run.get("simulator")
    if isinstance(simulator, dict):
        _v15_match(simulator.get("state"))
        _v15_match(simulator.get("challenge_snapshot"))
    return payload


# Version 16 (plan step 22K): the TEAM and PLAYBOOK shop. Every coach upgrade's price
# before it, for refunds; literal so this step never changes.
_V16_OLD_PRICES = {
    "two_minute_drill": 3, "front_seven_film": 3, "rhythm_install": 3, "disguise_package": 3,
    "fourth_quarter_conditioning": 3, "iron_lungs": 3, "booster_club_drive": 4,
    "facilities_fund": 5, "tempo_install": 3, "vertical_threat": 3, "ball_security_clinic": 3,
    "field_goal_lab": 4, "clean_pocket_protection": 3, "punt_return_lane": 2,
    "kickoff_return_lane": 2, "halftime_adjustments": 3, "go_for_it_coach": 3,
    "next_man_up": 3, "deep_rotation": 3, "multiple_looks": 3, "identity_offense": 3,
    "identity_defense": 3,
}
_V16_REFUNDED = frozenset(("booster_club_drive", "facilities_fund", "rhythm_install", "disguise_package"))
_V16_KICKING = frozenset(("clean_pocket_protection", "punt_return_lane", "kickoff_return_lane",
                          "field_goal_lab"))
_V16_SPECIAL_TEAMS, _V16_SPECIAL_TEAMS_PRICE = "special_teams_coach", 3
_V16_MAX_COACHES = 5
_V16_SECTIONS = {"player_upgrades": "team", "coach_upgrades": "team", "plays_schemes": "playbook"}
_V16_MIN_SLOTS, _V16_MAX_SLOTS = 4, 6


def _v16_list(container: dict[str, Any], key: str) -> list[Any]:
    value = container.get(key)
    return value if isinstance(value, list) else []


def _v16_count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _v16_staff(owned: list[Any]) -> tuple[list[Any], int]:
    """(the coaches kept, AP refunded) for the owned coach upgrades, in the order bought
    (Bye Week already taken out)."""
    paid: dict[Any, int] = {}  # coach -> what its place cost; dicts keep the order
    refund = kicking = 0
    for card_id in owned:
        price = _V16_OLD_PRICES.get(card_id, 0)
        if card_id in _V16_REFUNDED:
            refund += price
        elif card_id in _V16_KICKING:
            kicking += price
            paid[_V16_SPECIAL_TEAMS] = min(kicking, _V16_SPECIAL_TEAMS_PRICE)
        else:
            paid[card_id] = price
    refund += max(0, kicking - _V16_SPECIAL_TEAMS_PRICE)
    kept = list(paid)[:_V16_MAX_COACHES]
    return kept, refund + sum(price for coach, price in paid.items() if coach not in kept)


def _v16_shop(shop: dict[str, Any], bye_used: bool) -> None:
    owned = _v16_list(shop, "owned_coach_upgrades")
    has_bye = "bye_week" in owned
    kept, refund = _v16_staff([card_id for card_id in owned if card_id != "bye_week"])
    shop["owned_coach_upgrades"] = kept
    shop["remaining_ap"] = _v16_count(shop.get("remaining_ap")) + refund
    shop["bye_week"] = "used" if bye_used else "pending" if has_bye else None
    shop["sponsors"] = []
    shop["paydays_offered"] = []
    shop.pop("future_shop_ap_bonus", None)

    def survives(card_id: Any) -> bool:
        return card_id not in _V16_REFUNDED and card_id not in _V16_KICKING

    offers = shop.get("offers") if isinstance(shop.get("offers"), dict) else {}
    slots = shop.get("unlocked_slots") if isinstance(shop.get("unlocked_slots"), dict) else {}
    player, coach = _v16_list(offers, "player_upgrades"), _v16_list(offers, "coach_upgrades")
    plays = _v16_list(offers, "plays_schemes")
    # An offer that is gone, or whose coach was bought today and refunded, empties.
    coach = [
        card_id if survives(card_id) and (card_id not in owned or card_id in (*kept, "bye_week"))
        else None
        for card_id in coach
    ]
    # Every slot paid for stays: the 4th player slot and both coach slots go on top of
    # TEAM's 4, up to 6.
    unlocked = {
        "team": (_V16_MIN_SLOTS + max(0, _v16_count(slots.get("player_upgrades")) - 3)
                 + _v16_count(slots.get("coach_upgrades"))),
        "playbook": _v16_count(slots.get("plays_schemes")),
    }
    unlocked = {
        section: max(_V16_MIN_SLOTS, min(_V16_MAX_SLOTS, count)) for section, count in unlocked.items()
    }
    shop["unlocked_slots"] = unlocked
    shop["offers"] = {
        section: (cards + [None] * _V16_MAX_SLOTS)[: unlocked[section]]
        for section, cards in (("team", player + coach), ("playbook", plays))
    }
    shop["team_offer_purchased"] = sorted({
        *(card for card in _v16_list(shop, "player_offer_purchased") if isinstance(card, str)),
        *(card for card in coach if card is not None and card in owned),
    })
    shop.pop("player_offer_purchased", None)
    shop["purchased"] = [
        [_V16_SECTIONS.get(entry[0], entry[0]), entry[1]]
        for entry in _v16_list(shop, "purchased")
        if isinstance(entry, list) and len(entry) == 2 and survives(entry[1])
    ]


def _v16_match_staff(match: dict[str, Any], key: str) -> None:
    staff: list[Any] = []
    for card_id in _v16_list(match, key):
        if card_id in _V16_REFUNDED or card_id == "bye_week":
            continue
        card_id = _V16_SPECIAL_TEAMS if card_id in _V16_KICKING else card_id
        if card_id not in staff:
            staff.append(card_id)
    match[key] = staff


def _migrate_15_to_16(payload: dict[str, Any]) -> dict[str, Any]:
    """The TEAM and PLAYBOOK shop, five coaches, Sponsors, Payday cards (version 16,
    plan step 22K).

    Player and coach offers share the TEAM section; Plays & Schemes is PLAYBOOK. Paid
    slot unlocks are kept, within 4 to 6 slots each. Of the coaches owned, the four
    removed ones that weren't about kicking are refunded in full; the four kicking
    ones become one Special Teams Coach, with what they cost above its price back; past
    five coaches, the last ones bought are refunded in full. Bye Week moves to its own
    record (pending or used) and the old future-shop AP bonus ends. A match in
    progress keeps its teams, the rival's staff changed the same way (without
    refunds or the limit), and has no fixed coach power.
    """
    run = payload.get("run")
    if not isinstance(run, dict):
        return payload
    shop = run.get("shop")
    if isinstance(shop, dict):
        _v16_shop(shop, bye_used=bool(run.get("skipped_games")))
    simulator = run.get("simulator")
    if isinstance(simulator, dict):
        for part in ("state", "challenge_snapshot"):
            match = simulator.get(part)
            if isinstance(match, dict):
                for team in ("team_a", "team_b"):
                    _v16_match_staff(match, f"{team}_coach_upgrades")
                    match[f"{team}_coach_power"] = 0.0
    return payload


# schema_version N -> function returning the payload at N + 1.
MIGRATIONS: MutableMapping[int, Migration] = {
    1: _migrate_1_to_2, 2: _migrate_2_to_3, 3: _migrate_3_to_4, 4: _migrate_4_to_5,
    5: _migrate_5_to_6, 6: _migrate_6_to_7, 7: _migrate_7_to_8,
    8: _migrate_8_to_9, 9: _migrate_9_to_10, 10: _migrate_10_to_11, 11: _migrate_11_to_12,
    12: _migrate_12_to_13, 13: _migrate_13_to_14,
    14: _migrate_14_to_15, 15: _migrate_15_to_16,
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
