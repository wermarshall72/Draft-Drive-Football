"""The hover boxes of a card (plan step 22J): one for the card and one for each of its
variants, with the variant's symbol, its name with any count, and one plain sentence.

The same boxes open for a card in the hand, the active call slot, the shop, the
Playbook, and the pile popups. They stand beside the card, never over it, and stay
inside the window; when one column would be too tall the variants take a second one.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from functools import lru_cache

import pygame

from src.engine.football_card_effects import COPIES_CAP, COPIES_PER_YARD, owned_play_copies
from src.engine.football_card_upgrades import CARD_UPGRADE_NAMES
from src.engine.football_coaches import coaches_for_assignment
from src.engine.football_decks import (
    FootballBonusCardDefinition,
    FootballPlayDefinition,
    FootballSchemeDefinition,
)
from src.engine.football_enums import (
    FootballCardEffect,
    FootballCardFamily,
    FootballCardUpgrade,
    FootballPlayerPerkKind,
    FootballPosition,
)
from src.engine.football_estimates import calculate_standardized_play_estimate
from src.engine.football_player_catalog import player_perks
from src.engine.football_roster import FootballPlayer, FootballRoster
from src.engine.football_shop_models import FootballPayday, FootballShopCard, FootballShopState
from src.ui import pixel
from src.ui.football_card_faces import CardDefinition, position_code
from src.ui.football_card_variants import BIG_SIDE, Variant, big_symbol
from src.ui.football_coach_upgrade_details import call_big_plays
from src.ui.football_head_coaches import coach_sentence
from src.ui.football_player_perks import perk_sentence
from src.ui.football_ui_kit import blit_text, fit_wrapped, plain_font, rarity_color, rarity_label
from src.ui.play_symbols import card_symbol
from src.ui.surfaces import blit_shrunk
from src.ui.style import (
    MATCH_FOCUS,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_TEXT,
    TEXT_13,
    TEXT_16,
)
from src.ui.text import wrap_without_orphan

BOX_WIDTH = 280
BOX_PAD = 8
PLAY_SIDE = 30  # a play's symbol, at its box's top right
BOX_GAP = 4  # between boxes
CARD_GAP = 10  # between the card and its boxes
LINE_STEP = 14  # narrow-font lines (its capitals are 10 pixels tall)
TITLE_STEP = 18
WINDOW_MARGIN = 6
TALL_BOX = 228  # the hand's rows: a taller card box gives its coach a box of their own

TEXT, QUIET, GOLD, GREEN = "text", "quiet", "gold", "green"
_TONES = {TEXT: MATCH_TEXT, QUIET: MATCH_MUTED, GOLD: MATCH_FOCUS, GREEN: MATCH_GOOD}
ON_NOW, OFF_NOW = "On for this play", "Off for this play"


@dataclass(frozen=True)
class CardBox:
    """One box: a title, its lines as (text, tone), and a variant's symbol."""

    title: str
    lines: tuple[tuple[str, str], ...]
    symbol: str | None = None
    active: bool = False  # the variant applies on this snap (or it is a coach's box): a gold title
    rarity: object | None = None  # the card's, named under its title
    play: tuple[FootballCardFamily, bool] | None = None  # a play's symbol, or (True) a defense's shield

    @property
    def text(self) -> str:
        return " ".join((self.title, *(line for line, _tone in self.lines)))


def variant_boxes(variants: tuple[Variant, ...]) -> tuple[CardBox, ...]:
    return tuple(CardBox(variant.title, (
        (variant.sentence, TEXT), *(((variant.now, GREEN if variant.active else QUIET),) if variant.now else ()),
    ), variant.symbol, variant.active)
                 for variant in variants)


def perk_lines(
    lead: FootballPlayer | None, on: Collection[FootballPlayerPerkKind] | None = None,
) -> tuple[tuple[str, str], ...]:
    """The lead's perks: each one's name and sentence. ``on`` (a play you could run now)
    also says whether it is on; Iron Man changes no play, so he only has his sentence. A
    defense call never says more than what the perk does."""
    lines: list[tuple[str, str]] = []
    for perk in player_perks(lead) if lead is not None else ():
        lines += [(perk.name.upper(), GOLD), (perk_sentence(perk), TEXT)]
        if on is not None and perk.offense and perk.kind is not FootballPlayerPerkKind.IRON_MAN:
            lines.append((ON_NOW, GREEN) if perk.kind in on else (OFF_NOW, QUIET))
    return tuple(lines)


