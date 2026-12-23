"""Compact, read-only view of the current run's staff and roster."""

import math
from collections.abc import Callable
from functools import lru_cache

import pygame

from src.engine.football_enums import FootballPosition, FootballTeamSide
from src.engine.football_coaches import coaches_for_assignment
from src.engine.football_run_state import FootballGameControllerState
from src.engine.football_player_catalog import grows_each_game, player_growth, player_type_for_id
from src.engine.football_shop_models import (
    player_upgrade_stat_value,
    SPONSOR_AP,
    FootballUpgradeDuration,
    FootballUpgradeStat,
)
from src.engine.football_team_builder import PLAYER_DRAFT_ORDER
from src.ui import pixel
from src.ui.coach_art import draw_coach_portrait
from src.ui.coach_upgrade_art import upgrade_picture
from src.ui.football_coach_upgrade_details import (
    coach_upgrade_area,
    coach_upgrade_short_line,
    coach_upgrade_status,
)
from src.ui.pixel_font import NARROW_HEIGHT
from src.ui.football_coach_perks import coach_modifier_rows, coach_perk_short, modifier_text
from src.ui.football_display import _POSITION_LABELS
from src.ui.football_player_draft_view import (
    VOLATILITY_BAR_FULL,
    _draft_percentage,
    draw_perk_heading,
    perk_heading_extra,
)
from src.ui.football_player_perks import POSITION_SHORT, limit_label, perk_card_line, perk_rules
from src.ui.football_match_perks import perk_status_for
from src.ui.football_player_upgrade_details import stat_value
from src.ui.football_shop_review import ShopReviewInteraction
from src.ui.stat_text import format_power, format_power_change
from src.ui.player_art import draw_draft_player
from src.ui.football_transfer_view import TIER_LABELS, draw_transfer_ribbon
from src.ui.text import fit_text, wrap_text_lines
from src.ui.theme import Theme
from src.ui.widgets import Button
from src.ui.football_ui_kit import (
    fitted,
    asset_icon,
    blit_text,
    blit_title,
    draw_gold_disc,
    draw_popup_button,
    draw_popup_panel,
    draw_stat_value,
    draw_veil,
    fit_wrapped,
    fitting_font,
    narrow_font,
    match_font,
    PaintedButton,
    plain_font,
    rarity_color,
    rarity_label,
    smooth_icon,
)
from src.ui.motion import TitleFlip
from src.ui.style import (
    MODIFIER_NEGATIVE as _NEGATIVE,
    MODIFIER_NEUTRAL as _NEUTRAL,
    MODIFIER_POSITIVE as _POSITIVE,
    CYAN,
    DIM,
    GREEN,
    RED_TEXT,
    YELLOW,
    ORANGE,
    YEL_DK,
    MATCH_DANGER,
    MATCH_DIM,
    MATCH_FOCUS,
    MATCH_GOLD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_EDGE_SOFT,
    MATCH_TEXT,
    RADIUS_2,
    RADIUS_6,
    RADIUS_7,
    RADIUS_8,
    STROKE_1,
    STROKE_2,
    TEXT_10,
    TEXT_11,
    TEXT_12,
    TEXT_13,
    TEXT_14,
    TEXT_15,
    TEXT_16,
    TEXT_17,
    TEXT_30,
    MATCH_PANEL,
    TURF_BACK_TEXT,
)
from src.ui.stat_icons import stat_icon
from src.ui.football_match_energy import draw_energy_row, human_energy


def modified_player_stats(state: FootballGameControllerState, position: FootballPosition) -> tuple[float, float, float]:
    """Return coached contribution power (fresh: no energy loss) and effective
    volatility/stamina."""
    shop = state.shop
    if shop is None:
        raise RuntimeError("The controller did not provide the active shop state.")
    return shop.coached_player_stats(shop.roster, position)


class DepthChartButton(PaintedButton):
    """Depth Chart controls use the shared match-strip button style."""


def _comparison(value: float, base: float, *, lower_is_better: bool, percentage: bool) -> tuple[str, pygame.Color]:
    delta = round(value - base, 8)
    beneficial = -delta if lower_is_better else delta
    color = _POSITIVE if beneficial > 0 else _NEGATIVE if beneficial < 0 else _NEUTRAL
    # Power reads to one decimal, as on the shop's position tiles.
    displayed = _draft_percentage(round(value, 8)) if percentage else format_power(value)
    return displayed, color


def _kit_panel(surface: pygame.Surface, rect: pygame.Rect, title: str,
               note: str | None = None) -> None:
    pixel.panel(surface, rect)
    title_rect = blit_text(surface, plain_font(TEXT_17), title, MATCH_TEXT, rect, midleft=(rect.left + 14, rect.top + 20))
    if note:
        font = plain_font(TEXT_12)
        box = pygame.Rect(title_rect.right + 12, rect.top + 6, rect.right - title_rect.right - 26, 24)
        blit_text(surface, *fitted(font, note, box.width), MATCH_GOLD, box,
                  midright=(box.right, box.centery))


