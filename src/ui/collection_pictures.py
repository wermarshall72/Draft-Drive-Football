"""The Collection's pictures, all from art the game already has: the real card faces, the
round symbols, players, coaches, and shop pictures, as grid tiles and large in the
details panel."""

from __future__ import annotations

from dataclasses import dataclass, replace

import pygame

from src.engine.football_appearance import POSITION_ART, FootballPlayerAppearance
from src.engine.football_coaches import FootballCoachProfile
from src.engine.football_decks import FootballPlayDefinition, FootballSchemeDefinition
from src.engine.football_enums import FootballCardEffect, FootballPosition
from src.engine.football_player_catalog import OFFENSIVE_POSITIONS, PLAYER_PERKS, FootballPlayerPerk
from src.engine.football_shop_models import SPONSOR_AP, FootballShopCard, FootballUpgradeStat
from src.ui import pixel
from src.ui.coach_art import draw_coach_portrait
from src.ui.coach_upgrade_art import upgrade_picture
from src.ui.collection_items import CollectionItem, Owned
from src.ui.football_card_faces import WIDE_TAG, draw_card_face, draw_lead_picture, shop_face
from src.ui.football_card_variants import EFFECT_SYMBOLS, SIDE, big_symbol, symbol_image
from src.ui.football_lead_scene import own_look, symbols_picture
from src.ui.football_shop_card_paint import PAYDAY_ART, STAT_WORDS
from src.ui.football_ui_kit import (
    balanced_lines,
    blit_text,
    draw_ap_amount,
    draw_gold_disc,
    fitting_font,
    narrow_font,
    plain_font,
    rarity_color,
)
from src.ui.player_art import Headwear, player_head
from src.ui.stat_icons import stat_icon
from src.ui.style import (
    COLLECTION_HOVER,
    COLLECTION_TILE_EDGE,
    GOLD_DISC,
    INK,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_MUTED,
    MATCH_TEXT,
    PANEL_EDGE,
    PANEL_LO,
    RADIUS_7,
    RADIUS_12,
    SKIN_TONES,
    STROKE_3,
    TEXT_16,
    YELLOW,
)
from src.ui.surfaces import blit_shrunk
from src.ui.theme import Theme
from src.ui.upgrade_symbols import draw_duration, duration_symbol

MARK_RADIUS = 11
LINE = 17
_SIDES = {offense: [p for p in FootballPosition if (p in OFFENSIVE_POSITIONS) is offense] for offense in (True, False)}


@dataclass(frozen=True)
class TileState:
    chosen: bool = False
    hovered: bool = False
    owned: Owned | None = None


def _edge(item: CollectionItem) -> pygame.Color:
    """The rarity's color; a quiet outline for what has none (head coaches, drafted
    players) or has all four (player upgrades)."""
    return PANEL_EDGE if item.rarity is None else rarity_color(item.rarity)


def _frame(surface: pygame.Surface, rect: pygame.Rect, edge, chosen: bool) -> pygame.Rect:
    """A tile framed like a card: its rarity, or yellow with the rarity just inside."""
    pixel.shadow(surface, rect)
    pixel.bevel(surface, rect, PANEL_LO, YELLOW if chosen else edge, edge=COLLECTION_TILE_EDGE)
    inner = rect.inflate(-2 * COLLECTION_TILE_EDGE, -2 * COLLECTION_TILE_EDGE)
    if chosen:
        pixel.rect(surface, edge, inner, pixel.DOT, border_radius=RADIUS_7)
    return inner


def draw_owned_mark(surface: pygame.Surface, tile: pygame.Rect, owned: Owned) -> None:
    """The gold disc on the corner of a tile you have: how many, or a check mark."""
    center = (tile.right - 3, tile.top + 3)
    if owned.mark:
        draw_gold_disc(surface, center, MARK_RADIUS, owned.mark)
        return
    pygame.draw.circle(surface, INK, center, MARK_RADIUS + 2)
    pygame.draw.circle(surface, GOLD_DISC, center, MARK_RADIUS)
    x, y = center
    pygame.draw.lines(surface, INK, False, ((x - 5, y), (x - 1, y + 4), (x + 5, y - 4)), STROKE_3)


def _centered(surface: pygame.Surface, text: str, color, box: pygame.Rect, top: int) -> int:
    """Narrow lines centered in ``box`` from ``top``; returns where they end."""
    font = narrow_font()
    for line in balanced_lines(text, font, box.width):
        blit_text(surface, font, line, color, box, midtop=(box.centerx, top))
        top += LINE
    return top


