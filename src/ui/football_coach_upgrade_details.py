"""What the screens say about an assistant coach (a "coach upgrade" in the code): its one
line, its short name, its area, and its value right now."""

from __future__ import annotations

from collections import Counter

from src.engine.football_coach_effects import main_leads, owned_family_kinds, start_power
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_effect_lines import EffectLine, coach_line
from src.engine.football_effect_live import DEFENSE_COACH_KINDS, OFFENSE_COACH_KINDS
from src.engine.football_enums import FootballCoachUpgradeKind as K
from src.engine.football_rules import IDENTITY_MIN_COPIES, SMALL_PLAYBOOK_MAX_CARDS
from src.engine.football_shop_models import (
    FootballShopCard,
    FootballShopState,
    coach_sale_price,
)
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.stat_text import format_power

# Names too long for a card.
COACH_SHORT_NAMES = {"fourth_quarter_conditioning": "4th-Qtr Conditioning"}


def coach_card_line(card: FootballShopCard) -> EffectLine:
    assert card.coach_upgrade_effect is not None
    return coach_line(card.coach_upgrade_effect)


def coach_card_name(card: FootballShopCard) -> str:
    """The name on cards and tiles, in capitals."""
    return COACH_SHORT_NAMES.get(card.card_id, card.name).upper()


def _family_status(cards, catalog, words: tuple[str, str]) -> str:
    counts = owned_family_kinds(cards, catalog)
    on = [word for word, count in zip(words, counts) if count >= IDENTITY_MIN_COPIES]
    owned = f"{counts[0]} {words[0]} and {counts[1]} {words[1]}"
    return f"ON for {' and '.join(on)}: you own {owned}." if on else f"OFF: you own {owned}."


def coach_upgrade_status(card: FootballShopCard, shop: FootballShopState, win_streak: int) -> str | None:
    """What a coach whose value moves is worth right now (owned, or if you bought it),
    from the player's own AP, record, coaches, and cards; None for every other coach."""
    effect = card.coach_upgrade_effect
    assert effect is not None
    kind = effect.kind
    if kind in (K.SAVED_AP_POWER, K.WIN_STREAK_POWER, K.OTHER_COACHES_POWER):
        others = sum(owned.card_id != card.card_id for owned in shop.owned_coach_upgrades)
        power = start_power(effect, saved_ap=shop.remaining_ap, win_streak=win_streak, coaches=others + 1)
        reason = {
            K.SAVED_AP_POWER: f"{shop.remaining_ap} AP on hand",
            K.WIN_STREAK_POWER: "1 win in a row" if win_streak == 1 else f"{win_streak} wins in a row",
            K.OTHER_COACHES_POWER: "1 other coach" if others == 1 else f"{others} other coaches",
        }[kind]
        return f"+{format_power(power)} power: {reason}."
    if kind is K.SMALL_PLAYBOOK_YARDS:
        count = len(shop.offensive_deck)
        state = "ON" if count <= SMALL_PLAYBOOK_MAX_CARDS else "OFF"
        return f"{state}: your offensive playbook has {count} cards."
    if kind is K.OFFENSIVE_IDENTITY_YARDS:
        return _family_status(shop.offensive_deck, OFFENSIVE_PLAY_CATALOG, ("run plays", "pass plays"))
    if kind is K.DEFENSIVE_IDENTITY_YARDS:
        return _family_status(shop.defensive_deck, DEFENSIVE_SCHEME_CATALOG, ("run defenses", "pass defenses"))
    if kind is K.MAIN_LEAD_POWER:
        leads = Counter(OFFENSIVE_PLAY_CATALOG[c.card_id].lead for c in shop.offensive_deck
                        if c.card_id in OFFENSIVE_PLAY_CATALOG)
        stars = main_leads(shop.offensive_deck)
        if stars:
            shown = " and ".join(f"your {POSITION_SHORT[p]} leads {leads[p]} cards" for p in leads if p in stars)
            return f"ON: {shown}."
        best = max(leads, key=lambda p: leads[p], default=None)
        return (f"OFF: your {POSITION_SHORT[best]} leads the most, {leads[best]} "
                f"card{'' if leads[best] == 1 else 's'}." if best is not None else "OFF: you own no plays.")
    return None


def coach_upgrade_rows(card: FootballShopCard, shop: FootballShopState | None = None,
                       win_streak: int = 0, *, owned: bool = False) -> tuple[tuple, ...]:
    """The hover box's (heading, text[, gold]) rows: the coach's line, the value right now,
    and what selling pays or why it can't be bought."""
    rows: list[tuple] = [("", coach_card_line(card))]
    status = coach_upgrade_status(card, shop, win_streak) if shop is not None else None
    if status is not None:
        rows.append(("Right now", status, True))
    back = coach_sale_price(card.cost)
    if owned:
        rows.append(("Sell", f"Selling pays {back} AP. It can be offered again later."))
    else:
        if shop is not None and shop.coaches_full and card not in shop.owned_coach_upgrades:
            rows.append(("Coach spots", "All 5 are taken. Sell a coach first.", True))
        rows.append(("", f"Lasts all run. Selling pays {back} AP."))
    return tuple(rows)


def coach_upgrade_area(kind: K) -> str:
    """OFFENSE, DEFENSE, SPECIAL TEAMS, or WHOLE TEAM (power for all 8 players)."""
    if kind in OFFENSE_COACH_KINDS:
        return "OFFENSE"
    if kind in DEFENSE_COACH_KINDS:
        return "DEFENSE"
    return "SPECIAL TEAMS" if kind is K.SPECIAL_TEAMS else "WHOLE TEAM"
