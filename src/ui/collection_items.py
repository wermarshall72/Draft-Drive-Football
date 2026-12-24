"""What the Collection holds: every play, defense call, card, player, coach, and upgrade a
player can get, built from the game's catalogs so a new one appears on its own.

No drawing here. An item's plain sentence comes from ``collection_text``; its exact rules,
rarity, price, and first week are the game's own. ``owned_marks`` says what the human has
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
    DEFENSIVE_COACHES,
    OFFENSIVE_COACHES,
    FootballCoachProfile,
    FootballCoachSide,
)
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    FootballPlayDefinition,
)
from src.engine.football_enums import FootballPosition
from src.engine.football_player_catalog import (
    BASIC_BASE_STATS,
    PLAYER_TYPES_BY_POSITION,
    TRANSFER_BASE_STATS,
    player_type_for_id,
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
    FootballByeWeek,
    FootballShopCard,
    FootballShopRarity,
    FootballUpgradeDuration,
    FootballUpgradeStat,
)
from src.ui.collection_text import SENTENCES
from src.ui.football_card_tags import EFFECT_TEXT, TAG_TEXT
from src.ui.football_coach_perks import COACH_POSITION_ORDER, coach_perk_rules, modifier_text
from src.ui.football_inspect import player_upgrade_effect, player_upgrade_inspect
from src.ui.football_player_perks import POSITION_SHORT, limit_label, perk_rules
from src.ui.football_transfer_view import POSITION_NAMES, TIER_LABELS

STATS_NOTE = "Each player's stats vary a little from these."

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
HEAD_GROUP, SHOP_COACH_GROUP = "HEAD COACHES", "SHOP COACHES"
NEXT_GROUP, RUN_GROUP, SPONSOR_GROUP = "NEXT GAME", "REST OF THE RUN", "SPONSOR"

_DURATION_GROUPS = {
    FootballUpgradeDuration.TEMPORARY: NEXT_GROUP, FootballUpgradeDuration.PERMANENT: RUN_GROUP,
}
_STAT_NAMES = {
    FootballUpgradeStat.POWER: "Power", FootballUpgradeStat.STAMINA: "Stamina",
    FootballUpgradeStat.VOLATILITY: "Volatility",
}


@dataclass(frozen=True)
class StatLine:
    """A player's stats from one source ("DRAFT", "RARE TRANSFER"): the base each one
    rolls close to. A Transfer's also has its rarity, price, and first week."""

    label: str
    power: int
    volatility_pct: int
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


