"""Shop data: AP and slot constants, sections, rarities and their week unlocks, upgrades,
Transfers, shop cards, and the shop's state view."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from enum import Enum
from types import MappingProxyType

from src.engine.football import FootballCardCopy
from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    FootballBonusCardDefinition,
    FootballPlayDefinition,
    FootballSchemeDefinition,
)
from src.engine.football_enums import (
    PASS_FAMILIES,
    RUN_FAMILIES,
    FootballCardUpgrade,
    FootballCoachUpgradeEffect,
    FootballPosition,
    FootballTransferTier,
)
from src.engine.football_playoffs import FINAL_GAME_NUMBER, REGULAR_SEASON_GAMES
from src.engine.football_roster import MAX_BIG_PLAY, FootballPlayer, FootballRoster
from src.engine.football_rules import coached_player_baseline_stats

ACTION_POINT_BUDGET = 12  # new AP each shop; what the last shop left is added to it
# Each section opens with 4 slots; slots 5 and 6 are unlocked for the run, in order.
SHOP_SLOT_COUNT = 4
MAX_SHOP_SLOTS = 6
SLOT_UNLOCK_COSTS = MappingProxyType({5: 4, 6: 5})
MAX_OWNED_COACHES = 5  # the two head coaches picked at the start don't count
SPONSOR_COST = 4
SPONSOR_AP = 1  # each Sponsor's AP in every later shop
PAYDAY_COST = 2
PAYDAY_CARDS_PER_AP = 2  # a Payday card pays 1 AP per this many matching owned cards
BYE_WEEK_COST = 6
CARD_REMOVAL_COST = 2
# Card upgrades (plan step 22G): shop-only services like Remove One Card.
CARD_UPGRADE_COSTS = MappingProxyType({
    FootballCardUpgrade.POWER: 3,
    FootballCardUpgrade.NO_TIRE: 4,
})
MIN_PLAYBOOK_DECK_SIZE = 4
TRANSFER_COSTS = MappingProxyType({
    FootballTransferTier.RARE: 4,
    FootballTransferTier.VERY_RARE: 6,
})


class FootballShopSection(str, Enum):
    TEAM = "team"  # player upgrades, coaches, Transfers, Sponsor, and Bye Week
    PLAYBOOK = "playbook"  # plays, calls, bonus cards, services, and Payday cards


class FootballPayday(str, Enum):
    """Which owned cards a Payday card pays for."""

    RUN = "run"
    PASS = "pass"
    RUN_STOP = "run_stop"
    PASS_STOP = "pass_stop"


class FootballByeWeek(str, Enum):
    """The run's one Bye Week once bought: waiting for Finish Shop, then used."""

    PENDING = "pending"
    USED = "used"


def coach_sale_price(cost: int) -> int:
    """AP back for selling a coach: half its price, rounded down."""
    return cost // 2


def payday_payout(
    payday: FootballPayday,
    offensive_deck: tuple[FootballCardCopy, ...],
    defensive_deck: tuple[FootballCardCopy, ...],
) -> int:
    """AP a Payday card pays for the decks as they are: 1 per 2 matching owned cards,
    rounded down. Every copy counts, special versions included; bonus cards don't."""
    offense = payday in (FootballPayday.RUN, FootballPayday.PASS)
    families = RUN_FAMILIES if payday in (FootballPayday.RUN, FootballPayday.RUN_STOP) else PASS_FAMILIES
    catalog = OFFENSIVE_PLAY_CATALOG if offense else DEFENSIVE_SCHEME_CATALOG
    definitions = (catalog.get(card.card_id) for card in (offensive_deck if offense else defensive_deck))
    matching = sum(1 for definition in definitions
                   if definition is not None and definition.family in families)
    return matching // PAYDAY_CARDS_PER_AP


class FootballShopRarity(str, Enum):
    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    VERY_RARE = "very_rare"


# How likely one shop item of each rarity is, against every other item its section
# could offer (plan step 22H): an item's chance is its weight over the total weight
# of the section's unlocked, eligible items. All 1: every item is equally likely.
# This table is the only place the odds live: 0.5 for Very Rare makes each Very
# Rare item half as likely as a weight-1 item. Remove One Card and the card
# upgrades are ordinary items; one position's Transfers of one rarity are one item, and
# so are the four leads of one play or call version.
SHOP_ITEM_WEIGHTS: Mapping[FootballShopRarity, float] = MappingProxyType(
    {
        FootballShopRarity.COMMON: 1.0,
        FootballShopRarity.UNCOMMON: 1.0,
        FootballShopRarity.RARE: 1.0,
        FootballShopRarity.VERY_RARE: 1.0,
    }
)


