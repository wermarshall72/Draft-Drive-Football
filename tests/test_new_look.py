"""The new look and card art (plan step 22J): team colors only where they belong, the
user's players in the team's colors, the twelve diagrams and nine bonus pictures,
variants and their rings and counts, the hover boxes, and what stays secret."""

from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_decks import BONUS_CARD_CATALOG, DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    FootballBonusCardAction,
    FootballCardEffect,
    FootballCardFamily,
    FootballCardUpgrade,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTeamSide,
)
from src.ui import football_card_art as art
from src.ui.football_card_boxes import card_boxes, place_boxes
from src.ui.football_card_faces import copy_face, draw_card_face, play_face, shop_face
from src.ui.football_card_tags import EFFECT_TEXT, OFF, ON, TAG_TEXT, CardTag, plain_tag
from src.ui.football_card_variants import (
    DISC_COLORS,
    EFFECT_SYMBOLS,
    GLYPHS,
    NARROW_SIDE,
    SIDE,
    UPGRADE_NAMES,
    UPGRADE_SYMBOLS,
    UPGRADE_TEXT,
    big_symbol,
    card_variants,
    draw_variant_row,
    symbol_image,
)
from src.ui.football_match_hand import MAX_CARD_WIDTH, MIN_CARD_WIDTH, SECRET_DEFENSE_LINE, layout_groups
from src.ui.football_match_layout import HAND_RECT, STRIP_RECT
from src.ui.football_ui_kit import text_audit
from src.ui.style import (
    CARD_BONUS_ART,
    CARD_PASS_ART,
    CARD_RUN_ART,
    TITLE_FLIP_MS,
    DIAGRAM_O,
    DIAGRAM_X,
    YELLOW,
)
from src.ui.team_colors import _contrast, uniform_colors
from tests.perk_helpers import with_hand
from tests.test_football_desktop import (
    _activate,
    _draft_to_shop,
    _new_desktop,
    _start_run,
    _surface,
)
from tests.test_football_perk_ui import _scenario, _select, _show

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
BOTH = tuple(FootballCardUpgrade)
WHITE = pygame.Color("white")


@pytest.fixture(autouse=True)
def _fonts() -> None:
    pygame.font.init()


def _pixels(surface: pygame.Surface) -> set[tuple[int, int, int]]:
    width, height = surface.get_size()
    return {tuple(surface.get_at((x, y)))[:3] for x in range(width) for y in range(height)
            if surface.get_at((x, y)).a}


# -- team colors --------------------------------------------------------------------------

def _wear(desktop, primary: str, secondary: str) -> None:
    """Change the profile's colors, as Settings does."""
    from src.ui.team_colors import use_team_color
    from src.ui.theme import Theme

    desktop.run_screen.theme = replace(desktop.run_screen.theme, primary=pygame.Color(primary),
                                       secondary=pygame.Color(secondary))
    assert isinstance(desktop.run_screen.theme, Theme)
    use_team_color(primary, secondary)


def _changed(desktop, draw) -> pygame.mask.Mask:
    """The pixels that change with the team's colors."""
    shots = []
    for colors in (("navy", "gold"), ("darkgreen", "white")):
        _wear(desktop, *colors)
        shots.append(draw().copy())
    difference = pygame.mask.from_threshold(shots[0], (0, 0, 0, 255), (1, 1, 1, 255), shots[1])
    difference.invert()
    return difference


def _count(mask: pygame.mask.Mask, rect: pygame.Rect) -> int:
    return mask.overlap_area(pygame.mask.Mask(rect.size, fill=True), rect.topleft)


def _screen(desktop):
    def draw() -> pygame.Surface:
        surface = _surface()
        desktop.router.draw(surface)
        return surface
    return draw


