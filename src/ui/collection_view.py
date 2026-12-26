"""The Collection: a full-screen, read-only look at everything in the game (plan step 22N).

``CollectionView`` is the whole screen: five tabs (two of them in pages), a grid of pictures, and a details panel.
The pause menu opens it over a run (``PauseMenu.open_collection``) and the main menu opens
it on its own (``CollectionScreen``). It keeps only which tab, tile, and button are
picked, and never holds a run: ``draw`` is told what the human has (``owned_marks``).

Pointing at a tile shows it in the panel; clicking it, or moving to it with the keyboard,
chooses it, so it stays when the pointer leaves. Rules: docs/rules/screens.md.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

import pygame

from src.ui import pixel
from src.ui.collection_items import (
    BONUS,
    COACHES,
    HEAD_GROUP,
    DEFENSE_PERK_GROUP,
    OFFENSE_PERK_GROUP,
    PLAYERS,
    PLAYS,
    SHOP_COACH_GROUP,
    SPECIAL_GROUP,
    STATS_NOTE,
    TABS,
    UPGRADES,
    CollectionItem,
    Owned,
    tab_count,
    tab_items,
)
from src.ui.collection_pictures import CollectionArt, TileState
from src.ui.football_ui_kit import (
    balanced_lines,
    blit_text,
    blit_title,
    draw_ap_amount,
    draw_kit_button,
    fitting_font,
    narrow_font,
    plain_font,
    rarity_color,
    rarity_label,
    turf_field,
)
from src.ui.motion import MotionClock, TitleFlip
from src.ui.screens import Navigate, Quit, Screen
from src.ui.style import (
    COLLECTION_LINE,
    COLLECTION_MARGIN,
    COLLECTION_SENTENCE_LINE,
    COLLECTION_TAB_GAP,
    MATCH_FOCUS,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_MUTED,
    MATCH_TEXT,
    PANEL_EDGE,
    TEXT_16,
    TEXT_40,
    TURF_BACK_TEXT,
)
from src.ui.text import wrap_without_orphan
from src.ui.theme import Theme
from src.ui.widgets import Button
from src.ui.upgrade_symbols import draw_duration

TITLE = "COLLECTION"
BACK_LABEL = "BACK [ESC]"
BACK_RECT = pygame.Rect(1050, 14, 206, 46)
TAB_TOP, TAB_HEIGHT = 74, 44
GRID = pygame.Rect(24, 130, 846, 574)
DETAILS = pygame.Rect(884, 130, 372, 574)
INNER = DETAILS.inflate(-40, -32)
PICTURE_HEIGHT = 190  # the panel's picture at most; long rules leave it less
PLAYER_PICTURE = 122  # every perk's: the names stay put from tile to tile
PERK_NOTE = "A perk works only on the plays or defense calls its player leads."
LEFT, WIDTH = GRID.left + 16, GRID.width - 32

TAB_VARIANT = "collection-tab"
PAGE_VARIANT = "collection-page"
ITEM_VARIANT = "collection-item"
BACK_VARIANT = "collection-back"


@dataclass
class CollectionButton(Button):
    key: str = ""  # what it picks: a tab or an item's key

    @property
    def spot(self) -> tuple[str, str]:
        """Which control this is, whatever its place in the list."""
        return self.variant, self.key


@dataclass(frozen=True)
class _Grid:
    """Where a tab's groups go: each group's heading and first tile, its columns, and its
    tiles' size and step."""

    top: int  # the heading's
    columns: int
    size: tuple[int, int]
    step: tuple[int, int]
    left: int = LEFT


