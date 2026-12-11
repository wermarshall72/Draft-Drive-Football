"""Pre-match shop: player, coach, and play/scheme offers in the navy-stadium style.

Every offer is one focusable card. Hover or focus lifts it; only its price button
buys it. Full rules live in the inspect panel (``football_inspect``).
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from src.ui.style import (
    SHOP_COLUMN_GAP,
    SHOP_SECTION_GAP,
    ROSTER_STRIP_GAP_BELOW,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE_SOFT,
    MATCH_TEXT,
    RADIUS_2,
    RADIUS_3,
    RADIUS_8,
    RADIUS_12,
    RADIUS_13,
    STROKE_1,
    STROKE_2,
    TEXT_12,
    TEXT_14,
    TEXT_16,
    TEXT_17,
    TEXT_22,
    TEXT_32,
    TEXT_40,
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
from src.ui.football_shop_roster import STRIP_HEIGHT, STRIP_TOP, PositionTileButton, PowerFlashTracker, draw_depth_chart_button, draw_position_tile, strip_rects, tile_powers
from src.ui.football_shop_unlock import draw_unlock_popup
from src.ui.football_transfer_view import (
    draw_transfer_confirm,
    transfer_signed,
)
from src.ui.football_ui_kit import (
    blit_text,
    draw_message_banner,
    kit_button,
    match_font,
    mix,
    PaintedButton,
    plain_font,
    stadium_backdrop,
    team_accent,
)
from src.ui.text import fit_text
from src.ui.theme import Theme
from src.ui.widgets import Button
from src.ui.football_shop_card_paint import ShopCardPaintMixin, card_price_label, ShopCardButton

BODY_TOP = STRIP_TOP + STRIP_HEIGHT + ROSTER_STRIP_GAP_BELOW
BODY_BOTTOM = 640
FOOTER_TOP = 656
FOOTER_HEIGHT = 42
LEFT_WIDTH = 600
PANEL_HEADER = 36

SECTION_TITLES = {
    FootballShopSection.PLAYER_UPGRADES: "PLAYER UPGRADES",
    FootballShopSection.COACH_UPGRADES: "COACH UPGRADES",
    FootballShopSection.PLAYS_SCHEMES: "PLAYS & SCHEMES",
}
SHORT_HINT = "UNSPENT AP EXPIRES AT KICKOFF"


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
            if not card.is_removal:
                self._added = (slot.slot_number, card.card_id, self.clock())
            # Buy the clicked slot: another slot may show the same card.
            self.purchase(slot.section, slot.slot_number - 1, card.is_removal)
            return
        self.purchase(slot.section, card.card_id, card.is_removal)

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
    ) -> list[Button]:
        if shop is None:
            raise RuntimeError("The controller did not provide the active shop state.")
        self._run_state, self._shop, self._team_name = run_state, shop, team_name
        surface.blit(stadium_backdrop(surface.get_size()), (0, 0))
        self._draw_header(surface, content, shop, team_name, transition_message, error)

        left = pygame.Rect(content.left, BODY_TOP, LEFT_WIDTH, BODY_BOTTOM - BODY_TOP)
        right = pygame.Rect(left.right + SHOP_COLUMN_GAP, BODY_TOP,
                            content.right - left.right - SHOP_COLUMN_GAP, left.height)
        player_panel = pygame.Rect(left.left, left.top, left.width, (left.height - SHOP_SECTION_GAP) // 2)
        coach_panel = pygame.Rect(left.left, player_panel.bottom + SHOP_SECTION_GAP, left.width,
                                  left.bottom - player_panel.bottom - SHOP_SECTION_GAP)
        self._inspect_contents = {}
        buttons: list[Button] = self._roster_strip(content, shop, run_state)
        for panel, section, columns, rows in (
            (player_panel, FootballShopSection.PLAYER_UPGRADES, 4, 1),
            (coach_panel, FootballShopSection.COACH_UPGRADES, 2, 1),
            (right, FootballShopSection.PLAYS_SCHEMES, 3, 2),
        ):
            self._draw_panel(surface, panel, SECTION_TITLES[section])
            grid = pygame.Rect(panel.left + 9, panel.top + PANEL_HEADER,
                               panel.width - 18, panel.height - PANEL_HEADER - 10)
            gap = 10
            width = (grid.width - gap * (columns - 1)) // columns
            height = (grid.height - gap * (rows - 1)) // rows
            for index, slot in enumerate(shop.section(section).slots):
                rect = pygame.Rect(grid.left + (index % columns) * (width + gap),
                                   grid.top + (index // columns) * (height + gap), width, height)
                buttons.append(self._slot_button(rect, slot, shop))

        buttons.extend(self._footer(surface, content, shop))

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
        self._sync_unlock(shop)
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
                     team_name: str, message: str | None, error: bool) -> None:
        title_font = plain_font(TEXT_32)
        title = blit_text(surface, title_font, "SHOP", MATCH_TEXT, content,
                          topleft=(content.left, content.top))
        accent = team_accent(self.theme.primary)
        sub_y = content.top + 42
        swatch = pygame.Rect(content.left, sub_y + 1, 12, 12)
        pygame.draw.rect(surface, self.theme.primary, swatch, border_radius=RADIUS_3)
        pygame.draw.rect(surface, mix(accent, MATCH_TEXT, 0.4), swatch, STROKE_1, border_radius=RADIUS_3)
        sub_font = plain_font(TEXT_14)
        tail = f"  ·  {game_label(shop.game_number, padded=False)}  ·  DAY {shop.day}"
        name_width = 380 - sub_font.size(tail)[0]
        name = fit_text(team_name.upper(), sub_font, name_width)
        name_rect = blit_text(surface, sub_font, name, MATCH_TEXT, content,
                              topleft=(swatch.right + 8, sub_y - 2))
        blit_text(surface, sub_font, tail, MATCH_MUTED, content, topleft=(name_rect.right, sub_y - 2))
        pygame.draw.rect(surface, accent, (title.right + 10, title.centery - 2, 34, 4), border_radius=RADIUS_2)

        number_font = plain_font(TEXT_40)
        number = str(shop.remaining_ap)
        pill_font = plain_font(TEXT_16)
        pill = pygame.Rect(0, 0, pill_font.size("AP")[0] + 18, 26)
        badge = pygame.Rect(0, content.top, number_font.size(number)[0] + pill.width + 40, 54)
        badge.right = content.right
        pygame.draw.rect(surface, MATCH_INK, badge.move(0, 4), border_radius=RADIUS_12)
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, badge, border_radius=RADIUS_12)
        pygame.draw.rect(surface, MATCH_GOLD, badge, STROKE_2, border_radius=RADIUS_12)
        number_rect = blit_text(surface, number_font, number, MATCH_GOLD, badge,
                                midleft=(badge.left + 16, badge.centery))
        pill.midleft = (number_rect.right + 8, badge.centery + 2)
        pygame.draw.rect(surface, MATCH_GOLD, pill, border_radius=RADIUS_8)
        blit_text(surface, pill_font, "AP", MATCH_INK, pill, center=pill.center)
        right_edge = badge.left - 12
        if shop.future_shop_ap_bonus:
            chip_font = plain_font(TEXT_12)
            text = f"+{shop.future_shop_ap_bonus} AP NEXT SHOP"
            chip = pygame.Rect(0, 0, chip_font.size(text)[0] + 18, 26)
            chip.midright = (right_edge, badge.centery)
            pygame.draw.rect(surface, MATCH_PANEL_DEEP, chip, border_radius=RADIUS_13)
            pygame.draw.rect(surface, MATCH_GOOD, chip, STROKE_2, border_radius=RADIUS_13)
            blit_text(surface, chip_font, text, MATCH_GOOD, chip, center=chip.center)
            right_edge = chip.left - 12
        card = self._draw_next_game(surface, shop, right_edge, badge)
        if card is not None:
            right_edge = card.left - 12
        if message:
            banner = pygame.Rect(content.left + 420, content.top + 2, right_edge - content.left - 420, 50)
            draw_message_banner(surface, banner, message, danger=error)

    NEXT_GAME_WIDTH = 270

    def _draw_next_game(self, surface: pygame.Surface, shop: FootballShopState, right_edge: int,
                        badge: pygame.Rect) -> pygame.Rect | None:
        """The next opponent's card left of the AP badge: helmet, week (or round) label, name, color rail."""
        rival = self._run_state.opponent_team if self._run_state is not None else None
        if rival is None:
            return None
        colors = opponent_colors(rival)
        card = pygame.Rect(0, badge.top, self.NEXT_GAME_WIDTH, badge.height)
        card.right = right_edge
        pygame.draw.rect(surface, MATCH_INK, card.move(0, 4), border_radius=RADIUS_12)
        pygame.draw.rect(surface, MATCH_PANEL, card, border_radius=RADIUS_12)
        pygame.draw.rect(surface, MATCH_PANEL_EDGE_SOFT, card, STROKE_2, border_radius=RADIUS_12)

        helmet = pygame.Rect(card.left + 10, card.top + 5, 50, card.height - 14)
        sprite = _helmet_sprite(tuple(colors.primary[:3]), 38)
        if sprite is not None:
            surface.blit(sprite, sprite.get_rect(center=helmet.center))
        else:
            pygame.draw.ellipse(surface, colors.primary, helmet.inflate(-8, -4))

        text_left = helmet.right + 10
        text_box = pygame.Rect(text_left, card.top, card.right - 14 - text_left, card.height)
        label = game_label(shop.game_number)
        blit_text(surface, match_font(TEXT_12), label, MATCH_MUTED, text_box,
                  topleft=(text_left, card.top + 7))
        name_font = plain_font(TEXT_22)
        blit_text(surface, name_font, fit_text(rival.name.upper(), name_font, text_box.width),
                  MATCH_TEXT, text_box, topleft=(text_left, card.top + 21))

        rail = pygame.Rect(card.left + 14, card.bottom - 7, card.width - 28, 3)
        split = rail.left + rail.width * 2 // 3
        pygame.draw.rect(surface, colors.accent, (rail.left, rail.top, split - rail.left, rail.height),
                         border_top_left_radius=RADIUS_2, border_bottom_left_radius=RADIUS_2)
        pygame.draw.rect(surface, colors.secondary, (split, rail.top, rail.right - split, rail.height),
                         border_top_right_radius=RADIUS_2, border_bottom_right_radius=RADIUS_2)
        return card

    def _draw_panel(self, surface: pygame.Surface, rect: pygame.Rect, title: str) -> None:
        pygame.draw.rect(surface, MATCH_INK, rect.move(0, 4), border_radius=RADIUS_12)
        pygame.draw.rect(surface, MATCH_PANEL, rect, border_radius=RADIUS_12)
        pygame.draw.rect(surface, MATCH_PANEL_EDGE_SOFT, rect, STROKE_2, border_radius=RADIUS_12)
        accent = team_accent(self.theme.primary)
        pygame.draw.rect(surface, accent, (rect.left + 12, rect.top + 11, 4, 16), border_radius=RADIUS_2)
        blit_text(surface, plain_font(TEXT_17), title, MATCH_TEXT, rect, topleft=(rect.left + 22, rect.top + 8))

    def _footer(self, surface: pygame.Surface, content: pygame.Rect, shop: FootballShopState) -> list[Button]:
        top = FOOTER_TOP
        buttons = [
            kit_button("NEXT DAY · 1 AP", self.move_next_day, pygame.Rect(content.left, top, 176, FOOTER_HEIGHT),
                       enabled=shop.remaining_ap >= 1 and shop.pending_removal is None),
            kit_button("PLAYBOOK", self.open_playbook,
                       pygame.Rect(content.left + 186, top, 150, FOOTER_HEIGHT)),
        ]
        finish_rect = pygame.Rect(content.right - 130 - 270, top, 270, FOOTER_HEIGHT)
        buttons.append(kit_button("FINISH SHOP / START MATCH", self.finish, finish_rect, variant="kit-primary"))
        hint_box = pygame.Rect(content.left + 346, top, finish_rect.left - content.left - 356, FOOTER_HEIGHT)
        hint_font = plain_font(TEXT_12)
        blit_text(surface, hint_font, fit_text(SHORT_HINT, hint_font, hint_box.width), MATCH_MUTED, hint_box,
                  center=hint_box.center)
        return buttons

    # -- slots ---------------------------------------------------------------------

    def _slot_button(self, rect: pygame.Rect, slot: FootballShopSlotState,
                     shop: FootballShopState) -> ShopCardButton:
        key = (slot.section.value, slot.slot_number)
        if not slot.unlocked:
            price = self._price_rect(rect, slot.section)
            label = f"UNLOCK {slot.unlock_cost} AP" if slot.unlock_cost is not None else "LOCKED"
            return ShopCardButton(
                label,
                lambda section=slot.section, number=slot.slot_number: self.unlock(section, number),
                rect, enabled=slot.can_unlock, variant="shop-unlock", click_rect=price,
                painter=lambda surface, button, hovered, pressed, s=slot: self._paint_locked(
                    surface, button, s, shop, hovered, pressed),
                section=slot.section, slot_number=slot.slot_number, card_rect=rect,
            )
        card = slot.card
        if card is None:
            return ShopCardButton(
                "EMPTY", lambda: None, rect, enabled=False, variant="shop-empty",
                painter=lambda surface, button, hovered, pressed, s=slot: self._paint_empty(surface, button, s),
                section=slot.section, slot_number=slot.slot_number, card_rect=rect,
            )
        purchasable = (not slot.purchased and card.cost <= shop.remaining_ap
                       and slot.disabled_reason is None and shop.pending_removal is None)
        content_value = self._inspect_content(slot, shop)
        self._inspect_contents[key] = (content_value, rect)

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
            click_rect=self._price_rect(rect, slot.section),
            painter=lambda surface, button, hovered, pressed, s=slot, paint=painters[slot.section]: paint(
                surface, button, s, hovered, pressed),
            section=slot.section, slot_number=slot.slot_number, card_id=card.card_id,
            purchasable=purchasable, inspect_key=key, card_rect=rect,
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
        identity = definition_identity(None if card.is_removal else (card.bonus_card or card.football_card))
        painter = lambda surface, rect, ident=identity: draw_identity_tile(surface, rect, ident)  # noqa: E731
        definition = card.football_card
        if card.is_removal:
            return removal_inspect(card, slot.disabled_reason, painter)
        if card.bonus_card is not None:
            return bonus_inspect(card.bonus_card, card.rarity, card.cost, painter)
        if isinstance(definition, FootballPlayDefinition):
            return play_inspect(definition, card.rarity, card.cost, painter)
        assert isinstance(definition, FootballSchemeDefinition)
        return scheme_inspect(definition, card.rarity, card.cost, painter)

    # -- painters ------------------------------------------------------------------