def _staff_card(surface: pygame.Surface, rect: pygame.Rect, side: str, coach, theme: Theme) -> None:
    pixel.bevel(surface, rect, MATCH_PANEL, MATCH_PANEL_EDGE, edge=2)
    inner = rect.inflate(-20, -16)
    offense = side == "OFFENSE"
    mark = pixel.draw_icon(surface, "sword" if offense else "shield", midleft=(inner.left, inner.top + 8))
    blit_text(surface, plain_font(TEXT_11), side, ORANGE if offense else CYAN,
              inner, midleft=(mark.right + 6, inner.top + 8))
    name = coach.name.upper() if coach is not None else "NO COACH"
    blit_text(surface, plain_font(TEXT_17), fit_text(name, plain_font(TEXT_17), inner.width - FLIP_SIZE - 6), MATCH_TEXT,
              inner, topleft=(inner.left, inner.top + 18))
    # The short perk line needs one compact strip; the portrait and modifiers get the rest.
    perk = pygame.Rect(inner.left, inner.bottom - 46, inner.width, 46)
    portrait_height = max(64, min(132, perk.top - 10 - (inner.top + 40)))
    portrait = pygame.Rect(inner.left, inner.top + 40, 96, portrait_height)
    pixel.portrait_box(surface, portrait)
    if coach is not None:
        draw_coach_portrait(surface, portrait.inflate(-6, -4), coach.coach_id, theme.primary)
    items = coach_modifier_rows(coach) if coach is not None else ()
    row_step = min(28, portrait.height // 4)
    mods = pygame.Rect(portrait.right + 12, 0, inner.right - portrait.right - 12, row_step * 4)
    mods.centery = portrait.centery
    row_font = plain_font(TEXT_15)
    for row, (position_label, value) in enumerate(items[:4]):
        y = mods.top + row * row_step + (row_step - 23) // 2
        color = _POSITIVE if value > 0 else _NEGATIVE if value < 0 else _NEUTRAL
        blit_text(surface, plain_font(TEXT_13, False), fit_text(position_label, plain_font(TEXT_13, False), mods.width - 52),
                  MATCH_MUTED, mods, topleft=(mods.left, y + 2))
        blit_text(surface, row_font, modifier_text(value), color, mods, topright=(mods.right, y))
    pixel.inset(surface, perk)
    blit_text(surface, plain_font(TEXT_10), "COACH PERK", MATCH_MUTED, perk, topleft=(perk.left + 8, perk.top + 5))
    box = pygame.Rect(perk.left + 8, perk.top + 20, perk.width - 16, perk.height - 24)
    font, lines = fit_wrapped(coach_perk_short(coach), box.width, (TEXT_13, TEXT_12, TEXT_11), 1)
    blit_text(surface, font, lines[0], MATCH_TEXT, perk, topleft=(box.left, box.top))


def _draw_staff(surface: pygame.Surface, rect: pygame.Rect, state: FootballGameControllerState,
                theme: Theme, interaction: ShopReviewInteraction | None = None,
                flips: list[Button] | None = None) -> int:
    shop = state.shop
    if shop is None:
        raise RuntimeError("The controller did not provide the active shop state.")
    coaches = coaches_for_assignment(shop.roster.coach_assignment)
    _kit_panel(surface, rect, "COACHING STAFF")
    top = rect.top + 36
    height = (rect.bottom - 10 - top - 10) // 2
    for index, (side, coach) in enumerate(zip(("OFFENSE", "DEFENSE"), coaches)):
        card = pygame.Rect(rect.left + 10, top + index * (height + 10), rect.width - 20, height)
        key = ("coach", side)
        _flippable(
            surface, card, key, interaction,
            lambda target, r, side=side, coach=coach: _staff_card(target, r, side, coach, theme),
            lambda target, r, live=True, side=side, coach=coach: _staff_back(
                target, r, side, coach, shop, interaction if live else None),
            id(shop),
        )
        if flips is not None and interaction is not None:
            flips.append(_flip_button(f"FLIP {side} COACH", key, card, interaction))
    return rect.height


def _match_wording(text: str, in_match: bool) -> str:
    """During a match the pending temporary upgrades are the ones in effect."""
    if not in_match:
        return text
    return (text.replace("PENDING NEXT MATCH", "ACTIVE THIS MATCH").replace("next match", "this match")
            .replace("NEXT MATCH", "THIS MATCH"))


def _pending_badges(shop, position: FootballPosition) -> list[tuple[str, str]]:
    totals: dict[FootballUpgradeStat, float] = {}
    for upgrade in shop.pending_player_upgrades:
        if upgrade.position is position:
            totals[upgrade.stat] = totals.get(upgrade.stat, 0) + upgrade.amount
    badges = []
    for stat, amount in totals.items():
        if stat is FootballUpgradeStat.POWER:
            badges.append(("power", format_power_change(amount)))
        elif stat is FootballUpgradeStat.STAMINA:
            badges.append(("stamina", f"+{round(amount * 100, 4):g}%"))
        else:
            badges.append(("volatility", f"-{round(amount * 100, 4):g}%"))
    return badges


CARD_LINE_STEP = 14  # a card's perk lines sit a little closer than the font's own
CARD_STRIP = 30  # the name strip across a roster card's top
CARD_INSET = 10
STATS_HEIGHT = 58  # POWER, VOLATILITY, STAMINA: three rows
CARD_GAP = 3  # between a card's blocks
PERK_HEADING = 18
MIN_PORTRAIT = 40
MAX_PORTRAIT = 84
STAT_ROW_GAP = 8  # between a stat row's label, bar, and value


def _perk_status(state: FootballGameControllerState, perk, in_match: bool,
                 position: FootballPosition | None = None) -> str | None:
    if perk is not None and position is not None:
        # Late Bloomer: how much it has grown this run, in and out of a match.
        grown = growth_status(state.shop.roster.players[position])
        if grown is not None:
            return grown
    if perk is None or not in_match or state.match is None:
        return None
    return perk_status_for(state.match, FootballTeamSide.TEAM_A, perk.kind)


def growth_status(player) -> str | None:
    """'GREW +3' for a growing player (Late Bloomer, plan step 22G), else None."""
    if not grows_each_game(player):
        return None
    return f"GREW +{player_growth(player):g}"


def growth_line(player) -> str | None:
    """The Depth Chart / popup sentence on a growing player's growth so far."""
    if not grows_each_game(player):
        return None
    games = player.games_played
    return (f"Grown +{player_growth(player):g} power over {games} "
            f"game{'s' if games != 1 else ''} this run (in the power shown).")


def _card_perk(state: FootballGameControllerState, position: FootballPosition):
    player = state.shop.roster.players[position]
    return player_type_for_id(player.player_type_id).perk if player.player_type_id else None


def _heading_extra(state: FootballGameControllerState, position: FootballPosition, in_match: bool,
                   width: int) -> int:
    """Extra height the position's perk heading needs when its tags stack."""
    perk = _card_perk(state, position)
    if perk is None:
        return 0
    return perk_heading_extra(perk, _perk_status(state, perk, in_match, position), width)


def perk_block_height(state: FootballGameControllerState, position: FootballPosition, in_match: bool,
                      width: int) -> int:
    """The perk heading and its whole card line (never cut), as a card front draws them."""
    perk = _card_perk(state, position)
    if perk is None:
        return PERK_HEADING
    _font, lines = fit_wrapped(perk_card_line(perk), width - 4, (TEXT_11,), 99)
    heading = width - pixel.icon("star").get_width() - 6
    return PERK_HEADING + _heading_extra(state, position, in_match, heading) + len(lines) * CARD_LINE_STEP


def portrait_height(card_height: int, perk_room: int) -> int:
    """The portrait gets what the strip, stats, and the tallest perk leave."""
    fixed = CARD_STRIP + 4 + 2 * CARD_GAP + STATS_HEIGHT + perk_room + 6
    return max(MIN_PORTRAIT, min(MAX_PORTRAIT, card_height - fixed))


def name_room(card_width: int, tag_text: str) -> int:
    tag = plain_font(TEXT_16).size(tag_text)[0] + 8
    return card_width - 2 * CARD_INSET - tag - 6


def roster_name_size(state: FootballGameControllerState, card_width: int) -> int:
    """One name size for the whole roster: the 5x7 font when every name fits, else the
    narrow font (names are never cut)."""
    players = state.shop.roster.players
    fits = all(plain_font(TEXT_16).size(players[position].name.upper())[0]
               <= name_room(card_width, POSITION_SHORT[position]) for position in PLAYER_DRAFT_ORDER)
    return TEXT_16 if fits else NARROW_HEIGHT


def _name_strip(surface: pygame.Surface, card: pygame.Rect, name: str, tag_text: str,
                size: int = TEXT_16) -> None:
    """The player's name and short position tag on the card's title strip."""
    middle = card.top + CARD_STRIP // 2 + 2
    tag_font = plain_font(TEXT_16)
    tag = pygame.Rect(0, 0, tag_font.size(tag_text)[0] + 8, 22)
    tag.midright = (card.right - CARD_INSET, middle)
    pixel.rect(surface, MATCH_PANEL_DEEP, tag, border_radius=RADIUS_7)
    blit_text(surface, tag_font, tag_text, MATCH_TEXT, tag, center=(tag.centerx, tag.centery + 1))
    room = pygame.Rect(card.left + CARD_INSET, card.top, tag.left - 6 - card.left - CARD_INSET, CARD_STRIP + 4)
    blit_text(surface, fitting_font(name, room.width, size), name, MATCH_TEXT, room,
              midleft=(room.left, middle + 1))


def _stat_rows(surface: pygame.Surface, box: pygame.Rect, start, values, modified: bool) -> None:
    """The draft's stat box: POWER, VOLATILITY, and STAMINA, each an icon and its word,
    then (volatility and stamina) a bar and the value. MODIFIED STATS shows the
    starting value, an arrow, and the modified one in its comparison color."""
    pixel.inset(surface, box)
    inner = box.inflate(-16, 0)
    font, small = plain_font(TEXT_16), narrow_font()
    line = font.get_height()
    step = (box.height - 4 - line) // 2
    first = box.top + (box.height - line - 2 * step) // 2
    rows = (
        ("power", "POWER", ORANGE, start.power, values[0], False, None),
        ("volatility", "VOLATILITY", RED_TEXT, start.volatility, values[1], True, VOLATILITY_BAR_FULL),
        ("stamina", "STAMINA", GREEN, start.stamina, values[2], True, 1.0),
    )
    icons = [stat_icon(stat, 12) for stat, *_rest in rows]
    label_left = inner.left + max(icon.get_width() for icon in icons) + 6
    labels_right = label_left + max(small.size(label)[0] for _s, label, *_r in rows)
    for index, ((stat, label, color, base, current, percentage, full), icon) in enumerate(zip(rows, icons)):
        top = first + index * step
        surface.blit(icon, icon.get_rect(midleft=(inner.left, top + line // 2)))
        blit_text(surface, small, label, color, box, midleft=(label_left, top + line // 2))
        base_text = _draft_percentage(round(base, 8)) if percentage else format_power(base)
        pieces = [(base_text, MATCH_TEXT)]
        if modified:
            shown, shown_color = _comparison(current, base, lower_is_better=stat == "volatility",
                                             percentage=percentage)
            pieces = [(base_text, MATCH_MUTED), ("->", MATCH_MUTED), (shown, shown_color)]
        value_font = font
        width = sum(value_font.size(text)[0] for text, _c in pieces) + 4 * (len(pieces) - 1)
        bar_room = inner.right - width - STAT_ROW_GAP - (labels_right + STAT_ROW_GAP)
        if full is not None and bar_room < 40 or width > inner.right - labels_right - STAT_ROW_GAP:
            value_font = small
            width = sum(value_font.size(text)[0] for text, _c in pieces) + 4 * (len(pieces) - 1)
        x = inner.right - width
        for text, text_color in pieces:
            drawn = blit_text(surface, value_font, text, text_color, box, midleft=(x, top + line // 2 + 1))
            x = drawn.right + 4
        if full is not None:
            bar_left = labels_right + STAT_ROW_GAP
            bar = pygame.Rect(bar_left, top + line // 2 - 5, inner.right - width - STAT_ROW_GAP - bar_left, 10)
            if bar.width >= 12:
                pixel.stat_bar(surface, bar, min(1.0, (current if modified else base) / full), color)


def _roster_card(surface: pygame.Surface, card: pygame.Rect, position: FootballPosition,
                 state: FootballGameControllerState, interaction: ShopReviewInteraction,
                 theme: Theme | None, in_match: bool = False, perk_room: int | None = None,
                 name_size: int | None = None) -> None:
    """A roster card front, as the draft draws a candidate: the name strip, the
    portrait, the stat box, and the perk with its whole card line."""
    shop = state.shop
    player = shop.roster.players[position]
    pixel.bevel(surface, card, MATCH_PANEL, MATCH_PANEL_EDGE, edge=2)
    _name_strip(surface, card, player.name.upper(), POSITION_SHORT[position],
                roster_name_size(state, card.width) if name_size is None else name_size)
    inner = card.inflate(-2 * CARD_INSET, 0)
    player_type = player_type_for_id(player.player_type_id) if player.player_type_id else None
    perk = player_type.perk if player_type is not None else None
    status = _perk_status(state, perk, in_match, position)
    if perk_room is None:
        perk_room = perk_block_height(state, position, in_match, inner.width)
    tile = pygame.Rect(inner.left, card.top + CARD_STRIP + 4, inner.width, portrait_height(card.height, perk_room))
    pixel.portrait_box(surface, tile)
    appearance = state.player_appearances.get(position)
    if appearance is not None:
        draw_draft_player(surface, tile.inflate(-10, -6), appearance, transfer=player.transfer is not None)
    else:
        blit_text(surface, plain_font(TEXT_11), "NO ARTWORK", MATCH_MUTED, tile, center=tile.center)
    if player.transfer is not None:
        draw_transfer_ribbon(surface, tile, player.transfer)
    _draw_pending_chips(surface, tile, _pending_badges(shop, position))
    if position in shop.sponsors:  # at the right, under the flip arrow
        draw_gold_disc(surface, (tile.right - 17, tile.top + 45), 9, f"+{SPONSOR_AP}")
    if in_match and state.match is not None:
        # Your player's energy this match (the rival's is never shown).
        draw_energy_row(surface, pygame.Rect(tile.left + 4, tile.bottom - 22, tile.width - 8, 18),
                        human_energy(state.match)[position])
    start = state.drafted_players[position]
    values = modified_player_stats(state, position) if interaction.modified_stats else (
        start.power, start.volatility, start.stamina)
    stats = pygame.Rect(inner.left, tile.bottom + CARD_GAP, inner.width, STATS_HEIGHT)
    _stat_rows(surface, stats, start, values, interaction.modified_stats)
    perk_row = pygame.Rect(inner.left, stats.bottom + CARD_GAP, inner.width, PERK_HEADING)
    if perk is None:
        star = pixel.draw_icon(surface, "star", DIM, midleft=(perk_row.left, perk_row.centery))
        blit_text(surface, plain_font(TEXT_16), "NO PERK", MATCH_MUTED, perk_row,
                  midleft=(star.right + 6, perk_row.centery + 1))
        return
    star = pixel.draw_icon(surface, "star", midleft=(perk_row.left, perk_row.centery))
    heading_bottom = draw_perk_heading(
        surface, pygame.Rect(star.right + 6, perk_row.top, perk_row.right - star.right - 6, PERK_HEADING),
        perk, status, color=YELLOW)
    font, lines = fit_wrapped(perk_card_line(perk), inner.width - 4, (TEXT_11,), 99)
    for index, line in enumerate(lines):
        blit_text(surface, font, line, MATCH_TEXT, card,
                  topleft=(inner.left + 2, heading_bottom + index * CARD_LINE_STEP - 1))


def pending_chip_layout(widths: list[int], available: int, plus_width: Callable[[int], int],
                        gap: int = 4) -> int:
    """How many chips fit before a "+N" chip; all of them when they fit outright."""
    if sum(widths) + gap * max(0, len(widths) - 1) <= available:
        return len(widths)
    for count in range(len(widths) - 1, -1, -1):
        used = sum(widths[:count]) + gap * count + plus_width(len(widths) - count)
        if used <= available:
            return count
    return 0


def _draw_pending_chips(surface: pygame.Surface, tile: pygame.Rect, badges: list[tuple[str, str]]) -> None:
    """Pending temporary upgrades as chips; a "+N" chip counts any that do not fit."""
    if not badges:
        return
    font = plain_font(TEXT_13)
    icon = asset_icon("upgrade_temporary.png", 14)
    widths = [icon.get_width() + stat_icon(stat, 14).get_width() + font.size(value)[0] + 16
              for stat, value in badges]
    plus_width = lambda hidden: font.size(f"+{hidden}")[0] + 14  # noqa: E731
    available = tile.width - 8 - FLIP_SIZE - 6
    shown = pending_chip_layout(widths, available, plus_width)
    x = tile.left + 4
    for (stat, value), width in zip(badges[:shown], widths):
        stat_img = stat_icon(stat, 14)
        chip = pygame.Rect(x, tile.top + 4, width, 20)
        pixel.rect(surface, MATCH_INK, chip, border_radius=RADIUS_6)
        pixel.rect(surface, MATCH_GOLD, chip, STROKE_1, border_radius=RADIUS_6)
        surface.blit(icon, icon.get_rect(midleft=(chip.left + 4, chip.centery)))
        surface.blit(stat_img, stat_img.get_rect(midleft=(chip.left + 8 + icon.get_width(), chip.centery)))
        blit_text(surface, font, value, MATCH_GOLD, chip,
                  midleft=(chip.left + 12 + icon.get_width() + stat_img.get_width(), chip.centery))
        x = chip.right + 4
    hidden = len(badges) - shown
    if hidden:
        chip = pygame.Rect(x, tile.top + 4, plus_width(hidden), 20)
        pixel.rect(surface, MATCH_GOLD, chip, border_radius=RADIUS_6)
        blit_text(surface, font, f"+{hidden}", MATCH_INK, chip, center=chip.center)


def _draw_roster(surface: pygame.Surface, rect: pygame.Rect, state: FootballGameControllerState,
                 interaction: ShopReviewInteraction, in_match: bool = False,
                 theme: Theme | None = None, flips: list[Button] | None = None) -> int:
    shop = state.shop
    if shop is None:
        raise RuntimeError("The controller did not provide the active shop state.")
    note = None
    if shop.pending_player_upgrades:
        note = _match_wording(f"{len(shop.pending_player_upgrades)} PENDING NEXT MATCH", in_match)
    _kit_panel(surface, rect, "ROSTER", note)
    columns = 4 if rect.width >= 760 else 2
    rows = (len(PLAYER_DRAFT_ORDER) + columns - 1) // columns
    gap = 10
    grid = pygame.Rect(rect.left + 10, rect.top + 36, rect.width - 20, rect.height - 46)
    width = (grid.width - gap * (columns - 1)) // columns
    height = max(250, (grid.height - gap * (rows - 1)) // rows)
    # Every card's portrait gives up the room the tallest perk needs, so rows stay aligned.
    perk_room = max(perk_block_height(state, position, in_match, width - 2 * CARD_INSET)
                    for position in PLAYER_DRAFT_ORDER)
    name_size = roster_name_size(state, width)
    for index, position in enumerate(PLAYER_DRAFT_ORDER):
        card = pygame.Rect(grid.left + (index % columns) * (width + gap),
                           grid.top + (index // columns) * (height + gap), width, height)
        key = ("player", position.value)
        _flippable(
            surface, card, key, interaction,
            lambda target, r, position=position: _roster_card(
                target, r, position, state, interaction, theme, in_match, perk_room, name_size),
            lambda target, r, live=True, position=position: _roster_back(
                target, r, position, state, in_match, interaction if live else None),
            (id(state), in_match, len(state.match.match_events) if state.match is not None else 0),
        )
        if flips is not None:
            # On the front the arrow sits on the portrait; the back keeps it at the top right.
            back = interaction is not None and interaction.flips.get(key, (False, 0))[0]
            flips.append(_flip_button(f"FLIP {_POSITION_LABELS[position]}", key, card, interaction,
                                      top=None if back else card.top + CARD_STRIP + 8))
    return max(rect.height, 46 + rows * height + (rows - 1) * gap)


# -- flipping cards ------------------------------------------------------------------

FLIP_SIZE = 26


# Rendered faces reused while a card is turning (the state does not change mid-flip).
_FLIP_FRAMES: dict[tuple, pygame.Surface] = {}


def _flippable(surface: pygame.Surface, rect: pygame.Rect, key, interaction: ShopReviewInteraction | None,
               draw_front: Callable[[pygame.Surface, pygame.Rect], None],
               draw_back: Callable[[pygame.Surface, pygame.Rect], None], frame_token: object = None) -> None:
    """Draw a card face, or a mid-rotation frame squeezed around its vertical axis."""
    if interaction is None:
        draw_front(surface, rect)
        return
    back, progress = interaction.flip_progress(key)
    if progress >= 1:
        (draw_back if back else draw_front)(surface, rect)
        return
    showing_back = back if progress >= 0.5 else not back
    cache_key = (key, showing_back, rect.size, interaction.modified_stats, frame_token)
    frame = _FLIP_FRAMES.get(cache_key)
    if frame is None:
        if len(_FLIP_FRAMES) > 24:
            _FLIP_FRAMES.clear()
        frame = pygame.Surface((rect.width, rect.height + 4), pygame.SRCALPHA)
        local = pygame.Rect(0, 0, rect.width, rect.height)
        if showing_back:
            draw_back(frame, local, live=False)
        else:
            draw_front(frame, local)
        _FLIP_FRAMES[cache_key] = frame
    width = max(2, round(rect.width * abs(math.cos(math.pi * progress))))
    squeezed = pygame.transform.scale(frame, (width, frame.get_height()))
    surface.blit(squeezed, squeezed.get_rect(midtop=(rect.centerx, rect.top)))


def _flip_button(label: str, key, card: pygame.Rect, interaction: ShopReviewInteraction,
                 top: int | None = None) -> Button:
    """The flip arrow at a card's top right (a roster card's front puts it on its
    portrait)."""
    rect = pygame.Rect(card.right - FLIP_SIZE - (14 if top is not None else 8),
                       card.top + 8 if top is None else top, FLIP_SIZE, FLIP_SIZE)

    def paint(surface: pygame.Surface, button: Button, hovered: bool, pressed: bool) -> None:
        if button.focused:
            interaction.focused_flip = key  # Page Up/Down scroll this card's back
        if interaction.flip_progress(key)[1] < 1:
            return  # the arrow returns once the card has finished turning
        lit = hovered or button.focused
        target = button.rect.move(0, 1) if pressed else button.rect
        if button.focused:
            pixel.focus_ring(surface, target, 0)
        pixel.rect(surface, pixel.button_fill("open", lit=lit), target, border_radius=RADIUS_7)
        icon = smooth_icon("flip_arrows.png", FLIP_SIZE - 10)
        surface.blit(icon, icon.get_rect(center=target.center))

    return DepthChartButton(label, lambda: interaction.toggle_flip(key), rect, variant="depth-flip", painter=paint)


# -- card backs ----------------------------------------------------------------------

def _back_frame(surface: pygame.Surface, rect: pygame.Rect, eyebrow: str, title: str) -> pygame.Rect:
    pixel.small_panel(surface, rect, MATCH_PANEL, MATCH_GOLD, 2)
    inner = rect.inflate(-16, -16)
    blit_text(surface, plain_font(TEXT_10), eyebrow, MATCH_GOLD, inner, topleft=inner.topleft)
    font = plain_font(TEXT_14)
    blit_text(surface, *fitted(font, title, inner.width - FLIP_SIZE - 6), MATCH_TEXT, inner,
              topleft=(inner.left, inner.top + 13))
    pygame.draw.line(surface, MATCH_PANEL_EDGE_SOFT, (inner.left, inner.top + 34), (inner.right, inner.top + 34))
    return pygame.Rect(inner.left, inner.top + 40, inner.width, inner.height - 40)


@lru_cache(maxsize=4096)
def _wrapped(text: str, font: pygame.font.Font, width: int) -> tuple[str, ...]:
    return wrap_text_lines(text, font, width)


BACK_GUTTER = 8
BACK_HINT = 20


BACK_PICTURE = 38  # a coach's picture on a card back


def _line_height(line: tuple) -> int:
    if line[0] == "coach":
        return max(BACK_PICTURE, sum(font.get_height() for font, _text, _color in line[2]))
    return 19 if line[0] == "stat" else line[1].get_height()


def _back_lines(rows: list[tuple], width: int) -> list[tuple]:
    lines: list[tuple] = []
    for row in rows:
        kind = row[0]
        if kind == "head":
            lines.append(("text", plain_font(TEXT_10), row[1], MATCH_MUTED, 6))
        elif kind == "stat":
            lines.append(row + (2,))
        elif kind == "coach":  # the picture, with the name and short line beside it
            _kind, card_id, name, color, short = row
            room = width - BACK_PICTURE - 8
            texts = [(plain_font(TEXT_12), text, color) for text in _wrapped(name, plain_font(TEXT_12), room)]
            small = plain_font(TEXT_10, False)
            texts += [(small, text, MATCH_TEXT) for text in _wrapped(short, small, room)]
            lines.append(("coach", card_id, tuple(texts), 4))
        else:
            font = {"name": plain_font(TEXT_12), "small": plain_font(TEXT_10, False),
                    "text": match_font(TEXT_11, False)}[kind]
            color = row[2] if len(row) > 2 else (MATCH_MUTED if kind == "small" else MATCH_TEXT)
            for index, text in enumerate(_wrapped(row[1], font, width)):
                lines.append(("text", font, text, color, 2 if index == 0 else 0))
    if lines and lines[0][-1]:
        lines[0] = lines[0][:-1] + (0,)
    return lines


def _flow(surface: pygame.Surface, box: pygame.Rect, rows: list[tuple], scroll: int = 0) -> tuple[int, int]:
    """Draw back-of-card rows scrolled by ``scroll``; returns (clamped scroll, max scroll).

    Nothing is dropped: content taller than ``box`` scrolls, with a scroll bar and a
    MORE hint while anything remains below. Only fully visible lines are drawn.
    """
    width = box.width - BACK_GUTTER
    lines = _back_lines(rows, width)
    content = sum(_line_height(line) + line[-1] for line in lines)
    max_scroll = max(0, content - box.height)
    scroll = max(0, min(scroll, max_scroll))
    more_below = scroll < max_scroll
    visible_bottom = box.bottom - (BACK_HINT if more_below else 0)
    y = box.top - scroll
    for line in lines:
        y += line[-1]
        height = _line_height(line)
        if y >= box.top and y + height <= visible_bottom:
            if line[0] == "stat":
                _, stat, value, label, color, _gap = line
                row = pygame.Rect(box.left, y, width, 19)
                draw_stat_value(surface, stat, value, row, size=TEXT_14, midleft=row.midleft)
                blit_text(surface, plain_font(TEXT_10), label, color, row, midright=row.midright)
            elif line[0] == "coach":
                surface.blit(upgrade_picture(line[1], BACK_PICTURE), (box.left, y))
                text_y = y
                for font, text, color in line[2]:
                    blit_text(surface, font, text, color, box, topleft=(box.left + BACK_PICTURE + 8, text_y))
                    text_y += font.get_height()
            else:
                _, font, text, color, _gap = line
                blit_text(surface, font, text, color, box, topleft=(box.left, y))
        y += height
    if max_scroll:
        track = pygame.Rect(box.right - 3, box.top, 3, box.height)
        pixel.rect(surface, MATCH_PANEL_EDGE_SOFT, track, border_radius=RADIUS_2)
        thumb_height = max(16, round(track.height * box.height / content))
        thumb_top = track.top + round((track.height - thumb_height) * scroll / max_scroll)
        pixel.rect(surface, MATCH_GOLD, (track.left, thumb_top, 3, thumb_height), border_radius=RADIUS_2)
    if more_below:
        font = plain_font(TEXT_10)
        pill = pygame.Rect(0, 0, font.size("MORE")[0] + 24, 18)
        pill.midbottom = (box.left + width // 2, box.bottom)
        pixel.rect(surface, MATCH_INK, pill, border_radius=RADIUS_7)
        pixel.rect(surface, MATCH_GOLD, pill, STROKE_1, border_radius=RADIUS_7)
        label = blit_text(surface, font, "MORE", MATCH_GOLD, pill.inflate(2, 2),
                          midleft=(pill.left + 6, pill.centery))
        cx, cy = label.right + 6, pill.centery
        pygame.draw.polygon(surface, MATCH_GOLD, ((cx - 4, cy - 2), (cx + 4, cy - 2), (cx, cy + 3)))
    return scroll, max_scroll


def _scrolled_back(surface: pygame.Surface, box: pygame.Rect, rows: list[tuple], card: pygame.Rect,
                   key, interaction: ShopReviewInteraction | None) -> None:
    if interaction is None:  # an off-screen rotation frame: always the top of the list
        _flow(surface, box, rows)
        return
    scroll, max_scroll = _flow(surface, box, rows, interaction.back_scroll.get(key, 0))
    interaction.back_scroll[key] = scroll
    interaction.back_areas[key] = (pygame.Rect(card), max_scroll, box.height)


def _stat_amount(stat: FootballUpgradeStat, amount: float) -> tuple[str, str]:
    if stat is FootballUpgradeStat.POWER:
        return "power", format_power_change(amount)
    if stat is FootballUpgradeStat.STAMINA:
        return "stamina", f"+{round(amount * 100, 4):g}%"
    return "volatility", f"-{round(amount * 100, 4):g}%"


_CAPS = {FootballUpgradeStat.STAMINA: " · max 100%", FootballUpgradeStat.VOLATILITY: " · min 0%"}


def player_back_rows(state: FootballGameControllerState, position: FootballPosition,
                     in_match: bool) -> list[tuple]:
    """Rows on the back of a roster card: upgrades and the perk's full rules."""
    shop = state.shop
    player = shop.roster.players[position]
    rows: list[tuple] = []
    if player.transfer is not None:
        rows.append(("head", TIER_LABELS[player.transfer]))
        rows.append(("small", "Joined in the shop for the rest of the run."))
    rows.append(("small", "Stamina: how much power this player keeps when tired."))
    rows.append(("head", "UPGRADES"))
    permanent: dict[FootballUpgradeStat, list] = {}
    for upgrade in shop.purchased_upgrades:
        if upgrade.position is position and upgrade.duration is FootballUpgradeDuration.PERMANENT:
            permanent.setdefault(upgrade.stat, []).append(upgrade)
    pending: dict[FootballUpgradeStat, list] = {}
    for upgrade in shop.pending_player_upgrades:
        if upgrade.position is position:
            pending.setdefault(upgrade.stat, []).append(upgrade)
    start = state.drafted_players[position]
    for stat, upgrades in permanent.items():
        key, value = _stat_amount(stat, sum(u.amount for u in upgrades))
        count = f" x{len(upgrades)}" if len(upgrades) > 1 else ""
        rows.append(("stat", key, value, f"REST OF RUN{count}", _POSITIVE))
        now = player_upgrade_stat_value(player, stat)
        coached = shop.coached_player_stat(shop.roster, position, stat)
        rows.append(("small", f"Run {stat_value(stat, player_upgrade_stat_value(start, stat))} -> "
                              f"{stat_value(stat, now)} · coached {stat_value(stat, coached)}{_CAPS.get(stat, '')}"))
    next_roster = shop.next_match_roster
    for stat, upgrades in pending.items():
        key, value = _stat_amount(stat, sum(u.amount for u in upgrades))
        count = f" x{len(upgrades)}" if len(upgrades) > 1 else ""
        rows.append(("stat", key, value, ("THIS MATCH" if in_match else "NEXT MATCH") + count, MATCH_GOLD))
        before = player_upgrade_stat_value(player, stat)
        after = player_upgrade_stat_value(next_roster.players[position], stat)
        coached_before = shop.coached_player_stat(shop.roster, position, stat)
        coached_after = shop.coached_player_stat(next_roster, position, stat)
        rows.append(("small", f"Run {stat_value(stat, before)} -> {stat_value(stat, after)} · coached "
                              f"{stat_value(stat, coached_before)} -> {stat_value(stat, coached_after)}"
                              f"{_CAPS.get(stat, '')}"))
    if position in shop.sponsors:
        rows.append(("small", f"Sponsor: +{SPONSOR_AP} AP every shop.", MATCH_GOLD))
    elif not permanent and not pending:
        rows.append(("small", "No upgrades yet."))
    player_type = player_type_for_id(player.player_type_id) if player.player_type_id else None
    perk = player_type.perk if player_type is not None else None
    rows.append(("head", "PERK"))
    if perk is None:
        rows.append(("text", "None"))
    else:
        limit = limit_label(perk)
        rows.append(("name", f"{perk.name} · {limit}" if limit else perk.name))
        rows.append(("text", perk_card_line(perk)))
        rows.append(("small", perk_rules(perk)))
        grown = growth_line(player)
        if grown is not None:
            rows.append(("small", grown))
    return rows


def _roster_back(surface: pygame.Surface, card: pygame.Rect, position: FootballPosition,
                 state: FootballGameControllerState, in_match: bool,
                 interaction: ShopReviewInteraction | None = None) -> None:
    player = state.shop.roster.players[position]
    box = _back_frame(surface, card, _POSITION_LABELS[position], player.name.upper())
    _scrolled_back(surface, box, player_back_rows(state, position, in_match), card,
                   ("player", position.value), interaction)


def coach_back_rows(side: str, coach, shop) -> list[tuple]:
    rows: list[tuple] = [("head", "COACH PERK"), ("text", coach_perk_short(coach))]
    rows.append(("head", f"{side} COACHES YOU BOUGHT"))
    owned = [card for card in shop.owned_coach_upgrades
             if card.coach_upgrade_effect is not None
             and coach_upgrade_area(card.coach_upgrade_effect.kind) == side]
    for card in owned:
        rows.append(("coach", card.card_id, card.name.upper(), rarity_color(card.rarity),
                     coach_upgrade_short_line(card)))
    if not owned:
        rows.append(("small", "None yet."))
    return rows


def _staff_back(surface: pygame.Surface, rect: pygame.Rect, side: str, coach, shop,
                interaction: ShopReviewInteraction | None = None) -> None:
    box = _back_frame(surface, rect, f"{side} COACH", coach.name.upper() if coach else "NO COACH")
    _scrolled_back(surface, box, coach_back_rows(side, coach, shop), rect, ("coach", side), interaction)


# -- team coaches popup ---------------------------------------------------------------

TEAM_AREAS = ("SPECIAL TEAMS", "WHOLE TEAM")
TEAM_COACHES = "TEAM COACHES"
TEAM_PICTURE = 46


def team_upgrades(shop) -> list:
    """The owned coaches that belong to neither coordinator's card."""
    return [card for card in shop.owned_coach_upgrades
            if card.coach_upgrade_effect is not None
            and coach_upgrade_area(card.coach_upgrade_effect.kind) in TEAM_AREAS]


def _team_button(rect: pygame.Rect, count: int, interaction: ShopReviewInteraction) -> Button:
    def paint(surface: pygame.Surface, button: Button, hovered: bool, pressed: bool) -> None:
        if button.focused:
            pixel.focus_ring(surface, button.rect)
        target = pixel.button_face(surface, button.rect, button.job, lit=hovered, pressed=pressed)
        icon = smooth_icon("info_badge.png", target.height - 8)
        surface.blit(icon, icon.get_rect(midleft=(target.left + 5, target.centery)))
        font = plain_font(TEXT_12)
        label = blit_text(surface, font, TEAM_COACHES, MATCH_TEXT, target,
                          midleft=(target.left + 10 + icon.get_width(), target.centery))
        chip_font = plain_font(TEXT_11)
        chip = pygame.Rect(0, 0, chip_font.size(str(count))[0] + 12, 16)
        chip.midleft = (label.right + 6, target.centery)
        pixel.rect(surface, MATCH_GOLD if count else MATCH_DIM, chip, border_radius=RADIUS_8)
        blit_text(surface, chip_font, str(count), MATCH_INK, chip.inflate(2, 2), center=chip.center)

    return DepthChartButton(TEAM_COACHES, interaction.open_team_upgrades, rect, variant="depth-info",
                            painter=paint, role="open")


def _team_rows(cards: list, width: int, size: int, shop, win_streak: int) -> list[tuple]:
    """(font, text, color, gap above, coach) lines; a coach's name line also draws its
    picture, area, and rarity."""
    rows: list[tuple] = []
    body = match_font(size, False)
    for index, card in enumerate(cards):
        rows.append((plain_font(TEXT_16), card.name.upper(), MATCH_TEXT, 14 if index else 0, card))
        status = coach_upgrade_status(card, shop, win_streak)
        for text, color in ((card.description, MATCH_MUTED), (status, MATCH_GOLD)):
            for line_index, line in enumerate(wrap_text_lines(text, body, width) if text else ()):
                rows.append((body, line, color, 3 if line_index == 0 else 0, None))
    if not cards:
        rows.append((plain_font(TEXT_16), "NONE YET", MATCH_TEXT, 0, None))
        for line in wrap_text_lines("Coaches you buy for special teams or the whole team appear here.", body, width):
            rows.append((body, line, MATCH_MUTED, 4, None))
    return rows


def _draw_team_popup(surface: pygame.Surface, content: pygame.Rect, shop,
                     interaction: ShopReviewInteraction, win_streak: int = 0) -> list[Button]:
    draw_veil(surface)
    cards = team_upgrades(shop)
    width = min(760, content.width - 40)
    max_height = content.height - 20
    indent = TEAM_PICTURE + 12 if cards else 0
    for size in (TEXT_13, TEXT_12, TEXT_11):
        rows = _team_rows(cards, width - 40 - indent, size, shop, win_streak)
        body = sum(font.get_height() + gap for font, _t, _c, gap, _p in rows)
        height = 86 + body + 72
        if height <= max_height:
            break
    rect = pygame.Rect(0, 0, width, min(height, max_height))
    rect.center = content.center
    draw_popup_panel(surface, rect, TEAM_COACHES, "Special-teams and whole-team coaches you bought")
    viewport = pygame.Rect(rect.left + 20, rect.top + 86, rect.width - 40, rect.height - 86 - 64)
    y = viewport.top
    for font, text, color, gap, picture in rows:
        y += gap
        if y + font.get_height() > viewport.bottom:
            break
        if picture is not None:
            surface.blit(upgrade_picture(picture.card_id, TEAM_PICTURE), (viewport.left, y))
            area = coach_upgrade_area(picture.coach_upgrade_effect.kind)
            blit_text(surface, plain_font(TEXT_11), f"{area}  ·  {rarity_label(picture.rarity)}",
                      rarity_color(picture.rarity), viewport, topright=(viewport.right, y))
        blit_text(surface, font, text, color, viewport, topleft=(viewport.left + indent, y))
        y += font.get_height()
    close_rect = pygame.Rect(rect.right - 20 - 170, rect.bottom - 16 - 40, 170, 40)
    close = DepthChartButton(
        "CLOSE [ESC]", interaction.close_team_upgrades, close_rect, variant="popup",
        painter=lambda target, button, hovered, pressed: draw_popup_button(
            target, button, focused=button.focused, hovered=hovered, pressed=pressed),
    )
    return [close]


def draw_depth_chart(
    surface: pygame.Surface, content: pygame.Rect, state: FootballGameControllerState,
    theme: Theme, font: pygame.font.Font,
    interaction: ShopReviewInteraction, leave: Callable[[], None],
    *, back_label: str = "BACK TO SHOP", subtitle: str = "CURRENT RUN",
    in_match: bool = False, error: str | None = None, flip: TitleFlip | None = None,
) -> list[Button]:
    shop = state.shop
    if shop is None:
        raise RuntimeError("The controller did not provide the active shop state.")
    title = blit_title(surface, plain_font(TEXT_30), (("DEPTH CHART", MATCH_FOCUS),), content,
                       content.topleft, flip)
    pixel.rect(surface, YEL_DK, (content.left, title.bottom, title.width - 4, 4))
    sub_font = plain_font(TEXT_13)
    team = fit_text(shop.roster.team_name.upper(), sub_font, 360)
    middle = content.top + 47
    team_rect = blit_text(surface, sub_font, team, MATCH_TEXT, content,
                          midleft=(content.left, middle))
    chip_font = plain_font(TEXT_11)
    chip = pygame.Rect(0, 0, chip_font.size(subtitle)[0] + 16, 20)
    chip.midleft = (team_rect.right + 10, middle)
    pixel.rect(surface, MATCH_PANEL_DEEP, chip)
    pixel.rect(surface, MATCH_PANEL_EDGE, chip, STROKE_2)
    blit_text(surface, chip_font, subtitle, MATCH_MUTED, chip.inflate(2, 2), center=chip.center)
    team_rect_button = pygame.Rect(chip.right + 12, middle - 13, 186, 26)

    footer_y = content.bottom - 42
    body = pygame.Rect(content.left, content.top + 62, content.width, max(1, footer_y - 10 - content.top - 62))
    if interaction.depth_viewport_size != body.size:
        interaction.depth_scroll = 0
        interaction.depth_viewport_size = body.size
    clip = surface.get_clip()
    surface.set_clip(body.clip(clip))
    y = body.top - interaction.depth_scroll
    flips: list[Button] = []
    interaction.back_areas.clear()
    interaction.focused_flip = None
    if body.width < 720:
        staff_height = _draw_staff(surface, pygame.Rect(body.left, y, body.width, 600), state, theme,
                                   interaction, flips)
        roster_rect = pygame.Rect(body.left, y + staff_height + 10, body.width, body.height)
        total_height = staff_height + 10 + _draw_roster(surface, roster_rect, state, interaction, in_match,
                                                       theme, flips)
    else:
        staff_width = 300
        staff_rect = pygame.Rect(body.left, y, staff_width, body.height)
        roster_rect = pygame.Rect(staff_rect.right + 10, y, body.width - staff_width - 10, body.height)
        total_height = max(_draw_staff(surface, staff_rect, state, theme, interaction, flips),
                           _draw_roster(surface, roster_rect, state, interaction, in_match, theme, flips))
    interaction.depth_max_scroll = max(0, total_height - body.height)
    interaction.depth_scroll = min(interaction.depth_scroll, interaction.depth_max_scroll)
    surface.set_clip(clip)

    def show(modified: bool) -> Callable[[], None]:
        def action() -> None:
            if interaction.modified_stats != modified:
                interaction.toggle_stats()
        return action

    back_width = 170
    buttons: list[Button] = [
        DepthChartButton("STARTING STATS", show(False), pygame.Rect(content.left, footer_y, 160, 42),
                         variant="kit" if interaction.modified_stats else "kit-toggle-on"),
        DepthChartButton("MODIFIED STATS", show(True), pygame.Rect(content.left + 166, footer_y, 160, 42),
                         variant="kit-toggle-on" if interaction.modified_stats else "kit"),
        DepthChartButton(back_label, leave, pygame.Rect(content.right - back_width, footer_y, back_width, 42),
                         variant="kit", role="back"),
        _team_button(team_rect_button, len(team_upgrades(shop)), interaction),
        *(button for button in flips if body.contains(button.rect)),
    ]
    hint = ("WHEEL / PAGE UP / PAGE DOWN TO SCROLL" if interaction.depth_max_scroll else
            "FLIP A CARD FOR ITS UPGRADES AND PERKS  ·  MODIFIED POWER EXCLUDES ENERGY AND SCHEME")
    hint_font = plain_font(TEXT_11)
    hint_box = pygame.Rect(content.left + 340, footer_y, content.right - back_width - 10 - content.left - 340, 42)
    if error:
        hint = f"CHECK: {error}"
    blit_text(surface, *fitted(hint_font, hint, hint_box.width),
              MATCH_DANGER if error else TURF_BACK_TEXT, hint_box, center=hint_box.center)
    if interaction.team_popup:
        return _draw_team_popup(surface, content, shop, interaction, state.win_streak)
    return buttons