# The plays and calls together, by the rarity that unlocks them: what they weigh against a
# bonus card's, service's, or Payday card's 1, and how many items share that weight evenly.
# The weights are those of before plan step 29's new versions (1.5 an item, from step 24A),
# so more versions make each play or call item rarer and leave everything else as common as
# it was.
PLAY_CALL_WEIGHTS: Mapping[FootballShopRarity, float] = MappingProxyType({
    FootballShopRarity.COMMON: 12.0,
    FootballShopRarity.UNCOMMON: 30.0,
    FootballShopRarity.RARE: 30.0,
    FootballShopRarity.VERY_RARE: 6.0,
})
PLAY_CALL_ITEMS: Mapping[FootballShopRarity, int] = MappingProxyType({
    FootballShopRarity.COMMON: 8,
    FootballShopRarity.UNCOMMON: 40,
    FootballShopRarity.RARE: 32,
    FootballShopRarity.VERY_RARE: 4,
})


def play_call_item_weight(game_number: int) -> float:
    """The weight of every play and call item in this week's shop, plain ones included."""
    unlocked = [rarity for rarity in FootballShopRarity if rarity_unlocked(rarity, game_number)]
    return (sum(PLAY_CALL_WEIGHTS[rarity] for rarity in unlocked)
            / sum(PLAY_CALL_ITEMS[rarity] for rarity in unlocked))


def shop_item_weight(
    rarity: FootballShopRarity, *, play_or_call: bool = False, game_number: int = 1,
) -> float:
    return SHOP_ITEM_WEIGHTS[rarity] * (play_call_item_weight(game_number) if play_or_call else 1.0)


# Each rarity is offered from the shop before this week on (plan step 10),
# counted by week (``game_number``), so a Bye Week does not shift it; playoff
# shops come after week 7 and offer everything.
RARITY_UNLOCK_WEEKS = MappingProxyType(
    {
        FootballShopRarity.COMMON: 1,
        FootballShopRarity.UNCOMMON: 3,
        FootballShopRarity.RARE: 5,
        FootballShopRarity.VERY_RARE: 7,
    }
)


def rarity_unlocked(rarity: FootballShopRarity, game_number: int) -> bool:
    """Whether the shop before week ``game_number`` offers this rarity."""
    return game_number >= RARITY_UNLOCK_WEEKS[rarity]


def unlocked_rarities(game_number: int) -> tuple[FootballShopRarity, ...]:
    return tuple(
        rarity for rarity in FootballShopRarity if rarity_unlocked(rarity, game_number)
    )


def rarity_unlocking_at(game_number: int) -> FootballShopRarity | None:
    """The rarity the shop before week ``game_number`` unlocks, if any (the
    shop's one-time unlock popup); never a playoff shop."""
    if game_number > REGULAR_SEASON_GAMES:
        return None
    for rarity, week in RARITY_UNLOCK_WEEKS.items():
        if week == game_number and week > 1:
            return rarity
    return None


class FootballUpgradeStat(str, Enum):
    POWER = "power"
    STAMINA = "stamina"
    BIG_PLAY = "big_play"


UPGRADE_STAT_NAMES: Mapping[FootballUpgradeStat, str] = MappingProxyType({
    FootballUpgradeStat.POWER: "Power", FootballUpgradeStat.STAMINA: "Stamina",
    FootballUpgradeStat.BIG_PLAY: "Big Play",
})


class FootballUpgradeDuration(str, Enum):
    PERMANENT = "permanent"
    TEMPORARY = "temporary"


@dataclass(frozen=True)
class FootballUpgrade:
    """A repeatable single-player stat upgrade."""

    upgrade_id: str
    name: str
    description: str
    position: FootballPosition
    stat: FootballUpgradeStat
    amount: float
    cost: int
    rarity: FootballShopRarity = FootballShopRarity.COMMON
    duration: FootballUpgradeDuration = FootballUpgradeDuration.PERMANENT


@dataclass(frozen=True)
class FootballTransfer:
    """A Transfer offer: someone joins at ``position``. The shop rolls who when it is drawn."""

    position: FootballPosition
    tier: FootballTransferTier

    @property
    def card_id(self) -> str:
        return f"transfer_{self.tier.value}_{self.position.value.lower()}"

    @property
    def cost(self) -> int:
        return TRANSFER_COSTS[self.tier]