_CARD_ROW = {"columns": 6, "size": (126, 150), "step": (137, 0)}
_UPGRADE_ROW = {"columns": 3, "size": (263, 150), "step": (275, 0)}
HEADING_HEIGHT = 26
PAGE_TOP, PAGE_HEIGHT = 142, 38  # the page buttons of a tab with more than one
_Groups = tuple[tuple[_Grid, tuple[str, ...]], ...]
# A tab's pages by name. In a page, groups by the row of headings they share; a group starts
# where the one before it ends.
_PAGES: dict[str, dict[str, _Groups]] = {
    PLAYS: {
        "PLAYS + CALLS": (
            (_Grid(196, 6, (126, 164), (137, 0)), ("PLAYS",)),
            (_Grid(420, 6, (126, 164), (137, 0)), ("DEFENSE CALLS",)),
        ),
        SPECIAL_GROUP: ((_Grid(196, 4, (196, 62), (206, 76)), (SPECIAL_GROUP,)),),
    },
    BONUS: {BONUS: (
        (_Grid(140, **_CARD_ROW), ("BONUS CARDS",)),
        (_Grid(326, **_CARD_ROW), ("ENERGY CARDS", "CARD SERVICES")),
        (_Grid(512, **_CARD_ROW), ("PAYDAY CARDS", "BYE WEEK")),
    )},
    PLAYERS: {PLAYERS: (
        (_Grid(140, 5, (154, 108), (164, 116)), (OFFENSE_PERK_GROUP,)),
        (_Grid(412, 5, (154, 108), (164, 116)), (DEFENSE_PERK_GROUP,)),
    )},
    COACHES: {
        HEAD_GROUP: ((_Grid(196, 6, (126, 146), (137, 156)), (HEAD_GROUP,)),),
        SHOP_COACH_GROUP: ((_Grid(188, 8, (96, 92), (102, 97)), (SHOP_COACH_GROUP,)),),
    },
    UPGRADES: {UPGRADES: (
        (_Grid(140, **_UPGRADE_ROW), ("NEXT GAME",)),
        (_Grid(326, **_UPGRADE_ROW), ("WHOLE RUN",)),
        (_Grid(512, **_UPGRADE_ROW), ("SPONSOR",)),
    )},
}
_PLAYER_NOTE = pygame.Rect(LEFT, 676, WIDTH, 22)


def tab_pages(tab: str) -> tuple[str, ...]:
    return tuple(_PAGES[tab])


def tile_rects(tab: str, page: str | None = None) -> tuple[tuple[CollectionItem, pygame.Rect, int], ...]:
    """Every tile a page of a tab shows (its first without ``page``): the item, its place,
    and its number in its group."""
    items = tab_items(tab)
    placed = []
    for grid, groups in _PAGES[tab][page or tab_pages(tab)[0]]:
        first = 0
        for group in groups:
            members = [item for item in items if item.group == group]
            placed.extend((item, _cell(grid, first + index), index) for index, item in enumerate(members))
            first += len(members)
    return tuple(placed)


def _cell(grid: _Grid, index: int) -> pygame.Rect:
    row, column = divmod(index, grid.columns)
    return pygame.Rect(grid.left + column * grid.step[0], grid.top + HEADING_HEIGHT + row * grid.step[1], *grid.size)


