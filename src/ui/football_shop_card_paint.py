"""Painting the shop's offer cards: frames, prices, and the Transfer, player,
coach, play, locked, and empty faces."""

from __future__ import annotations

import re
from dataclasses import dataclass

import pygame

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
from src.ui.football_card_faces import draw_play_card_face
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
    blit_wrapped,
    draw_alpha_veil,
    draw_focus_ring,
    draw_lock,
    draw_stat_value,
    fit_wrapped,
    match_font,
    mix,
    PaintedButton,
    plain_font,
    rarity_color,
    team_accent,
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
    MATCH_PANEL_EDGE_SOFT,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    RADIUS_2,
    RADIUS_5,
    RADIUS_6,
    RADIUS_7,
    RADIUS_8,
    RADIUS_9,
    STROKE_1,
    STROKE_2,
    TEXT_11,
    TEXT_12,
    TEXT_14,
    TEXT_15,
    TEXT_19,
    TEXT_22,
    TEXT_9,
    TEXT_10,
    TEXT_13,
    TEXT_16,
    TEXT_17,
    TEXT_18,
    TEXT_20,
)

LIFT = 5
ADDED_FLASH_MS = 1400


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


def player_art_height(card: pygame.Rect) -> int:
    """The player art tile's height: 96 px on a roomy card, shrinking with shorter ones."""
    return max(52, min(96, card.height - (116 if card.height < 200 else 120)))


def card_price_label(slot: FootballShopSlotState) -> str:
    assert slot.card is not None
    return "PURCHASED" if slot.purchased else f"{slot.card.cost} AP"


@dataclass
class ShopCardButton(PaintedButton):
    """One shop offer or locked slot: focusable as a whole, bought via ``click_rect``."""

    section: FootballShopSection | None = None
    slot_number: int = 0
    card_id: str | None = None
    purchasable: bool = False
    inspect_key: tuple | None = None
    card_rect: pygame.Rect | None = None


def _dashed(surface: pygame.Surface, rect: pygame.Rect, color: pygame.Color) -> None:
    for x in range(rect.left + 8, rect.right - 8, 12):
        pygame.draw.line(surface, color, (x, rect.top), (min(x + 6, rect.right - 8), rect.top), STROKE_2)
        pygame.draw.line(surface, color, (x, rect.bottom - 1), (min(x + 6, rect.right - 8), rect.bottom - 1), STROKE_2)
    for y in range(rect.top + 8, rect.bottom - 8, 12):
        pygame.draw.line(surface, color, (rect.left, y), (rect.left, min(y + 6, rect.bottom - 8)), STROKE_2)
        pygame.draw.line(surface, color, (rect.right - 1, y), (rect.right - 1, min(y + 6, rect.bottom - 8)), STROKE_2)


