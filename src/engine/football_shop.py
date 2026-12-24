"""Seeded, framework-independent pre-game shop for interactive football."""

from __future__ import annotations

import random
from collections.abc import Mapping
from dataclasses import replace
from types import MappingProxyType
from typing import Any

from src.engine.football import (
    FootballCardCopy,
    card_copies_from_save_data,
    card_copies_to_save_data,
)
from src.engine.football_enums import FootballPosition
from src.engine.football_roster import FootballPlayer, FootballRoster
from src.engine.football_card_upgrades import upgradable
from src.engine.football_decks import (
    FootballPlayDefinition,
    starting_defensive_deck,
    starting_offensive_deck,
)
from src.engine.save_data import (
    UnsupportedSave,
    build,
    enum_value,
    required,
    items,
    lookup,
    optional,
    rng_from_data,
    rng_to_data,
)
from src.engine.football_shop_catalog import (
    _play_scheme_catalog,
    _transfer_offers_from_save_data,
    TEAM_CATALOG,
)
from src.engine.football_shop_models import (
    apply_player_upgrades,
    ACTION_POINT_BUDGET,
    FootballByeWeek,
    FootballShopCard,
    FootballShopSection,
    FootballShopState,
    FootballUpgrade,
    FootballUpgradeDuration,
    MAX_OWNED_COACHES,
    MAX_SHOP_SLOTS,
    MIN_PLAYBOOK_DECK_SIZE,
    next_day_price,
    SHOP_SLOT_COUNT,
    SLOT_UNLOCK_COSTS,
    SPONSOR_AP,
    coach_sale_price,
    payday_payout,
)
from src.engine.football_shop_offers import ShopOffersMixin


