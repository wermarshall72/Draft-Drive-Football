"""What the screens say about a coach (a "coach upgrade" in the code): its short line,
its short name, its area, its full rule, and its value right now."""

from __future__ import annotations

from src.engine.football_coach_effects import owned_family_kinds, start_power
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import FootballCoachUpgradeKind as K
from src.engine.football_rules import IDENTITY_MIN_COPIES, SMALL_PLAYBOOK_MAX_CARDS
from src.engine.football_shop_models import (
    FootballShopCard,
    FootballShopState,
    coach_sale_price,
)
from src.ui.stat_text import format_power

# One short line per coach for its card, keyed by the stable card_id. The full rule is
# the engine's description, in the hover box.
COACH_UPGRADE_SHORT_LINES = {
    "two_minute_drill": "Offense +5% power",
    "front_seven_film": "Defense +5% power",
    "fourth_quarter_conditioning": "Tired offense stays stronger",
    "iron_lungs": "Tired defense stays stronger",
    "go_for_it_coach": "4th down plays +2 yards",
    "special_teams_coach": "Better returns and kicks",
    "halftime_adjustments": "Behind at half: +5 power",
    "tempo_install": "Your plays use 10% less clock",
    "vertical_threat": "Deep passes gain 10% more",
    "ball_security_clinic": "20% fewer interceptions",
    "balanced_attack": "Switch run and pass: +2 yards",
    "keep_the_chains": "1st downs: +1 yard, up to +3",
    "small_playbook": "8 or fewer cards: +2 yards",
    "next_man_up": "Tired offense keeps 75%",
    "deep_rotation": "Tired defense keeps 75%",
    "multiple_looks": "+1 yard per kind of play run",
    "identity_offense": "6+ of a kind: +2 yards",
    "identity_defense": "6+ of a kind: rival -2 yards",
    "war_chest": "+1 power per 5 AP saved",
    "win_streak": "+1 power per win in a row",
    "coach_of_the_year": "+2 power per other coach",
}
# Names too long for a card.
COACH_SHORT_NAMES = {"fourth_quarter_conditioning": "4th-Qtr Conditioning"}


def coach_upgrade_short_line(card: FootballShopCard) -> str:
    try:
        return COACH_UPGRADE_SHORT_LINES[card.card_id]
    except KeyError:
        raise ValueError(f"No short line is defined for coach: {card.card_id}") from None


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
        return _family_status(shop.defensive_deck, DEFENSIVE_SCHEME_CATALOG, ("run stops", "pass stops"))
    return None


def coach_upgrade_rows(card: FootballShopCard, shop: FootballShopState | None = None,
                       win_streak: int = 0, *, owned: bool = False) -> tuple[tuple, ...]:
    """The hover box's (heading, text[, gold]) rows: the full rule, the value right now,
    and what selling pays or why it can't be bought."""
    rows: list[tuple] = [("Rule", card.description)]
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


OFFENSE_KINDS = frozenset({
    K.OFFENSE_POWER_BOOST, K.OFFENSE_STAMINA_BOOST, K.OFFENSIVE_PLAY_CLOCK_DELTA,
    K.OFFENSIVE_FAMILY_YARDAGE_DELTA, K.INTERCEPTION_RISK_REDUCTION, K.FOURTH_DOWN_PLAY,
    K.OFFENSE_POWER_FLOOR, K.FAMILY_VARIETY_YARDS, K.OFFENSIVE_IDENTITY_YARDS,
    K.FAMILY_SWITCH_YARDS, K.DRIVE_FIRST_DOWN_YARDS, K.SMALL_PLAYBOOK_YARDS,
})
DEFENSE_KINDS = frozenset({
    K.DEFENSE_POWER_BOOST, K.DEFENSE_STAMINA_BOOST, K.DEFENSE_POWER_FLOOR, K.DEFENSIVE_IDENTITY_YARDS,
})


def coach_upgrade_area(kind: K) -> str:
    """OFFENSE, DEFENSE, SPECIAL TEAMS, or WHOLE TEAM (power for all 8 players)."""
    if kind in OFFENSE_KINDS:
        return "OFFENSE"
    if kind in DEFENSE_KINDS:
        return "DEFENSE"
    return "SPECIAL TEAMS" if kind is K.SPECIAL_TEAMS else "WHOLE TEAM"
