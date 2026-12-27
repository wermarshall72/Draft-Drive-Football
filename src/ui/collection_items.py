"""What the Collection holds: every play, defense call, card, player, coach, and upgrade a
player can get, built from the game's catalogs so a new one appears on its own.

No drawing here. An item's one line comes from ``football_effect_lines`` and its rarity,
price, and first week from the shop. ``owned_marks`` says what the human has
right now, read only from their own playbook, players, coaches, and shop purchases:
never from the match or the rival.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import lru_cache

from src.engine import football_pauses
from src.engine.football_coaches import (
    HEAD_COACHES,
    FootballCoachProfile,
    FootballCoachSide,
)
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    FootballPlayDefinition,
    FootballSchemeDefinition,
)
from src.engine.football_effect_lines import (
    BYE_WEEK_LINE,
    CARD_LINES,
    CARD_UPGRADE_LINES,
    REMOVAL_LINE,
    EffectLine,
    bonus_line,
    head_coach_line,
    payday_line,
    perk_line,
    sponsor_line,
)
from src.engine.football_enums import FootballPosition, FootballTransferTier
from src.engine.football_player_catalog import (
    DEFENSE_PERKS,
    DRAFT_BASE_STATS,
    OFFENSE_PERKS,
    OFFENSIVE_POSITIONS,
    TRANSFER_BASE_STATS,
)
from src.engine.football_run_state import FootballGameControllerState
from src.engine.football_shop_catalog import (
    BYE_WEEK_CARD,
    COACH_UPGRADE_CATALOG,
    PLAYER_UPGRADE_CATALOG,
    SPONSOR_CATALOG,
    TRANSFER_CATALOG,
    _play_scheme_catalog,
)
from src.engine.football_shop_models import (
    RARITY_UNLOCK_WEEKS,
    UPGRADE_STAT_NAMES,
    FootballByeWeek,
    FootballShopCard,
    FootballShopRarity,
    FootballUpgradeDuration,
    FootballUpgradeStat,
)
from src.ui.football_card_tags import TAG_TEXT
from src.ui.football_coach_upgrade_details import coach_card_line
from src.ui.football_inspect import player_upgrade_effect, player_upgrade_inspect
from src.ui.football_player_perks import POSITION_SHORT
from src.ui.football_transfer_view import TIER_LABELS
from src.ui.stat_text import BIG_PLAY_DEFENSE, BIG_PLAY_OFFENSE
from src.ui.upgrade_symbols import DURATION_WORDS

STATS_NOTE = "Every player trades some of one stat for another."

PLAYBOOK_CATALOG = _play_scheme_catalog()  # what the shop's PLAYBOOK section offers

PLAYS = "PLAYS"
BONUS = "BONUS + SHOP"
PLAYERS = "PLAYERS"
COACHES = "COACHES"
UPGRADES = "UPGRADES"
TABS = (PLAYS, BONUS, PLAYERS, COACHES, UPGRADES)

# Headings, in the order they appear.
PLAY_GROUP, CALL_GROUP, SPECIAL_GROUP = "PLAYS", "DEFENSE CALLS", "SPECIAL VERSIONS"
BONUS_GROUP, ENERGY_GROUP, SERVICE_GROUP = "BONUS CARDS", "ENERGY CARDS", "CARD SERVICES"
PAYDAY_GROUP, BYE_GROUP = "PAYDAY CARDS", "BYE WEEK"
OFFENSE_PERK_GROUP, DEFENSE_PERK_GROUP = "OFFENSE PERKS", "DEFENSE PERKS"
HEAD_GROUP, SHOP_COACH_GROUP = "HEAD COACHES", "SHOP COACHES"
NEXT_GROUP, RUN_GROUP = DURATION_WORDS[FootballUpgradeDuration.TEMPORARY], DURATION_WORDS[FootballUpgradeDuration.PERMANENT]
SPONSOR_GROUP = "SPONSOR"

_DURATION_GROUPS = {
    FootballUpgradeDuration.TEMPORARY: NEXT_GROUP, FootballUpgradeDuration.PERMANENT: RUN_GROUP,
}


@dataclass(frozen=True)
class StatLine:
    """A player's stats from one source ("DRAFT", "RARE TRANSFER"): the base each one
    trades around. A Transfer's also has its rarity, price, and first week."""

    label: str
    power: int
    big_play_pct: int
    stamina_pct: int
    rarity: FootballShopRarity | None = None
    cost: int | None = None
    week: int | None = None


