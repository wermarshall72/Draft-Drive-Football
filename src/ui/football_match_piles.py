"""Draw and discard piles for the human's offensive and defensive decks."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pygame

from src.ui import pixel
from src.ui.style import (
    CYAN,
    ORANGE,
    SELECTED_FILL,
    PILES_STACK_EDGE,
    RADIUS_5,
    RADIUS_8,
    STROKE_2,
    TEXT_11,
    TEXT_12,
    TEXT_16,
    TEXT_40,
    TEXT_38,
    MATCH_FOCUS,
    MATCH_MUTED,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
)
from src.engine.football import FootballCardCopy, FootballDeckState
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
)
from src.ui.football_card_faces import card_identity, draw_mini_face, family_subtitle
from src.ui.football_card_tags import CardTag, plain_tag
from src.ui.football_ui_kit import blit_text, fitting_font, match_font, mix, plain_font
from src.ui.widgets import Button

COUNT_SIZE = TEXT_40  # the mockup's 2x counts, doubled


@dataclass(frozen=True)
class PileCounts:
    hand: int
    draw: int
    discard: int
    owned: int

    @property
    def consistent(self) -> bool:
        return self.hand + self.draw + self.discard == self.owned


def pile_counts(deck: FootballDeckState) -> PileCounts:
    return PileCounts(len(deck.hand), len(deck.draw_pile), len(deck.discard_pile), len(deck.owned))


def card_label(card: FootballCardCopy, offensive: bool) -> tuple[str, str, tuple]:
    """(name, family/kind label, card identity for the new faces) for one owned copy; a
    play's family is empty when its name already says it."""
    identity = card_identity(card.card_id, offensive)
    if offensive and card.card_id in BONUS_CARD_CATALOG:
        return BONUS_CARD_CATALOG[card.card_id].name, "BONUS CARD", identity
    if offensive:
        play = OFFENSIVE_PLAY_CATALOG[card.card_id]
        return play.name, family_subtitle(play.name, play.family) or "", identity
    scheme = DEFENSIVE_SCHEME_CATALOG[card.card_id]
    return scheme.name, f"STOPS {scheme.family.label.upper()}", identity


def card_tag(card: FootballCardCopy, offensive: bool) -> CardTag | None:
    """A special card's tag, which tells it from its family's plain card."""
    catalog = OFFENSIVE_PLAY_CATALOG if offensive else DEFENSIVE_SCHEME_CATALOG
    return plain_tag(catalog.get(card.card_id))


def pile_cards(
    deck: FootballDeckState, pile_id: str, *, offensive: bool
) -> tuple[FootballCardCopy, ...]:
    """Draw piles list alphabetically (a name's plain card first, then its versions by
    tag, then by upgrades and copy id) so the popup never reveals the draw order;
    discard piles list the most recent card first."""
    def order(card: FootballCardCopy) -> tuple:
        tag = card_tag(card, offensive)
        return (card_label(card, offensive)[0], tag.text if tag is not None else "",
                tuple(upgrade.value for upgrade in card.upgrades), card.copy_id)

    if pile_id.endswith("_draw"):
        return tuple(sorted(deck.draw_pile, key=order))
    return tuple(reversed(deck.discard_pile))


