from pathlib import Path

import pytest

from src.profile import (
    COLOR_CHOICES,
    ProfileController,
    ProfileError,
    TeamProfile,
    load_profile,
    new_team_profile,
    save_profile,
    validate_team_name,
)


def test_controller_creates_saves_and_reloads_the_profile(tmp_path: Path) -> None:
    profile_path = tmp_path / "nested" / "team.json"
    controller = ProfileController(profile_path)
    assert controller.load_profile() is None
    with pytest.raises(RuntimeError):
        controller.main_menu_state()

    profile = controller.create_profile("Home Team", "crimson", "scarlet")

    assert profile.team_name == "Home Team"
    assert len(profile.profile_id) == 36
    assert load_profile(profile_path) == profile
    assert ProfileController(profile_path).main_menu_state().profile == profile


def test_failed_profile_replacement_preserves_existing_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    profile_path = tmp_path / "team.json"
    original = new_team_profile("Original Team", "navy", "gold")
    save_profile(original, profile_path)

    def fail_replace(_source: object, _destination: object) -> None:
        raise OSError("replacement failed")

    monkeypatch.setattr("src.profile.os.replace", fail_replace)
    with pytest.raises(OSError, match="replacement failed"):
        save_profile(new_team_profile("New Team", "crimson", "gold"), profile_path)
    assert load_profile(profile_path) == original
    assert list(tmp_path.iterdir()) == [profile_path]


def test_profiles_reject_bad_names_and_colors() -> None:
    for name in ("", "   "):
        with pytest.raises(ProfileError, match="cannot be empty"):
            validate_team_name(name)
    with pytest.raises(ProfileError, match="small list of terms"):
        validate_team_name("Shit Team")
    assert validate_team_name("  Clean Team ") == "Clean Team"
    with pytest.raises(ProfileError):
        TeamProfile("not-a-uuid", "Bad Team", "crimson", "scarlet")
    with pytest.raises(ProfileError, match="must be different"):
        new_team_profile("Home Team", "crimson", "crimson")
    with pytest.raises(ProfileError, match="Unknown primary"):
        new_team_profile("Home Team", "nope", "crimson")


def test_color_palette_has_thirty_distinct_colors() -> None:
    assert len(COLOR_CHOICES) == 30
    assert len({color.id for color in COLOR_CHOICES}) == 30
    assert all(color.hex_value.startswith("#") for color in COLOR_CHOICES)
