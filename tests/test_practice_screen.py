"""The PRACTICE MATCH screens: what shows, what the buttons say, and that nothing is saved."""

import json
import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.engine.football_enums import FootballCardFamily as F
from src.engine.practice_match import DriveEnd, Event, Matchup, Phase, Result, Scene, Side
from src.engine.practice_rules import (
    LEADS, PLAYS, PracticeCard, PracticeEffect as E, Rating, Situation, even_card, pushed, read_card, read_scheme,
)
from src.engine.practice_teams import TEAMS
from src.profile import ProfileController
from src.ui import practice_card, practice_screen
from src.ui.application import DesktopApplication
from src.ui.football_ui_kit import text_audit
from src.ui.practice_card import (
    EFFECT_COLORS, PLAYER_NAMES, RATING_COLORS, SIZE, draw_practice_card, green_box, hover_lines, matrix_squares, pattern,
)
from src.ui.practice_panels import DEFENDER_NAMES
from src.ui.practice_field import BEATEN_WORDS, kick_moment, play_moment
from src.ui.style import GREEN, RED_TEXT, WHITE
from src.ui.theme import relative_luminance

LONG_NAME = "Mountain State University"


class Practice:
    """The real application on the practice screen, with a clock the test moves."""

    def __init__(self, folder: Path, name: str = "Owls", seed: int = 6) -> None:
        self.folder, self.time = folder, 0
        controller = ProfileController(folder / "profile.json")
        controller.create_profile(name, "navy", "gold")
        self.app = DesktopApplication(controller, seed_factory=lambda: 42)
        self.screen = self.app.practice_screen
        self.screen.new_seed = lambda: seed
        self.screen.clock = lambda: self.time
        self.surface = pygame.Surface((1280, 720))
        self.app.navigate("practice")

    def draw(self) -> list[str]:
        with text_audit() as records:
            self.app.router.draw(self.surface)
        self.records = records
        return [text for text, _rect, _container in records]

    def labels(self) -> list[str]:
        self.draw()
        return [button.label for button in self.screen.buttons]

    def press(self, label: str) -> None:
        self.draw()
        shown = self.app.router.current.buttons  # whichever screen is open
        next(button for button in shown if button.label == label).action()

    def click(self, position) -> None:
        for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            self.app.router.handle_event(pygame.event.Event(kind, pos=position, button=1))

    def start(self, team: str = "BALANCED") -> None:
        self.press(team)
        if self.screen.intro:
            self.press("GOT IT")

    def to_phase(self, phase: Phase) -> None:
        """Play (without waiting) until the screen asks for ``phase``."""
        for _ in range(400):
            self.screen.skip()
            match, notice = self.screen.match, self.screen.notice
            self.draw()
            if notice is None and match.phase is phase:
                return
            assert match.phase is not Phase.OVER, "the match ended first"
            self.screen.buttons[0].action()
        raise AssertionError("never reached")


@pytest.fixture
def practice(tmp_path) -> Practice:
    return Practice(tmp_path)


def test_the_menu_opens_it_and_back_and_escape_leave(practice):
    practice.app.navigate("main_menu")
    practice.press("PRACTICE MATCH")
    assert practice.app.router.current_id == "practice"
    assert practice.labels() == ["BALANCED", "RUN", "PASS", "BACK"]
    practice.app.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode="", mod=0))
    assert practice.app.router.current_id == "main_menu"


def test_setup_shows_the_rival_and_its_two_labels(practice):
    texts = practice.draw()
    rival = practice.screen.rival
    assert rival.identity.name.upper() in texts and set(rival.labels) <= set(texts)
    assert not any("COACH" in text.upper() for text in texts)


def test_the_picture_page_shows_once_until_tips_are_reset(practice):
    practice.press("RUN")
    texts = practice.draw()
    assert practice.screen.intro and "PICK A PLAY. IT LANDS IN THE GREEN BOX." in texts
    practice.press("GOT IT")
    assert practice.labels() in (["KICKOFF"], ["RETURN"])
    assert json.loads(practice.app.settings_path.read_text())["practice_green_box_seen"] is True
    practice.app.navigate("main_menu")
    practice.press("PRACTICE MATCH")
    practice.press("RUN")
    assert not practice.screen.intro
    practice.app.reset_tips()
    practice.app.navigate("main_menu")
    practice.press("PRACTICE MATCH")
    practice.press("RUN")
    assert practice.screen.intro