@dataclass(frozen=True)
class RarityRow:
    """A player upgrade at one rarity."""

    rarity: FootballShopRarity
    amount: str
    week: int
    defense: str | None = None  # a defender's amount, where it isn't the same


@dataclass(frozen=True)
class CollectionItem:
    """One entry. ``subject`` is the catalog object its picture is drawn from."""

    key: str
    tab: str
    group: str
    name: str
    subject: object
    covers: tuple[str, ...]  # the catalog ids it stands for
    line: EffectLine  # what it does, the same words as everywhere else
    kind: str = ""  # a quiet line under the name ("HEAD COACH · OFFENSE")
    rarity: FootballShopRarity | None = None
    cost: int | None = None
    week: int | None = None
    # A play's or defense call's four versions, one per lead.
    leads: tuple[FootballPlayDefinition | FootballSchemeDefinition, ...] = ()
    facts: tuple[str, ...] = ()
    stats: tuple[StatLine, ...] = ()
    rarity_rows: tuple[RarityRow, ...] = ()
    duration: FootballUpgradeDuration | None = None  # a player upgrade's


def first_week(card: FootballShopCard) -> int:
    """The first week whose shop can offer ``card``. Remove One Card ignores the rarity
    unlocks (``ShopOffersMixin``)."""
    return 1 if card.is_removal else RARITY_UNLOCK_WEEKS[card.rarity]


def _shop_fields(card: FootballShopCard) -> dict:
    return {"rarity": card.rarity, "cost": card.cost, "week": first_week(card)}


# -- the tabs ---------------------------------------------------------------------------


def _play_items() -> list[CollectionItem]:
    # One entry per play and call, standing for its four leads.
    plays: dict[object, list[FootballShopCard]] = {}
    calls: dict[object, list[FootballShopCard]] = {}
    versions: dict[object, list[FootballShopCard]] = {}
    for card in PLAYBOOK_CATALOG:
        definition = card.football_card
        if definition is None:
            continue
        if definition.effect is not None:
            versions.setdefault(definition.effect, []).append(card)
        else:
            group = plays if isinstance(definition, FootballPlayDefinition) else calls
            group.setdefault(definition.family, []).append(card)
    items = []
    for group, prefix, by_family in ((PLAY_GROUP, "play", plays), (CALL_GROUP, "scheme", calls)):
        for family, cards in by_family.items():
            partner = next(f for f in by_family if f is not family and f.is_run is family.is_run)
            facts = ((f"Stopped by {family.label} Defense, slowed by {partner.label} Defense.",)
                     if prefix == "play" else ())  # a defense's own line says it
            items.append(CollectionItem(
                f"{prefix}:{family.value}", PLAYS, group, cards[0].name, cards[0].football_card,
                tuple(card.card_id for card in cards), EffectLine(None, cards[0].description),
                leads=tuple(card.football_card for card in cards), facts=facts, **_shop_fields(cards[0]),
            ))
    # Plays' effects first, then defense calls', each in the catalog's order.
    for effect, cards in sorted(versions.items(), key=lambda entry: entry[0].defensive):
        what = "defense call" if effect.defensive else "play"
        items.append(CollectionItem(
            f"effect:{effect.value}", PLAYS, SPECIAL_GROUP, TAG_TEXT[effect], effect,
            tuple(card.card_id for card in cards), CARD_LINES[effect],
            kind="SPECIAL DEFENSE CALL" if effect.defensive else "SPECIAL PLAY",
            facts=(f"Comes on any {what}, with any lead.",),
            **_shop_fields(cards[0]),
        ))
    return items


