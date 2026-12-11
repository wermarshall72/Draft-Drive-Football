"""The shop's player popup: one player at a time, larger than a Depth Chart card.

Opened from a position tile (``football_shop_roster``). Prev/next arrows (and
Left/Right) step through all eight players and wrap; Esc, the close button, or a
click outside closes it. The left column shows the sprite, name, and DRAFTED ->
NOW stats (the Depth Chart's MODIFIED values and colors); the right column the
perk, upgrades, coach bonus, and partner, scrolling when it is too tall.
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from src.engine.football_enums import FootballCoachUpgradeKind as K, FootballPosition
from src.engine.football_coaches import coaches_for_assignment
from src.engine.football_run_state import FootballGameControllerState
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_player_catalog import player_type_for_id
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui.coach_art import draw_coach_portrait
from src.ui.football_coach_perks import modifier_text
from src.ui.football_coach_upgrade_details import coach_upgrade_short_line
from src.ui.football_depth_chart import _comparison, player_back_rows
from src.ui.football_player_draft_view import _draft_percentage
from src.ui.football_player_perks import POSITION_SHORT, limit_label, partner_tag, perk_card_line, perk_rules
from src.ui.football_shop_roster import format_power
from src.ui.football_transfer_view import TIER_LABELS, draw_transfer_ribbon
from src.ui.football_ui_kit import (
    blit_text,
    draw_focus_ring,
    draw_stat_value,
    draw_veil,
    match_font,
    mix,
    PaintedButton,
    plain_font,
)
from src.ui.style import (
    MATCH_DIM,
    MATCH_GOLD,
    MATCH_GOOD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_EDGE_SOFT,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    MODIFIER_POSITIVE,
    RADIUS_2,
    RADIUS_6,
    RADIUS_7,
    RADIUS_8,
    RADIUS_9,
    RADIUS_10,
    RADIUS_12,
    RADIUS_16,
    STROKE_1,
    STROKE_2,
    STROKE_3,
    TEXT_10,
    TEXT_11,
    TEXT_12,
    TEXT_13,
    TEXT_14,
    TEXT_15,
    TEXT_16,
    TEXT_18,
    TEXT_19,
    TEXT_20,
    TEXT_28,
)
from src.ui.player_art import draw_draft_player
from src.ui.text import fit_text, wrap_text_lines

POPUP_SIZE = (860, 520)
POPUP_CENTER = (640, 372)
SCROLL_STEP = 40

POSITION_TITLES = {
    FootballPosition.QB: "QUARTERBACK", FootballPosition.RB: "RUNNING BACK",
    FootballPosition.WR: "WIDE RECEIVER", FootballPosition.O_LINE: "O-LINE",
    FootballPosition.D_LINE: "D-LINE", FootballPosition.LINEBACKERS: "LINEBACKERS",
    FootballPosition.CORNERBACKS: "CORNERBACKS", FootballPosition.SAFETIES: "SAFETIES",
}
_PLAYER_WORDS = {
    FootballPosition.QB: "QB", FootballPosition.RB: "RB", FootballPosition.WR: "WR",
    FootballPosition.O_LINE: "O-line", FootballPosition.D_LINE: "D-line",
    FootballPosition.LINEBACKERS: "linebackers", FootballPosition.CORNERBACKS: "cornerbacks",
    FootballPosition.SAFETIES: "safeties",
}
STAT_UPGRADE_KINDS = {
    True: frozenset({K.OFFENSE_POWER_BOOST, K.OFFENSE_VOLATILITY_REDUCTION, K.OFFENSE_STAMINA_BOOST}),
    False: frozenset({K.DEFENSE_POWER_BOOST, K.DEFENSE_VOLATILITY_REDUCTION, K.DEFENSE_STAMINA_BOOST}),
}
OFFENSE_POSITIONS = frozenset(PLAYER_DRAFT_ORDER[:4])


def popup_rect() -> pygame.Rect:
    rect = pygame.Rect((0, 0), POPUP_SIZE)
    rect.center = POPUP_CENTER
    return rect


def step_position(position: FootballPosition, direction: int) -> FootballPosition:
    order = list(PLAYER_DRAFT_ORDER)
    return order[(order.index(position) + direction) % len(order)]


def partner_cards(shop, position: FootballPosition,
                  partner: FootballPosition) -> tuple[int, int, list]:
    """(owned cards that put both players on the field, owned cards on that side,
    their families). Plays for offense, defense calls for defense; bonus cards skip."""
    offense = position in OFFENSE_POSITIONS
    deck = shop.offensive_deck if offense else shop.defensive_deck
    catalog = OFFENSIVE_PLAY_CATALOG if offense else DEFENSIVE_SCHEME_CATALOG
    total = matched = 0
    families: list = []
    for copy in deck:
        definition = catalog.get(copy.card_id)
        if definition is None:
            continue
        total += 1
        if {position, partner} <= set(definition.contributors):
            matched += 1
            if definition.family not in families:
                families.append(definition.family)
    return matched, total, families


def coach_lines(state: FootballGameControllerState, position: FootballPosition) -> tuple:
    """(coach or None, modifier, line, owned stat upgrades on that side)."""
    shop = state.shop
    offense = position in OFFENSE_POSITIONS
    coach = coaches_for_assignment(shop.roster.coach_assignment)[0 if offense else 1]
    modifier = coach.position_modifiers.get(position, 0.0) if coach is not None else 0.0
    side = "Offensive" if offense else "Defensive"
    line = f"{side} coach · {modifier_text(modifier)} power for your {_PLAYER_WORDS[position]}"
    owned = [card for card in shop.owned_coach_upgrades
             if card.coach_upgrade_effect is not None
             and card.coach_upgrade_effect.kind in STAT_UPGRADE_KINDS[offense]]
    return coach, modifier, line, owned


def partner_line(state: FootballGameControllerState, position: FootballPosition) -> tuple[str, bool | None, str]:
    """(partner heading, active or None when there is no partner, detail)."""
    shop = state.shop
    player = shop.roster.players[position]
    player_type = player_type_for_id(player.player_type_id) if player.player_type_id else None
    partner = player_type.partner_position if player_type is not None else None
    if partner is None:
        return "NONE", None, "This player has no partner position."
    partner_player = shop.roster.players[partner]
    partner_type = (player_type_for_id(partner_player.player_type_id)
                    if partner_player.player_type_id else None)
    heading = f"{POSITION_SHORT[partner]} · {(partner_type.name if partner_type else partner_player.name).upper()}"
    matched, total, families = partner_cards(shop, position, partner)
    offense = position in OFFENSE_POSITIONS
    kind = "plays" if offense else "defense calls"
    names = ", ".join(family.label for family in families)
    if families and not offense:
        names = f"stops {names}" if len(families) == 1 else f"stop {names}"
    detail = (f"+10% power when both are on a play. {matched} of your {total} {kind} pair them"
              + (f" ({names})." if families else "."))
    return heading, matched > 0, detail


class PlayerPopup:
    """Which player is open and how far the right column is scrolled."""

    def __init__(self) -> None:
        self.position: FootballPosition | None = None
        self.scroll = 0
        self.max_scroll = 0
        self.rect: pygame.Rect | None = None

    @property
    def is_open(self) -> bool:
        return self.position is not None

    def open(self, position: FootballPosition) -> None:
        self.position, self.scroll, self.max_scroll = position, 0, 0

    def close(self) -> None:
        self.position, self.rect = None, None

    def step(self, direction: int) -> None:
        if self.position is not None:
            self.position = step_position(self.position, direction)
            self.scroll = self.max_scroll = 0

    def handle_scroll(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEWHEEL:
            self.scroll = max(0, min(self.max_scroll, self.scroll - event.y * SCROLL_STEP))
            return True
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN,
                                                          pygame.K_HOME, pygame.K_END):
            page = {pygame.K_PAGEUP: -160, pygame.K_PAGEDOWN: 160}.get(event.key)
            if page is not None:
                self.scroll += page
            else:
                self.scroll = 0 if event.key == pygame.K_HOME else self.max_scroll
            self.scroll = max(0, min(self.max_scroll, self.scroll))
            return True
        return False


# -- drawing -------------------------------------------------------------------------


def _heading(surface: pygame.Surface, x: int, y: int, width: int, text: str) -> int:
    pygame.draw.rect(surface, MATCH_GOLD, (x, y + 3, 3, 12), border_radius=RADIUS_2)
    blit_text(surface, plain_font(TEXT_12), text, MATCH_MUTED, pygame.Rect(x, y, width, 18), topleft=(x + 9, y))
    return y + 20


def _paragraph(surface: pygame.Surface, x: int, y: int, width: int, text: str, font,
               color=MATCH_TEXT) -> int:
    for line in wrap_text_lines(text, font, width):
        blit_text(surface, font, line, color, pygame.Rect(x, y, width, font.get_height()), topleft=(x, y))
        y += font.get_height()
    return y


def _right_column(surface: pygame.Surface, width: int, state: FootballGameControllerState,
                  position: FootballPosition, theme_primary: pygame.Color) -> int:
    """Draw the perk, upgrades, coach bonus, and partner from y=0; returns the height."""
    shop = state.shop
    player = shop.roster.players[position]
    player_type = player_type_for_id(player.player_type_id) if player.player_type_id else None
    box = pygame.Rect(0, 0, width, surface.get_height())
    x, y = 0, _heading(surface, 0, 0, width, "PERK")
    perk = player_type.perk if player_type is not None else None
    if perk is None:
        y = _paragraph(surface, x, y, width, "None", plain_font(TEXT_15))
    else:
        tags = [text for text in (partner_tag(perk), limit_label(perk)) if text]
        tag_font = plain_font(TEXT_11)
        tags_width = sum(tag_font.size(tag)[0] + 18 for tag in tags)
        name_font = plain_font(TEXT_18)
        name = fit_text(perk.name.upper(), name_font, width - tags_width)
        name_rect = blit_text(surface, name_font, name, MATCH_TEXT, box, topleft=(x, y))
        tx = name_rect.right + 10
        for tag in tags:
            chip = pygame.Rect(tx, y + 3, tag_font.size(tag)[0] + 12, 18)
            pygame.draw.rect(surface, MATCH_PANEL, chip, border_radius=RADIUS_6)
            pygame.draw.rect(surface, MATCH_GOLD, chip, STROKE_1, border_radius=RADIUS_6)
            blit_text(surface, tag_font, tag, MATCH_GOLD, chip, center=chip.center)
            tx = chip.right + 6
        y += 26
        y = _paragraph(surface, x, y, width, perk_card_line(perk), plain_font(TEXT_15)) + 2
        y = _paragraph(surface, x, y, width, perk_rules(perk), match_font(TEXT_14, False), MATCH_MUTED)

    y = _heading(surface, x, y + 10, width, "UPGRADES")
    rows = player_back_rows(state, position, False)
    first = rows.index(("head", "UPGRADES")) + 1
    last = rows.index(("head", "PARTNER"))
    for row in rows[first:last]:
        if row[0] == "stat":
            _kind, stat, value, label, color = row
            line = pygame.Rect(x, y, width, 22)
            draw_stat_value(surface, stat, value, line, size=TEXT_16, midleft=line.midleft)
            blit_text(surface, plain_font(TEXT_12), label, color, line, midleft=(x + 90, line.centery))
            y += 22
        else:
            y = _paragraph(surface, x, y, width, row[1], match_font(TEXT_12, False), MATCH_MUTED)

    y = _heading(surface, x, y + 10, width, "COACH BONUS")
    coach, modifier, line, owned = coach_lines(state, position)
    portrait = pygame.Rect(x, y + 2, 40, 44)
    pygame.draw.rect(surface, MATCH_PANEL, portrait, border_radius=RADIUS_6)
    if coach is not None:
        draw_coach_portrait(surface, portrait.inflate(-4, -2), coach.coach_id, theme_primary)
    tx = portrait.right + 10
    text_box = pygame.Rect(tx, y, width - (tx - x), 46)
    name_font = plain_font(TEXT_15)
    blit_text(surface, name_font, fit_text(coach.name.upper() if coach else "NO COACH", name_font, text_box.width),
              MATCH_TEXT, text_box, topleft=(tx, y + 2))
    line_font = match_font(TEXT_13, False)
    blit_text(surface, line_font, fit_text(line, line_font, text_box.width),
              MODIFIER_POSITIVE if modifier > 0 else MATCH_MUTED, text_box, topleft=(tx, y + 23))
    y += 50
    side = "offense" if position in OFFENSE_POSITIONS else "defense"
    if owned:
        for card in owned:
            y = _paragraph(surface, x, y, width, f"{card.name}: {coach_upgrade_short_line(card)}",
                           match_font(TEXT_13, False), MODIFIER_POSITIVE)
    else:
        y = _paragraph(surface, x, y, width, f"No {side} coach upgrades change this player yet.",
                       match_font(TEXT_12, False), MATCH_DIM)

    y = _heading(surface, x, y + 10, width, "PARTNER")
    heading, active, detail = partner_line(state, position)
    chip_font = plain_font(TEXT_11)
    chip_text = None if active is None else ("ACTIVE" if active else "NOT IN YOUR DECK")
    chip_width = chip_font.size(chip_text)[0] + 14 if chip_text else 0
    head_font = plain_font(TEXT_15)
    blit_text(surface, head_font, fit_text(heading, head_font, width - chip_width - 8), MATCH_TEXT, box,
              topleft=(x, y))
    if chip_text:
        chip = pygame.Rect(0, y + 1, chip_width, 18)
        chip.right = width
        pygame.draw.rect(surface, MATCH_GOOD if active else MATCH_PANEL, chip, border_radius=RADIUS_6)
        blit_text(surface, chip_font, chip_text, MATCH_INK if active else MATCH_MUTED, chip, center=chip.center)
    y += 22
    y = _paragraph(surface, x, y, width, detail, match_font(TEXT_13, False), MATCH_MUTED)
    return y


def _paint_arrow(surface: pygame.Surface, button: PaintedButton, hovered: bool, pressed: bool,
                 direction: int, code: str) -> None:
    rect = button.rect.move(0, 2) if pressed else button.rect
    if button.focused:
        draw_focus_ring(surface, rect, 12)
    pygame.draw.rect(surface, MATCH_INK, rect.move(0, 4), border_radius=RADIUS_12)
    fill = mix(MATCH_PANEL_HIGH, MATCH_TEXT, 0.12) if hovered else MATCH_PANEL_HIGH
    pygame.draw.rect(surface, fill, rect, border_radius=RADIUS_12)
    pygame.draw.rect(surface, MATCH_PANEL_EDGE, rect, STROKE_2, border_radius=RADIUS_12)
    cx, cy = rect.centerx, rect.top + 32
    pygame.draw.polygon(surface, MATCH_TEXT, ((cx + 9 * direction, cy), (cx - 7 * direction, cy - 12),
                                              (cx - 7 * direction, cy + 12)))
    blit_text(surface, plain_font(TEXT_13), code, MATCH_MUTED, rect, midtop=(rect.centerx, rect.top + 56))


def _paint_close(surface: pygame.Surface, button: PaintedButton, hovered: bool, pressed: bool) -> None:
    rect = button.rect
    if button.focused:
        draw_focus_ring(surface, rect, 9)
    pygame.draw.rect(surface, mix(MATCH_PANEL, MATCH_TEXT, 0.12) if hovered else MATCH_PANEL, rect,
                     border_radius=RADIUS_9)
    pygame.draw.rect(surface, MATCH_PANEL_EDGE_SOFT, rect, STROKE_2, border_radius=RADIUS_9)
    for sign in (-1, 1):
        pygame.draw.line(surface, MATCH_TEXT, (rect.centerx - 7, rect.centery - 7 * sign),
                         (rect.centerx + 7, rect.centery + 7 * sign), STROKE_3)


def draw_player_popup(
    surface: pygame.Surface,
    state: FootballGameControllerState,
    popup: PlayerPopup,
    theme_primary: pygame.Color,
    on_step: Callable[[int], None],
    on_close: Callable[[], None],
) -> list[PaintedButton]:
    """Draw the open popup over a dimmed shop; returns [prev, next, close]."""
    position = popup.position
    assert position is not None
    shop = state.shop
    player = shop.roster.players[position]
    draw_veil(surface)
    rect = popup_rect()
    popup.rect = rect
    pygame.draw.rect(surface, MATCH_INK, rect.move(0, 6), border_radius=RADIUS_16)
    pygame.draw.rect(surface, MATCH_PANEL_DEEP, rect, border_radius=RADIUS_16)
    pygame.draw.rect(surface, MATCH_PANEL_EDGE, rect, STROKE_2, border_radius=RADIUS_16)
    order = list(PLAYER_DRAFT_ORDER)
    index = order.index(position)
    side = "OFFENSE" if position in OFFENSE_POSITIONS else "DEFENSE"
    blit_text(surface, plain_font(TEXT_28), POSITION_TITLES[position], MATCH_TEXT, rect,
              topleft=(rect.left + 24, rect.top + 14))
    blit_text(surface, match_font(TEXT_13, False), f"{index + 1} OF 8  ·  {side}", MATCH_MUTED, rect,
              topleft=(rect.left + 24, rect.top + 50))

    # Left column: sprite, name, DRAFTED -> NOW stats.
    left = pygame.Rect(rect.left + 44, rect.top + 84, 270, rect.height - 84 - 40)
    tile = pygame.Rect(left.left, left.top, left.width, 200)
    pygame.draw.rect(surface, MATCH_PANEL_HIGH, tile, border_radius=RADIUS_10)
    pygame.draw.rect(surface, MATCH_PANEL_EDGE, tile, STROKE_2, border_radius=RADIUS_10)
    pygame.draw.rect(surface, theme_primary, (tile.left + 14, tile.bottom - 7, tile.width - 28, 3), border_radius=RADIUS_2)
    appearance = state.player_appearances.get(position)
    if appearance is not None:
        draw_draft_player(surface, tile.inflate(-20, -20), appearance, transfer=player.transfer is not None)
    if player.transfer is not None:
        draw_transfer_ribbon(surface, tile, player.transfer)
    y = tile.bottom + 10
    name_font = plain_font(TEXT_20)
    blit_text(surface, name_font, fit_text(player.name.upper(), name_font, left.width), MATCH_TEXT, left,
              topleft=(left.left, y))
    y += 28
    if player.transfer is not None:
        blit_text(surface, plain_font(TEXT_14), TIER_LABELS[player.transfer], MATCH_GOLD, left, topleft=(left.left, y))
        y += 22
    else:
        y += 4
    stats = pygame.Rect(left.left, y, left.width, 112)
    pygame.draw.rect(surface, MATCH_PANEL, stats, border_radius=RADIUS_8)
    small = plain_font(TEXT_11)
    blit_text(surface, small, "DRAFTED", MATCH_DIM, stats, topleft=(stats.left + 12, stats.top + 6))
    blit_text(surface, small, "NOW", MATCH_DIM, stats, topright=(stats.right - 12, stats.top + 6))
    start = state.drafted_players[position]
    now = shop.coached_player_stats(shop.roster, position)
    for row_index, (stat, base, current, percentage) in enumerate((
        ("power", start.power, now[0], False),
        ("volatility", start.volatility, now[1], True),
        ("stamina", start.stamina, now[2], True),
    )):
        row = pygame.Rect(stats.left + 12, stats.top + 24 + row_index * 28, stats.width - 24, 28)
        base_text = _draft_percentage(round(base, 8)) if percentage else f"{base:g}"
        draw_stat_value(surface, stat, base_text, row, size=TEXT_19, midleft=row.midleft)
        shown, color = _comparison(current, base, lower_is_better=stat == "volatility", percentage=percentage)
        if not percentage:
            shown = format_power(current)
        value = blit_text(surface, plain_font(TEXT_19), shown, color, row, midright=row.midright)
        ax, ay = value.left - 12, row.centery
        pygame.draw.line(surface, MATCH_DIM, (ax - 14, ay), (ax - 3, ay), STROKE_2)
        pygame.draw.polygon(surface, MATCH_DIM, ((ax, ay), (ax - 6, ay - 5), (ax - 6, ay + 5)))

    # Right column, scrolled inside its box when it is taller.
    right = pygame.Rect(left.right + 28, rect.top + 84, rect.right - 44 - left.right - 28, left.height)
    canvas = pygame.Surface((right.width, 1200), pygame.SRCALPHA)
    height = _right_column(canvas, right.width - 8, state, position, theme_primary)
    popup.max_scroll = max(0, height - right.height)
    popup.scroll = max(0, min(popup.scroll, popup.max_scroll))
    surface.blit(canvas, right.topleft, pygame.Rect(0, popup.scroll, right.width, right.height))
    if popup.max_scroll:
        track = pygame.Rect(right.right - 3, right.top, 3, right.height)
        pygame.draw.rect(surface, MATCH_PANEL_EDGE_SOFT, track, border_radius=RADIUS_2)
        thumb = max(16, round(track.height * right.height / height))
        top = track.top + round((track.height - thumb) * popup.scroll / popup.max_scroll)
        pygame.draw.rect(surface, MATCH_GOLD, (track.left, top, 3, thumb), border_radius=RADIUS_2)
        if popup.scroll < popup.max_scroll:
            font = plain_font(TEXT_10)
            pill = pygame.Rect(0, 0, font.size("MORE")[0] + 16, 15)
            pill.midbottom = (right.centerx, right.bottom)
            pygame.draw.rect(surface, MATCH_INK, pill, border_radius=RADIUS_7)
            pygame.draw.rect(surface, MATCH_GOLD, pill, STROKE_1, border_radius=RADIUS_7)
            blit_text(surface, font, "MORE", MATCH_GOLD, pill.inflate(2, 2), center=pill.center)

    hint = "LEFT / RIGHT  NEXT PLAYER    ·    ESC  CLOSE"
    blit_text(surface, plain_font(TEXT_12), hint, MATCH_DIM, rect, midbottom=(rect.centerx, rect.bottom - 12))

    buttons: list[PaintedButton] = []
    for direction in (-1, 1):
        neighbour = step_position(position, direction)
        arrow = pygame.Rect(0, 0, 52, 88)
        arrow.center = (rect.left if direction < 0 else rect.right, rect.centery)
        label = "PREVIOUS PLAYER" if direction < 0 else "NEXT PLAYER"
        buttons.append(PaintedButton(
            label, lambda d=direction: on_step(d), arrow, variant="popup",
            painter=lambda s, b, h, p, d=direction, c=POSITION_SHORT[neighbour]: _paint_arrow(s, b, h, p, d, c),
        ))
    close = pygame.Rect(rect.right - 52, rect.top + 16, 34, 34)
    buttons.append(PaintedButton("CLOSE", on_close, close, variant="popup", painter=_paint_close))
    return buttons
