"""The pixel players: the bodies, the 20 perk heads, and the helmets (plan step 30)."""

import re
import runpy
from pathlib import Path

import pygame
import pytest

from src.engine.football_appearance import POSITION_ART, FootballPlayerAppearance
from src.engine.football_enums import FootballPlayerPerkKind, FootballPosition, FootballTransferTier
from src.engine.football_player_catalog import PLAYER_PERKS
from src.engine.football_roster import FootballPlayer
from src.ui import player_art
from src.ui.perk_heads import HEAD_SKIN
from src.ui.player_art import PLAIN_HELMET, Headwear, _player, worn_by
from src.ui.style import SKIN_TONES
from src.ui.team_colors import uniform_colors

OFFENSE = (FootballPosition.QB, FootballPosition.RB, FootballPosition.WR, FootballPosition.O_LINE)
SPRITES = (*POSITION_ART.values(), "heisman", "heisman_left")
LINEMEN = ("lineman", "defensive_line")
NEW_STANCES = ("defensive_line", "linebacker", "cornerback")
RARE, VERY_RARE = (Headwear(transfer=tier) for tier in (FootballTransferTier.RARE, FootballTransferTier.VERY_RARE))
HELMETS = {"plain": PLAIN_HELMET, "rare": RARE, "very_rare": VERY_RARE}
BLUE, GOLD = (20, 70, 180), (245, 180, 30)
ORIGINALS = Path(__file__).parents[1] / "src/ui/assets/draft_players"
SCRIPT = Path(__file__).parents[1] / "scripts" / "process_perk_heads.py"


def _side(key: str) -> list[FootballPlayerPerkKind]:
    """The perks whose heads this sprite can have."""
    return [perk.kind for perk in PLAYER_PERKS.values() if perk.offense is not player_art.faces_left(key)]


def _wears(key: str) -> list[Headwear]:
    return [Headwear(perk) for perk in _side(key)] + list(HELMETS.values())


def _pixels(surface: pygame.Surface) -> bytes:
    return pygame.image.tobytes(surface, "RGBA")


def _file(name: str, layer: str) -> pygame.Surface:
    return pygame.image.load(ORIGINALS / f"{name}_{layer}.png")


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


# -- team colors ----------------------------------------------------------------------------


def _changed(one: pygame.Surface, other: pygame.Surface) -> pygame.Mask:
    """Where two pictures differ in color."""
    same = pygame.mask.from_threshold(one, (0, 0, 0), (3, 3, 3, 255), other)
    same.invert()
    return same


@pytest.mark.parametrize("key", SPRITES)
def test_each_color_tints_its_own_part(key: str) -> None:
    """Jersey, pants, and skin each follow their own color, and nothing else does."""
    plain = _player(BLUE, GOLD, SKIN_TONES[1], key, PLAIN_HELMET)
    jersey = _changed(plain, _player((200, 30, 50), GOLD, SKIN_TONES[1], key, PLAIN_HELMET))
    pants = _changed(plain, _player(BLUE, (40, 200, 80), SKIN_TONES[1], key, PLAIN_HELMET))
    skin = _changed(plain, _player(BLUE, GOLD, SKIN_TONES[5], key, PLAIN_HELMET))
    parts = {"jersey": jersey, "pants": pants, "skin": skin}
    assert all(part.count() > 2000 for part in parts.values()), {k: v.count() for k, v in parts.items()}
    for name, part in parts.items():  # they only share soft edges
        own = part.copy()
        for other in parts.keys() - {name}:
            own.erase(parts[other], (0, 0))
        assert own.count() > 0.5 * part.count(), name
    face = pygame.Rect(player_art._FACES[key])
    crown = (face.centerx, face.top + 20)
    assert jersey.get_at(crown) and not pants.get_at(crown)  # the helmet is the jersey's color
    assert skin.overlap_area(pygame.Mask((40, 30), fill=True), (face.centerx - 20, face.centery - 5)) > 500  # a bare face
    bottom = player_art.player_bounds(key).bottom - 6
    grass = next(x for x in range(player_art.CANVAS[0]) if plain.get_at((x, bottom))[3] == 255)
    assert not any(part.get_at((grass, bottom)) for part in parts.values())


