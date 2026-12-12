"""HOW TO PLAY: one read-only page of short sections in the navy match style.

Opened from the main menu; Esc and BACK return to it. Every line is drawn with the
fit-audited ``blit_text`` so ``text_audit`` can check it at 1280x720.
"""

from __future__ import annotations

import pygame

from src.ui.style import (
    MATCH_FOCUS,
    HOW_TO_PLAY_COLUMN_GAP,
    HOW_TO_PLAY_MARGIN,
    HOW_TO_PLAY_ROW_GAP,
    MATCH_MUTED,
    MATCH_PANEL_EDGE_SOFT,
    MATCH_TEXT,
    TEXT_12,
    TEXT_15,
    TEXT_34,
)
from src.ui.football_ui_kit import (
    blit_text,
    draw_card,
    draw_kit_button,
    kit_button,
    match_font,
    plain_font,
    night_field,
)
from src.ui import pixel
from src.ui.screens import Navigate, Quit, Screen
from src.ui.text import wrap_text_lines
from src.ui.theme import Theme

TITLE = "HOW TO PLAY"
SUBTITLE = "The basics in one page. Hover any card in the game for details."
BACK = "BACK"

# (heading, paragraphs); each paragraph wraps inside its panel.
SECTIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("The run", (
        "Play a 10-week season. Three losses and you're fired.",
        "Survive week 10 to reach an eight-team playoff. Win three games for the title.",
    )),
    ("The shop", (
        "Before each week you shop. Spend AP on player upgrades, coach upgrades, "
        "and play cards. Unspent AP is lost at kickoff.",
        "NEXT DAY costs 1 AP and brings new offers.",
        "Bonus cards (draws, discards, energy, Challenge) are a once-a-half boost: each card "
        "can be played once per half, then sits out until halftime.",
    )),
    ("Offense vs defense", (
        "There are three kinds of runs and three kinds of passes. Any play can break "
        "loose; deep passes do it most. Players tire when you call them and rest when "
        "you don't. Bonus cards give both teams 1 stamina back; Breather, Water "
        "Break, and Second Wind restore more for your team.",
        "Your defense picks one kind of play to stop. If the offense calls that kind, "
        "it's stopped and often loses yards; guess right and it gains a little extra.",
        "On defense you pick one defense call per drive. It stays until they score, "
        "punt, or turn it over. The rival's call is secret: learn what works from "
        "the yards you gain.",
    )),
    ("Downs and 4th down", (
        "You get four downs to gain 10 yards for a first down.",
        "On 4th down, go for it, punt, or kick a field goal. After a touchdown, "
        "kick for 1 or play a card to try for 2.",
        "On any down you can punt or kick a field goal from the KICK menu.",
    )),
    ("Players", (
        "Power is strength. Volatility is how swingy results are; lower is steadier.",
        "Stamina is how much power a tired player keeps. Partners get +10% when both "
        "play a part.",
    )),
    ("Coaches", (
        "Your offense and defense coaches boost certain positions, for example QB +20%.",
        "Each coach also has one perk, such as extra yards on the first run of a drive.",
    )),
)

PANEL_TOP = 104
PARAGRAPH_GAP = 6
PANEL_BOTTOM = 640
BACK_RECT = pygame.Rect(1280 - HOW_TO_PLAY_MARGIN - 160, 656, 160, 42)


class HowToPlayScreen(Screen):
    """A read-only rules page; the only control is BACK."""

    def __init__(self, theme: Theme, navigate: Navigate, quit_application: Quit) -> None:
        super().__init__(theme, navigate, quit_application)

    def on_enter(self) -> None:
        super().on_enter()
        self.focus_index = 0
        self.hover_index = None
        self.pressed_index = None

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(night_field(surface.get_size()), (0, 0))
        page = surface.get_rect()
        blit_text(surface, plain_font(TEXT_34), TITLE, MATCH_FOCUS, page, topleft=(HOW_TO_PLAY_MARGIN, 22))
        blit_text(surface, match_font(TEXT_15, False), SUBTITLE, MATCH_MUTED, page, topleft=(HOW_TO_PLAY_MARGIN + 2, 66))
        pygame.draw.line(surface, MATCH_PANEL_EDGE_SOFT, (HOW_TO_PLAY_MARGIN, 92), (page.right - HOW_TO_PLAY_MARGIN, 92))
        pixel.draw_stars(surface)

        columns, rows = 2, (len(SECTIONS) + 1) // 2
        width = (page.width - 2 * HOW_TO_PLAY_MARGIN - HOW_TO_PLAY_COLUMN_GAP) // columns
        # Each row is as tall as its longer section needs, plus an even share of the rest.
        needs = [max(section_height(paragraphs, width) for _heading, paragraphs in SECTIONS[row * 2:row * 2 + 2])
                 for row in range(rows)]
        spare = (PANEL_BOTTOM - PANEL_TOP - HOW_TO_PLAY_ROW_GAP * (rows - 1) - sum(needs)) // rows
        top = PANEL_TOP
        for index, (heading, paragraphs) in enumerate(SECTIONS):
            column, row = index % columns, index // columns
            rect = pygame.Rect(HOW_TO_PLAY_MARGIN + column * (width + HOW_TO_PLAY_COLUMN_GAP),
                               top, width, needs[row] + spare)
            draw_section(surface, rect, heading, paragraphs)
            if column == columns - 1:
                top = rect.bottom + HOW_TO_PLAY_ROW_GAP

        back = kit_button(BACK, lambda: self.navigate("main_menu"), BACK_RECT, variant="kit-primary")
        self._set_buttons([back])
        draw_kit_button(surface, back, focused=back.focused,
                        hovered=self.hover_index == 0, pressed=self.pressed_index == 0)
        blit_text(surface, plain_font(TEXT_12), "ESC ALSO RETURNS TO THE MENU", MATCH_MUTED, page,
                  midright=(BACK_RECT.left - 16, BACK_RECT.centery))


def _wrapped(paragraphs: tuple[str, ...], width: int) -> list[tuple[str, ...]]:
    font = match_font(TEXT_15, False)
    return [wrap_text_lines(paragraph, font, width - 40) for paragraph in paragraphs]


def section_height(paragraphs: tuple[str, ...], width: int) -> int:
    """The height of a section ``width`` wide that shows all its text."""
    lines = sum(len(lines) for lines in _wrapped(paragraphs, width))
    return 52 + lines * match_font(TEXT_15, False).get_height() + PARAGRAPH_GAP * (len(paragraphs) - 1)


def draw_section(surface: pygame.Surface, rect: pygame.Rect, heading: str,
                 paragraphs: tuple[str, ...]) -> None:
    draw_card(surface, rect, heading)
    body = pygame.Rect(rect.left + 20, rect.top + 42, rect.width - 40, rect.height - 48)
    font = match_font(TEXT_15, False)
    y = body.top
    for lines in _wrapped(paragraphs, rect.width):
        for line in lines:
            blit_text(surface, font, line, MATCH_TEXT, body, topleft=(body.left, y))
            y += font.get_height()
        y += PARAGRAPH_GAP
