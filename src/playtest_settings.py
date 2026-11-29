"""The RECORD PLAYTEST LOG switch, kept in ``settings.json`` beside the volumes.

Off unless the file holds ``"record_playtest_log": true``: a missing file, a
damaged file, or any other value means off. Like the volumes it has no schema
version and is not part of the run save; the file is never deleted, only
rewritten (keeping its other keys) when the switch changes. No pygame here.
"""

from __future__ import annotations

import os
from pathlib import Path

from src.audio_settings import read_settings_object, settings_path, update_settings_file

PLAYTEST_LOG_KEY = "record_playtest_log"


def load_playtest_log_enabled(path: str | os.PathLike[str] | None = None) -> bool:
    target = Path(path) if path is not None else settings_path()
    return read_settings_object(target).get(PLAYTEST_LOG_KEY) is True


def save_playtest_log_enabled(
    enabled: bool, path: str | os.PathLike[str] | None = None,
) -> None:
    """Atomically store the switch, keeping the volumes; raises ``OSError`` on failure."""
    target = Path(path) if path is not None else settings_path()
    update_settings_file(target, {PLAYTEST_LOG_KEY: bool(enabled)})
