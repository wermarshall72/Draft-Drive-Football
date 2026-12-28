"""The desktop main menu: the stadium backdrop, whose crowd and ribbons move, the DRAFT DRIVE FOOTBALL logo,
a side panel of buttons (the selected one with a yellow ring and the play arrow), the
YOUR PROGRAM badge (the stadium's big screen), save and profile notices, and the help bar that describes the
selected button."""

from collections.abc import Callable
from dataclasses import dataclass

import pygame

from src.ui import pixel
from src.ui.style import (
    INK,
    MENU_MUTED,
    MENU_TEXT,
    MENU_LOGO_FOOTBALL,
    PANEL_LO,
    RED_DK,
    RED_TEXT,
    TEXT_17,
    TEXT_21,
    TEXT_27,
    TEXT_66,
    YELLOW,
    BUTTON_OFF_TEXT,
    BUTTON_TEXT,
    TURF_BACK_TEXT,
)
from src.ui import frame_clock
from src.profile import MainMenuState
from src.engine.football_ai_settings import FootballAIDifficulty
from src.ui.football_pause_menu import MenuEntry, draw_menu_panel
from src.ui.football_ui_kit import CARD_STRIP, blit_text, draw_title_panel, narrow_font, plain_font
from src.ui.main_menu_art import STEP_MS, draw_menu_field, draw_menu_motion
from src.ui.screens import GAME_NAME, Navigate, Quit, Screen
from src.ui.team_helmet import team_initial
from src.ui.text import wrap_text_lines
from src.ui.theme import Theme
from src.ui.widgets import Button

CONTINUE_RUN = "CONTINUE RUN"
START_RUN = "START RUN"
START_NEW_RUN = "START NEW RUN"
CANCEL = "CANCEL"
REPLACE_TITLE = "START A NEW RUN?"
ABANDON_SAVE = "ABANDON SAVE"
PRACTICE_MATCH = "PRACTICE MATCH"
HOW_TO_PLAY = "HOW TO PLAY"
COLLECTION = "COLLECTION"
GAME_TITLE = GAME_NAME.upper()
TITLE_LINES = ("DRAFT DRIVE", "FOOTBALL")  # the logo: GAME_TITLE on two lines
TAGLINE = "BUILD YOUR PROGRAM  /  CALL THE GAME"
PANEL_TITLE = "MAIN MENU"
DIFFICULTY_LABEL = "OPPONENT DIFFICULTY"
PROGRAM_LABEL = "YOUR PROGRAM"

MARGIN = 40
TITLE_TOP = 18
TITLE_SIZE = TEXT_66  # the 5x7 font at 6x
TAGLINE_TOP = 142
SIDE_PANEL = pygame.Rect(MARGIN, 172, 500, 0)  # its height follows the buttons
BUTTON_HEIGHT = 40
BUTTON_GAP = 6
DIFFICULTY_HEIGHT = 34
PANEL_PAD = 18
BADGE = pygame.Rect(840, 24, 400, 0)  # YOUR PROGRAM; its height follows the name
HELP_BAR = pygame.Rect(MARGIN, 642, 1200, 49)
NOTICE_GAP = 12
NOTICE_WIDTH = 500
NOTICE_BOTTOM = 376  # above the helmet


@dataclass(frozen=True)
class MenuSaveNotice:
    """A short message about the saved run (restored, damaged, or unloadable).

    ``abandonable`` notices describe a save that is kept on disk but can't be
    continued; the menu then offers ABANDON SAVE and confirms START RUN.
    """

    title: str
    message: str
    abandonable: bool = False


