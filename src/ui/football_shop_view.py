"""Pre-match shop (docs/mockups/balatro/shop-22k.png): TEAM and PLAYBOOK offers, the
player tiles, and the owned coaches.

Every offer is one focusable card. Hover or focus lifts it; only its price button
buys it. A coach is sold by its SELL button in two clicks. Full rules live in the
hover boxes (``football_inspect``, ``football_card_boxes``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pygame

from src.ui import frame_clock, pixel
from src.ui.style import (
    BUTTON_OFF_TEXT,
    BUTTON_TEXT,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_TEXT,
    RADIUS_6,
    RIPPLE_HEIGHT,
    SHOP_CARD_GAP,
    SHOP_CARD_ROW_GAP,
    TEXT_16,
    TURF_BACK_TEXT,
)
from src.engine.football_enums import FootballPosition
from src.engine.football_run_state import FootballGameControllerState
from src.engine.football_shop_models import (
    MAX_OWNED_COACHES,
    MAX_SHOP_SLOTS,
    FootballShopCard,
    FootballShopRarity,
    FootballShopSection,
    FootballShopSlotState,
    FootballShopState,
    rarity_unlocking_at,
)
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui.football_card_boxes import (
    CARD_GAP,
    CardBox,
    card_boxes,
    coach_lines,
    lead_of,
    payday_boxes,
    perk_lines,
    service_boxes,
    shop_facts,
)
from src.ui.football_card_tags import plain_tag
from src.ui.football_card_variants import card_variants
from src.ui.football_display import _POSITION_LABELS
from src.ui.football_inspect import (
    InspectContent,
    InspectState,
    bye_week_inspect,
    coach_upgrade_inspect,
    player_upgrade_inspect,
    sponsor_inspect,
    transfer_inspect,
)
from src.ui.football_player_popup import PlayerPopup, draw_player_popup
from src.ui.football_rival_coaches import staff_coaches
from src.ui.football_shop_card_paint import (
    RAISE,
    ShopCardButton,
    ShopCardPaintMixin,
    card_price_label,
    hit_rect,
    price_rect,
)
from src.ui.football_shop_header import OPENING_AREA, RIVAL_RECT, draw_shop_header
from src.ui.football_shop_opening import ShopOpening
from src.ui.football_shop_roster import (
    COACHES_TITLE_TOP,
    SELL_ASK,
    SQUAD_PANEL,
    CoachTileButton,
    PositionTileButton,
    PowerFlashTracker,
    PriceFlashTracker,
    coach_rects,
    draw_coach_tile,
    draw_open_spot,
    draw_position_tile,
    sell_rect,
    tile_powers,
    tile_rects,
)
from src.ui.football_shop_sign import BallFlight
from src.ui.football_shop_unlock import draw_unlock_popup
from src.ui.football_transfer_view import draw_transfer_confirm, transfer_signed
from src.ui.football_ui_kit import (
    PaintedButton,
    ap_amount_width,
    blit_text,
    draw_ap_amount,
    draw_message_banner,
    kit_button,
    main_button,
    mix,
    narrow_font,
    plain_font,
    turf_field,
)
from src.ui.motion import CardMotion, MotionClock
from src.ui.player_art import worn_by
from src.ui.theme import Theme
from src.ui.widgets import Button

# Geometry on the 1280x720 canvas.
PANELS = {
    FootballShopSection.TEAM: pygame.Rect(20, 98, 408, 552),
    FootballShopSection.PLAYBOOK: pygame.Rect(440, 98, 408, 552),
}
CARD_TOP = 34  # cards start this far below their panel's top
CARD_SIZE = (189, 160)
FOOTER_TOP = 662
FOOTER_HEIGHT = 48  # the button's shadow included
NEXT_DAY_RECT = pygame.Rect(20, FOOTER_TOP, 240, FOOTER_HEIGHT)
PLAYBOOK_RECT = pygame.Rect(272, FOOTER_TOP, 150, FOOTER_HEIGHT)
DEPTH_RECT = pygame.Rect(434, FOOTER_TOP, 190, FOOTER_HEIGHT)
FINISH_RECT = pygame.Rect(970, FOOTER_TOP, 290, FOOTER_HEIGHT)
# The two hint lines, a transition or error message, or the first-visit tip (which the
# run screen draws here while it shows).
NOTE_RECT = pygame.Rect(634, 656, 326, 60)

SECTION_TITLES = {
    FootballShopSection.TEAM: ("TEAM", "PLAYERS + COACHES"),
    FootballShopSection.PLAYBOOK: ("PLAYBOOK", "PLAYS + CALLS"),
}
NEXT_DAY_HINT = "Next Day costs 1 AP more each time."
LAST_SHOP_HINT = "Last shop: AP can't be saved."
SAVED_NOTE_MS = 5000  # how long an opening shop says where its AP came from


def saving_hint(shop: FootballShopState) -> str | None:
    """What happens to the AP on hand when the shop is finished; None at 0 AP."""
    if shop.remaining_ap <= 0:
        return None
    if shop.is_last_shop:
        return LAST_SHOP_HINT
    return f"{shop.remaining_ap} AP saved for the next shop."


def next_day_label(price: int) -> str:
    """The NEXT DAY button's label (keyboard focus, tests)."""
    return f"NEXT DAY · {price} AP"