@pytest.mark.slow
@pytest.mark.usefixtures("tips_seen")
def test_team_colors_show_only_on_the_users_players_in_the_shop_and_reviews(tmp_path: Path, monkeypatch) -> None:
    """The shop's frames, title bars, cards, and buttons, the Playbook, the pause menu,
    and the Depth Chart's frame look the same for every team."""
    now = [1_000_000]
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now[0])
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _draft_to_shop(desktop)
    draw = _screen(desktop)

    def land() -> None:
        """Let the title that just opened flip into place."""
        draw()
        now[0] += TITLE_FLIP_MS

    land()
    run = desktop.run_screen
    changed = _changed(desktop, draw)
    # Only the player tiles and the TEAM cards' portraits.
    players = [button.rect for button in run.buttons if button.variant == "shop-tile"
               or getattr(button, "section", None) is not None and button.section.name == "TEAM"]
    assert players and changed.count() > 0
    assert sum(_count(changed, rect) for rect in players) == changed.count()
    _activate(desktop, "PLAYBOOK")
    land()
    assert _changed(desktop, draw).count() == 0
    run._leave_shop_review()
    _activate(desktop, "DEPTH CHART")
    land()
    changed = _changed(desktop, draw)
    assert changed.count() > 0  # its players
    frame = pygame.Rect(0, 0, 1280, 90)
    assert _count(changed, frame) == 0
    assert _count(changed, pygame.Rect(0, 0, 14, 720)) == _count(changed, pygame.Rect(1266, 0, 14, 720)) == 0


def test_team_colors_stay_out_of_the_deck_boxes_and_cards_in_a_match(tmp_path: Path) -> None:
    desktop, _controller, simulator = _scenario(tmp_path)
    _select(simulator, "stop_inside_run_dl")
    with_hand(simulator, A, ("deep_pass_qb", "breather", "outside_run_qb_later_downs"))
    _show(desktop)
    screen = desktop.run_screen.match_screen
    changed = _changed(desktop, _screen(desktop))
    assert changed.count() > 0  # the scoreboard, the end zone, and the card backs
    assert _count(changed, HAND_RECT) == 0 and _count(changed, STRIP_RECT) == 0
    for title in (pygame.Rect(16, 484, 196, 50), pygame.Rect(1068, 484, 196, 50)):
        assert _count(changed, title) == 0
    screen.open_pause()
    surface = _surface()
    desktop.router.draw(surface)
    boxes = [button.rect for button in desktop.run_screen.buttons]
    panel = boxes[0].unionall(boxes[1:]).inflate(20, 20)
    assert _count(_changed(desktop, _screen(desktop)), panel) == 0


@pytest.mark.usefixtures("tips_seen")
def test_players_wear_the_profile_colors_even_from_an_old_save(tmp_path: Path) -> None:
    """The colors come from the profile when drawing: the saved run keeps each player's
    old random jersey, is not rewritten, and still loads."""
    from src.engine.football_controller import FootballGameController
    from src.ui import player_art

    desktop = _new_desktop(tmp_path, primary="navy", secondary="gold")
    _start_run(desktop)
    _draft_to_shop(desktop)
    saved = desktop.football_controller.to_save_data()
    restored = FootballGameController.from_save_data(saved)
    desktop.run_screen.state = restored.state
    worn = uniform_colors((0, 0, 128), (255, 215, 0))
    look = restored.state.player_appearances[FootballPosition.QB]
    assert player_art.jersey_colors(look) == worn != (look.primary, look.secondary)
    surface = _surface()
    desktop.router.draw(surface)
    strip = next(b.rect for b in desktop.run_screen.buttons if b.variant == "shop-tile")
    before = surface.subsurface(strip).copy()
    _wear(desktop, "darkgreen", "white")
    desktop.router.draw(surface)
    assert pygame.image.tobytes(before, "RGB") != pygame.image.tobytes(surface.subsurface(strip), "RGB")
    assert restored.to_save_data() == saved


@pytest.mark.parametrize("colors", (((0, 0, 20), (10, 10, 30)), ((200, 30, 30), (190, 20, 40)),
                                    ((250, 250, 250), (255, 255, 200)), ((0, 0, 0), (0, 0, 0))))
def test_dark_or_alike_team_colors_stay_readable_on_a_uniform(colors) -> None:
    first, second = uniform_colors(*colors)
    assert _contrast(first, second) >= 2.0


