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

Format 20 (plan step 26) replaced every head coach, as format 19 (step 25) had replaced
every player and perk, so a run from before it can't be converted fairly: ``migrate_payload`` raises ``OldRulesSave`` and the store moves the files
aside, kept. The steps up to format 19 are in git history.

Format 21 (plan step 28) offers three head coaches a side instead of two, out of 16. No old
coach changed, so an older run carries on with its staff.

Format 22 (plan step 29) replaces a player's volatility, where lower was better, with Big
Play, where higher is. An older run carries on: every point of volatility a player was
under the old average becomes a point of Big Play over the new one.

Format 23 (plan step 29, part 2) adds the shop's assistant coach slot. A shop saved open
keeps the offers it had, and its first slot is an ordinary one until the next offers.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable, MutableMapping
from typing import Any

from src.engine.save_data import UnsupportedSave

CURRENT_SCHEMA_VERSION = 23
# The first format with today's players, perks, and head coaches; older runs are set aside.
OLDEST_PLAYABLE_VERSION = 20

Migration = Callable[[dict[str, Any]], dict[str, Any]]


def _migrate_20_to_21(payload: dict[str, Any]) -> dict[str, Any]:
    """A run that has not hired its staff yet gets today's three a side, rolled from its
    seed (a null offer). A run with a staff keeps it, and the offer it was picked from."""
    builder = payload["run"]["builder"]
    if builder["selected_coach_pair"] is None:
        builder["coach_offer"] = None
    return payload


_VOLATILITY_UPGRADE = re.compile(r"([a-z_]+)_volatility_(common|uncommon|rare|very_rare)_(permanent|temporary)")


def _migrate_21_to_22(payload: dict[str, Any]) -> dict[str, Any]:
    """Players' volatility becomes Big Play wherever a player is saved (the draft, the shop
    and its Transfer offers, the match, the Challenge snapshot): the old average of 10% is
    the new average of 6%, and each point lower is a point higher, so nobody gets better or
    worse against the average and every upgrade paid for keeps its amount. Volatility
    upgrades on offer, bought, or waiting become the same Big Play upgrades."""

    def upgraded(value: Any) -> Any:
        if isinstance(value, dict):
            changed = {key: upgraded(item) for key, item in value.items()}
            if "volatility" in changed and "stamina" in changed:
                volatility = changed.pop("volatility")
                changed["big_play"] = round(min(0.40, max(0.0, 0.16 - volatility)), 6)
            return changed
        if isinstance(value, list):
            return [upgraded(item) for item in value]
        if isinstance(value, str):
            found = _VOLATILITY_UPGRADE.fullmatch(value)
            return f"{found[1]}_big_play_{found[2]}_{found[3]}" if found else value
        return value

    return upgraded(payload)


def _migrate_22_to_23(payload: dict[str, Any]) -> dict[str, Any]:
    """Every saved shop (the human's, and any rival's) gets the coach slot's flag, off: the
    offers on the table were drawn without it."""

    def flagged(value: Any) -> None:
        if isinstance(value, dict):
            if "play_slots_purchased" in value and "offers" in value:
                value["coach_slot"] = False
            for item in value.values():
                flagged(item)
        elif isinstance(value, list):
            for item in value:
                flagged(item)

    flagged(payload)
    return payload


# schema_version N -> function returning the payload at N + 1.
MIGRATIONS: MutableMapping[int, Migration] = {
    20: _migrate_20_to_21, 21: _migrate_21_to_22, 22: _migrate_22_to_23,
}


class NewerSaveVersion(UnsupportedSave):
    """The save was written by a newer build (for example via Steam Cloud)."""


class OldRulesSave(UnsupportedSave):
    """The run was played under rules that can't be converted fairly."""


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
    if migrations is None and from_version < OLDEST_PLAYABLE_VERSION:
        raise OldRulesSave(
            f"Saved before the game's new head coaches (save format {from_version}; "
            f"this build plays {OLDEST_PLAYABLE_VERSION} and up)."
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