FINISH_LABEL = "START MATCH"


def bye_finish_label(game_number: int) -> str:
    """The main button while a Bye Week is pending: the week it skips to."""
    return "SKIP TO PLAYOFFS" if game_number >= 10 else f"SKIP TO WEEK {game_number + 1}"


def section_card_rects() -> dict[FootballShopSection, list[pygame.Rect]]:
    """Every slot's card where it sits unraised, by section."""
    width, height = CARD_SIZE
    return {
        section: [pygame.Rect(panel.left + 10 + index % 2 * (width + SHOP_CARD_GAP),
                              panel.top + CARD_TOP + index // 2 * (height + SHOP_CARD_ROW_GAP), width, height)
                  for index in range(MAX_SHOP_SLOTS)]
        for section, panel in PANELS.items()
    }


# Focus order: the offers, the player tiles, the coaches, then the bottom bar.
FIRST_TILE = 2 * MAX_SHOP_SLOTS
RIVAL_LABEL = "NEXT OPPONENT"


def _paint_offers_panel(surface: pygame.Surface, panel: pygame.Rect, title: str, note: str) -> None:
    """TEAM or PLAYBOOK: its title stands beside its note at the right, clear of the
    ASSISTANT COACH tab at the left, also when that card is raised."""
    pixel.panel(surface, panel)
    top = panel.top + 9
    said = blit_text(surface, narrow_font(), note, MATCH_MUTED, panel, topright=(panel.right - 14, top))
    blit_text(surface, plain_font(TEXT_16), title, MATCH_TEXT, panel, topright=(said.left - 14, top))


def _paint_panel(surface: pygame.Surface, panel: pygame.Rect, title: str, note: str) -> None:
    pixel.panel(surface, panel)
    blit_text(surface, plain_font(TEXT_16), title, MATCH_TEXT, panel, topleft=(panel.left + 14, panel.top + 9))
    blit_text(surface, narrow_font(), note, MATCH_MUTED, panel, topright=(panel.right - 14, panel.top + 9))


@dataclass
class RivalBoxButton(PaintedButton):
    """The header's rival box: it does nothing, but Tab reaches it to open its hover boxes."""

    inspect_key: str | None = None


class FootballShopView(ShopCardPaintMixin):
    def __init__(
        self, theme: Theme, small_font: pygame.font.Font, label_font: pygame.font.Font,
        move_next_day: Callable[[], None], open_depth_chart: Callable[[], None],
        open_playbook: Callable[[], None], finish: Callable[[], None],
        unlock: Callable[[FootballShopSection, int], None],
        purchase: Callable[[FootballShopSection, str | int, bool], None],
        sell: Callable[[str], None] = lambda _card_id: None,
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
        self.sell = sell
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
        self._confirm_focus = 0
        # The coach whose SELL was clicked once and asks "SURE?".
        self.sell_card_id: str | None = None
        self._focus_request: int | None = None
        # The rarity-unlock popup (shop before week 3, 5, or 7): the rarity it
        # shows, its panel, and the week whose popup was closed. Kept here, not
        # in the save, so the Depth Chart / Playbook round trip does not show it
        # again, while a resumed run (a new view) does.
        self._unlock_rarity: FootballShopRarity | None = None
        self._unlock_rect: pygame.Rect | None = None
        self._unlock_closed_week: int | None = None
        self._popup_arrow_rects: list[pygame.Rect] = []
        # The player tiles: power flashes after a purchase and the player popup.
        self.power_flash = PowerFlashTracker(lambda: self.clock())
        self.player_popup = PlayerPopup()
        # The NEXT DAY price flash, and the note of an opening shop's AP: (week, new AP,
        # saved AP), with the time it first showed.
        self.price_flash = PriceFlashTracker(lambda: self.clock())
        self._saved_note: tuple[int, int, int] | None = None
        self._saved_note_started: int | None = None
        # Movement (plan step 22L): it stands still under a popup and away from the shop.
        self.motion = MotionClock(lambda: self.clock())
        self.card_motion = CardMotion(self.motion, RIPPLE_HEIGHT, RAISE)
        self.ball = BallFlight(self.motion)
        self.opening = ShopOpening(self.motion)

    # -- movement --------------------------------------------------------------------

    def open_week(self) -> None:
        """The player arrives at a new week's shop: its opening plays, then the ball flies."""
        self.opening.begin()
        self.ball.rest()
        self.card_motion.rest()

    def skip_opening(self, event: pygame.event.Event) -> None:
        """Any click or key finishes a playing opening; the event still does its job."""
        if self.opening.playing and (event.type == pygame.KEYDOWN or (
                event.type == pygame.MOUSEBUTTONDOWN and getattr(event, "button", 1) <= 3)):
            self.opening.finish()

    # -- input ---------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Esc or a click elsewhere cancels a sale that asks "SURE?"; Esc or a click
        outside closes the Transfer popup; otherwise Esc hides a visible hover box. True
        when the event was used."""
        if self.sell_card_id is not None:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.cancel_sale()
                return True
            if event.type == pygame.MOUSEBUTTONDOWN and not self._on_sell_button(event.pos):
                self.cancel_sale()  # the click still does what it was for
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

    # -- selling a coach -------------------------------------------------------------

    @property
    def sale_open(self) -> bool:
        """A SELL button asks "SURE?"."""
        return self.sell_card_id is not None

    def cancel_sale(self) -> None:
        self.sell_card_id = None

    def _on_sell_button(self, pos: tuple[int, int]) -> bool:
        owned = self._shop.owned_coach_upgrades if self._shop is not None else ()
        return any(card.card_id == self.sell_card_id and sell_rect(tile).collidepoint(pos)
                   for card, tile in zip(owned, coach_rects()))

    def _press_sell(self, card: FootballShopCard) -> None:
        """The first press asks, the second sells."""
        if self.sell_card_id != card.card_id:
            self.sell_card_id = card.card_id
            return
        self.cancel_sale()
        self.sell(card.card_id)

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
        # Focus returns to the tile of the player shown last.
        self._focus_request = (FIRST_TILE + list(PLAYER_DRAFT_ORDER).index(position)
                               if position is not None else 0)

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

    def open_confirm(self, card_id: str, slot_number: int = 1) -> None:
        self.confirm_card_id = card_id
        self._confirm_focus = slot_number - 1  # where focus returns
        self.inspect.reset()
        self._focus_request = 0  # YES

    def close_confirm(self) -> None:
        self.confirm_card_id = None
        self._confirm_rect = None
        self._focus_request = self._confirm_focus

    def take_focus_request(self) -> int | None:
        request, self._focus_request = self._focus_request, None
        return request

    def _confirm_yes(self) -> None:
        card_id = self.confirm_card_id
        self.close_confirm()
        if card_id is not None:
            self.purchase(FootballShopSection.TEAM, card_id, False)

    def _buy(self, slot: FootballShopSlotState) -> None:
        card = slot.card
        assert card is not None
        if card.transfer is not None:
            # Permanent and it removes a player: confirm with YES/NO first.
            self.open_confirm(card.card_id, slot.slot_number)
            return
        if slot.section is FootballShopSection.PLAYBOOK and not card.is_card_pick and card.payday is None:
            self._added = (slot.slot_number, card.card_id, self.clock())
        # Buy the clicked slot: another PLAYBOOK slot may show the same card.
        self.purchase(slot.section, slot.slot_number - 1, card.is_card_pick)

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
        return f"{new} new AP + {saved} saved."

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
        if focus_key != ("coach", self.sell_card_id) or not any(
            card.card_id == self.sell_card_id for card in shop.owned_coach_upgrades
        ):
            self.cancel_sale()  # focus moved away
        surface.blit(turf_field(surface.get_size()), (0, 0))
        self.motion.hold("popup", self.popup_open)
        opening = self.opening.step(OPENING_AREA)
        # The ball and the ripple wait for the opening.
        draw_shop_header(surface, shop, run_state, opening=opening,
                         ball=self.ball.elapsed() if opening is None else None)
        self.card_motion.begin(waves=opening is None)

        self._inspect_contents = {}
        buttons: list[Button] = []
        cards = section_card_rects()
        for section, panel in PANELS.items():
            _paint_offers_panel(surface, panel, *SECTION_TITLES[section])
            for slot, rect in zip(shop.section(section).slots, cards[section]):
                self.card_motion.add((slot.section, slot.slot_number), rect)
                buttons.append(self._slot_button(rect, slot, shop))
        buttons.extend(self._squad(surface, shop, run_state))
        buttons.extend(self._footer(surface, shop, transition_message, error))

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

    def _squad(self, surface: pygame.Surface, shop: FootballShopState,
               run_state: FootballGameControllerState | None) -> list[Button]:
        """The right column: the eight player tiles, then the five coach spots."""
        _paint_panel(surface, SQUAD_PANEL, "YOUR PLAYERS", "POWER")
        self.power_flash.update(shop)
        buttons: list[Button] = []
        appearances = run_state.player_appearances if run_state is not None else {}
        powers = tile_powers(shop)
        pending = {upgrade.position for upgrade in shop.pending_player_upgrades}
        for position, rect in zip(PLAYER_DRAFT_ORDER, tile_rects()):
            appearance = appearances.get(position)
            if appearance is None:
                continue

            def paint(surface, button, hovered, pressed, position=position, appearance=appearance):
                draw_position_tile(
                    surface, button.rect, position, powers[position][0], appearance,
                    wear=worn_by(shop.roster.players[position]),
                    pending=position in pending, sponsor=position in shop.sponsors,
                    flash=self.power_flash.flash(position),
                    highlighted=hovered or button.focused,
                    focused=button.focused and self.inspect.keyboard,
                )

            buttons.append(PositionTileButton(
                _POSITION_LABELS[position], lambda position=position: self.open_player_popup(position),
                rect, variant="shop-tile", painter=paint, position=position,
            ))
        title = pygame.Rect(SQUAD_PANEL.left, COACHES_TITLE_TOP, SQUAD_PANEL.width, 20)
        blit_text(surface, plain_font(TEXT_16), "YOUR COACHES", MATCH_TEXT, title, topleft=(title.left + 14, title.top))
        blit_text(surface, narrow_font(), f"{len(shop.owned_coach_upgrades)} / {MAX_OWNED_COACHES}", MATCH_MUTED,
                  title, topright=(title.right - 14, title.top))
        rects = coach_rects()
        for card, rect in zip(shop.owned_coach_upgrades, rects):
            buttons.append(self._coach_tile(card, rect, shop))
        for rect in rects[len(shop.owned_coach_upgrades):]:
            draw_open_spot(surface, rect)
        return buttons

    def _win_streak(self) -> int:
        return self._run_state.win_streak if self._run_state is not None else 0

    def _coach_tile(self, card: FootballShopCard, rect: pygame.Rect, shop: FootballShopState) -> CoachTileButton:
        key = ("coach", card.card_id)
        self._inspect_contents[key] = (
            coach_upgrade_inspect(card, shop, self._win_streak(), owned=True), rect)
        allowed = shop.pending_removal is None and not shop.finished
        asking = self.sell_card_id == card.card_id

        def paint(surface, button, hovered, pressed, card=card, asking=asking):
            draw_coach_tile(surface, button.rect, card, asking=asking,
                            highlighted=self._highlighted(button, hovered),
                            focused=button.focused and self.inspect.keyboard, pressed=pressed, enabled=allowed)

        return CoachTileButton(
            SELL_ASK if asking else f"SELL {card.name.upper()}",
            (lambda card=card: self._press_sell(card)) if allowed else (lambda: None),
            pygame.Rect(rect), variant="shop-coach", click_rect=sell_rect(rect), painter=paint,
            card_id=card.card_id, inspect_key=key,
        )

    def _confirm_slot(self, shop: FootballShopState) -> FootballShopSlotState | None:
        """The slot whose Transfer awaits YES/NO, if it can still be bought."""
        if self.confirm_card_id is None:
            return None
        slot = next((
            slot for slot in shop.section(FootballShopSection.TEAM).slots
            if slot.card is not None and slot.card.card_id == self.confirm_card_id
        ), None)
        if (
            slot is None or slot.purchased or slot.card.cost > shop.remaining_ap
            or shop.pending_removal is not None or shop.transfer_player(slot.card) is None
        ):
            self.close_confirm()
            return None
        return slot

    def draw_overlay(self, surface: pygame.Surface) -> None:
        """Paint the inspect panel above the cards (after buttons are drawn)."""
        self.card_motion.end()
        self.inspect.paint(surface)

    def _bye_pending(self) -> bool:
        return self._run_state is not None and self._run_state.bye_week_pending

    def _footer(self, surface: pygame.Surface, shop: FootballShopState,
                message: str | None = None, error: bool = False) -> list[Button]:
        """NEXT DAY with its price, PLAYBOOK, DEPTH CHART, the note spot, and the main button."""
        next_day_enabled = shop.remaining_ap >= shop.next_day_price and shop.pending_removal is None
        finish = bye_finish_label(shop.game_number) if self._bye_pending() else FINISH_LABEL
        buttons = [
            PaintedButton(
                next_day_label(shop.next_day_price), self.move_next_day, pygame.Rect(NEXT_DAY_RECT),
                enabled=next_day_enabled, variant="kit", role="spend",
                painter=lambda surface, button, hovered, pressed: self._paint_next_day(
                    surface, button, shop.next_day_price, hovered, pressed),
            ),
            kit_button("PLAYBOOK", self.open_playbook, PLAYBOOK_RECT),
            kit_button("DEPTH CHART", self.open_depth_chart, DEPTH_RECT),
            main_button(finish, self.finish, FINISH_RECT),
            *self._rival_button(),
        ]
        if message:
            draw_message_banner(surface, NOTE_RECT, message, danger=error)
        elif not self._tip_showing:
            lines = [line for line in (NEXT_DAY_HINT, self._saved_ap_note(shop) or saving_hint(shop)) if line]
            for index, line in enumerate(lines):
                y = NOTE_RECT.centery - 9 * (len(lines) - 1) + 18 * index
                blit_text(surface, narrow_font(), line, TURF_BACK_TEXT, NOTE_RECT, center=(NOTE_RECT.centerx, y))
        return buttons

    def _rival_button(self) -> list[Button]:
        """The rival box: pointing at it (or Tab) tells what the rival's coaches do."""
        state = self._run_state
        coaches = staff_coaches(state.opponent_staff) if state is not None else ()
        if not coaches or self._bye_pending():
            return []
        self._inspect_contents[RIVAL_LABEL] = (
            tuple(coach.box for coach in coaches),
            pygame.Rect(RIVAL_RECT.left - CARD_GAP - 1, RIVAL_RECT.bottom + 8, 1, 1))  # they hang under it

        def paint(surface, button, _hovered, _pressed):
            if button.focused and self.inspect.keyboard:
                pixel.focus_ring(surface, button.rect)

        return [RivalBoxButton(RIVAL_LABEL, lambda: None, pygame.Rect(RIVAL_RECT), variant="shop-rival",
                                painter=paint, inspect_key=RIVAL_LABEL)]

    def _paint_next_day(self, surface: pygame.Surface, button: PaintedButton, amount: int,
                        hovered: bool, pressed: bool) -> None:
        """NEXT DAY, then its price after the whistle; a price that just rose flashes."""
        enabled = button.enabled
        if button.focused and enabled:
            pixel.focus_ring(surface, button.rect)
        face = pixel.button_face(surface, button.rect, button.job, enabled=enabled,
                                 lit=enabled and hovered, pressed=pressed and enabled)
        label, price = "NEXT DAY", f"{amount} AP"
        font = plain_font(TEXT_16)
        width = font.size(label)[0] + 14 + ap_amount_width(font, price)
        if width > face.width - 12:  # a two-digit price
            font = narrow_font()
            width = font.size(label)[0] + 14 + ap_amount_width(font, price)
        left = face.centerx - width // 2
        blit_text(surface, font, label, BUTTON_TEXT if enabled else BUTTON_OFF_TEXT, button.rect,
                  midleft=(left, face.centery + 1))
        price_left = left + font.size(label)[0] + 14
        color = BUTTON_TEXT if enabled else BUTTON_OFF_TEXT
        strength = self.price_flash.strength()
        if strength:
            # Like a roster tile's power flash: a white box and dark text, fading back.
            chip = pygame.Rect(0, 0, ap_amount_width(font, price) + 8, face.height - 12)
            chip.midleft = (price_left - 4, face.centery)
            layer = pygame.Surface(chip.size, pygame.SRCALPHA)
            pixel.rect(layer, (*MATCH_TEXT[:3], round(255 * strength)), layer.get_rect(),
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

        return ShopCardButton(
            card_price_label(slot), action, rect, enabled=True, variant="shop-card",
            click_rect=hit_rect(price_rect(card_rect)),
            painter=lambda surface, button, hovered, pressed, s=slot: self._paint_offer(
                surface, button, s, hovered, pressed),
            section=slot.section, slot_number=slot.slot_number, card_id=card.card_id,
            purchasable=purchasable, inspect_key=key, card_rect=card_rect,
        )

    def _inspect_content(self, slot: FootballShopSlotState, shop: FootballShopState) -> InspectContent | tuple[CardBox, ...]:
        card = slot.card
        assert card is not None
        if card.transfer is not None:
            return transfer_inspect(card, shop, self._player_art_painter(card),
                                    signed=transfer_signed(shop, card, slot.purchased))
        if card.upgrade is not None:
            return player_upgrade_inspect(card, shop, self._player_art_painter(card))
        if card.coach_upgrade_effect is not None:
            return coach_upgrade_inspect(card, shop, self._win_streak())
        if card.sponsor is not None:
            return sponsor_inspect(card, self._player_art_painter(card), bought=slot.purchased)
        if card.is_bye_week:
            return bye_week_inspect(card)
        if card.payday is not None:
            return payday_boxes(card, shop, bought=slot.purchased)
        if card.is_card_pick:
            return service_boxes(card.name, card.description, card.card_upgrade, rarity=card.rarity,
                                 reason=slot.disabled_reason)
        definition = card.bonus_card or card.football_card
        return card_boxes(definition, card_variants(plain_tag(definition)), rarity=card.rarity,
                          lead=lead_of(definition, shop.roster.players),
                          **shop_facts(definition, shop, offered=True),
                          perks=perk_lines(lead_of(definition, shop.roster.players)),
                          coach=coach_lines(definition, shop.roster))
