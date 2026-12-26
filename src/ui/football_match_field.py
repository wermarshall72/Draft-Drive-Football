"""Detailed side-view field: turf, end zones, markers, the latest play line, and its result
plate or touchdown banner (``football_match_plate.py``)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import pygame

from src.ui.football_card_tags import scheme_tag, tag_color
from src.ui import pixel
from src.ui.style import (
    TEXT_40,
    TEXT_16,
    CARD_PASS_ART,
    CARD_RUN_ART,
    FIELD_FLASH_GLOW,
    FIELD_CHART_MARGIN,
    FIELD_BALL_1,
    FIELD_DROP_HINT,
    RADIUS_4,
    RADIUS_5,
    RADIUS_8,
    RADIUS_10,
    STROKE_1,
    STROKE_2,
    STROKE_3,
    STROKE_4,
    STROKE_5,
    STROKE_6,
    STROKE_7,
    TEXT_12,
    TEXT_13,
    TEXT_14,
    TEXT_27,
    TEXT_34,
    TURNOVER_MARK,
    FIRST_DOWN_LINE,
    LINE_OF_SCRIMMAGE,
    MATCH_FOCUS,
    MATCH_GOLD,
    MATCH_INK,
    MATCH_PANEL_DEEP,
    MATCH_TEXT,
    PLAY_LINE_CASING,
    PLAY_LINE_OTHER,
    PLAY_LINE_PASS,
    PLAY_LINE_RUN,
    TURF_DARK,
    TURF_LIGHT,
    TURF_LINE,
)
from src.engine.football import FootballMatchState
from src.engine.football_enums import FootballTeamSide
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG
from src.ui.football_ai_team_colors import NEUTRAL_OPPONENT, OpponentColors
from src.ui.football_match_lines import absolute_spot, direction, PlayLine, PlayLineKind
from src.ui.football_ui_kit import audit_text, blit_text, match_font, mix, narrow_shadow, plain_font
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.pixel_font import NARROW_HEIGHT
from src.ui.football_match_plate import (
    Plate, banner_share, draw_banner_plate, draw_plate, place_plate, plate_scale, plate_size,
)
from src.ui.football_match_playback import EVENT_DURATION_MS
from src.ui.football_match_scoreboard import down_text
from src.ui.play_symbols import shield_symbol
from src.ui.surfaces import blit_shrunk, opaque_surface
from src.ui.text import fit_text
from src.ui.theme import readable_ink

FIELD_HEIGHT = 280
END_ZONE_WIDTH = 124  # the mockup's 62 dots

PLAY_LINE_COLORS = {
    PlayLineKind.RUN: PLAY_LINE_RUN,
    PlayLineKind.PASS: PLAY_LINE_PASS,
    PlayLineKind.OTHER: PLAY_LINE_OTHER,
}


@dataclass(frozen=True)
class FieldGeometry:
    frame: pygame.Rect
    turf: pygame.Rect
    left_end_zone: pygame.Rect
    right_end_zone: pygame.Rect
    playing: pygame.Rect

    def x_for(self, absolute_yards: float) -> int:
        return self.playing.left + round(self.playing.width * absolute_yards / 100)

    @property
    def lane_y(self) -> int:
        """The play-line lane sits just below the ball so short gains stay visible."""
        return self.turf.centery + 20

    @property
    def ball_y(self) -> int:
        return self.turf.centery - 4


def field_geometry(rect: pygame.Rect) -> FieldGeometry:
    turf = rect.inflate(-8, -8)
    left = pygame.Rect(turf.left, turf.top, END_ZONE_WIDTH, turf.height)
    right = pygame.Rect(turf.right - END_ZONE_WIDTH, turf.top, END_ZONE_WIDTH, turf.height)
    playing = pygame.Rect(left.right, turf.top, right.left - left.right, turf.height)
    return FieldGeometry(rect, turf, left, right, playing)


@dataclass(frozen=True)
class FieldOverlay:
    """Transient things the playback layer asks the field to show."""

    line: PlayLine | None = None
    line_progress: float = 1.0
    flash_elapsed_ms: int | None = None
    banner: str | None = None
    drop_hint: bool = False
    # A drive chart: one fully drawn row per play. When ``chart_mode`` is set,
    # ``line`` (if any) joins the bottom of the chart as its animating last row.
    chart: tuple[PlayLine, ...] = ()
    chart_mode: bool = False
    # Rows to lay out: one more than the drive while its possession change is held,
    # so that play gets its own row below the drive instead of shifting the others.
    chart_slots: int = 0
    # The current play's result, and how long ago the play began (None: it is over, and
    # its plate stands open).
    plate: Plate | None = None
    plate_elapsed_ms: int | None = None
    # The replay's buttons on the field: the down's tag makes room for them.
    buttons: tuple[pygame.Rect, ...] = ()


@lru_cache(maxsize=4)
def _turf_surface(size: tuple[int, int]) -> pygame.Surface:
    """Static turf (stripes, yard lines, hashes, numbers) for one playing size."""
    width, height = size
    surface = opaque_surface(size)
    surface.fill(TURF_DARK)
    for stripe in range(20):
        if stripe % 2:
            left = round(width * stripe / 20)
            right = round(width * (stripe + 1) / 20)
            pixel.rect(surface, TURF_LIGHT, (left, 0, right - left, height))
    faint = mix(TURF_LINE, TURF_DARK, 0.45)
    for yard in range(0, 101):
        x = round(width * yard / 100)
        if yard % 5 == 0:
            major = yard % 10 == 0
            thickness = STROKE_3 if yard in (0, 100) else STROKE_2 if major else STROKE_1
            color = TURF_LINE if major else mix(TURF_LINE, TURF_DARK, 0.25)
            pygame.draw.line(surface, color, (x, 0), (x, height), thickness)
        else:
            # Sideline ticks and two inner hash rows.
            pygame.draw.line(surface, faint, (x, 3), (x, 9), STROKE_1)
            pygame.draw.line(surface, faint, (x, height - 10), (x, height - 4), STROKE_1)
            for fraction in (0.36, 0.64):
                y = round(height * fraction)
                pygame.draw.line(surface, faint, (x, y - 3), (x, y + 3), STROKE_1)
    number_font = plain_font(TEXT_40)
    for yard in range(10, 100, 10):
        x = round(width * yard / 100)
        value = str(yard if yard <= 50 else 100 - yard)
        for y_fraction in (0.17, 0.83):
            label = number_font.render(value, True, mix(TURF_LINE, TURF_DARK, 0.12))
            surface.blit(label, label.get_rect(center=(x, round(height * y_fraction))))
            # Direction arrows beside the numbers point toward the nearer goal.
            if yard != 50:
                arrow_x = x - 34 if yard < 50 else x + 34
                tip = -1 if yard < 50 else 1
                y = round(height * y_fraction)
                pygame.draw.polygon(
                    surface,
                    mix(TURF_LINE, TURF_DARK, 0.2),
                    ((arrow_x + tip * 6, y), (arrow_x - tip * 4, y - 6), (arrow_x - tip * 4, y + 6)),
                )
    return surface


# End zones (the match mockup): diagonal pixel stripes in the team's color, the name
# in big pixel letters running along the zone.
STRIPE_PERIOD = 10 * pixel.DOT
STRIPE_WIDTH = 3 * pixel.DOT
END_ZONE_NAME_SIZES = (TEXT_40, TEXT_27, TEXT_16, NARROW_HEIGHT)
END_ZONE_NAME_MARGIN = 12


@lru_cache(maxsize=8)
def _stripes(size: tuple[int, int], fill: tuple[int, int, int], stripe: tuple[int, int, int]
             ) -> pygame.Surface:
    """The zone's fill with its diagonal stripes, drawn dot by dot (no smoothing)."""
    width, height = size[0] // pixel.DOT + 1, size[1] // pixel.DOT + 1
    small = opaque_surface((width, height))
    small.fill(fill)
    period, band = STRIPE_PERIOD // pixel.DOT, STRIPE_WIDTH // pixel.DOT
    for y in range(height):
        for x in range(width):
            if (x + y) % period < band:
                small.set_at((x, y), stripe)
    return pygame.transform.scale_by(small, pixel.DOT).subsurface((0, 0, *size)).copy()