class CollectionView:
    """The screen and its input. ``close`` runs on BACK or Esc."""

    def __init__(self, close: Callable[[], None]) -> None:
        self.close = close
        self.motion = MotionClock()
        self.title_flip = TitleFlip(self.motion)
        self.buttons: list[CollectionButton] = []
        self.open()

    def open(self) -> None:
        """Start afresh: the first tab, its first item, and the keyboard on it."""
        self.hover: tuple[str, str] | None = None
        self.pressed: tuple[str, str] | None = None
        self.keyboard = True  # shows the focus ring on a tile; the mouse hides it
        self._show_tab(PLAYS)
        self.focus = (ITEM_VARIANT, self.chosen)
        self.title_flip.restart()

    # -- what is picked ------------------------------------------------------------------

    def _show_tab(self, tab: str) -> None:
        self.tab = tab
        self._show_page(tab_pages(tab)[0])

    def _show_page(self, page: str) -> None:
        self.page = page
        self._restart_grid()

    def _turn_page(self, step: int) -> None:
        """Page Down and Page Up: the tab's next or previous page, with its first tile picked."""
        pages = tab_pages(self.tab)
        index = pages.index(self.page) + step
        if 0 <= index < len(pages):
            self._show_page(pages[index])
            self.focus = (ITEM_VARIANT, self.chosen)

    def _restart_grid(self) -> None:
        """New tiles: the first one is chosen, so the panel is never empty."""
        self.tiles = tile_rects(self.tab, self.page)
        self.chosen = self.tiles[0][0].key
        self.buttons = self._build()

    def _choose(self, key: str) -> None:
        self.chosen = key

    @property
    def shown(self) -> CollectionItem:
        """What the panel describes: the tile pointed at, else the chosen one."""
        key = self.hover[1] if self.hover is not None and self.hover[0] == ITEM_VARIANT else self.chosen
        return next(item for item, _rect, _index in self.tiles if item.key == key)

    def _build(self) -> list[CollectionButton]:
        """Every control in Tab order: BACK, the tabs, the pages, the tiles."""
        def button(label, action, rect, variant, key="", role=None):
            return CollectionButton(label, action, pygame.Rect(rect), variant=variant, role=role, key=key)

        buttons = [button(BACK_LABEL, lambda: self.close(), BACK_RECT, BACK_VARIANT, role="back")]
        page = GRID.union(DETAILS)
        width = (page.width - COLLECTION_TAB_GAP * (len(TABS) - 1)) // len(TABS)
        for index, tab in enumerate(TABS):
            buttons.append(button(
                tab, lambda tab=tab: self._show_tab(tab),
                (page.left + index * (width + COLLECTION_TAB_GAP), TAB_TOP, width, TAB_HEIGHT),
                TAB_VARIANT, tab, "open" if tab == self.tab else "back"))
        pages = tab_pages(self.tab)
        if len(pages) > 1:
            width = (WIDTH - COLLECTION_TAB_GAP * (len(pages) - 1)) // len(pages)
            buttons.extend(button(
                page, lambda page=page: self._show_page(page),
                (LEFT + index * (width + COLLECTION_TAB_GAP), PAGE_TOP, width, PAGE_HEIGHT),
                PAGE_VARIANT, page, "open" if page == self.page else "back") for index, page in enumerate(pages))
        buttons.extend(button(item.name, lambda key=item.key: self._choose(key), rect, ITEM_VARIANT, item.key)
                       for item, rect, _index in self.tiles)
        return buttons

    # -- input ---------------------------------------------------------------------------

    def _at(self, pos) -> CollectionButton | None:
        return next((button for button in self.buttons if button.rect.collidepoint(pos)), None)

    def _focused(self) -> CollectionButton:
        return next((button for button in self.buttons if button.spot == self.focus), self.buttons[0])

    def _set_focus(self, button: CollectionButton) -> None:
        self.focus = button.spot
        if button.variant == ITEM_VARIANT:
            self._choose(button.key)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.WINDOWLEAVE:
            self.hover = self.pressed = None
        elif event.type == pygame.MOUSEMOTION:
            under = self._at(event.pos)
            self.hover = under.spot if under is not None else None
            self.keyboard = False
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            under = self._at(event.pos)
            self.pressed = under.spot if under is not None else None
            self.keyboard = False
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            under, pressed = self._at(event.pos), self.pressed
            self.pressed = None
            if under is not None and under.spot == pressed:
                self._set_focus(under)
                under.action()
        elif event.type == pygame.KEYDOWN:
            self._handle_key(event)

    def _handle_key(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_ESCAPE:
            self.close()
            return
        self.keyboard = True
        self.hover = self.pressed = None
        steps = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}
        if event.key in steps:
            self._move(*steps[event.key])
        elif event.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
            self._turn_page(1 if event.key == pygame.K_PAGEDOWN else -1)
        elif event.key == pygame.K_TAB:
            index = self.buttons.index(self._focused())
            back = getattr(event, "mod", 0) & pygame.KMOD_SHIFT
            self._set_focus(self.buttons[(index + (-1 if back else 1)) % len(self.buttons)])
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self._focused().action()

    def _move(self, across: int, down: int) -> None:
        """An arrow key: the next control along the row, or the nearest one in the next row."""
        here = self._focused().rect
        others = [button for button in self.buttons if button.spot != self.focus]
        if across:
            row = [button for button in others if button.rect.top <= here.centery < button.rect.bottom
                   and (button.rect.centerx - here.centerx) * across > 0]
            if row:
                self._set_focus(min(row, key=lambda button: abs(button.rect.centerx - here.centerx)))
            return
        ahead = [button for button in others
                 if (button.rect.top >= here.bottom if down > 0 else button.rect.bottom <= here.top)]
        if not ahead:
            return
        nearest = min(abs(button.rect.centery - here.centery) for button in ahead)
        row = [button for button in ahead if abs(button.rect.centery - here.centery) == nearest]
        # Going up to the tabs or pages lands on the open one.
        open_one = next((button for button in row if button.spot in (
            (TAB_VARIANT, self.tab), (PAGE_VARIANT, self.page))), None)
        self._set_focus(open_one if down < 0 and open_one is not None else min(
            row, key=lambda button: abs(button.rect.centerx - here.centerx)))

    # -- drawing -------------------------------------------------------------------------

    def draw(self, surface: pygame.Surface, theme: Theme, owned: Mapping[str, Owned]) -> None:
        surface.blit(turf_field(surface.get_size()), (0, 0))
        page = surface.get_rect()
        blit_title(surface, plain_font(TEXT_40), ((TITLE, MATCH_FOCUS),), page,
                   (COLLECTION_MARGIN, 14), self.title_flip)
        blit_text(surface, narrow_font(), tab_count(self.tab), TURF_BACK_TEXT, page,
                  midright=(BACK_RECT.left - 24, BACK_RECT.centery))
        focus = self._focused()
        for button in self.buttons:
            button.focused = button is focus
            if button.variant in (BACK_VARIANT, TAB_VARIANT):
                self._draw_button(surface, button)
        art = CollectionArt(theme)
        if pixel.touches(surface, GRID):  # the title's own frames redraw only the title
            self._draw_grid(surface, art, owned)
        if pixel.touches(surface, DETAILS):
            pixel.panel(surface, DETAILS)
            item = self.shown
            index = next(number for shown, _rect, number in self.tiles if shown is item)
            draw_details(surface, INNER, art, item, index, owned.get(item.key))

    def _draw_button(self, surface: pygame.Surface, button: CollectionButton) -> None:
        draw_kit_button(surface, button, focused=button.focused and self.keyboard,
                        hovered=self.hover == button.spot, pressed=self.pressed == button.spot)

    def _draw_grid(self, surface: pygame.Surface, art: CollectionArt, owned: Mapping[str, Owned]) -> None:
        pixel.panel(surface, GRID)
        for button in self.buttons:
            if button.variant == PAGE_VARIANT:
                self._draw_button(surface, button)
        self._draw_headings(surface)
        for item, rect, index in self.tiles:
            spot = (ITEM_VARIANT, item.key)
            if self.keyboard and self.focus == spot:
                pixel.focus_ring(surface, rect)
            art.tile(surface, rect, item, TileState(item.key == self.chosen, self.hover == spot,
                                                    owned.get(item.key)), index)
        if self.tab == PLAYERS:
            blit_text(surface, narrow_font(), PERK_NOTE, MATCH_MUTED, _PLAYER_NOTE, center=_PLAYER_NOTE.center)

    def _draw_headings(self, surface: pygame.Surface) -> None:
        for grid, groups in _PAGES[self.tab][self.page]:
            starts = [next(rect.left for item, rect, _index in self.tiles if item.group == group)
                      for group in groups]
            for left, right, group in zip(starts, (*(start - 11 for start in starts[1:]), LEFT + WIDTH), groups):
                box = pygame.Rect(left, grid.top, right - left, HEADING_HEIGHT)
                text = blit_text(surface, plain_font(TEXT_16), group, MATCH_GOLD, box, topleft=box.topleft)
                pixel.rect(surface, PANEL_EDGE, (text.right + 10, grid.top + 9, right - text.right - 10, pixel.DOT))