def coach_lines(
    definition: CardDefinition, roster: FootballRoster, on: bool | None = None,
) -> tuple[tuple[str, str], ...]:
    """The human's own head coach for a card's side, as ``perk_lines`` tells a perk: name,
    sentence, and ``on`` for a card that could be used now. None for a bonus card."""
    if isinstance(definition, FootballBonusCardDefinition):
        return ()
    coach = coaches_for_assignment(roster.coach_assignment)[
        0 if isinstance(definition, FootballPlayDefinition) else 1]
    if coach is None:
        return ()
    lines = ((f"{coach.name.upper()} COACH", GOLD), (coach_sentence(coach), TEXT))
    return lines if on is None else (*lines, (ON_NOW, GREEN) if on else (OFF_NOW, QUIET))


def lead_of(
    definition: CardDefinition, players: Mapping[FootballPosition, FootballPlayer],
) -> FootballPlayer | None:
    """The human's player who leads a card; None for a bonus card."""
    return players.get(getattr(definition, "lead", None))


def card_boxes(
    definition: CardDefinition, variants: tuple[Variant, ...] = (), *, rarity: object | None = None,
    estimate: tuple[str, ...] = (), extra: tuple[str, ...] = (),
    perks: tuple[tuple[str, str], ...] = (), coach: tuple[tuple[str, str], ...] = (),
    lead: FootballPlayer | None = None, staff: tuple[tuple[str, str], ...] = (),
    big_plays: tuple[float, float] | None = None,
) -> tuple[CardBox, ...]:
    """The card's box, then one per variant. ``estimate`` is the live estimate's lines
    (the last one says the rival's call is secret) in place of the card's standard
    yards and clock; ``extra`` lines follow in the quiet color ("Copy 1 of 2").
    ``perks`` are the lead's (``perk_lines``) and ``coach`` the head coach's
    (``coach_lines``), told after them, or in a box of their own when the card's would be
    too tall for the hand's rows. ``lead`` is the human's player: a defense card says their
    Big Play, or ``big_plays`` when assistant coaches add to it (on runs, on passes).
    ``staff`` is a box for the assistant coaches that work on the card."""

    def card_box(told: tuple[tuple[str, str], ...]) -> CardBox:
        lines = [(definition.description, TEXT)]
        if not isinstance(definition, FootballBonusCardDefinition):
            code = position_code(definition.lead)
            if isinstance(definition, FootballPlayDefinition):
                lines.insert(0, (f"{definition.football_name}, led by your {code}", TEXT))
                lines += told
                if estimate:
                    lines += [(line, TEXT) for line in estimate[:-1]]
                    lines.append((estimate[-1], QUIET))
                else:
                    yards = calculate_standardized_play_estimate(definition.action).expected_yards
                    lines.append((f"About {yards:.1f} yards, {definition.clock_seconds} seconds", TEXT))
            else:
                big_play = f" · Big Play {lead.big_play * 100:.0f}%" if lead is not None else ""
                if big_plays is not None and big_plays[0] == big_plays[1]:
                    big_play = f" · Big Play {big_plays[0]:.0%}"
                elif big_plays is not None:
                    big_play = ""
                    lines.insert(0, (f"Big Play {big_plays[0]:.0%} on runs, {big_plays[1]:.0%} on passes", TEXT))
                lines.insert(0, (f"Led by your {code}{big_play}", TEXT))
                lines += told
        lines += [(line, QUIET) for line in extra]
        play = None if isinstance(definition, FootballBonusCardDefinition) else (
            definition.family, isinstance(definition, FootballSchemeDefinition))
        return CardBox(definition.name.upper(), tuple(lines), rarity=rarity, play=play)

    boxes = (card_box(perks + coach),)
    if coach and _layout(boxes[0])[3] > TALL_BOX:
        boxes = (card_box(perks), CardBox(coach[0][0], coach[1:], active=True))
    if staff:
        boxes = (*boxes, CardBox("ASSISTANT COACHES", staff, active=True))
    return (*boxes, *variant_boxes(variants))


