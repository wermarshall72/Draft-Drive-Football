"""Painting the shop's offer cards (docs/mockups/balatro/shop-22k.png): the frame, the
price button, and a face per kind of card."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

import pygame

from src.engine.football_appearance import POSITION_ART
from src.engine.football_enums import FootballCardFamily, FootballCardUpgrade, FootballPosition
from src.engine.football_shop_models import (
    SPONSOR_AP,
    FootballPayday,
    FootballShopCard,
    FootballShopSection,
    FootballShopSlotState,
    FootballShopState,
    FootballUpgradeStat,
)
from src.engine.football_effect_lines import BYE_WEEK_LINE, EffectLine, sponsor_line
from src.ui import frame_clock, pixel
from src.ui.coach_upgrade_art import upgrade_picture
from src.ui.effect_tags import draw_effect, effect_layout, fit_effect
from src.ui.football_card_art import bonus_picture
from src.ui.football_card_faces import fit_title, WIDE_TAG, CardFace, card_facts, draw_lead_picture, shop_face
from src.ui.football_card_variants import SIDE, UPGRADE_SYMBOLS, big_symbol, draw_variant_row
from src.ui.football_coach_upgrade_details import coach_card_name, coach_card_line
from src.ui.football_display import _POSITION_LABELS
from src.ui.football_inspect import player_upgrade_effect
from src.ui.play_symbols import draw_matchup_boxes
from src.ui.upgrade_symbols import draw_duration
from src.ui.football_lead_scene import symbols_picture, team_looks
from src.ui.football_player_perks import POSITION_SHORT, perk_names
from src.ui.football_transfer_view import (
    SIGNED_TEXT,
    draw_transfer_ribbon,
    leaves_strip,
    stat_arrow,
    transfer_signed,
)
from src.ui.football_ui_kit import (
    PaintedButton,
    balanced_lines,
    blit_text,
    draw_alpha_veil,
    draw_ap_amount,
    draw_gold_disc,
    draw_lock,
    draw_stat_value,
    fitting_font,
    narrow_font,
    plain_font,
    rarity_color,
)
from src.ui.player_art import Headwear, draw_draft_player, faces_left, worn_by
from src.ui.stat_text import format_power
from src.ui.style import (
    BUTTON_OFF_TEXT,
    BUTTON_TEXT,
    CARD_PASS_ART,
    CARD_RUN_ART,
    COACH_SLOT,
    MATCH_DANGER,
    MATCH_DIM,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_TEXT,
    RADIUS_5,
    RADIUS_6,
    RADIUS_7,
    RADIUS_12,
    TEXT_11,
    TEXT_16,
    TEXT_27,
    YELLOW,
)

RAISE = 3 * pixel.DOT  # a hovered or focused card sits this much higher, as on the draft
ADDED_FLASH_MS = 1400
CARD_INSET = 7
PRICE_HEIGHT = 27
# The assistant coach slot's frame, around the whole card, and its tab on top.
SLOT_FRAME = 3 * pixel.DOT
SLOT_TAB = (138, 18)
SLOT_LABEL = "ASSISTANT COACH"
PICTURE = 78  # a card's picture, at the left
NARROW_PICTURE = 66
WIDE_BOXES = 42  # a defense's green and red boxes on a shop card
BAND = 20
LINE = 18  # one line of text to the next
DURATION_SIDE = 22  # the hourglass or up arrow on a player upgrade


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


SELL_FIRST = "SELL A COACH FIRST"


def card_price_label(slot: FootballShopSlotState) -> str:
    """The price button's words: the price, PURCHASED, or, on a coach while all 5 spots
    are taken, what to do first."""
    assert slot.card is not None
    if slot.purchased:
        return "PURCHASED"
    if slot.card.coach_upgrade_effect is not None and slot.disabled_reason is not None:
        return SELL_FIRST
    return f"{slot.card.cost} AP"


def price_rect(card: pygame.Rect) -> pygame.Rect:
    """A card's price button (where it sits unraised)."""
    return pygame.Rect(card.left + CARD_INSET, card.bottom - CARD_INSET - PRICE_HEIGHT,
                       card.width - 2 * CARD_INSET, PRICE_HEIGHT)


