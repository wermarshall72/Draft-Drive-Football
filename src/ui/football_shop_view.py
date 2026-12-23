"""Pre-match shop: player, coach, and play/scheme offers in the navy-stadium style.

Every offer is one focusable card. Hover or focus lifts it; only its price button
buys it. Full rules live in the inspect panel (``football_inspect``).
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from src.ui import pixel
from src.ui.style import (
    RED_DK,
    SHOP_COLUMN_GAP,
    SHOP_SECTION_GAP,
    ROSTER_STRIP_GAP_BELOW,
    MATCH_DIM,
    MATCH_FOCUS,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_INK,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    MATCH_MUTED,
    RADIUS_6,
    SELECTED_FILL,
    TEXT_16,
    TEXT_27,
    YELLOW,
)
from src.ui import frame_clock
from src.engine.football_enums import FootballPosition
from src.engine.football_run_state import FootballGameControllerState
from src.engine.football_decks import FootballPlayDefinition, FootballSchemeDefinition
from src.engine.football_shop_models import (
    FootballShopRarity,
    FootballShopSection,
    FootballShopSlotState,
    FootballShopState,
    rarity_unlocking_at,
)
from src.engine.football_playoffs import game_label
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui.football_ai_team_colors import opponent_colors
from src.ui.football_match_scoreboard import _helmet_sprite
from src.ui.football_card_faces import definition_identity, draw_identity_tile
from src.ui.football_display import _POSITION_LABELS
from src.ui.football_inspect import (
    InspectContent,
    InspectState,
    bonus_inspect,
    coach_upgrade_inspect,
    play_inspect,
    player_upgrade_inspect,
    removal_inspect,
    scheme_inspect,
    transfer_inspect,
)
from src.ui.football_player_popup import PlayerPopup, draw_player_popup
from src.ui.football_shop_roster import (
    STRIP_HEIGHT,
    STRIP_TOP,
    PositionTileButton,
    PowerFlashTracker,
    PriceFlashTracker,
    draw_depth_chart_button,
    draw_position_tile,
    strip_rects,
    tile_powers,
)
from src.ui.football_shop_unlock import draw_unlock_popup
from src.ui.football_transfer_view import (
    draw_transfer_confirm,
    transfer_signed,
)
from src.ui.run_tracker import TRACKER_BIG_SIZE, draw_run_tracker
from src.ui.football_ui_kit import (
    ap_amount_width,
    blit_text,
    draw_ap_amount,
    draw_card_button_label,
    record_ap,
    draw_screen_header,
    draw_title_panel,
    fitting_font,
    draw_message_banner,
    kit_button,
    mix,
    narrow_font,
    PaintedButton,
    plain_font,
    night_field,
)
from src.ui.theme import Theme
from src.ui.widgets import Button
from src.ui.football_shop_card_paint import (
    ShopCardButton,
    ShopCardPaintMixin,
    card_price_label,
    hit_rect,
    price_rect,
)

# Geometry on the 1280x720 canvas (the shop mockup, doubled).
BODY_TOP = STRIP_TOP + STRIP_HEIGHT + ROSTER_STRIP_GAP_BELOW
BODY_BOTTOM = 640
FOOTER_TOP = 652
FOOTER_HEIGHT = 44
LEFT_WIDTH = 596
PLAYER_PANEL_HEIGHT = 232
CARD_TOP = 58  # cards start this far below their panel's top: room for the raised card's arrow
CARD_GAP = 8
PLAY_ROW_GAP = 22  # a second-row card's arrow sits in the gap above it

# The header: title and subline on the left, the tracker centered, then the rival box,
# the AP wallet, and PAUSE (drawn by the run screen) top right.
TITLE_TOP = 14
RIVAL_RECT = pygame.Rect(692, 12, 300, 60)
WALLET_RECT = pygame.Rect(1004, 12, 124, 60)
SUBLINE_MAX_NAME = 460  # with its tail, the subline stays left of the rival box
TRACKER_CENTER_X = 412
SHOP_TRACKER_POS = (TRACKER_CENTER_X - TRACKER_BIG_SIZE[0] // 2, 8)

# The bottom bar: NEXT DAY, PLAYBOOK, the note spot, and FINISH SHOP.
NEXT_DAY_RECT = pygame.Rect(20, FOOTER_TOP, 200, FOOTER_HEIGHT)
PLAYBOOK_RECT = pygame.Rect(228, FOOTER_TOP, 150, FOOTER_HEIGHT)
# Wide enough for "FINISH SHOP / SKIP TO PLAYOFFS" whole in the pixel font.
FINISH_RECT = pygame.Rect(836, FOOTER_TOP, 424, FOOTER_HEIGHT)
# The expiry hint, a transition or error message, or the first-visit tip (which the
# run screen draws here while it shows).
NOTE_RECT = pygame.Rect(390, FOOTER_TOP - 4, 434, FOOTER_HEIGHT + 8)

SECTION_TITLES = {
    FootballShopSection.PLAYER_UPGRADES: "PLAYER UPGRADES",
    FootballShopSection.COACH_UPGRADES: "COACH UPGRADES",
    FootballShopSection.PLAYS_SCHEMES: "PLAYS & SCHEMES",
}
LAST_SHOP_HINT = "LAST SHOP: AP CAN'T BE SAVED"
SAVED_NOTE_MS = 5000  # how long an opening shop says where its AP came from


def saving_hint(shop: FootballShopState) -> str | None:
    """What happens to the AP on hand when the shop is finished; None at 0 AP."""
    if shop.remaining_ap <= 0:
        return None
    if shop.is_last_shop:
        return LAST_SHOP_HINT
    return f"{shop.remaining_ap} AP SAVED FOR NEXT SHOP"


def next_day_label(price: int) -> str:
    """The NEXT DAY button's label (keyboard focus, tests)."""
    return f"NEXT DAY · {price} AP"


