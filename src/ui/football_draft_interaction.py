from __future__ import annotations

from dataclasses import dataclass, field
import secrets

import pygame

from src.ui.style import SKIN_TONES
from src.engine.football_team_builder import FootballPlayerCandidate
from src.engine.football_appearance import FootballPlayerAppearance

def selected_card(focus_index: int, keyboard: bool, hover_index: int | None, cards: int) -> int | None:
    if not keyboard and hover_index is not None:
        return hover_index
    return focus_index if 0 <= focus_index < cards else None


@dataclass
class StaffPicks:
    """The staff screen's picks and highlight.

    ``picked`` holds the coach IDs picked so far (offense, defense), kept while the pause
    menu or Collection is open. Nothing is highlighted until the pointer is on a card or a
    key is pressed, so a fresh screen never looks as if a coach were chosen."""

    picked: list[str | None] = field(default_factory=lambda: [None, None])
    keyboard: bool = False
    hover_index: int | None = None
    card_rects: list[pygame.Rect] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return None not in self.picked

    def pick(self, side: int, coach_id: str) -> None:
        """Pick ``side``'s coach (0 offense, 1 defense) in place of any other."""
        self.picked[side] = coach_id

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            self.keyboard = True
            self.hover_index = None
        elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            self.keyboard = False
            self.hover_index = next(
                (index for index, rect in enumerate(self.card_rects) if rect.collidepoint(event.pos)), None,
            )
        elif event.type == pygame.WINDOWLEAVE:
            self.clear_highlight()

    def clear_highlight(self) -> None:
        self.hover_index = None
        self.keyboard = False

    def active_index(self, focus_index: int) -> int | None:
        """The highlighted card: the hovered one, or the focused one once keys are used."""
        if not self.keyboard:
            return self.hover_index
        return focus_index if focus_index < len(self.card_rects) else None


@dataclass
class PlayerInspection:
    keyboard: bool = False
    hover_index: int | None = None
    window_left: bool = False
    card_rects: list[pygame.Rect] = field(default_factory=list)
    offers: tuple[FootballPlayerCandidate, ...] = ()
    skin_tones: tuple[tuple[int, int, int], ...] = ()
    portraits: list[tuple[pygame.Rect, FootballPlayerAppearance, bool]] = field(default_factory=list)

    def set_offers(self, offers: tuple[FootballPlayerCandidate, ...]) -> None:
        if len(offers) != len(self.offers) or any(
            old is not new for old, new in zip(self.offers, offers)
        ):
            self.offers = offers
            self.skin_tones = tuple(secrets.choice(SKIN_TONES) for _ in offers)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            self.keyboard = True
            self.hover_index = None
        elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            if event.type == pygame.MOUSEBUTTONUP and self.window_left:
                return
            self.window_left = False
            self.keyboard = False
            self.hover_index = next(
                (index for index, rect in enumerate(self.card_rects)
                 if rect.collidepoint(event.pos)),
                None,
            )
        elif event.type == pygame.WINDOWLEAVE:
            self.hover_index = None
            self.keyboard = False
            self.window_left = True

    def active_index(self, focus_index: int) -> int | None:
        """The card drawn selected: the hovered one, else the focused one (so one is
        always selected, as in the mockups), or None while focus is off the cards."""
        return selected_card(focus_index, self.keyboard, self.hover_index, len(self.card_rects))