@pytest.mark.slow
def test_a_practice_match_never_touches_the_profile_or_a_save(practice):
    profile = (practice.folder / "profile.json").read_bytes()
    before = {path: path.read_bytes() for path in practice.app.settings_path.parent.rglob("*") if path.is_file()}
    practice.start()
    while practice.screen.match.phase is not Phase.OVER:
        practice.screen.skip()
        if practice.screen.match.phase is not Phase.OVER:
            practice.draw()
            practice.screen.buttons[0].action()
    practice.screen.skip()
    assert practice.labels() == ["PLAY AGAIN", "MAIN MENU"]
    assert (practice.folder / "profile.json").read_bytes() == profile
    after = {path: path.read_bytes() for path in practice.app.settings_path.parent.rglob("*") if path.is_file()}
    changed = {path.name for path in after if before.get(path) != after[path]}
    assert changed <= {practice.app.settings_path.name}
    practice.press("PLAY AGAIN")
    assert practice.screen.match is None and practice.app.router.current_id == "practice"


@pytest.mark.slow
@pytest.mark.parametrize("team, name, seed", [("BALANCED", "Owls", 6), ("RUN", LONG_NAME, 2), ("PASS", "W" * 24, 9)])
def test_every_screen_of_a_match_fits_its_text_and_never_names_the_rivals_scheme(tmp_path, team, name, seed):
    practice = Practice(tmp_path, name, seed)
    screen, page, kinds = practice.screen, pygame.Rect(0, 0, 1280, 720), set()

    def check():
        texts = practice.draw()
        for text, rect, container in practice.records:
            assert container.contains(rect), (text, rect, container)
            assert page.contains(rect), text
            assert "..." not in text and "COUNTER" not in text.upper()
            if screen.match is not None and screen.match.phase is not Phase.SCHEME and not screen.rival_drive:
                assert "SCHEME" not in text.upper() or text in ("Next scheme stops +2", "AGAINST THEIR SCHEME")
        return texts

    check()
    practice.press(team)
    check()
    practice.start(team) if screen.match is None else screen.intro and practice.press("GOT IT")
    turn = 0
    while True:
        check()
        if screen.queue:
            kinds.add((screen.queue[0].kind, screen.queue[0].side))
            practice.time += 500
        elif screen.match.phase is Phase.OVER:
            break
        else:
            turn += 1
            buttons = [button for button in screen.buttons if button.label not in ("PAUSE", "PLAYBOOK")]
            for index in range(len(buttons)):
                screen.pointer, screen.hover_index = True, index
                check()
            screen.buttons[turn % len(buttons)].action()
    assert {("play", Side.YOU), ("play", Side.RIVAL), ("kickoff", Side.YOU), ("kickoff", Side.RIVAL)} <= kinds


def test_the_offense_screen_shows_each_cards_numbers_without_hovering(practice):
    practice.start()
    practice.to_phase(Phase.OFFENSE)
    texts = practice.draw()
    for card in practice.screen.match.hand():
        assert card.card.family.label.upper() in texts and {str(card.low), str(card.high)} <= set(texts)
        assert f"{card.big_play}%" in texts and f"TURNOVER {card.turnover}%" in texts
        assert not card.miss or f"MISS {card.miss}%" in texts
        assert f"{PLAYER_NAMES[LEADS[card.card.family]]} {card.power}" in texts
    assert not {"SKIP", "PUNT", "FIELD GOAL"} & set(practice.labels())


def test_fourth_down_offers_punt_and_the_rival_never_shows_its_next_choice(practice):
    practice.start()
    practice.to_phase(Phase.OFFENSE)
    practice.screen.match.down = 4
    practice.screen.shown = practice.screen.match.scene()
    assert "PUNT" in practice.labels() and practice_screen.FOURTH_DOWN in practice.draw()
    for index in range(4):
        practice.screen.pointer, practice.screen.hover_index = True, index
        practice.draw()
        places = {text: rect for text, rect, _container in practice.records}
        assert practice_screen.FOURTH_DOWN in places
        hover = next(rect for text, rect in places.items() if text.startswith("BIG PLAY ") and ":" in text)
        top = hover.top - 9  # the box's edge
        assert places[practice_screen.FOURTH_DOWN].bottom + 7 <= top
    practice.press("PUNT")
    practice.screen.skip()
    practice.draw()
    assert practice.screen.match.phase is Phase.SCHEME


def test_the_scheme_popup_shows_stops_beaten_by_and_the_labels(practice):
    practice.start()
    practice.to_phase(Phase.SCHEME)
    practice.screen.match._teams[Side.YOU].wear_down = 2
    texts = practice.draw()
    assert texts.count("STOPS") == texts.count("BEATEN BY") == 4
    assert set(practice.screen.rival.labels) <= set(texts)
    assert texts.count("-7") == sum(scheme.stops == 7 for scheme in practice.screen.match.schemes()) >= 3
    assert "TIRED: USED LAST DRIVE" not in texts
    practice.screen.match._teams[Side.YOU].last_scheme = F.SHORT_PASS
    assert practice.draw().count("TIRED: USED LAST DRIVE") == 1