FINISH_LABEL = "FINISH SHOP / START MATCH"


def bye_finish_label(game_number: int) -> str:
    """The main button while a Bye Week is pending: the week it skips to."""
    if game_number >= 10:
        return "FINISH SHOP / SKIP TO PLAYOFFS"
    return f"FINISH SHOP / SKIP TO WEEK {game_number + 1}"


def bye_rival_lines(game_number: int) -> tuple[str, str]:
    """The rival box while a Bye Week is pending: "WEEK 07 · BYE WEEK" over the next stop."""
    next_stop = "NEXT: PLAYOFFS" if game_number >= 10 else f"NEXT SHOP: {game_label(game_number + 1)}"
    return f"{game_label(game_number)} · BYE WEEK", next_stop


def section_card_rects(content: pygame.Rect) -> dict[FootballShopSection, list[pygame.Rect]]:
    """Every slot's card where it sits unraised, by section."""
    left = pygame.Rect(content.left, BODY_TOP, LEFT_WIDTH, BODY_BOTTOM - BODY_TOP)
    right = pygame.Rect(left.right + SHOP_COLUMN_GAP, BODY_TOP, content.right - left.right - SHOP_COLUMN_GAP,
                        left.height)
    player = pygame.Rect(left.left, left.top, left.width, PLAYER_PANEL_HEIGHT)
    coach = pygame.Rect(left.left, player.bottom + SHOP_SECTION_GAP, left.width,
                        left.bottom - player.bottom - SHOP_SECTION_GAP)
    rects: dict[FootballShopSection, list[pygame.Rect]] = {}
    for panel, section, columns, rows, row_gap in (
        (player, FootballShopSection.PLAYER_UPGRADES, 4, 1, 0),
        (coach, FootballShopSection.COACH_UPGRADES, 2, 1, 0),
        (right, FootballShopSection.PLAYS_SCHEMES, 3, 2, PLAY_ROW_GAP),
    ):
        grid = pygame.Rect(panel.left + 14, panel.top + CARD_TOP, panel.width - 28,
                           panel.height - CARD_TOP - 12)
        gap = CARD_GAP if columns > 2 else 12
        width = (grid.width - gap * (columns - 1)) // columns
        height = (grid.height - row_gap * (rows - 1)) // rows
        rects[section] = [pygame.Rect(grid.left + (index % columns) * (width + gap),
                                      grid.top + (index // columns) * (height + row_gap), width, height)
                          for index in range(columns * rows)]
    return rects


def section_panels(content: pygame.Rect) -> dict[FootballShopSection, pygame.Rect]:
    left = pygame.Rect(content.left, BODY_TOP, LEFT_WIDTH, BODY_BOTTOM - BODY_TOP)
    player = pygame.Rect(left.left, left.top, left.width, PLAYER_PANEL_HEIGHT)
    return {
        FootballShopSection.PLAYER_UPGRADES: player,
        FootballShopSection.COACH_UPGRADES: pygame.Rect(left.left, player.bottom + SHOP_SECTION_GAP, left.width,
                                                        left.bottom - player.bottom - SHOP_SECTION_GAP),
        FootballShopSection.PLAYS_SCHEMES: pygame.Rect(left.right + SHOP_COLUMN_GAP, BODY_TOP,
                                                       content.right - left.right - SHOP_COLUMN_GAP, left.height),
    }


def _paint_finish(surface: pygame.Surface, button: PaintedButton, hovered: bool, pressed: bool) -> None:
    """The yellow main button with the play arrow."""
    if button.focused:
        pixel.focus_ring(surface, button.rect)
    face = pixel.button_face(surface, button.rect, main=True, pressed=pressed)
    draw_card_button_label(surface, face, button.label, True)


class FootballShopView(ShopCardPaintMixin):
    def __init__(
        self, theme: Theme, small_font: pygame.font.Font, label_font: pygame.font.Font,
        move_next_day: Callable[[], None], open_depth_chart: Callable[[], None],
        open_playbook: Callable[[], None], finish: Callable[[], None],
        unlock: Callable[[FootballShopSection, int], None],
        purchase: Callable[[FootballShopSection, str | int, bool], None],
        clock: Callable[[], int] = frame_clock.now,
    ) -> None:
        self.theme = theme
        self._small_font = small_font
        self._label_font = label_font
        self.move_next_day = move_next_day
        self.open_depth_chart = open_depth_chart
        self.open_playbook = open_playbook
        self.finish = finish
        self.unlock = unlock
        self.purchase = purchase
        self.clock = clock
        self.inspect = InspectState(lambda: self.clock())
        self._inspect_contents: dict[tuple, tuple[InspectContent, pygame.Rect]] = {}
        self._added: tuple[int, str, int] | None = None
        self._run_state: FootballGameControllerState | None = None
        self._shop: FootballShopState | None = None
        self._team_name = "Team"
        # The Transfer awaiting YES/NO (its card id), the popup's panel, and a
        # pending keyboard-focus reset for the run screen.
        self.confirm_card_id: str | None = None
        self._confirm_rect: pygame.Rect | None = None
        self._focus_request: int | None = None
        # The rarity-unlock popup (shop before week 3, 5, or 7): the rarity it
        # shows, its panel, and the week whose popup was closed. Kept here, not
        # in the save, so the Depth Chart / Playbook round trip does not show it
        # again, while a resumed run (a new view) does.
        self._unlock_rarity: FootballShopRarity | None = None
        self._unlock_rect: pygame.Rect | None = None
        self._unlock_closed_week: int | None = None
        self._popup_arrow_rects: list[pygame.Rect] = []
        # The roster strip: power flashes after a purchase and the player popup.
        self.power_flash = PowerFlashTracker(lambda: self.clock())
        self.player_popup = PlayerPopup()
        # The NEXT DAY price flash, and the note of an opening shop's AP: (week, new AP,
        # saved AP), with the time it first showed.
        self.price_flash = PriceFlashTracker(lambda: self.clock())
        self._saved_note: tuple[int, int, int] | None = None
        self._saved_note_started: int | None = None

    # -- input ---------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Esc or a click outside closes the Transfer popup; otherwise Esc hides a
        visible inspect panel. True when the event was used."""
        if self.player_popup.is_open:
            return self._handle_player_popup(event)
        if self._unlock_rarity is not None:
            # Enter, Esc, or a click outside closes the unlock popup; OK is the
            # only button while it is open.
            key = event.type == pygame.KEYDOWN and event.key in (
                pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER,
            )
            outside = (
                event.type == pygame.MOUSEBUTTONDOWN and getattr(event, "button", 1) == 1
                and self._unlock_rect is not None
                and not self._unlock_rect.collidepoint(event.pos)
            )
            if key or outside:
                self.close_unlock()
                return True
            return False
        if self.confirm_card_id is not None:
            escape = event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
            outside = (
                event.type == pygame.MOUSEBUTTONDOWN and getattr(event, "button", 1) == 1
                and self._confirm_rect is not None
                and not self._confirm_rect.collidepoint(event.pos)
            )
            if escape or outside:
                self.close_confirm()
                return True
            return False
        return self.inspect.handle_event(event)

    def _handle_player_popup(self, event: pygame.event.Event) -> bool:
        """Esc or a click outside closes the popup; Left/Right step; the wheel and
        Page Up/Down scroll its right column. Tab/Enter/clicks on its buttons pass on."""
        popup = self.player_popup
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.close_player_popup()
            return True
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
            popup.step(-1 if event.key == pygame.K_LEFT else 1)
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and getattr(event, "button", 1) == 1:
            inside = popup.rect is not None and popup.rect.collidepoint(event.pos)
            on_arrow = any(rect.collidepoint(event.pos) for rect in self._popup_arrow_rects)
            if not inside and not on_arrow:
                self.close_player_popup()
                return True
            return False
        return popup.handle_scroll(event)

    def open_player_popup(self, position: FootballPosition) -> None:
        self.player_popup.open(position)
        self.inspect.reset()
        self._focus_request = 1  # NEXT PLAYER

    def close_player_popup(self) -> None:
        position = self.player_popup.position
        self.player_popup.close()
        self._popup_arrow_rects = []
        # Focus returns to the tile of the player shown last (after DEPTH CHART).
        self._focus_request = 1 + list(PLAYER_DRAFT_ORDER).index(position) if position is not None else 0

    def _step_player_popup(self, direction: int) -> None:
        self.player_popup.step(direction)

    @property
    def inspect_open(self) -> bool:
        return self.inspect.overlay is not None

    @property
    def confirm_open(self) -> bool:
        return self.confirm_card_id is not None

    @property
    def unlock_open(self) -> bool:
        return self._unlock_rarity is not None

    @property
    def popup_open(self) -> bool:
        """A popup (unlock, Transfer confirm, or player) covers the shop and takes all input."""
        return self.unlock_open or self.confirm_open or self.player_popup.is_open

    def _sync_unlock(self, shop: FootballShopState) -> None:
        """Open the unlock popup on the first draw of an unlock week's visit."""
        if self._unlock_rarity is not None or self._unlock_closed_week == shop.game_number:
            return
        rarity = rarity_unlocking_at(shop.game_number)
        if rarity is None:
            return
        self._unlock_rarity = rarity
        self.inspect.reset()
        self._focus_request = 0  # OK

    def close_unlock(self) -> None:
        if self._shop is not None:
            self._unlock_closed_week = self._shop.game_number
        self._unlock_rarity = None
        self._unlock_rect = None
        self._focus_request = 0

    def open_confirm(self, card_id: str) -> None:
        self.confirm_card_id = card_id
        self.inspect.reset()
        self._focus_request = 0  # YES

    def close_confirm(self) -> None:
        self.confirm_card_id = None
        self._confirm_rect = None
        self._focus_request = 0

    def take_focus_request(self) -> int | None:
        request, self._focus_request = self._focus_request, None
        return request

    def _confirm_yes(self) -> None:
        card_id = self.confirm_card_id
        self.close_confirm()
        if card_id is not None:
            self.purchase(FootballShopSection.PLAYER_UPGRADES, card_id, False)

    def _buy(self, slot: FootballShopSlotState) -> None:
        card = slot.card
        assert card is not None
        if card.transfer is not None:
            # Permanent and it removes a player: confirm with YES/NO first.
            self.open_confirm(card.card_id)
            return
        if slot.section is FootballShopSection.PLAYS_SCHEMES:
            if not card.is_card_pick:
                self._added = (slot.slot_number, card.card_id, self.clock())
            # Buy the clicked slot: another slot may show the same card.
            self.purchase(slot.section, slot.slot_number - 1, card.is_card_pick)
            return
        self.purchase(slot.section, card.card_id, card.is_card_pick)

    def opened_with_saved_ap(self, shop: FootballShopState, saved: int) -> None:
        """A new shop opened with ``saved`` AP left from the last one: say so for a moment."""
        self._saved_note = (shop.game_number, shop.remaining_ap - saved, saved) if saved > 0 else None
        self._saved_note_started = None

    def _saved_ap_note(self, shop: FootballShopState) -> str | None:
        """"12 NEW + 5 SAVED" for ``SAVED_NOTE_MS`` from its first uncovered frame, or until
        the player's AP or the shop changes."""
        if self._saved_note is None:
            return None
        week, new, saved = self._saved_note
        now = self.clock()
        if self._saved_note_started is None and not self.unlock_open:
            self._saved_note_started = now
        started = self._saved_note_started if self._saved_note_started is not None else now
        if (shop.game_number, shop.remaining_ap) != (week, new + saved) or now - started >= SAVED_NOTE_MS:
            self._saved_note = None
            return None
        if not self.unlock_open:
            frame_clock.wake_at(started + SAVED_NOTE_MS)
        return f"{new} NEW + {saved} SAVED"

    # -- drawing -------------------------------------------------------------------

    def draw(
        self,
        surface: pygame.Surface,
        content: pygame.Rect,
        shop: FootballShopState | None,
        transition_message: str | None = None,
        run_state: FootballGameControllerState | None = None,
        team_name: str = "Team",
        *,
        hover_key: tuple | None = None,
        focus_key: tuple | None = None,
        error: bool = False,
        tip_showing: bool = False,
    ) -> list[Button]:
        if shop is None:
            raise RuntimeError("The controller did not provide the active shop state.")
        self._run_state, self._shop, self._team_name = run_state, shop, team_name
        self._tip_showing = tip_showing
        self.price_flash.update(shop)
        self._sync_unlock(shop)
        surface.blit(night_field(surface.get_size()), (0, 0))
        self._draw_header(surface, content, shop, team_name)
        if run_state is not None:
            draw_run_tracker(surface, run_state, SHOP_TRACKER_POS, big=True)

        self._inspect_contents = {}
        buttons: list[Button] = self._roster_strip(content, shop, run_state)
        cards = section_card_rects(content)
        for section, panel in section_panels(content).items():
            self._draw_panel(surface, panel, SECTION_TITLES[section])
            for slot, rect in zip(shop.section(section).slots, cards[section]):
                buttons.append(self._slot_button(rect, slot, shop))

        buttons.extend(self._footer(surface, content, shop, transition_message, error))

        if self.player_popup.is_open and run_state is not None:
            # The shop stays visible under the popup but takes no input.
            for button in buttons:
                button.focused = False
                button.draw(surface, self._small_font, self.theme)
            self.inspect.reset()
            popup = draw_player_popup(surface, run_state, self.player_popup, self.theme.primary,
                                      self._step_player_popup, self.close_player_popup)
            self._popup_arrow_rects = [button.rect for button in popup[:2]]
            return list(popup)
        if self._unlock_rarity is not None:
            # The cards stay visible under the popup but take no input.
            for button in buttons:
                button.focused = False
                button.draw(surface, self._small_font, self.theme)
            self.inspect.reset()
            popup, self._unlock_rect = draw_unlock_popup(
                surface, self._unlock_rarity, self.close_unlock,
            )
            return list(popup)
        confirm = self._confirm_slot(shop)
        if confirm is not None:
            # The cards stay visible under the popup but take no input.
            for button in buttons:
                button.focused = False
                button.draw(surface, self._small_font, self.theme)
            self.inspect.reset()
            popup, self._confirm_rect = draw_transfer_confirm(
                surface, shop, confirm.card, self._confirm_yes, self.close_confirm,
            )
            return list(popup)
        self.inspect.prepare(self._inspect_contents, hover_key, focus_key)
        return buttons

    def _roster_strip(self, content: pygame.Rect, shop: FootballShopState,
                      run_state: FootballGameControllerState | None) -> list[Button]:
        """The tall DEPTH CHART button and the eight position tiles, in focus order."""
        self.power_flash.update(shop)
        depth_rect, tile_rects = strip_rects(content)
        buttons: list[Button] = [PaintedButton(
            "DEPTH CHART", self.open_depth_chart, depth_rect, variant="kit",
            painter=lambda surface, button, hovered, pressed: draw_depth_chart_button(
                surface, button.rect, highlighted=hovered or button.focused,
                focused=button.focused and self.inspect.keyboard, pressed=pressed),
        )]
        appearances = run_state.player_appearances if run_state is not None else {}
        powers = tile_powers(shop)
        pending = {upgrade.position for upgrade in shop.pending_player_upgrades}
        for position, rect in zip(PLAYER_DRAFT_ORDER, tile_rects):
            appearance = appearances.get(position)
            if appearance is None:
                continue

            def paint(surface, button, hovered, pressed, position=position, appearance=appearance):
                draw_position_tile(
                    surface, button.rect, position, powers[position][0], appearance,
                    transfer=shop.roster.players[position].transfer is not None,
                    pending=position in pending, flash=self.power_flash.flash(position),
                    highlighted=hovered or button.focused,
                    focused=button.focused and self.inspect.keyboard,
                )

            buttons.append(PositionTileButton(
                _POSITION_LABELS[position], lambda position=position: self.open_player_popup(position),
                rect, variant="shop-tile", painter=paint, position=position,
            ))
        return buttons

    def _confirm_slot(self, shop: FootballShopState) -> FootballShopSlotState | None:
        """The slot whose Transfer awaits YES/NO, if it can still be bought."""
        if self.confirm_card_id is None:
            return None
        slot = next((
            slot for slot in shop.section(FootballShopSection.PLAYER_UPGRADES).slots
            if slot.card is not None and slot.card.card_id == self.confirm_card_id
        ), None)
        if (
            slot is None or slot.purchased or slot.card.cost > shop.remaining_ap
            or shop.pending_removal is not None or shop.transfer_stats(slot.card) is None
        ):
            self.close_confirm()
            return None
        return slot

    def draw_overlay(self, surface: pygame.Surface) -> None:
        """Paint the inspect panel above the cards (after buttons are drawn)."""
        self.inspect.paint(surface)

    def _draw_header(self, surface: pygame.Surface, content: pygame.Rect, shop: FootballShopState,
                     team_name: str) -> None:
        tail = f"{game_label(shop.game_number, padded=False)} · DAY {shop.day}"
        draw_screen_header(surface, "SHOP", team_name, tail, self.theme.primary,
                           left=content.left, top=TITLE_TOP, max_name=SUBLINE_MAX_NAME)
        self._draw_next_game(surface, shop)
        self._draw_wallet(surface, shop)

    def _draw_wallet(self, surface: pygame.Surface, shop: FootballShopState) -> None:
        """The AP wallet: a yellow frame, the whistle, the amount, and AP; a future-shop
        AP bonus adds its line under them."""
        box = WALLET_RECT
        pixel.shadow(surface, box)
        inside = pixel.bevel(surface, box, SELECTED_FILL, YELLOW)
        number_font, unit_font = plain_font(TEXT_27), plain_font(TEXT_16)
        number = str(shop.remaining_ap)
        whistle = pixel.icon("whistle")
        # Three digits close the gaps up, so the amount stays clear of the frame.
        icon_gap, unit_gap = (8, 6) if len(number) < 3 else (4, 2)
        width = (whistle.get_width() + icon_gap + number_font.size(number)[0] + unit_gap
                 + unit_font.size("AP")[0])
        bonus = f"+{shop.future_shop_ap_bonus} AP NEXT SHOP" if shop.future_shop_ap_bonus else None
        middle = inside.centery - (8 if bonus else 0)
        left = inside.centerx - width // 2
        mark = whistle.get_rect(midleft=(left, middle))
        surface.blit(whistle, mark)
        amount = blit_text(surface, number_font, number, YELLOW, box,
                           midleft=(left + whistle.get_width() + icon_gap, middle + 1))
        unit = blit_text(surface, unit_font, "AP", MATCH_TEXT, box, bottomleft=(amount.right + unit_gap, amount.bottom - 2))
        record_ap(f"{number} AP", mark, amount.union(unit))
        if bonus:
            small = narrow_font()
            draw_ap_amount(surface, small, bonus, MATCH_GOOD, box, scale=1,
                           center=(inside.centerx, inside.bottom - 10))

    def _bye_pending(self) -> bool:
        return self._run_state is not None and self._run_state.bye_week_pending

    def _draw_bye_box(self, surface: pygame.Surface, shop: FootballShopState) -> pygame.Rect:
        """The rival box with a Bye Week pending: gray, no helmet, the skipped week over
        the next stop."""
        card = RIVAL_RECT
        pixel.shadow(surface, card)
        inside = pixel.bevel(surface, card, MATCH_PANEL_DEEP, MATCH_PANEL_EDGE)
        text_box = inside.inflate(-20, 0)
        for line, color, y in zip(bye_rival_lines(shop.game_number), (MATCH_TEXT, MATCH_MUTED),
                                  (inside.top + 13, inside.bottom - 13)):
            blit_text(surface, fitting_font(line, text_box.width, TEXT_16), line, color, text_box,
                      center=(text_box.centerx, y))
        return card

    def _draw_next_game(self, surface: pygame.Surface, shop: FootballShopState) -> pygame.Rect | None:
        """The rival box: the rival's helmet in a red frame, "NEXT UP · WEEK 01" over
        "VS <RIVAL>" (or the Bye Week box)."""
        if self._bye_pending():
            return self._draw_bye_box(surface, shop)
        rival = self._run_state.opponent_team if self._run_state is not None else None
        if rival is None:
            return None
        colors = opponent_colors(rival)
        card = RIVAL_RECT
        pixel.shadow(surface, card)
        inside = pixel.bevel(surface, card, MATCH_PANEL, RED_DK)
        helmet = pygame.Rect(inside.left + 4, inside.top + 4, 60, inside.height - 8)
        pygame.draw.rect(surface, MATCH_INK, helmet)
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, helmet.inflate(-2 * pixel.DOT, -2 * pixel.DOT))
        sprite = _helmet_sprite(tuple(colors.primary[:3]), 34)
        if sprite is not None:
            surface.blit(sprite, sprite.get_rect(center=helmet.center))
        else:
            pygame.draw.ellipse(surface, colors.primary, helmet.inflate(-14, -10))
        text_left = helmet.right + 10
        text_box = pygame.Rect(text_left, inside.top, inside.right - 6 - text_left, inside.height)
        label = f"NEXT UP · {game_label(shop.game_number)}"
        blit_text(surface, fitting_font(label, text_box.width, TEXT_16), label, MATCH_MUTED, text_box,
                  midleft=(text_left, inside.top + 13))
        name = f"VS {rival.name.upper()}"
        blit_text(surface, fitting_font(name, text_box.width, TEXT_16), name, MATCH_TEXT, text_box,
                  midleft=(text_left, inside.bottom - 13))
        return card

    def _draw_panel(self, surface: pygame.Surface, rect: pygame.Rect, title: str) -> None:
        draw_title_panel(surface, rect, title)

    def _footer(self, surface: pygame.Surface, content: pygame.Rect, shop: FootballShopState,
                message: str | None = None, error: bool = False) -> list[Button]:
        """NEXT DAY with its price, PLAYBOOK, the note spot, and the main FINISH SHOP button."""
        next_day_enabled = shop.remaining_ap >= shop.next_day_price and shop.pending_removal is None
        bye = self._bye_pending()
        finish = bye_finish_label(shop.game_number) if bye else FINISH_LABEL
        buttons = [
            PaintedButton(
                next_day_label(shop.next_day_price), self.move_next_day, pygame.Rect(NEXT_DAY_RECT),
                enabled=next_day_enabled, variant="kit",
                painter=lambda surface, button, hovered, pressed: self._paint_next_day(
                    surface, button, shop.next_day_price, hovered, pressed),
            ),
            kit_button("PLAYBOOK", self.open_playbook, pygame.Rect(PLAYBOOK_RECT)),
            PaintedButton(finish, self.finish, pygame.Rect(FINISH_RECT),
                          variant="kit-primary", painter=_paint_finish),
        ]
        if message:
            draw_message_banner(surface, NOTE_RECT, message, danger=error)
        elif not self._tip_showing:
            hint = self._saved_ap_note(shop) or saving_hint(shop)
            if hint:
                font = fitting_font(hint, NOTE_RECT.width, TEXT_16)
                blit_text(surface, font, hint, MATCH_TEXT, NOTE_RECT, center=NOTE_RECT.center)
        return buttons

    def _paint_next_day(self, surface: pygame.Surface, button: PaintedButton, amount: int,
                        hovered: bool, pressed: bool) -> None:
        """NEXT DAY, then its price after the whistle; a price that just rose flashes."""
        enabled = button.enabled
        lit = enabled and (hovered or button.focused)
        if button.focused and enabled:
            pixel.focus_ring(surface, button.rect)
        if enabled:
            face = pixel.button_face(surface, button.rect, pressed=pressed,
                                     fill=MATCH_PANEL_EDGE if lit else MATCH_PANEL_HIGH,
                                     top=MATCH_FOCUS if lit else None)
        else:
            face = pixel.button_face(surface, button.rect, fill=MATCH_PANEL_DEEP, top=MATCH_PANEL)
        label, price = "NEXT DAY", f"{amount} AP"
        font = plain_font(TEXT_16)
        width = font.size(label)[0] + 14 + ap_amount_width(font, price)
        if width > face.width - 12:  # a two-digit price
            font = narrow_font()
            width = font.size(label)[0] + 14 + ap_amount_width(font, price)
        left = face.centerx - width // 2
        blit_text(surface, font, label, MATCH_TEXT if enabled else MATCH_DIM, button.rect,
                  midleft=(left, face.centery + 1))
        price_left = left + font.size(label)[0] + 14
        color = YELLOW if enabled else MATCH_DIM
        strength = self.price_flash.strength()
        if strength:
            # Like a roster tile's power flash: a gold box and dark text, fading back.
            chip = pygame.Rect(0, 0, ap_amount_width(font, price) + 8, face.height - 12)
            chip.midleft = (price_left - 4, face.centery)
            layer = pygame.Surface(chip.size, pygame.SRCALPHA)
            pixel.rect(layer, (*MATCH_GOLD[:3], round(255 * strength)), layer.get_rect(),
                       border_radius=RADIUS_6)
            surface.blit(layer, chip.topleft)
            color = mix(color, MATCH_INK, strength)
        draw_ap_amount(surface, font, price, color, button.rect,
                       midleft=(price_left, face.centery))

    # -- slots ---------------------------------------------------------------------

    def _slot_button(self, rect: pygame.Rect, slot: FootballShopSlotState,
                     shop: FootballShopState) -> ShopCardButton:
        key = (slot.section.value, slot.slot_number)
        card_rect, rect = rect, hit_rect(rect)
        if not slot.unlocked:
            price = hit_rect(price_rect(card_rect))
            label = f"UNLOCK {slot.unlock_cost} AP" if slot.unlock_cost is not None else "LOCKED"
            return ShopCardButton(
                label,
                lambda section=slot.section, number=slot.slot_number: self.unlock(section, number),
                rect, enabled=slot.can_unlock, variant="shop-unlock", click_rect=price,
                painter=lambda surface, button, hovered, pressed, s=slot: self._paint_locked(
                    surface, button, s, shop, hovered, pressed),
                section=slot.section, slot_number=slot.slot_number, card_rect=card_rect,
            )
        card = slot.card
        if card is None:
            return ShopCardButton(
                "EMPTY", lambda: None, rect, enabled=False, variant="shop-empty",
                painter=lambda surface, button, hovered, pressed, s=slot: self._paint_empty(surface, button, s),
                section=slot.section, slot_number=slot.slot_number, card_rect=card_rect,
            )
        purchasable = (not slot.purchased and card.cost <= shop.remaining_ap
                       and slot.disabled_reason is None and shop.pending_removal is None)
        content_value = self._inspect_content(slot, shop)
        self._inspect_contents[key] = (content_value, card_rect)

        def action(s=slot, allowed=purchasable) -> None:
            if allowed:
                self._buy(s)

        painters = {
            FootballShopSection.PLAYER_UPGRADES: self._paint_player,
            FootballShopSection.COACH_UPGRADES: self._paint_coach,
            FootballShopSection.PLAYS_SCHEMES: self._paint_play,
        }
        return ShopCardButton(
            card_price_label(slot), action, rect, enabled=True, variant="shop-card",
            click_rect=hit_rect(price_rect(card_rect)),
            painter=lambda surface, button, hovered, pressed, s=slot, paint=painters[slot.section]: paint(
                surface, button, s, hovered, pressed),
            section=slot.section, slot_number=slot.slot_number, card_id=card.card_id,
            purchasable=purchasable, inspect_key=key, card_rect=card_rect,
        )

    def _inspect_content(self, slot: FootballShopSlotState, shop: FootballShopState) -> InspectContent:
        card = slot.card
        assert card is not None
        if card.transfer is not None:
            return transfer_inspect(card, shop, self._player_art_painter(card),
                                    signed=transfer_signed(shop, card, slot.purchased))
        if card.upgrade is not None:
            return player_upgrade_inspect(card, shop, self._player_art_painter(card))
        if card.coach_upgrade_effect is not None:
            return coach_upgrade_inspect(card, lambda surface, rect, c=card: self._coach_art(surface, rect, c))
        identity = definition_identity(
            None if card.is_card_pick else (card.bonus_card or card.football_card), card.card_upgrade,
        )
        painter = lambda surface, rect, ident=identity: draw_identity_tile(surface, rect, ident)  # noqa: E731
        definition = card.football_card
        if card.is_card_pick:
            return removal_inspect(card, slot.disabled_reason, painter)
        if card.bonus_card is not None:
            return bonus_inspect(card.bonus_card, card.rarity, card.cost, painter)
        if isinstance(definition, FootballPlayDefinition):
            return play_inspect(definition, card.rarity, card.cost, painter)
        assert isinstance(definition, FootballSchemeDefinition)
        return scheme_inspect(definition, card.rarity, card.cost, painter)

    # -- painters ------------------------------------------------------------------


