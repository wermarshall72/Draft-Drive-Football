"""Bonus cards: which copies are playable, and the simulator's bonus-card and Challenge
resolution."""

from __future__ import annotations

from dataclasses import replace

from src.engine.football import FootballDeckState, FootballMatchState
from src.engine.football_clock import clock_used, run_clock
from src.engine.football_decks import BONUS_CARD_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballMatchStatus,
    FootballTeamSide,
)
from src.engine.football_match_flow import _record_event, _swapped_scheme
from src.engine.football_perk_context import used_bonus_copies
from src.engine.football_rules import (
    _OFFENSIVE_EXTRA_DRAW_ACTIONS,
    BONUS_CARD_CLOCK_SECONDS,
    NOTHING_TO_DISCARD,
    _opponent,
)


def playable_bonus_copy_ids(state: FootballMatchState, side: FootballTeamSide) -> tuple[str, ...]:
    """Bonus cards ``side`` could play right now, in hand order (plan step 13).

    Only at ``side``'s own offensive play decision with clock left: each card in
    its offensive hand that is not Challenge (played only from its prompt) and
    not already played this half. Two-point tries, fourth-down choices, and the
    defense never have one.
    """
    if (
        state.status is not FootballMatchStatus.IN_PROGRESS
        or state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
        or state.possession is not side
        or state.game_clock_seconds <= 0
    ):
        return ()
    deck = state.team_a_offense_deck if side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
    if deck is None:
        return ()
    used = used_bonus_copies(state, side)
    return tuple(
        card.copy_id
        for card in deck.hand
        if card.card_id in BONUS_CARD_CATALOG
        and BONUS_CARD_CATALOG[card.card_id].action is not FootballBonusCardAction.CHALLENGE
        and card.copy_id not in used
    )


def bonus_card_required(state: FootballMatchState, side: FootballTeamSide | None = None) -> bool:
    """True when ``side``'s offensive hand has no play card but a playable bonus card.

    Then the basic fallback run is not allowed: a bonus card must be played (it
    replaces itself, so it may draw a play). ``side`` defaults to the offense.
    """
    side = state.possession if side is None else side
    deck = state.team_a_offense_deck if side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
    if deck is None or any(card.card_id in OFFENSIVE_PLAY_CATALOG for card in deck.hand):
        return False
    return bool(playable_bonus_copy_ids(state, side))