def stripe_color(fill: pygame.Color) -> pygame.Color:
    """The stripes: the fill darkened, or lightened when it is already dark."""
    dark = sum(fill[:3]) < 180
    return mix(fill, pygame.Color(255, 255, 255) if dark else MATCH_INK, 0.22 if dark else 0.3)


def _wrap_words(text: str, font: pygame.font.Font, width: int) -> list[str] | None:
    """``text`` broken at spaces into lines ``width`` wide, or None when a word can't fit."""
    lines: list[str] = []
    for word in text.split():
        if font.size(word)[0] > width:
            return None
        if lines and font.size(f"{lines[-1]} {word}")[0] <= width:
            lines[-1] = f"{lines[-1]} {word}"
        else:
            lines.append(word)
    return lines or [text]


def end_zone_name(name: str, length: int, across: int, short: str | None = None,
                  ) -> tuple[pygame.font.Font, list[str]]:
    """(font, lines) lettering a zone: the biggest of ``END_ZONE_NAME_SIZES`` whose
    lines (broken at spaces) are each at most ``length`` long and stack within
    ``across``; the whole name always, falling back to ``short`` only when even the
    narrow font can't hold it."""
    for text in (name, short) if short else (name,):
        words = text.upper()
        for size in END_ZONE_NAME_SIZES:
            font = plain_font(size)
            lines = _wrap_words(words, font, length)
            if lines is None:
                continue
            step = font.get_height() - (2 if size % 9 == 0 else 3)
            if len(lines) * step <= across:
                return font, lines
    font = plain_font(NARROW_HEIGHT)
    return font, [fit_text((short or name).upper(), font, length)]


