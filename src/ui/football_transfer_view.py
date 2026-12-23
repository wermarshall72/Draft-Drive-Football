"""Transfer presentation: popup wording, the TRANSFER ribbon, and the confirm popup.

A Transfer (docs/transfers-proposal.md) replaces the player at one position for the
rest of the run. Its shop card, inspect panel, and Depth Chart card share these
helpers; the shop view owns when the confirm popup is open.
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from src.ui import pixel
from src.ui.stat_text import format_power
from src.ui.style import (
    TRANSFER_STAT_ARROW,
    RADIUS_4,
    STROKE_2,
    TEXT_10,
    MATCH_DANGER,
    MATCH_GOLD,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_TEXT,
    TEXT_13,
    TEXT_14,
    TEXT_15,
    TEXT_20,
    TEXT_22,
    TEXT_24,
    TEXT_26,
)
from src.engine.football_enums import FootballPosition, FootballTransferTier
from src.engine.football_roster import FootballPlayer
from src.engine.football_player_catalog import player_type_for_id
from src.engine.football_shop_models import (
    FootballShopCard,
    FootballShopState,
    FootballTransferLoss,
    SPONSOR_AP,
)
from src.ui.football_ui_kit import (
    balanced_lines,
    blit_text,
    draw_popup_button,
    draw_veil,
    fit_wrapped,
    match_font,
    PaintedButton,
    rarity_color,
)

YES_LABEL = "YES"
NO_LABEL = "NO"
CONFIRM_SIZE = (760, 214)
RIBBON_TEXT = "TRANSFER"

# The roster's own position words (the Basic types' names without "Basic").
POSITION_NAMES = {
    FootballPosition.QB: "QB",
    FootballPosition.RB: "RB",
    FootballPosition.WR: "WR",
    FootballPosition.O_LINE: "O-Line",
    FootballPosition.D_LINE: "D-Line",
    FootballPosition.LINEBACKERS: "Linebackers",
    FootballPosition.CORNERBACKS: "Cornerbacks",
    FootballPosition.SAFETIES: "Safeties",
}
TIER_LABELS = {
    FootballTransferTier.RARE: "RARE TRANSFER",
    FootballTransferTier.VERY_RARE: "VERY RARE TRANSFER",
}


def player_type_name(player: FootballPlayer) -> str:
    """The player's type name ("Hot Hand QB", "Basic QB"); the stored name if untyped."""
    if player.player_type_id is None:
        return player.name
    return player_type_for_id(player.player_type_id).name


def confirm_question(position: FootballPosition, current: FootballPlayer) -> str:
    """'Are you sure you want to replace your QB - Hot Hand QB?'"""
    return f"Are you sure you want to replace your {POSITION_NAMES[position]} - {player_type_name(current)}?"


def upgrades_phrase(count: int) -> str:
    if count == 0:
        return "no upgrades"
    return f"{count} upgrade" if count == 1 else f"{count} upgrades"


def confirm_detail(incoming: FootballPlayer, loss: FootballTransferLoss) -> str:
    """'Pocket Anchor joins. Hot Hand QB leaves with 3 upgrades.'"""
    return (f"{player_type_name(incoming)} joins. {player_type_name(loss.player)} leaves with "
            f"{upgrades_phrase(loss.upgrade_count)}.")


def leaves_strip(loss: FootballTransferLoss) -> str:
    """The card's bottom strip: 'LEAVES: MESH READER +3'."""
    name = player_type_name(loss.player).upper()
    return f"LEAVES: {name} +{loss.upgrade_count}" if loss.upgrade_count else f"LEAVES: {name}"


SIGNED_TEXT = "SIGNED"


def transfer_signed(shop: FootballShopState, card: FootballShopCard, purchased: bool = False) -> bool:
    """Whether this Transfer has already joined: its slot is PURCHASED or the roster's
    player at that position is this card's Transfer. A signed card describes the new
    player, never a departure."""
    transfer = card.transfer
    assert transfer is not None
    player = shop.roster.players[transfer.position]
    return purchased or (
        player.transfer is transfer.tier and player.player_type_id == transfer.type_id
    )


def draw_transfer_ribbon(surface: pygame.Surface, tile: pygame.Rect,
                         tier: FootballTransferTier | None) -> pygame.Rect:
    """A small gold TRANSFER banner in the art tile's bottom-left corner, just above the
    accent bar, so it never covers the helmet (always in the art's top half). It is
    edged in the tier's rarity color (Rare blue, Very Rare its own)."""
    font = match_font(TEXT_10, True)
    text = font.render(RIBBON_TEXT, True, MATCH_INK)
    rect = pygame.Rect(0, 0, text.get_width() + 10, text.get_height() + 2)
    rect.bottomleft = (tile.left + 4, tile.bottom - 7)
    pixel.rect(surface, MATCH_GOLD, rect, border_radius=RADIUS_4)
    edge = rarity_color("very_rare" if tier is FootballTransferTier.VERY_RARE else "rare")
    pixel.rect(surface, edge, rect, STROKE_2, border_radius=RADIUS_4)
    surface.blit(text, text.get_rect(center=rect.center))
    return rect