class FootballShop(ShopOffersMixin):
    """Manage a recurring AP shop while keeping upgrades and unlocks for the run."""

    _SECTION_TITLES = {
        FootballShopSection.TEAM: "TEAM",
        FootballShopSection.PLAYBOOK: "PLAYBOOK",
    }

    def __init__(
        self,
        roster: FootballRoster,
        seed: int | None = None,
        *,
        game_number: int = 1,
        rng: random.Random | None = None,
        catalogs: Mapping[
            FootballShopSection, tuple[FootballShopCard, ...]
        ] | None = None,
        unlocked_slots: Mapping[FootballShopSection, int] | None = None,
        deck_owner: str = "human",
    ) -> None:
        if not isinstance(deck_owner, str) or not deck_owner.strip():
            raise ValueError("Shop deck owner must be a non-empty string.")
        if not isinstance(roster, FootballRoster):
            raise ValueError("Shop requires a FootballRoster.")
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
            raise ValueError("Shop seed must be an integer.")
        if rng is not None and not isinstance(rng, random.Random):
            raise ValueError("Shop RNG must be a random.Random instance.")
        if seed is None and rng is None:
            raise ValueError("Shop requires a seed or an independent RNG.")
        if seed is not None and rng is not None:
            raise ValueError("Provide either a seed or an RNG, not both.")
        if isinstance(game_number, bool) or not isinstance(game_number, int) or game_number < 1:
            raise ValueError("Shop game number must be a positive integer.")

        self.seed = seed
        self._rng = rng if rng is not None else random.Random(seed)
        self._roster = roster
        self._game_number = game_number
        self._day = 1
        self._remaining_ap = ACTION_POINT_BUDGET
        self._purchased: dict[
            tuple[FootballShopSection, str], FootballShopCard
        ] = {}
        self._purchased_play_schemes_today: set[str] = set()
        # Play/scheme slots bought today stay visible as purchased until Next Day.
        self._play_slots_purchased: set[int] = set()
        self._run_purchased_upgrades: list[FootballUpgrade] = []
        self._pending_player_upgrades: list[FootballUpgrade] = []
        # TEAM cards bought today stay visible as purchased until Next Day.
        self._team_offer_purchased: set[str] = set()
        self._paydays_offered: set[str] = set()  # this visit
        self._owned_coach_upgrades: list[FootballShopCard] = []
        self._sponsors: list[FootballPosition] = []
        self._bye_week: FootballByeWeek | None = None
        self._transfer_offers: dict[str, FootballPlayer] = {}  # card id -> who it brings
        # Card copy ids start with the owner: "human" for the player's shop,
        # "ai:<team_id>" for a rival's simulated shop (football_ai_shop.py).
        self._deck_owner = deck_owner
        self._offensive_deck = starting_offensive_deck(deck_owner)
        self._defensive_deck = starting_defensive_deck(deck_owner)
        self._copy_sequence = 1
        self._pending_removal: FootballShopCard | None = None
        self._pending_removal_slot: int | None = None
        self._finished = False
        self._unlocked_slots = self._validated_unlocked_slots(unlocked_slots)
        self._catalogs = self._validated_catalogs(catalogs)
        self._offers: dict[FootballShopSection, list[FootballShopCard | None]] = {}
        self._reset_offers()

    # -- save data -------------------------------------------------------------
    # Saved: every attribute set in ``__init__`` except the catalogs, which are
    # rebuilt from the current game (or the caller's) and resolve every saved
    # card by its stable ID. Purchase sets are stored sorted; they are only used
    # for membership. The RNG is optional because the run controller shares its
    # shop RNG with the shop and saves it once.

    def to_save_data(self, *, include_rng: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "seed": self.seed,
            "roster": self._roster.to_save_data(),
            "game_number": self._game_number,
            "day": self._day,
            "remaining_ap": self._remaining_ap,
            "purchased": [
                [section.value, card_id] for section, card_id in self._purchased
            ],
            "purchased_play_schemes_today": sorted(self._purchased_play_schemes_today),
            "play_slots_purchased": sorted(self._play_slots_purchased),
            "run_purchased_upgrades": [
                upgrade.upgrade_id for upgrade in self._run_purchased_upgrades
            ],
            "pending_player_upgrades": [
                upgrade.upgrade_id for upgrade in self._pending_player_upgrades
            ],
            "team_offer_purchased": sorted(self._team_offer_purchased),
            "paydays_offered": sorted(self._paydays_offered),
            "owned_coach_upgrades": [card.card_id for card in self._owned_coach_upgrades],
            "sponsors": [position.value for position in self._sponsors],
            "bye_week": self._bye_week.value if self._bye_week is not None else None,
            "transfer_offers": {
                card_id: player.to_save_data()
                for card_id, player in sorted(self._transfer_offers.items())
            },
            "offensive_deck": card_copies_to_save_data(self._offensive_deck),
            "defensive_deck": card_copies_to_save_data(self._defensive_deck),
            "copy_sequence": self._copy_sequence,
            **({"deck_owner": self._deck_owner} if self._deck_owner != "human" else {}),
            "pending_removal": (
                self._pending_removal.card_id if self._pending_removal is not None else None
            ),
            "pending_removal_slot": self._pending_removal_slot,
            "finished": self._finished,
            "coach_slot": self._holds_coach_slot(),
            "unlocked_slots": {
                section.value: self._unlocked_slots[section] for section in FootballShopSection
            },
            "offers": {
                section.value: [
                    card.card_id if card is not None else None
                    for card in self._offers[section]
                ]
                for section in FootballShopSection
            },
        }
        if include_rng:
            data["rng"] = rng_to_data(self._rng)
        return data

    @classmethod
    def from_save_data(
        cls,
        data: Any,
        *,
        rng: random.Random | None = None,
        catalogs: Mapping[FootballShopSection, tuple[FootballShopCard, ...]] | None = None,
    ) -> "FootballShop":
        """Restore a shop visit exactly, without drawing new offers.

        ``rng`` supplies a shared generator when the data omits its own.
        """
        what = "Shop"
        shop = cls.__new__(cls)
        shop.seed = optional(data, "seed", int, what)
        if rng is None:
            rng = rng_from_data(required(data, "rng", list, what), "shop RNG")
        shop._rng = rng
        shop._catalogs = build("shop catalogs", lambda: shop._validated_catalogs(catalogs))
        by_id = {
            section: {card.card_id: card for card in cards}
            for section, cards in shop._catalogs.items()
        }

        def card(section: FootballShopSection, card_id: Any) -> FootballShopCard:
            return lookup(by_id[section], card_id, f"{section.value} card")

        def section_of(value: Any) -> FootballShopSection:
            return enum_value(FootballShopSection, value, "shop section")

        def upgrade(upgrade_id: Any) -> FootballUpgrade:
            found = card(FootballShopSection.TEAM, upgrade_id).upgrade
            if found is None:
                raise UnsupportedSave(f"Shop card {upgrade_id!r} is not a player upgrade.")
            return found

        def int_set(key: str) -> set[int]:
            values = items(required(data, key, list, what), key)
            if any(isinstance(value, bool) or not isinstance(value, int) for value in values):
                raise UnsupportedSave(f"Shop {key} must list integers.")
            return set(values)

        def str_set(key: str) -> set[str]:
            values = items(required(data, key, list, what), key)
            if any(not isinstance(value, str) for value in values):
                raise UnsupportedSave(f"Shop {key} must list strings.")
            return set(values)

        from src.engine.football_roster import FootballRoster

        shop._roster = FootballRoster.from_save_data(required(data, "roster", dict, what))
        shop._game_number = required(data, "game_number", int, what)
        shop._day = required(data, "day", int, what)
        shop._remaining_ap = required(data, "remaining_ap", int, what)
        shop._purchased = {}
        for entry in items(required(data, "purchased", list, what), "Shop purchases"):
            if not isinstance(entry, list) or len(entry) != 2:
                raise UnsupportedSave("A shop purchase must be [section, card_id].")
            section = section_of(entry[0])
            shop._purchased[(section, entry[1])] = card(section, entry[1])
        shop._purchased_play_schemes_today = str_set("purchased_play_schemes_today")
        shop._play_slots_purchased = int_set("play_slots_purchased")
        shop._run_purchased_upgrades = [
            upgrade(item)
            for item in items(required(data, "run_purchased_upgrades", list, what), "Upgrades")
        ]
        shop._pending_player_upgrades = [
            upgrade(item)
            for item in items(required(data, "pending_player_upgrades", list, what), "Upgrades")
        ]
        shop._team_offer_purchased = str_set("team_offer_purchased")
        shop._paydays_offered = str_set("paydays_offered")
        shop._owned_coach_upgrades = [
            card(FootballShopSection.TEAM, item)
            for item in items(required(data, "owned_coach_upgrades", list, what), "Upgrades")
        ]
        if (
            len(shop._owned_coach_upgrades) > MAX_OWNED_COACHES
            or any(owned.coach_upgrade_effect is None for owned in shop._owned_coach_upgrades)
            or len({owned.card_id for owned in shop._owned_coach_upgrades})
            != len(shop._owned_coach_upgrades)
        ):
            raise UnsupportedSave(f"A shop owns at most {MAX_OWNED_COACHES} different coaches.")
        shop._sponsors = [
            enum_value(FootballPosition, item, "Sponsor position")
            for item in items(required(data, "sponsors", list, what), "Sponsors")
        ]
        if len(set(shop._sponsors)) != len(shop._sponsors):
            raise UnsupportedSave("Each player has at most one Sponsor.")
        bye_week = optional(data, "bye_week", str, what)
        shop._bye_week = (
            enum_value(FootballByeWeek, bye_week, "Bye Week") if bye_week is not None else None
        )
        shop._offensive_deck = card_copies_from_save_data(
            required(data, "offensive_deck", list, what), "Offensive deck"
        )
        shop._defensive_deck = card_copies_from_save_data(
            required(data, "defensive_deck", list, what), "Defensive deck"
        )
        shop._copy_sequence = required(data, "copy_sequence", int, what)
        shop._deck_owner = optional(data, "deck_owner", str, what) or "human"
        pending = optional(data, "pending_removal", str, what)
        shop._pending_removal = (
            card(FootballShopSection.PLAYBOOK, pending) if pending is not None else None
        )
        shop._pending_removal_slot = optional(data, "pending_removal_slot", int, what)
        shop._finished = required(data, "finished", bool, what)
        unlocked = required(data, "unlocked_slots", dict, what)
        shop._unlocked_slots = build("unlocked slots", lambda: shop._validated_unlocked_slots(
            {section_of(key): value for key, value in unlocked.items()}
        ))
        offers = required(data, "offers", dict, what)
        shop._offers = {}
        for section in FootballShopSection:
            slots = items(required(offers, section.value, list, what), "Shop offers")
            if len(slots) != shop._unlocked_slots[section]:
                raise UnsupportedSave("Shop offers must fill each unlocked slot.")
            shop._offers[section] = [
                card(section, card_id) if card_id is not None else None
                for card_id in slots
            ]
        shop._coach_slot = required(data, "coach_slot", bool, what)
        first = shop._offers[FootballShopSection.TEAM][0]
        if shop._coach_slot and first is not None and first.coach_upgrade_effect is None:
            raise UnsupportedSave("The assistant coach slot must hold a coach.")
        shop._transfer_offers = _transfer_offers_from_save_data(
            required(data, "transfer_offers", dict, what),
            shop._offers[FootballShopSection.TEAM],
        )
        return shop

    @property
    def remaining_ap(self) -> int:
        return self._remaining_ap

    @property
    def next_day_price(self) -> int:
        """AP for the next ``move_to_next_day`` (1, then 2, ... within a shop)."""
        return next_day_price(self._day)

    @property
    def offer(self) -> tuple[FootballUpgrade, ...]:
        return tuple(
            card.upgrade
            for card in self._offers[FootballShopSection.TEAM]
            if card is not None and card.upgrade is not None
        )

    @property
    def purchased_upgrades(self) -> tuple[FootballUpgrade, ...]:
        return tuple(self._run_purchased_upgrades)

    @property
    def roster(self) -> FootballRoster:
        return self._roster

    @property
    def finished(self) -> bool:
        return self._finished

    @property
    def game_number(self) -> int:
        return self._game_number

    @property
    def unlocked_slots(self) -> Mapping[FootballShopSection, int]:
        return MappingProxyType(dict(self._unlocked_slots))

    @property
    def offensive_deck(self) -> tuple[FootballCardCopy, ...]:
        return self._offensive_deck

    @property
    def defensive_deck(self) -> tuple[FootballCardCopy, ...]:
        return self._defensive_deck

    @property
    def owned_coach_upgrades(self) -> tuple[FootballShopCard, ...]:
        return tuple(self._owned_coach_upgrades)

    @property
    def sponsors(self) -> tuple[FootballPosition, ...]:
        return tuple(self._sponsors)

    @property
    def bye_week(self) -> FootballByeWeek | None:
        return self._bye_week

    @property
    def state(self) -> FootballShopState:
        sections = tuple(self._section_state(section) for section in FootballShopSection)
        return FootballShopState(
            game_number=self._game_number,
            day=self._day,
            remaining_ap=self._remaining_ap,
            sections=sections,
            purchased_cards=tuple(self._purchased.values()),
            roster=self._roster,
            finished=self._finished,
            run_purchased_upgrades=tuple(self._run_purchased_upgrades),
            offensive_deck=self._offensive_deck,
            defensive_deck=self._defensive_deck,
            pending_removal=self._pending_removal,
            owned_coach_upgrades=tuple(self._owned_coach_upgrades),
            sponsors=tuple(self._sponsors),
            bye_week=self._bye_week,
            pending_player_upgrades=tuple(self._pending_player_upgrades),
            transfer_offers=MappingProxyType(dict(self._transfer_offers)),
        )

    def match_roster(self) -> FootballRoster:
        return apply_player_upgrades(self._roster, self._pending_player_upgrades)

    def complete_match(self, *, bounty_ap: int = 0) -> None:
        """A game was played (win or loss, regular season or playoffs; never a Bye
        Week): next-match upgrades expire and what Bounty Hunter earned is paid."""
        if isinstance(bounty_ap, bool) or not isinstance(bounty_ap, int) or bounty_ap < 0:
            raise ValueError("Bounty AP must be a non-negative integer.")
        if not self._finished:
            raise ValueError("A match can only complete after the shop is finished.")
        self._pending_player_upgrades.clear()
        self._remaining_ap += bounty_ap

    def buy_upgrade(self, upgrade: FootballUpgrade | int) -> FootballShopState:
        if isinstance(upgrade, bool):
            raise ValueError("Selection must be an offered upgrade or a valid index.")
        player_cards = self._offers[FootballShopSection.TEAM]
        if isinstance(upgrade, int):
            offered_cards = [card for card in player_cards if card is not None]
            if not 0 <= upgrade < len(offered_cards):
                raise ValueError("Upgrade offer index is out of range.")
            card = offered_cards[upgrade]
        elif isinstance(upgrade, FootballUpgrade):
            card = next(
                (
                    item
                    for item in player_cards
                    if item is not None and item.upgrade is upgrade
                ),
                None,
            )
            if card is None:
                raise ValueError(
                    "Upgrade was not offered."
                )
        else:
            raise ValueError("Selection must be an offered upgrade or a valid index.")
        return self.buy_card(FootballShopSection.TEAM, card.card_id)

    def buy_card(
        self,
        section: FootballShopSection,
        card_id: str | int,
    ) -> FootballShopState:
        self._require_open()
        if self._pending_removal is not None:
            raise ValueError("Finish or cancel the pending card removal first.")
        if not isinstance(section, FootballShopSection):
            raise ValueError("Shop section must be a FootballShopSection.")
        if isinstance(card_id, bool):
            raise ValueError("Card selection must be a card id or valid slot index.")
        slots = self._offers[section]
        slot_index: int | None = None
        if isinstance(card_id, int):
            if not 0 <= card_id < len(slots):
                raise ValueError("Shop card slot index is out of range.")
            selected = slots[card_id]
            slot_index = card_id
        elif isinstance(card_id, str) and section is FootballShopSection.PLAYBOOK:
            matching = [index for index, card in enumerate(slots)
                        if card is not None and card.card_id == card_id]
            available = [index for index in matching if index not in self._play_slots_purchased]
            slot_index = (available or matching or [None])[0]
            selected = slots[slot_index] if slot_index is not None else None
        elif isinstance(card_id, str):
            selected = next(
                (
                    card
                    for card in slots
                    if card is not None and card.card_id == card_id
                ),
                None,
            )
        else:
            raise ValueError("Card selection must be a card id or valid slot index.")
        if selected is None:
            raise ValueError("Card is not in the current offer.")
        purchase_key = (section, selected.card_id)
        if (
            section is FootballShopSection.TEAM
            and selected.card_id in self._team_offer_purchased
        ) or (
            section is FootballShopSection.PLAYBOOK
            and slot_index in self._play_slots_purchased
        ) or (
            selected.is_card_pick
            and purchase_key in self._purchased
        ):
            raise ValueError("This card has already been purchased during this visit.")
        if selected.coach_upgrade_effect is not None:
            if any(card.card_id == selected.card_id for card in self._owned_coach_upgrades):
                raise ValueError("You already have this coach.")
            if len(self._owned_coach_upgrades) >= MAX_OWNED_COACHES:
                raise ValueError(f"You have {MAX_OWNED_COACHES} coaches. Sell one first.")
        if selected.cost > self._remaining_ap:
            raise ValueError("Card cost exceeds the remaining AP.")
        if not selected.eligible(self._roster):
            raise ValueError("Card is no longer eligible for this roster.")
        if selected.is_card_pick:
            if selected.is_removal and not self._removable_cards():
                raise ValueError("Both decks are at the 4-card minimum.")
            if selected.card_upgrade is not None and not self._upgradable_cards(selected.card_upgrade):
                raise ValueError("No owned play or defense call can take this upgrade.")
            if self._pending_removal is not None:
                raise ValueError("A card removal is already pending.")
            # Like Remove One Card, the AP is spent when a copy is picked.
            self._pending_removal = selected
            self._pending_removal_slot = slot_index
            return self.state

        temporary = (
            selected.upgrade is not None
            and selected.upgrade.duration is FootballUpgradeDuration.TEMPORARY
        )
        if selected.transfer is not None:
            updated_roster = self._sign_transfer(selected)
        else:
            updated_roster = self._roster if temporary else selected.effect(self._roster)
        if not isinstance(updated_roster, FootballRoster):
            raise ValueError("Shop card effect must return a FootballRoster.")
        new_copy = None
        if selected.football_card is not None or selected.bonus_card is not None:
            new_copy = FootballCardCopy(
                f"{self._deck_owner}:purchased:{self._copy_sequence}",
                (
                    selected.football_card.card_id
                    if selected.football_card is not None
                    else selected.bonus_card.card_id
                ),
            )
        self._remaining_ap -= selected.cost
        self._roster = updated_roster
        self._purchased[purchase_key] = selected
        if selected.upgrade is not None:
            self._run_purchased_upgrades.append(selected.upgrade)
            if temporary:
                self._pending_player_upgrades.append(selected.upgrade)
        if section is FootballShopSection.TEAM:
            self._team_offer_purchased.add(selected.card_id)
        else:
            self._mark_play_slot_purchased(selected, slot_index)
        if selected.coach_upgrade_effect is not None:
            self._owned_coach_upgrades.append(selected)
        if selected.sponsor is not None:
            self._sponsors.append(selected.sponsor)
        if selected.is_bye_week:
            self._bye_week = FootballByeWeek.PENDING
        if selected.payday is not None:
            self._remaining_ap += payday_payout(
                selected.payday, self._offensive_deck, self._defensive_deck
            )
        if new_copy is not None:
            if isinstance(selected.football_card, FootballPlayDefinition) or (
                selected.bonus_card is not None
            ):
                self._offensive_deck += (new_copy,)
            else:
                self._defensive_deck += (new_copy,)
            self._copy_sequence += 1
        return self.state

    def sell_coach(self, card_id: str) -> FootballShopState:
        """Sell an owned coach for half its price. The slot it was bought from today
        empties, so the coach can come back in a later draw."""
        self._require_open()
        self._require_no_pending_removal()
        coach = next((card for card in self._owned_coach_upgrades if card.card_id == card_id), None)
        if coach is None:
            raise ValueError("You don't have that coach.")
        self._owned_coach_upgrades.remove(coach)
        self._remaining_ap += coach_sale_price(coach.cost)
        if card_id in self._team_offer_purchased:
            self._team_offer_purchased.discard(card_id)
            self._offers[FootballShopSection.TEAM] = [
                None if card is not None and card.card_id == card_id else card
                for card in self._offers[FootballShopSection.TEAM]
            ]
        return self.state

    def use_bye_week(self) -> None:
        """Finish Shop skipped the week: the run's Bye Week is spent."""
        if self._bye_week is not FootballByeWeek.PENDING:
            raise ValueError("There is no Bye Week to use.")
        self._bye_week = FootballByeWeek.USED

    def remove_owned_card(self, copy_id: str) -> FootballShopState:
        self._require_open()
        pending = self._pending_removal
        if pending is None or not pending.is_removal:
            raise ValueError("Buy the removal offer before selecting a card.")
        if not isinstance(copy_id, str) or not copy_id.strip():
            raise ValueError("Card copy identifier must be a non-empty string.")
        if pending.cost > self._remaining_ap:
            raise ValueError("Card removal cost exceeds the remaining AP.")

        offense_index = next(
            (
                index
                for index, card in enumerate(self._offensive_deck)
                if card.copy_id == copy_id
            ),
            None,
        )
        defense_index = next(
            (
                index
                for index, card in enumerate(self._defensive_deck)
                if card.copy_id == copy_id
            ),
            None,
        )
        if (
            offense_index is not None
            and len(self._offensive_deck) <= MIN_PLAYBOOK_DECK_SIZE
        ):
            raise ValueError("The offensive deck cannot drop below four cards.")
        if (
            defense_index is not None
            and len(self._defensive_deck) <= MIN_PLAYBOOK_DECK_SIZE
        ):
            raise ValueError("The defensive deck cannot drop below four cards.")
        if offense_index is None and defense_index is None:
            raise ValueError("Card copy is not owned by either deck.")

        if offense_index is not None:
            self._offensive_deck = (
                self._offensive_deck[:offense_index]
                + self._offensive_deck[offense_index + 1 :]
            )
        else:
            self._defensive_deck = (
                self._defensive_deck[:defense_index]
                + self._defensive_deck[defense_index + 1 :]
            )
        self._remaining_ap -= pending.cost
        self._purchased[(pending.section, pending.card_id)] = pending
        self._pending_removal = None
        self._mark_play_slot_purchased(pending, self._pending_removal_slot)
        self._pending_removal_slot = None
        return self.state

    def upgrade_owned_card(self, copy_id: str) -> FootballShopState:
        """Finish a bought card upgrade on the exact owned copy ``copy_id`` (a play
        or defense call that does not have that upgrade yet) and spend its AP."""
        self._require_open()
        pending = self._pending_removal
        if pending is None or pending.card_upgrade is None:
            raise ValueError("Buy a card upgrade before selecting a card.")
        if not isinstance(copy_id, str) or not copy_id.strip():
            raise ValueError("Card copy identifier must be a non-empty string.")
        if pending.cost > self._remaining_ap:
            raise ValueError("Card upgrade cost exceeds the remaining AP.")
        upgrade = pending.card_upgrade
        for attribute in ("_offensive_deck", "_defensive_deck"):
            deck = getattr(self, attribute)
            index = next((i for i, card in enumerate(deck) if card.copy_id == copy_id), None)
            if index is None:
                continue
            if not upgradable(deck[index], upgrade):
                raise ValueError("That card copy cannot take this upgrade.")
            setattr(self, attribute, deck[:index] + (deck[index].with_upgrade(upgrade),) + deck[index + 1:])
            break
        else:
            raise ValueError("Card copy is not owned by either deck.")
        self._remaining_ap -= pending.cost
        self._purchased[(pending.section, pending.card_id)] = pending
        self._pending_removal = None
        self._mark_play_slot_purchased(pending, self._pending_removal_slot)
        self._pending_removal_slot = None
        return self.state

    def pick_owned_card(self, copy_id: str) -> FootballShopState:
        """The Playbook pick for whichever service is pending (removal or upgrade)."""
        pending = self._pending_removal
        if pending is not None and pending.card_upgrade is not None:
            return self.upgrade_owned_card(copy_id)
        return self.remove_owned_card(copy_id)

    def _upgradable_cards(self, upgrade) -> tuple[FootballCardCopy, ...]:
        return tuple(
            card for card in self._offensive_deck + self._defensive_deck if upgradable(card, upgrade)
        )

    def pickable_copy_ids(self) -> frozenset[str]:
        """Copies the pending Playbook pick may choose (none without one)."""
        pending = self._pending_removal
        if pending is None:
            return frozenset()
        if pending.card_upgrade is not None:
            return frozenset(card.copy_id for card in self._upgradable_cards(pending.card_upgrade))
        return frozenset(card.copy_id for card in self._removable_cards())

    def cancel_card_removal(self) -> FootballShopState:
        """Cancel the pending Playbook pick (a removal or a card upgrade); no AP spent."""
        self._require_open()
        if self._pending_removal is None:
            raise ValueError("There is no card removal to cancel.")
        self._pending_removal = None
        self._pending_removal_slot = None
        return self.state

    def _removable_cards(self) -> tuple[FootballCardCopy, ...]:
        removable = []
        if len(self._offensive_deck) > MIN_PLAYBOOK_DECK_SIZE:
            removable.extend(self._offensive_deck)
        if len(self._defensive_deck) > MIN_PLAYBOOK_DECK_SIZE:
            removable.extend(self._defensive_deck)
        return tuple(removable)

    def _require_no_pending_removal(self) -> None:
        if self._pending_removal is not None:
            raise ValueError("Finish or cancel the pending card removal first.")

    def unlock_slot(
        self,
        section: FootballShopSection,
        slot_number: int,
    ) -> FootballShopState:
        self._require_open()
        self._require_no_pending_removal()
        if not isinstance(section, FootballShopSection):
            raise ValueError("Shop section must be a FootballShopSection.")
        if isinstance(slot_number, bool) or not isinstance(slot_number, int):
            raise ValueError("Slot number must be an integer.")
        can_unlock, reason = self._unlock_availability(section, slot_number)
        if not can_unlock:
            raise ValueError(reason)
        cost = SLOT_UNLOCK_COSTS[slot_number]
        if self._remaining_ap < cost:
            raise ValueError(f"Unlocking this slot requires {cost} AP.")

        new_card = self._draw_card(section, self._offers[section])
        self._remaining_ap -= cost
        self._unlocked_slots[section] = slot_number
        self._offers[section].append(new_card)
        self._note_new_offer(new_card)
        return self.state

    def _sign_transfer(self, card: FootballShopCard) -> FootballRoster:
        """Replace the position's player and drop every upgrade and Sponsor bought for them."""
        transfer = card.transfer
        assert transfer is not None
        player = self._transfer_offers.get(card.card_id)
        if player is None:
            raise ValueError("This Transfer offer has no player.")
        self._run_purchased_upgrades = [
            upgrade for upgrade in self._run_purchased_upgrades
            if upgrade.position is not transfer.position
        ]
        self._pending_player_upgrades = [
            upgrade for upgrade in self._pending_player_upgrades
            if upgrade.position is not transfer.position
        ]
        if transfer.position in self._sponsors:
            self._sponsors.remove(transfer.position)
        players = dict(self._roster.players)
        players[transfer.position] = player
        return replace(self._roster, players=players)

    def move_to_next_day(self) -> FootballShopState:
        self._require_open()
        self._require_no_pending_removal()
        price = self.next_day_price
        if self._remaining_ap < price:
            raise ValueError(f"Moving to the next day requires {price} AP.")
        self._team_offer_purchased.clear()
        self._purchased_play_schemes_today.clear()
        self._play_slots_purchased.clear()
        self._reset_offers()
        self._remaining_ap -= price
        self._day += 1
        return self.state

    def finish(self) -> FootballShopState:
        self._require_open()
        self._require_no_pending_removal()
        self._finished = True
        return self.state

    def open_next_visit(self, game_number: int) -> FootballShopState:
        if not self._finished:
            raise ValueError("Finish the current shop before opening another visit.")
        if (
            isinstance(game_number, bool)
            or not isinstance(game_number, int)
            or game_number != self._game_number + 1
        ):
            raise ValueError("The next shop must be for the following game.")

        self._game_number = game_number
        self._day = 1
        # Unspent AP carries over, any amount.
        self._remaining_ap += ACTION_POINT_BUDGET + SPONSOR_AP * len(self._sponsors)
        self._purchased.clear()
        self._team_offer_purchased.clear()
        self._paydays_offered.clear()
        self._purchased_play_schemes_today.clear()
        self._play_slots_purchased.clear()
        self._finished = False
        self._reset_offers()
        return self.state

    def _validated_catalogs(
        self,
        catalogs: Mapping[FootballShopSection, tuple[FootballShopCard, ...]] | None,
    ) -> dict[FootballShopSection, tuple[FootballShopCard, ...]]:
        provided = dict(catalogs or {})
        unknown = set(provided) - set(FootballShopSection)
        if unknown:
            raise ValueError(f"Unknown shop catalog sections: {unknown!r}.")
        if FootballShopSection.TEAM not in provided:
            provided[FootballShopSection.TEAM] = TEAM_CATALOG
        if FootballShopSection.PLAYBOOK not in provided:
            provided[FootballShopSection.PLAYBOOK] = _play_scheme_catalog()
        validated: dict[FootballShopSection, tuple[FootballShopCard, ...]] = {}
        for section in FootballShopSection:
            cards = tuple(provided.get(section, ()))
            if any(not isinstance(card, FootballShopCard) for card in cards):
                raise ValueError("Shop catalogs may only contain FootballShopCard items.")
            if any(card.section is not section for card in cards):
                raise ValueError("Shop card section does not match its catalog.")
            card_ids = [card.card_id for card in cards]
            if len(card_ids) != len(set(card_ids)):
                raise ValueError(f"Shop catalog contains duplicate ids for {section.value}.")
            validated[section] = cards
        return validated

    def _validated_unlocked_slots(
        self,
        unlocked_slots: Mapping[FootballShopSection, int] | None,
    ) -> dict[FootballShopSection, int]:
        provided = dict(unlocked_slots or {})
        if set(provided) - set(FootballShopSection):
            raise ValueError("Unlocked slots contain an unknown shop section.")
        unlocked = {section: provided.get(section, SHOP_SLOT_COUNT) for section in FootballShopSection}
        for section, count in unlocked.items():
            if (
                isinstance(count, bool)
                or not isinstance(count, int)
                or not SHOP_SLOT_COUNT <= count <= MAX_SHOP_SLOTS
            ):
                raise ValueError(f"Invalid unlocked slot count for {section.value}.")
        return unlocked

    def _require_open(self) -> None:
        if self._finished:
            raise ValueError("The pre-match shop is finished.")