def _lines_height(text: str, width: int) -> int:
    return LINE * len(balanced_lines(text, narrow_font(), width))


def _fitting_icon(stat: FootballUpgradeStat, width: int, height: int) -> pygame.Surface:
    """The stat's icon as tall as fits; the battery is much wider than it is tall."""
    icon = stat_icon(stat.value, height)
    return icon if icon.get_width() <= width else stat_icon(stat.value, height * width // icon.get_width())


class CollectionArt:
    """Draws one item as a tile or as the panel's large picture, in the user's colors."""

    def __init__(self, theme: Theme) -> None:
        self.theme = theme

    # -- tiles --------------------------------------------------------------------------

    def tile(self, surface: pygame.Surface, rect: pygame.Rect, item: CollectionItem, look: TileState,
             index: int = 0) -> None:
        """``index`` is the item's place in its group (it varies the players' skin tones)."""
        subject = item.subject
        if look.hovered and not look.chosen:
            pixel.rect(surface, COLLECTION_HOVER, rect.inflate(6, 6), pixel.DOT, border_radius=RADIUS_12)
        if isinstance(subject, FootballCardEffect):
            self._effect_tile(surface, rect, item, look.chosen)
        elif isinstance(subject, FootballPlayerPerk):
            self._player_tile(surface, rect, item, look.chosen, index)
        elif isinstance(subject, FootballCoachProfile):
            inner = _frame(surface, rect, _edge(item), look.chosen)
            draw_coach_portrait(surface, inner.inflate(-2, -4), subject.coach_id, self.theme.primary)
        elif isinstance(subject, FootballUpgradeStat):
            self._upgrade_tile(surface, rect, item, look.chosen)
        elif isinstance(subject, FootballShopCard) and subject.coach_upgrade_effect is not None:
            inner = _frame(surface, rect, _edge(item), look.chosen)
            side = min(inner.width, inner.height) - 4
            image = upgrade_picture(subject.card_id, side)
            surface.blit(image, image.get_rect(center=inner.center))
        elif isinstance(subject, FootballShopCard) and subject.sponsor is not None:
            self._sponsor_tile(surface, rect, item, look.chosen)
        else:
            self._card(surface, rect, item, look.chosen, index)
        if look.owned is not None:
            draw_owned_mark(surface, rect, look.owned)

    def _card(self, surface: pygame.Surface, rect: pygame.Rect, item: CollectionItem, chosen: bool,
              index: int = 0) -> None:
        """A play, defense call, bonus card, service, Payday card, or the Bye Week."""
        subject = item.subject
        if isinstance(subject, (FootballPlayDefinition, FootballSchemeDefinition)):
            # The tile stands for all four leads: a different one on each, and no position.
            lead = item.leads[index % len(item.leads)]
            face = shop_face(lead, looks=self._looks())
            draw_card_face(surface, rect, replace(face, lead=replace(face.lead, code=""), yards=None, clock=None),
                           edge=_edge(item), selected=chosen)
            return
        assert isinstance(subject, FootballShopCard)
        if subject.payday is not None or subject.is_bye_week:
            self._named_picture(surface, rect, item, chosen)
            return
        definition = None if subject.is_card_pick else subject.bonus_card
        draw_card_face(surface, rect, shop_face(definition, service=subject.card_upgrade),
                       edge=_edge(item), selected=chosen)

    def _named_picture(self, surface: pygame.Surface, rect: pygame.Rect, item: CollectionItem,
                       chosen: bool) -> None:
        """A shop card with no face of its own: its shop picture over its name."""
        inner = _frame(surface, rect, _edge(item), chosen).inflate(-6, -6)
        name = item.name.upper()
        box = pygame.Rect(inner.left, inner.top, inner.width,
                          inner.height - _lines_height(name, inner.width) - 4)
        card = item.subject
        if card.payday is None:
            image = upgrade_picture(card.card_id, min(box.size))
            surface.blit(image, image.get_rect(center=box.center))
        else:
            plays, defense, _color = PAYDAY_ART[card.payday]
            surface.blit(symbols_picture(plays, defense, box.size), box)
            draw_gold_disc(surface, (box.right - 17, box.bottom - 17), 14, "AP")
        _centered(surface, name, MATCH_TEXT, inner, box.bottom + 3)

    def _effect_tile(self, surface: pygame.Surface, rect: pygame.Rect, item: CollectionItem,
                     chosen: bool) -> None:
        """A special version: its symbol, its name, and a sword (plays) or shield (calls)."""
        inner = _frame(surface, rect, _edge(item), chosen)
        effect = item.subject
        symbol = symbol_image(EFFECT_SYMBOLS[effect])
        surface.blit(symbol, symbol.get_rect(midleft=(inner.left + 5, inner.centery)))
        side = pixel.draw_icon(surface, "shield" if effect.defensive else "sword",
                               midright=(inner.right - 7, inner.centery))
        room = pygame.Rect(inner.left + SIDE + 8, inner.top, side.left - inner.left - SIDE - 12, inner.height)
        blit_text(surface, narrow_font(), item.name, MATCH_TEXT, room, center=room.center)

    def appearance(self, position: FootballPosition, index: int = 0) -> FootballPlayerAppearance:
        return FootballPlayerAppearance(
            POSITION_ART[position], SKIN_TONES[index % len(SKIN_TONES)],
            tuple(self.theme.primary)[:3], tuple(self.theme.secondary)[:3])

    @staticmethod
    def _wear(position: FootballPosition) -> Headwear:
        """A drafted player for each position, with one of its side's perks."""
        perks = [perk.kind for perk in PLAYER_PERKS.values() if perk.offense is (position in OFFENSIVE_POSITIONS)]
        return Headwear(perks[_SIDES[position in OFFENSIVE_POSITIONS].index(position)])

    def _looks(self) -> dict:
        """The eight players the plays and calls show."""
        return {position: own_look(self.appearance(position, index), self._wear(position))
                for index, position in enumerate(FootballPosition)}

    def _leads(self, surface: pygame.Surface, box: pygame.Rect, item: CollectionItem) -> None:
        """A play's or call's four leads side by side, each with their position and, for a
        play, the football name it has with them."""
        gap = 6
        width = (box.width - gap * (len(item.leads) - 1)) // len(item.leads)
        names = [balanced_lines(getattr(lead, "football_name", "").upper(), narrow_font(), width)
                 for lead in item.leads]
        below = max(len(lines) for lines in names) * LINE
        looks = self._looks()
        for index, (lead, lines) in enumerate(zip(item.leads, names)):
            frame = pygame.Rect(box.left + index * (width + gap), box.top, width, box.height - below - 4)
            pixel.rect(surface, INK, frame)
            draw_lead_picture(surface, frame.inflate(-2 * pixel.DOT, -2 * pixel.DOT),
                              shop_face(lead, looks=looks), WIDE_TAG)
            for row, line in enumerate(lines):
                blit_text(surface, narrow_font(), line, MATCH_GOLD, box,
                          midtop=(frame.centerx, frame.bottom + 3 + row * LINE))

    def _head(self, surface: pygame.Surface, box: pygame.Rect, position: FootballPosition, index: int,
              wear: Headwear) -> pygame.Rect:
        """A player's head and shoulders resting on the bottom of ``box``."""
        image = player_head(self.appearance(position, index), min(box.width, box.height), wear)
        return blit_shrunk(surface, image, image.get_rect(midbottom=box.midbottom))

    def _player_tile(self, surface: pygame.Surface, rect: pygame.Rect, item: CollectionItem, chosen: bool,
                     index: int) -> None:
        inner = _frame(surface, rect, _edge(item), chosen)
        name = item.name.upper()
        below = _lines_height(name, inner.width - 8)
        art = pygame.Rect(inner.left + 4, inner.top + 4, inner.width - 8, inner.height - below - 11)
        self._head(surface, art, self._perk_position(item.subject, index), index, Headwear(item.subject.kind))
        pixel.rect(surface, PANEL_EDGE, (inner.left + 8, art.bottom, inner.width - 16, pixel.DOT))
        _centered(surface, name, MATCH_GOLD, inner.inflate(-8, 0), art.bottom + 5)

    @staticmethod
    def _perk_position(perk: FootballPlayerPerk, index: int) -> FootballPosition:
        """Any player of the side can have it: a different one on each tile."""
        positions = _SIDES[perk.offense]
        return positions[index % len(positions)]

    def _upgrade_tile(self, surface: pygame.Surface, rect: pygame.Rect, item: CollectionItem,
                      chosen: bool) -> None:
        """The stat's icon, its smallest and largest amount, and its four rarities."""
        inner = _frame(surface, rect, _edge(item), chosen)
        icon = _fitting_icon(item.subject, 84, 64)
        surface.blit(icon, icon.get_rect(center=(inner.left + 58, inner.centery - 14)))
        draw_duration(surface, item.duration, narrow_font(), inner, side=22,
                      midbottom=(inner.left + 58, inner.bottom - 10))
        text = pygame.Rect(inner.left + 104, inner.top, inner.width - 112, inner.height)
        blit_text(surface, plain_font(TEXT_16), STAT_WORDS[item.subject], MATCH_TEXT, text,
                  midtop=(text.centerx, text.top + 26))
        amounts = [item.rarity_rows[0].defense or item.rarity_rows[0].amount, item.rarity_rows[-1].amount]
        span = f"{amounts[0]} to {amounts[-1]}"
        blit_text(surface, fitting_font(span, text.width, TEXT_16), span, MATCH_GOOD, text,
                  midtop=(text.centerx, text.top + 58))
        step = 22
        left = text.centerx - (step * len(item.rarity_rows) - 6) // 2
        for index, row in enumerate(item.rarity_rows):
            pixel.rect(surface, rarity_color(row.rarity), (left + index * step, text.top + 94, 16, 16),
                       border_radius=RADIUS_7)

    def _sponsor_tile(self, surface: pygame.Surface, rect: pygame.Rect, item: CollectionItem,
                      chosen: bool) -> None:
        inner = _frame(surface, rect, _edge(item), chosen)
        art = pygame.Rect(inner.left + 6, inner.top + 10, 104, inner.height - 12)
        self._head(surface, art, item.subject.sponsor, 0, self._wear(item.subject.sponsor))
        text = pygame.Rect(inner.left + 116, inner.top, inner.width - 122, inner.height)
        blit_text(surface, plain_font(TEXT_16), "SPONSOR", MATCH_TEXT, text, midtop=(text.centerx, text.top + 26))
        draw_ap_amount(surface, plain_font(TEXT_16), f"+{SPONSOR_AP} AP", MATCH_GOLD, text,
                       midtop=(text.centerx, text.top + 58))
        blit_text(surface, narrow_font(), "EVERY SHOP", MATCH_MUTED, text, midtop=(text.centerx, text.top + 92))

    # -- the panel's large picture -------------------------------------------------------

    def large(self, surface: pygame.Surface, box: pygame.Rect, item: CollectionItem, index: int = 0) -> None:
        """The item's picture, as big as ``box`` allows, centered in it."""
        subject = item.subject
        if item.leads:
            self._leads(surface, box, item)
        elif isinstance(subject, FootballCardEffect):
            image = big_symbol(EFFECT_SYMBOLS[subject], max(2, min(6, box.height // 20)))
            surface.blit(image, image.get_rect(center=box.center))
        elif isinstance(subject, FootballPlayerPerk):
            frame = pygame.Rect(0, 0, box.height, box.height)
            frame.center = box.center
            inner = _frame(surface, frame, _edge(item), False)
            self._head(surface, inner.inflate(-4, -4), self._perk_position(subject, index), index, Headwear(subject.kind))
        elif isinstance(subject, FootballCoachProfile):
            draw_coach_portrait(surface, box, subject.coach_id, self.theme.primary)
        elif isinstance(subject, FootballUpgradeStat):
            side = min(96, box.height)  # the stat, and how long it lasts
            icon = _fitting_icon(subject, 150, side)
            symbol = duration_symbol(item.duration, side)
            left = box.centerx - (icon.get_width() + 24 + side) // 2
            surface.blit(icon, icon.get_rect(midleft=(left, box.centery)))
            blit_shrunk(surface, symbol, symbol.get_rect(midleft=(left + icon.get_width() + 24, box.centery)))
        elif isinstance(subject, FootballShopCard) and (
                subject.coach_upgrade_effect is not None or subject.is_bye_week):
            frame = pygame.Rect(0, 0, min(box.size), min(box.size))
            frame.center = box.center
            inner = _frame(surface, frame, _edge(item), False)
            image = upgrade_picture(subject.card_id, inner.width - 4)
            surface.blit(image, image.get_rect(center=inner.center))
        elif isinstance(subject, FootballShopCard) and subject.sponsor is not None:
            head = self._head(surface, box, subject.sponsor, 0, self._wear(subject.sponsor))
            draw_gold_disc(surface, (head.right - 12, head.top + 20), 16, f"+{SPONSOR_AP}")
        else:
            card = pygame.Rect(0, 0, min(box.width, round(box.height * 0.78)), box.height)
            card.center = box.center
            self._card(surface, card, item, False)


__all__ = ["CollectionArt", "TileState", "draw_owned_mark"]