def _marquee(surface: pygame.Surface, text: str, rect: pygame.Rect,
             font: pygame.font.Font, color: pygame.Color) -> None:
    """Keep long, unrestricted profile names and error details legible."""
    rendered = font.render(text, True, color)
    old_clip = surface.get_clip()
    surface.set_clip(old_clip.clip(rect))
    if rendered.get_width() <= rect.width:
        x = rect.left
    else:
        distance = rendered.get_width() - rect.width
        # Pause at both ends so the beginning and end are easy to read.
        travel = distance * 35
        phase = frame_clock.ticks() % (travel * 2 + 3000)  # a long name scrolls
        if phase < 1500:
            offset = 0
        elif phase < 1500 + travel:
            offset = (phase - 1500) // 35
        elif phase < 3000 + travel:
            offset = distance
        else:
            offset = distance - (phase - 3000 - travel) // 35
        x = rect.left - offset
    surface.blit(rendered, (x, rect.centery - rendered.get_height() // 2))
    surface.set_clip(old_clip)


class FootballMainMenuScreen(Screen):
    def __init__(
        self,
        theme: Theme,
        menu_state: MainMenuState | None,
        profile_error: str | None,
        navigate: Navigate,
        quit_application: Quit,
        on_start_run: Callable[[FootballAIDifficulty], None],
        *,
        on_continue_run: Callable[[], None] = lambda: None,
        run_summary: Callable[[], tuple[str, str] | None] = lambda: None,
        save_notice: Callable[[], MenuSaveNotice | None] = lambda: None,
        on_abandon_save: Callable[[], None] = lambda: None,
    ) -> None:
        super().__init__(theme, navigate, quit_application)
        self.menu_state = menu_state
        self.profile_error = profile_error
        self.on_start_run = on_start_run
        self.on_continue_run = on_continue_run
        # (menu summary, replace-warning summary) for a remembered run, else None.
        self.run_summary = run_summary
        self.save_notice = save_notice
        self.on_abandon_save = on_abandon_save
        self.confirm_replace = False
        self.difficulty = FootballAIDifficulty.STANDARD
        self.menu_font = plain_font(TEXT_27)
        self.small_font = plain_font(TEXT_17)
        self.detail_font = plain_font(TEXT_17)
        self.badge_font = plain_font(TEXT_21)
        self.keyboard_focus = True

    def on_enter(self) -> None:
        super().on_enter()
        self.focus_index = 0
        self.hover_index = None
        self.pressed_index = None
        self.keyboard_focus = True
        self.confirm_replace = False

    def on_exit(self) -> None:
        super().on_exit()
        self.hover_index = None
        self.pressed_index = None

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.WINDOWLEAVE:
            self.hover_index = None
            self.pressed_index = None
            return
        if event.type == pygame.KEYDOWN:
            self.hover_index = None
            self.pressed_index = None
            self.keyboard_focus = True
        elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            self.keyboard_focus = False
        if (
            self.confirm_replace
            and event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
        ):
            self._cancel_replace()
            return
        super().handle_event(event)

    def _blocked_save(self) -> bool:
        notice = self.save_notice()
        return notice is not None and notice.abandonable

    def _abandon_save(self) -> None:
        self.on_abandon_save()
        self._reset_focus()

    def _start_run_pressed(self) -> None:
        if self.run_summary() is not None or self._blocked_save():
            self.confirm_replace = True
            self._reset_focus()
            return
        self.on_start_run(self.difficulty)

    def _confirm_replace(self) -> None:
        self.confirm_replace = False
        self.on_start_run(self.difficulty)

    def _cancel_replace(self) -> None:
        self.confirm_replace = False
        self._reset_focus(focus=1)

    def _reset_focus(self, focus: int = 0) -> None:
        self.buttons = []
        self.focus_index = focus
        self.hover_index = None
        self.pressed_index = None

    # -- drawing -------------------------------------------------------------------

    def _team_name(self) -> str:
        return self.menu_state.profile.team_name if self.menu_state else "NEW TEAM"

    def draw(self, surface: pygame.Surface) -> None:
        letter = team_initial(self.menu_state.profile.team_name) if self.menu_state else ""
        draw_menu_field(surface, self.theme.primary, self.theme.secondary, letter)
        step = frame_clock.now() // STEP_MS
        draw_menu_motion(surface, self.theme.primary, self.theme.secondary, letter, step)
        if frame_clock.visible():
            frame_clock.wake_at((step + 1) * STEP_MS, settle=False)
        self._draw_logo(surface)
        badge = self._draw_badge(surface)

        summary = self.run_summary() if self.menu_state is not None else None
        continuing = summary is not None
        if not continuing and not self._blocked_save():
            self.confirm_replace = False
        buttons, first_difficulty, panel = self._layout(continuing)
        notice = self.save_notice() if self.menu_state is not None else None
        show_notice = notice is not None and not self.profile_error
        notice_rect = pygame.Rect(badge.right - NOTICE_WIDTH, badge.bottom + NOTICE_GAP,
                                  NOTICE_WIDTH, NOTICE_BOTTOM - badge.bottom - NOTICE_GAP)
        if show_notice and notice.abandonable:
            button = pygame.Rect(0, 0, 190, 34)
            button.topright = (notice_rect.right - 14, notice_rect.top + 14)
            buttons.append(Button(ABANDON_SAVE, self._abandon_save, button, variant="abandon"))
        if self.focus_index == 0 and self.menu_state is None:
            self.focus_index = 5 if self.profile_error is None else 8  # CREATE PROFILE, or QUIT
        if not self.confirm_replace:
            self._set_buttons(buttons)
        else:
            for button in buttons:
                button.focused = False

        details = {
            CONTINUE_RUN: summary[0] if summary else "",
            START_RUN: (
                "Abandon the current run and draft a new team."
                if continuing
                else "Set the saved run aside and draft a new team."
                if self._blocked_save()
                else "Draft your team and begin a new run."
            ),
            ABANDON_SAVE: "Set the saved run aside (its file is kept) and start fresh.",
            "SETTINGS": "Edit your team, colors, and audio volume.",
            PRACTICE_MATCH: "One short match on new, simpler rules. It never touches your run.",
            HOW_TO_PLAY: "Learn the basics: the run, the shop, offense vs defense, and players.",
            COLLECTION: "Look up every play, defense call, card, player, coach, and upgrade.",
            "CREATE PROFILE": "Create a team before starting a run.",
            "QUIT": "Exit the game.",
        }
        menu_active = not self.confirm_replace
        selected = self.focus_index if self.keyboard_focus else self.hover_index
        if not menu_active:
            selected = None
        draw_title_panel(surface, panel, PANEL_TITLE, sizes=(TEXT_21,))
        label_y = buttons[first_difficulty].rect.top - 8
        blit_text(surface, self.small_font, DIFFICULTY_LABEL, MENU_MUTED, panel,
                  bottomleft=(panel.left + PANEL_PAD, label_y))
        for index, button in enumerate(buttons):
            pressed = menu_active and self.pressed_index == index
            if button.variant == "abandon":
                continue  # drawn on its notice below
            self._draw_button(surface, button, selected == index, pressed,
                              small=first_difficulty <= index < first_difficulty + 3)

        if show_notice:
            abandon = next((b for b in buttons if b.variant == "abandon"), None)
            self._draw_notice(surface, notice_rect, notice.title, notice.message, abandon,
                              selected is not None and abandon is not None
                              and buttons.index(abandon) == selected,
                              menu_active and abandon is not None
                              and self.pressed_index == buttons.index(abandon))
        elif self.profile_error:
            self._draw_notice(surface, notice_rect, "PROFILE COULD NOT LOAD",
                              "Resolve the saved file outside the game; it will not be "
                              f"overwritten. {self.profile_error}")
        elif self.theme.warning and self.menu_state:
            self._draw_notice(surface, notice_rect, "COLOR FALLBACK", self.theme.warning)

        pixel.panel(surface, HELP_BAR)
        pixel.draw_icon(surface, "play", MENU_MUTED, midleft=(HELP_BAR.left + 18, HELP_BAR.centery))
        active_button = (
            buttons[selected] if selected is not None and 0 <= selected < len(buttons) else None
        )
        if active_button and active_button.enabled:
            message = details.get(active_button.label, "Select the local opponent's difficulty.")
        elif continuing and summary:
            message = f"SAVED RUN: {summary[0]}"
        else:
            message = "Choose a difficulty, then start a new run."
        _marquee(surface, message, pygame.Rect(HELP_BAR.left + 40, HELP_BAR.top + 8,
                                               HELP_BAR.width - 72, 32),
                 self.detail_font, MENU_TEXT)
        if self.confirm_replace and summary is not None:
            self._draw_replace_confirmation(
                surface, f"Your current run ({summary[1]}) will be lost."
            )
        elif self.confirm_replace and self._blocked_save():
            self._draw_replace_confirmation(
                surface, "The saved run will be set aside; its file is kept."
            )
        else:
            self.confirm_replace = False

    def _layout(self, continuing: bool) -> tuple[list[Button], int, pygame.Rect]:
        """The side panel's buttons top to bottom (the tab order), the index of EASY,
        and the panel."""
        left = SIDE_PANEL.left + PANEL_PAD
        width = SIDE_PANEL.width - 2 * PANEL_PAD
        y = SIDE_PANEL.top + CARD_STRIP + PANEL_PAD

        def row(height: int = BUTTON_HEIGHT) -> pygame.Rect:
            nonlocal y
            box = pygame.Rect(left, y, width, height)
            y += height + BUTTON_GAP
            return box

        buttons: list[Button] = []
        if continuing:
            buttons.append(Button(CONTINUE_RUN, self.on_continue_run, row(), variant="continue"))
        buttons.append(Button(START_RUN, self._start_run_pressed, row(),
                              enabled=self.menu_state is not None, role="go"))
        y += self.small_font.get_height() + 8  # OPPONENT DIFFICULTY
        first_difficulty = len(buttons)
        line = row(DIFFICULTY_HEIGHT)
        gap = 10
        step = (line.width + gap) // 3
        for index, difficulty in enumerate(FootballAIDifficulty):
            box = pygame.Rect(line.left + index * step, line.top,
                              line.width - 2 * step if index == 2 else step - gap, line.height)
            buttons.append(Button(
                difficulty.value.upper(),
                lambda choice=difficulty: self._select_difficulty(choice),
                box,
                variant="toggle-on" if difficulty is self.difficulty else "quiet",
            ))
        y += 6
        buttons.extend((
            Button(PRACTICE_MATCH, lambda: self.navigate("practice"), row(),
                   enabled=self.menu_state is not None, role="go"),
            Button("SETTINGS" if self.menu_state else "CREATE PROFILE",
                   lambda: self.navigate("settings"), row(),
                   enabled=self.profile_error is None, role="open"),
            Button(HOW_TO_PLAY, lambda: self.navigate("how_to_play"), row(), role="open"),
            Button(COLLECTION, lambda: self.navigate("collection"), row(), role="open"),
            Button("QUIT", self.quit_application, row(), role="danger"),
        ))
        panel = pygame.Rect(SIDE_PANEL.left, SIDE_PANEL.top, SIDE_PANEL.width,
                            y - BUTTON_GAP + PANEL_PAD - SIDE_PANEL.top)
        return buttons, first_difficulty, panel

    def _draw_logo(self, surface: pygame.Surface) -> None:
        """DRAFT DRIVE / FOOTBALL in big yellow pixel letters (each with its ink
        shadow), the pixel football after FOOTBALL, and the tagline."""
        font = plain_font(TITLE_SIZE)
        page = surface.get_rect()
        y = TITLE_TOP
        last = None
        for line in TITLE_LINES:
            last = blit_text(surface, font, line, YELLOW, page, topleft=(MARGIN, y))
            y = last.bottom + 4
        ball = pixel.football(tuple(pygame.Color(MENU_LOGO_FOOTBALL))[:3], 5)
        surface.blit(ball, ball.get_rect(midleft=(last.right + 8, last.top + 21)))
        blit_text(surface, self.small_font, TAGLINE, TURF_BACK_TEXT, page,
                  topleft=(MARGIN + 2, TAGLINE_TOP))

    def _draw_badge(self, surface: pygame.Surface) -> pygame.Rect:
        """YOUR PROGRAM: the team's colors and its whole name (narrow, then two lines,
        when it is long)."""
        name = self._team_name().upper()
        room = BADGE.width - 2 * 16 - 38
        font, lines = self.badge_font, (name,)
        if font.size(name)[0] > room:
            font = narrow_font()
            lines = wrap_text_lines(name, font, room)
        line_height = font.get_height() + 2
        badge = pygame.Rect(BADGE.left, BADGE.top, BADGE.width,
                            CARD_STRIP + 14 + len(lines) * line_height + 10)
        draw_title_panel(surface, badge, PROGRAM_LABEL, sizes=(TEXT_17,))
        body = pygame.Rect(badge.left + 16, badge.top + CARD_STRIP + 12, badge.width - 32,
                           len(lines) * line_height)
        for index, color in enumerate((self.theme.primary, self.theme.secondary)):
            chip = pygame.Rect(body.left + index * 16, body.centery - 9, 12, 18)
            pixel.rect(surface, INK, chip.inflate(4, 4))
            pixel.rect(surface, color, chip)
        for index, line in enumerate(lines):
            blit_text(surface, font, line, MENU_TEXT, badge,
                      topleft=(body.left + 38, body.top + index * line_height))
        return badge

    def _draw_notice(self, surface: pygame.Surface, rect: pygame.Rect, title: str,
                     message: str, abandon: Button | None = None, selected: bool = False,
                     pressed: bool = False) -> None:
        """A save or profile problem: a red-framed kit panel under YOUR PROGRAM."""
        font = narrow_font()
        text_room = rect.width - 28
        lines = wrap_text_lines(message, font, text_room)
        head = max(self.small_font.get_height(), abandon.rect.height if abandon else 0)
        rect.height = min(rect.height, 14 + head + 8 + len(lines) * font.get_height() + 12)
        inside = pixel.panel(surface, rect, fill=PANEL_LO, border=RED_DK)
        title_room = (abandon.rect.left - 12 if abandon else inside.right - 10) - (rect.left + 14)
        blit_text(surface, self.small_font if self.small_font.size(title)[0] <= title_room
                  else font, title, RED_TEXT, rect, topleft=(rect.left + 14, rect.top + 14))
        y = rect.top + 14 + head + 8
        fits = (inside.bottom - y) // font.get_height()
        if len(lines) > max(1, fits):
            # Too long for the room left (an unexpected error detail): it scrolls.
            _marquee(surface, message, pygame.Rect(rect.left + 14, y, text_room, font.get_height()),
                     font, MENU_TEXT)
        else:
            for line in lines:
                blit_text(surface, font, line, MENU_TEXT, rect, topleft=(rect.left + 14, y))
                y += font.get_height()
        if abandon is not None:
            self._draw_button(surface, abandon, selected, pressed, small=True)

    def _draw_replace_confirmation(self, surface: pygame.Surface, message: str) -> None:
        entries = (
            MenuEntry(CANCEL, self._cancel_replace),
            MenuEntry(START_NEW_RUN, self._confirm_replace, "popup-danger"),
        )
        buttons = draw_menu_panel(
            surface, REPLACE_TITLE, message, entries,
            focus_index=self.focus_index if self.focus_index < len(entries) else 0,
            hover_index=self.hover_index, pressed_index=self.pressed_index,
            width=460, button_width=380,
        )
        self._set_buttons(buttons)

    def _draw_button(self, surface: pygame.Surface, button: Button, selected: bool,
                     pressed: bool, *, small: bool = False) -> None:
        """A kit button: the selected one has the yellow ring and the play arrow; a chosen
        difficulty keeps the toggle's yellow edge and letters."""
        rect = button.rect
        chosen = button.variant == "toggle-on"
        if selected and button.enabled:
            pixel.focus_ring(surface, rect, 0)
        face = pixel.button_face(surface, rect, button.job, enabled=button.enabled,
                                 lit=selected, on=chosen, pressed=pressed and button.enabled)
        ink = YELLOW if chosen else BUTTON_TEXT if button.enabled else BUTTON_OFF_TEXT
        font = self.small_font if small else self.menu_font
        arrow = pixel.icon("play", BUTTON_TEXT, pixel.DOT if small else 3)
        if small:
            width = font.size(button.label)[0] + (arrow.get_width() + 8 if selected else 0)
            left = face.centerx - width // 2
        else:
            left = face.left + 20
        if selected:
            surface.blit(arrow, arrow.get_rect(midleft=(left, face.centery)))
        if selected or not small:
            left += arrow.get_width() + (8 if small else 14)
        label = blit_text(surface, font, button.label, ink, rect, midleft=(left, face.centery + 1))
        if button.variant == "continue":
            tag = pygame.Rect((0, 0), self.small_font.size("RESUME")).inflate(14, 8)
            tag.midright = (face.right - 14, face.centery)
            if tag.left > label.right + 8:
                pixel.rect(surface, INK, tag)
                blit_text(surface, self.small_font, "RESUME", YELLOW, rect, center=tag.center)

    def _select_difficulty(self, difficulty: FootballAIDifficulty) -> None:
        self.difficulty = difficulty