# -- card art -----------------------------------------------------------------------------

def test_there_are_eight_different_diagrams_and_nine_bonus_pictures() -> None:
    assert len(art.DIAGRAMS) == 8
    assert {art.play_kind(family, defense=defense) for family in FootballCardFamily
            for defense in (False, True)} == set(art.DIAGRAMS)
    for width, rows in ((art.GRID_WIDTH, art.GRID_HEIGHT), (31, 34)):
        images = {pygame.image.tobytes(art.diagram(kind, CARD_RUN_ART, width, rows), "RGBA")
                  for kind in art.DIAGRAMS}
        assert len(images) == 8
    pictures = {pygame.image.tobytes(art.bonus_picture(action, 100, 100), "RGBA")
                for action in FootballBonusCardAction}
    assert len(pictures) == len(BONUS_CARD_CATALOG) == 9


@pytest.mark.parametrize("kind", art.DIAGRAMS)
def test_diagrams_are_sharp_cached_and_their_xs_never_touch(kind: str) -> None:
    image = art.diagram(kind, CARD_PASS_ART)
    assert image is art.diagram(kind, CARD_PASS_ART)  # cached
    colors = _pixels(image)
    assert len(colors) <= 4  # X's, O's, faded marks, and the line: nothing smoothed
    assert tuple(DIAGRAM_X[:3]) in colors and tuple(DIAGRAM_O[:3]) in colors
    for x in range(0, image.get_width(), 2):
        for y in range(0, image.get_height(), 2):
            assert image.get_at((x, y)) == image.get_at((x + 1, y + 1))
    for width in range(24, art.GRID_WIDTH + 1):
        for rows in range(art.min_rows(kind), art.GRID_HEIGHT + 1):
            boxes = art.diagram_x_boxes(kind, width, rows)
            assert len(boxes) >= 2
            for index, box in enumerate(boxes):
                assert not any(box.inflate(2, 2).colliderect(other) for other in boxes[index + 1:]), (width, rows)


def test_art_is_red_for_runs_blue_for_passes_and_teal_for_bonus_cards() -> None:
    runs = {FootballCardFamily.OUTSIDE_RUN, FootballCardFamily.OUTSIDE_RUN, FootballCardFamily.INSIDE_RUN}
    for definition in (*OFFENSIVE_PLAY_CATALOG.values(), *DEFENSIVE_SCHEME_CATALOG.values()):
        assert shop_face(definition).art == (CARD_RUN_ART if definition.family in runs else CARD_PASS_ART)
    assert {tuple(shop_face(card).art) for card in BONUS_CARD_CATALOG.values()} == {tuple(CARD_BONUS_ART)}


def test_a_title_never_overlaps_its_diagram() -> None:
    for card_id, offensive in ((*((c, True) for c in OFFENSIVE_PLAY_CATALOG),
                                *((c, False) for c in DEFENSIVE_SCHEME_CATALOG))):
        face = copy_face(FootballCardCopy("copy", card_id, BOTH), offensive)
        for width in (MIN_CARD_WIDTH, 84, 100, MAX_CARD_WIDTH):
            surface = pygame.Surface((width + 20, 230))
            with text_audit() as records:
                layout = draw_card_face(surface, pygame.Rect(10, 10, width, 202), face, edge=WHITE)
            title = pygame.Rect(records[0][1]).unionall(
                [box for _text, box, _c in records if layout.name.contains(box.inflate(0, -6))])
            for x in range(layout.art.left, layout.art.right):  # no X or O mark up to the title's end
                for y in range(title.top + 4, layout.name.bottom - 2):
                    assert surface.get_at((x, y))[:3] not in (tuple(DIAGRAM_X[:3]), tuple(DIAGRAM_O[:3]))
            if width in (84, 100):
                break


# -- variants -----------------------------------------------------------------------------