@pytest.mark.parametrize("key", SPRITES)
def test_only_the_headband_and_the_beanie_take_the_teams_color(key: str) -> None:
    """Not any other head's hair or face, whatever the team."""
    face = pygame.Rect(player_art._FACES[key])
    face.height = 45  # a forehead: no jersey there
    for perk in _side(key):
        one, other = (_player(color, GOLD, (1, 2, 3), key, Headwear(perk)).subsurface(face)
                      for color in (BLUE, (200, 30, 50)))
        changed = _changed(one, other).count()
        if perk in (FootballPlayerPerkKind.CLUTCH, FootballPlayerPerkKind.PICKPOCKET):
            assert changed > 900, perk
        else:
            assert changed < 60, perk


@pytest.mark.parametrize("position", tuple(FootballPosition))
def test_a_bare_heads_arms_have_the_faces_skin(position: FootballPosition) -> None:
    key = POSITION_ART[position]
    body = player_art._body(key)
    tint = body.masks[2]
    # A spot of plain skin, no shading: 127 or 128 is the color itself.
    x, y = next((x, y) for y in range(tint.get_height()) for x in range(tint.get_width())
                if tint.get_at((x, y))[0] in (127, 128) and body.base.get_at((x, y)) == (0, 0, 0, 255))
    at = (x + body.place[0], y + body.place[1])
    for perk in _side(key):
        color = _player(BLUE, GOLD, (1, 2, 3), key, Headwear(perk)).get_at(at)
        assert all(abs(a - b) <= 2 for a, b in zip(color, HEAD_SKIN[perk])), perk


def test_appearance_rejects_bad_data() -> None:
    with pytest.raises(ValueError):
        FootballPlayerAppearance("unknown", (0, 0, 0), (0, 0, 0), (0, 0, 0))
    with pytest.raises(ValueError):
        FootballPlayerAppearance("quarterback", (256, 0, 0), (0, 0, 0), (0, 0, 0))


@pytest.mark.parametrize("position", tuple(FootballPosition))
def test_highlighted_pose_is_the_stiff_arm_with_the_same_head(position: FootballPosition, monkeypatch) -> None:
    appearance = FootballPlayerAppearance(POSITION_ART[position], SKIN_TONES[4], BLUE, GOLD)
    wear = Headwear(_side(appearance.asset_key)[3])
    calls = []
    original = player_art._draft_player
    monkeypatch.setattr(player_art, "_draft_player", lambda *args: calls.append(args[:5]) or original(*args))
    surface = pygame.Surface((220, 220))
    player_art.draw_draft_player(surface, surface.get_rect(), appearance, wear=wear)
    player_art.draw_draft_player(surface, surface.get_rect(), appearance, True, wear)
    colors = uniform_colors(BLUE, GOLD)
    assert calls == [(*colors, appearance.skin, appearance.asset_key, wear),
                     (*colors, appearance.skin, "heisman" if position in OFFENSE else "heisman_left", wear)]


def test_all_eight_positions_look_different() -> None:
    sprites = [_player(BLUE, GOLD, SKIN_TONES[1], POSITION_ART[position], PLAIN_HELMET)
               for position in FootballPosition]
    looks = {_pixels(sprite) for sprite in sprites}
    looks |= {_pixels(pygame.transform.flip(sprite, True, False)) for sprite in sprites}
    assert len(sprites) == 8 and len(looks) == 16  # not even a mirror image of another


@pytest.mark.parametrize("position", tuple(FootballPosition))
def test_defenders_face_left_and_offense_faces_right_in_both_poses(position: FootballPosition) -> None:
    for key in (POSITION_ART[position], player_art.highlighted_pose(POSITION_ART[position])):
        assert player_art.faces_left(key) is (position not in OFFENSE)
        # The white face mask is on the side he looks to.
        face, sprite = pygame.Rect(player_art._FACES[key]), _player(BLUE, GOLD, SKIN_TONES[1], key, PLAIN_HELMET)
        mask = [x for y in range(face.centery, face.bottom) for x in range(face.left - 30, face.right + 30)
                if min(sprite.get_at((x, y))[:3]) > 200]
        helmet = pygame.mask.from_surface(player_art._worn(key, PLAIN_HELMET).base, 200).get_bounding_rects()[0]
        middle = helmet.centerx + player_art._worn(key, PLAIN_HELMET).place[0]
        assert mask and (sum(mask) / len(mask) > middle) is (position in OFFENSE), key


def test_every_picture_stays_loaded() -> None:
    """All of them fit their caches, so no screen loads one twice."""
    assert player_art._body.cache_info().maxsize >= len(player_art._FACES)
    assert player_art._worn.cache_info().maxsize >= sum(len(_wears(key)) for key in player_art._FACES)


