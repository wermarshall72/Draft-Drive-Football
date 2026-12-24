"""The result on the field (plan step 22M): a scoreboard plate that flips open over a play's
arrow, or the TOUCHDOWN! banner that closes to one.

Everything is a fixed pattern of the time since the play began: closed until the arrow is
drawn, then open. The words come from ``football_match_events.outcome``, so the plate always
agrees with the Play Log and never says more than it. The face and position of the play's
offensive lead stand before the words, when there is room (``Plate.shorter``). A second line
says BIG PLAY for the human's own, names the perk closest to the result (``main_perk``), or
names the human's defender who wrecked the play (``second_line``). Times and sizes are in ``style.py``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import lru_cache

import pygame

from src.engine.football_player_catalog import PLAYER_PERKS
from src.ui import pixel
from src.ui.football_lead_scene import LeadLook, look_head
from src.ui.football_match_events import Outcome, OutcomeEmphasis, main_perk
from src.ui.football_match_lines import PlayLineKind
from src.ui.football_match_playback import LINE_DRAW_MS
from src.ui.football_player_perks import activation_result
from src.ui.football_ui_kit import audit_text, plain_font
from src.ui.motion import blit_flipped, share
from src.ui.style import (
    BANNER_FILL,
    BANNER_HEIGHT,
    BANNER_LANDED_MS,
    BANNER_LETTER_MS,
    BANNER_LETTERS_MS,
    BANNER_OPEN_MS,
    BANNER_RULE,
    BANNER_STAY_MS,
    BANNER_TAG_HEIGHT,
    INK,
    PLATE_FACE,
    PLATE_FACE_WELL,
    PLATE_FILL,
    PLATE_FLIP_MS,
    PLATE_FRAME,
    PLATE_HEIGHT,
    PLATE_LEAD_COLOR,
    PLATE_LEAD_GAP,
    PLATE_LEAD_SIZE,
    PLATE_OTHER,
    PLATE_PAD,
    PLATE_PERK_EFFECT,
    PLATE_PERK_HEIGHT,
    PLATE_PERK_NAME,
    PLATE_PERK_SIZE,
    PLATE_RISE,
    PLATE_SCORE,
    PLATE_SHADOW,
    PLATE_SIZE_LONG,
    PLATE_SIZE_STEPS,
    PLATE_TURNOVER,
    PLAY_LINE_PASS,
    PLAY_LINE_RUN,
    RADIUS_8,
    RADIUS_12,
    STROKE_4,
    TEXT_120,
)
from src.ui.surfaces import blit_shrunk, opaque_surface

BANNER_TEXT = "TOUCHDOWN!"
PLATE_MARGIN = 10  # the least room between a plate and an end zone
_KIND_COLORS = {
    PlayLineKind.RUN: PLAY_LINE_RUN, PlayLineKind.PASS: PLAY_LINE_PASS, PlayLineKind.OTHER: PLATE_OTHER,
}


@dataclass(frozen=True)
class Plate:
    """One play's result and where its arrow ends."""

    text: str
    color: tuple[int, int, int]
    tip: float  # absolute yards
    touchdown: bool = False
    perk: tuple[str, ...] | None = None  # the second line: a name, and what it did
    stay_ms: int = BANNER_STAY_MS  # how long after the arrow a touchdown's banner closes
    lead: str | None = None  # the position of the play's offensive lead
    face: LeadLook | None = None  # ... and how they look

    def shorter(self) -> "tuple[Plate, ...]":
        """This plate, then without the face, then without the position."""
        plates = [self]
        if self.face is not None:
            plates.append(replace(self, face=None))
        if self.lead is not None:
            plates.append(replace(self, lead=None, face=None))
        return tuple(plates)


BIG_PLAY = "BIG PLAY"
WRECKED = "WRECKED IT"


def second_line(told: Outcome, wrecker: str | None = None) -> tuple[str, ...] | None:
    """The small line under the result: BIG PLAY for the human's own (with the perk that
    matters, if any), else that perk and what it did, else ``wrecker``, the name of the human's
    defender whose Big Play wrecked a rival play. Nothing marks a rival's."""
    main = main_perk(told.perks)
    perk = None if main is None else (PLAYER_PERKS[main.kind].name.upper(), activation_result(main))
    if told.big_play and (perk is None or perk[1] != BIG_PLAY):
        return (BIG_PLAY,) if perk is None else (BIG_PLAY, perk[0])
    if perk is None and told.wrecker is not None and wrecker is not None:
        return wrecker.upper(), WRECKED
    return perk