class BonusCardsMixin:
    """Bonus-card and Challenge resolution for ``FootballMatchSimulator``."""

    def used_bonus_copy_ids(self, side: FootballTeamSide) -> frozenset[str]:
        """Copy ids of the bonus cards ``side`` already played this half.

        Each copy is once per half: a played copy stays in the discard pile and
        is left out of every draw and reshuffle until the halftime or overtime
        redeal. Other discarded cards (bonus copies trimmed unplayed included)
        reshuffle as usual.
        """
        return used_bonus_copies(self.state, side)

    @property
    def available_challenge_copy_id(self) -> str | None:
        if (
            self._challenge_snapshot is None
            or self.state.status is FootballMatchStatus.COMPLETED
            or self.state.game_clock_seconds <= 0
            or self._challenge_snapshot.period != self.state.period
        ):
            return None
        deck = self._deck_for(FootballTeamSide.TEAM_A, offensive=True)
        card = next(
            (
                card.copy_id
                for card in deck.hand
                if card.card_id == FootballBonusCardAction.CHALLENGE.value
            ),
            None,
        )
        excluded = frozenset(
            copy_id
            for copy_id in (card, self._challenge_play_copy_id)
            if copy_id is not None
        )
        return (
            card
            if card is not None
            and self._has_drawable_card(
                FootballTeamSide.TEAM_A,
                offensive=True,
                excluded_copy_ids=excluded,
            )
            else None
        )

    def resolve_bonus_card(self, copy_id: str) -> FootballMatchState:
        if not isinstance(copy_id, str) or not copy_id.strip():
            raise ValueError("Bonus-card selection must be a card copy id.")
        # Team A (the human) plays any bonus card; Team B (the AI) plays its
        # non-Challenge cards at its own offensive decisions.
        side = FootballTeamSide.TEAM_A
        rival_deck = self._deck_for(FootballTeamSide.TEAM_B, offensive=True)
        if any(card.copy_id == copy_id for card in rival_deck.hand):
            side = FootballTeamSide.TEAM_B
        other = _opponent(side)
        deck = self._deck_for(side, offensive=True)
        selected = next((card for card in deck.hand if card.copy_id == copy_id), None)
        if selected is None or selected.card_id not in BONUS_CARD_CATALOG:
            raise ValueError("Bonus card is not in the current offensive hand.")
        definition = BONUS_CARD_CATALOG[selected.card_id]
        action = definition.action
        if selected.copy_id in self.used_bonus_copy_ids(side):
            raise ValueError(
                f"This {definition.name} card was already played this half (once per half)."
            )
        if (
            self.state.status is FootballMatchStatus.COMPLETED
            and action is not FootballBonusCardAction.CHALLENGE
        ):
            raise ValueError("A completed match cannot accept a bonus card.")
        is_defensive_draw = action in (
            FootballBonusCardAction.DEFENSIVE_DRAW,
            FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
        )
        if action is FootballBonusCardAction.CHALLENGE:
            if side is not FootballTeamSide.TEAM_A:
                raise ValueError("Challenge is a human-only bonus card.")
            if copy_id != self.available_challenge_copy_id:
                raise ValueError(
                    "Challenge is not available for the current human offensive decision."
                )
            excluded = frozenset(
                copy_id
                for copy_id in (selected.copy_id, self._challenge_play_copy_id)
                if copy_id is not None
            )
            if not self._has_drawable_card(
                FootballTeamSide.TEAM_A,
                offensive=True,
                excluded_copy_ids=excluded,
            ):
                raise ValueError("The offensive deck has no card to replace Challenge.")
        elif self.state.possession is not side or (
            self.state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
        ):
            raise ValueError(
                "Bonus cards can only be played at a human offensive decision."
                if side is FootballTeamSide.TEAM_A
                else "Bonus cards can only be played at the owner's offensive decision."
            )

        before = self.state
        discard_note = ""
        clock_cost = 0 if action is FootballBonusCardAction.CHALLENGE else BONUS_CARD_CLOCK_SECONDS
        self._cycle_played_card(
            side,
            offensive=True,
            card=selected,
            draw_replacement=False,
        )
        if action is FootballBonusCardAction.CHALLENGE:
            if not self._draw_one_into_hand(
                FootballTeamSide.TEAM_A,
                offensive=True,
                excluded_copy_ids=excluded,
            ):
                raise RuntimeError("The offensive deck replacement became unavailable.")
        else:
            # Every other bonus card replaces itself, then a Draw card adds one
            # extra card on top. Neither draw may return the bonus card itself;
            # an empty draw (every other card already in hand) is a no-op.
            own_copy = frozenset((selected.copy_id,))
            self._draw_one_into_hand(
                side,
                offensive=True,
                excluded_copy_ids=own_copy,
            )
            if action in _OFFENSIVE_EXTRA_DRAW_ACTIONS:
                self._draw_one_into_hand(
                    side,
                    offensive=True,
                    excluded_copy_ids=own_copy,
                )
            elif is_defensive_draw:
                self._draw_one_into_hand(
                    side,
                    offensive=False,
                )
        if action in (
            FootballBonusCardAction.OPPONENT_DISCARD,
            FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
            FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
        ):
            opponent_deck = self._deck_for(other, offensive=False)
            if not opponent_deck.hand:
                discard_note = f" {NOTHING_TO_DISCARD}"
            if opponent_deck.hand:
                discarded = self.rng.choice(opponent_deck.hand)
                self._set_deck(
                    other,
                    offensive=False,
                    deck=FootballDeckState(
                        owned=opponent_deck.owned,
                        draw_pile=opponent_deck.draw_pile,
                        hand=tuple(
                            card for card in opponent_deck.hand if card != discarded
                        ),
                        discard_pile=opponent_deck.discard_pile + (discarded,),
                    ),
                )

        updated = replace(
            self.state,
            game_clock_seconds=run_clock(self.state, clock_cost),
        )
        if action is FootballBonusCardAction.CHALLENGE:
            snapshot = self._challenge_snapshot
            if snapshot is None:
                raise RuntimeError("The challenge snapshot is unavailable.")
            if updated.game_clock_seconds == 0:
                raise ValueError("Challenge cannot restore an expired match clock.")
            reversed_sequences = tuple(
                range(len(snapshot.match_events) + 1, len(self.state.match_events) + 1)
            )
            # Card moves stay after a Challenge, and a Green Dog swap is one: the
            # swapped-in scheme stays active for the restored drive.
            # A Hard rival's silent change of call is a card move too.
            swapped_scheme = next(
                (
                    scheme
                    for event in reversed(self.state.match_events[len(snapshot.match_events):])
                    if (scheme := _swapped_scheme(event)) is not None
                ),
                None,
            )
            if swapped_scheme is not None and snapshot.current_drive_defensive_scheme is not None:
                snapshot = replace(snapshot, current_drive_defensive_scheme=swapped_scheme)
            updated = replace(
                snapshot,
                game_clock_seconds=updated.game_clock_seconds,
                team_a_offense_deck=updated.team_a_offense_deck,
                team_a_defense_deck=updated.team_a_defense_deck,
                team_b_offense_deck=updated.team_b_offense_deck,
                team_b_defense_deck=updated.team_b_defense_deck,
                match_events=self.state.match_events,
            )
            description = "Challenge accepted; restored the situation before the last human play."
            self._challenge_snapshot = None
            self._challenge_play_copy_id = None
            self.state = _record_event(
                updated,
                action=action,
                card_id=selected.card_id,
                card_copy_id=selected.copy_id,
                clock_seconds_used=clock_used(before, clock_cost),
                description=description,
                reverses_event_sequences=reversed_sequences,
            )
            return self.state
        # The bonus card's own event comes first, then any period-boundary reset
        # (the halftime or overtime redeal, the 2nd-half kickoff), as for a snap:
        # a card whose 10 s run out the half is a use of that half, and its copy
        # goes back in the deck at the redeal like every other card.
        self.state = _record_event(
            self._finish_action(updated),
            action=action,
            card_id=selected.card_id,
            card_copy_id=selected.copy_id,
            clock_seconds_used=clock_used(before, clock_cost),
            description=definition.description + discard_note,
        )
        self._reset_for_period_boundary(before.period)
        if (
            self._challenge_snapshot is not None
            and (
                self.state.status is FootballMatchStatus.COMPLETED
                or self.state.period != self._challenge_snapshot.period
            )
        ):
            self._challenge_snapshot = None
            self._challenge_play_copy_id = None
        return self.state

    def decline_challenge(self) -> None:
        if self._challenge_snapshot is None:
            raise ValueError("There is no human offensive play available to challenge.")
        self._challenge_snapshot = None
        self._challenge_play_copy_id = None
