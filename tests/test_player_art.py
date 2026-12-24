import runpy
from pathlib import Path

import pygame
import pytest

from src.engine.football_enums import FootballPosition
from src.engine.football_appearance import FootballPlayerAppearance, POSITION_ART
from src.ui import player_art
from src.ui.player_art import _player_layers, _tinted_player
from src.ui.style import SKIN_TONES, TRANSFER_GOLD
from src.ui.team_colors import uniform_colors

OFFENSE = (FootballPosition.QB, FootballPosition.RB, FootballPosition.WR, FootballPosition.O_LINE)
SPRITES = (*POSITION_ART.values(), "heisman", "heisman_left")
NEW_STANCES = ("defensive_line", "linebacker", "cornerback")


def test_position_art_mapping() -> None:
    assert dict(POSITION_ART) == {
        FootballPosition.QB: "quarterback",
        FootballPosition.RB: "running_back",
        FootballPosition.WR: "wide_receiver",
        FootballPosition.O_LINE: "lineman",
        FootballPosition.D_LINE: "defensive_line",
        FootballPosition.LINEBACKERS: "linebacker",
        FootballPosition.CORNERBACKS: "cornerback",
        FootballPosition.SAFETIES: "defensive_back",
    }


@pytest.mark.parametrize("key", SPRITES)
def test_packaged_layers_preserve_background_grass_and_isolate_tints(key: str) -> None:
    layers = _player_layers(key)
    masks = [pygame.mask.from_surface(layer) for layer in layers]
    assert all(mask.count() > 0 for mask in masks)
    for i, mask in enumerate(masks):
        assert not mask.get_at((0, 0))
        for other in masks[i + 1:]:
            assert mask.overlap(other, (0, 0)) is None

    grass = (255, 500)
    assert masks[0].get_at(grass)
    assert not any(mask.get_at(grass) for mask in masks[1:])
    primary, secondary, skin = (20, 70, 180), (245, 180, 30), SKIN_TONES[1]
    image = _tinted_player(primary, secondary, skin, key)
    alternatives = (
        _tinted_player((200, 30, 50), secondary, skin, key),
        _tinted_player(primary, (40, 200, 80), skin, key),
        _tinted_player(primary, secondary, SKIN_TONES[5], key),
    )
    assert all(image.get_at(grass) == other.get_at(grass) for other in alternatives)
    for mask, other in zip(masks[1:], alternatives):
        point = mask.centroid()
        # A centroid can lie outside an irregular mask; use an actual mask point.
        if not mask.get_at(point):
            point = next((x, y) for y in range(mask.get_size()[1])
                         for x in range(mask.get_size()[0]) if mask.get_at((x, y)))
        assert image.get_at(point) != other.get_at(point)


def test_appearance_rejects_bad_data() -> None:
    with pytest.raises(ValueError):
        FootballPlayerAppearance("unknown", (0, 0, 0), (0, 0, 0), (0, 0, 0))
    with pytest.raises(ValueError):
        FootballPlayerAppearance("quarterback", (256, 0, 0), (0, 0, 0), (0, 0, 0))


@pytest.mark.parametrize("position", tuple(FootballPosition))
def test_highlighted_pose_is_the_stiff_arm_facing_the_same_way_without_changing_appearance(
    position: FootballPosition, monkeypatch,
) -> None:
    appearance = FootballPlayerAppearance(
        POSITION_ART[position], SKIN_TONES[4], (20, 70, 180), (245, 180, 30)
    )
    calls = []
    original = player_art._tinted_player

    def capture(primary, secondary, skin, asset_key):
        calls.append((primary, secondary, skin, asset_key))
        return original(primary, secondary, skin, asset_key)

    monkeypatch.setattr(player_art, "_tinted_player", capture)
    surface = pygame.Surface((220, 220))
    player_art.draw_draft_player(surface, surface.get_rect(), appearance)
    player_art.draw_draft_player(surface, surface.get_rect(), appearance, True)
    assert calls == [
        (*uniform_colors(appearance.primary, appearance.secondary), appearance.skin, appearance.asset_key),
        (*uniform_colors(appearance.primary, appearance.secondary), appearance.skin,
         "heisman" if position in OFFENSE else "heisman_left"),
    ]



