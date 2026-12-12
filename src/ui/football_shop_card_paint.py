"""Painting the shop's offer cards: frames, prices, and the Transfer, player,
coach, play, locked, and empty faces."""

from __future__ import annotations

import re
from dataclasses import dataclass

import pygame

from src.ui import pixel
from src.ui import frame_clock
from src.engine.football_coaches import coaches_for_assignment
from src.engine.football_enums import FootballCoachUpgradeKind
from src.engine.football_shop_models import (
    FootballShopCard,
    FootballShopSection,
    FootballShopSlotState,
    FootballShopState,
    FootballUpgradeDuration,
)
from src.ui.coach_art import draw_coach_portrait
from src.ui.football_card_faces import draw_play_card_face, fit_name
from src.ui.football_coach_upgrade_details import (
    DEFENSE_KINDS as _DEFENSE_KINDS,
    OFFENSE_KINDS as _OFFENSE_KINDS,
    coach_upgrade_area,
    coach_upgrade_short_line,
)
from src.ui.football_display import _POSITION_LABELS
from src.ui.football_inspect import player_upgrade_effect
from src.ui.football_transfer_view import (
    SIGNED_TEXT,
    draw_transfer_ribbon,
    leaves_strip,
    stat_arrow,
    transfer_signed,
)
from src.ui.football_ui_kit import (
    asset_icon,
    blit_text,
    fitting_font,
    blit_wrapped,
    draw_alpha_veil,
    draw_ap_amount,
    draw_lock,
    draw_stat_value,
    fit_wrapped,
    mix,
    PaintedButton,
    plain_font,
    rarity_color,
)
from src.ui.style import (
    MATCH_DANGER,
    MATCH_DIM,
    MATCH_FOCUS,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    RADIUS_5,
    RADIUS_6,
    STROKE_2,
    TEXT_11,
    TEXT_15,
    TEXT_13,
    TEXT_16,
)

RAISE = 3 * pixel.DOT  # a hovered or focused card sits this much higher, as on the draft
ADDED_FLASH_MS = 1400
PRICE_HEIGHT = 30
PRICE_INSET = 8
PRICE_BOTTOM_GAP = 6


_DURATION_ICONS = {
    FootballUpgradeDuration.TEMPORARY: "upgrade_temporary.png",
    FootballUpgradeDuration.PERMANENT: "upgrade_permanent.png",
}


def short_unlock_reason(slot: FootballShopSlotState, remaining_ap: int) -> str | None:
    """A few words for a locked slot; None when the cost button says enough."""
    reason = slot.disabled_reason
    if slot.can_unlock or reason is None:
        return None
    if reason.startswith("Available after week"):
        return reason.removeprefix("Available ").rstrip(".").upper()
    match = re.match(r"Unlock slot (\d+) first\.", reason)
    if match:
        return f"UNLOCK SLOT {match.group(1)} FIRST"
    if reason.startswith("Need ") and slot.unlock_cost is not None:
        return f"NEED {slot.unlock_cost - remaining_ap} MORE AP"
    return reason.rstrip(".").upper()


def card_price_label(slot: FootballShopSlotState) -> str:
    assert slot.card is not None
    return "PURCHASED" if slot.purchased else f"{slot.card.cost} AP"


def price_rect(card: pygame.Rect) -> pygame.Rect:
    """A card's price button (where it sits unraised)."""
    return pygame.Rect(card.left + PRICE_INSET, card.bottom - PRICE_BOTTOM_GAP - PRICE_HEIGHT,
                       card.width - 2 * PRICE_INSET, PRICE_HEIGHT)


def hit_rect(rect: pygame.Rect) -> pygame.Rect:
    """A card's (or price button's) pointer area: where it sits, raised or not, so a
    raised card never drops out from under the pointer."""
    return rect.union(rect.move(0, -RAISE))


