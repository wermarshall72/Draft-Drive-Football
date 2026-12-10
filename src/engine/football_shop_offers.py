"""Rolling shop offers and reporting each section's slots."""

from __future__ import annotations

from src.engine.football_enums import FootballCoachUpgradeKind, FootballPosition
from src.engine.football_player_catalog import roll_transfer_stats
from src.engine.football_playoffs import FINAL_GAME_NUMBER, REGULAR_SEASON_GAMES
from src.engine.football_shop_models import (
    PLAY_SCHEME_RARITY_WEIGHTS,
    RARITY_WEIGHTS,
    REMOVE_ONE_CARD_CHANCE,
    FootballShopCard,
    FootballShopRarity,
    FootballShopSection,
    FootballShopSectionState,
    FootballShopSlotState,
    unlocked_rarities,
)


class ShopOffersMixin:
    """Offer rolls, slot states, and unlock availability for ``FootballShop``."""

    def _section_state(
        self, section: FootballShopSection
    ) -> FootballShopSectionState:
        unlocked = self._unlocked_slots[section]
        offers = self._offers[section]
        slots: list[FootballShopSlotState] = []
        for slot_number in range(1, self._MAX_SLOTS[section] + 1):
            if slot_number <= unlocked:
                card = offers[slot_number - 1]
                slots.append(
                    FootballShopSlotState(
                        section=section,
                        slot_number=slot_number,
                        unlocked=True,
                        card=card,
                        purchased=(
                            card is not None
                            and (
                                card.card_id in self._player_offer_purchased
                                if section is FootballShopSection.PLAYER_UPGRADES
                                else (
                                    (section, card.card_id) in self._purchased
                                    if card.is_removal
                                    or section is FootballShopSection.COACH_UPGRADES
                                    else slot_number - 1 in self._play_slots_purchased
                                )
                            )
                        ),
                        unlock_cost=None,
                        can_unlock=False,
                        disabled_reason=(
                            self._card_disabled_reason(card)
                            if card is not None
                            else self._empty_slot_reason(section)
                        ),
                    )
                )
                continue
            can_unlock, reason = self._unlock_availability(section, slot_number)
            slots.append(
                FootballShopSlotState(
                    section=section,
                    slot_number=slot_number,
                    unlocked=False,
                    card=None,
                    purchased=False,
                    unlock_cost=self._UNLOCK_COSTS.get((section, slot_number)),
                    can_unlock=can_unlock,
                    disabled_reason=reason,
                )
            )
        return FootballShopSectionState(
            section=section,
            title=self._SECTION_TITLES[section],
            slots=tuple(slots),
            catalog_available=bool(self._catalogs[section]),
        )

    def _card_disabled_reason(self, card: FootballShopCard) -> str | None:
        if card.is_removal and not self._removable_cards():
            return "Both decks are at the 4-card minimum."
        return None

    def unlock_availability(
        self, section: FootballShopSection, slot_number: int
    ) -> tuple[bool, str | None]:
        """Whether the slot can be unlocked now, and why not."""
        return self._unlock_availability(section, slot_number)

    def unlock_cost(self, section: FootballShopSection, slot_number: int) -> int | None:
        return self._UNLOCK_COSTS.get((section, slot_number))

    def _unlock_availability(
        self,
        section: FootballShopSection,
        slot_number: int,
    ) -> tuple[bool, str | None]:
        current = self._unlocked_slots[section]
        if slot_number > self._MAX_SLOTS[section]:
            return False, "All slots in this section are already unlocked."
        if slot_number <= current:
            return False, "This slot is already unlocked."
        if slot_number != current + 1:
            return False, f"Unlock slot {current + 1} first."
        if section is FootballShopSection.COACH_UPGRADES and slot_number == 1:
            if self._game_number < 4:
                return False, "Available after week 3."
            if not self._catalogs[section]:
                return False, "Coach upgrades are not available yet."
        elif section is not FootballShopSection.PLAYER_UPGRADES and not self._catalogs[section]:
            return False, "This catalog is not available yet."
        cost = self._UNLOCK_COSTS.get((section, slot_number))
        if cost is None:
            return False, "There is no unlock for this slot."
        if self._remaining_ap < cost:
            return False, f"Need {cost} AP to unlock this slot."
        return True, None

    def _empty_slot_reason(self, section: FootballShopSection) -> str:
        if not self._catalogs[section]:
            if section is FootballShopSection.PLAYS_SCHEMES:
                return "Play and scheme cards are not available yet."
            if section is FootballShopSection.COACH_UPGRADES:
                return "Coach upgrade cards are not available yet."
        return "No eligible cards are available for this slot."

    def _reset_offers(self) -> None:
        self._offers = {
            section: [None] * self._unlocked_slots[section]
            for section in FootballShopSection
        }
        self._transfer_offer_stats = {}
        for section in FootballShopSection:
            for slot_index in range(self._unlocked_slots[section]):
                self._offers[section][slot_index] = self._draw_card(
                    section, self._offers[section]
                )
                self._roll_transfer_stats(self._offers[section][slot_index])

    def _roll_transfer_stats(self, card: FootballShopCard | None) -> None:
        """A drawn Transfer offer rolls its stats right away, on the shop RNG."""
        if card is not None and card.transfer is not None:
            self._transfer_offer_stats[card.card_id] = roll_transfer_stats(
                card.transfer.position, card.transfer.tier, self._rng
            )

    def _mark_play_slot_purchased(self, purchased: FootballShopCard, slot_index: int | None) -> None:
        """Keep the bought play/scheme/bonus card in its slot until the next reroll."""
        if purchased.football_card is not None:
            self._purchased_play_schemes_today.add(purchased.card_id)
        # Each slot is its own offer: another slot showing the same card stays
        # buyable (and gives its own copy). A card bought today is still not
        # rolled into a new slot until Next Day (``_purchased_play_schemes_today``).
        if slot_index is not None:
            self._play_slots_purchased.add(slot_index)

    def _draw_card(
        self,
        section: FootballShopSection,
        current_offer: list[FootballShopCard | None],
        *,
        excluded_card_id: str | None = None,
    ) -> FootballShopCard | None:
        current_ids = {
            card.card_id for card in current_offer if card is not None
        }
        transfer_positions = {
            card.transfer.position for card in current_offer
            if card is not None and card.transfer is not None
        }
        eligible = [
            card
            for card in self._catalogs[section]
            if card.card_id != excluded_card_id
            and (
                section is FootballShopSection.PLAYER_UPGRADES
                or section is FootballShopSection.PLAYS_SCHEMES
                or (section, card.card_id) not in self._purchased)
            and (
                section is FootballShopSection.PLAYS_SCHEMES
                or card.card_id not in current_ids
            )
            and not (
                section is FootballShopSection.PLAYS_SCHEMES
                and card.card_id in self._purchased_play_schemes_today
            )
            # At most one visible Transfer offer per position.
            and not (card.transfer is not None and card.transfer.position in transfer_positions)
            and self._card_is_available(card)
        ]
        if not eligible:
            return None

        removal = next((card for card in eligible if card.is_removal), None)
        if removal is not None and self._rng.random() < REMOVE_ONE_CARD_CHANCE:
            return removal
        unlocked = unlocked_rarities(self._game_number)
        by_rarity = {
            rarity: [
                card for card in eligible
                if card.rarity is rarity and not card.is_removal
            ]
            for rarity in unlocked
        }
        if section is not FootballShopSection.PLAYS_SCHEMES:
            available_rarities = [
                rarity for rarity, cards in by_rarity.items() if cards
            ]
            if not available_rarities:
                return None
            total_weight = sum(RARITY_WEIGHTS[rarity] for rarity in available_rarities)
            roll = self._rng.random() * total_weight
            for rarity in available_rarities:
                roll -= RARITY_WEIGHTS[rarity]
                if roll < 0:
                    return self._choose_entry(by_rarity[rarity])
            return self._choose_entry(by_rarity[available_rarities[-1]])

        # Roll over the unlocked rarities only, so an early shop always rolls
        # an offered rarity; an unlocked rarity with an empty pool still
        # leaves the slot empty, as before.
        weights = dict(PLAY_SCHEME_RARITY_WEIGHTS)
        if removal is not None:
            weights[FootballShopRarity.RARE] -= round(REMOVE_ONE_CARD_CHANCE * 100)
        total_weight = sum(weights[rarity] for rarity in unlocked)
        roll = self._rng.random() * total_weight
        for rarity in unlocked:
            roll -= weights[rarity]
            if roll < 0:
                rarity_pool = by_rarity[rarity]
                return self._rng.choice(rarity_pool) if rarity_pool else None
        return None

    def _choose_entry(self, cards: list[FootballShopCard]) -> FootballShopCard:
        """Pick uniformly among entries: each non-Transfer card is one entry and all
        Transfer cards for one position share one entry (then a second pick chooses
        the type), so a position's Transfer is as likely as one stat card."""
        singles: list[FootballShopCard | list[FootballShopCard]] = [
            card for card in cards if card.transfer is None
        ]
        groups: dict[FootballPosition, list[FootballShopCard]] = {}
        for card in cards:
            if card.transfer is not None:
                groups.setdefault(card.transfer.position, []).append(card)
        entry = self._rng.choice(singles + list(groups.values()))
        return self._rng.choice(entry) if isinstance(entry, list) else entry

    def _card_is_available(self, card: FootballShopCard) -> bool:
        if card.is_removal and (
            not self._removable_cards()
            # Remove One Card is once per visit: a Next Day reroll (or a new
            # slot unlock) must not offer it again after it was used.
            or (card.section, card.card_id) in self._purchased
        ):
            return False
        effect = card.coach_upgrade_effect
        if effect is not None:
            if any(
                owned.card_id == effect.upgrade_id
                for owned in self._owned_coach_upgrades
            ):
                return False
            # +AP needs a later shop: the last one is before the championship.
            if (
                effect.kind is FootballCoachUpgradeKind.FUTURE_SHOP_AP
                and self._game_number >= FINAL_GAME_NUMBER
            ):
                return False
            # Bye Week skips a scheduled regular-season game, never a playoff game.
            if (
                effect.kind is FootballCoachUpgradeKind.BYE_WEEK
                and self._game_number > REGULAR_SEASON_GAMES
            ):
                return False
        return card.eligible(self._roster)