def test_every_picture_is_there_once_and_is_installed_with_the_game() -> None:
    project = (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert f'"assets/{player_art._ASSET_DIR.name}/*.png"' in project
    wanted = set()
    for key in player_art._FACES:
        wanted |= {key, f"{key}-shape"}
        wanted |= {f"{key}-{name}" for name in (*HELMETS, *(perk.value for perk in _side(key)))}
    found = {path.stem for path in player_art._ASSET_DIR.iterdir()}
    assert wanted == {name for name in found if not name.endswith("_tint")}
    assert {name.removesuffix("_tint") for name in found} == wanted  # no stray tint


# -- heads on bodies --------------------------------------------------------------------------


def test_every_perk_has_a_head() -> None:
    assert set(PLAYER_PERKS) == set(HEAD_SKIN) == set(FootballPlayerPerkKind) and len(HEAD_SKIN) == 20


@pytest.mark.slow
@pytest.mark.parametrize("key", player_art._FACES)
def test_every_head_fits_every_body_and_none_is_cut_off(key: str) -> None:
    looks, bodies, wears = set(), set(), _wears(key)
    canvas = pygame.Rect((0, 0), player_art.CANVAS)
    for wear in wears:
        sprite = _player(BLUE, GOLD, SKIN_TONES[2], key, wear)
        looks.add(_pixels(sprite))
        bounds = sprite.get_bounding_rect(16)
        assert canvas.inflate(-2, -2).contains(bounds), wear  # the tallest hair has air above it
        if key != "close_up":  # that one is never shown whole
            assert player_art.FRAME.contains(bounds), wear
            assert player_art.player_bounds(key).contains(bounds), wear
        assert player_art.player_sprite(key, BLUE, GOLD, SKIN_TONES[2], wear).get_size() \
            == player_art.player_bounds(key).size
        legs = sprite.subsurface((0, 290, player_art.CANVAS[0], 138))
        bodies.add(pygame.image.tobytes(pygame.mask.from_surface(legs, 127).to_surface(), "RGB"))
        # The head and the body are one piece: no hole at the neck, no floating head.
        mask = pygame.mask.from_surface(sprite, 127)
        assert max(part.count() for part in mask.connected_components()) > 0.93 * mask.count()
    assert len(looks) == len(wears) and len(bodies) == 1  # the same body, the same size, under all


def _neck_rows(key: str, perk: FootballPlayerPerkKind) -> int:
    """How many rows of his own skin show under his chin."""
    worn, face, skin = player_art._worn(key, Headwear(perk)), pygame.Rect(player_art._FACES[key]), HEAD_SKIN[perk]
    canvas = pygame.Surface(player_art.CANVAS, pygame.SRCALPHA)
    canvas.blit(worn.base, worn.place)

    def is_skin(x: int, y: int) -> bool:
        red, green, blue, alpha = canvas.get_at((x, y))
        shade = red / skin[0]
        return alpha > 200 and red > 60 and abs(green - shade * skin[1]) < 14 and abs(blue - shade * skin[2]) < 14

    return sum(sum(is_skin(x, y) for x in range(face.left - 30, face.right + 30)) > 6
               for y in range(face.bottom, face.bottom + 50))


@pytest.mark.slow
def test_linemens_heads_sit_low_with_no_neck() -> None:
    for key in SPRITES:
        shoulders, chin = player_art._body(key).place[1], player_art._FACES[key][1] + player_art._FACES[key][3]
        necks = {perk: _neck_rows(key, perk) for perk in _side(key)}
        if key in LINEMEN:
            assert chin - shoulders > 50, key  # the chin is well below the top of the back
            necks.pop(FootballPlayerPerkKind.BOUNTY_HUNTER, None)  # his long hair is the color of his skin
            assert max(necks.values()) <= 1, (key, necks)
        elif key not in ("wide_receiver", "quarterback"):  # whose raised arms are the highest part
            assert chin - shoulders < 20, key
            assert sum(rows >= 3 for rows in necks.values()) >= 9, (key, necks)


def test_the_receivers_hands_and_ball_stay_in_front() -> None:
    """The ball, and the arm across his chin, look the same under every head."""
    sprites = [_player(BLUE, GOLD, SKIN_TONES[2], "wide_receiver", wear) for wear in _wears("wide_receiver")]
    ball = pygame.Rect(290, 95, 24, 20)
    first = _pixels(sprites[0].subsurface(ball))
    for sprite in sprites:  # (rounding: his skin tone is mixed into the soft edges)
        assert max(abs(a - b) for a, b in zip(first, _pixels(sprite.subsurface(ball)))) <= 8
    leather = [sprites[0].get_at((x, y)) for x in range(ball.left, ball.right) for y in range(ball.top, ball.bottom)]
    assert sum(color.a == 255 and color.r > 1.6 * color.g for color in leather) > 0.25 * len(leather)
    for perk in _side("wide_receiver"):
        elbow = _player(BLUE, GOLD, (1, 2, 3), "wide_receiver", Headwear(perk)).get_at((190, 190))
        shade = elbow[0] / HEAD_SKIN[perk][0]
        assert all(abs(a - shade * b) < 12 for a, b in zip(elbow, HEAD_SKIN[perk])), perk


@pytest.mark.parametrize("position", tuple(FootballPosition))
def test_close_ups_hold_the_whole_head_and_look_alike_at_every_position(position: FootballPosition) -> None:
    key = POSITION_ART[position]
    other = "quarterback" if position in OFFENSE else "cornerback"
    for wear in _wears(key):
        head, same = (player_art.player_head(FootballPlayerAppearance(k, SKIN_TONES[2], BLUE, GOLD), 60, wear)
                      for k in (key, other))
        assert head.get_size() == (60, 60) and _pixels(head) == _pixels(same)
        assert head.get_at((0, 0))[3] == 0 and head.get_at((59, 0))[3] == 0
        middle = [x for x in range(60) if head.get_at((x, 30))[3] > 127]
        assert 12 <= len(middle) <= 58 and 20 <= sum(middle) / len(middle) <= 40, wear
    # Crown to chin, the face is inside with room to spare.
    face, scale = player_art._FACES[key], 60 / player_art.HEAD_CROP
    assert face[2] * scale < 45 and (face[3] + player_art._UNDER_CHIN) * scale < 56


# -- helmets --------------------------------------------------------------------------------


def _drafted(position: FootballPosition, *perks, transfer=None) -> FootballPlayer:
    return FootballPlayer("Name", position, 53, 0.06, 0.5, perks=perks, transfer=transfer)


def test_only_transfers_wear_helmets() -> None:
    for position in FootballPosition:
        side = _side(POSITION_ART[position])
        for perk, other in zip(side, (*side[1:], side[0])):
            assert worn_by(_drafted(position, perk)) == Headwear(perk)
            assert worn_by(_drafted(position, perk, transfer=FootballTransferTier.RARE)) == RARE
            assert worn_by(_drafted(position, perk, other, transfer=FootballTransferTier.VERY_RARE)) == VERY_RARE
    assert worn_by(_drafted(FootballPosition.QB)) == PLAIN_HELMET  # a hand-built roster's


def _gear(key: str, plain: pygame.Surface, worn: pygame.Surface) -> dict:
    """The colors a Transfer's helmet adds to a plain one, and how often."""
    changed, near = _changed(plain, worn), pygame.Rect(player_art._FACES[key]).inflate(80, 40)
    counts: dict = {}
    for x, y in ((x, y) for y in range(player_art.CANVAS[1]) for x in range(player_art.CANVAS[0])
                 if changed.get_at((x, y))):
        assert near.collidepoint(x, y)
        color = tuple(worn.get_at((x, y)))[:3]
        counts[color] = counts.get(color, 0) + 1
    return counts


@pytest.mark.slow
@pytest.mark.parametrize("key", SPRITES)
def test_a_stripe_and_a_star_tell_the_transfers_apart_on_every_team_color(key: str) -> None:
    def close(counts: dict, wanted) -> int:
        return sum(n for color, n in counts.items() if all(abs(a - b) < 12 for a, b in zip(color, wanted)))

    for primary in ((10, 12, 20), (200, 206, 214), (245, 245, 245), (212, 160, 40), (255, 220, 40)):
        colors = uniform_colors(primary, (150, 30, 40))
        plain, rare, very = (_player(*colors, SKIN_TONES[2], key, wear) for wear in (PLAIN_HELMET, RARE, VERY_RARE))
        silver, gold = _gear(key, plain, rare), _gear(key, plain, very)
        light, dark = (232, 238, 246), (20, 15, 28)
        assert close(silver, light) > 100, primary
        assert close(gold, (255, 204, 58)) > 200, primary
        assert close(gold, light) < 5
        if primary != (10, 12, 20):  # dark edges, so a silver stripe shows on white and a gold star on gold
            assert close(silver, dark) > 60 and close(gold, dark) > 1.5 * close(silver, dark), primary
        # The face is the same one.
        face = pygame.Rect(player_art._FACES[key])
        front = face.left + 15 if player_art.faces_left(key) else face.right - 55
        face = pygame.Rect(front, face.centery + 12, 40, face.height // 2 - 20)
        assert _pixels(plain.subsurface(face)) == _pixels(rare.subsurface(face)) == _pixels(very.subsurface(face))


def test_a_plain_helmet_has_no_stripe() -> None:
    """One in the second color would look like a Transfer's on a gold team."""
    for key in SPRITES:
        face = pygame.Rect(player_art._FACES[key])
        crown = (face.left - 20, face.top, face.width + 40, 40)
        one, two = (_player(BLUE, second, SKIN_TONES[2], key, PLAIN_HELMET).subsurface(crown)
                    for second in (GOLD, (240, 240, 240)))
        assert _pixels(one) == _pixels(two), key


@pytest.mark.parametrize("height", (79, 94))  # the shop's portrait, over two lines of text or one
@pytest.mark.parametrize("position", tuple(FootballPosition))
def test_a_transfer_cards_tag_and_ribbon_never_cover_the_face_stripe_or_star(position, height) -> None:
    from src.ui.football_shop_card_paint import TAG_ROOM, transfer_badge_rect
    from src.ui.football_transfer_view import draw_transfer_ribbon

    pygame.font.init()
    art = pygame.Rect(0, 0, 78, height)
    key = POSITION_ART[position]
    box = art.inflate(-4, -6).move(TAG_ROOM if position in OFFENSE else -TAG_ROOM, 0)
    look = FootballPlayerAppearance(key, SKIN_TONES[2], BLUE, GOLD)
    plain, rare, very = (pygame.Surface(art.size) for _ in range(3))
    for surface, wear in ((plain, PLAIN_HELMET), (rare, RARE), (very, VERY_RARE)):
        player_art.draw_draft_player(surface, box, look, wear=wear)
    badge = transfer_badge_rect(art, position)
    ribbon = draw_transfer_ribbon(pygame.Surface(art.size), art, FootballTransferTier.RARE)
    gear = _changed(plain, rare)
    gear.draw(_changed(plain, very), (0, 0))
    face = player_art.draft_face_box(box, key)
    assert art.contains(badge) and gear.count() > 20
    for tag in (badge, ribbon):
        assert not tag.colliderect(face)
        assert not gear.overlap_area(pygame.Mask(tag.size, fill=True), tag.topleft)


# -- the original uniforms the script starts from (plan step 24B) -------------------------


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


# -- the script -------------------------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize("key", player_art._FACES)
def test_the_script_rebuilds_every_picture_exactly(key: str, tmp_path: Path) -> None:
    script = runpy.run_path(str(SCRIPT))
    assert set(script["POSES"]) == set(player_art._FACES) and script["WINDOW"].size == player_art.CANVAS
    assert script["OUTPUT"] == player_art._ASSET_DIR.resolve()
    script["build_body"](key, tmp_path)
    for name in (*script["POSES"][key].heads, *HELMETS):
        script["build_look"](key, name, tmp_path)
    script["build_shape"](key, tmp_path)
    built = {path.name for path in tmp_path.iterdir()}
    assert built == {path.name for path in player_art._ASSET_DIR.iterdir()
                     if path.name.removesuffix(".png").removesuffix("_tint").split("-")[0] == key}
    for name in built:
        assert _pixels(pygame.image.load(tmp_path / name)) == _pixels(pygame.image.load(player_art._ASSET_DIR / name)), name
    assert script["face_place"](key) == player_art._FACES[key]


def test_the_scripts_skin_tones_are_the_games() -> None:
    heads = runpy.run_path(str(SCRIPT))["HEADS"]
    assert {name: head.skin for name, head in heads.items()} == {perk.value: tone for perk, tone in HEAD_SKIN.items()}


def test_nothing_uses_the_frozen_reference_look() -> None:
    root = Path(__file__).parents[1]
    for path in (*root.glob("src/**/*.py"), *root.glob("scripts/*.py")):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(import|from) (look|uniforms)\b", text, re.MULTILINE), path
