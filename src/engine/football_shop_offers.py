"""Rolling shop offers and reporting each section's slots."""

from __future__ import annotations

from src.engine import football_pauses
from src.engine.football_player_catalog import roll_transfer
from src.engine.football_playoffs import FINAL_GAME_NUMBER, REGULAR_SEASON_GAMES
from src.engine.football_shop_models import (
    MAX_OWNED_COACHES,
    MAX_SHOP_SLOTS,
    SLOT_UNLOCK_COSTS,
    FootballShopCard,
    FootballShopSection,
    FootballShopSectionState,
    FootballShopSlotState,
    rarity_unlocked,
    shop_item_weight,
)


def shop_item_key(card: FootballShopCard) -> object:
    """Which shop item a card belongs to: most cards are their own item;
    all the Sponsors are one, and so are the four leads of one play or call version."""
    if card.football_card is not None:
        definition = card.football_card
        return type(definition), definition.family, definition.effect
    if card.sponsor is not None:
        return "sponsor"
    return card.card_id


class ShopOffersMixin:
    """Offer rolls, slot states, and unlock availability for ``FootballShop``."""

    def _section_state(
        self, section: FootballShopSection
    ) -> FootballShopSectionState:
        unlocked = self._unlocked_slots[section]
        offers = self._offers[section]
        slots: list[FootballShopSlotState] = []
        for slot_number in range(1, MAX_SHOP_SLOTS + 1):
            if slot_number <= unlocked:
                card = offers[slot_number - 1]
                slots.append(
                    FootballShopSlotState(
                        section=section,
                        slot_number=slot_number,
                        unlocked=True,
                        card=card,
                        purchased=self._slot_purchased(section, slot_number - 1),
                        unlock_cost=None,
                        can_unlock=False,
                        disabled_reason=(
                            self._card_disabled_reason(card)
                            if card is not None
                            else "No offer in this slot."
                        ),
                        coach_slot=slot_number == 1 and self._holds_coach_slot()
                        and section is FootballShopSection.TEAM,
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
                    unlock_cost=SLOT_UNLOCK_COSTS.get(slot_number),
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

    def _slot_purchased(self, section: FootballShopSection, slot_index: int) -> bool:
        card = self._offers[section][slot_index]
        if card is None:
            return False
        if section is FootballShopSection.TEAM:  # a TEAM item shows only once at a time
            return card.card_id in self._team_offer_purchased
        if card.is_card_pick:
            return (section, card.card_id) in self._purchased
        return slot_index in self._play_slots_purchased

    def _card_disabled_reason(self, card: FootballShopCard) -> str | None:
        if (
            card.coach_upgrade_effect is not None
            and len(self._owned_coach_upgrades) >= MAX_OWNED_COACHES
        ):
            return "Sell a coach first."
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
        return SLOT_UNLOCK_COSTS.get(slot_number)

    def _unlock_availability(
        self,
        section: FootballShopSection,
        slot_number: int,
    ) -> tuple[bool, str | None]:
        current = self._unlocked_slots[section]
        if slot_number > MAX_SHOP_SLOTS:
            return False, "All slots in this section are already unlocked."
        if slot_number <= current:
            return False, "This slot is already unlocked."
        if slot_number != current + 1:
            return False, f"Unlock slot {current + 1} first."
        cost = SLOT_UNLOCK_COSTS[slot_number]
        if self._remaining_ap < cost:
            return False, f"Need {cost} AP to unlock this slot."
        return True, None

    def _reset_offers(self) -> None:
        self._offers = {
            section: [None] * self._unlocked_slots[section]
            for section in FootballShopSection
        }
        self._transfer_offers = {}
        self._coach_slot = False
        for section in FootballShopSection:
            for slot_index in range(self._unlocked_slots[section]):
                card = self._draw_coach() if section is FootballShopSection.TEAM and slot_index == 0 else None
                if card is not None:
                    self._coach_slot = True
                else:
                    card = self._draw_card(section, self._offers[section])
                self._offers[section][slot_index] = card
                self._note_new_offer(self._offers[section][slot_index])

    def _holds_coach_slot(self) -> bool:
        """TEAM's first slot is the one that always offers a coach (empty once that coach is
        bought and sold again the same day)."""
        first = self._offers[FootballShopSection.TEAM][0]
        return self._coach_slot and (first is None or first.coach_upgrade_effect is not None)

    def _draw_coach(self) -> FootballShopCard | None:
        """TEAM's first slot: an assistant coach the team doesn't have, every one unlocked by
        this week equally likely. It is drawn first, so none is on offer yet. None when no
        coach is left; the slot then takes a normal offer."""
        coaches = [
            card for card in self._catalogs[FootballShopSection.TEAM]
            if card.coach_upgrade_effect is not None
            and rarity_unlocked(card.rarity, self._game_number) and self._card_is_available(card)
        ]
        return self._rng.choice(coaches) if coaches else None

    def _note_new_offer(self, card: FootballShopCard | None) -> None:
        """A drawn Transfer offer rolls its player (perks and stats) right away, on the shop RNG; a drawn
        Payday card has had its one offer this visit."""
        if card is not None and card.payday is not None:
            self._paydays_offered.add(card.card_id)
        if card is not None and card.transfer is not None:
            self._transfer_offers[card.card_id] = roll_transfer(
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
        the items' total (all 1: every item is equally likely, except that the plays and
        calls share one fixed weight, ``play_call_item_weight``). An item is what
        ``shop_item_key`` says; one with several cards (a play's four leads, the
        Sponsors) then picks one of them evenly.
        """
        current_ids = {
            card.card_id for card in current_offer if card is not None
        }
        sponsor_shown = any(card is not None and card.sponsor is not None for card in current_offer)
        transfer_positions = {
            card.transfer.position for card in current_offer
            if card is not None and card.transfer is not None
        }

        # A play or call bought today keeps all four of its leads out until Next Day.
        bought_items = {
            shop_item_key(card) for card in self._catalogs[section]
            if card.card_id in self._purchased_play_schemes_today
        }

        def can_show(card: FootballShopCard) -> bool:
            if card.card_id == excluded_card_id:
                return False
            # Remove One Card alone ignores the weekly rarity unlocks.
            if not card.is_removal and not rarity_unlocked(card.rarity, self._game_number):
                return False
            if section is FootballShopSection.PLAYBOOK:
                # A play, call, or bonus card may fill two slots; a service only one,
                # and a Payday card is offered once per visit.
                if card.payday is not None and card.card_id in self._paydays_offered:
                    return False
                if card.is_card_pick and card.card_id in current_ids:
                    return False
                if bought_items and shop_item_key(card) in bought_items:
                    return False
            elif card.card_id in current_ids:
                return False
            if card.sponsor is not None and sponsor_shown:
                return False
            # At most one visible Transfer offer per position.
            if card.transfer is not None and card.transfer.position in transfer_positions:
                return False
            return self._card_is_available(card)

        items: dict[object, list[FootballShopCard]] = {}
        for card in self._catalogs[section]:
            if can_show(card):
                items.setdefault(shop_item_key(card), []).append(card)
        choices = list(items.values())
        weights = [
            shop_item_weight(cards[0].rarity, play_or_call=cards[0].football_card is not None,
                             game_number=self._game_number)
            for cards in choices
        ]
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
        if card.coach_upgrade_effect is not None and (
            card.coach_upgrade_effect.kind in football_pauses.PAUSED_SHOP_COACHES
            or any(owned.card_id == card.card_id for owned in self._owned_coach_upgrades)
        ):
            return False
        # A Sponsor needs a later shop: the last one is before the championship.
        if card.sponsor is not None and (
            card.sponsor in self._sponsors or self._game_number >= FINAL_GAME_NUMBER
        ):
            return False
        # Bye Week skips a scheduled regular-season game, never a playoff game, and
        # is sold once per run.
        if card.is_bye_week and (
            self._bye_week is not None or self._game_number > REGULAR_SEASON_GAMES
        ):
            return False
        return card.eligible(self._roster)