# -- the details panel ---------------------------------------------------------------------


def _lines(surface: pygame.Surface, font, lines, color, box: pygame.Rect, top: int,
           step: int = COLLECTION_LINE) -> int:
    for line in lines:
        blit_text(surface, font, line, color, box, topleft=(box.left, top))
        top += step
    return top


def _terms(surface: pygame.Surface, box: pygame.Rect, top: int, *, label: str | None, color,
           cost: int | None, week: int | None) -> None:
    """One line: the rarity (or a Transfer's tier), the price, and the first week."""
    font = narrow_font()
    x, middle = box.left, top + font.get_height() // 2
    parts = [part for part in (label, cost, f"FROM WEEK {week}" if week is not None else None) if part is not None]
    for index, part in enumerate(parts):
        if index:
            x = blit_text(surface, font, " · ", MATCH_MUTED, box, midleft=(x, middle)).right
        if isinstance(part, int):  # the price
            x = draw_ap_amount(surface, font, f"{cost} AP", MATCH_GOLD, box, midleft=(x, middle), scale=1).right
        else:
            x = blit_text(surface, font, part, color, box, midleft=(x, middle)).right


def draw_details(surface: pygame.Surface, box: pygame.Rect, art: CollectionArt, item: CollectionItem,
                 index: int, owned: Owned | None) -> None:
    """The panel for one item: a large picture, name, rarity, price, and first week, then
    the plain sentence and the exact rules, with what you own in gold at the bottom."""
    narrow, step = narrow_font(), COLLECTION_LINE
    big = plain_font(TEXT_16)
    sentence = balanced_lines(item.sentence, big, box.width)
    rules = wrap_without_orphan(item.shown_rules, narrow, box.width) if item.shown_rules else ()
    facts = tuple(line for fact in item.facts for line in wrap_without_orphan(fact, narrow, box.width))
    gold = balanced_lines(owned.line, narrow, box.width) if owned is not None else ()
    has_terms = item.rarity_rows == () and item.stats == () and item.rarity is not None
    height = (
        26 + step * (bool(item.kind) + has_terms) + 6
        + sum(2 * step + 4 for _line in item.stats) + (step + 4 if item.stats else 0)
        + (step * (len(item.rarity_rows) + 1) + 6 if item.rarity_rows else 0)
        + len(sentence) * COLLECTION_SENTENCE_LINE + 6
        + (len(facts) * step + 6 if facts else 0)
        + len(rules) * step
        + (len(gold) * step + 6 if gold else 0)
    )
    picture = pygame.Rect(box.left, box.top, box.width, min(PLAYER_PICTURE if item.stats else PICTURE_HEIGHT, box.height - height - 10))
    art.large(surface, picture, item, index)
    y = picture.bottom + 10
    name = item.name.upper()
    blit_text(surface, fitting_font(name, box.width, TEXT_16), name, MATCH_TEXT, box, topleft=(box.left, y))
    y += 26
    if item.kind:
        kind = blit_text(surface, narrow, item.kind, MATCH_MUTED, box, topleft=(box.left, y))
        if item.duration is not None:
            draw_duration(surface, item.duration, narrow, box, side=20, midleft=(kind.right + 12, kind.centery - 1))
        y += step
    if has_terms:
        _terms(surface, box, y, label=rarity_label(item.rarity), color=rarity_color(item.rarity),
               cost=item.cost, week=item.week)
        y += step
    y += 6
    for line in item.stats:
        color = MATCH_TEXT if line.rarity is None else rarity_color(line.rarity)
        _terms(surface, box, y, label=line.label, color=color, cost=line.cost, week=line.week)
        stats = f"POWER {line.power}   BIG PLAY {line.big_play_pct}%   STAMINA {line.stamina_pct}%"
        blit_text(surface, narrow, stats, MATCH_TEXT, box, topleft=(box.left, y + step))
        y += 2 * step + 4
    if item.stats:
        y = _lines(surface, narrow, (STATS_NOTE,), MATCH_MUTED, box, y) + 4
    if item.rarity_rows:
        _terms(surface, box, y, label="PRICE", color=MATCH_MUTED, cost=item.cost, week=None)
        y += step
        for row in item.rarity_rows:
            color = rarity_color(row.rarity)
            blit_text(surface, narrow, rarity_label(row.rarity), color, box, topleft=(box.left, y))
            amount = row.amount if row.defense is None else f"OFF {row.amount} DEF {row.defense}"
            shown = blit_text(surface, narrow, amount, MATCH_GOOD, box, topleft=(box.left + 120, y))
            blit_text(surface, narrow, f"FROM WEEK {row.week}", color, box,
                      topleft=(max(box.left + 200, shown.right + 10), y))
            y += step
        y += 6
    y = _lines(surface, big, sentence, MATCH_TEXT, box, y, COLLECTION_SENTENCE_LINE) + 6
    if facts:
        y = _lines(surface, narrow, facts, MATCH_TEXT, box, y) + 6
    _lines(surface, narrow, rules, MATCH_MUTED, box, y)
    _lines(surface, narrow, gold, MATCH_GOLD, box, box.bottom - len(gold) * step)


class CollectionScreen(Screen):
    """The Collection from the main menu: no run, so nothing is marked as owned."""

    def __init__(self, theme: Theme, navigate: Navigate, quit_application: Quit) -> None:
        super().__init__(theme, navigate, quit_application)
        self.view = CollectionView(lambda: self.navigate("main_menu"))

    def on_enter(self) -> None:
        self.view.open()
        self.buttons = self.view.buttons

    def wait_for_curtain(self, ms: int) -> None:
        self.view.motion.wait(ms)

    def on_exit(self) -> None:
        self.buttons = []

    def handle_event(self, event: pygame.event.Event) -> None:
        self.view.handle_event(event)

    def draw(self, surface: pygame.Surface) -> None:
        self.view.draw(surface, self.theme, {})
        self.buttons = self.view.buttons
