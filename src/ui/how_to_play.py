"""HOW TO PLAY: one read-only page of short sections, each a kit panel with its
heading on a title strip in the 5x7 font.

The icons of the run screens stand beside the ideas they name: the sword for
offense, the shield for defense, the gold whistle for AP, and the power,
Big Play, and stamina icons inside the text. MATCH THE SYMBOLS shows in pictures
what a defense does to a play. Opened from the main menu; Esc and
BACK return to it. Every line is drawn with the fit-audited ``blit_text`` so
``text_audit`` can check it at 1280x720.
"""

from __future__ import annotations

import pygame

from src.engine.football_enums import FootballCardFamily
from src.ui.style import (
    MATCH_DANGER,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_FOCUS,
    HOW_TO_PLAY_COLUMN_GAP,
    HOW_TO_PLAY_MARGIN,
    HOW_TO_PLAY_ROW_GAP,
    MATCH_TEXT,
    TEXT_12,
    TEXT_15,
    TEXT_17,
    TEXT_27,
    TEXT_40,
    YEL_DK,
    TURF_BACK_TEXT,
)
from src.ui.football_ui_kit import (
    blit_text,
    blit_title,
    draw_kit_button,
    draw_title_panel,
    kit_button,
    match_font,
    narrow_font,
    plain_font,
    turf_field,
)
from src.ui import pixel
from src.ui.play_symbols import draw_versus, versus_width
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
        "Before each week, spend AP on your TEAM (players, up to 5 coaches) and your "
        "PLAYBOOK. A sold coach pays back half its price. Unspent AP is saved.",
        "NEXT DAY brings new offers for 1 AP, then 2, then 3 (1 again next shop). Special versions of a play "
        "or call carry a round variant symbol, ringed in gold when it applies.",
        "Bonus cards (draws, discards, energy, Challenge) are a once-a-half boost: each card "
        "can be played once per half, then sits out until halftime.",
    )),
    ("Offense vs defense", (
        "There are two runs and two passes. Inside Run and Short Pass are safe; Outside "
        "Run and Deep Pass gain more but miss more. One player leads each card, and only "
        "their power counts. Leading tires them; everyone else rests.",
        "Pick one defense call per drive. It stays until they score, punt, or turn it "
        "over. The rival's call is secret: learn from the yards you gain.",
    )),
    ("Downs and 4th down", (
        "You get four downs to gain 10 yards for a first down.",
        "On 4th down, go for it, punt, or kick a field goal. After a touchdown, "
        "kick for 1 or play a card to try for 2.",
        "On any down you can punt or kick a field goal from the KICK menu.",
    )),
    ("Players", (
        "A player's perk works only on cards they lead. A gold card title means it's on.",
        "Power is strength. Big Play is the chance to break a long gain or wreck a play.",
        "Stamina is how much power a tired player keeps. Bonus cards give both teams 1 "
        "stamina back; Breather, Water Break, and Second Wind give your team more.",
    )),
    ("Coaches", (
        "You hire one offense and one defense head coach for the whole run. Each has one "
        "rule that works whoever leads the card.",
        "Assistant coaches from the shop add bonuses of their own.",
    )),
)

# Icons beside a paragraph, by (section heading, paragraph index): the paragraph's
# first line starts after them. Power, Big Play, and stamina sit in the text.
ICONS: dict[tuple[str, int], tuple[str, ...]] = {
    ("The shop", 0): ("whistle",),
    ("The shop", 1): ("whistle",),
    ("Offense vs defense", 0): ("sword",),
    ("Offense vs defense", 1): ("shield",),
    ("Downs and 4th down", 0): ("sword",),
    ("Coaches", 0): ("sword", "shield"),
}
ICON_GAP = 6

# What one defense does to three plays, in pictures: (their play, the result, why).
MATCH_HEADING = "Match the symbols"
MATCH_DEFENSE = FootballCardFamily.INSIDE_RUN
MATCHES = (
    (FootballCardFamily.INSIDE_RUN, "STOPPED", "SAME SYMBOL", MATCH_GOOD),
    (FootballCardFamily.OUTSIDE_RUN, "SLOWED", "SAME COLOR", MATCH_GOLD),
    (FootballCardFamily.DEEP_PASS, "WIDE OPEN", "OTHER COLOR", MATCH_DANGER),
)
MATCH_SIDE = 40  # how tall each symbol is
# The headings down each column.
COLUMNS = (("The run", "Offense vs defense", MATCH_HEADING, "Coaches"),
           ("The shop", "Downs and 4th down", "Players"))