def slot_frame_rect(card: pygame.Rect) -> pygame.Rect:
    """The assistant coach slot's frame around its card."""
    return card.inflate(2 * SLOT_FRAME, 2 * SLOT_FRAME)


def slot_tab_rect(card: pygame.Rect) -> pygame.Rect:
    """The tab standing on that frame."""
    frame = slot_frame_rect(card)
    return pygame.Rect(frame.left + 4 * pixel.DOT, frame.top - SLOT_TAB[1], *SLOT_TAB)


def body_rect(card: pygame.Rect) -> pygame.Rect:
    """Everything above a card's price button."""
    top = card.top + CARD_INSET
    return pygame.Rect(card.left + CARD_INSET, top, card.width - 2 * CARD_INSET,
                       price_rect(card).top - 5 - top)


def hit_rect(rect: pygame.Rect) -> pygame.Rect:
    """A card's (or price button's) pointer area: where it sits, raised or not, so a
    raised card never drops out from under the pointer."""
    return rect.union(rect.move(0, -RAISE))


def draw_price_button(surface: pygame.Surface, rect: pygame.Rect, label: str, state: str, *,
                      pressed: bool = False) -> None:
    """A price button: orange when it can be bought (``buy``), gray when it unlocks a slot
    (``unlock``), dim when it can't be afforded yet (``off``) or is PURCHASED (``done``). An AP amount
    always follows the whistle."""
    font = plain_font(TEXT_16)
    live = state in ("buy", "unlock")
    face = pixel.button_face(surface, rect, "back" if state == "unlock" else "spend", enabled=live, pressed=pressed and live)
    ink = BUTTON_TEXT if live else MATCH_MUTED if state == "done" else BUTTON_OFF_TEXT
    if label.endswith(" AP"):
        draw_ap_amount(surface, font, label, ink, rect, center=face.center)
    else:
        font = fitting_font(label, face.width - 8, TEXT_16)
        blit_text(surface, font, label, ink, rect, center=(face.centerx, face.centery + 1))


@dataclass
class ShopCardButton(PaintedButton):
    """One shop offer or locked slot: focusable as a whole, bought via ``click_rect``."""

    section: FootballShopSection | None = None
    slot_number: int = 0
    card_id: str | None = None
    purchasable: bool = False
    inspect_key: tuple | None = None
    card_rect: pygame.Rect | None = None


def fit_block(text: str, width: int, max_lines: int, size: int = TEXT_16) -> tuple[pygame.font.Font, tuple[str, ...]]:
    """``text`` at ``size`` when its words fit ``width`` on ``max_lines`` lines, else in
    the narrow font; breaks after a hyphen only when a word is too wide."""
    return _fit_block(text, width, max_lines, (plain_font(size), narrow_font()))


@lru_cache(maxsize=1024)  # keyed by the fonts, so it never hands back one from before a restart
def _fit_block(
    text: str, width: int, max_lines: int, fonts: tuple[pygame.font.Font, ...]
) -> tuple[pygame.font.Font, tuple[str, ...]]:
    for font in fonts:
        if all(font.size(word)[0] <= width for word in text.split()):
            lines = balanced_lines(text, font, width)
            if len(lines) <= max_lines:
                return font, lines
    split = " ".join(word if font.size(word)[0] <= width else word.replace("-", "- ") for word in text.split())
    return font, balanced_lines(split, font, width)