def test_every_variant_has_its_own_symbol_and_one_sentence() -> None:
    assert set(EFFECT_SYMBOLS) == set(EFFECT_TEXT) == set(TAG_TEXT) == set(FootballCardEffect)
    assert set(UPGRADE_SYMBOLS) == set(UPGRADE_NAMES) == set(UPGRADE_TEXT) == set(FootballCardUpgrade)
    symbols = {*EFFECT_SYMBOLS.values(), *UPGRADE_SYMBOLS.values()}
    assert symbols == set(GLYPHS) == set(DISC_COLORS) and len(symbols) == 12
    for rows in GLYPHS.values():
        assert len(rows) == 12 and {len(row) for row in rows} == {12}
    for side in (SIDE, NARROW_SIDE):
        assert len({pygame.image.tobytes(symbol_image(symbol, side), "RGBA") for symbol in symbols}) == 12
    assert len({pygame.image.tobytes(big_symbol(symbol), "RGBA") for symbol in symbols}) == 12
    for sentence in (*EFFECT_TEXT.values(), *UPGRADE_TEXT.values()):
        assert sentence.count(".") == 1 and sentence.endswith(".")


def _row(tag: CardTag | None, upgrades=(), *, live: bool = True, lit: bool = False):
    surface = pygame.Surface((120, 60))
    with text_audit() as records:
        rects = draw_variant_row(surface, card_variants(tag, upgrades, live=live), (10, 10), lit=lit)
    return surface, rects, [text for text, _r, _c in records]


def test_the_gold_ring_and_counts_follow_the_snap() -> None:
    effect = FootballCardEffect.GROWS
    ring = (10 - 2 + (SIDE + 4) // 2, 10 - 2)  # the top of the ring, just above the symbol
    for state, count, live, ringed in ((ON, 2, True, True), (OFF, 2, True, False), (OFF, 0, True, False),
                                       ("plain", 0, False, False)):
        for lit in (False, True):  # at rest too
            surface, rects, texts = _row(CardTag("GROWS", state, effect, count), BOTH, live=live, lit=lit)
            assert len(rects) == 3 and rects[0].left < rects[1].left < rects[2].left
            assert (surface.get_at(ring)[:3] == tuple(YELLOW[:3])) is ringed
            assert texts == ([f"+{count}"] if count else [])
    # Muted at rest in a match; in full color when lit, and always outside a match.
    rest, bright = _row(None, BOTH)[0], _row(None, BOTH, lit=True)[0]
    shop = _row(None, BOTH, live=False)[0]
    assert pygame.image.tobytes(shop, "RGB") == pygame.image.tobytes(bright, "RGB")
    assert pygame.image.tobytes(rest, "RGB") != pygame.image.tobytes(bright, "RGB")


def test_effect_comes_first_then_upgrades_in_every_face() -> None:
    definition = OFFENSIVE_PLAY_CATALOG["outside_run_qb_later_downs"]
    names = [variant.name for variant in shop_face(definition, upgrades=BOTH).variants]
    assert names == ["3RD & 4TH DOWN", "POWER UPGRADE", "NO-TIRE UPGRADE"]
    assert all(not variant.live for variant in shop_face(definition, upgrades=BOTH).variants)
    face = copy_face(FootballCardCopy("copy", "outside_run_qb_later_downs", BOTH), True)
    assert [variant.name for variant in face.variants] == names and all(v.live for v in face.variants)


# -- hover boxes --------------------------------------------------------------------------

def test_hover_boxes_hold_the_card_then_each_variant() -> None:
    definition = OFFENSIVE_PLAY_CATALOG["outside_run_qb_later_downs"]
    tag = replace(plain_tag(definition), effect=FootballCardEffect.GROWS, count=3, state=ON)
    boxes = card_boxes(definition, card_variants(tag, BOTH))
    assert [box.title for box in boxes] == ["OUTSIDE RUN", "GROWS +3", "POWER UPGRADE", "NO-TIRE UPGRADE"]
    assert [box.symbol for box in boxes] == [None, "sprout", "arm", "full"]
    assert [box.active for box in boxes] == [False, True, False, False]
    assert all(len(box.lines) == 1 for box in boxes[1:])


def test_hover_boxes_never_cover_the_card_or_leave_the_window() -> None:
    window = pygame.Rect(0, 0, 1280, 720)
    longest = max(OFFENSIVE_PLAY_CATALOG.values(), key=lambda d: len(d.description))
    live = ("~12 yds expected", "~12% incomplete", "28s clock", "QB 2 bars: 50% power",
            "MOTION JUMP +8", SECRET_DEFENSE_LINE)
    boxes = card_boxes(longest, card_variants(CardTag("GROWS", ON, FootballCardEffect.GROWS), BOTH),
                       rarity=None, estimate=live)
    anchors = []
    for count in range(1, 9):
        for defense in (2, 5):
            for group in layout_groups(HAND_RECT, count, defense, {}):
                anchors += [(rect, HAND_RECT) for rect in (*group.card_rects, group.active_slot) if rect]
    for left in range(20, 1080, 40):  # shop, Playbook, and pile popup cards
        anchors += [(pygame.Rect(left, top, width, height), None)
                    for top in (90, 220, 430) for width, height in ((196, 194), (198, 243), (125, 200))]
    for anchor, area in anchors:
        for shown in (boxes, boxes[:1]):
            rects = place_boxes(shown, anchor, window, area=area)
            assert len(rects) == len(shown)
            for index, rect in enumerate(rects):
                assert window.contains(rect), (anchor, rect)
                assert not rect.colliderect(anchor), (anchor, rect)
                assert not any(rect.colliderect(other) for other in rects[index + 1:])
                if area is not None:
                    assert not rect.colliderect(STRIP_RECT), (anchor, rect)


def _hover(desktop, screen, rect: pygame.Rect, now: list[int]):
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=rect.center))
    desktop.router.draw(_surface())
    now[0] += 600
    with text_audit() as records:
        desktop.router.draw(_surface())
    return [text for text, box, _c in records if any(r.contains(box) for r in screen.card_tip_rects)]


