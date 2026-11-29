"""The opt-in playtest log: one JSON Lines file per run in ``<app-data>/playtest/``.

Local only and never part of the run save. Each event is one line appended as
play goes, so a crash keeps everything written before it. Every failure is
swallowed: a log problem never stops or changes the game. Files hold no
absolute paths, user or machine names, typed team names, or local times (UTC
timestamps only). No pygame here.
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.persistence.paths import app_data_dir

LOGGER = logging.getLogger(__name__)

PLAYTEST_DIR_NAME = "playtest"
LOG_SUFFIX = ".jsonl"
# The format of the log's events; the summary script reads this.
PLAYTEST_LOG_FORMAT = 1
_RUN_ID = re.compile(r"^[0-9a-f]{6,32}$")


def playtest_dir(directory: str | os.PathLike[str] | None = None) -> Path:
    """``<app-data>/playtest`` (``directory`` is the app-data folder), resolved on each call."""
    return app_data_dir(directory, create=False) / PLAYTEST_DIR_NAME


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log_file_name(run_id: str, moment: datetime) -> str:
    """``2026-11-29_run-3f9a1c2b.jsonl``: the UTC date the run started, then its id."""
    return f"{moment.astimezone(timezone.utc):%Y-%m-%d}_run-{run_id}{LOG_SUFFIX}"


def find_run_log(directory: Path, run_id: str) -> Path | None:
    """The existing log for ``run_id`` in ``directory`` (newest if several), else None."""
    if not _RUN_ID.match(run_id):
        return None
    try:
        matches = sorted(directory.glob(f"*_run-{run_id}{LOG_SUFFIX}"))
    except OSError:
        return None
    return matches[-1] if matches else None


def source_commit() -> str | None:
    """The short git commit of a source checkout, if the game runs from one."""
    # Read-only, resolved when used (never a module-level path into the install).
    git = Path(__file__).resolve().parents[2] / ".git"
    try:
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref: "):
            ref = head[5:].strip()
            ref_file = git / ref
            if ref_file.is_file():
                head = ref_file.read_text(encoding="utf-8").strip()
            else:
                packed = (git / "packed-refs").read_text(encoding="utf-8")
                head = next((line.split()[0] for line in packed.splitlines()
                             if line.endswith(" " + ref)), "")
    except (OSError, UnicodeDecodeError):
        return None
    return head[:10] if re.fullmatch(r"[0-9a-f]{40}", head) else None


class PlaytestLogFile:
    """Appends events to one run's log; never raises."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.failed = False

    def append(self, event: dict[str, Any]) -> bool:
        try:
            line = json.dumps(event, separators=(",", ":"), sort_keys=False,
                              allow_nan=False)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as handle:
                handle.write(line + "\n")
                handle.flush()
        except Exception as error:  # a log problem must never reach the game
            if not self.failed:
                LOGGER.warning("Could not write the playtest log: %s", error)
            self.failed = True
            return False
        return True

    def events(self) -> list[dict[str, Any]]:
        return list(read_events(self.path))


def open_run_log(
    run_id: str, *, directory: str | os.PathLike[str] | None = None,
    clock: Callable[[], datetime] = utc_now,
) -> tuple[PlaytestLogFile, bool]:
    """(log, existed): the run's existing file, or a new one named for today (UTC)."""
    folder = playtest_dir(directory)
    existing = find_run_log(folder, run_id)
    if existing is not None:
        return PlaytestLogFile(existing), True
    return PlaytestLogFile(folder / log_file_name(run_id, clock())), False


def read_events(path: str | os.PathLike[str]) -> Iterator[dict[str, Any]]:
    """Each well-formed event object in a log; damaged lines are skipped."""
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and isinstance(event.get("event"), str):
            yield event