def _bonus_group(card: FootballShopCard) -> str | None:
    if card.bonus_card is not None:
        return ENERGY_GROUP if card.bonus_card.offense_bars else BONUS_GROUP
    if card.payday is not None:
        return PAYDAY_GROUP
    return SERVICE_GROUP if card.is_card_pick else None


def _card_line(card: FootballShopCard) -> EffectLine:
    """The line of a bonus card, card service, Payday card, or the Bye Week."""
    if card.bonus_card is not None:
        return bonus_line(card.bonus_card.action)
    if card.payday is not None:
        return payday_line()
    if card.card_upgrade is not None:
        return CARD_UPGRADE_LINES[card.card_upgrade]
    return REMOVAL_LINE if card.is_removal else BYE_WEEK_LINE


def _bonus_items() -> list[CollectionItem]:
    order = (BONUS_GROUP, ENERGY_GROUP, SERVICE_GROUP, PAYDAY_GROUP, BYE_GROUP)
    kinds = {BONUS_GROUP: "BONUS CARD", ENERGY_GROUP: "ENERGY CARD", SERVICE_GROUP: "SHOP SERVICE",
             PAYDAY_GROUP: "PAYDAY CARD", BYE_GROUP: "ONCE A RUN"}
    cards = [(_bonus_group(card), card) for card in PLAYBOOK_CATALOG if card.football_card is None]
    cards.append((BYE_GROUP, BYE_WEEK_CARD))
    return [
        CollectionItem(card.card_id, BONUS, group, card.name, card, (card.card_id,), _card_line(card),
                       kind=kinds[group], **_shop_fields(card))
        for group, card in sorted(cards, key=lambda entry: order.index(entry[0]))
    ]


def _player_items() -> list[CollectionItem]:
    """The 20 player perks. Any player of a side can have any of its perks, so the stats of
    a drafted player and of each Transfer are the same for all of them."""
    prices = {card.transfer.tier: _shop_fields(card) for card in TRANSFER_CATALOG}
    stats = (StatLine("DRAFT", *DRAFT_BASE_STATS), *(
        StatLine(TIER_LABELS[tier], *TRANSFER_BASE_STATS[tier], **prices[tier]) for tier in FootballTransferTier))
    return [
        CollectionItem(
            f"perk:{perk.kind.value}", PLAYERS, group, perk.name, perk, (perk.kind.value,), perk_line(perk.kind),
            kind=f"{side} PERK · DRAFT OR TRANSFER", stats=stats,
        )
        for group, side, perks in ((OFFENSE_PERK_GROUP, "OFFENSE", OFFENSE_PERKS),
                                   (DEFENSE_PERK_GROUP, "DEFENSE", DEFENSE_PERKS))
        for perk in perks
    ]


def head_coach_key(coach: FootballCoachProfile) -> str:
    return f"head:{coach.coach_id}"


def _coach_items() -> list[CollectionItem]:
    items = [
        CollectionItem(
            head_coach_key(coach), COACHES, HEAD_GROUP, coach.name, coach, (head_coach_key(coach),),
            head_coach_line(coach),
            kind=f"HEAD COACH · {'OFFENSE' if coach.side is FootballCoachSide.OFFENSE else 'DEFENSE'}",
            facts=("You pick one offense coach and one defense coach when a run starts.",),
        )
        for coach in HEAD_COACHES
    ]
    items.extend(
        CollectionItem(card.card_id, COACHES, SHOP_COACH_GROUP, card.name, card, (card.card_id,),
                       coach_card_line(card), kind="SHOP COACH", **_shop_fields(card))
        for card in COACH_UPGRADE_CATALOG
        if card.coach_upgrade_effect.kind not in football_pauses.PAUSED_SHOP_COACHES
    )
    return items


def _upgrade_line(cards: list[FootballShopCard]) -> EffectLine:
    """'1 player +1 to +3 power': the least and the most the entry's cards give."""
    amounts = sorted({(card.upgrade.amount, player_upgrade_effect(card.upgrade)[1]) for card in cards})
    stat = cards[0].upgrade.stat
    word = "Big Play" if stat is FootballUpgradeStat.BIG_PLAY else UPGRADE_STAT_NAMES[stat].lower()
    span = " to ".join(dict.fromkeys((amounts[0][1], amounts[-1][1])))
    return EffectLine(None, f"1 player {span} {word}")