def shop_facts(definition: CardDefinition, shop: FootballShopState, *extra: str, offered: bool = False) -> dict:
    """What a shop or Playbook card's boxes add from the human's own team: a call's Big Play
    with their assistant coaches, and what a Copies card is worth with their deck (an
    ``offered`` one counts itself)."""
    if isinstance(definition, FootballSchemeDefinition):
        upgrades = tuple(card.coach_upgrade_effect for card in shop.owned_coach_upgrades
                         if card.coach_upgrade_effect is not None)
        return {"big_plays": call_big_plays(shop.roster.players[definition.lead], upgrades), "extra": extra}
    if isinstance(definition, FootballPlayDefinition) and definition.effect is FootballCardEffect.COPIES:
        count = owned_play_copies(shop.offensive_deck, definition.family) + offered
        yards = min(COPIES_CAP, count // COPIES_PER_YARD)
        plural = "" if count == 1 else "es" if definition.family.label.endswith("s") else "s"
        worth = f"+{yards:g} yard{'' if yards == 1 else 's'}" if yards else (
            f"{COPIES_PER_YARD - count} more for +1 yard")
        extra = (f"{'With it you' if offered else 'You'} own {count} {definition.family.label}{plural}: {worth}.",
                 *extra)
    return {"extra": extra}


def service_boxes(name: str, description: str, upgrade: FootballCardUpgrade | None, *, rarity: object,
                  reason: str | None = None) -> tuple[CardBox, ...]:
    """Remove One Card, or a card upgrade: both pick one owned copy."""
    if upgrade is not None:
        how = ("Buy it to open your Playbook, then pick the exact copy to upgrade "
               "(any play or defense call). AP is spent when you pick; cancel to keep it.")
        name = CARD_UPGRADE_NAMES[upgrade]
    else:
        how = ("Pay to open your Playbook, then pick the exact copy to remove. "
               "Each deck keeps at least 4 cards.")
    lines = [(description, TEXT), (how, QUIET)]
    if reason:
        lines.append((reason, GOLD))
    return (CardBox(name.upper(), tuple(lines), rarity=rarity),)


PAYDAY_WORDS = {
    FootballPayday.RUN: "run plays", FootballPayday.PASS: "pass plays",
    FootballPayday.RUN_STOP: "calls that stop a run", FootballPayday.PASS_STOP: "calls that stop a pass",
}


def payday_boxes(card: FootballShopCard, shop: FootballShopState, *, bought: bool = False) -> tuple[CardBox, ...]:
    """A Payday card: its rule and what it pays for the decks as they are."""
    assert card.payday is not None
    lines = [(card.description, TEXT)]
    if not bought:
        lines.append((f"Pays {shop.payday_payout(card)} AP now, for your {PAYDAY_WORDS[card.payday]}.", GOLD))
    lines.append((f"You need {card.cost} AP on hand. Each Payday shows up once per shop.", QUIET))
    return (CardBox(card.name.upper(), tuple(lines), rarity=card.rarity),)


# -- drawing --------------------------------------------------------------------------


@lru_cache(maxsize=256)
def _layout(box: CardBox) -> tuple[pygame.font.Font, tuple[str, ...], tuple[tuple[str, str], ...], int]:
    """(title font, title lines, (line, tone) rows, height) of a box."""
    width = BOX_WIDTH - 2 * BOX_PAD - (BIG_SIDE + 8 if box.symbol else 0)
    title_font, title = fit_wrapped(box.title, width - (PLAY_SIDE + 4 if box.play else 0), (TEXT_16, TEXT_13), 2)
    font = plain_font(TEXT_13, False)
    rows = tuple((line, tone) for text, tone in box.lines for line in wrap_without_orphan(text, font, width))
    height = (len(title) * TITLE_STEP + (LINE_STEP if box.rarity is not None else 0)
              + len(rows) * LINE_STEP + 4)
    return title_font, tuple(title), rows, max(height, BIG_SIDE if box.symbol else 0) + 2 * BOX_PAD


def place_boxes(
    boxes: tuple[CardBox, ...], anchor: pygame.Rect, window: pygame.Rect, *,
    area: pygame.Rect | None = None,
) -> tuple[pygame.Rect, ...]:
    """Where each box goes: a column beside ``anchor`` (to the right when it fits, else
    the left), or two when one is taller than ``area``. The columns keep inside
    ``area``'s height when they can (the hand's rows, so the outcome strip stays
    clear) and inside ``window`` always."""
    room = window.inflate(-2 * WINDOW_MARGIN, -2 * WINDOW_MARGIN)
    area = room if area is None else area.clip(room)
    heights = [_layout(box)[3] for box in boxes]

    def column_height(rows: list[int]) -> int:
        return sum(rows) + BOX_GAP * (len(rows) - 1)

    def side(columns: int) -> int | None:
        """1 to the right of the card, -1 to the left, None when neither has room."""
        width = columns * BOX_WIDTH + (columns - 1) * BOX_GAP + CARD_GAP
        if anchor.right + width <= room.right:
            return 1
        return -1 if anchor.left - width >= room.left else None

    groups = [list(range(len(boxes)))]
    if len(boxes) > 1 and column_height(heights) > area.height and side(2) is not None:
        groups = [[0], list(range(1, len(boxes)))]
    direction = side(len(groups)) or (1 if room.right - anchor.right >= anchor.left - room.left else -1)
    rects: list[pygame.Rect] = []
    for column, group in enumerate(groups):
        height = column_height([heights[index] for index in group])
        limits = area if height <= area.height else room
        top = max(limits.top, min(anchor.top, limits.bottom - height))
        offset = CARD_GAP + column * (BOX_WIDTH + BOX_GAP)
        left = anchor.right + offset if direction > 0 else anchor.left - offset - BOX_WIDTH
        for index in group:
            rects.append(pygame.Rect(left, top, BOX_WIDTH, heights[index]))
            top += heights[index] + BOX_GAP
    return tuple(rects)


def draw_card_boxes(
    surface: pygame.Surface, boxes: tuple[CardBox, ...], anchor: pygame.Rect, *,
    area: pygame.Rect | None = None,
) -> tuple[pygame.Rect, ...]:
    """Draw ``boxes`` beside the card at ``anchor``; they never take clicks."""
    rects = place_boxes(boxes, anchor, surface.get_rect(), area=area)
    font = plain_font(TEXT_13, False)
    for box, rect in zip(boxes, rects):
        title_font, title, rows, _height = _layout(box)
        pixel.small_panel(surface, rect, MATCH_PANEL_DEEP, MATCH_PANEL_EDGE)
        x, y = rect.left + BOX_PAD, rect.top + BOX_PAD
        if box.symbol is not None:
            symbol = big_symbol(box.symbol)
            surface.blit(symbol, (x, rect.centery - symbol.get_height() // 2))
            x += BIG_SIDE + 8
        if box.play is not None:
            symbol = card_symbol(*box.play, PLAY_SIDE)
            blit_shrunk(surface, symbol, symbol.get_rect(topright=(rect.right - BOX_PAD, rect.top + BOX_PAD - 2)))
        inside = pygame.Rect(x - 1, rect.top, rect.right - BOX_PAD - x + 2, rect.height)
        for line in title:
            blit_text(surface, title_font, line, MATCH_GOLD if box.active else MATCH_TEXT, inside,
                      topleft=(x, y - 1))
            y += TITLE_STEP
        if box.rarity is not None:
            blit_text(surface, font, rarity_label(box.rarity), rarity_color(box.rarity), inside,
                      topleft=(x, y - 2))
            y += LINE_STEP
        for line, tone in rows:
            blit_text(surface, font, line, _TONES[tone], inside, topleft=(x, y - 1))
            y += LINE_STEP
    return rects


__all__ = ["CardBox", "card_boxes", "coach_lines", "draw_card_boxes", "lead_of", "payday_boxes", "perk_lines", "place_boxes", "service_boxes", "variant_boxes"]
