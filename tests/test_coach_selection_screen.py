"""The staff screen (plan step 26): pick one offense coach and one defense coach, each on its
own, then HIRE STAFF. Also where else a head coach's sentence shows, and that a rival's never does."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pygame
import pytest

from src.engine.football import FootballDeckState
from src.engine.football_coaches import (
    DEFENSIVE_COACHES,
    HEAD_COACHES,
    OFFENSIVE_COACHES,
    FootballCoachOffer,
    coach_for_id,
)
from src.engine.football_enums import (
    OFFENSIVE_PLAY_FAMILIES,
    RUN_FAMILIES,
    FootballAwaitedAction,
    FootballPosition,
    OffensivePlayAction,
)
from src.engine.football_estimates import calculate_blind_play_estimate
from src.engine.football_roster import FootballCoachAssignment
from src.engine.football_run_state import FootballRunPhase
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui.collection_items import COACHES, tab_items
from src.ui.football_card_boxes import OFF_NOW, ON_NOW
from src.ui.football_coach_view import (
    CARD_VARIANT, HIRE_LABEL, HIRE_RECT, NOBODY_LABEL, STAFF_LABEL, FootballCoachView,
)
from src.ui.football_draft_interaction import StaffPicks
from src.ui.football_head_coaches import coach_rule, coach_sentence
from src.ui.football_ui_kit import text_audit
from tests.perk_helpers import A, B, ensure_in_hand, snap, with_hand
from tests.test_football_desktop import _activate, _hire_staff, _new_desktop, _start_run, _surface
from tests.test_football_perk_ui import _boxes, _scenario, _select, _show

NAMES = [coach.name.upper() for coach in HEAD_COACHES]


def _staff_screen(tmp_path: Path, **kwargs):
    desktop = _new_desktop(tmp_path, **kwargs)
    _start_run(desktop)
    desktop.router.draw(_surface())
    return desktop, desktop.run_screen


def _texts(desktop) -> list[str]:
    with text_audit() as records:
        desktop.router.draw(_surface())
    for text, rect, container in records:
        assert container.inflate(2, 2).contains(rect), (text, rect, container)
        assert "..." not in text and "…" not in text, text
    return [text for text, _rect, _container in records]


def _staff_line(desktop) -> str:
    return next(text for text in _texts(desktop) if text.startswith(STAFF_LABEL)).removeprefix(STAFF_LABEL)


def _send(desktop, kind, **values) -> None:
    desktop.router.handle_event(pygame.event.Event(kind, values))


def _click(desktop, point) -> None:
    _send(desktop, pygame.MOUSEMOTION, pos=point)
    _send(desktop, pygame.MOUSEBUTTONDOWN, pos=point, button=1)
    _send(desktop, pygame.MOUSEBUTTONUP, pos=point, button=1)
    desktop.router.draw(_surface())


def _key(desktop, key, mod=0) -> None:
    _send(desktop, pygame.KEYDOWN, key=key, mod=mod)
    desktop.router.draw(_surface())


def _hire(screen):
    return next(button for button in screen.buttons if button.label == HIRE_LABEL)


# -- wording ----------------------------------------------------------------------------------


def test_each_coach_has_one_plain_sentence_of_five_to_ten_words() -> None:
    for coach in HEAD_COACHES:
        words = coach_sentence(coach)
        assert 5 <= len(words.split()) <= 10 and words.endswith(".")
        assert not any(character.isdigit() for character in words)
        assert "counter" not in words.lower() and "scheme" not in words.lower()
        item = next(item for item in tab_items(COACHES) if item.key == f"head:{coach.coach_id}")
        assert item.sentence == words and item.shown_rules == coach_rule(coach)
        shown = coach.value * 100 if coach.value < 1 else coach.value
        assert f"{shown:g}" in coach_rule(coach)  # the exact number, from the coach itself


# -- the mouse --------------------------------------------------------------------------------


def test_nothing_is_picked_at_first_and_hire_waits_for_one_of_each(tmp_path) -> None:
    desktop, screen = _staff_screen(tmp_path)
    assert [button.label for button in screen.buttons] == [*NAMES, HIRE_LABEL, "PAUSE"]
    assert screen.staff_picks.picked == [None, None] and _staff_line(desktop) == NOBODY_LABEL
    assert screen.staff_picks.active_index(screen.focus_index) is None and "PICKED" not in _texts(desktop)
    _click(desktop, HIRE_RECT.center)
    assert not _hire(screen).enabled
    assert desktop.football_controller.state.phase is FootballRunPhase.COACH_DRAFT
    cards = screen.staff_picks.card_rects
    _click(desktop, cards[0].center)
    assert _staff_line(desktop) == "RUN HEAVY + ?" and not _hire(screen).enabled
    _click(desktop, cards[1].center)  # another offense coach takes the first one's place
    assert screen.staff_picks.picked == ["many_plays", None]
    _click(desktop, cards[3].center)
    assert _staff_line(desktop) == "MANY PLAYS + SAME CALL" and _hire(screen).enabled
    assert _texts(desktop).count("PICKED") == 2
    assert desktop.football_controller.state.phase is FootballRunPhase.COACH_DRAFT
    _click(desktop, HIRE_RECT.center)
    pair = desktop.football_controller.state.selected_coach_pair
    assert (pair.offense.coach_id, pair.defense.coach_id) == ("many_plays", "same_call")
    assert desktop.football_controller.state.phase is FootballRunPhase.PLAYER_DRAFT


@pytest.mark.parametrize("window_size", [(960, 540), (1024, 768)])
def test_every_card_is_clickable_in_a_scaled_window(tmp_path, window_size) -> None:
    desktop, screen = _staff_screen(tmp_path)
    desktop.window_size = window_size
    scale = min(window_size[0] / 1280, window_size[1] / 720)
    offset = [(window_size[axis] - round((1280, 720)[axis] * scale)) // 2 for axis in (0, 1)]
    for index, coach in enumerate(HEAD_COACHES):
        spot = screen.staff_picks.card_rects[index].center
        physical = tuple(round(offset[axis] + spot[axis] * scale) for axis in (0, 1))
        for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            desktop.router.handle_event(desktop._logical_event(
                pygame.event.Event(kind, {"pos": physical, "button": 1})))
        assert coach.coach_id in screen.staff_picks.picked


def test_a_press_dragged_off_or_leaving_the_window_picks_nobody(tmp_path) -> None:
    desktop, screen = _staff_screen(tmp_path)
    first, second = (rect.center for rect in screen.staff_picks.card_rects[:2])
    _send(desktop, pygame.MOUSEBUTTONDOWN, pos=first, button=1)
    _send(desktop, pygame.MOUSEMOTION, pos=second)
    _send(desktop, pygame.MOUSEBUTTONUP, pos=second, button=1)
    _send(desktop, pygame.MOUSEBUTTONDOWN, pos=first, button=1)
    _send(desktop, pygame.WINDOWLEAVE)
    _send(desktop, pygame.MOUSEBUTTONUP, pos=first, button=1)
    assert screen.staff_picks.picked == [None, None]


# -- the keyboard -----------------------------------------------------------------------------


def test_the_whole_screen_works_from_the_keyboard(tmp_path) -> None:
    desktop, screen = _staff_screen(tmp_path)

    def at() -> str:
        return screen.buttons[screen.focus_index].label

    _key(desktop, pygame.K_RETURN)  # the first key only shows the highlight
    assert screen.staff_picks.picked == [None, None] and at() == "RUN HEAVY"
    _key(desktop, pygame.K_DOWN)
    assert at() == "RUN HEAVY"  # HIRE STAFF is off
    _key(desktop, pygame.K_LEFT)
    assert at() == "SAME CALL"  # round the end
    _key(desktop, pygame.K_SPACE)
    _key(desktop, pygame.K_RIGHT)
    _key(desktop, pygame.K_RETURN)
    assert screen.staff_picks.picked == ["run_heavy", "same_call"]
    _key(desktop, pygame.K_UP)
    assert at() == "PAUSE"
    _key(desktop, pygame.K_DOWN)
    assert at() == "RUN HEAVY"
    order = []
    for _ in range(6):
        _key(desktop, pygame.K_TAB)
        order.append(at())
    assert order == [*NAMES[1:], HIRE_LABEL, "PAUSE", "RUN HEAVY"]
    _key(desktop, pygame.K_TAB, pygame.KMOD_SHIFT)
    assert at() == "PAUSE"
    _key(desktop, pygame.K_DOWN)
    _key(desktop, pygame.K_DOWN)
    assert at() == HIRE_LABEL
    _key(desktop, pygame.K_RETURN)
    assert desktop.football_controller.state.phase is FootballRunPhase.PLAYER_DRAFT


def test_the_pause_menu_keeps_the_picks_and_a_new_run_forgets_them(tmp_path) -> None:
    desktop, screen = _staff_screen(tmp_path)
    _click(desktop, screen.staff_picks.card_rects[2].center)
    _key(desktop, pygame.K_ESCAPE)
    assert screen.pause.is_open
    _activate(desktop, "KEEP PLAYING")
    assert screen.staff_picks.picked == [None, "takeaways"]
    _activate(desktop, "PAUSE")
    _activate(desktop, "QUIT RUN")
    _activate(desktop, "CONFIRM QUIT")
    desktop.seed_factory = lambda: 17
    _start_run(desktop)
    assert screen.staff_picks.picked == [None, None]


# -- layout -----------------------------------------------------------------------------------


@pytest.mark.parametrize(("primary", "side"), (("navy", 2), ("crimson", 2), ("navy", 3)))
def test_two_or_three_coaches_a_side_fit_whole_and_apart(tmp_path, primary, side) -> None:
    """Three a side is a test layout for plan step 28; the game shows two."""
    desktop, _screen = _staff_screen(tmp_path, primary=primary)
    offer = FootballCoachOffer(
        (*OFFENSIVE_COACHES, replace(OFFENSIVE_COACHES[1], name="Opening Statement"))[:side],
        (*DEFENSIVE_COACHES, replace(DEFENSIVE_COACHES[1], name="Fourth Quarter"))[:side])
    picks = StaffPicks(picked=["many_plays", "same_call"], hover_index=0)
    surface = _surface()
    with text_audit() as records:
        buttons = FootballCoachView(desktop.theme, picks, 0, lambda *_: None).draw_offer(surface, offer)
    assert len(buttons) == 2 * side + 1
    cards = [button.rect for button in buttons if button.variant == CARD_VARIANT]
    for index, button in enumerate(buttons):
        assert surface.get_rect().contains(button.rect)
        assert not any(button.rect.colliderect(other.rect) for other in buttons[index + 1:])
    for text, rect, container in records:
        assert container.inflate(2, 2).contains(rect) and "..." not in text, (text, rect, container)
    drawn = [rect for _text, rect, _container in records]
    assert not any(one.colliderect(other) for at, one in enumerate(drawn) for other in drawn[at + 1:])
    for card, coach in zip(cards, offer.coaches):
        words = " ".join(text for text, rect, _c in records if card.inflate(0, 20).contains(rect))
        assert coach.name.upper() in words and coach_sentence(coach) in words, words


# -- in a game --------------------------------------------------------------------------------


def _hired(simulator, offense="run_heavy", defense="takeaways", *, rival: str | None = None) -> None:
    simulator.state = replace(
        simulator.state,
        team_a=replace(simulator.state.team_a, coach_assignment=FootballCoachAssignment(offense, defense)),
        team_b=replace(simulator.state.team_b, coach_assignment=(
            None if rival is None else FootballCoachAssignment("run_heavy", rival))))


def test_an_offense_cards_box_names_your_coach_and_when_it_is_on(tmp_path) -> None:
    desktop, controller, simulator = _scenario(tmp_path)
    _hired(simulator, "run_heavy")
    _select(simulator, "stop_deep_pass_dl")
    hand = ("inside_run_wr", "short_pass_wr", "deep_pass_qb")
    with_hand(simulator, A, hand)
    coach, screen = coach_for_id("run_heavy"), desktop.run_screen.match_screen
    for staff in ("run_heavy", "many_plays"):
        _hired(simulator, staff)
        coach = coach_for_id(staff)
        _show(desktop)
        for card in hand:
            words = _boxes(desktop, controller.state.match, card)
            assert f"{coach.name.upper()} COACH" in words and coach_sentence(coach) in words
            run = OFFENSIVE_PLAY_FAMILIES[OffensivePlayAction(card)] in RUN_FAMILIES
            on = run or staff == "many_plays"
            assert (ON_NOW in words, OFF_NOW in words) == (on, not on)
            # Never gold for a coach, and never the exact number.
            assert not screen.hand.card_preview(controller.state.match, card).perks_on
            assert coach_rule(coach) not in words
    snap(simulator, "inside_run_wr", yards=2.0)
    ensure_in_hand(simulator, A, "inside_run_wr")
    _show(desktop)
    assert OFF_NOW in _boxes(desktop, controller.state.match, "inside_run_wr")  # run already


def test_the_box_estimate_is_the_play_itself_with_your_coach(tmp_path) -> None:
    desktop, controller, simulator = _scenario(tmp_path)
    _select(simulator, "stop_deep_pass_dl")
    with_hand(simulator, A, ("inside_run_wr",))
    shown = []
    for staff in (("many_plays", "same_call"), ("run_heavy", "same_call")):
        _hired(simulator, *staff, rival="takeaways")
        match = controller.state.match
        estimate = calculate_blind_play_estimate(match, OffensivePlayAction.INSIDE_RUN_WR)
        bare = calculate_blind_play_estimate(
            replace(match, team_a=replace(match.team_a, coach_assignment=None)), OffensivePlayAction.INSIDE_RUN_WR)
        assert estimate.yards_on_success > bare.yards_on_success
        _show(desktop)
        shown.append(desktop.run_screen.match_screen.hand.card_preview(match, "inside_run_wr").tooltip)
        assert f"~{estimate.turnover_probability * 100:.1f}".rstrip("0").rstrip(".") in shown[-1][1]
    assert shown[0] == shown[1]


def test_a_defense_cards_box_says_when_same_call_would_repeat(tmp_path) -> None:
    desktop, controller, simulator = _scenario(tmp_path, possession=B)
    _hired(simulator, defense="same_call")
    _select(simulator, "stop_deep_pass_dl")
    simulator.state = replace(simulator.state, current_drive_defensive_scheme=None,
                              awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME)
    hand = {"stop_deep_pass_lb": True, "stop_inside_run_dl": False}
    with_hand(simulator, A, tuple(hand), offensive=False)
    _show(desktop)
    coach = coach_for_id("same_call")
    for card, on in hand.items():
        words = _boxes(desktop, controller.state.match, card)
        assert "SAME CALL COACH" in words and coach_sentence(coach) in words
        assert (ON_NOW in words, OFF_NOW in words) == (on, not on)
    _hired(simulator, defense="takeaways")
    _show(desktop)
    for card in hand:
        words = _boxes(desktop, controller.state.match, card)
        assert "TAKEAWAYS COACH" in words and ON_NOW in words and OFF_NOW not in words
    # While you have the ball, a defense card only says what the coach does.
    simulator.state = replace(simulator.state, possession=A, awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME)
    _show(desktop)
    words = _boxes(desktop, controller.state.match, "stop_deep_pass_lb")
    assert "TAKEAWAYS COACH" in words and ON_NOW not in words and OFF_NOW not in words


def test_no_screen_of_a_game_names_a_rivals_coach(tmp_path) -> None:
    desktop, controller, simulator = _scenario(tmp_path)
    simulator.state = replace(simulator.state, team_a_defense_deck=FootballDeckState(
        simulator.state.team_a_defense_deck.owned[:2]))
    _hired(simulator, "run_heavy", "takeaways", rival="same_call")
    _select(simulator, "stop_deep_pass_dl")
    simulator.state = replace(simulator.state, current_drive_defensive_scheme=None,
                              awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME)
    _select(simulator, "stop_deep_pass_lb")  # the rival repeats its call
    ensure_in_hand(simulator, A, "inside_run_rb")
    words = [text for text, _r, _c in _show(desktop)]
    words.append(_boxes(desktop, controller.state.match, "inside_run_rb"))
    snap(simulator, "inside_run_rb")
    words += [text for text, _r, _c in _show(desktop)]
    desktop.run_screen.match_screen.open_play_log()
    with text_audit() as records:
        desktop.router.draw(_surface())
    words += [text for text, _r, _c in records]
    secret = coach_for_id("same_call")
    for text in words:
        assert "SAME CALL" not in text.upper() and coach_sentence(secret) not in text, text
        assert "repeat" not in text.lower() and "stronger" not in text.lower(), text


# -- menus ------------------------------------------------------------------------------------


def test_the_depth_chart_and_player_popup_tell_your_coaches(tmp_path) -> None:
    desktop, screen = _staff_screen(tmp_path)
    _hire_staff(desktop, "MANY PLAYS", "SAME CALL")
    for position in PLAYER_DRAFT_ORDER:
        _activate(desktop, f"DRAFT {position.value}")
    many, same = coach_for_id("many_plays"), coach_for_id("same_call")
    popup = screen._shop_view().player_popup
    for position, coach, other in ((FootballPosition.QB, many, same), (FootballPosition.SAFETIES, same, many)):
        popup.open(position)
        words = " ".join(_texts(desktop))
        assert f"{coach.name.upper()} · HEAD COACH" in words and coach_sentence(coach) in words
        assert coach_sentence(other) not in words and "BONUS" not in words
        popup.close()
    _activate(desktop, "DEPTH CHART")
    words = " ".join(_texts(desktop))
    for coach in (many, same):
        assert coach.name.upper() in words and coach_sentence(coach) in words
        assert coach_rule(coach) not in words
    review = screen.shop_review
    review.clock = lambda: 10**7
    review.flips.update({("coach", side): (True, 0) for side in ("OFFENSE", "DEFENSE")})
    words = " ".join(_texts(desktop))
    assert "HEAD COACH" in words and "OFFENSE ASSISTANT COACHES" in words and coach_sentence(many) in words


def test_a_long_card_box_gives_the_coach_a_box_of_their_own() -> None:
    from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
    from src.ui.football_card_boxes import card_boxes

    pygame.init()
    play = OFFENSIVE_PLAY_CATALOG["short_pass_wr"]
    coach = (("RUN HEAVY COACH", "gold"), ("Every run gains more yards.", "text"))
    short, = card_boxes(play, (), coach=coach)
    assert coach[0][0] in [line for line, _tone in short.lines]
    long, own = card_boxes(play, (), perks=(("A perk", "text"),) * 14, coach=coach)
    assert coach[0][0] not in [line for line, _tone in long.lines]
    assert (own.title, own.lines, own.active) == ("RUN HEAVY COACH", coach[1:], True)
