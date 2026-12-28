"""Whether the practice match's picture page was seen, kept in ``settings.json`` beside the volumes.

Like them it is not part of the run save or the profile. Anything but ``true`` means not seen, so a
missing or damaged file only shows the page again. No pygame here.
"""

from __future__ import annotations

from pathlib import Path

from src.audio_settings import read_settings_object, update_settings_file

PRACTICE_INTRO_KEY = "practice_green_box_seen"  # a new name when the page changes shows it again


def load_practice_intro_seen(path: Path) -> bool:
    return read_settings_object(path).get(PRACTICE_INTRO_KEY) is True


def save_practice_intro_seen(seen: bool, path: Path) -> None:
    """Keeps the file's other keys; raises ``OSError`` on failure."""
    update_settings_file(path, {PRACTICE_INTRO_KEY: bool(seen)})