def test_pointing_at_a_play_or_a_scheme_shows_only_its_own_matrix(practice):
    screen = practice.screen
    practice.start()
    practice.to_phase(Phase.OFFENSE)
    screen.pointer, screen.hover_index = True, None
    assert "GOOD" not in practice.draw()
    screen.hover_index = 0
    texts = practice.draw()
    assert (texts.count("GOOD"), texts.count("OK"), texts.count("BAD")) == (1, 2, 1)
    assert {f"{play.label.upper()} D" for play in F} <= set(texts)
    practice.to_phase(Phase.SCHEME)
    screen.pointer, screen.hover_index = True, None
    assert "GOOD" not in practice.draw()
    screen.hover_index = 2
    texts = practice.draw()
    assert (texts.count("GOOD"), texts.count("OK"), texts.count("BAD")) == (1, 2, 1)


def test_the_matrices_read_as_agreed():
    G, O, B = Rating.GOOD, Rating.OK, Rating.BAD
    assert [rating for _other, rating in matrix_squares(F.INSIDE_RUN, defense=False)] == [B, O, O, G]
    assert [rating for _other, rating in matrix_squares(F.INSIDE_RUN, defense=True)] == [G, O, O, B]
    assert all(_contrast(WHITE, color) >= 4.5 for color in RATING_COLORS.values())


def test_the_playbook_shows_the_defaults_and_closes(practice):
    practice.start()
    practice.to_phase(Phase.OFFENSE)
    before = practice.screen.match.scene()
    practice.press("PLAYBOOK")
    texts = practice.draw()
    for family in F:
        card = even_card(family)
        assert {str(card.play.low), str(card.play.high), str(card.low), str(card.high)} <= set(texts)
    assert texts.count("GOOD") == 4
    for text, rect, container in practice.records:
        assert container.contains(rect), text
    practice.app.router.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode="", mod=0))
    assert "PLAYBOOK" in practice.labels() and practice.screen.match.scene() == before


def test_the_rivals_defenders_power_is_never_shown(practice):
    names = [name.upper() for name in DEFENDER_NAMES.values()]
    assert not any(name in text.upper() for text in practice.draw() for name in names)
    practice.start()
    practice.to_phase(Phase.OFFENSE)
    for index in range(4):
        practice.screen.pointer, practice.screen.hover_index = True, index
        assert not any(name in text.upper() for text in practice.draw() for name in names)


@pytest.mark.parametrize("family", tuple(F))
def test_the_green_box_is_drawn_at_its_place_in_a_range_that_never_changes(family):
    bar, play = pygame.Rect(100, 10, 190, 12), PLAYS[family]
    slices = [green_box(play, yards, yards, bar) for yards in range(play.low, play.high + 1)]
    assert slices[0].left == bar.left and slices[-1].right == bar.right
    assert all(a.right == b.left for a, b in zip(slices, slices[1:]))
    assert green_box(play, play.low, play.high, bar) == bar


def test_the_button_says_who_kicks(practice):
    practice.start()
    screen = practice.screen
    for side, kind, label in ((Side.YOU, "kickoff", "KICKOFF"), (Side.RIVAL, "kickoff", "RETURN"),
                              (Side.RIVAL, "punt", "RETURN")):
        screen.match.kicker, screen.match.kick_kind = side, kind
        assert screen._kick_notice("TITLE", WHITE).button == label


def test_the_score_never_runs_ahead_of_the_rivals_drive(practice):
    practice.start()
    practice.to_phase(Phase.SCHEME)
    before = practice.screen.shown
    practice.screen.buttons[0].action()
    practice.draw()
    assert practice.screen.queue[0].before == before
    assert "SKIP" in practice.labels()
    practice.press("SKIP")
    assert not practice.screen.queue and practice.screen.notice is not None


def test_a_click_during_a_play_hurries_it_and_never_plays_another_card(practice):
    practice.start()
    practice.to_phase(Phase.OFFENSE)
    practice.draw()
    place = practice.screen.buttons[1].rect.center
    practice.click(place)
    events = len(practice.screen.match.events)
    assert practice.screen.queue
    practice.draw()
    practice.click(place)
    assert not practice.screen.queue and len(practice.screen.match.events) == events


def test_pause_stops_the_clock_of_a_running_play(practice):
    practice.start()
    practice.to_phase(Phase.SCHEME)
    practice.draw()
    practice.screen.buttons[0].action()
    escape = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode="", mod=0)
    practice.app.router.handle_event(escape)
    waiting = len(practice.screen.queue)
    practice.time += 60_000
    assert "QUIT PRACTICE" in practice.labels() and len(practice.screen.queue) == waiting
    practice.app.router.handle_event(escape)
    practice.draw()
    assert len(practice.screen.queue) == waiting
    practice.app.router.handle_event(escape)
    practice.press("QUIT PRACTICE")
    assert practice.app.router.current_id == "main_menu"