def draw_price_button(surface: pygame.Surface, rect: pygame.Rect, label: str, state: str, *,
                      pressed: bool = False) -> None:
    """A price button: ``buy`` yellow (affordable), ``unlock`` a yellow outline (a slot
    you can unlock), ``off`` gray (can't afford it, or not yet), ``done`` PURCHASED.
    An AP amount always follows the gold whistle."""
    font = plain_font(TEXT_16)
    if state == "buy":
        face = pixel.button_face(surface, rect, main=True, pressed=pressed)
        ink = MATCH_INK
    elif state == "unlock":
        pygame.draw.rect(surface, MATCH_INK, rect)
        pygame.draw.rect(surface, MATCH_GOLD, rect.inflate(-pixel.DOT, -pixel.DOT))
        face = rect.inflate(-3 * pixel.DOT, -3 * pixel.DOT)
        pygame.draw.rect(surface, MATCH_PANEL_HIGH if pressed else MATCH_PANEL, face)
        ink = MATCH_GOLD
    elif state == "done":
        face = pixel.button_face(surface, rect, fill=MATCH_PANEL, top=MATCH_PANEL_HIGH)
        ink = MATCH_MUTED
    else:
        pygame.draw.rect(surface, MATCH_INK, rect)
        face = rect.inflate(-pixel.DOT, -pixel.DOT)
        pygame.draw.rect(surface, MATCH_PANEL, face)
        ink = MATCH_DIM
    if label.endswith(" AP"):
        draw_ap_amount(surface, font, label, ink, rect, center=face.center)
    else:
        font = fitting_font(label, face.width - 8, TEXT_16)
        blit_text(surface, font, label, ink, rect, center=(face.centerx, face.centery + 1))


def position_name_font(width: int) -> pygame.font.Font:
    """One font for every position name on the shop's upgrade cards: the largest
    that keeps the longest name (CORNERBACKS, LINEBACKERS) whole in ``width``."""
    longest = max((label.upper() for label in _POSITION_LABELS.values()),
                  key=lambda label: plain_font(TEXT_16).size(label)[0])
    return fitting_font(longest, width, TEXT_16)


@dataclass
class ShopCardButton(PaintedButton):
    """One shop offer or locked slot: focusable as a whole, bought via ``click_rect``."""

    section: FootballShopSection | None = None
    slot_number: int = 0
    card_id: str | None = None
    purchasable: bool = False
    inspect_key: tuple | None = None
    card_rect: pygame.Rect | None = None


PLAY_BOTTOM_GAP = PRICE_HEIGHT + PRICE_BOTTOM_GAP + 4  # the play face stops above the price