HEADING_SIZES = (TEXT_27, TEXT_17)  # the 5x7 font at 3x, else 2x
HEADING_STRIP = 44  # taller than CARD_STRIP: the 3x heading and its shadow sit inside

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
        surface.blit(turf_field(surface.get_size()), (0, 0))
        page = surface.get_rect()
        title = blit_title(surface, plain_font(TEXT_40), ((TITLE, MATCH_FOCUS),), page,
                           (HOW_TO_PLAY_MARGIN, 16), self.title_flip)
        pixel.rect(surface, YEL_DK, (title.left, title.bottom, title.width - 4, 4))
        blit_text(surface, match_font(TEXT_15, False), SUBTITLE, TURF_BACK_TEXT, page,
                  topleft=(HOW_TO_PLAY_MARGIN + 2, title.bottom + 14))

        width = (page.width - 2 * HOW_TO_PLAY_MARGIN - HOW_TO_PLAY_COLUMN_GAP) // len(COLUMNS)
        texts = dict(SECTIONS)
        for column, headings in enumerate(COLUMNS):
            # Each section is as tall as it needs, plus an even share of the column's rest.
            needs = [match_height() if heading == MATCH_HEADING else section_height(heading, texts[heading], width)
                     for heading in headings]
            spare = (PANEL_BOTTOM - PANEL_TOP - HOW_TO_PLAY_ROW_GAP * (len(needs) - 1) - sum(needs)) // len(needs)
            rect = pygame.Rect(HOW_TO_PLAY_MARGIN + column * (width + HOW_TO_PLAY_COLUMN_GAP), PANEL_TOP, width, 0)
            for heading, need in zip(headings, needs):
                rect.height = need + spare
                if heading == MATCH_HEADING:
                    draw_matches(surface, rect)
                else:
                    draw_section(surface, rect, heading, texts[heading])
                rect.top = rect.bottom + HOW_TO_PLAY_ROW_GAP

        back = kit_button(BACK, lambda: self.navigate("main_menu"), BACK_RECT, role="back")
        self._set_buttons([back])
        draw_kit_button(surface, back, focused=back.focused,
                        hovered=self.hover_index == 0, pressed=self.pressed_index == 0)
        blit_text(surface, plain_font(TEXT_12), "ESC ALSO RETURNS TO THE MENU", TURF_BACK_TEXT, page,
                  midright=(BACK_RECT.left - 16, BACK_RECT.centery))


BODY_LEFT = 20  # the text's inset from the panel's edge
BODY_TOP = HEADING_STRIP + 12


def _icon_width(names: tuple[str, ...]) -> int:
    return sum(pixel.icon(name).get_width() + ICON_GAP for name in names)


def _wrap_after(text: str, font, width: int, indent: int) -> tuple[str, ...]:
    """``text`` wrapped to ``width``; its first line leaves ``indent`` for the icons."""
    if not indent:
        return wrap_text_lines(text, font, width)
    words = text.split()
    first = ""
    while words and font.size(f"{first} {words[0]}".strip())[0] <= width - indent:
        first = f"{first} {words.pop(0)}".strip()
    rest = wrap_text_lines(" ".join(words), font, width) if words else ()
    return (first, *rest)


def _wrapped(heading: str, paragraphs: tuple[str, ...], width: int) -> list[tuple[str, ...]]:
    font = match_font(TEXT_15, False)
    return [_wrap_after(paragraph, font, width - 2 * BODY_LEFT,
                        _icon_width(ICONS.get((heading, index), ())))
            for index, paragraph in enumerate(paragraphs)]


def section_height(heading: str, paragraphs: tuple[str, ...], width: int) -> int:
    """The height of a section ``width`` wide that shows all its text."""
    lines = sum(len(lines) for lines in _wrapped(heading, paragraphs, width))
    return (BODY_TOP + 12 + lines * match_font(TEXT_15, False).get_height()
            + PARAGRAPH_GAP * (len(paragraphs) - 1))


def draw_section(surface: pygame.Surface, rect: pygame.Rect, heading: str,
                 paragraphs: tuple[str, ...]) -> None:
    draw_title_panel(surface, rect, heading.upper(), sizes=HEADING_SIZES, strip=HEADING_STRIP)
    body = pygame.Rect(rect.left + BODY_LEFT, rect.top + BODY_TOP, rect.width - 2 * BODY_LEFT,
                       rect.height - BODY_TOP - 6)
    font = match_font(TEXT_15, False)
    y = body.top
    for index, lines in enumerate(_wrapped(heading, paragraphs, rect.width)):
        x = body.left
        for name in ICONS.get((heading, index), ()):
            mark = pixel.draw_icon(surface, name, midleft=(x, y + font.get_height() // 2))
            x = mark.right + ICON_GAP
        for line in lines:
            blit_text(surface, font, line, MATCH_TEXT, body, topleft=(x, y))
            x = body.left
            y += font.get_height()
        y += PARAGRAPH_GAP


def match_height() -> int:
    return HEADING_STRIP + MATCH_SIDE + 22


def draw_matches(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Three rival plays beside the same defense: what the symbols and colors tell you."""
    draw_title_panel(surface, rect, MATCH_HEADING.upper(), sizes=HEADING_SIZES, strip=HEADING_STRIP)
    body = pygame.Rect(rect.left + BODY_LEFT, rect.top + HEADING_STRIP, rect.width - 2 * BODY_LEFT,
                       rect.height - HEADING_STRIP - 4)
    big, small = plain_font(TEXT_17), narrow_font()
    symbols = versus_width(MATCH_SIDE) + 8
    widths = [symbols + max(big.size(result)[0], small.size(why)[0]) for _play, result, why, _ink in MATCHES]
    gap = (body.width - sum(widths)) // (len(MATCHES) - 1)
    x = body.left
    for (play, result, why, ink), width in zip(MATCHES, widths):
        draw_versus(surface, play, MATCH_DEFENSE, (x, body.centery), MATCH_SIDE)
        blit_text(surface, big, result, ink, body, bottomleft=(x + symbols, body.centery + 1))
        blit_text(surface, small, why, MATCH_TEXT, body, topleft=(x + symbols, body.centery + 2))
        x += width + gap