def result_plate(told: Outcome, tip: float | None, lead: str | None = None,
                 face: LeadLook | None = None, wrecker: str | None = None) -> Plate | None:
    """The plate of a play's outcome: red for a run and blue for a pass, gold for a score,
    orange for a turnover, white for a kick. ``lead`` and ``face`` are its offensive lead's,
    and ``wrecker`` names ``told.wrecker``."""
    if not told.plate or tip is None:
        return None
    if told.touchdown or told.emphasis is OutcomeEmphasis.SCORE:
        color = PLATE_SCORE
    elif told.emphasis is OutcomeEmphasis.TURNOVER:
        color = PLATE_TURNOVER
    else:
        color = _KIND_COLORS[told.kind]
    return Plate(told.plate, tuple(color)[:3], tip, told.touchdown, second_line(told, wrecker),
                 lead=lead, face=face)


# -- timing ----------------------------------------------------------------------------

def _since_arrow(elapsed: int | None) -> int | None:
    return None if elapsed is None else elapsed - LINE_DRAW_MS


def banner_share(elapsed: int | None, stay_ms: int = BANNER_STAY_MS) -> float:
    """How far open the TOUCHDOWN! band is, ``elapsed`` ms into its play."""
    since = _since_arrow(elapsed)
    if since is None:
        return 0.0
    return min(share(since, 0, BANNER_OPEN_MS),
               1 - share(since, stay_ms, stay_ms + BANNER_OPEN_MS))


def letter_scales(elapsed: int) -> list[float]:
    """The height (0 to 1) of each of the banner's letters."""
    since = elapsed - LINE_DRAW_MS - BANNER_LETTERS_MS
    step = (BANNER_LANDED_MS - BANNER_LETTERS_MS - BANNER_LETTER_MS) / (len(BANNER_TEXT) - 1)
    return [math.sin(share(since, index * step, index * step + BANNER_LETTER_MS) * math.pi / 2)
            for index in range(len(BANNER_TEXT))]


def plate_scale(plate: Plate, elapsed: int | None) -> float:
    """How far open the plate is: a touchdown's opens after its banner."""
    since = _since_arrow(elapsed)
    if since is None:
        return 1.0
    start = plate.stay_ms + BANNER_OPEN_MS if plate.touchdown else 0
    return math.sin(share(since, start, start + PLATE_FLIP_MS) * math.pi / 2)


def moving_spans(plate: Plate) -> tuple[tuple[int, int], ...]:
    """When the result moves, in ms from the play's start; it stands still in between."""
    if not plate.touchdown:
        return ((LINE_DRAW_MS, LINE_DRAW_MS + PLATE_FLIP_MS),)
    closes = LINE_DRAW_MS + plate.stay_ms
    return ((LINE_DRAW_MS, LINE_DRAW_MS + BANNER_LANDED_MS),
            (closes, closes + BANNER_OPEN_MS + PLATE_FLIP_MS))


# -- the plate -------------------------------------------------------------------------

def _plate_font(text: str) -> pygame.font.Font:
    size = next((size for letters, size in PLATE_SIZE_STEPS if len(text) <= letters), PLATE_SIZE_LONG)
    return plain_font(size)


PERK_DOT = " · "


def perk_text(perk: tuple[str, ...]) -> str:
    return PERK_DOT.join(perk)


def _perk_width(perk: tuple[str, ...]) -> int:
    return plain_font(PLATE_PERK_SIZE).size(perk_text(perk))[0]


def _draw_perk(surface: pygame.Surface, perk: tuple[str, ...], left: int, middle: int) -> None:
    """The perk's name in gold, then what it did in white."""
    font = plain_font(PLATE_PERK_SIZE)
    for part, text, color in (("", perk[0], PLATE_PERK_NAME),
                              *((perk[0], PERK_DOT + did, PLATE_PERK_EFFECT) for did in perk[1:])):
        words = font.render(text, False, color)
        surface.blit(words, words.get_rect(midleft=(left + font.size(part)[0] if part else left, middle)))


def _lead_width(lead: str | None, face: LeadLook | None) -> int:
    """The room the lead takes before the words, gaps included."""
    if lead is None:
        return 0
    code = plain_font(PLATE_LEAD_SIZE).size(lead)[0]
    return code + PLATE_LEAD_GAP + (PLATE_FACE + PLATE_LEAD_GAP - PLATE_PAD + STROKE_4 if face is not None else 0)


