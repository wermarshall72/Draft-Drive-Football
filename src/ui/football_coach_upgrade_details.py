"""What the screens say about a coach (a "coach upgrade" in the code): its short line,
its short name, its area, its full rule, and its value right now."""

from __future__ import annotations

from collections import Counter
from functools import lru_cache

from src.engine.football import FootballMatchState
from src.engine.football_card_effects import snap_situation
from src.engine.football_coach_effects import (
    SECRET_COACH_KINDS,
    big_play_bonus,
    call_strategy_yards,
    coach_upgrades,
    defense_strategy_yards,
    main_lead_power,
    main_leads,
    offense_strategy_yards,
    owned_family_kinds,
    start_power,
)
from src.engine.football_coaches import OFFENSIVE_POSITIONS
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballCoachUpgradeEffect,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_enums import FootballCoachUpgradeKind as K
from src.engine.football_fatigue import is_tired, team_energy
from src.engine.football_roster import MAX_BIG_PLAY, FootballPlayer
from src.engine.football_rules import IDENTITY_MIN_COPIES, SMALL_PLAYBOOK_MAX_CARDS
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG
from src.engine.football_shop_models import (
    FootballShopCard,
    FootballShopState,
    coach_sale_price,
)
from src.ui.football_card_tags import signed_yards
from src.ui.football_player_perks import POSITION_SHORT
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
    "ground_game": "Runs in a row gain more",
    "air_show": "Completed pass: next one gains more",
    "open_field": "More big plays on your runs",
    "bombs_away": "More big plays on your passes",
    "run_it_back": "Repeat a play: no energy lost",
    "star_treatment": "5 cards with one lead: stronger",
    "card_counter": "More cards in hand: more yards",
    "run_stuffers": "Rival runs lose yards more often",
    "pass_blanket": "More rival incomplete passes",
    "run_blitz": "Your defense wrecks rival runs",
    "pass_rush": "Your defense wrecks rival passes",
    "film_loop": "Repeat a defense call: stronger",
    "disguise": "Different defense calls: stronger",
    "takeaway_spark": "After a takeaway: more yards",
    "empty_hands": "Rival low on cards: gains less",
    "heavy_legs": "Tired rival leads gain less",
    "bend_dont_break": "Rival 1st downs: gains less",
}
# The strategy coaches' one plain sentence (plan step 29), everywhere there is room for it;
# their exact numbers are in the engine's description.
COACH_SENTENCES = {
    "ground_game": "Each run in a row gains more yards.",
    "air_show": "A completed pass makes your next pass gain more.",
    "open_field": "Your runs break big plays more often.",
    "bombs_away": "Your passes break big plays more often.",
    "run_it_back": "Repeating a play costs its lead no energy.",
    "star_treatment": "Own five cards led by one player: they get stronger.",
    "card_counter": "Extra offense cards in hand make plays gain more.",
    "run_stuffers": "Rival runs lose yards more often.",
    "pass_blanket": "Rival passes fall incomplete more often.",
    "run_blitz": "Your defense wrecks rival runs more often.",
    "pass_rush": "Your defense wrecks rival passes more often.",
    "film_loop": "Repeating one defense call gets stronger every drive.",
    "disguise": "Every different defense call this game makes you stronger.",
    "takeaway_spark": "After a takeaway, your next drive gains more.",
    "empty_hands": "Rivals gain less when they hold few cards.",
    "heavy_legs": "Plays led by tired rivals gain less.",
    "bend_dont_break": "Each rival first down makes later plays gain less.",
}
# Names too long for a card.
COACH_SHORT_NAMES = {"fourth_quarter_conditioning": "4th-Qtr Conditioning"}


def coach_upgrade_short_line(card: FootballShopCard) -> str:
    try:
        return COACH_UPGRADE_SHORT_LINES[card.card_id]
    except KeyError:
        raise ValueError(f"No short line is defined for coach: {card.card_id}") from None


def coach_card_line(card: FootballShopCard) -> str:
    """The words under a coach's picture and in the lists: the plain sentence of a coach
    that has one, else the short line."""
    return COACH_SENTENCES.get(card.card_id) or coach_upgrade_short_line(card)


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


# -- a card in a match --------------------------------------------------------------------

ON_LINE, OFF_LINE = "green", "quiet"  # the hover box's tones