class ShopCardPaintMixin:
    """Offer-card painters for ``FootballShopView``."""

    @staticmethod
    def _price_rect(rect: pygame.Rect, section: FootballShopSection | None = None) -> pygame.Rect:
        return price_rect(rect)

    def _player_art_painter(self, card: FootballShopCard):
        """The position's pixel player; Transfer gear on a Transfer offer or when the
        current player already is a Transfer."""
        run_state = self._run_state
        position = (card.transfer.position if card.transfer is not None
                    else card.upgrade.position if card.upgrade is not None else None)
        if position is None or run_state is None:
            return None
        appearance = run_state.player_appearances.get(position)
        if appearance is None:
            return None
        gear = card.transfer is not None or (
            self._shop is not None and self._shop.roster.players[position].transfer is not None
        )
        from src.ui.player_art import draw_draft_player
        return lambda surface, rect: draw_draft_player(surface, rect, appearance, transfer=gear)

    def _highlighted(self, button: ShopCardButton, hovered: bool) -> bool:
        """The hovered or keyboard-focused card is the selected one."""
        return hovered or (button.focused and self.inspect.keyboard)

    def _frame(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
               hovered: bool, pressed: bool) -> tuple[pygame.Rect, bool]:
        """The card rect as drawn (raised when selected) and whether it is selected."""
        highlighted = self._highlighted(button, hovered)
        card = button.card_rect or button.rect
        return (card.move(0, -RAISE) if highlighted else pygame.Rect(card)), highlighted

    def _card_base(self, surface: pygame.Surface, rect: pygame.Rect, slot: FootballShopSlotState,
                   highlighted: bool = False, fill: pygame.Color | None = None) -> pygame.Rect:
        """The card's frame in its rarity color, or yellow (rarity just inside) with the
        still arrow above when selected. Returns the inside."""
        card = slot.card
        assert card is not None
        edge = rarity_color(card.rarity)
        if highlighted:
            inside = pixel.selected_panel(surface, rect)
            pygame.draw.rect(surface, edge, inside.inflate(2 * pixel.DOT, 2 * pixel.DOT), pixel.DOT)
            pixel.selection_arrow(surface, rect)
            return inside
        pixel.shadow(surface, rect, 2 * pixel.DOT)
        return pixel.bevel(surface, rect, fill or MATCH_PANEL, edge, edge=2 * pixel.DOT)

    def _finish_card(self, surface: pygame.Surface, rect: pygame.Rect, slot: FootballShopSlotState,
                     button: ShopCardButton, highlighted: bool, pressed: bool) -> None:
        if slot.purchased:
            draw_alpha_veil(surface, rect, 110)
            pixel.rect(surface, rarity_color(slot.card.rarity), rect.inflate(-4, -4), STROKE_2)
        state = "done" if slot.purchased else "buy" if button.purchasable else "off"
        draw_price_button(surface, price_rect(rect), card_price_label(slot), state,
                          pressed=pressed and state == "buy")

    def _portrait(self, surface: pygame.Surface, inside: pygame.Rect, height: int,
                  card: FootballShopCard) -> pygame.Rect:
        tile = pygame.Rect(inside.left + pixel.DOT, inside.top + pixel.DOT, inside.width - 2 * pixel.DOT, height)
        pixel.portrait_box(surface, tile)
        painter = self._player_art_painter(card)
        if painter is not None:
            painter(surface, tile.inflate(-8, -6))
        return tile

    def _paint_transfer(self, surface: pygame.Surface, button: ShopCardButton,
                        slot: FootballShopSlotState, hovered: bool, pressed: bool) -> None:
        """Portrait in Transfer gear with the ribbon, the type name, the rolled stats
        (colored against the current player), and who leaves."""
        rect, highlighted = self._frame(surface, button, slot, hovered, pressed)
        inside = self._card_base(surface, rect, slot, highlighted)
        card = slot.card
        transfer = card.transfer
        shop = self._shop
        assert transfer is not None and shop is not None
        signed = transfer_signed(shop, card, slot.purchased)
        incoming = shop.transfer_player(card)
        name = (incoming.name if incoming is not None else card.name).upper()
        if signed:
            # The player has joined: say so, never describe them as leaving.
            line, ink = SIGNED_TEXT, MATCH_GOLD
        else:
            line, ink = leaves_strip(shop.transfer_loss(transfer.position)), MATCH_DANGER
        # The name and who leaves are never cut: two lines each when they need it, and
        # the portrait gives up the room.
        name_font, name_lines, name_step = fit_name(name, inside.width - 4, 28, (TEXT_16, TEXT_15), 2)
        small, strip_lines = fit_wrapped(line, inside.width, (TEXT_11,), 2)
        name_height = len(name_lines) * name_step
        strip_height = len(strip_lines) * 13
        price_top = price_rect(rect).top
        art = min(48, price_top - 4 - strip_height - 1 - 22 - 2 - name_height - 2 - inside.top - pixel.DOT)
        tile = self._portrait(surface, inside, art, card)
        draw_transfer_ribbon(surface, tile, transfer.tier)
        from src.ui.football_player_perks import POSITION_SHORT

        badge_font = plain_font(TEXT_16)
        label = POSITION_SHORT[transfer.position]
        badge = pygame.Rect(0, 0, badge_font.size(label)[0] + 8, 20)
        badge.topright = (tile.right - 4, tile.top + 4)
        pygame.draw.rect(surface, MATCH_INK, badge)
        blit_text(surface, badge_font, label, MATCH_TEXT, badge, center=(badge.centerx, badge.centery + 1))
        name_box = pygame.Rect(inside.left, tile.bottom + 2, inside.width, name_height)
        for index, text in enumerate(name_lines):
            blit_text(surface, name_font, text, MATCH_TEXT, name_box.inflate(4, 4),
                      midtop=(name_box.centerx, name_box.top + index * name_step))
        cell = pygame.Rect(inside.left, name_box.bottom + 2, inside.width, 22)
        pygame.draw.rect(surface, MATCH_INK, cell)
        if incoming is not None:
            current = shop.roster.players[transfer.position]
            values = (
                ("power", f"{incoming.power:g}", current.power, incoming.power, False),
                ("volatility", f"{incoming.volatility * 100:.0f}%", current.volatility,
                 incoming.volatility, True),
                ("stamina", f"{incoming.stamina * 100:.0f}%", current.stamina, incoming.stamina, False),
            )
            # Side by side, the largest icons whose three icon + value pairs fit the cell.
            gap = 4
            scratch = pygame.Surface(cell.size, pygame.SRCALPHA)
            for height in (14, 12, 10, 9):
                widths = [draw_stat_value(scratch, stat, value, scratch.get_rect(), size=TEXT_13,
                                          icon_height=height, midleft=(0, cell.height // 2)).width
                          for stat, value, *_rest in values]
                if sum(widths) + gap * 2 <= cell.width - 4:
                    break
            x = cell.centerx - (sum(widths) + gap * 2) // 2
            for (stat, value, before, after, lower), width in zip(values, widths):
                color = MATCH_TEXT if signed else stat_arrow(before, after, lower)
                draw_stat_value(surface, stat, value, cell, size=TEXT_13, icon_height=height, color=color,
                                midleft=(x, cell.centery))
                x += width + gap
        strip = pygame.Rect(inside.left, cell.bottom + 1, inside.width, price_top - cell.bottom - 2)
        top = strip.centery - strip_height // 2 - 3
        for index, text in enumerate(strip_lines):
            blit_text(surface, small, text, ink, strip.inflate(0, 8),
                      midtop=(strip.centerx, top + index * 13))
        self._finish_card(surface, rect, slot, button, highlighted, pressed)

    def _paint_player(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
                      hovered: bool, pressed: bool) -> None:
        """Portrait (duration badge in its corner), the position, the effect row, and
        the price."""
        if slot.card is not None and slot.card.transfer is not None:
            self._paint_transfer(surface, button, slot, hovered, pressed)
            return
        rect, highlighted = self._frame(surface, button, slot, hovered, pressed)
        inside = self._card_base(surface, rect, slot, highlighted)
        card = slot.card
        upgrade = card.upgrade
        assert upgrade is not None
        price = price_rect(rect)
        tile = self._portrait(surface, inside, max(40, price.top - 56 - inside.top), card)
        icon = asset_icon(_DURATION_ICONS[upgrade.duration], 16)
        badge = pygame.Rect(0, 0, icon.get_width() + 6, 22)
        badge.topright = (tile.right - 4, tile.top + 4)
        pygame.draw.rect(surface, MATCH_INK, badge)
        surface.blit(icon, icon.get_rect(center=badge.center))
        name = _POSITION_LABELS[upgrade.position].upper()
        name_box = pygame.Rect(inside.left, tile.bottom + 3, inside.width, 18)
        blit_text(surface, position_name_font(name_box.width), name, MATCH_TEXT, name_box,
                  midtop=(name_box.centerx, name_box.top))
        cell = pygame.Rect(inside.left + pixel.DOT, name_box.bottom + 3, inside.width - 2 * pixel.DOT, 24)
        pygame.draw.rect(surface, MATCH_INK, cell)
        stat, value = player_upgrade_effect(upgrade)
        draw_stat_value(surface, stat, value, cell, size=TEXT_16, center=cell.center)
        self._finish_card(surface, rect, slot, button, highlighted, pressed)

    def _paint_coach(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
                     hovered: bool, pressed: bool) -> None:
        """The staff portrait beside the area and name, the short effect line, the price."""
        rect, highlighted = self._frame(surface, button, slot, hovered, pressed)
        card = slot.card
        effect = card.coach_upgrade_effect
        assert effect is not None
        bye = effect.kind is FootballCoachUpgradeKind.BYE_WEEK
        inside = self._card_base(surface, rect, slot, highlighted,
                                 mix(MATCH_PANEL_HIGH, MATCH_GOLD, 0.08) if bye else None)
        price = price_rect(rect)
        cell = pygame.Rect(inside.left + pixel.DOT, price.top - 6 - 40, inside.width - 2 * pixel.DOT, 40)
        side = min(80, cell.top - 6 - inside.top - pixel.DOT)
        portrait = pygame.Rect(inside.left + pixel.DOT, inside.top + pixel.DOT, side, side)
        pixel.portrait_box(surface, portrait, base=False)
        self._coach_art(surface, portrait.inflate(-6, -4), card)
        text_box = pygame.Rect(portrait.right + 10, portrait.top + 2, inside.right - portrait.right - 14,
                               portrait.height - 2)
        blit_text(surface, plain_font(TEXT_11), coach_upgrade_area(effect.kind), rarity_color(card.rarity),
                  text_box, topleft=text_box.topleft)
        name_box = pygame.Rect(text_box.left, text_box.top + 18, text_box.width, text_box.height - 18)
        font, lines, step = fit_name(card.name.upper(), name_box.width, name_box.height, (TEXT_16, TEXT_15))
        for index, text in enumerate(lines):
            blit_text(surface, font, text, MATCH_TEXT, name_box, topleft=(name_box.left, name_box.top + index * step))
        pixel.inset(surface, cell)
        line = coach_upgrade_short_line(card)
        font, lines = fit_wrapped(line, cell.width - 12, (TEXT_15,), 2)
        top = cell.centery - len(lines) * 15 // 2 - 2
        for index, text in enumerate(lines):
            blit_text(surface, font, text, MATCH_TEXT, cell, midtop=(cell.centerx, top + index * 15))
        self._finish_card(surface, rect, slot, button, highlighted, pressed)

    def _paint_play(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
                    hovered: bool, pressed: bool) -> None:
        rect, highlighted = self._frame(surface, button, slot, hovered, pressed)
        card = slot.card
        definition = None if card.is_removal else (card.bonus_card or card.football_card)
        draw_play_card_face(surface, rect, definition, card.rarity, bottom_gap=PLAY_BOTTOM_GAP,
                            service_line="DECKS AT MINIMUM" if slot.disabled_reason else "PICK ANY COPY",
                            selected=highlighted)
        if highlighted:
            pixel.selection_arrow(surface, rect)
        self._finish_card(surface, rect, slot, button, highlighted, pressed)
        if self._added is not None:
            slot_number, old_card_id, since = self._added
            age = self.clock() - since
            if age > ADDED_FLASH_MS:
                self._added = None
            else:
                frame_clock.wake_at(since + ADDED_FLASH_MS + 1)  # the ribbon goes then
            if self._added is not None and slot_number == slot.slot_number and old_card_id == card.card_id and slot.purchased:
                ribbon_font = plain_font(TEXT_11)
                ribbon = pygame.Rect(0, 0, ribbon_font.size("ADDED TO PLAYBOOK")[0] + 16, 20)
                ribbon.midtop = (rect.centerx, rect.top - 9)
                pixel.rect(surface, MATCH_INK, ribbon.inflate(2, 2), border_radius=RADIUS_6)
                pixel.rect(surface, MATCH_GOOD, ribbon, border_radius=RADIUS_5)
                blit_text(surface, ribbon_font, "ADDED TO PLAYBOOK", MATCH_INK, ribbon.inflate(2, 2),
                          center=ribbon.center)

    def _paint_locked(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
                      shop: FootballShopState, hovered: bool, pressed: bool) -> None:
        """A dashed slot with the lock, SLOT N, why it is locked, and its unlock price."""
        highlighted = button.enabled and self._highlighted(button, hovered)
        rect = button.card_rect or button.rect
        if highlighted:
            rect = rect.move(0, -RAISE)
            pixel.selection_arrow(surface, rect)
        pixel.dashed_slot(surface, rect, MATCH_FOCUS if highlighted else MATCH_DIM, fill=MATCH_PANEL_DEEP)
        price = price_rect(rect)
        middle = pygame.Rect(rect.left, rect.top, rect.width, price.top - rect.top)
        reason = short_unlock_reason(slot, shop.remaining_ap)
        reason_font, reason_lines = (fit_wrapped(reason, rect.width - 16, (TEXT_11,), 2) if reason
                                     else (None, ()))
        block = 36 + 8 + 18 + (4 + 13 * len(reason_lines) if reason_lines else 0)
        top = middle.centery - block // 2
        draw_lock(surface, (middle.centerx, top + 18), 36, MATCH_MUTED if slot.can_unlock else MATCH_DIM)
        caption = plain_font(TEXT_16)
        blit_text(surface, caption, f"SLOT {slot.slot_number}", MATCH_MUTED, middle,
                  midtop=(middle.centerx, top + 44))
        for index, text in enumerate(reason_lines):
            blit_text(surface, reason_font, text, MATCH_MUTED, middle,
                      midtop=(middle.centerx, top + 62 + 1 + index * 13))
        if slot.unlock_cost is None:
            draw_price_button(surface, price, "LOCKED", "off")
            return
        draw_price_button(surface, price, f"{slot.unlock_cost} AP", "unlock" if button.enabled else "off",
                          pressed=pressed and button.enabled)

    def _paint_empty(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState) -> None:
        rect = button.card_rect or button.rect
        pixel.dashed_slot(surface, rect, fill=MATCH_PANEL_DEEP)
        text = "SOLD OUT"
        blit_text(surface, plain_font(TEXT_16), text, MATCH_MUTED, rect, center=(rect.centerx, rect.centery - 10))
        reason = (slot.disabled_reason or "").rstrip(".").upper()
        if reason:
            box = pygame.Rect(rect.left + 10, rect.centery + 4, rect.width - 20, 34)
            blit_wrapped(surface, reason, box, (TEXT_11,), MATCH_MUTED, max_lines=2)

    def _coach_art(self, surface: pygame.Surface, rect: pygame.Rect, card: FootballShopCard) -> None:
        effect = card.coach_upgrade_effect
        assert effect is not None
        shop = self._shop
        assert shop is not None
        coaches = coaches_for_assignment(shop.roster.coach_assignment)
        if effect.kind in _OFFENSE_KINDS:
            draw_coach_portrait(surface, rect, coaches[0].coach_id, self.theme.primary)
        elif effect.kind in _DEFENSE_KINDS:
            draw_coach_portrait(surface, rect, coaches[1].coach_id, self.theme.primary)
        else:
            # Team-wide upgrades show the whole staff.
            half = rect.width * 2 // 3
            draw_coach_portrait(surface, pygame.Rect(rect.left, rect.top + 6, half, rect.height - 6),
                                coaches[1].coach_id, self.theme.primary)
            draw_coach_portrait(surface, pygame.Rect(rect.right - half, rect.top, half, rect.height),
                                coaches[0].coach_id, self.theme.primary)