def test_every_hand_card_opens_its_boxes_even_when_it_cannot_be_played(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(tmp_path)
    _select(simulator, "stop_deep_pass_s")
    with_hand(simulator, A, ("deep_pass_qb", "outside_run_qb_later_downs", "breather"))
    now = [50_000]
    screen = desktop.run_screen.match_screen
    screen.clock = lambda: now[0]
    _show(desktop)
    cards = screen.hand.hover_cards
    assert {card.group for card in cards} == {"offense", "defense"}
    for card in cards:
        texts = _hover(desktop, screen, card.rect, now)
        assert texts, card.key
        bonus = card.card.card_id in BONUS_CARD_CATALOG and card.group == "offense"
        plays = card.group == "offense" and not bonus
        assert (SECRET_DEFENSE_LINE in texts) is plays, (card.key, texts)
        assert any("yds expected" in text for text in texts) is plays


def test_the_active_call_slot_opens_its_boxes(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(tmp_path, possession=B)
    screen = desktop.run_screen.match_screen
    now = [50_000]
    screen.clock = lambda: now[0]
    _select(simulator, "stop_deep_pass_s")
    _show(desktop)
    slot = next(card for card in screen.hand.hover_cards if card.in_force)
    texts = _hover(desktop, screen, slot.rect, now)
    assert "STOP DEEP PASS" in texts and "COMMON" in texts
    assert not any(rect.colliderect(slot.rect) for rect in screen.card_tip_rects)


def test_pile_popup_cards_open_their_boxes_and_clicks_do_nothing(tmp_path: Path) -> None:
    from src.ui.football_match_popups import PILE_CARD_VARIANT

    desktop, controller, simulator = _scenario(tmp_path)
    _select(simulator, "stop_inside_run_dl")
    screen = desktop.run_screen.match_screen
    now = [50_000]
    screen.popup.inspect.clock = lambda: now[0]
    _show(desktop)
    screen.open_pile("offense_draw")
    desktop.router.draw(_surface())
    cards = [button for button in desktop.run_screen.buttons if button.variant == PILE_CARD_VARIANT]
    assert cards and desktop.run_screen.buttons[0].label == "CLOSE [ESC]"
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=cards[0].rect.center))
    desktop.router.draw(_surface())
    now[0] += 600
    desktop.router.draw(_surface())
    boxes = screen.popup.inspect.box_rects
    assert boxes and not any(rect.colliderect(cards[0].rect) for rect in boxes)
    state = controller.state
    cards[0].action()
    assert controller.state == state and screen.popup.open
    desktop.router.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(5, 5)))
    desktop.router.draw(_surface())
    assert screen.popup.inspect.box_rects == ()


