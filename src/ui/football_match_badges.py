"""The perk badges in the box under the field (plan step 22M): the player's picture, the
perk's name, and what it did, for every perk the human may see on the play.

``perk_badges`` builds them from ``Outcome.perks`` alone, so a perk that would reveal the
rival's defense call leaves no badge, no count, and no change in timing. They leave with
their play; ``BadgeTurns`` keeps the time they follow.
"""

from __future__ import annotations

from collections.abc import Hashable, Mapping
from dataclasses import dataclass

import pygame

from src.engine.football import FootballMatchState, FootballPerkActivation
from src.engine.football_appearance import POSITION_ART, FootballPlayerAppearance
from src.engine.football_enums import FootballPosition, FootballTeamSide
from src.engine.football_player_catalog import PLAYER_TYPES_BY_PERK, FootballPlayerPerk
from src.ui import pixel
from src.ui.football_ai_team_colors import NEUTRAL_OPPONENT, OpponentColors
from src.ui.football_match_events import Outcome
from src.ui.football_player_perks import activation_result
from src.ui.football_ui_kit import blit_text, plain_font
from src.ui.motion import share
from src.ui.player_art import player_head
from src.ui.style import (
    BADGE_FILL,
    BADGE_FRAME,
    BADGE_FROM_MS,
    BADGE_NEXT_GAP,
    BADGE_PICTURE,
    BADGE_QUICK_FROM_MS,
    BADGE_QUICK_SLIDE,
    BADGE_QUICK_SLIDE_MS,
    BADGE_SLIDE,
    BADGE_SLIDE_MS,
    BADGE_TEXT_LEFT,
    BADGE_TEXT_RIGHT,
    BADGE_TURN_MS,
    MATCH_MUTED,
    MATCH_TEXT,
    RADIUS_7,
    RADIUS_8,
    SKIN_TONES,
    TEXT_14,
    TEXT_16,
)
from src.ui.team_colors import uniform_colors

PERK_BADGE_VARIANT = "perk-badge"
BADGE_SIZES = (TEXT_16, TEXT_14)  # the pixel font, then the narrow one
BADGE_IN_MS = BADGE_FROM_MS + BADGE_SLIDE_MS  # the first badge has arrived
BADGE_QUICK_IN_MS = BADGE_QUICK_FROM_MS + BADGE_QUICK_SLIDE_MS  # ... in a replay


@dataclass(frozen=True)
class Badge:
    side: FootballTeamSide
    position: FootballPosition
    perk: FootballPlayerPerk
    transfer: bool
    effect: str
    picture: pygame.Surface

    @property
    def name(self) -> str:
        return self.perk.name.upper()

    @property
    def key(self) -> tuple[str, str, str]:
        return (PERK_BADGE_VARIANT, self.side.value, self.perk.kind.value)


def _badge(
    activation: FootballPerkActivation, match: FootballMatchState,
    appearances: Mapping[FootballPosition, FootballPlayerAppearance], opponent: OpponentColors,
) -> Badge:
    player_type = PLAYER_TYPES_BY_PERK[activation.kind]
    position = player_type.position
    rival = activation.team is FootballTeamSide.TEAM_B
    player = (match.team_b if rival else match.team_a).players[position]
    appearance = None if rival else appearances.get(position)
    if appearance is None:
        # A rival has no saved look: its position's art in its team's colors.
        colors = opponent if rival else NEUTRAL_OPPONENT
        tone = SKIN_TONES[list(FootballPosition).index(position) % len(SKIN_TONES)]
        appearance = FootballPlayerAppearance(
            POSITION_ART[position], tone,
            *uniform_colors(tuple(colors.primary)[:3], tuple(colors.secondary)[:3]))
    transfer = player.transfer is not None
    picture = player_head(appearance, BADGE_PICTURE[0], transfer, rival=rival)
    if picture.get_height() > BADGE_PICTURE[1]:
        width = BADGE_PICTURE[0] * BADGE_PICTURE[1] // picture.get_height()
        picture = player_head(appearance, width, transfer, rival=rival)
    return Badge(activation.team, position, player_type.perk, transfer,
                 activation_result(activation), picture)


def perk_badges(
    told: Outcome | None, match: FootballMatchState,
    appearances: Mapping[FootballPosition, FootballPlayerAppearance],
    opponent: OpponentColors = NEUTRAL_OPPONENT,
) -> tuple[Badge, ...]:
    """A badge for each perk the outcome shows, the most important first."""
    if told is None:
        return ()
    return tuple(_badge(activation, match, appearances, opponent) for activation in told.perks)


def badge_width(name: str, effect: str, size: int) -> int:
    font = plain_font(size)
    return BADGE_TEXT_LEFT + max(font.size(name)[0], font.size(effect)[0]) + BADGE_TEXT_RIGHT


def count_width(turns: int) -> int:
    """The room the "1/2" needs after the badges."""
    return BADGE_NEXT_GAP + plain_font(TEXT_16).size(f"{turns}/{turns}")[0] if turns > 1 else 0


def pages_width(widths: tuple[int, ...], each: int) -> int:
    """The room for ``each`` badges at a time (1 or 2), with the count when they take turns."""
    pages = [widths[start:start + each] for start in range(0, len(widths), each)]
    return max(sum(page) + BADGE_NEXT_GAP * (len(page) - 1) for page in pages) + count_width(len(pages))