def _upgrade_items() -> list[CollectionItem]:
    groups: dict[tuple, list[FootballShopCard]] = {}
    for card in PLAYER_UPGRADE_CATALOG:
        groups.setdefault((card.upgrade.duration, card.upgrade.stat), []).append(card)
    items = []
    for duration in _DURATION_GROUPS:
        for stat in FootballUpgradeStat:
            cards = groups[duration, stat]
            by_rarity: dict[FootballShopRarity, dict[str, str]] = {}  # the amounts, a side each
            for card in cards:
                side = "offense" if card.upgrade.position in OFFENSIVE_POSITIONS else "defense"
                by_rarity.setdefault(card.rarity, {})[side] = player_upgrade_effect(card.upgrade)[1]
            costs = {card.cost for card in cards}
            assert len(costs) == 1, "one price for every rarity and position"
            positions = {card.upgrade.position for card in cards}
            sections = dict(player_upgrade_inspect(cards[0], None).sections)
            items.append(CollectionItem(
                upgrade_key(stat, duration), UPGRADES, _DURATION_GROUPS[duration], UPGRADE_STAT_NAMES[stat],
                stat, tuple(card.card_id for card in cards),
                _upgrade_line(cards),
                kind="PLAYER UPGRADE", duration=duration, cost=costs.pop(),
                facts=(
                    *((f"Offense: {BIG_PLAY_OFFENSE}", f"Defense: {BIG_PLAY_DEFENSE}")
                      if stat is FootballUpgradeStat.BIG_PLAY else ()),
                    *(("Stamina is how much power a tired player keeps.",)
                      if stat is FootballUpgradeStat.STAMINA else ()),
                    " ".join(sections[name] for name in ("Duration", "Limit") if name in sections),
                    f"Can be offered for any of your {len(positions)} positions."),
                rarity_rows=tuple(
                    RarityRow(rarity, by_rarity[rarity]["offense"],
                              first_week(next(card for card in cards if card.rarity is rarity)),
                              by_rarity[rarity]["defense"]
                              if by_rarity[rarity]["defense"] != by_rarity[rarity]["offense"] else None)
                    for rarity in FootballShopRarity if rarity in by_rarity),
            ))
    sponsor = SPONSOR_CATALOG[0]
    items.append(CollectionItem(
        "sponsor", UPGRADES, SPONSOR_GROUP, "Sponsor", sponsor,
        tuple(card.card_id for card in SPONSOR_CATALOG),
        sponsor_line(),
        facts=(f"Can be offered for any of your {len(SPONSOR_CATALOG)} positions.",),
        **_shop_fields(sponsor),
    ))
    return items


def upgrade_key(stat: FootballUpgradeStat, duration: FootballUpgradeDuration) -> str:
    return f"upgrade:{stat.value}:{duration.value}"


_BUILDERS: Mapping[str, Callable[[], list[CollectionItem]]] = {
    PLAYS: _play_items, BONUS: _bonus_items, PLAYERS: _player_items, COACHES: _coach_items,
    UPGRADES: _upgrade_items,
}


@lru_cache(maxsize=None)
def tab_items(tab: str) -> tuple[CollectionItem, ...]:
    return tuple(_BUILDERS[tab]())


def all_items() -> tuple[CollectionItem, ...]:
    return tuple(item for tab in TABS for item in tab_items(tab))


def tab_count(tab: str) -> str:
    """The header's count for a tab."""
    items = tab_items(tab)
    groups = Counter(item.group for item in items)
    if tab == PLAYS:
        return (f"{groups[PLAY_GROUP]} PLAYS · {groups[CALL_GROUP]} DEFENSE CALLS · "
                f"{groups[SPECIAL_GROUP]} SPECIAL VERSIONS")
    if tab == BONUS:
        cards = groups[BONUS_GROUP] + groups[ENERGY_GROUP]
        return f"{cards} BONUS CARDS · {len(items) - cards} SHOP CARDS"
    if tab == PLAYERS:
        return f"{len(items)} PLAYER PERKS"
    if tab == COACHES:
        return f"{groups[HEAD_GROUP]} HEAD COACHES · {groups[SHOP_COACH_GROUP]} SHOP COACHES"
    return f"{len(items)} UPGRADES"