@dataclass(frozen=True)
class FootballTransferLoss:
    """What leaves with the current player when a Transfer replaces them."""

    player: FootballPlayer
    permanent_upgrades: tuple["FootballUpgrade", ...]
    pending_upgrades: tuple["FootballUpgrade", ...]
    sponsor: bool = False  # their Sponsor (+1 AP every shop) leaves too

    @property
    def upgrade_count(self) -> int:
        return len(self.permanent_upgrades) + len(self.pending_upgrades)


@dataclass(frozen=True)
class FootballStatProjection:
    before: float
    after: float

    @property
    def change(self) -> float:
        return self.after - self.before


@dataclass(frozen=True)
class FootballUpgradeProjection:
    run: FootballStatProjection
    next_match: FootballStatProjection
    effective_next_match: FootballStatProjection


FootballShopEligibility = Callable[[FootballRoster], bool]
FootballShopEffect = Callable[[FootballRoster], FootballRoster]


@dataclass(frozen=True)
class FootballShopCard:
    """Typed catalog entry shared by future shop sections and live upgrades."""

    card_id: str
    name: str
    description: str
    section: FootballShopSection
    rarity: FootballShopRarity
    cost: int
    eligible: FootballShopEligibility = field(compare=False, repr=False)
    effect: FootballShopEffect = field(compare=False, repr=False)
    upgrade: FootballUpgrade | None = None
    football_card: FootballPlayDefinition | FootballSchemeDefinition | None = None
    bonus_card: FootballBonusCardDefinition | None = None
    is_removal: bool = False
    coach_upgrade_effect: FootballCoachUpgradeEffect | None = None
    transfer: FootballTransfer | None = None
    # A card-upgrade service (plan step 22G): bought, then one owned copy is picked.
    card_upgrade: FootballCardUpgrade | None = None
    # A Sponsor for this position's player (plan step 22K).
    sponsor: FootballPosition | None = None
    payday: FootballPayday | None = None
    is_bye_week: bool = False

    @property
    def is_card_pick(self) -> bool:
        """A Playbook-pick service: Remove One Card or a card upgrade."""
        return self.is_removal or self.card_upgrade is not None

    def __post_init__(self) -> None:
        if not isinstance(self.card_id, str) or not self.card_id.strip():
            raise ValueError("Shop card id must be a non-empty string.")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Shop card name must be a non-empty string.")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("Shop card description must be a non-empty string.")
        if not isinstance(self.section, FootballShopSection):
            raise ValueError("Shop card section must be a FootballShopSection.")
        if not isinstance(self.rarity, FootballShopRarity):
            raise ValueError("Shop card rarity must be a FootballShopRarity.")
        if isinstance(self.cost, bool) or not isinstance(self.cost, int) or self.cost <= 0:
            raise ValueError("Shop card cost must be a positive integer.")
        if not callable(self.eligible) or not callable(self.effect):
            raise ValueError("Shop cards must define eligibility and an effect.")
        if not isinstance(self.is_removal, bool):
            raise ValueError("Removal status must be a boolean.")
        if self.upgrade is not None and (
            self.section is not FootballShopSection.TEAM
            or not isinstance(self.upgrade, FootballUpgrade)
        ):
            raise ValueError("Player upgrade data is only valid for player cards.")
        if self.upgrade is not None and (
            self.card_id != self.upgrade.upgrade_id
            or self.name != self.upgrade.name
            or self.description != self.upgrade.description
            or self.rarity is not self.upgrade.rarity
            or self.cost != self.upgrade.cost
        ):
            raise ValueError("Player card metadata must match its upgrade.")
        if self.football_card is not None and (
            self.section is not FootballShopSection.PLAYBOOK
            or not isinstance(
                self.football_card,
                (FootballPlayDefinition, FootballSchemeDefinition),
            )
        ):
            raise ValueError("Football playbook data is only valid for play/scheme cards.")
        if self.bonus_card is not None and (
            self.section is not FootballShopSection.PLAYBOOK
            or not isinstance(self.bonus_card, FootballBonusCardDefinition)
            or self.card_id != f"bonus:{self.bonus_card.card_id}"
            or self.name != self.bonus_card.name
        ):
            raise ValueError("Bonus-card data is only valid for matching playbook cards.")
        if self.football_card is not None and self.bonus_card is not None:
            raise ValueError("A shop card cannot be both a play and a bonus card.")
        if self.is_removal and self.section is not FootballShopSection.PLAYBOOK:
            raise ValueError("Removal offers are only valid in the play/scheme section.")
        if self.card_upgrade is not None and (
            not isinstance(self.card_upgrade, FootballCardUpgrade)
            or self.section is not FootballShopSection.PLAYBOOK
            or self.is_removal
            or self.football_card is not None
            or self.bonus_card is not None
        ):
            raise ValueError("A card upgrade is a play/scheme service of its own.")
        if self.coach_upgrade_effect is not None and (
            self.section is not FootballShopSection.TEAM
            or not isinstance(self.coach_upgrade_effect, FootballCoachUpgradeEffect)
            or self.card_id != self.coach_upgrade_effect.upgrade_id
        ):
            raise ValueError("Coach data is only valid on matching team cards.")
        if (self.sponsor is not None or self.is_bye_week) and (
            self.section is not FootballShopSection.TEAM
        ):
            raise ValueError("Sponsors and the Bye Week are only valid as team cards.")
        if self.payday is not None and self.section is not FootballShopSection.PLAYBOOK:
            raise ValueError("Payday cards are only valid as playbook cards.")
        if self.transfer is not None and (
            self.section is not FootballShopSection.TEAM
            or not isinstance(self.transfer, FootballTransfer)
            or self.upgrade is not None
            or self.card_id != self.transfer.card_id
            or self.cost != self.transfer.cost
        ):
            raise ValueError("Transfer data is only valid on matching player cards.")