def plate_size(text: str, perk: tuple[str, ...] | None = None, lead: str | None = None,
               face: LeadLook | None = None) -> tuple[int, int]:
    """The plate with its shadow."""
    font = _plate_font(text)
    letter_gap = font.get_height() // 9
    width, height = _lead_width(lead, face) + font.size(text)[0] - letter_gap + 2 * PLATE_PAD, PLATE_HEIGHT + PLATE_SHADOW
    if perk is not None:
        width, height = max(width, _perk_width(perk) + 2 * PLATE_PAD), height + PLATE_PERK_HEIGHT
    return width, height


@lru_cache(maxsize=64)
def _plate_picture(text: str, color: tuple[int, int, int], perk: tuple[str, ...] | None,
                   lead: str | None = None, face: LeadLook | None = None) -> pygame.Surface:
    size = plate_size(text, perk, lead, face)
    picture = pygame.Surface(size, pygame.SRCALPHA)
    box = pygame.Rect(0, 0, size[0], size[1] - PLATE_SHADOW)
    pixel.rect(picture, INK, box.move(0, PLATE_SHADOW), border_radius=RADIUS_12)
    pixel.rect(picture, PLATE_FRAME, box, border_radius=RADIUS_12)
    pixel.rect(picture, PLATE_FILL, box.inflate(-2 * STROKE_4, -2 * STROKE_4), border_radius=RADIUS_8)
    letters = _plate_font(text).render(text, False, color)
    place = letters.get_rect(centery=PLATE_HEIGHT // 2)
    left = (size[0] - plate_size(text, None, lead, face)[0]) // 2 + PLATE_PAD
    place.left = left + _lead_width(lead, face)
    if lead is not None:
        if face is not None:
            well = pygame.Rect(left - PLATE_PAD + STROKE_4, STROKE_4, PLATE_FACE, PLATE_HEIGHT - 2 * STROKE_4)
            head = look_head(face, PLATE_FACE)
            pixel.rect(picture, PLATE_FACE_WELL, well, border_radius=RADIUS_8)
            blit_shrunk(picture, head, (well.left, max(well.top, well.bottom - head.get_height())),
                        (0, 0, PLATE_FACE, well.height))
            left = well.right + PLATE_LEAD_GAP
        code = plain_font(PLATE_LEAD_SIZE).render(lead, False, PLATE_LEAD_COLOR)
        picture.blit(code, code.get_rect(midleft=(left, place.centery)))
    if perk is not None:
        _draw_perk(picture, perk, (size[0] - _perk_width(perk)) // 2, box.bottom - PLATE_PERK_HEIGHT)
    picture.blit(letters, place)
    return picture


def place_plate(size: tuple[int, int], tip_x: int, lane_y: int, playing: pygame.Rect,
                taken: list[pygame.Rect], rows: list[pygame.Rect] = ()) -> pygame.Rect:
    """The plate over the arrow's tip, slid inward near an end zone. With something in the
    way it goes to the nearest free height, and only then to the side. It never covers
    ``taken``; of ``rows`` (a drive chart's older plays) it covers none if it can, else as
    little as possible."""
    return pygame.Rect(_place(size, tip_x, lane_y, tuple(playing), tuple(map(tuple, taken)),
                              tuple(map(tuple, rows))))


@lru_cache(maxsize=32)
def _place(size, tip_x: int, lane_y: int, playing, taken, rows) -> tuple[int, int, int, int]:
    room = pygame.Rect(playing).inflate(-2 * PLATE_MARGIN, -12)
    rect = pygame.Rect((0, 0), size)
    # A perk's line makes it taller upward.
    rect.midtop = (tip_x, lane_y - PLATE_RISE - PLATE_HEIGHT // 2 - (size[1] - PLATE_HEIGHT - PLATE_SHADOW))
    home = rect.clamp(room)

    def covered(spot: pygame.Rect) -> int:
        parts = [spot.clip(row) for row in rows]
        return sum(part.width * part.height for part in parts)

    best, least = home, None
    tops = [home.top, *sorted(range(room.top, room.bottom - rect.height + 1, 2),
                              key=lambda top: abs(top - home.top))]
    for shift in range(0, room.width, 10):
        for left in {home.left - shift: None, home.left + shift: None}:
            for top in tops:
                spot = pygame.Rect(left, top, *size)
                if not room.contains(spot) or spot.collidelist(taken) >= 0:
                    continue
                area = covered(spot)
                if not area:
                    return tuple(spot)
                if least is None or area < least:
                    best, least = spot, area
    return tuple(best)


def draw_plate(surface: pygame.Surface, plate: Plate, rect: pygame.Rect, scale: float) -> None:
    blit_flipped(surface, _plate_picture(plate.text, plate.color, plate.perk, plate.lead, plate.face), rect.topleft, scale)
    audit_text(plate.text, rect, rect)
    if plate.lead is not None:
        audit_text(plate.lead, rect, rect)
    if plate.perk is not None:
        audit_text(perk_text(plate.perk), rect, rect)


# -- the touchdown banner --------------------------------------------------------------

def banner_rect(playing: pygame.Rect, lane_y: int, open_share: float = 1.0) -> pygame.Rect:
    """The band across the playing field, between the end zones."""
    rect = pygame.Rect(playing.left, 0, playing.width, max(2 * BANNER_RULE, round(BANNER_HEIGHT * open_share)))
    rect.centery = lane_y - 49
    return rect


def banner_tag_rect(playing: pygame.Rect, lane_y: int, perk: tuple[str, ...],
                    open_share: float = 1.0) -> pygame.Rect:
    """The perk's tag, hanging from the band's bottom line."""
    rect = pygame.Rect(0, 0, _perk_width(perk) + 2 * PLATE_PAD, max(1, round(BANNER_TAG_HEIGHT * open_share)))
    rect.midtop = banner_rect(playing, lane_y, open_share).midbottom
    return rect


@lru_cache(maxsize=16)
def _tag_picture(perk: tuple[str, ...]) -> pygame.Surface:
    picture = opaque_surface((_perk_width(perk) + 2 * PLATE_PAD, BANNER_TAG_HEIGHT))
    picture.fill(PLATE_SCORE)
    picture.fill(PLATE_FILL, (2, 0, picture.get_width() - 4, BANNER_TAG_HEIGHT - 2))
    _draw_perk(picture, perk, PLATE_PAD, BANNER_TAG_HEIGHT // 2 - 1)
    return picture


def draw_banner_plate(surface: pygame.Surface, playing: pygame.Rect, lane_y: int, elapsed: int,
                      perk: tuple[str, ...] | None = None, stay_ms: int = BANNER_STAY_MS) -> None:
    """TOUCHDOWN! ``elapsed`` ms into its play: the band opens, the letters flip in one after
    another, and later it all closes onto its middle line. ``perk``'s tag opens and closes
    with it."""
    opened = banner_share(elapsed, stay_ms)
    band = banner_rect(playing, lane_y, opened)
    veil = pygame.Surface(band.size, pygame.SRCALPHA)
    veil.fill(BANNER_FILL)
    surface.blit(veil, band.topleft)
    for top in (band.top, band.bottom - BANNER_RULE):
        pygame.draw.rect(surface, PLATE_SCORE, (band.left, top, band.width, BANNER_RULE))
    font = plain_font(TEXT_120)
    letters = font.render(BANNER_TEXT, False, PLATE_SCORE)
    place = letters.get_rect(center=band.center)
    closing = elapsed - LINE_DRAW_MS >= stay_ms
    if closing:
        blit_flipped(surface, letters, place.topleft, opened)
    else:
        width = place.width // len(BANNER_TEXT)
        for index, scale in enumerate(letter_scales(elapsed)):
            if scale > 0:
                letter = letters.subsurface((index * width, 0, width, place.height))
                blit_flipped(surface, letter, (place.left + index * width, place.top), scale)
    audit_text(BANNER_TEXT, place, band if opened >= 1 else playing)
    if perk is not None:
        tag = banner_tag_rect(playing, lane_y, perk, opened)
        surface.blit(pygame.transform.scale(_tag_picture(perk), tag.size), tag.topleft)
        audit_text(perk_text(perk), tag, tag)


__all__ = ["BANNER_TEXT", "Plate", "banner_rect", "banner_share", "banner_tag_rect", "draw_banner_plate", "draw_plate",
           "letter_scales", "moving_spans", "perk_text", "place_plate", "plate_scale", "plate_size", "result_plate"]
