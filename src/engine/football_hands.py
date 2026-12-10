"""The simulator's card hands: dealing, playing, cycling, drawing, and trimming the four decks."""

from __future__ import annotations

import random
from dataclasses import replace

from src.engine.football import FootballCardCopy, FootballDeckState, FootballMatchState
from src.engine.football_bonus_cards import bonus_card_required
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    starting_defensive_deck,
    starting_offensive_deck,
)
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballBonusCardAction,
    FootballCardFamily,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_rules import _opponent


class HandsMixin:
    """Deck and hand handling for ``FootballMatchSimulator``."""

    def _initialize_decks(self) -> None:
        changes: dict[str, FootballDeckState] = {}
        for side in FootballTeamSide:
            for offensive in (True, False):
                group = "offense" if offensive else "defense"
                field_name = f"{side.value}_{group}_deck"
                deck = getattr(self.state, field_name)
                if deck is None:
                    owned = (
                        starting_offensive_deck(side.value)
                        if offensive
                        else starting_defensive_deck(side.value)
                    )
                    deck = FootballDeckState(owned)
                catalog_ids = (
                    set(OFFENSIVE_PLAY_CATALOG)
                    | (
                        set(BONUS_CARD_CATALOG)
                        if side is FootballTeamSide.TEAM_A
                        # A rival may own bonus cards it bought, but never
                        # Challenge (a human-only card).
                        else set(BONUS_CARD_CATALOG) - {
                            card_id for card_id, definition in BONUS_CARD_CATALOG.items()
                            if definition.action is FootballBonusCardAction.CHALLENGE
                        }
                    )
                    if offensive
                    else set(DEFENSIVE_SCHEME_CATALOG)
                )
                if any(card.card_id not in catalog_ids for card in deck.owned):
                    raise ValueError(f"{group.title()} deck contains an unknown card.")
                if not (deck.draw_pile or deck.hand or deck.discard_pile):
                    deck = self._deal_deck(
                        deck.owned,
                        self._deck_rngs[f"{side.value}_{group}"],
                        3 if offensive else 2,
                    )
                changes[field_name] = deck
        if any(getattr(self.state, field) != deck for field, deck in changes.items()):
            self.state = replace(self.state, **changes)

    @staticmethod
    def _deck_field(side: FootballTeamSide, *, offensive: bool) -> str:
        return f"{side.value}_{'offense' if offensive else 'defense'}_deck"

    def _deck_for(
        self, side: FootballTeamSide, *, offensive: bool
    ) -> FootballDeckState:
        deck = getattr(self.state, self._deck_field(side, offensive=offensive))
        if not isinstance(deck, FootballDeckState):
            raise RuntimeError("The match deck was not initialized.")
        return deck

    def _set_deck(
        self,
        side: FootballTeamSide,
        *,
        offensive: bool,
        deck: FootballDeckState,
    ) -> None:
        self.state = replace(
            self.state,
            **{self._deck_field(side, offensive=offensive): deck},
        )

    @staticmethod
    def _deal_deck(
        owned: tuple[FootballCardCopy, ...],
        rng: random.Random,
        hand_size: int,
    ) -> FootballDeckState:
        cards = list(owned)
        rng.shuffle(cards)
        hand = tuple(cards[:hand_size])
        return FootballDeckState(
            owned=owned,
            draw_pile=tuple(cards[hand_size:]),
            hand=hand,
        )

    def _select_offensive_card(
        self, selection: OffensivePlayAction | str | None
    ) -> tuple[OffensivePlayAction, FootballCardCopy | None]:
        deck = self._deck_for(self.state.possession, offensive=True)
        selected: FootballCardCopy | None = None
        action: OffensivePlayAction | None = None
        if isinstance(selection, OffensivePlayAction):
            action = selection
            selected = next(
                (
                    card
                    for card in deck.hand
                    if card.card_id in OFFENSIVE_PLAY_CATALOG
                    and OFFENSIVE_PLAY_CATALOG[card.card_id].action is action
                ),
                None,
            )
            if selected is None and any(
                card.card_id in OFFENSIVE_PLAY_CATALOG for card in deck.hand
            ):
                raise ValueError("Offensive play is not available in the current hand.")
        elif isinstance(selection, str):
            selected = next(
                (card for card in deck.hand if card.copy_id == selection),
                None,
            )
            if selected is None:
                raise ValueError("Offensive card is not in the current hand.")
            definition = OFFENSIVE_PLAY_CATALOG.get(selected.card_id)
            if definition is None:
                raise ValueError("A bonus action cannot be used as a football play.")
            action = definition.action
        elif selection is not None:
            raise ValueError("Offensive selection must be a card id, play, or None.")

        if selected is None:
            if any(card.card_id in OFFENSIVE_PLAY_CATALOG for card in deck.hand):
                raise ValueError("The fallback is available only when the hand is empty.")
            if bonus_card_required(self.state):
                raise ValueError(
                    "The fallback is not available while a playable bonus card is in "
                    "hand: play a bonus card to draw a play."
                )
            if action not in (None, OffensivePlayAction.RB_RUN):
                raise ValueError("The empty-hand fallback is the basic inside run.")
            return OffensivePlayAction.RB_RUN, None
        return action, selected

    def _select_scheme_card(
        self, selection: DefensiveSchemeAction | str | None
    ) -> tuple[DefensiveSchemeAction, FootballCardCopy | None]:
        side = _opponent(self.state.possession)
        deck = self._deck_for(side, offensive=False)
        selected: FootballCardCopy | None = None
        action: DefensiveSchemeAction | None = None
        if isinstance(selection, DefensiveSchemeAction):
            action = selection
            selected = next(
                (
                    card
                    for card in deck.hand
                    if DEFENSIVE_SCHEME_CATALOG[card.card_id].action is action
                ),
                None,
            )
            if selected is None and deck.hand:
                raise ValueError("Defensive scheme is not available in the current hand.")
        elif isinstance(selection, str):
            selected = next(
                (card for card in deck.hand if card.copy_id == selection),
                None,
            )
            if selected is None:
                raise ValueError("Defensive card is not in the current hand.")
            action = DEFENSIVE_SCHEME_CATALOG[selected.card_id].action
        elif selection is not None:
            raise ValueError("Defensive selection must be a card id, scheme, or None.")

        if selected is None:
            if deck.hand:
                raise ValueError("The fallback is available only when the hand is empty.")
            if action not in (None, DefensiveSchemeAction.RB_RUN):
                raise ValueError("The empty-hand fallback is the basic run-fit scheme.")
            return DefensiveSchemeAction.RB_RUN, None
        return action, selected

    def _cycle_played_card(
        self,
        side: FootballTeamSide,
        *,
        offensive: bool,
        card: FootballCardCopy | None,
        draw_replacement: bool = True,
    ) -> None:
        deck = self._deck_for(side, offensive=offensive)
        if card is not None:
            hand = list(deck.hand)
            hand.remove(card)
            self._set_deck(side, offensive=offensive, deck=replace(
                deck,
                hand=tuple(hand),
                discard_pile=deck.discard_pile + (card,),
            ))
        if draw_replacement:
            self._draw_one_into_hand(side, offensive=offensive)

    def _draw_one_into_hand(
        self,
        side: FootballTeamSide,
        *,
        offensive: bool,
        excluded_copy_ids: frozenset[str] = frozenset(),
    ) -> bool:
        """Draw one card, reshuffling the discard pile when the draw pile is empty.

        ``excluded_copy_ids`` (and, for offense, every bonus copy the team
        already played this half) are kept out of the draw and stay in the
        discard pile. With nothing drawable this is a no-op.
        """
        if offensive:
            excluded_copy_ids = excluded_copy_ids | self.used_bonus_copy_ids(side)
        deck = self._deck_for(side, offensive=offensive)
        draw_pile = [
            card
            for card in deck.draw_pile
            if card.copy_id not in excluded_copy_ids
        ]
        discard = list(deck.discard_pile) + [
            card
            for card in deck.draw_pile
            if card.copy_id in excluded_copy_ids
        ]
        if not draw_pile and discard:
            rng = self._deck_rngs[
                f"{side.value}_{'offense' if offensive else 'defense'}"
            ]
            eligible_discard = [
                card
                for card in discard
                if card.copy_id not in excluded_copy_ids
            ]
            protected_discard = [
                card
                for card in discard
                if card.copy_id in excluded_copy_ids
            ]
            rng.shuffle(eligible_discard)
            draw_pile, discard = eligible_discard, protected_discard
        if not draw_pile:
            return False
        hand = list(deck.hand)
        hand.append(draw_pile.pop(0))
        self._set_deck(
            side,
            offensive=offensive,
            deck=FootballDeckState(
                owned=deck.owned,
                draw_pile=tuple(draw_pile),
                hand=tuple(hand),
                discard_pile=tuple(discard),
            ),
        )
        return True

    def _has_drawable_card(
        self,
        side: FootballTeamSide,
        *,
        offensive: bool,
        excluded_copy_ids: frozenset[str] = frozenset(),
    ) -> bool:
        if offensive:
            excluded_copy_ids = excluded_copy_ids | self.used_bonus_copy_ids(side)
        deck = self._deck_for(side, offensive=offensive)
        return any(
            card.copy_id not in excluded_copy_ids
            for card in deck.draw_pile + deck.discard_pile
        )

    def _with_current_decks(self, state: FootballMatchState) -> FootballMatchState:
        return replace(
            state,
            team_a_offense_deck=self.state.team_a_offense_deck,
            team_a_defense_deck=self.state.team_a_defense_deck,
            team_b_offense_deck=self.state.team_b_offense_deck,
            team_b_defense_deck=self.state.team_b_defense_deck,
        )

    def _draw_cards(self, side: FootballTeamSide, *, offensive: bool, count: int) -> int:
        drawn = 0
        for _ in range(count):
            if not self._draw_one_into_hand(side, offensive=offensive):
                break
            drawn += 1
        return drawn

    def _pull_family_card(self, side: FootballTeamSide, family: FootballCardFamily) -> bool:
        """Mesh Read: the first ``family`` card in the draw pile, else the discard, joins the hand."""
        deck = self._deck_for(side, offensive=True)

        def matches(card: FootballCardCopy) -> bool:
            definition = OFFENSIVE_PLAY_CATALOG.get(card.card_id)
            return definition is not None and definition.family is family

        for zone in ("draw_pile", "discard_pile"):
            cards = getattr(deck, zone)
            card = next((card for card in cards if matches(card)), None)
            if card is not None:
                self._set_deck(side, offensive=True, deck=replace(
                    deck,
                    hand=deck.hand + (card,),
                    **{zone: tuple(other for other in cards if other != card)},
                ))
                return True
        return False

    def _churn_random_card(
        self, side: FootballTeamSide, *, offensive: bool, replace_card: bool = True
    ) -> bool:
        """The rival discards a random hand card (match RNG) and, usually, draws a replacement."""
        deck = self._deck_for(side, offensive=offensive)
        if not deck.hand:
            return False
        discarded = self.rng.choice(deck.hand)
        self._set_deck(side, offensive=offensive, deck=replace(
            deck,
            hand=tuple(card for card in deck.hand if card != discarded),
            discard_pile=deck.discard_pile + (discarded,),
        ))
        if replace_card:
            self._draw_one_into_hand(
                side, offensive=offensive, excluded_copy_ids=frozenset((discarded.copy_id,))
            )
        return True

    def _normalize_hand(
        self, side: FootballTeamSide, *, offensive: bool, keep_challenge: bool = False
    ) -> None:
        """Trim a hand above its deal size at random (deck RNG). A short hand is
        never topped up: a discarded card stays gone until the halftime or
        overtime redeal (played cards still replace themselves).

        ``keep_challenge`` keeps one Challenge card out of the trim, so a drive
        the human just lost to a challengeable play still offers the Challenge.
        """
        size = 3 if offensive else 2
        deck = self._deck_for(side, offensive=offensive)
        if len(deck.hand) > size:
            rng = self._deck_rngs[f"{side.value}_{'offense' if offensive else 'defense'}"]
            kept = next(
                (card for card in deck.hand
                 if card.card_id == FootballBonusCardAction.CHALLENGE.value),
                None,
            ) if keep_challenge else None
            candidates = [card for card in deck.hand if card != kept]
            extras = rng.sample(candidates, len(deck.hand) - size)
            self._set_deck(side, offensive=offensive, deck=replace(
                deck,
                hand=tuple(card for card in deck.hand if card not in extras),
                discard_pile=deck.discard_pile + tuple(extras),
            ))

    def _reset_all_decks(self) -> None:
        changes: dict[str, FootballDeckState] = {}
        for side in FootballTeamSide:
            for offensive in (True, False):
                group = "offense" if offensive else "defense"
                field_name = self._deck_field(side, offensive=offensive)
                current = getattr(self.state, field_name)
                if not isinstance(current, FootballDeckState):
                    raise RuntimeError("The match deck was not initialized.")
                changes[field_name] = self._deal_deck(
                    current.owned,
                    self._deck_rngs[f"{side.value}_{group}"],
                    3 if offensive else 2,
                )
        self.state = replace(self.state, **changes)