def _end_zone(
    surface: pygame.Surface, rect: pygame.Rect, fill: pygame.Color, name: str, *, left: bool,
    short: str | None = None,
) -> None:
    """Fill and stripe an end zone and letter it with the team name, running up the
    left zone and down the right one."""
    fill = pygame.Color(fill)
    surface.blit(_stripes(rect.size, tuple(fill[:3]), tuple(stripe_color(fill)[:3])), rect.topleft)
    ink = readable_ink(fill)
    length = rect.height - 2 * END_ZONE_NAME_MARGIN
    across = rect.width - 2 * END_ZONE_NAME_MARGIN
    font, lines = end_zone_name(name, length, across, short)
    step = font.get_height() - (2 if font.get_height() % 9 == 0 else 3)
    block = pygame.Surface((length, len(lines) * step), pygame.SRCALPHA)
    for index, line in enumerate(lines):
        text = font.render(line, False, ink)  # audited below, as placed on the field
        block.blit(text, text.get_rect(midtop=(length // 2, index * step)))
    rotated = pygame.transform.rotate(block, 90 if left else -90)
    surface.blit(rotated, rotated.get_rect(center=rect.center))
    for line in lines:
        audit_text(line, rotated.get_rect(center=rect.center), rect)


def _casing_line(
    surface: pygame.Surface,
    start: tuple[int, int],
    end: tuple[int, int],
    color: pygame.Color,
    width: int,
) -> None:
    pygame.draw.line(surface, PLAY_LINE_CASING, start, end, width + 4)
    for point in (start, end):
        pygame.draw.circle(surface, PLAY_LINE_CASING, point, (width + 4) // 2)
    pygame.draw.line(surface, color, start, end, width)
    for point in (start, end):
        pygame.draw.circle(surface, color, point, width // 2)


def _arrow_head(
    surface: pygame.Surface, tip: tuple[int, int], heading: int, color: pygame.Color,
    *, scale: float = 1.0,
) -> None:
    x, y = tip

    def size(value: float) -> int:
        return max(1, round(value * scale))

    points = ((x + heading * size(7), y), (x - heading * size(7), y - size(9)),
              (x - heading * size(7), y + size(9)))
    pygame.draw.polygon(surface, PLAY_LINE_CASING, points)
    inner = ((x + heading * size(4), y), (x - heading * size(5), y - size(6)),
             (x - heading * size(5), y + size(6)))
    pygame.draw.polygon(surface, color, inner)


def _draw_x(
    surface: pygame.Surface, center: tuple[int, int], size: int, color: pygame.Color,
    *, width: int = 4,
) -> None:
    x, y = center
    for line_width, shade in ((width + 4, PLAY_LINE_CASING), (width, color)):
        pygame.draw.line(surface, shade, (x - size, y - size), (x + size, y + size), line_width)
        pygame.draw.line(surface, shade, (x - size, y + size), (x + size, y - size), line_width)


def _tag(
    surface: pygame.Surface,
    text: str,
    anchor: tuple[int, int],
    fill: pygame.Color,
    *,
    ink: pygame.Color | None = None,
    font_size: int = TEXT_12,
    align: str = "center",
) -> pygame.Rect:
    font = match_font(font_size)
    rect = pygame.Rect((0, 0), font.size(text)).inflate(12, 4)
    if align == "left":
        rect.midleft = anchor
    elif align == "right":
        rect.midright = anchor
    else:
        rect.center = anchor
    pixel.rect(surface, PLAY_LINE_CASING, rect.inflate(2, 2), border_radius=RADIUS_5)
    pixel.rect(surface, fill, rect, border_radius=RADIUS_4)
    blit_text(surface, font, text, ink or readable_ink(fill), rect, center=rect.center)
    return rect


def draw_play_line(
    surface: pygame.Surface,
    geometry: FieldGeometry,
    line: PlayLine,
    progress: float,
) -> tuple[int, int] | None:
    """Draw ``line`` up to ``progress`` and return where its tip currently is."""
    lane = geometry.lane_y
    lengths = [abs(segment.end - segment.start) for segment in line.segments]
    total = sum(lengths)
    budget = total * max(0.0, min(1.0, progress))
    tip: tuple[int, int] | None = None
    for index, (segment, length) in enumerate(zip(line.segments, lengths)):
        if budget <= 0:
            break
        # Returns run in a lane just below the play so overlapping yards stay legible.
        y = lane + index * 16
        drawn = min(length, budget)
        budget -= drawn
        heading = 1 if segment.end >= segment.start else -1
        start_x = geometry.x_for(segment.start)
        end_x = geometry.x_for(segment.start + heading * drawn)
        color = PLAY_LINE_COLORS[segment.kind]
        if index:
            # A short connector shows the return starts where the ball changed hands.
            pygame.draw.line(surface, PLAY_LINE_CASING, (start_x, y - 16), (start_x, y), STROKE_3)
        _casing_line(surface, (start_x, y), (end_x, y), color, 6)
        if index == 0:
            pygame.draw.circle(surface, PLAY_LINE_CASING, (start_x, y), 7)
            pygame.draw.circle(surface, color, (start_x, y), 4)
        if drawn >= length - 0.01 or budget <= 0:
            _arrow_head(surface, (end_x, y), heading, color)
        tip = (end_x, y)
    if progress >= 0.999 and line.incomplete_at is not None:
        _draw_x(surface, (geometry.x_for(line.incomplete_at), lane), 9, PLAY_LINE_PASS)
    return tip


# The possession arrow and its "1ST & 10" tag run along the turf's bottom; rows stay above.
CHART_BOTTOM_CLEAR = 46
CHART_MAX_SPACING = 26


def chart_rows(geometry: FieldGeometry, count: int) -> tuple[list[int], float]:
    """Row y positions for ``count`` chart rows, top to bottom, compressed to fit the turf."""
    if count <= 0:
        return [], CHART_MAX_SPACING
    top = geometry.turf.top + FIELD_CHART_MARGIN
    bottom = geometry.turf.bottom - CHART_BOTTOM_CLEAR
    spacing = CHART_MAX_SPACING if count == 1 else min(CHART_MAX_SPACING, (bottom - top) / (count - 1))
    return [round(top + spacing * index) for index in range(count)], spacing


def draw_drive_chart(
    surface: pygame.Surface,
    geometry: FieldGeometry,
    rows: tuple[PlayLine, ...],
    current: PlayLine | None,
    progress: float,
    *,
    slots: int = 0,
) -> tuple[int, int] | None:
    """Every play of a drive stacked top to bottom: lines and symbols only, no text.

    ``current`` (the possession change, while it animates) is the last row. ``slots``
    reserves rows (the held possession change's own row). Returns the animating
    row's tip.
    """
    lines = list(rows) + ([current] if current is not None else [])
    ys, spacing = chart_rows(geometry, max(len(lines), slots))
    width = max(2, min(6, round(spacing * 0.36)))
    tip = None
    for index, (line, y) in enumerate(zip(lines, ys)):
        animating = current is not None and index == len(lines) - 1
        row_progress = progress if animating else 1.0
        row_tip = _draw_chart_row(surface, geometry, line, y, width, spacing, row_progress)
        if animating:
            tip = row_tip
    return tip


def _draw_chart_row(
    surface: pygame.Surface,
    geometry: FieldGeometry,
    line: PlayLine,
    y: int,
    width: int,
    spacing: float,
    progress: float,
) -> tuple[int, int] | None:
    scale = width / 6
    lengths = [abs(segment.end - segment.start) for segment in line.segments]
    budget = sum(lengths) * max(0.0, min(1.0, progress))
    # A return sits just under its play, inside the row's own space (never on the next row).
    step = max(0, min(8, round(spacing * 0.4), round(spacing / 2 - width)))
    tip: tuple[int, int] | None = None
    for index, (segment, length) in enumerate(zip(line.segments, lengths)):
        if budget <= 0:
            break
        row_y = y + index * step
        drawn = min(length, budget)
        budget -= drawn
        heading = 1 if segment.end >= segment.start else -1
        start_x = geometry.x_for(segment.start)
        end_x = geometry.x_for(segment.start + heading * drawn)
        color = PLAY_LINE_COLORS[segment.kind]
        if index and step:
            pygame.draw.line(surface, PLAY_LINE_CASING, (start_x, row_y - step), (start_x, row_y), STROKE_2)
        _casing_line(surface, (start_x, row_y), (end_x, row_y), color, width)
        if index == 0:
            pygame.draw.circle(surface, PLAY_LINE_CASING, (start_x, row_y), max(2, round(7 * scale)))
            pygame.draw.circle(surface, color, (start_x, row_y), max(1, round(4 * scale)))
        if drawn >= length - 0.01 or budget <= 0:
            _arrow_head(surface, (end_x, row_y), heading, color, scale=max(0.45, scale))
        tip = (end_x, row_y)
    if progress >= 0.999:
        if line.incomplete_at is not None:
            _draw_x(surface, (geometry.x_for(line.incomplete_at), y), max(3, round(9 * scale)),
                    PLAY_LINE_PASS, width=width)
        if line.turnover_at is not None:
            # The ball changed hands here (a symbol only: the chart has no text tags).
            center = (geometry.x_for(line.turnover_at), y)
            pygame.draw.circle(surface, PLAY_LINE_CASING, center, max(3, round(7 * scale)))
            pygame.draw.circle(surface, TURNOVER_MARK, center, max(2, round(5 * scale)))
        if line.flash_end_zone is not None:
            zone = geometry.left_end_zone if line.flash_end_zone <= 0 else geometry.right_end_zone
            pixel.rect(surface, MATCH_FOCUS, zone, STROKE_4)
    return tip


def _draw_ball(surface: pygame.Surface, center: tuple[int, int]) -> None:
    pixel.draw_football(surface, center, FIELD_BALL_1)


def draw_match_field(
    surface: pygame.Surface,
    rect: pygame.Rect,
    match: FootballMatchState,
    team_color: pygame.Color,
    overlay: FieldOverlay,
    *,
    human_scheme_highlight: bool,
    kickoff_pending: bool = False,
    opponent: OpponentColors = NEUTRAL_OPPONENT,
    opponent_short: str | None = None,
) -> FieldGeometry:
    geometry = field_geometry(rect)
    pixel.rect(surface, MATCH_INK, rect)
    surface.blit(_turf_surface(geometry.playing.size), geometry.playing.topleft)
    _end_zone(surface, geometry.left_end_zone, team_color, match.team_a.team_name, left=True)
    _end_zone(surface, geometry.right_end_zone, opponent.primary, match.team_b.team_name,
              left=False, short=opponent_short)
    for x in (geometry.playing.left, geometry.playing.right):
        pygame.draw.line(surface, TURF_LINE, (x, geometry.turf.top), (x, geometry.turf.bottom), STROKE_3)

    flash = overlay.line.flash_end_zone if overlay.line is not None else None
    if flash is not None and overlay.flash_elapsed_ms is not None and overlay.line_progress >= 1:
        elapsed = overlay.flash_elapsed_ms
        if elapsed < EVENT_DURATION_MS:
            zone = geometry.left_end_zone if flash <= 0 else geometry.right_end_zone
            strength = 0.5 + 0.5 * math.sin(elapsed / EVENT_DURATION_MS * math.tau * 2 - math.pi / 2)
            glow = pygame.Surface(zone.size, pygame.SRCALPHA)
            glow.fill((*FIELD_FLASH_GLOW, round(40 + 120 * strength)))
            surface.blit(glow, zone.topleft)
            pixel.rect(surface, MATCH_FOCUS, zone, STROKE_4)

    side = match.possession
    offense_abs = absolute_spot(side, match.offense_field_position)
    in_progress = (
        match.status.value != "completed" and match.conversion_team is None and not kickoff_pending
    )
    los_x = geometry.x_for(offense_abs)
    if in_progress:
        gain_abs = absolute_spot(side, min(100.0, match.offense_field_position + match.yards_to_go))
        gain_x = geometry.x_for(gain_abs)
        if match.offense_field_position + match.yards_to_go < 99.95:
            pygame.draw.line(surface, PLAY_LINE_CASING, (gain_x, geometry.turf.top), (gain_x, geometry.turf.bottom), STROKE_6)
            pygame.draw.line(surface, FIRST_DOWN_LINE, (gain_x, geometry.turf.top), (gain_x, geometry.turf.bottom), STROKE_3)
        pygame.draw.line(surface, PLAY_LINE_CASING, (los_x, geometry.turf.top), (los_x, geometry.turf.bottom), STROKE_5)
        pygame.draw.line(surface, LINE_OF_SCRIMMAGE, (los_x, geometry.turf.top), (los_x, geometry.turf.bottom), STROKE_3)
        marker = _down_marker(geometry, los_x)
        pixel.rect(surface, PLAY_LINE_CASING, marker)
        pixel.rect(surface, MATCH_TEXT, marker.inflate(-4, -4))
        down = plain_font(TEXT_16).render(str(match.down), True, MATCH_INK)
        surface.blit(down, down.get_rect(center=marker.center))

    tip = None
    if overlay.chart_mode:
        tip = draw_drive_chart(surface, geometry, overlay.chart, overlay.line, overlay.line_progress,
                               slots=overlay.chart_slots)
    elif overlay.line is not None:
        tip = draw_play_line(surface, geometry, overlay.line, overlay.line_progress)
    ball_center = (los_x, geometry.ball_y)
    if overlay.line is not None and overlay.line_progress < 1 and tip is not None:
        ball_center = (tip[0], geometry.ball_y)
    _draw_ball(surface, ball_center)
    if in_progress:
        heading = direction(side)
        tag = down_tag_rect(geometry, match, overlay.buttons)
        arrow_y = tag.centery
        color = team_color if side is FootballTeamSide.TEAM_A else opponent.accent
        tip_x = los_x + heading * 34
        pygame.draw.line(surface, PLAY_LINE_CASING, (los_x, arrow_y), (tip_x, arrow_y), STROKE_7)
        pygame.draw.line(surface, MATCH_TEXT, (los_x, arrow_y), (tip_x, arrow_y), STROKE_3)
        _arrow_head(surface, (tip_x, arrow_y), heading, color)
        _tag(
            surface,
            down_text(match),
            (los_x - heading * 8, arrow_y),
            MATCH_PANEL_DEEP,
            ink=MATCH_TEXT,
            align="right" if heading > 0 else "left",
        )

    if overlay.plate is not None:
        _draw_result(surface, geometry, match, overlay, los_x, in_progress)
    if not kickoff_pending:
        _draw_scheme_tag(surface, geometry, match, human_scheme_highlight)
    if overlay.banner:
        _draw_banner(surface, geometry, overlay.banner)
    if overlay.drop_hint:
        hint = pygame.Surface(rect.size, pygame.SRCALPHA)
        hint.fill(FIELD_DROP_HINT)
        surface.blit(hint, rect.topleft)
        pixel.rect(surface, MATCH_FOCUS, rect, STROKE_3, border_radius=RADIUS_10)
        _tag(surface, "RELEASE TO PLAY", (rect.centerx, rect.top + 22), MATCH_FOCUS,
             ink=MATCH_INK, font_size=TEXT_14)
    return geometry


def _down_marker(geometry: FieldGeometry, los_x: int) -> pygame.Rect:
    marker = pygame.Rect(0, 0, 26, 26)
    marker.midtop = (los_x, geometry.turf.top + 8)
    return marker


DOWN_TAG_RAISED = 50  # the down's tag above the turf's bottom, over the replay's buttons


def down_tag_rect(
    geometry: FieldGeometry, match: FootballMatchState, buttons: tuple[pygame.Rect, ...] = (),
) -> pygame.Rect:
    """The possession arrow and its "1ST & 10" tag: along the turf's bottom, or just above
    the replay's buttons where they would cover it."""
    heading = direction(match.possession)
    x = geometry.x_for(absolute_spot(match.possession, match.offense_field_position))
    width = match_font(TEXT_12).size(down_text(match))[0] + 14
    rect = pygame.Rect(0, 0, width + 8 + 34 + 8, match_font(TEXT_12).get_height() + 6)
    rect.midleft = (x - 8 - width if heading > 0 else x - 34 - 8, geometry.turf.bottom - 26)
    if rect.collidelist(buttons) >= 0:
        rect.centery = geometry.turf.bottom - DOWN_TAG_RAISED
    return rect


def _draw_result(
    surface: pygame.Surface, geometry: FieldGeometry, match: FootballMatchState,
    overlay: FieldOverlay, los_x: int, in_progress: bool,
) -> None:
    """The play's plate over its arrow's tip, or the TOUCHDOWN! banner in its place."""
    plate, elapsed = overlay.plate, overlay.plate_elapsed_ms
    assert plate is not None
    if plate.touchdown and banner_share(elapsed, plate.stay_ms) > 0:
        draw_banner_plate(surface, geometry.playing, geometry.lane_y, elapsed, plate.perk,
                          plate.stay_ms)
        return
    scale = plate_scale(plate, elapsed)
    if scale > 0:
        plate, rect = fit_plate(geometry, match, overlay, los_x, in_progress)
        draw_plate(surface, plate, rect, scale)


def plate_rect(
    geometry: FieldGeometry, match: FootballMatchState, overlay: FieldOverlay,
    los_x: int, in_progress: bool,
) -> pygame.Rect:
    """Where the plate goes (``fit_plate``)."""
    return fit_plate(geometry, match, overlay, los_x, in_progress)[1]


def fit_plate(
    geometry: FieldGeometry, match: FootballMatchState, overlay: FieldOverlay,
    los_x: int, in_progress: bool,
) -> tuple[Plate, pygame.Rect]:
    """The plate as shown and where it goes: the nearest free spot. The lead's face, then
    their position, are left out where they would push it onto something; the result itself
    always shows."""
    plate = overlay.plate
    assert plate is not None
    lane, taken, rows_taken = geometry.lane_y, [], []
    half = 9
    if overlay.chart_mode:
        rows = len(overlay.chart) + (overlay.line is not None)
        ys, spacing = chart_rows(geometry, max(rows, overlay.chart_slots))
        lane = ys[max(0, min(rows, len(ys)) - 1)] if ys else lane
        half = max(9, round(spacing / 2))
        rows_taken = [_chart_row_rect(geometry, row, y, spacing) for row, y in zip(overlay.chart, ys)]
    if overlay.chart_mode or plate.perk is not None or plate.lead is not None:
        xs = [geometry.x_for(plate.tip)]
        if overlay.line is not None:
            xs += [geometry.x_for(yard) for part in overlay.line.segments for yard in (part.start, part.end)]
        taken.append(pygame.Rect(min(xs) - 10, lane - 9, max(xs) - min(xs) + 20, 9 + half))
        ball = pygame.Rect(0, 0, 34, 20)
        ball.center = (los_x, geometry.ball_y)
        taken += [ball, *overlay.buttons]
        if in_progress:
            taken += [_down_marker(geometry, los_x), down_tag_rect(geometry, match, overlay.buttons)]
        scheme = scheme_tag_rect(geometry, match)
        taken += [scheme] if scheme is not None else []

    def place(shown: Plate) -> tuple[pygame.Rect, int]:
        """Its spot, and how much of the older plays it covers there."""
        rect = place_plate(plate_size(shown.text, shown.perk, shown.lead, shown.face), geometry.x_for(shown.tip),
                           lane, geometry.playing, taken, rows_taken)
        parts = [rect.clip(row) for row in rows_taken]
        return rect, sum(part.width * part.height for part in parts)

    *longer, bare = plate.shorter()
    if longer:
        least = place(bare)[1]
        for shown in longer:
            rect, covered = place(shown)
            if covered <= least and rect.collidelist(taken) < 0 and geometry.playing.contains(rect):
                return shown, rect
    return bare, place(bare)[0]


def _chart_row_rect(geometry: FieldGeometry, line: PlayLine, y: int, spacing: float) -> pygame.Rect:
    """The room one row of the drive chart takes (``_draw_chart_row``), marks and return included."""
    width = max(2, min(6, round(spacing * 0.36)))
    reach = max(3, round(9 * width / 6))
    step = max(0, min(8, round(spacing * 0.4), round(spacing / 2 - width)))
    marks = [mark for mark in (line.incomplete_at, line.turnover_at, line.blocked_at) if mark is not None]
    xs = [geometry.x_for(yard) for yard in
          (*marks, *(yard for part in line.segments for yard in (part.start, part.end)))]
    if not xs:
        return pygame.Rect(geometry.playing.left, y, 0, 0)
    drop = step * max(0, len(line.segments) - 1)
    return pygame.Rect(min(xs) - reach, y - reach, max(xs) - min(xs) + 2 * reach, 2 * reach + drop)


def _scheme_tags(geometry: FieldGeometry, match: FootballMatchState) -> list[tuple]:
    """YOUR DEFENSE and its effect's tag as (text, rect, ink), or none while they don't show
    (the rival's defense call is secret). The first's ink is the position of its lead. They hang from the turf's top right corner, or
    left of the down marker when the ball is there."""
    scheme = match.current_drive_defensive_scheme
    if (scheme is None or match.conversion_team is not None
            or match.possession is not FootballTeamSide.TEAM_B):
        return []
    definition = DEFENSIVE_SCHEME_CATALOG[scheme.value]
    font = match_font(TEXT_13)
    name = fit_text(f"YOUR {definition.name.upper()}", font, geometry.playing.width // 2)
    effect = scheme_tag(definition, match, in_force=True)  # your own call's tag (steps 22D-E)
    code = POSITION_SHORT[definition.lead]
    code_width = font.size(code)[0] + 10
    lines = [(name, code)] + ([(effect.text, tag_color(effect))] if effect is not None else [])
    los_x = geometry.x_for(absolute_spot(match.possession, match.offense_field_position))
    marker = _down_marker(geometry, los_x).inflate(2 * SCHEME_TAG_GAP, 0)
    tags: list[tuple] = []
    for right in (geometry.playing.right - 10, marker.left):
        tags, middle = [], geometry.turf.top + 18
        for text, ink in lines:
            rect = pygame.Rect((0, 0), font.size(text)).inflate(12, 4)
            if ink is code:
                rect.inflate_ip(0, 2)
                rect.width += code_width + SCHEME_SYMBOL
            rect.midright = (right, middle)
            tags.append((text, rect, ink))
            middle = rect.bottom + 12
        if marker.collidelist([rect for _text, rect, _ink in tags]) < 0:
            break
    return tags


SCHEME_SYMBOL = 22  # the shield's room at the front of YOUR DEFENSE
SCHEME_TAG_GAP = 8  # between YOUR DEFENSE and the down marker


def scheme_tag_rect(geometry: FieldGeometry, match: FootballMatchState) -> pygame.Rect | None:
    """The room YOUR DEFENSE and its effect's tag take, or None while they don't show."""
    rects = [rect for _text, rect, _ink in _scheme_tags(geometry, match)]
    return rects[0].unionall(rects[1:]).inflate(4, 4) if rects else None


def _draw_scheme_tag(
    surface: pygame.Surface,
    geometry: FieldGeometry,
    match: FootballMatchState,
    human_highlight: bool,
) -> None:
    font = match_font(TEXT_13)
    for text, rect, ink in _scheme_tags(geometry, match):
        if not isinstance(ink, str):
            _tag(surface, text, rect.midright, MATCH_PANEL_DEEP, ink=ink, font_size=TEXT_13, align="right")
            continue
        # Like the call's card: its color, and its lead's position on gold at the end.
        family = DEFENSIVE_SCHEME_CATALOG[match.current_drive_defensive_scheme.value].family
        color = CARD_RUN_ART if family.is_run else CARD_PASS_ART
        pixel.rect(surface, PLAY_LINE_CASING, rect.inflate(4, 4), border_radius=RADIUS_5)
        surface.fill(color if human_highlight else MATCH_PANEL_DEEP, rect)
        code = pygame.Rect(0, rect.top, font.size(ink)[0] + 10, rect.height)
        code.right = rect.right
        surface.fill(MATCH_GOLD, code)
        words = pygame.Rect(rect.left + SCHEME_SYMBOL, rect.top, code.left - rect.left - SCHEME_SYMBOL, rect.height)
        shield = shield_symbol(family, rect.height)
        blit_shrunk(surface, shield, shield.get_rect(center=(rect.left + SCHEME_SYMBOL // 2 + 2, rect.centery)))
        narrow_shadow(surface, font, text, center=words.center)
        blit_text(surface, font, text, MATCH_TEXT, words, center=words.center)
        blit_text(surface, font, ink, MATCH_INK, code, center=code.center)


def _draw_banner(surface: pygame.Surface, geometry: FieldGeometry, text: str) -> None:
    font = plain_font(TEXT_34)
    rendered = font.render(text, True, MATCH_INK)
    band = pygame.Rect(0, 0, rendered.get_width() + 80, 52)
    band.center = (geometry.turf.centerx, geometry.turf.bottom - 64)  # clear of the result plate
    pixel.rect(surface, PLAY_LINE_CASING, band.inflate(6, 6), border_radius=RADIUS_10)
    pixel.rect(surface, MATCH_FOCUS, band, border_radius=RADIUS_8)
    surface.blit(rendered, rendered.get_rect(center=band.center))