def stat_arrow(before: float, after: float, lower_is_better: bool = False) -> pygame.Color:
    better = after < before if lower_is_better else after > before
    worse = after > before if lower_is_better else after < before
    return pygame.Color(TRANSFER_STAT_ARROW) if better else MATCH_DANGER if worse else MATCH_MUTED


def stat_rows(current: FootballPlayer, incoming: FootballPlayer) -> tuple[tuple[str, str, pygame.Color], ...]:
    """(label, 'before -> after', color) for power, volatility, and stamina."""
    return (
        ("Power", f"{format_power(current.power)} -> {format_power(incoming.power)}", stat_arrow(current.power, incoming.power)),
        ("Volatility", f"{current.volatility * 100:.0f}% -> {incoming.volatility * 100:.0f}%",
         stat_arrow(current.volatility, incoming.volatility, lower_is_better=True)),
        ("Stamina", f"{current.stamina * 100:.0f}% -> {incoming.stamina * 100:.0f}%",
         stat_arrow(current.stamina, incoming.stamina)),
    )


def loss_lines(loss: FootballTransferLoss) -> tuple[str, ...]:
    """Every line of the inspect panel's 'You will lose' section."""
    from src.engine.football_player_catalog import player_type_for_id as type_for
    from src.engine.football_shop_models import player_upgrade_effect_text

    player = loss.player
    perk = type_for(player.player_type_id).perk if player.player_type_id else None
    head = (f"{player_type_name(player)} · {perk.name}" if perk is not None
            else f"{player_type_name(player)} (no perk)")
    lines = [head + ("" if loss.upgrade_count else ", no upgrades")]
    lines.extend(f"{player_upgrade_effect_text(upgrade.stat, upgrade.amount)}, permanent"
                 for upgrade in loss.permanent_upgrades)
    lines.extend(f"{player_upgrade_effect_text(upgrade.stat, upgrade.amount)}, next match only (pending)"
                 for upgrade in loss.pending_upgrades)
    if loss.sponsor:
        lines.append(SPONSOR_LOSS)
    return tuple(lines)


SPONSOR_LOSS = f"You also lose this player's Sponsor: +{SPONSOR_AP} AP every shop."


def confirm_rect(surface_size: tuple[int, int]) -> pygame.Rect:
    rect = pygame.Rect((0, 0), CONFIRM_SIZE)
    rect.center = (surface_size[0] // 2, surface_size[1] // 2)
    return rect


def draw_transfer_confirm(
    surface: pygame.Surface,
    shop: FootballShopState,
    card: FootballShopCard,
    yes: Callable[[], None],
    no: Callable[[], None],
) -> tuple[list[PaintedButton], pygame.Rect]:
    """The YES/NO popup in the kick confirmation's style; YES is the primary button."""
    transfer = card.transfer
    assert transfer is not None
    incoming = shop.transfer_player(card)
    assert incoming is not None
    loss = shop.transfer_loss(transfer.position)
    draw_veil(surface)
    rect = confirm_rect(surface.get_size())
    pixel.panel(surface, rect)
    title_box = pygame.Rect(rect.left + 24, rect.top + 10, rect.width - 48, 70)
    font, lines = fit_wrapped(confirm_question(transfer.position, loss.player), title_box.width,
                              (TEXT_26, TEXT_24, TEXT_22, TEXT_20), 2)
    lines = balanced_lines(" ".join(lines), font, title_box.width)  # no word alone on line 2
    top = title_box.centery + 2 - font.get_height() * len(lines) // 2
    for line in lines:
        blit_text(surface, font, line, MATCH_TEXT, title_box, topleft=(title_box.left, top))
        top += font.get_height()
    detail = pygame.Rect(rect.left + 26, rect.top + 84, rect.width - 52, 58)
    small, detail_lines = fit_wrapped(confirm_detail(incoming, loss), detail.width, (TEXT_15, TEXT_14, TEXT_13), 1)
    y = detail.top + (0 if loss.sponsor else 12)
    for line, color in ((detail_lines[0], MATCH_TEXT), *(((SPONSOR_LOSS, MATCH_GOLD),) if loss.sponsor else ()),
                        ("This can't be undone.", MATCH_MUTED)):
        blit_text(surface, small, line, color, detail, topleft=(detail.left, y))
        y += small.get_height() + 2
    width, height, gap = 170, 46, 20
    button_top = rect.bottom - 22 - height
    left = rect.centerx - width - gap // 2
    buttons = [
        PaintedButton(label, action, pygame.Rect(x, button_top, width, height), variant=variant,
                      painter=_paint_popup_button)
        for label, action, x, variant in (
            (YES_LABEL, yes, left, "popup-primary"),
            (NO_LABEL, no, left + width + gap, "popup"),
        )
    ]
    return buttons, rect


def _paint_popup_button(surface: pygame.Surface, button: PaintedButton, hovered: bool,
                        pressed: bool) -> None:
    draw_popup_button(surface, button, focused=button.focused, hovered=hovered, pressed=pressed)