# -- what the human has -------------------------------------------------------------------


@dataclass(frozen=True)
class Owned:
    """The gold line in the panel, and the tile's mark: a count, or "" for a check mark."""

    line: str
    mark: str = ""


def owned_marks(state: FootballGameControllerState | None) -> dict[str, Owned]:
    """What the human has right now, by item key; empty without a run (the home screen)."""
    if state is None:
        return {}
    marks: dict[str, Owned] = {}
    pair = state.selected_coach_pair
    if pair is not None:
        for coach in (pair.offense, pair.defense):
            marks[head_coach_key(coach)] = Owned("ON YOUR TEAM NOW")
    shop = state.shop
    players = state.drafted_players if shop is None else shop.roster.players
    leaders: dict[str, list[str]] = {}
    for position in FootballPosition:
        for kind in players[position].perks if position in players else ():
            leaders.setdefault(f"perk:{kind.value}", []).append(POSITION_SHORT[position])
    for key, positions in leaders.items():
        marks[key] = Owned(f"ON YOUR TEAM NOW: {', '.join(positions)}")
    if shop is None:
        return marks

    copies: Counter[str] = Counter()
    upgraded: Counter[object] = Counter()
    for deck, catalog, prefix in ((shop.offensive_deck, OFFENSIVE_PLAY_CATALOG, "play"),
                                  (shop.defensive_deck, DEFENSIVE_SCHEME_CATALOG, "scheme")):
        for card in deck:
            upgraded.update(card.upgrades)
            if prefix == "play" and card.card_id in BONUS_CARD_CATALOG:
                copies[f"bonus:{card.card_id}"] += 1
                continue
            effect = catalog[card.card_id].effect
            copies[f"{prefix}:{catalog[card.card_id].family.value}" if effect is None else f"effect:{effect.value}"] += 1
    for key, count in copies.items():
        marks[key] = Owned(f"IN YOUR PLAYBOOK: {count}", str(count))
    for card in PLAYBOOK_CATALOG:
        count = upgraded[card.card_upgrade] if card.card_upgrade is not None else 0
        if count:
            marks[card.card_id] = Owned(f"UPGRADED CARDS IN YOUR PLAYBOOK: {count}", str(count))
    if shop.bye_week is FootballByeWeek.PENDING:
        marks[BYE_WEEK_CARD.card_id] = Owned("YOURS: THIS WEEK WILL BE SKIPPED")
    elif shop.bye_week is FootballByeWeek.USED:
        marks[BYE_WEEK_CARD.card_id] = Owned("ALREADY USED THIS RUN")
    for card in shop.owned_coach_upgrades:
        marks[card.card_id] = Owned("ON YOUR TEAM NOW")
    if shop.sponsors:
        covered = ", ".join(POSITION_SHORT[p] for p in FootballPosition if p in shop.sponsors)
        marks["sponsor"] = Owned(f"YOUR SPONSORS: {covered}", str(len(shop.sponsors)))
    bought: dict[str, list] = {}
    permanent = [u for u in shop.run_purchased_upgrades if u.duration is FootballUpgradeDuration.PERMANENT]
    for upgrade in (*permanent, *shop.pending_player_upgrades):
        bought.setdefault(upgrade_key(upgrade.stat, upgrade.duration), []).append(upgrade)
    for key, upgrades in bought.items():
        counts = Counter(upgrade.position for upgrade in upgrades)
        where = ", ".join(POSITION_SHORT[p] + (f" x{counts[p]}" if counts[p] > 1 else "")
                          for p in FootballPosition if counts[p])
        marks[key] = Owned(f"YOU HAVE: {where}", str(len(upgrades)))
    return marks
