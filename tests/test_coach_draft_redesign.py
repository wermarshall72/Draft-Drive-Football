"""The head coach portraits: every one is drawn cleanly, in the team's color alone."""

import pygame
import pytest

from src.engine.football_coaches import HEAD_COACHES
from src.ui import coach_art
from src.ui.style import MATCH_PANEL, MODIFIER_NEGATIVE, MODIFIER_NEUTRAL, MODIFIER_POSITIVE
from src.ui.theme import readable_ink, relative_luminance


EXPECTED_PORTRAITS = {
    "run_heavy": "ground_and_pound", "many_plays": "option_spread",
    "pass_heavy": "air_raid", "same_play": "pro_style",
    "takeaways": "ball_hawk", "same_call": "run_stop",
    "run_wall": "pressure_blitz", "pass_wall": "coverage", "many_calls": "balanced",
    # Plan step 28's own pictures.
    **{name: name for name in ("star_player", "big_hand", "big_saver", "fourth_down",
                               "hand_raid", "wear_down", "last_line")},
}
PORTRAITS = tuple(EXPECTED_PORTRAITS)


@pytest.mark.slow
def test_portrait_mapping_assets_and_color_isolation():
    assert {coach.coach_id: coach_art.COACH_PORTRAITS.get(coach.coach_id, coach.coach_id)
            for coach in HEAD_COACHES} == EXPECTED_PORTRAITS
    assert set(EXPECTED_PORTRAITS) == {coach.coach_id for coach in HEAD_COACHES}
    for coach_id in PORTRAITS:
        base, mask = coach_art.coach_portrait_layers(coach_id)
        assert base.get_size() == mask.get_size()
        assert base.get_at((0, 0)).a == mask.get_at((0, 0)).a == 0
        assert mask.get_bounding_rect().width > 0
        red = coach_art._colored_coach(coach_id, (230, 25, 30))
        blue = coach_art._colored_coach(coach_id, (20, 50, 220))
        changed = unchanged = 0
        for y in range(0, base.get_height(), 3):
            for x in range(0, base.get_width(), 3):
                if mask.get_at((x, y)).a:
                    changed += red.get_at((x, y)) != blue.get_at((x, y))
                elif base.get_at((x, y)).a:
                    assert red.get_at((x, y)) == blue.get_at((x, y)) == base.get_at((x, y))
                    unchanged += 1
        assert changed > 100 and unchanged > 100


@pytest.mark.parametrize("coach_id", PORTRAITS)
def test_coach_portraits_have_clean_edges_and_connected_details(coach_id):
    base, clothing = coach_art.coach_portrait_layers(coach_id)
    combined = base.copy()
    combined.blit(clothing, (0, 0))
    components = pygame.mask.from_surface(combined).connected_components()
    assert len(components) == 1
    for y in range(combined.get_height() * 7 // 10):
        for x in range(combined.get_width()):
            r, g, b, alpha = base.get_at((x, y))
            assert not (alpha and g > 12 and g > r * 2 and g > b * 2)


def test_missing_portrait_fails_instead_of_showing_another_coach(tmp_path, monkeypatch):
    coach_art.coach_portrait_layers.cache_clear()
    monkeypatch.setattr(coach_art, "_COACH_DIR", tmp_path)
    with pytest.raises((FileNotFoundError, pygame.error)):
        coach_art.coach_portrait_layers("run_heavy")
    coach_art.coach_portrait_layers.cache_clear()


def test_primary_and_stat_colors_are_readable():
    from src.profile import COLOR_CHOICES
    def contrast(a, b):
        light, dark = sorted((relative_luminance(pygame.Color(a)),
                              relative_luminance(pygame.Color(b))), reverse=True)
        return (light + .05) / (dark + .05)
    for item in COLOR_CHOICES:
        color = pygame.Color(item.hex_value)
        assert contrast(color, readable_ink(color)) >= 4.5
    for color in (MODIFIER_POSITIVE, MODIFIER_NEGATIVE, MODIFIER_NEUTRAL):
        assert contrast(color, MATCH_PANEL) >= 4.5