# -- words -----------------------------------------------------------------------------------------------


SCENE = Scene(Side.RIVAL, 40, 1, 10, 300, 1, (0, 0))


def rival_play(family, matchup, result=Result.GAIN, yards=3, end=None) -> Event:
    return Event("play", Side.RIVAL, SCENE, SCENE, family=family, result=result, yards=yards, matchup=matchup, end=end)


@pytest.mark.parametrize("family", tuple(F))
def test_the_big_moments(family):
    stopped = play_moment(rival_play(family, Matchup.STOPPED), family)
    assert (stopped.title, stopped.color, stopped.defender, stopped.big) == ("STOPPED!", GREEN, True, True)
    beaten = play_moment(rival_play(family, Matchup.BEATEN), F.INSIDE_RUN)
    assert beaten.title == BEATEN_WORDS[family] and beaten.color == RED_TEXT and beaten.big
    even = play_moment(rival_play(family, Matchup.EVEN), None)
    assert (even.title, even.yards, even.line, even.big) == (family.label.upper(), "+3 YARDS", "", False)


def test_your_own_plays_never_say_stopped_or_beaten():
    own = Scene(Side.YOU, 40, 1, 10, 300, 1, (0, 0))
    for result in Result:
        event = Event("play", Side.YOU, own, own, family=F.DEEP_PASS, result=result, yards=0)
        moment = play_moment(event, None)
        assert not moment.big and "STOP" not in moment.title
    downs = play_moment(Event("play", Side.YOU, own, own, family=F.DEEP_PASS, result=Result.GAIN, yards=0,
                              end=DriveEnd.DOWNS), None)
    assert downs.line == "THEIR BALL"


def test_field_goal_words():
    for side, good, color in ((Side.YOU, True, GREEN), (Side.RIVAL, True, RED_TEXT), (Side.RIVAL, False, GREEN)):
        event = Event("field_goal", side, SCENE, SCENE, good=good, distance=40)
        assert kick_moment(event).color == color


# -- cards ---------------------------------------------------------------------------------------------------


def _contrast(first, second) -> float:
    low, high = sorted((relative_luminance(first), relative_luminance(second)))
    return (high + 0.05) / (low + 0.05)


def test_every_effect_has_its_own_readable_color_and_pattern():
    pictures = set()
    for effect in E:
        assert _contrast(WHITE, EFFECT_COLORS[effect]) >= 4.5, effect
        pictures.add(pygame.image.tobytes(pattern(effect, (200, 98)), "RGB"))
    assert len(pictures) == len({tuple(color) for color in EFFECT_COLORS.values()}) == 8


@pytest.mark.parametrize("effect", (None, *E))
def test_a_card_fits_at_its_longest(effect):
    now = Situation(85, 60, F.SHORT_PASS, 9, 4)
    card = read_card(PracticeCard(1, F.DEEP_PASS, effect), now, power=100, against=100, half_bars=0,
                     scheme=read_scheme(F.INSIDE_RUN, used_last_drive=False, wear_down=0))
    box = pygame.Rect((20, 20), SIZE)
    with text_audit() as records:
        draw_practice_card(pygame.Surface((300, 340)), box, card, (pygame.Color("navy"), pygame.Color("gold")))
    for text, rect, container in records:
        assert container.contains(rect) and box.contains(rect), text
    rects = [rect for _text, rect, _container in records]
    assert all(not a.inflate(-2, -6).colliderect(b.inflate(-2, -6)) for i, a in enumerate(rects) for b in rects[i + 1:])
    assert any(f"SACK {card.loss}%" in line for line in hover_lines(card))


@pytest.mark.parametrize("family", tuple(F))
def test_a_cards_numbers_keep_their_colors_helped_or_hurt(family, monkeypatch):
    shown = []
    real = practice_card.blit_text
    monkeypatch.setattr(practice_card, "blit_text", lambda surface, font, text, color, *args, **anchor: (
        shown.append((text, tuple(color))), real(surface, font, text, color, *args, **anchor))[1])
    looks = []
    for push in (-5, 0, 5):
        shown.clear()
        draw_practice_card(pygame.Surface((300, 340)), pygame.Rect((20, 20), SIZE), pushed(even_card(family), push),
                           (pygame.Color("navy"), pygame.Color("gold")))
        looks.append([color for _text, color in shown])
    assert looks[0] == looks[1] == looks[2]


def test_the_three_teams_are_all_offered():
    assert [team.team_id for team in TEAMS] == ["balanced", "run", "pass"]