class ShopCardPaintMixin:
    """Offer-card painters for ``FootballShopView``."""

    @staticmethod
    def _price_rect(rect: pygame.Rect, section: FootballShopSection) -> pygame.Rect:
        if section is FootballShopSection.COACH_UPGRADES:
            return pygame.Rect(rect.left + 10, rect.bottom - 44, rect.width - 20, 34)
        return pygame.Rect(rect.left + 8, rect.bottom - 38, rect.width - 16, 30)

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

    def _frame(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
               hovered: bool, pressed: bool) -> tuple[pygame.Rect, bool]:
        """Lifted card rect and whether it is highlighted."""
        highlighted = hovered or (button.focused and self.inspect.keyboard)
        rect = button.rect.move(0, -LIFT if highlighted and not slot.purchased and not pressed else 0)
        if highlighted:
            draw_focus_ring(surface, rect, 9)
        return rect, highlighted

    def _paint_price(self, surface: pygame.Surface, rect: pygame.Rect, slot: FootballShopSlotState,
                     purchasable: bool, highlighted: bool, pressed: bool) -> None:
        card = slot.card
        assert card is not None
        label = card_price_label(slot)
        if pressed and purchasable:
            rect = rect.move(0, 2)
        if slot.purchased:
            fill, edge, ink = MATCH_PANEL, MATCH_PANEL_EDGE_SOFT, MATCH_MUTED
        elif purchasable:
            fill = MATCH_GOLD if highlighted else mix(MATCH_GOLD, MATCH_PANEL, 0.14)
            edge, ink = MATCH_GOLD, MATCH_INK
        else:
            fill, edge, ink = MATCH_PANEL_DEEP, MATCH_PANEL_EDGE_SOFT, MATCH_DIM
        pygame.draw.rect(surface, fill, rect, border_radius=RADIUS_7)
        pygame.draw.rect(surface, edge, rect, STROKE_2, border_radius=RADIUS_7)
        font = plain_font(TEXT_16 if rect.height >= 32 else TEXT_15)
        blit_text(surface, font, label, ink, rect, center=rect.center)

    def _card_base(self, surface: pygame.Surface, rect: pygame.Rect, slot: FootballShopSlotState,
                   fill: pygame.Color | None = None) -> None:
        card = slot.card
        assert card is not None
        pygame.draw.rect(surface, MATCH_INK, rect.move(0, 4), border_radius=RADIUS_9)
        pygame.draw.rect(surface, fill or MATCH_PANEL_HIGH, rect, border_radius=RADIUS_9)
        pygame.draw.rect(surface, rarity_color(card.rarity), rect, STROKE_2, border_radius=RADIUS_9)

    def _finish_card(self, surface: pygame.Surface, rect: pygame.Rect, slot: FootballShopSlotState,
                     button: ShopCardButton, highlighted: bool, pressed: bool) -> None:
        if slot.purchased:
            draw_alpha_veil(surface, rect, 110)
            pygame.draw.rect(surface, rarity_color(slot.card.rarity), rect, STROKE_2, border_radius=RADIUS_9)
        price = self._price_rect(rect, slot.section)
        self._paint_price(surface, price, slot, button.purchasable, highlighted, pressed)

    def _paint_transfer(self, surface: pygame.Surface, button: ShopCardButton,
                        slot: FootballShopSlotState, hovered: bool, pressed: bool) -> None:
        """Portrait in Transfer gear with the ribbon, the type name, the rolled stats
        (colored against the current player), and who leaves."""
        rect, highlighted = self._frame(surface, button, slot, hovered, pressed)
        self._card_base(surface, rect, slot)
        pygame.draw.rect(surface, MATCH_GOLD, rect.inflate(-6, -6), STROKE_1, border_radius=RADIUS_8)
        card = slot.card
        transfer = card.transfer
        shop = self._shop
        assert transfer is not None and shop is not None
        tile = pygame.Rect(rect.left + 8, rect.top + 10, rect.width - 16, player_art_height(rect))
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, tile, border_radius=RADIUS_7)
        pygame.draw.rect(surface, team_accent(self.theme.primary),
                         (tile.left + 10, tile.bottom - 5, tile.width - 20, 3), border_radius=RADIUS_2)
        painter = self._player_art_painter(card)
        if painter is not None:
            painter(surface, tile.inflate(-8, -8))
        draw_transfer_ribbon(surface, tile, transfer.tier)
        badge_font = match_font(TEXT_12, True)
        from src.ui.football_player_perks import POSITION_SHORT

        label = POSITION_SHORT[transfer.position]
        badge = pygame.Rect(0, 0, badge_font.size(label)[0] + 10, 20)
        badge.topright = (tile.right - 4, tile.top + 4)
        pygame.draw.rect(surface, MATCH_INK, badge, border_radius=RADIUS_6)
        blit_text(surface, badge_font, label, MATCH_TEXT, badge, center=badge.center)
        signed = transfer_signed(shop, card, slot.purchased)
        incoming = shop.transfer_player(card)
        name = incoming.name if incoming is not None else card.name
        name_box = pygame.Rect(rect.left + 6, tile.bottom + 4, rect.width - 12, 20)
        font, lines = fit_wrapped(name, name_box.width, (TEXT_16, TEXT_15, TEXT_14, TEXT_13, TEXT_12), 1)
        blit_text(surface, font, lines[0], MATCH_TEXT, name_box, midtop=(name_box.centerx, name_box.top))
        cell = pygame.Rect(rect.left + 8, name_box.bottom + 2, rect.width - 16, 22)
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, cell, border_radius=RADIUS_6)
        if incoming is not None:
            current = shop.roster.players[transfer.position]
            values = (
                ("power", f"{incoming.power:g}", current.power, incoming.power, False),
                ("volatility", f"{incoming.volatility * 100:.0f}%", current.volatility,
                 incoming.volatility, True),
                ("stamina", f"{incoming.stamina * 100:.0f}%", current.stamina, incoming.stamina, False),
            )
            # Side by side, the largest size whose three icon + value pairs fit the cell.
            gap = 5
            scratch = pygame.Surface(cell.size, pygame.SRCALPHA)
            for size in (TEXT_13, TEXT_12, TEXT_11, TEXT_10):
                widths = [draw_stat_value(scratch, stat, value, scratch.get_rect(), size=size,
                                          midleft=(0, cell.height // 2)).width
                          for stat, value, *_rest in values]
                if sum(widths) + gap * 2 <= cell.width - 6:
                    break
            x = cell.centerx - (sum(widths) + gap * 2) // 2
            for (stat, value, before, after, lower), width in zip(values, widths):
                color = MATCH_TEXT if signed else stat_arrow(before, after, lower)
                draw_stat_value(surface, stat, value, cell, size=size, color=color,
                                midleft=(x, cell.centery))
                x += width + gap
        strip = pygame.Rect(rect.left + 6, cell.bottom + 3, rect.width - 12, 16)
        if signed:
            # The player has joined: say so, never describe them as leaving.
            line, ink = SIGNED_TEXT, MATCH_GOLD
        else:
            line, ink = leaves_strip(shop.transfer_loss(transfer.position)), MATCH_DANGER
        small, strip_lines = fit_wrapped(line, strip.width, (TEXT_11, TEXT_10, TEXT_9), 1)
        blit_text(surface, small, strip_lines[0], ink, strip, midtop=(strip.centerx, strip.top))
        self._finish_card(surface, rect, slot, button, highlighted, pressed)

    def _paint_player(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
                      hovered: bool, pressed: bool) -> None:
        if slot.card is not None and slot.card.transfer is not None:
            self._paint_transfer(surface, button, slot, hovered, pressed)
            return
        rect, highlighted = self._frame(surface, button, slot, hovered, pressed)
        self._card_base(surface, rect, slot)
        card = slot.card
        upgrade = card.upgrade
        assert upgrade is not None
        tile = pygame.Rect(rect.left + 8, rect.top + 10, rect.width - 16, player_art_height(rect))
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, tile, border_radius=RADIUS_7)
        pygame.draw.rect(surface, team_accent(self.theme.primary),
                         (tile.left + 10, tile.bottom - 5, tile.width - 20, 3), border_radius=RADIUS_2)
        painter = self._player_art_painter(card)
        if painter is not None:
            painter(surface, tile.inflate(-8, -8))
        icon = asset_icon(_DURATION_ICONS[upgrade.duration], 20)
        badge = pygame.Rect(0, 0, icon.get_width() + 10, 26)
        badge.topright = (tile.right - 4, tile.top + 4)
        pygame.draw.rect(surface, MATCH_INK, badge, border_radius=RADIUS_8)
        surface.blit(icon, icon.get_rect(center=badge.center))
        name_box = pygame.Rect(rect.left + 6, tile.bottom + 6, rect.width - 12, 22)
        font, lines = fit_wrapped(_POSITION_LABELS[upgrade.position], name_box.width, (TEXT_17, TEXT_16, TEXT_15, TEXT_14, TEXT_13), 1)
        blit_text(surface, font, lines[0], MATCH_TEXT, name_box, midtop=(name_box.centerx, name_box.top))
        cell = pygame.Rect(rect.left + 8, name_box.bottom + 4, rect.width - 16, 40 if rect.height >= 200 else 32)
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, cell, border_radius=RADIUS_6)
        stat, value = player_upgrade_effect(upgrade)
        draw_stat_value(surface, stat, value, cell, size=TEXT_22 if cell.height >= 40 else TEXT_19, center=cell.center)
        self._finish_card(surface, rect, slot, button, highlighted, pressed)

    def _paint_coach(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
                     hovered: bool, pressed: bool) -> None:
        rect, highlighted = self._frame(surface, button, slot, hovered, pressed)
        card = slot.card
        effect = card.coach_upgrade_effect
        assert effect is not None
        bye = effect.kind is FootballCoachUpgradeKind.BYE_WEEK
        self._card_base(surface, rect, slot, mix(MATCH_PANEL_HIGH, MATCH_GOLD, 0.08) if bye else None)
        side = max(64, min(104, rect.height - 108))  # 104 on a 236 px card
        roomy = side >= 90
        portrait = pygame.Rect(rect.left + 10, rect.top + 12, side, side)
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, portrait, border_radius=RADIUS_8)
        self._coach_art(surface, portrait.inflate(-6, -4), card)
        text_box = pygame.Rect(portrait.right + 12, rect.top + 16, rect.right - portrait.right - 24, side - 4)
        area = coach_upgrade_area(effect.kind)
        area_font = plain_font(TEXT_11)
        blit_text(surface, area_font, area, rarity_color(card.rarity), text_box, topleft=text_box.topleft)
        name_box = pygame.Rect(text_box.left, text_box.top + 18, text_box.width, text_box.height - 18)
        blit_wrapped(surface, card.name.upper(), name_box,
                     (TEXT_20, TEXT_18, TEXT_16, TEXT_15) if roomy else (TEXT_17, TEXT_16, TEXT_15, TEXT_14), MATCH_TEXT, max_lines=3,
                     align="left", line_step=0)
        cell = pygame.Rect(rect.left + 10, portrait.bottom + 10, rect.width - 20, 56 if roomy else 40)
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, cell, border_radius=RADIUS_6)
        line = coach_upgrade_short_line(card)
        font, lines = fit_wrapped(line, cell.width - 16,
                                  (TEXT_17, TEXT_16, TEXT_15, TEXT_14, TEXT_13) if roomy else (TEXT_15, TEXT_14, TEXT_13, TEXT_12), 2)
        total = len(lines) * font.get_height()
        y = cell.centery - total // 2
        for text in lines:
            blit_text(surface, font, text, MATCH_TEXT, cell, midtop=(cell.centerx, y))
            y += font.get_height()
        self._finish_card(surface, rect, slot, button, highlighted, pressed)

    def _paint_play(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
                    hovered: bool, pressed: bool) -> None:
        rect, highlighted = self._frame(surface, button, slot, hovered, pressed)
        card = slot.card
        definition = None if card.is_removal else (card.bonus_card or card.football_card)
        draw_play_card_face(surface, rect, definition, card.rarity, bottom_gap=44,
                            service_line="DECKS AT MINIMUM" if slot.disabled_reason else "PICK ANY COPY")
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
                pygame.draw.rect(surface, MATCH_INK, ribbon.inflate(2, 2), border_radius=RADIUS_6)
                pygame.draw.rect(surface, MATCH_GOOD, ribbon, border_radius=RADIUS_5)
                blit_text(surface, ribbon_font, "ADDED TO PLAYBOOK", MATCH_INK, ribbon.inflate(2, 2),
                          center=ribbon.center)

    def _paint_locked(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
                      shop: FootballShopState, hovered: bool, pressed: bool) -> None:
        highlighted = button.enabled and (hovered or (button.focused and self.inspect.keyboard))
        rect = button.rect
        if highlighted:
            draw_focus_ring(surface, rect, 9)
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, rect, border_radius=RADIUS_9)
        edge = MATCH_FOCUS if highlighted else MATCH_PANEL_EDGE_SOFT
        _dashed(surface, rect, edge)
        price = self._price_rect(rect, slot.section)
        middle = pygame.Rect(rect.left, rect.top, rect.width, price.top - rect.top)
        lock_color = MATCH_MUTED if slot.can_unlock else MATCH_DIM
        draw_lock(surface, (middle.centerx, middle.centery - 14), 30, lock_color)
        caption = plain_font(TEXT_12)
        blit_text(surface, caption, f"SLOT {slot.slot_number}", MATCH_MUTED, middle,
                  midtop=(middle.centerx, middle.centery + 14))
        reason = short_unlock_reason(slot, shop.remaining_ap)
        if reason:
            box = pygame.Rect(rect.left + 8, middle.centery + 30, rect.width - 16, 30)
            blit_wrapped(surface, reason, box, (TEXT_11, TEXT_10), MATCH_DIM, max_lines=2)
        draw_price = price.move(0, 2) if pressed and button.enabled else price
        if button.enabled:
            fill = mix(MATCH_PANEL_HIGH, MATCH_GOLD, 0.2 if highlighted else 0.08)
            edge, ink = MATCH_GOLD, MATCH_GOLD
        else:
            fill, edge, ink = MATCH_PANEL_DEEP, MATCH_PANEL_EDGE_SOFT, MATCH_DIM
        pygame.draw.rect(surface, fill, draw_price, border_radius=RADIUS_7)
        pygame.draw.rect(surface, edge, draw_price, STROKE_2, border_radius=RADIUS_7)
        if slot.unlock_cost is None:
            blit_text(surface, plain_font(TEXT_15), "LOCKED", ink, draw_price, center=draw_price.center)
            return
        font = plain_font(TEXT_16 if draw_price.height >= 32 else TEXT_15)
        text = f"{slot.unlock_cost} AP"
        width = 16 + 6 + font.size(text)[0]
        left = draw_price.centerx - width // 2
        draw_lock(surface, (left + 8, draw_price.centery), 13, ink)
        blit_text(surface, font, text, ink, draw_price, midleft=(left + 22, draw_price.centery))

    def _paint_empty(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState) -> None:
        rect = button.rect
        pygame.draw.rect(surface, MATCH_PANEL_DEEP, rect, border_radius=RADIUS_9)
        _dashed(surface, rect, MATCH_PANEL_EDGE_SOFT)
        text = "SOLD OUT"
        blit_text(surface, plain_font(TEXT_14), text, MATCH_MUTED, rect, center=(rect.centerx, rect.centery - 10))
        reason = (slot.disabled_reason or "").rstrip(".").upper()
        if reason:
            box = pygame.Rect(rect.left + 10, rect.centery + 4, rect.width - 20, 34)
            blit_wrapped(surface, reason, box, (TEXT_11, TEXT_10), MATCH_DIM, max_lines=2)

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