@dataclass(frozen=True)
class FootballShopSlotState:
    section: FootballShopSection
    slot_number: int
    unlocked: bool
    card: FootballShopCard | None
    purchased: bool
    unlock_cost: int | None
    can_unlock: bool
    disabled_reason: str | None
    coach_slot: bool = False  # TEAM's first slot while it holds the shop's sure coach


@dataclass(frozen=True)
class FootballShopSectionState:
    section: FootballShopSection
    title: str
    slots: tuple[FootballShopSlotState, ...]
    catalog_available: bool


def next_day_price(day: int) -> int:
    """What Next Day costs on shop day ``day``: 1 AP on day 1, then one more each day.
    Every shop opens on day 1, so the price starts over there."""
    return day


@dataclass(frozen=True)
class FootballShopState:
    game_number: int
    day: int
    remaining_ap: int
    sections: tuple[FootballShopSectionState, ...]
    purchased_cards: tuple[FootballShopCard, ...]
    roster: FootballRoster
    finished: bool
    run_purchased_upgrades: tuple[FootballUpgrade, ...]
    offensive_deck: tuple[FootballCardCopy, ...]
    defensive_deck: tuple[FootballCardCopy, ...]
    # The pending Playbook pick: Remove One Card or a card upgrade (its card says
    # which), bought and waiting for an owned copy or a cancel.
    pending_removal: FootballShopCard | None
    owned_coach_upgrades: tuple[FootballShopCard, ...] = ()
    # Positions whose player has a Sponsor, in the order they were bought.
    sponsors: tuple[FootballPosition, ...] = ()
    bye_week: FootballByeWeek | None = None
    pending_player_upgrades: tuple[FootballUpgrade, ...] = ()
    # Each visible Transfer offer's rolled player.
    transfer_offers: Mapping[str, FootballPlayer] = field(
        default_factory=lambda: MappingProxyType({})
    )

    @property
    def next_day_price(self) -> int:
        return next_day_price(self.day)

    @property
    def is_last_shop(self) -> bool:
        """The shop before the championship: no later shop, so AP can't be saved."""
        return self.game_number >= FINAL_GAME_NUMBER

    @property
    def future_shop_ap_bonus(self) -> int:
        """Extra AP the Sponsors bring to every later shop."""
        return SPONSOR_AP * len(self.sponsors)

    @property
    def coaches_full(self) -> bool:
        return len(self.owned_coach_upgrades) >= MAX_OWNED_COACHES

    def payday_payout(self, card: FootballShopCard) -> int:
        """What a Payday card pays right now."""
        assert card.payday is not None
        return payday_payout(card.payday, self.offensive_deck, self.defensive_deck)

    @property
    def next_match_roster(self) -> FootballRoster:
        return apply_player_upgrades(self.roster, self.pending_player_upgrades)

    def coached_player_stats(
        self, roster: FootballRoster, position: FootballPosition
    ) -> tuple[float, float, float]:
        effects = tuple(card.coach_upgrade_effect for card in self.owned_coach_upgrades
                        if card.coach_upgrade_effect is not None)
        return coached_player_baseline_stats(roster, position, effects)

    def coached_player_stat(
        self, roster: FootballRoster, position: FootballPosition, stat: FootballUpgradeStat
    ) -> float:
        index = {FootballUpgradeStat.POWER: 0, FootballUpgradeStat.BIG_PLAY: 1,
                 FootballUpgradeStat.STAMINA: 2}[stat]
        return self.coached_player_stats(roster, position)[index]

    def project_player_upgrade(self, upgrade: FootballUpgrade) -> FootballUpgradeProjection:
        """Preview both scopes in the same order used by purchases and matches."""
        before_run = self.roster
        before_match = self.next_match_roster
        if upgrade.duration is FootballUpgradeDuration.PERMANENT:
            after_run = apply_player_upgrade(before_run, upgrade)
            after_match = apply_player_upgrades(after_run, self.pending_player_upgrades)
        else:
            after_run = before_run
            after_match = apply_player_upgrade(before_match, upgrade)

        def value(roster: FootballRoster) -> float:
            return player_upgrade_stat_value(roster.players[upgrade.position], upgrade.stat)

        return FootballUpgradeProjection(
            FootballStatProjection(value(before_run), value(after_run)),
            FootballStatProjection(value(before_match), value(after_match)),
            FootballStatProjection(
                self.coached_player_stat(before_match, upgrade.position, upgrade.stat),
                self.coached_player_stat(after_match, upgrade.position, upgrade.stat),
            ),
        )

    @property
    def offer(self) -> tuple[FootballUpgrade, ...]:
        section = self.section(FootballShopSection.TEAM)
        return tuple(
            slot.card.upgrade
            for slot in section.slots
            if slot.unlocked and slot.card is not None and slot.card.upgrade is not None
        )

    @property
    def purchased_upgrades(self) -> tuple[FootballUpgrade, ...]:
        return self.run_purchased_upgrades

    def transfer_player(self, card: FootballShopCard) -> FootballPlayer | None:
        """The player a visible Transfer offer would bring, or None."""
        return self.transfer_offers.get(card.card_id) if card.transfer else None

    def transfer_loss(self, position: FootballPosition) -> FootballTransferLoss:
        """The current player at ``position`` and every upgrade that leaves with them."""
        return transfer_loss(self.roster, position, self.run_purchased_upgrades,
                             self.pending_player_upgrades, self.sponsors)

    def section(self, section: FootballShopSection) -> FootballShopSectionState:
        for state in self.sections:
            if state.section is section:
                return state
        raise ValueError(f"Unknown shop section: {section!r}.")