# -- the hand -----------------------------------------------------------------------------

def test_hand_cards_leave_yards_to_the_hover_box() -> None:
    definition = OFFENSIVE_PLAY_CATALOG["deep_pass_qb"]
    face = play_face(definition, clock="32S", bars={p: 4.0 for p in (definition.lead,)}, live=True)
    with text_audit() as records:
        draw_card_face(pygame.Surface((140, 230)), pygame.Rect(10, 10, 116, 202), face, edge=WHITE)
    assert [text for text, _r, _c in records] == ["DEEP PASS", "QB", "32S"]
    shop = shop_face(definition)
    assert shop.yards and shop.clock == "28S"


# -- secrets ------------------------------------------------------------------------------

@pytest.mark.usefixtures("player_perks_on")
def test_read_keys_shows_the_rivals_effects_but_never_its_upgrades(tmp_path: Path) -> None:
    desktop, controller, simulator = _scenario(
        tmp_path, (FootballPlayerPerkKind.READ_KEYS,), (), possession=B)
    _show(desktop)
    shots = []
    for upgrades in ((), BOTH):
        hand = tuple(FootballCardCopy(f"rival-{index}", card_id, upgrades)
                     for index, card_id in enumerate(("outside_run_qb_later_downs", "deep_pass_qb", "inside_run_rb")))
        simulator.state = replace(simulator.state, team_b_offense_deck=FootballDeckState(hand, hand=hand))
        desktop.run_screen.state = controller.state
        surface = _surface()
        desktop.router.draw(surface)
        shots.append(pygame.image.tobytes(surface, "RGB"))
    assert shots[0] == shots[1]
    plain = tuple(replace(card, card_id="outside_run_qb") if card.card_id == "outside_run_qb_later_downs" else card
                  for card in simulator.state.team_b_offense_deck.hand)
    simulator.state = replace(simulator.state, team_b_offense_deck=FootballDeckState(plain, hand=plain))
    desktop.run_screen.state = controller.state
    surface = _surface()
    desktop.router.draw(surface)
    assert pygame.image.tobytes(surface, "RGB") != shots[0]  # its effect did show


def test_the_rivals_call_changes_nothing_on_the_screen_or_in_the_boxes(tmp_path: Path) -> None:
    """The match screen with a card's boxes open is the same pixel for pixel whatever
    the rival called, special or not."""
    desktop, controller, simulator = _scenario(tmp_path)
    _select(simulator, "stop_deep_pass_s")
    with_hand(simulator, A, ("deep_pass_qb", "outside_run_qb_later_downs", "inside_run_rb"))
    now = [50_000]
    screen = desktop.run_screen.match_screen
    screen.clock = lambda: now[0]
    _show(desktop)
    _hover(desktop, screen, screen.hand.hover_cards[0].rect, now)
    shots = set()
    for call in ("stop_deep_pass_s", "stop_deep_pass_s_strong_early", "stop_inside_run_dl", "stop_short_pass_lb", "stop_outside_run_cb_tires"):
        simulator.state = replace(
            simulator.state, current_drive_defensive_scheme=DEFENSIVE_SCHEME_CATALOG[call].action)
        desktop.run_screen.state = controller.state
        surface = _surface()
        desktop.router.draw(surface)
        assert screen.card_tip_rects
        shots.add(pygame.image.tobytes(surface, "RGB"))
    assert len(shots) == 1
