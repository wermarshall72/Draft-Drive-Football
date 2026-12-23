"""Rolling shop offers and reporting each section's slots."""

from __future__ import annotations

from src.engine.football_enums import FootballCoachUpgradeKind
from src.engine.football_player_catalog import roll_transfer_stats
from src.engine.football_playoffs import FINAL_GAME_NUMBER, REGULAR_SEASON_GAMES
from src.engine.football_shop_models import (
    FootballShopCard,
    FootballShopSection,
    FootballShopSectionState,
    FootballShopSlotState,
    rarity_unlocked,
    shop_item_weight,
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
                                    if card.is_card_pick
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
        if card.card_upgrade is not None and not self._upgradable_cards(card.card_upgrade):
            return "Every play and defense call already has this upgrade."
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
        """One offer: a weighted draw over every item this slot could show.

        Each eligible item's chance is its rarity's ``SHOP_ITEM_WEIGHTS`` weight over
        the items' total (all 1: every item is equally likely). An item is a card,
        or one position's Transfers of one rarity (its type is then picked evenly).
        """
        current_ids = {
            card.card_id for card in current_offer if card is not None
        }
        transfer_positions = {
            card.transfer.position for card in current_offer
            if card is not None and card.transfer is not None
        }

        def can_show(card: FootballShopCard) -> bool:
            if card.card_id == excluded_card_id:
                return False
            # Remove One Card alone ignores the weekly rarity unlocks.
            if not card.is_removal and not rarity_unlocked(card.rarity, self._game_number):
                return False
            if section is FootballShopSection.PLAYS_SCHEMES:
                # A play, call, or bonus card may fill two slots; a service only one.
                if card.is_card_pick and card.card_id in current_ids:
                    return False
                if card.card_id in self._purchased_play_schemes_today:
                    return False
            elif card.card_id in current_ids:
                return False
            if section is FootballShopSection.COACH_UPGRADES and (
                (section, card.card_id) in self._purchased
            ):
                return False
            # At most one visible Transfer offer per position.
            if card.transfer is not None and card.transfer.position in transfer_positions:
                return False
            return self._card_is_available(card)

        items: dict[object, list[FootballShopCard]] = {}
        for card in self._catalogs[section]:
            if can_show(card):
                key = (
                    card.card_id if card.transfer is None
                    else (card.transfer.position, card.rarity)
                )
                items.setdefault(key, []).append(card)
        choices = list(items.values())
        weights = [shop_item_weight(cards[0].rarity) for cards in choices]
        if sum(weights) <= 0:
            return None
        cards = self._rng.choices(choices, weights=weights)[0]
        return self._rng.choice(cards) if len(cards) > 1 else cards[0]

    def _card_is_available(self, card: FootballShopCard) -> bool:
        if card.is_removal and (
            not self._removable_cards()
            # Remove One Card is once per visit: a Next Day reroll (or a new
            # slot unlock) must not offer it again after it was used.
            or (card.section, card.card_id) in self._purchased
        ):
            return False
        if card.card_upgrade is not None and (
            not self._upgradable_cards(card.card_upgrade)
            # Each card upgrade is once per visit, like Remove One Card.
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