def _file(name: str, layer: str) -> pygame.Surface:
    return pygame.image.load(player_art._ASSET_DIR / f"{name}_{layer}.png")


def _pixels(surface: pygame.Surface) -> bytes:
    return pygame.image.tobytes(surface, "RGBA")


def _eyes_x(asset_key: str) -> float:
    """The average column of the white eye pixels, right under the helmet's brim."""
    base = _player_layers(asset_key)[0]
    cx, cy, rx, ry = player_art._HELMETS[asset_key]
    white = [x for y in range(cy, cy + ry) for x in range(cx - rx, cx + rx)
             if base.get_at((x, y))[3] and min(base.get_at((x, y))[:3]) > 235]
    assert white
    return sum(white) / len(white)


def test_all_eight_positions_look_different() -> None:
    sprites = [_tinted_player((20, 70, 180), (245, 180, 30), SKIN_TONES[1], POSITION_ART[position])
               for position in FootballPosition]
    looks = {_pixels(sprite) for sprite in sprites}
    looks |= {_pixels(pygame.transform.flip(sprite, True, False)) for sprite in sprites}
    assert len(sprites) == 8 and len(looks) == 16  # not even a mirror image of another


@pytest.mark.parametrize("position", tuple(FootballPosition))
def test_defenders_face_left_and_offense_faces_right_in_both_poses(position: FootballPosition) -> None:
    for key in (POSITION_ART[position], player_art.highlighted_pose(POSITION_ART[position])):
        right = _eyes_x(key) > player_art._HELMETS[key][0]
        assert right is (position in OFFENSE), key


@pytest.mark.parametrize(("key", "name"), (("defensive_back", "defensive_back"), ("heisman_left", "heisman")))
def test_mirrored_sprites_are_flipped_once_when_loaded(key: str, name: str, monkeypatch) -> None:
    for layer, surface in zip(("base", "primary", "secondary", "skin"), _player_layers(key)):
        assert _pixels(surface) == _pixels(pygame.transform.flip(_file(name, layer), True, False))
    _tinted_player((1, 2, 3), (4, 5, 6), SKIN_TONES[0], key)
    monkeypatch.setattr(pygame.transform, "flip", lambda *_: pytest.fail("mirrored again"))
    surface = pygame.Surface((120, 120))
    look = FootballPlayerAppearance("defensive_back", SKIN_TONES[0], (1, 2, 3), (4, 5, 6))
    for transfer in (False, True):
        player_art.draw_draft_player(surface, surface.get_rect(), look, key == "heisman_left", transfer)


def test_every_sprite_stays_loaded() -> None:
    """All ten sprites fit their caches, so no screen loads or mirrors a picture twice."""
    for cached in (_player_layers, player_art.transfer_gear):
        assert cached.cache_info().maxsize >= len(set(SPRITES))