def transfer_loss(
    roster: FootballRoster,
    position: FootballPosition,
    run_upgrades: tuple[FootballUpgrade, ...] | list[FootballUpgrade],
    pending_upgrades: tuple[FootballUpgrade, ...] | list[FootballUpgrade],
    sponsors: tuple[FootballPosition, ...] | list[FootballPosition] = (),
) -> FootballTransferLoss:
    """The player at ``position`` plus their permanent and still-pending upgrades and
    their Sponsor."""
    return FootballTransferLoss(
        player=roster.players[position],
        permanent_upgrades=tuple(
            upgrade for upgrade in run_upgrades
            if upgrade.position is position
            and upgrade.duration is FootballUpgradeDuration.PERMANENT
        ),
        pending_upgrades=tuple(
            upgrade for upgrade in pending_upgrades if upgrade.position is position
        ),
        sponsor=position in sponsors,
    )


def player_upgrade_effect_text(stat: FootballUpgradeStat, amount: float) -> str:
    if stat is FootballUpgradeStat.POWER:
        return f"+{amount:g} Power"
    if stat is FootballUpgradeStat.STAMINA:
        return f"+{amount * 100:g} percentage points Stamina"
    return f"+{amount * 100:g} percentage points Big Play"


def player_upgrade_stat_value(player: FootballPlayer, stat: FootballUpgradeStat) -> float:
    if stat is FootballUpgradeStat.POWER:
        return player.power
    if stat is FootballUpgradeStat.STAMINA:
        return player.stamina
    return player.big_play


def apply_player_upgrade(roster: FootballRoster, upgrade: FootballUpgrade) -> FootballRoster:
    player = roster.players[upgrade.position]
    if upgrade.stat is FootballUpgradeStat.POWER:
        updated_player = replace(player, power=player.power + upgrade.amount)
    elif upgrade.stat is FootballUpgradeStat.STAMINA:
        updated_player = replace(player, stamina=min(1.0, player.stamina + upgrade.amount))
    else:
        updated_player = replace(player, big_play=min(MAX_BIG_PLAY, player.big_play + upgrade.amount))
    players = dict(roster.players)
    players[upgrade.position] = updated_player
    return replace(roster, players=players)


def apply_player_upgrades(
    roster: FootballRoster, upgrades: tuple[FootballUpgrade, ...] | list[FootballUpgrade]
) -> FootballRoster:
    for upgrade in upgrades:
        roster = apply_player_upgrade(roster, upgrade)
    return roster