@dataclass(frozen=True)
class CollectionItem:
    """One entry. ``subject`` is the catalog object its picture is drawn from."""

    key: str
    tab: str
    group: str
    name: str
    subject: object
    covers: tuple[str, ...]  # the catalog ids it stands for
    rules: str
    kind: str = ""  # a quiet line under the name ("HEAD COACH · OFFENSE")
    rarity: FootballShopRarity | None = None
    cost: int | None = None
    week: int | None = None
    facts: tuple[str, ...] = ()
    stats: tuple[StatLine, ...] = ()
    rarity_rows: tuple[RarityRow, ...] = ()
    perk: str | None = None  # a player's perk, with its limit
    limit: str | None = None
    # Said instead of the item's own sentence while its perk is paused (``football_pauses``).
    paused_sentence: str | None = None

    @property
    def sentence(self) -> str:
        """The plain sentence, or the game's own text where that is short and plain."""
        return self.paused_sentence or SENTENCES[self.key] or self.rules

    @property
    def shown_rules(self) -> str | None:
        """The exact rules under the sentence; None when they are the sentence."""
        return self.rules if SENTENCES[self.key] and not self.paused_sentence else None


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
            leads = [POSITION_SHORT[card.football_card.lead] for card in cards]
            facts = (
                (", ".join(f"{card.football_card.football_name} ({lead})"
                           for card, lead in zip(cards, leads)) + ".",
                 f"Stopped by Stop {family.label}, slowed by Stop {partner.label}.")
                if prefix == "play" else
                (f"Led by {', '.join(leads[:-1])}, or {leads[-1]}.",
                 f"Stops {family.label}, slows {partner.label}.")
            )
            items.append(CollectionItem(
                f"{prefix}:{family.value}", PLAYS, group, cards[0].name, cards[0].football_card,
                tuple(card.card_id for card in cards), cards[0].description,
                facts=facts, **_shop_fields(cards[0]),
            ))
    # Plays' effects first, then defense calls', each in the catalog's order.
    for effect, cards in sorted(versions.items(), key=lambda entry: entry[0].defensive):
        what = "defense call" if effect.defensive else "play"
        items.append(CollectionItem(
            f"effect:{effect.value}", PLAYS, SPECIAL_GROUP, TAG_TEXT[effect], effect,
            tuple(card.card_id for card in cards), EFFECT_TEXT[effect],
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


def _bonus_items() -> list[CollectionItem]:
    order = (BONUS_GROUP, ENERGY_GROUP, SERVICE_GROUP, PAYDAY_GROUP, BYE_GROUP)
    kinds = {BONUS_GROUP: "BONUS CARD", ENERGY_GROUP: "ENERGY CARD", SERVICE_GROUP: "SHOP SERVICE",
             PAYDAY_GROUP: "PAYDAY CARD", BYE_GROUP: "ONCE A RUN"}
    cards = [(_bonus_group(card), card) for card in PLAYBOOK_CATALOG if card.football_card is None]
    cards.append((BYE_GROUP, BYE_WEEK_CARD))
    return [
        CollectionItem(card.card_id, BONUS, group, card.name, card, (card.card_id,), card.description,
                       kind=kinds[group], **_shop_fields(card))
        for group, card in sorted(cards, key=lambda entry: order.index(entry[0]))
    ]


def _player_items() -> list[CollectionItem]:
    transfers: dict[str, list[FootballShopCard]] = {}
    for card in TRANSFER_CATALOG:
        transfers.setdefault(card.transfer.type_id, []).append(card)
    drafted = {item.type_id for types in PLAYER_TYPES_BY_POSITION.values() for item in types if item.specialist}
    items = []
    for position in FootballPosition:
        types = [item for item in PLAYER_TYPES_BY_POSITION[position] if item.specialist]
        ids = {item.type_id for item in types}
        for card in TRANSFER_CATALOG:  # the ones only a Transfer brings
            if card.transfer.position is position and card.transfer.type_id not in ids:
                types.append(player_type_for_id(card.transfer.type_id))
                ids.add(card.transfer.type_id)
        for player in types:
            cards = transfers.get(player.type_id, [])
            in_draft = player.type_id in drafted
            stats = []
            if in_draft:
                stats.append(StatLine("DRAFT", player.base_power, player.base_volatility_pct,
                                      player.base_stamina_pct))
            for card in cards:
                stats.append(StatLine(TIER_LABELS[card.transfer.tier],
                                      *TRANSFER_BASE_STATS[position][card.transfer.tier], **_shop_fields(card)))
            how = "DRAFT OR TRANSFER" if in_draft and cards else "DRAFT" if in_draft else "TRANSFER ONLY"
            perk = player.perk
            items.append(CollectionItem(
                player.type_id, PLAYERS, POSITION_SHORT[position], player.name, player,
                (*((player.type_id,) if in_draft else ()), *(card.card_id for card in cards)),
                perk_rules(perk) if perk is not None else "", kind=f"{POSITION_NAMES[position].upper()} · {how}",
                rarity=None if in_draft else cards[0].rarity, stats=tuple(stats),
                perk=perk.name if perk is not None else None,
                limit=limit_label(perk) if perk is not None else None,
                paused_sentence=None if perk is not None else (
                    "Starts with more power than a Basic player." if in_draft
                    else "Joins with better stats than any drafted player."),
            ))
    return items


def head_coach_key(coach: FootballCoachProfile) -> str:
    return f"head:{coach.coach_id}"


def _coach_items() -> list[CollectionItem]:
    items = [
        CollectionItem(
            head_coach_key(coach), COACHES, HEAD_GROUP, coach.name, coach, (head_coach_key(coach),),
            coach_perk_rules(coach),
            kind=f"HEAD COACH · {'OFFENSE' if coach.side is FootballCoachSide.OFFENSE else 'DEFENSE'}",
            paused_sentence=None if coach.perk is not None or coach.balanced else coach_perk_rules(coach),
            facts=("Power: " + ", ".join(
                f"{POSITION_SHORT[position]} {modifier_text(value)}" for position in COACH_POSITION_ORDER
                if (value := coach.position_modifiers.get(position))) + ".",
                "You pick your head coaches when a run starts."),
        )
        for coach in (*OFFENSIVE_COACHES, *DEFENSIVE_COACHES)
    ]
    items.extend(
        CollectionItem(card.card_id, COACHES, SHOP_COACH_GROUP, card.name, card, (card.card_id,),
                       card.description, kind="SHOP COACH", **_shop_fields(card))
        for card in COACH_UPGRADE_CATALOG
        if card.coach_upgrade_effect.kind not in football_pauses.PAUSED_SHOP_COACHES
    )
    return items


def _upgrade_items() -> list[CollectionItem]:
    groups: dict[tuple, list[FootballShopCard]] = {}
    for card in PLAYER_UPGRADE_CATALOG:
        groups.setdefault((card.upgrade.duration, card.upgrade.stat), []).append(card)
    items = []
    for duration in _DURATION_GROUPS:
        for stat in FootballUpgradeStat:
            cards = groups[duration, stat]
            by_rarity = {card.rarity: card for card in cards}
            costs = {card.cost for card in cards}
            assert len(costs) == 1, "one price for every rarity and position"
            positions = {card.upgrade.position for card in cards}
            sections = dict(player_upgrade_inspect(cards[0], None).sections)
            items.append(CollectionItem(
                upgrade_key(stat, duration), UPGRADES, _DURATION_GROUPS[duration], _STAT_NAMES[stat],
                stat, tuple(card.card_id for card in cards),
                " ".join(sections[name] for name in ("Duration", "Limit") if name in sections),
                kind=f"PLAYER UPGRADE · {_DURATION_GROUPS[duration]}", cost=costs.pop(),
                facts=(f"Can be offered for any of your {len(positions)} positions.",),
                rarity_rows=tuple(
                    RarityRow(rarity, player_upgrade_effect(by_rarity[rarity].upgrade)[1],
                              first_week(by_rarity[rarity]))
                    for rarity in FootballShopRarity if rarity in by_rarity),
            ))
    sponsor = SPONSOR_CATALOG[0]
    items.append(CollectionItem(
        "sponsor", UPGRADES, SPONSOR_GROUP, "Sponsor", sponsor,
        tuple(card.card_id for card in SPONSOR_CATALOG),
        # The catalog's text for one position, said for whichever player it is.
        sponsor.description.replace(f"Your {POSITION_SHORT[sponsor.sponsor]} ", "Your player ", 1),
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
        return f"{len(items)} PLAYERS"
    if tab == COACHES:
        return f"{groups[HEAD_GROUP]} HEAD COACHES · {groups[SHOP_COACH_GROUP]} SHOP COACHES"
    return f"{len(items)} UPGRADES"


BASIC_NOTE = (
    "The draft can also offer a Basic player with about "
    f"{BASIC_BASE_STATS[0]} power."
)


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
    with_perks = {item.key for item in tab_items(PLAYERS)}
    for player in players.values():
        if player.player_type_id in with_perks:  # a Basic player has no tile
            marks[player.player_type_id] = Owned(
                "ON YOUR TEAM NOW, AS A TRANSFER" if player.transfer is not None else "ON YOUR TEAM NOW")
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