@pytest.mark.parametrize("key", SPRITES)
def test_transfer_gear_fits_the_helmet(key: str) -> None:
    _base, primary, secondary, _skin = _player_layers(key)
    gear = player_art.transfer_gear(key)
    cx, cy, rx, ry = player_art._HELMETS[key]
    helmet = pygame.Rect(cx - rx, cy - ry, 2 * rx + 1, 2 * ry + 1)
    used = gear.get_bounding_rect()
    assert helmet.contains(used)
    assert used.width > 1.7 * rx and used.height > 1.5 * ry  # the rim reaches round the shell
    # The ellipse is centered on the helmet's crown (lower down, shoulders come in).
    shell = primary.subsurface(
        pygame.Rect(helmet.left - 12, helmet.top, helmet.width + 24, ry // 2)).get_bounding_rect()
    assert abs(shell.centerx - 12 - rx) <= 10
    stripe = [(x, y) for y in range(helmet.top, cy) for x in range(helmet.left, helmet.right)
              if secondary.get_at((x, y))[3]]
    gold = sum(tuple(gear.get_at(point))[:3] == tuple(TRANSFER_GOLD)[:3] for point in stripe)
    assert gold > 0.8 * len(stripe)


@pytest.mark.parametrize("position", tuple(FootballPosition))
@pytest.mark.parametrize("transfer", (False, True))
def test_helmet_close_ups_hold_the_whole_helmet(position: FootballPosition, transfer: bool) -> None:
    key = POSITION_ART[position]
    look = FootballPlayerAppearance(key, SKIN_TONES[2], (20, 70, 180), (245, 180, 30))
    head = player_art.player_head(look, 60, transfer)
    assert head.get_width() == 60 and 50 <= head.get_height() <= 66
    # The top corners are background and the helmet's crown is near the middle.
    assert head.get_at((0, 0))[3] == 0 and head.get_at((59, 0))[3] == 0
    crown = [x for x in range(60) if head.get_at((x, 5))[3] > 127]
    assert crown and 20 <= sum(crown) / len(crown) <= 40


@pytest.mark.parametrize("position", tuple(FootballPosition))
def test_a_transfer_cards_position_tag_never_covers_the_face(position: FootballPosition) -> None:
    from src.ui.football_shop_card_paint import transfer_badge_rect

    art = pygame.Rect(0, 0, 78, 94)  # the shop's portrait; the sprite is 74 wide in it
    scale, top = 74 / 500, (94 - 540 * 74 / 500) / 2
    cx, cy, rx, ry = player_art._HELMETS[POSITION_ART[position]]
    front = cx if position in OFFENSE else cx - rx
    face = pygame.Rect(2 + front * scale, top + (cy - ry) * scale, rx * scale, 2 * ry * scale)
    badge = transfer_badge_rect(art, position)
    assert art.contains(badge) and not badge.colliderect(face)


# -- the new stances' pictures (plan step 24B) ------------------------------------------


@pytest.mark.parametrize("key", NEW_STANCES)
def test_new_stances_are_clean_and_stand_like_the_others(key: str) -> None:
    layers = [_file(key, layer) for layer in ("base", "primary", "secondary", "skin")]
    base, *masks = layers
    whole = base.copy()
    for mask in masks:
        whole.blit(mask, (0, 0))
    bounds = whole.get_bounding_rect()
    assert abs(bounds.bottom - _file("defensive_back", "base").get_bounding_rect().bottom) <= 1
    top = _file("lineman" if key == "defensive_line" else "defensive_back", "base").get_bounding_rect().top
    assert abs(bounds.top - top) <= 1
    for x, y in ((x, y) for y in range(2, 540, 4) for x in range(2, 500, 4)):
        red, green, blue, alpha = base.get_at((x, y))
        assert alpha in (0, 255)
        if alpha:
            assert not (green > 190 and red < 100)  # no green screen
            assert not (blue > red * 1.12 and blue > green * 1.5 and blue > 48)  # no untinted purple
        if y > 445:  # shoes and grass; only the D-line's hand is lower
            assert not masks[0].get_at((x, y))[3] and not masks[1].get_at((x, y))[3]
            assert not masks[2].get_at((x, y))[3] or (key == "defensive_line" and x < 125)


@pytest.mark.slow
def test_the_script_rebuilds_the_new_stances_exactly(tmp_path: Path) -> None:
    script = runpy.run_path(str(Path(__file__).parents[1] / "scripts" / "process_player_art.py"))
    assert set(script["STANCES"]) == set(NEW_STANCES)
    for key in NEW_STANCES:
        script["process_stance"](key, tmp_path)
        for layer in ("base", "primary", "secondary", "skin"):
            assert _pixels(pygame.image.load(tmp_path / f"{key}_{layer}.png")) == _pixels(_file(key, layer))