# The two plays a Payday card pays for, whether it is for their defenses, and its color.
_RUNS = (FootballCardFamily.INSIDE_RUN, FootballCardFamily.OUTSIDE_RUN)
_PASSES = (FootballCardFamily.SHORT_PASS, FootballCardFamily.DEEP_PASS)
PAYDAY_ART = {
    FootballPayday.RUN: (_RUNS, False, CARD_RUN_ART),
    FootballPayday.PASS: (_PASSES, False, CARD_PASS_ART),
    FootballPayday.RUN_STOP: (_RUNS, True, CARD_RUN_ART),
    FootballPayday.PASS_STOP: (_PASSES, True, CARD_PASS_ART),
}
BANDS = {"RUN": "RUN", "PASS": "PASS", "DEFENSE": "DEFENSE CALL", "BONUS": "BONUS CARD", "SERVICE": "SERVICE"}
STAT_WORDS = {
    FootballUpgradeStat.POWER: "POWER", FootballUpgradeStat.STAMINA: "STAMINA",
    FootballUpgradeStat.BIG_PLAY: "BIG PLAY",
}


TAG_ROOM = 4  # a Transfer stands this far away from his position tag


def transfer_badge_rect(art: pygame.Rect, position: FootballPosition) -> pygame.Rect:
    """The position tag's place on a Transfer's portrait: the top corner behind the
    player, so it never covers a face or a helmet's star."""
    badge = pygame.Rect(art.left, art.top, plain_font(TEXT_16).size(POSITION_SHORT[position])[0] + 6, 19)
    if faces_left(POSITION_ART[position]):
        badge.right = art.right
    return badge