def draw_badge(surface: pygame.Surface, badge: Badge, rect: pygame.Rect, size: int) -> None:
    pixel.rect(surface, BADGE_FRAME, rect, border_radius=RADIUS_8)
    pixel.rect(surface, BADGE_FILL, rect.inflate(-2 * pixel.DOT, -2 * pixel.DOT), border_radius=RADIUS_7)
    well = pygame.Rect((rect.left + 6, rect.top + (rect.height - BADGE_PICTURE[1]) // 2), BADGE_PICTURE)
    surface.blit(badge.picture, badge.picture.get_rect(midbottom=well.midbottom))
    font = plain_font(size)
    left = rect.left + BADGE_TEXT_LEFT
    blit_text(surface, font, badge.name, BADGE_FRAME, rect, midleft=(left, rect.top + 16))
    blit_text(surface, font, badge.effect, MATCH_TEXT, rect, midleft=(left, rect.top + 37))


def draw_badges(
    surface: pygame.Surface, strip: pygame.Rect, left: int, limit: int,
    badges: tuple[Badge, ...], each: int, size: int, turns: BadgeTurns,
) -> list[tuple[Badge, pygame.Rect]]:
    """The badges whose turn it is, from ``left``; returns each with its resting place.
    The first ones slide in from the right, as far as ``limit`` leaves them room."""
    arrived = turns.arrived()
    if arrived is None or not badges:
        return []
    pages = [badges[start:start + each] for start in range(0, len(badges), each)]
    turn = turns.page(len(pages))
    placed, x = [], left
    for badge in pages[turn]:
        rect = pygame.Rect(x, strip.top + 8, badge_width(badge.name, badge.effect, size), strip.height - 16)
        placed.append((badge, rect))
        x = rect.right + BADGE_NEXT_GAP
    end = placed[-1][1].right + count_width(len(pages))
    slide = round((BADGE_QUICK_SLIDE if turns.quick else BADGE_SLIDE) * (1 - arrived))
    slide = min(slide, max(0, limit - end))
    for badge, rect in placed:
        draw_badge(surface, badge, rect.move(slide, 0), size)
    if len(pages) > 1:
        blit_text(surface, plain_font(TEXT_16), f"{turn + 1}/{len(pages)}", MATCH_MUTED, strip,
                  midleft=(placed[-1][1].right + BADGE_NEXT_GAP + slide, strip.centery))
    return placed


class BadgeTurns:
    """The time one play's badges follow, in ms from when that play began, and whose turn it
    is. A replayed play splits its own time evenly between the turns; otherwise, and while
    the human pauses a replay, each takes ``BADGE_TURN_MS``. It stands still while a badge's
    rules, or a menu, are open."""

    def __init__(self) -> None:
        self.restart()

    def restart(self) -> None:
        """The next frame shows the first badge, already in place (after a SKIP)."""
        self.key: Hashable = None
        self.quick = False  # they come almost at once
        self._length = 0  # how long the play lasts in a replay, else 0
        self._time = 0
        self._paused = 0  # how long the turns have run on in the human's pause
        self._pausing = False
        self._last = (0, 0)

    @property
    def _from(self) -> int:
        return BADGE_QUICK_FROM_MS if self.quick else BADGE_FROM_MS

    @property
    def _in(self) -> int:
        return BADGE_QUICK_IN_MS if self.quick else BADGE_IN_MS

    def update(self, key: Hashable, elapsed: int, now: int, *, quick: bool = False,
               length: int = 0, running: bool = True, paused: bool = False) -> None:
        """This frame. ``key`` is the badges' play, ``elapsed`` the time in it, ``length``
        its whole time in a replay, and ``now`` the real time. ``paused`` is the human's
        own pause; not ``running`` holds everything."""
        last_elapsed, last_now = self._last
        self._last = elapsed, now
        if key != self.key:
            self.key, self.quick, self._paused, self._pausing = key, quick, 0, paused
            self._length = length if elapsed < length else 0
            # A play that was over before it was first seen starts with them in place.
            self._time = elapsed if self._length else min(elapsed, self._in)
            return
        if elapsed < self._length:
            self._time = elapsed
        elif running:
            self._time += max(0, elapsed - last_elapsed)
        if paused and running:
            self._paused += max(0, now - last_now)
        elif running:
            self._paused = 0  # back to the turn the play itself is in
        self._pausing = paused

    def arrived(self) -> float | None:
        """How far the first badges have slid in (0 to 1), or None before they come. A pause
        puts them in place, to be read at once."""
        if self._pausing:
            return 1.0
        return None if self._time < self._from else share(self._time, self._from, self._in)

    def page(self, turns: int) -> int:
        """Whose turn it is, out of ``turns``."""
        if turns <= 1:
            return 0
        if self._time < self._length:
            turn = self._time * turns // self._length
        else:
            turn = max(0, self._time - (self._length or self._from)) // BADGE_TURN_MS
        return (turn + self._paused // BADGE_TURN_MS) % turns

    def next_change(self, turns: int) -> int | None:
        """How long until something moves: they slide in, or another takes its turn."""
        if self._pausing:
            return BADGE_TURN_MS - self._paused % BADGE_TURN_MS if turns > 1 else None
        if self._time < self._in:
            return max(0, self._from - self._time)
        if turns <= 1:
            return None
        if self._time < self._length:
            turn = self._time * turns // self._length
            return -(-(turn + 1) * self._length // turns) - self._time
        return BADGE_TURN_MS - (self._time - (self._length or self._from)) % BADGE_TURN_MS


__all__ = ["BADGE_IN_MS", "BADGE_QUICK_IN_MS", "BADGE_SIZES", "Badge", "BadgeTurns",
           "PERK_BADGE_VARIANT", "badge_width", "draw_badges", "pages_width", "perk_badges"]