def match_play_lines(match: FootballMatchState, play: OffensivePlayAction) -> tuple[tuple[str, str], ...]:
    """The human's own assistant coaches that depend on the moment, for one of their plays:
    each one's name and what it adds now."""
    side = FootballTeamSide.TEAM_A
    definition = OFFENSIVE_PLAY_CATALOG[play.value]
    lines = []
    for effect in coach_upgrades(match, side):
        kind, on = effect.kind, None
        if kind in _MOMENT_PLAY_KINDS:
            yards = offense_strategy_yards(kind, effect.magnitude, match, play, side)
            on = signed_yards(yards) if yards else ""
        elif kind is K.REPEAT_PLAY_ENERGY:
            repeats = snap_situation(match, side).previous_family is definition.family
            on = "costs no energy now" if repeats else ""
        elif kind is K.MAIN_LEAD_POWER:
            power = main_lead_power(match, side, definition.lead)
            on = f"+{format_power(power)} power" if power else ""
        if on is not None:
            lines.append((f"{_coach_name(kind)}: {on or 'off for this play'}", ON_LINE if on else OFF_LINE))
    return tuple(lines)


def match_call_lines(match: FootballMatchState, scheme: DefensiveSchemeAction) -> tuple[tuple[str, str], ...]:
    """The same for one of the human's defense calls while the rival has the ball."""
    side, rival = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
    lines = []
    for effect in coach_upgrades(match, side):
        kind, on = effect.kind, None
        if kind in SECRET_COACH_KINDS:  # secret from the rival, never from the human
            yards = call_strategy_yards(kind, effect.magnitude, match, side, scheme)
        elif kind is K.TIRED_LEAD_YARDS:
            tired = [POSITION_SHORT[p] for p, bars in team_energy(match, rival).items()
                     if p in OFFENSIVE_POSITIONS and is_tired(bars)]
            yards, on = 0.0, f"on for their {', '.join(tired)}" if tired else ""
        elif kind in (K.SHORT_HAND_YARDS, K.ALLOWED_FIRST_DOWN_YARDS):  # the same on every play
            yards = defense_strategy_yards(kind, effect.magnitude, match, _ANY_PLAY, rival)
        else:
            continue
        if on is None:
            on = f"rival plays {signed_yards(-yards)}" if yards else ""
        lines.append((f"{_coach_name(kind)}: {on or 'off right now'}", ON_LINE if on else OFF_LINE))
    return tuple(lines)


def call_big_plays(
    lead: FootballPlayer, upgrades: tuple[FootballCoachUpgradeEffect, ...],
) -> tuple[float, float]:
    """A defense call's Big Play on rival runs and on rival passes, with Run Blitz and Pass
    Rush in."""
    return tuple(min(MAX_BIG_PLAY, lead.big_play + big_play_bonus(upgrades, is_run, offense=False))
                 for is_run in (True, False))


_MOMENT_PLAY_KINDS = frozenset((
    K.RUN_STREAK_YARDS, K.AFTER_COMPLETION_YARDS, K.HAND_COUNT_YARDS, K.TAKEAWAY_DRIVE_YARDS,
))
_ANY_PLAY = next(iter(OffensivePlayAction))


@lru_cache(maxsize=None)
def _coach_name(kind: K) -> str:
    return next(card.name for card in COACH_UPGRADE_CATALOG if card.coach_upgrade_effect.kind is kind)


def coach_upgrade_rows(card: FootballShopCard, shop: FootballShopState | None = None,
                       win_streak: int = 0, *, owned: bool = False) -> tuple[tuple, ...]:
    """The hover box's (heading, text[, gold]) rows: the full rule, the value right now,
    and what selling pays or why it can't be bought."""
    sentence = COACH_SENTENCES.get(card.card_id)
    rows: list[tuple] = [("", sentence)] if sentence else []
    rows.append(("Rule", card.description))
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
    K.RUN_STREAK_YARDS, K.AFTER_COMPLETION_YARDS, K.RUN_BIG_PLAY, K.PASS_BIG_PLAY,
    K.REPEAT_PLAY_ENERGY, K.MAIN_LEAD_POWER, K.HAND_COUNT_YARDS, K.TAKEAWAY_DRIVE_YARDS,
})
DEFENSE_KINDS = frozenset({
    K.DEFENSE_POWER_BOOST, K.DEFENSE_STAMINA_BOOST, K.DEFENSE_POWER_FLOOR, K.DEFENSIVE_IDENTITY_YARDS,
    K.RIVAL_RUN_LOSS, K.RIVAL_PASS_INCOMPLETE, K.RIVAL_RUN_BIG_PLAY, K.RIVAL_PASS_BIG_PLAY,
    K.SAME_CALL_STREAK_YARDS, K.CALL_VARIETY_YARDS, K.SHORT_HAND_YARDS, K.TIRED_LEAD_YARDS,
    K.ALLOWED_FIRST_DOWN_YARDS,
})


def coach_upgrade_area(kind: K) -> str:
    """OFFENSE, DEFENSE, SPECIAL TEAMS, or WHOLE TEAM (power for all 8 players)."""
    if kind in OFFENSE_KINDS:
        return "OFFENSE"
    if kind in DEFENSE_KINDS:
        return "DEFENSE"
    return "SPECIAL TEAMS" if kind is K.SPECIAL_TEAMS else "WHOLE TEAM"