class ShopCardPaintMixin:
    """Offer-card painters for ``FootballShopView``."""

    def _player_art_painter(self, card: FootballShopCard):
        """The position's pixel player as they are now, or a Transfer offer's own helmet."""
        run_state = self._run_state
        position = (card.transfer.position if card.transfer is not None
                    else card.upgrade.position if card.upgrade is not None else card.sponsor)
        if position is None or run_state is None:
            return None
        appearance = run_state.player_appearances.get(position)
        if appearance is None:
            return None
        if card.transfer is not None:
            wear = Headwear(transfer=card.transfer.tier)
            aside = -TAG_ROOM if faces_left(appearance.asset_key) else TAG_ROOM
            return lambda surface, rect: draw_draft_player(surface, rect.move(aside, 0), appearance, wear=wear)
        elif self._shop is not None:
            wear = worn_by(self._shop.roster.players[position])
        else:
            return None
        return lambda surface, rect: draw_draft_player(surface, rect, appearance, wear=wear)

    def _highlighted(self, button: ShopCardButton, hovered: bool) -> bool:
        """The hovered or keyboard-focused card is the selected one."""
        return hovered or (button.focused and self.inspect.keyboard)

    def _place(self, button: ShopCardButton, lit: bool) -> pygame.Rect:
        """Where to draw a card this frame: raised when it is the selected one, easing up
        and down, or on a wave (``CardMotion``). Its button and price stay put."""
        rise = self.card_motion.rise((button.section, button.slot_number), lit)
        return pygame.Rect(button.card_rect or button.rect).move(0, -rise)

    def _paint_offer(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
                     hovered: bool, pressed: bool) -> None:
        """The frame in the card's rarity color (yellow around it when selected, and
        raised), its face, and its price button."""
        card = slot.card
        assert card is not None
        lit = self._highlighted(button, hovered)
        rect = self._place(button, lit)
        edge = rarity_color(card.rarity)
        if slot.coach_slot:
            self._paint_coach_frame(surface, rect)
        else:
            pixel.shadow(surface, rect)
        if lit:
            pixel.bevel(surface, rect.inflate(4, 4), YELLOW, None)
        pixel.bevel(surface, rect, MATCH_PANEL_DEEP, edge, edge=3)
        body = body_rect(rect)
        if card.transfer is not None:
            self._face_transfer(surface, body, slot)
        elif card.upgrade is not None:
            self._face_player(surface, body, card)
        elif card.sponsor is not None:
            self._face_sponsor(surface, body, card)
        elif card.coach_upgrade_effect is not None:
            self._face_picture(surface, body, card.card_id, coach_card_name(card),
                               coach_card_line(card), "COACH")
        elif card.is_bye_week:
            self._face_picture(surface, body, card.card_id, card.name.upper(), BYE_WEEK_LINE)
        elif card.payday is not None:
            self._face_payday(surface, body, slot)
        else:
            self._face_play(surface, body, slot)
        if slot.purchased:
            draw_alpha_veil(surface, rect.inflate(-6, -6), 110)
        state = "done" if slot.purchased else "buy" if button.purchasable else "off"
        draw_price_button(surface, price_rect(rect), card_price_label(slot), state,
                          pressed=pressed and state == "buy")
        self._paint_added(surface, rect, slot)

    @staticmethod
    def _paint_coach_frame(surface: pygame.Surface, rect: pygame.Rect) -> None:
        """The slot that always offers an assistant coach: a teal frame outside the card's own
        rarity border, with a tab on top. It stays once the coach is bought."""
        frame, tab = slot_frame_rect(rect), slot_tab_rect(rect)
        pixel.shadow(surface, frame)
        pixel.rect(surface, COACH_SLOT, tab.inflate(0, 2 * SLOT_FRAME).move(0, SLOT_FRAME), border_radius=RADIUS_7)
        pixel.bevel(surface, frame, COACH_SLOT)
        pixel.rect(surface, MATCH_INK, rect.inflate(2, 2), border_radius=RADIUS_12)
        blit_text(surface, narrow_font(), SLOT_LABEL, MATCH_INK, tab.inflate(0, 6), center=(tab.centerx, tab.centery + 2))

    # -- faces: ``body`` is the card above its price button ------------------------------

    @staticmethod
    def _centered(surface: pygame.Surface, font, lines, color, box: pygame.Rect, *, top: int | None = None,
                  step: int = LINE) -> None:
        """Lines centered in ``box``, from ``top`` or resting on its bottom."""
        y = box.bottom - step * len(lines) + 1 if top is None else top
        for index, line in enumerate(lines):
            blit_text(surface, font, line, color, box, midtop=(box.centerx, y + index * step))

    def _portrait(self, surface: pygame.Surface, box: pygame.Rect, card: FootballShopCard) -> None:
        pixel.portrait_box(surface, box)
        painter = self._player_art_painter(card)
        if painter is not None:
            painter(surface, box.inflate(-4, -6))

    def _face_picture(self, surface: pygame.Surface, body: pygame.Rect, art: str, name: str, line: EffectLine,
                      tag: str | None = None) -> None:
        """A coach or the Bye Week: the picture, the name beside it, the line under
        them. A long line gets a smaller picture, so it never covers it."""
        font = narrow_font()
        said = effect_layout(line, font, body.width, centered=True)
        side = min(PICTURE, body.height - said.height - 5)
        surface.blit(upgrade_picture(art, side), body.topleft)
        text = pygame.Rect(body.left + side + 6, body.top, body.width - side - 6, side)
        if tag is not None:
            blit_text(surface, font, tag, MATCH_GOLD, text, topleft=(text.left, body.top))
        _font, lines = fit_block(name, text.width, 3, TEXT_11)
        # Under a small picture the name's lines close up, so they stay beside it.
        under, step = (18, 15) if 18 + 15 * (len(lines) - 1) + font.get_height() <= side else (15, 14)
        for index, words in enumerate(lines):
            blit_text(surface, font, words, MATCH_TEXT, text, topleft=(text.left, body.top + under + index * step))
        draw_effect(surface, said, (body.left, body.bottom - said.height))

    def _face_player(self, surface: pygame.Surface, body: pygame.Rect, card: FootballShopCard) -> None:
        """One player's stat upgrade: who, how much, of what, and for how long."""
        upgrade = card.upgrade
        assert upgrade is not None
        art = pygame.Rect(body.left, body.top, NARROW_PICTURE, body.height)
        self._portrait(surface, art, card)
        text = pygame.Rect(art.right + 6, body.top, body.right - art.right - 6, body.height)
        # One size for every position: the longest name's.
        names = {position: label.upper() for position, label in _POSITION_LABELS.items()}
        name = names[upgrade.position]
        font = plain_font(TEXT_16)
        if max(font.size(label)[0] for label in names.values()) > text.width:
            font = narrow_font()
        blit_text(surface, font, name, MATCH_TEXT, text,
                  midtop=(text.centerx, text.top + 2))
        value = player_upgrade_effect(upgrade)[1]
        blit_text(surface, fitting_font(value, text.width, TEXT_27, TEXT_16), value, MATCH_GOOD, text,
                  center=(text.centerx, text.top + 46))
        blit_text(surface, narrow_font(), STAT_WORDS[upgrade.stat], MATCH_TEXT, text,
                  midtop=(text.centerx, text.bottom - 2 * LINE))
        draw_duration(surface, upgrade.duration, narrow_font(), body, side=DURATION_SIDE,
                      midbottom=(text.centerx, text.bottom + 1))

    def _face_sponsor(self, surface: pygame.Surface, body: pygame.Rect, card: FootballShopCard) -> None:
        assert card.sponsor is not None
        art = pygame.Rect(body.left, body.top, PICTURE, body.height)
        self._portrait(surface, art, card)
        draw_gold_disc(surface, (art.right - 13, art.top + 13), 11, f"+{SPONSOR_AP}")
        text = pygame.Rect(art.right + 6, body.top, body.right - art.right - 6, body.height)
        name = _POSITION_LABELS[card.sponsor].upper()
        blit_text(surface, fitting_font(name, text.width, TEXT_16), name, MATCH_TEXT, text,
                  midtop=(text.centerx, text.top + 2))
        font = narrow_font()
        blit_text(surface, font, "SPONSOR", MATCH_GOLD, text, midtop=(text.centerx, text.top + 23))
        layout = fit_effect(sponsor_line(), text.width, body.height - 46, (TEXT_27, TEXT_16), under=True, centered=True)
        draw_effect(surface, layout, (text.left, text.bottom - layout.height))

    def _face_transfer(self, surface: pygame.Surface, body: pygame.Rect, slot: FootballShopSlotState) -> None:
        """The player in the Transfer helmet, the name (or both perks of a Very Rare one), the rolled stats (colored against
        the current player), and who leaves."""
        card, shop = slot.card, self._shop
        transfer = card.transfer
        assert transfer is not None and shop is not None
        signed = transfer_signed(shop, card, slot.purchased)
        incoming = shop.transfer_player(card)
        # Once signed the player has joined: never describe them as leaving.
        note, ink = ((SIGNED_TEXT, MATCH_GOLD) if signed
                     else (leaves_strip(shop.transfer_loss(transfer.position)), MATCH_DANGER))
        font = narrow_font()
        notes = balanced_lines(note, font, body.width)
        for index, line in enumerate(notes):
            blit_text(surface, font, line, ink, body,
                      midbottom=(body.centerx, body.bottom - 15 * (len(notes) - 1 - index)))
        art = pygame.Rect(body.left, body.top, PICTURE, body.height - 15 * len(notes) - 4)
        self._portrait(surface, art, card)
        draw_transfer_ribbon(surface, art, transfer.tier)
        text = pygame.Rect(art.right + 5, body.top, body.right - art.right - 5, art.height)
        stats = 3 * 15 if incoming is not None else 0
        name = (card.name if incoming is None else incoming.name if len(incoming.perks) == 1
                else perk_names(incoming)).upper()
        _font, lines = fit_block(name, text.width, 3, TEXT_11)
        step = 15 if len(lines) > 1 else LINE
        for index, line in enumerate(lines):
            blit_text(surface, font, line, MATCH_TEXT, text, topleft=(text.left, text.top - 1 + index * step))
        code = POSITION_SHORT[transfer.position]
        badge = transfer_badge_rect(art, transfer.position)
        pixel.rect(surface, MATCH_INK, badge)
        blit_text(surface, plain_font(TEXT_16), code, MATCH_TEXT, badge, center=(badge.centerx, badge.centery + 1))
        if incoming is None:
            return
        current = shop.roster.players[transfer.position]
        rows = (
            ("power", format_power(incoming.power), current.power, incoming.power),
            ("big_play", f"{incoming.big_play * 100:.0f}%", current.big_play, incoming.big_play),
            ("stamina", f"{incoming.stamina * 100:.0f}%", current.stamina, incoming.stamina),
        )
        # Two columns under a three-line name, else one stat per line.
        room = text.bottom - (text.top + len(lines) * step)
        columns = 1 if room >= stats else 2
        for index, (stat, value, before, after) in enumerate(rows):
            color = MATCH_TEXT if signed else stat_arrow(before, after)
            x = text.left + (index % columns) * (text.width // 2)
            y = text.bottom - 7 - 15 * ((len(rows) - 1) // columns - index // columns)
            draw_stat_value(surface, stat, value, text.inflate(0, 6), size=TEXT_11, icon_height=12,
                            color=color, midleft=(x, y))

    @staticmethod
    def _band(surface: pygame.Surface, body: pygame.Rect, label: str, color) -> tuple[pygame.Rect, pygame.Rect]:
        """A playbook card's band and picture box; returns (picture, the text's room)."""
        band = pygame.Rect(body.left, body.top, body.width, BAND)
        pixel.rect(surface, color, band, border_radius=RADIUS_6)
        blit_text(surface, narrow_font(), label, MATCH_TEXT, band, center=(band.centerx, band.centery + 1))
        top = band.bottom + 4
        art = pygame.Rect(body.left, top, PICTURE, body.bottom - top)
        pixel.rect(surface, color, art, border_radius=RADIUS_7)
        return art, pygame.Rect(art.right + 5, top, body.right - art.right - 5, art.height)

    def _face_payday(self, surface: pygame.Surface, body: pygame.Rect, slot: FootballShopSlotState) -> None:
        card, shop = slot.card, self._shop
        assert card.payday is not None and shop is not None
        plays, defense, color = PAYDAY_ART[card.payday]
        art, text = self._band(surface, body, "PAYDAY", color)
        surface.blit(symbols_picture(plays, defense, art.size), art)
        draw_gold_disc(surface, (art.right - 15, art.bottom - 15), 14, "AP")
        font, lines = fit_block(card.name.upper(), text.width, 3, TEXT_11)
        self._centered(surface, font, lines, MATCH_TEXT, text, top=text.top)
        line = "PAID" if slot.purchased else f"Pays {shop.payday_payout(card)} AP"
        blit_text(surface, narrow_font(), line, MATCH_GOLD, text, midbottom=(text.centerx, text.bottom))

    def _face_play(self, surface: pygame.Surface, body: pygame.Rect, slot: FootballShopSlotState) -> None:
        """A play, defense call, bonus card, or service."""
        card = slot.card
        definition = None if card.is_card_pick else (card.bonus_card or card.football_card)
        line = None
        if slot.disabled_reason is not None:
            line = "ALL UPGRADED" if card.card_upgrade is not None else "DECKS AT MINIMUM"
        appearances = self._run_state.player_appearances if self._run_state is not None else {}
        looks = team_looks(self._shop.roster.players, appearances)
        face = shop_face(definition, line, card.card_upgrade, looks=looks)
        art, text = self._band(surface, body, BANDS[face.kind], face.art)
        if face.variants:  # they get a row of their own, off the player
            pixel.rect(surface, MATCH_PANEL_DEEP, art)
            art.height -= SIDE + 5
        self._play_picture(surface, art, face)
        if face.kind == "DEFENSE":  # the name over its two boxes; the tag says who leads it
            boxes = pygame.Rect(text.left, text.bottom - WIDE_BOXES, text.width, WIDE_BOXES)
            draw_matchup_boxes(surface, boxes, face.picture)
            font, lines, step = fit_title(face.name, text.width)
            self._centered(surface, font, lines, MATCH_TEXT, text,
                           top=text.top + (boxes.top - text.top - step * len(lines)) // 2, step=step)
        else:
            facts = self._facts(face, text.width)
            font, lines = fit_block(face.name, text.width, 2 if len(facts) > 1 else 3)
            self._centered(surface, font, lines, MATCH_TEXT, text, top=text.top)
            self._centered(surface, narrow_font(), facts, MATCH_MUTED, text)
        if face.variants:
            draw_variant_row(surface, face.variants, (art.left + 1, art.bottom + 5), side=SIDE,
                             room=art.width - 6, lit=True)

    @staticmethod
    def _play_picture(surface: pygame.Surface, art: pygame.Rect, face: CardFace) -> None:
        if isinstance(face.picture, FootballCardUpgrade):
            image = big_symbol(UPGRADE_SYMBOLS[face.picture], 3)
        elif face.kind in ("BONUS", "SERVICE"):
            image = bonus_picture(face.picture, art.width - 6, art.height - 6)
        else:
            draw_lead_picture(surface, art, face, WIDE_TAG)
            return
        surface.blit(image, image.get_rect(center=art.center))

    @staticmethod
    def _facts(face: CardFace, width: int) -> tuple[str, ...]:
        """The lines at the bottom: who plays and what it does."""
        font = narrow_font()
        if face.lead is not None:
            return card_facts(face)
        return tuple(line for text in face.short for line in balanced_lines(text, font, width))

    def _paint_added(self, surface: pygame.Surface, rect: pygame.Rect, slot: FootballShopSlotState) -> None:
        """A bought playbook card's ADDED TO PLAYBOOK ribbon, for a moment."""
        if self._added is None or slot.section is not FootballShopSection.PLAYBOOK:
            return
        slot_number, card_id, since = self._added
        if self.clock() - since > ADDED_FLASH_MS:
            self._added = None
            return
        frame_clock.wake_at(since + ADDED_FLASH_MS + 1)  # the ribbon goes then
        if slot_number != slot.slot_number or slot.card.card_id != card_id or not slot.purchased:
            return
        font = plain_font(TEXT_11)
        ribbon = pygame.Rect(0, 0, font.size("ADDED TO PLAYBOOK")[0] + 16, 20)
        ribbon.midtop = (rect.centerx, rect.top - 9)
        pixel.rect(surface, MATCH_INK, ribbon.inflate(2, 2), border_radius=RADIUS_6)
        pixel.rect(surface, MATCH_GOOD, ribbon, border_radius=RADIUS_5)
        blit_text(surface, font, "ADDED TO PLAYBOOK", MATCH_INK, ribbon.inflate(2, 2), center=ribbon.center)

    def _paint_locked(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState,
                      shop: FootballShopState, hovered: bool, pressed: bool) -> None:
        """The lock, SLOT N, and its unlock price, or which slot comes first."""
        lit = button.enabled and self._highlighted(button, hovered)
        rect = self._place(button, lit)
        if lit:
            pixel.bevel(surface, rect.inflate(4, 4), YELLOW, None)
        pixel.bevel(surface, rect, MATCH_PANEL_DEEP)
        draw_lock(surface, (rect.centerx, rect.top + 36), 18, MATCH_MUTED if slot.can_unlock else MATCH_DIM)
        blit_text(surface, plain_font(TEXT_16), f"SLOT {slot.slot_number}", MATCH_MUTED, rect,
                  center=(rect.centerx, rect.top + 67))
        price = price_rect(rect)
        reason = short_unlock_reason(slot, shop.remaining_ap)
        first = reason is not None and reason.startswith("UNLOCK SLOT")
        if reason is not None:
            y = price.centery if first or slot.unlock_cost is None else rect.top + 94
            blit_text(surface, narrow_font(), reason, MATCH_MUTED, rect, center=(rect.centerx, y))
        if slot.unlock_cost is not None and not first:
            draw_price_button(surface, price, f"{slot.unlock_cost} AP", "unlock" if button.enabled else "off",
                              pressed=pressed and button.enabled)

    def _paint_empty(self, surface: pygame.Surface, button: ShopCardButton, slot: FootballShopSlotState) -> None:
        rect = self._place(button, False)
        pixel.bevel(surface, rect, MATCH_PANEL_DEEP)
        blit_text(surface, plain_font(TEXT_16), "NO OFFER", MATCH_MUTED, rect,
                  center=(rect.centerx, rect.centery - 12))
        blit_text(surface, narrow_font(), "Next Day brings new ones", MATCH_MUTED, rect,
                  center=(rect.centerx, rect.centery + 12))
