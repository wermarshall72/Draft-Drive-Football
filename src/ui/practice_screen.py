"""The PRACTICE MATCH screen (docs/rules/practice-match.md): setup, the one-time picture page, then
the match. It only draws and passes on choices; every rule is in ``src/engine/practice_*``.

The engine plays a rival's whole drive at once, so what shows always comes from ``shown`` (the
scene after the last event that finished on screen), never from the match's newest state.
Nothing here is saved, and nothing says which scheme the rival is in.
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from src.engine.practice_match import OVERTIME, DriveEnd, Event, Phase, PracticeMatch, Scene, Side
from src.engine.practice_rules import CardReading
from src.engine.practice_teams import TEAMS, PracticeRival, PracticeTeam, pick_rival
from src.ui import frame_clock, pixel, style
from src.ui.football_ai_team_colors import opponent_colors
from src.ui.football_pause_menu import KEEP_PLAYING, MenuEntry, draw_menu_panel, draw_pause_button
from src.ui.football_ui_kit import blit_text, draw_kit_button, fitting_font, narrow_font, narrow_shadow, plain_font
from src.ui.practice_card import SIZE, draw_matrix, draw_practice_card, hover_lines
from src.ui.practice_field import (
    SMALL_FIELD, TALL_FIELD, TeamLook, ball_at, draw_field, draw_moment, draw_top_bar, kick_moment, play_moment,
)
from src.ui.practice_panels import (
    INTRO_BUTTON, PLAYBOOK_BUTTON, SCHEME_CARDS, TEAM_CARDS, Notice, draw_intro, draw_notice, draw_playbook,
    draw_scheme_popup, draw_setup, draw_veil, notice_buttons,
)
from src.ui.screens import Navigate, Quit, Screen
from src.ui.style import (
    BUTTON_TEXT, GREEN, MATCH_CANVAS, PRACTICE_CARD_GAP, RED_TEXT, TEXT_17, TEXT_27, WHITE, YELLOW,
)
from src.ui.theme import Theme
from src.ui.widgets import Button

KICKOFF, RETURN, PUNT, FIELD_GOAL = "KICKOFF", "RETURN", "PUNT", "FIELD GOAL"
YOUR_BALL, SKIP, GOT_IT, BACK = "TAKE THE BALL", "SKIP", "GOT IT", "BACK"
PLAYBOOK, CLOSE = "PLAYBOOK", "CLOSE"
PLAY_AGAIN, MAIN_MENU, QUIT_PRACTICE = "PLAY AGAIN", "MAIN MENU", "QUIT PRACTICE"
FOURTH_DOWN = "LAST TRY: PLAY A CARD OR KICK"

HAND_TOP = 404
HAND_LIFT = 12
HAND_LEFT = 640 - (4 * SIZE[0] + 3 * PRACTICE_CARD_GAP) // 2
PAUSE_RECT = pygame.Rect(16, 670, 136, 36)
PLAYBOOK_RECT = pygame.Rect(16, 618, 156, 40)
KICK_RECTS = (pygame.Rect(1108, 560, 156, 62), pygame.Rect(1108, 632, 156, 74))
SKIP_RECT = pygame.Rect(1076, 634, 168, 56)
BACK_RECT = pygame.Rect(1104, 22, 136, 44)


class PracticeMatchScreen(Screen):
    def __init__(self, theme: Theme, team_name: Callable[[], str], color_id: Callable[[], str | None],
                 navigate: Navigate, quit_application: Quit, *, seed: Callable[[], int],
                 intro_seen: Callable[[], bool] = lambda: True, on_intro_seen: Callable[[], None] = lambda: None) -> None:
        super().__init__(theme, navigate, quit_application)
        self.team_name, self.color_id, self.new_seed = team_name, color_id, seed
        self.intro_seen, self.on_intro_seen = intro_seen, on_intro_seen
        self.clock = frame_clock.now
        self._reset()

    # -- setup ------------------------------------------------------------------------------------

    def _reset(self) -> None:
        self.seed = self.new_seed()
        self.rival: PracticeRival = pick_rival(self.seed, avoid_color=self.color_id(), avoid_name=self.team_name())
        self.match: PracticeMatch | None = None
        self.intro = False
        self.playbook = False  # its popup is open
        self.shown: Scene | None = None
        self.queue: list[Event] = []  # events not finished on screen; the first is playing
        self.started = 0  # when it began
        self.hand: tuple[CardReading, ...] = ()  # the cards on screen
        self.played: int | None = None  # the hand's place of the card being played
        self.scheme = None  # the user's own, during a rival drive
        self.notice: Notice | None = None
        self.paused_at: int | None = None
        self.pointer = False  # the mouse chose the highlight last, not the keyboard
        self._reset_focus()

    def _reset_focus(self) -> None:
        self.buttons, self.focus_index, self.hover_index, self.pressed_index = [], 0, None, None

    def on_enter(self) -> None:
        self._reset()
        super().on_enter()

    @property
    def looks(self) -> dict[Side, TeamLook]:
        colors = opponent_colors(self.rival.identity)
        return {Side.YOU: TeamLook(self.team_name(), self.theme.primary, self.theme.secondary),
                Side.RIVAL: TeamLook(self.rival.identity.name, colors.primary, colors.secondary)}

    def pick_team(self, team: PracticeTeam) -> None:
        self.team, self.match = team, PracticeMatch(team, self.rival, self.seed)
        self.shown = self.match.scene()
        self.intro = not self.intro_seen()
        self.notice = self._kick_notice("KICKOFF", YELLOW)
        self._reset_focus()

    def _close_intro(self) -> None:
        self.intro = False
        self.on_intro_seen()
        self._reset_focus()

    # -- playing events ------------------------------------------------------------------------------

    def _start(self, events: list[Event]) -> None:
        self.notice = None
        self.queue, self.started = list(events), self.clock()
        self._reset_focus()

    def _timing(self, event: Event) -> tuple[int, int]:
        """(how long the ball moves, how long the event takes in all)."""
        if event.kind == "punt_next":
            return 0, 0
        if event.kind == "play" and event.side is Side.RIVAL:
            big = play_moment(event, self.scheme).big
            return style.PRACTICE_RIVAL_MOVE_MS, style.PRACTICE_RIVAL_MOVE_MS + (
                style.PRACTICE_MOMENT_MS if big else style.PRACTICE_RIVAL_RESULT_MS)
        return style.PRACTICE_MOVE_MS, style.PRACTICE_MOVE_MS + style.PRACTICE_RESULT_MS

    def _advance(self) -> None:
        """Finish every event whose time is up."""
        while self.queue and self.clock() - self.started >= self._timing(self.queue[0])[1]:
            self.started += self._timing(self.queue[0])[1]
            self._finish(self.queue.pop(0))

    def skip(self) -> None:
        """SKIP, or a click during the user's own play: go to where it ends."""
        while self.queue:
            self._finish(self.queue.pop(0))

    def _finish(self, event: Event) -> None:
        self.shown = event.after
        if self.queue:
            return
        self.hand, self.played = self.match.hand(), None
        self.notice = self._notice_after(event)
        self._reset_focus()

    def _notice_after(self, event: Event) -> Notice | None:
        """The one box after a drive, or None when the next choice can come at once."""
        rival, score = self.rival.identity.name.upper(), self._score_line()
        yours = event.side is Side.YOU
        if self.match.phase is Phase.OVER:
            won = self.match.score[0] > self.match.score[1]
            return Notice("YOU WIN!" if won else f"{rival} WIN", GREEN if won else RED_TEXT, score, PLAY_AGAIN, MAIN_MENU)
        title, color = {
            DriveEnd.TOUCHDOWN: ("TOUCHDOWN!" if yours else f"{rival} TOUCHDOWN", GREEN if yours else RED_TEXT),
            DriveEnd.FIELD_GOAL: ("FIELD GOAL!" if yours else f"{rival} FIELD GOAL", GREEN if yours else RED_TEXT),
            DriveEnd.PUNT: (f"{rival} PUNT", GREEN),
            DriveEnd.INTERCEPTION: ("INTERCEPTED!", GREEN),
            DriveEnd.FUMBLE: ("FUMBLE!", GREEN),
            DriveEnd.DOWNS: ("STOPPED ON 4TH DOWN!", GREEN),
            DriveEnd.MISSED_FIELD_GOAL: (f"{rival} MISSED THE KICK", GREEN),
        }.get(event.end, ("", WHITE))
        if self.match.phase is Phase.KICK:
            scored = event.end in (DriveEnd.TOUCHDOWN, DriveEnd.FIELD_GOAL)
            if event.after.half != event.before.half:
                rest = "OVERTIME" if event.after.half == OVERTIME else "HALFTIME"
                if not scored:
                    title, color = rest, YELLOW
                else:
                    score = f"{rest}   {score}"
            return self._kick_notice(title, color, "" if event.end is DriveEnd.PUNT else score)
        if not yours and event.end is not None:
            return Notice(title, color, "", YOUR_BALL)
        return None

    def _kick_notice(self, title: str, color, line: str | None = None) -> Notice:
        """KICKOFF when the user kicks off, RETURN when the rival kicks or punts to them."""
        you_kick = self.match.kicker is Side.YOU
        if line is None:
            line = "YOU KICK OFF" if you_kick else f"{self.rival.identity.name.upper()} KICK OFF"
        return Notice(title, color, line, KICKOFF if you_kick else RETURN)

    def _score_line(self) -> str:
        looks, (you, rival) = self.looks, self.match.score
        return f"{looks[Side.YOU].name.upper()} {you}   {looks[Side.RIVAL].name.upper()} {rival}"

    # -- choices -----------------------------------------------------------------------------------------

    def _notice_pressed(self) -> None:
        if self.match.phase is Phase.OVER:
            self._reset()
        elif self.match.phase is Phase.KICK:
            self._start(self.match.kick())
        else:
            self.notice = None
            self._reset_focus()

    def play_card(self, index: int) -> None:
        self.played = index
        self._start(self.match.play(self.hand[index].card.copy_id))

    def choose_scheme(self, family) -> None:
        self.scheme = family
        self._start(self.match.choose_scheme(family))

    @property
    def rival_drive(self) -> bool:
        """The rival's plays are running: the field takes the whole screen."""
        return bool(self.queue) and self.queue[0].side is Side.RIVAL and self.queue[0].kind in (
            "play", "field_goal", "punt_next")

    # -- input ---------------------------------------------------------------------------------------------

    def _pause(self) -> None:
        self.paused_at = self.clock()
        self._reset_focus()

    def _resume(self) -> None:
        self.started += self.clock() - self.paused_at
        self.paused_at = None
        self._reset_focus()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            self.pointer = True
        elif event.type == pygame.KEYDOWN:
            self.pointer = False
            self.hover_index = None
            if event.key == pygame.K_ESCAPE:
                if self.playbook:
                    self._show_playbook(False)
                elif self.paused_at is not None:
                    self._resume()
                elif self.match is None:
                    self.navigate("main_menu")
                else:
                    self._pause()
                return
        if self.paused_at is None and self.queue and not self.rival_drive:
            # A click or key hurries the user's own play along; it never picks the next card.
            on_pause = event.type == pygame.MOUSEBUTTONDOWN and PAUSE_RECT.collidepoint(event.pos)
            pressed = event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not on_pause
            if pressed or (event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE)):
                self.skip()
                return
        super().handle_event(event)

    @property
    def selected(self) -> int | None:
        """The highlighted button: the one pointed at, or the keyboard's."""
        return self.hover_index if self.pointer else self.focus_index

    def _show_playbook(self, shown: bool) -> None:
        self.playbook = shown
        self._reset_focus()

    # -- drawing ----------------------------------------------------------------------------------------------

    def draw(self, surface: pygame.Surface) -> None:
        if self.paused_at is None:
            self._advance()
        if self.match is None:
            self._draw_setup(surface)
        elif self.intro:
            draw_intro(surface)
            self._set_buttons([Button(GOT_IT, self._close_intro, INTRO_BUTTON, role="go")])
            self._draw_kit_buttons(surface)
        else:
            self._draw_match(surface)
            if self.paused_at is not None:
                self._draw_pause(surface)
            elif self.playbook:
                draw_playbook(surface)
                self._set_buttons([Button(CLOSE, lambda: self._show_playbook(False), PLAYBOOK_BUTTON, role="go")])
                self._draw_kit_buttons(surface)
            elif self.queue:
                frame_clock.keep_drawing()

    def _draw_setup(self, surface: pygame.Surface) -> None:
        buttons = [Button(team.name, lambda team=team: self.pick_team(team), box) for team, box in zip(TEAMS, TEAM_CARDS)]
        self._set_buttons([*buttons, Button(BACK, lambda: self.navigate("main_menu"), BACK_RECT, role="back")])
        looks = self.looks
        draw_setup(surface, TEAMS, self.selected, looks[Side.YOU], self.rival, looks[Side.RIVAL])
        self._draw_kit_buttons(surface, first=3)

    def _draw_match(self, surface: pygame.Surface) -> None:
        surface.fill(MATCH_CANVAS)
        looks, event = self.looks, self.queue[0] if self.queue else None
        scene = event.before if event is not None else self.shown
        offense = self.hand and self.notice is None and (event is None or event.side is Side.YOU and event.kind != "kickoff")
        waiting = event is None and self.match.phase is Phase.SCHEME and self.notice is None
        kicking = event.kind == "kickoff" if event is not None else (
            self.notice is not None and self.match.phase in (Phase.KICK, Phase.OVER))
        middle = ""
        if kicking:
            middle = "KICKOFF" if self.match.phase is not Phase.OVER else "FINAL"
        if self.notice is not None and self.match.kick_kind == "punt" and self.match.phase is Phase.KICK:
            middle = ""
        if waiting:
            middle = f"{looks[Side.RIVAL].name.upper()} BALL"
        draw_top_bar(surface, scene, looks, middle, possession=not kicking)
        field = SMALL_FIELD if offense else TALL_FIELD
        ball, moment = None, None
        if event is not None:
            elapsed = (self.paused_at if self.paused_at is not None else self.clock()) - self.started
            move, _all = self._timing(event)
            ball = ball_at(event, elapsed / move if move else 1.0)
            if elapsed >= move:
                moment = play_moment(event, self.scheme) if event.kind == "play" else (
                    kick_moment(event) if event.kind != "punt_next" else None)
        draw_field(surface, field, scene, looks, ball=ball, lines=not kicking)
        if offense:
            self._draw_hand(surface, looks, scene, event)
        elif waiting:
            self._set_buttons([Button(scheme.family.label, lambda family=scheme.family: self.choose_scheme(family), box)
                               for scheme, box in zip(self.match.schemes(), SCHEME_CARDS)])
            draw_scheme_popup(surface, self.match.schemes(), self.selected, self.team,
                              looks[Side.YOU], looks[Side.RIVAL], self.rival)
        elif self.notice is not None:
            draw_veil(surface)
            draw_notice(surface, self.notice)
            actions = [self._notice_pressed, lambda: self.navigate("main_menu")]
            labels = [self.notice.button, self.notice.second]
            self._set_buttons([Button(label, action, box, role=role) for label, action, box, role in zip(
                labels, actions, notice_buttons(self.notice), ("go", "back"))])
            self._draw_kit_buttons(surface)
        else:
            self._set_buttons([Button(SKIP, self.skip, SKIP_RECT, role="open")] if self.rival_drive else [])
            self._draw_kit_buttons(surface)
        if moment is not None:
            draw_moment(surface, field, moment, looks, event.side)

    def _draw_hand(self, surface: pygame.Surface, looks, scene: Scene, event: Event | None) -> None:
        cards = [pygame.Rect(HAND_LEFT + index * (SIZE[0] + PRACTICE_CARD_GAP), HAND_TOP, *SIZE) for index in range(4)]
        buttons = []
        if event is None:
            buttons = [Button(card.card.family.label, lambda index=index: self.play_card(index), box)
                       for index, (card, box) in enumerate(zip(self.hand, cards))]
            kicks = []
            if self.match.can_punt():
                kicks.append((PUNT, lambda: self._start(self.match.punt())))
            if self.match.can_field_goal():
                kicks.append((FIELD_GOAL, lambda: self._start(self.match.field_goal())))
            buttons += [Button(label, action, KICK_RECTS[0 if label == PUNT else 1], role="open") for label, action in kicks]
            buttons.append(Button(PLAYBOOK, lambda: self._show_playbook(True), PLAYBOOK_RECT, role="open"))
        buttons.append(Button("PAUSE", self._pause, PAUSE_RECT))
        self._set_buttons(buttons)
        selected = self.selected if event is None else self.played
        for index, (card, box) in enumerate(zip(self.hand, cards)):
            up = index == selected
            draw_practice_card(surface, box.move(0, -HAND_LIFT) if up else box, card, looks[Side.YOU].colors, selected=up)
        for index, button in enumerate(self.buttons):
            state = {"focused": event is None and index == self.focus_index and not self.pointer,
                     "hovered": index == self.hover_index,
                     "pressed": index == self.pressed_index}
            if button.label == FIELD_GOAL:
                self._draw_field_goal(surface, button, **state)
            elif button.label in (PUNT, PLAYBOOK):
                draw_kit_button(surface, button, font_size=TEXT_27 if button.label == PUNT else TEXT_17, **state)
            elif button.label == "PAUSE":
                draw_pause_button(surface, button, **state)
        if event is not None:
            return
        if scene.down == 4:
            self._draw_strip(surface, FOURTH_DOWN)
        if selected is not None and selected < 4 and self.pointer:
            self._draw_hover(surface, self.hand[selected], cards[selected])

    def _draw_field_goal(self, surface: pygame.Surface, button: Button, *, focused, hovered, pressed) -> None:
        if focused:
            pixel.focus_ring(surface, button.rect)
        face = pixel.button_face(surface, button.rect, "open", lit=hovered, pressed=pressed)
        blit_text(surface, plain_font(TEXT_17), FIELD_GOAL, BUTTON_TEXT, face, center=(face.centerx, face.top + 22))
        distance, chance = self.match.field_goal_odds()
        words, center = f"{distance} yards, {chance}%", (face.centerx, face.top + 48)
        narrow_shadow(surface, narrow_font(), words, center=center)
        blit_text(surface, narrow_font(), words, BUTTON_TEXT, face, center=center)

    def _draw_strip(self, surface: pygame.Surface, words: str) -> None:
        font = fitting_font(words, 760, TEXT_27, TEXT_17)
        box = pygame.Rect((0, 0), font.size(words)).inflate(36, 14)
        box.midtop = (SMALL_FIELD.centerx, SMALL_FIELD.top + 10)  # clear of a card's hover box
        pixel.small_panel(surface, box)
        blit_text(surface, font, words, YELLOW, box, center=box.center)

    def _draw_hover(self, surface: pygame.Surface, card: CardReading, box: pygame.Rect) -> None:
        lines, font = hover_lines(card), narrow_font()
        panel = pygame.Rect(0, 0, 308, 20 * len(lines) + 118)
        panel.midbottom = (box.centerx, box.top - HAND_LIFT - 18)
        pixel.small_panel(surface, panel)
        for index, line in enumerate(lines):
            blit_text(surface, font, line, WHITE, panel, midtop=(panel.centerx, panel.top + 9 + 20 * index))
        draw_matrix(surface, card.card.family, pygame.Rect(panel.left + 10, panel.bottom - 102, 288, 92), defense=False)

    def _draw_pause(self, surface: pygame.Surface) -> None:
        entries = (MenuEntry(KEEP_PLAYING, self._resume, "popup-primary"),
                   MenuEntry(QUIT_PRACTICE, lambda: self.navigate("main_menu"), "popup-danger"))
        self._set_buttons(draw_menu_panel(
            surface, "PAUSED", "A practice match is not saved", entries,
            focus_index=self.focus_index, hover_index=self.hover_index, pressed_index=self.pressed_index))

    def _draw_kit_buttons(self, surface: pygame.Surface, first: int = 0) -> None:
        for index, button in enumerate(self.buttons):
            if index >= first:
                draw_kit_button(surface, button, focused=index == self.focus_index and not self.pointer,
                                hovered=index == self.hover_index, pressed=index == self.pressed_index, font_size=TEXT_27)