def draw_pile_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    deck: FootballDeckState,
    *,
    offensive: bool,
    back_color: pygame.Color,
    back_ink: pygame.Color,
    initial: str,
    focus_index: int,
    hover_index: int | None,
    button_offset: int,
    open_pile: Callable[[str], None],
    enabled: bool,
) -> list[Button]:
    inside = pixel.panel(surface, rect, strip=36)
    header = pygame.Rect(inside.left, inside.top, inside.width, rect.top + 36 - inside.top)
    title = "OFFENSE DECK" if offensive else "DEFENSE DECK"
    side = ORANGE if offensive else CYAN
    pixel.draw_icon(surface, "sword" if offensive else "shield", side,
                    center=(header.left + 18, header.centery))
    blit_text(surface, fitting_font(title, header.right - 4 - (header.left + 34), TEXT_16), title,
              MATCH_TEXT, header, midleft=(header.left + 34, header.centery + 1))
    counts = pile_counts(deck)
    owned_box = pygame.Rect(inside.left, header.bottom, inside.width, 20)
    blit_text(surface, match_font(TEXT_12), f"{counts.owned} OWNED", MATCH_MUTED, owned_box,
              midleft=(inside.left + 10, owned_box.centery))

    prefix = "offense" if offensive else "defense"
    body_top = owned_box.bottom - 2
    column_width = (rect.width - 30) // 2
    buttons: list[Button] = []
    for column, (pile, caption, count) in enumerate(
        (("draw", "DRAW", counts.draw), ("discard", "DISCARD", counts.discard))
    ):
        pile_id = f"{prefix}_{pile}"
        cell = pygame.Rect(rect.left + 10 + column * (column_width + 10), body_top,
                           column_width, rect.bottom - body_top - 8)
        index = button_offset + len(buttons)
        highlighted = enabled and (focus_index == index or hover_index == index)
        if highlighted:
            pixel.rect(surface, SELECTED_FILL, cell)
            pixel.rect(surface, MATCH_FOCUS, cell, STROKE_2)
        card_rect = pygame.Rect(0, 0, min(cell.width - 14, 84), min(cell.height - 70, 116))
        card_rect.midtop = (cell.centerx, cell.top + 8)
        if pile == "draw":
            _draw_stack(surface, card_rect, count, back_color, back_ink, initial)
        else:
            _draw_discard_top(surface, card_rect, deck, offensive)
        blit_text(surface, plain_font(COUNT_SIZE), str(count), MATCH_TEXT if count else MATCH_MUTED, cell,
                  midtop=(cell.centerx, card_rect.bottom + 2))
        blit_text(surface, fitting_font(caption, cell.width - 2, TEXT_16), caption, MATCH_MUTED, cell,
                  midtop=(cell.centerx, card_rect.bottom + 40))
        buttons.append(
            Button(
                f"{title.split()[0]} {caption}",
                lambda pile_id=pile_id: open_pile(pile_id),
                cell,
                enabled=enabled,
                variant="pile",
            )
        )
    return buttons


def _draw_empty_pile(surface: pygame.Surface, rect: pygame.Rect) -> None:
    pixel.dashed_slot(surface, rect)
    blit_text(surface, match_font(TEXT_11), "EMPTY", MATCH_MUTED, rect, center=rect.center)


def _draw_stack(
    surface: pygame.Surface,
    rect: pygame.Rect,
    count: int,
    fill: pygame.Color,
    ink: pygame.Color,
    initial: str,
) -> None:
    if count == 0:
        _draw_empty_pile(surface, rect.move(0, -6))
        return
    layers = min(5, count)
    for layer in range(layers - 1, -1, -1):
        offset = rect.move(layer * 3, layer * 3 - 6)
        pixel.small_panel(surface, offset, fill, mix(fill, pygame.Color(PILES_STACK_EDGE), 0.55), 2)
    top = rect.move(0, -6)
    pixel.rect(surface, mix(fill, ink, 0.35), top.inflate(-14, -14), STROKE_2, border_radius=RADIUS_5)
    letter = plain_font(TEXT_38).render(initial, True, ink)
    surface.blit(letter, letter.get_rect(center=top.center))


def _draw_discard_top(
    surface: pygame.Surface, rect: pygame.Rect, deck: FootballDeckState, offensive: bool
) -> None:
    if not deck.discard_pile:
        _draw_empty_pile(surface, rect.move(0, -6))
        return
    top = rect.move(0, -6)
    if len(deck.discard_pile) > 1:
        pixel.rect(surface, MATCH_PANEL_HIGH, top.move(4, 3), border_radius=RADIUS_8)
    card = deck.discard_pile[-1]
    _name, _, identity = card_label(card, offensive)
    draw_mini_face(surface, top, identity, upgrades=card.upgrades, tag=card_tag(card, offensive))
