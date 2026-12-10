"""Caller-driven interactive football match resolution.

All randomness belongs to one ``FootballMatchSimulator`` instance for the
entire match. Yardage, clock, fatigue, and probability constants are prototype
values informed by available historical FBS summaries and arcade tuning.
"""

from __future__ import annotations

import random
from dataclasses import replace
from typing import Any

from src.engine.football import FootballCardCopy, FootballMatchState, FootballPerkActivation
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballCoinTossAction,
    FootballMatchStatus,
    FootballPerkDecision,
    FootballPlayerPerkKind,
    FootballTeamSide,
    OPENING_TOSS_CHOICES,
    OVERTIME_TOSS_CHOICES,
    TOSS_CALLS,
)
from src.engine.football_match_save import match_state_from_save_data, match_state_to_save_data
from src.engine.save_data import (
    required,
    optional,
    rng_from_data,
    rng_to_data,
)
from src.engine.football_perk_context import (
    perk_history,
    team_perks,
)
from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
)
from src.engine.football_bonus_cards import BonusCardsMixin
from src.engine.football_conversions import ConversionsMixin
from src.engine.football_hands import HandsMixin
from src.engine.football_kicking import KickingMixin
from src.engine.football_match_flow import (
    _advance_period_if_expired,
    _complete_match,
    _overtime_drive_start,
    _record_event,
    _redeals_hands,
    active_scheme_copy_id,
    defense_reset_allowed,
    toss_winner,
)
from src.engine.football_play_resolution import PlayResolutionMixin
from src.engine.football_rules import (
    _opponent,
    FIRST_DOWN_YARDS,
    TOSS_RNG_SALT,
    TOUCHBACK_START_YARDS,
)


class FootballMatchSimulator(HandsMixin, BonusCardsMixin, KickingMixin, ConversionsMixin, PlayResolutionMixin):
    """Resolve caller-provided match actions against a persistent seeded RNG."""

    def __init__(self, match_state: FootballMatchState):
        if not isinstance(match_state, FootballMatchState):
            raise ValueError("Match state must be a FootballMatchState.")
        if (
            match_state.status is FootballMatchStatus.IN_PROGRESS
            and match_state.game_clock_seconds == 0
        ):
            raise ValueError("An in-progress match cannot start with an expired period clock.")
        self.state = match_state
        self.rng = random.Random(match_state.random_seed)
        self._toss_rng = random.Random(match_state.random_seed ^ TOSS_RNG_SALT)
        self._deck_rngs = {
            "team_a_offense": random.Random(match_state.random_seed ^ 0xA110),
            "team_a_defense": random.Random(match_state.random_seed ^ 0xA120),
            "team_b_offense": random.Random(match_state.random_seed ^ 0xB110),
            "team_b_defense": random.Random(match_state.random_seed ^ 0xB120),
        }
        self._challenge_snapshot: FootballMatchState | None = None
        self._challenge_play_copy_id: str | None = None
        self._initialize_decks()

    # -- save data -------------------------------------------------------------
    # Every attribute set in ``__init__`` is saved: the match state, the play
    # RNG, the coin-toss RNG, all four deck RNGs (exact states, so shuffles continue identically),
    # and the pending Challenge rollback snapshot and its played card copy.

    _DECK_RNG_KEYS = ("team_a_offense", "team_a_defense", "team_b_offense", "team_b_defense")

    def to_save_data(self) -> dict[str, Any]:
        return {
            "state": match_state_to_save_data(self.state),
            "rng": rng_to_data(self.rng),
            "toss_rng": rng_to_data(self._toss_rng),
            "deck_rngs": {key: rng_to_data(self._deck_rngs[key]) for key in self._DECK_RNG_KEYS},
            "challenge_snapshot": (
                match_state_to_save_data(
                    self._challenge_snapshot, events_prefix_of=self.state
                )
                if self._challenge_snapshot is not None else None
            ),
            "challenge_play_copy_id": self._challenge_play_copy_id,
        }

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballMatchSimulator":
        """Restore a simulator mid-match without re-dealing or re-seeding anything."""
        what = "Match simulator"
        state = match_state_from_save_data(required(data, "state", dict, what))
        deck_rngs = required(data, "deck_rngs", dict, what)
        snapshot = optional(data, "challenge_snapshot", dict, what)
        simulator = cls.__new__(cls)
        simulator.state = state
        simulator.rng = rng_from_data(required(data, "rng", list, what), "match RNG")
        simulator._toss_rng = rng_from_data(
            required(data, "toss_rng", list, what), "coin-toss RNG"
        )
        simulator._deck_rngs = {
            key: rng_from_data(required(deck_rngs, key, list, what), f"{key} deck RNG")
            for key in cls._DECK_RNG_KEYS
        }
        simulator._challenge_snapshot = (
            match_state_from_save_data(snapshot, events_prefix_of=state)
            if snapshot is not None else None
        )
        simulator._challenge_play_copy_id = optional(
            data, "challenge_play_copy_id", str, what
        )
        return simulator

    # -- card perks and the end-of-drive trim ------------------------------------
    # These work for either team; every draw goes through the existing
    # draw/reshuffle helpers and every random pick uses the deck's own RNG,
    # except perks whose "random card" is the rival's (match RNG, like Opponent
    # Discard).

    def _end_drive(
        self,
        offensive_side: FootballTeamSide,
        scheme: DefensiveSchemeAction | None,
        *,
        touchdown_scored: bool,
        redeal: bool,
        challengeable: bool = False,
    ) -> list[FootballPerkActivation]:
        """End-of-drive card work: Hold the Front, then both hands trimmed to 3 and 2.

        Halftime and overtime redeal every hand instead, so they skip it. When
        the human's own drive ended on a play it may Challenge (a turnover, a
        turnover on downs, a missed or blocked kick), the trim keeps a Challenge
        card so the prompt can follow.
        """
        if redeal:
            return []
        activations: list[FootballPerkActivation] = []
        defensive_side = _opponent(offensive_side)
        entry = team_perks(self.state, defensive_side).get(FootballPlayerPerkKind.HOLD_THE_FRONT)
        if (
            entry is not None
            and not touchdown_scored
            and scheme is not None
            and DEFENSIVE_SCHEME_FAMILIES[scheme] is FootballCardFamily.INSIDE_RUN
        ):
            copy_id = self._active_scheme_copy_id()
            deck = self._deck_for(defensive_side, offensive=False)
            card = next((card for card in deck.discard_pile if card.copy_id == copy_id), None)
            if card is not None:
                self._set_deck(defensive_side, offensive=False, deck=replace(
                    deck,
                    hand=deck.hand + (card,),
                    discard_pile=tuple(other for other in deck.discard_pile if other != card),
                ))
                activations.append(FootballPerkActivation(
                    FootballPlayerPerkKind.HOLD_THE_FRONT, defensive_side,
                ))
        self._normalize_hand(
            offensive_side,
            offensive=True,
            keep_challenge=challengeable and offensive_side is FootballTeamSide.TEAM_A,
        )
        self._normalize_hand(defensive_side, offensive=False)
        return activations

    def _active_scheme_copy_id(self) -> str | None:
        return active_scheme_copy_id(self.state)

    def reset_defense(self, copy_id: str) -> FootballMatchState:
        """A Hard AI's one silent change of call per drive (docs/strategy-proposal.md §2.3).

        Allowed right after an offensive snap that left the offense on a new first
        down, before its next choice. The chosen card leaves the defense's hand and
        the call in force goes back into the hand in its place, so hand, draw and
        discard counts never change and nothing draws. The change is recorded on
        that snap's event (``defense_reset``), never as an event of its own, so
        the human's strip, Play Log, and replays show nothing.
        """
        self._require_action(FootballAwaitedAction.OFFENSIVE_PLAY)
        if not defense_reset_allowed(self.state):
            raise ValueError("A defense reset needs a fresh first down and one unused per drive.")
        defensive_side = _opponent(self.state.possession)
        deck = self._deck_for(defensive_side, offensive=False)
        card = next((card for card in deck.hand if card.copy_id == copy_id), None)
        if card is None:
            raise ValueError("A defense reset can only use a call from the defense's hand.")
        old_id = active_scheme_copy_id(self.state)
        old = next((item for item in deck.discard_pile if item.copy_id == old_id), None)
        if old is None:
            raise ValueError("The call in force must be in the discard pile to swap back.")
        self._set_deck(defensive_side, offensive=False, deck=replace(
            deck,
            hand=tuple(old if item is card else item for item in deck.hand),
            discard_pile=tuple(card if item is old else item for item in deck.discard_pile),
        ))
        events = self.state.match_events
        self.state = replace(
            self.state,
            current_drive_defensive_scheme=DEFENSIVE_SCHEME_CATALOG[card.card_id].action,
            match_events=events[:-1] + (
                replace(events[-1], defense_reset=(card.card_id, card.copy_id)),
            ),
        )
        return self.state

    def _offer_green_dog(
        self,
        pre: FootballMatchState,
        defensive_side: FootballTeamSide,
        *,
        converted: bool,
        previous_period: int,
    ) -> None:
        """Green Dog (L6): after a rival 3rd/4th-down conversion, offer a scheme swap."""
        state = self.state
        if (
            not converted
            or state.status is not FootballMatchStatus.IN_PROGRESS
            or state.period != previous_period
            or state.game_clock_seconds <= 0
            or state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
            or state.possession is not pre.possession
            or FootballPlayerPerkKind.GREEN_DOG not in team_perks(state, defensive_side)
            or perk_history(state).used(FootballPlayerPerkKind.GREEN_DOG, defensive_side, "game")
            or not self._deck_for(defensive_side, offensive=False).hand
        ):
            return
        self.state = replace(state, awaited_action=FootballAwaitedAction.GREEN_DOG_DECISION)

    def resolve_green_dog(self, selection: str | DefensiveSchemeAction | None) -> FootballMatchState:
        """Answer a Green Dog offer: a scheme card (copy id or action) to swap in, or None."""
        self._require_action(FootballAwaitedAction.GREEN_DOG_DECISION)
        defensive_side = _opponent(self.state.possession)
        deck = self._deck_for(defensive_side, offensive=False)
        resumed = replace(self.state, awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY)
        if selection is None:
            self.state = _record_event(resumed, action=FootballPerkDecision.GREEN_DOG_DECLINE)
            return self.state
        if isinstance(selection, DefensiveSchemeAction):
            card = next(
                (card for card in deck.hand
                 if DEFENSIVE_SCHEME_CATALOG[card.card_id].action is selection),
                None,
            )
        elif isinstance(selection, str):
            card = next((card for card in deck.hand if card.copy_id == selection), None)
        else:
            raise ValueError("Green Dog selection must be a scheme card, scheme, or None.")
        if card is None:
            raise ValueError("Green Dog can only swap in a scheme from the defense's hand.")
        new_scheme = DEFENSIVE_SCHEME_CATALOG[card.card_id].action
        self.state = _record_event(
            replace(resumed, current_drive_defensive_scheme=new_scheme),
            action=FootballPerkDecision.GREEN_DOG_SWAP,
            card_id=card.card_id,
            card_copy_id=card.copy_id,
            perk_activations=(
                FootballPerkActivation(FootballPlayerPerkKind.GREEN_DOG, defensive_side),
            ),
        )
        self._cycle_played_card(defensive_side, offensive=False, card=card)
        return self.state

    def _finish_play_action(
        self,
        state: FootballMatchState,
        offensive_side: FootballTeamSide,
        card: FootballCardCopy | None,
        *,
        previous_period: int,
        challengeable: bool = False,
    ) -> FootballMatchState:
        self.state = state
        self._reset_for_period_boundary(previous_period)
        has_next_human_offensive_decision = (
            self._challenge_snapshot is not None
            and offensive_side is FootballTeamSide.TEAM_A
            and self.state.status is FootballMatchStatus.IN_PROGRESS
            and self.state.period == self._challenge_snapshot.period
            and self.state.possession is FootballTeamSide.TEAM_A
            and self.state.awaited_action
            in (
                FootballAwaitedAction.OFFENSIVE_PLAY,
                FootballAwaitedAction.FOURTH_DOWN_DECISION,
                FootballAwaitedAction.CONVERSION,
                FootballAwaitedAction.GREEN_DOG_DECISION,
            )
        )
        has_immediate_challenge_prompt = (
            challengeable
            and offensive_side is FootballTeamSide.TEAM_A
            and self._challenge_snapshot is not None
            and self.state.status is FootballMatchStatus.IN_PROGRESS
            and self.state.period == self._challenge_snapshot.period
        )
        if not has_immediate_challenge_prompt and not has_next_human_offensive_decision:
            self._challenge_snapshot = None
            self._challenge_play_copy_id = None
        return self.state

    def _reset_for_period_boundary(
        self, previous_period: int
    ) -> None:
        """After a period ends: redeal (halftime, every overtime round) and kick
        off period 2."""
        if self.state.period == previous_period:
            return
        if _redeals_hands(previous_period, self.state.period):
            self._reset_all_decks()
            if previous_period == 1 and self.state.status is FootballMatchStatus.IN_PROGRESS:
                assert self.state.opening_possession is not None
                self.state = self._resolve_kickoff(self.state, self.state.opening_possession)

    def _require_action(self, expected: FootballAwaitedAction) -> None:
        if self.state.status is FootballMatchStatus.COMPLETED:
            raise ValueError("A completed match cannot accept new actions.")
        if self.state.awaited_action is not expected:
            raise ValueError(f"Action is not legal while awaiting {self.state.awaited_action!r}.")
        if (
            self.state.game_clock_seconds == 0
            and expected is not FootballAwaitedAction.CONVERSION
        ):
            raise ValueError("No action is legal after the period clock has expired.")

    def resolve_coin_toss(self, call: FootballCoinTossAction) -> FootballMatchState:
        """Team A calls the toss; the coin comes from the saved toss stream now.

        Records the call with the coin and the winner, then awaits the winner's
        choice (``resolve_toss_choice``). Reveals nothing about defense calls.
        """
        if call not in TOSS_CALLS:
            raise ValueError("A coin-toss call must be heads or tails.")
        self._require_action(FootballAwaitedAction.COIN_TOSS)
        coin = "heads" if self._toss_rng.random() < 0.5 else "tails"
        called = "heads" if call is FootballCoinTossAction.CALL_HEADS else "tails"
        winner = FootballTeamSide.TEAM_A if coin == called else FootballTeamSide.TEAM_B
        self.state = _record_event(
            replace(self.state, awaited_action=FootballAwaitedAction.TOSS_CHOICE),
            action=call,
            toss_result=coin,
            toss_winner=winner,
        )
        return self.state

    def resolve_toss_choice(self, choice: FootballCoinTossAction) -> FootballMatchState:
        """The toss winner's choice: RECEIVE or KICK before the opening kickoff
        (sets ``opening_possession``, so the second-half kickoff follows it), or
        OFFENSE_FIRST or DEFENSE_FIRST before overtime round 1."""
        self._require_action(FootballAwaitedAction.TOSS_CHOICE)
        winner = toss_winner(self.state)
        if winner is None:
            raise RuntimeError("The coin toss has no winner.")
        state = self.state
        if state.period >= 3:
            if choice not in OVERTIME_TOSS_CHOICES:
                raise ValueError("The overtime toss winner picks offense or defense first.")
            offense = winner if choice is FootballCoinTossAction.OFFENSE_FIRST else _opponent(winner)
            updated = _overtime_drive_start(state, offense)
        else:
            if choice not in OPENING_TOSS_CHOICES:
                raise ValueError("The opening toss winner picks receive or kick off.")
            receiver = winner if choice is FootballCoinTossAction.RECEIVE else _opponent(winner)
            updated = replace(
                state,
                possession=receiver,
                opening_possession=receiver,
                down=1,
                yards_to_go=FIRST_DOWN_YARDS,
                offense_field_position=TOUCHBACK_START_YARDS,
                awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
                current_drive_defensive_scheme=None,
            )
        self.state = _record_event(updated, action=choice, toss_winner=winner)
        return self.state

    def select_defensive_scheme(
        self, scheme: DefensiveSchemeAction | str | None
    ) -> FootballMatchState:
        if self.state.current_drive_defensive_scheme is not None:
            raise ValueError("A defensive scheme cannot be replaced mid-drive.")
        self._require_action(FootballAwaitedAction.DEFENSIVE_SCHEME)
        selected_scheme, selected_card = self._select_scheme_card(scheme)
        offense = self.state.possession
        defense = _opponent(offense)
        activations = self._drive_start_perks(offense, selected_scheme)
        updated = replace(
            self.state,
            current_drive_defensive_scheme=selected_scheme,
            awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
        )
        self.state = _record_event(
            updated,
            action=selected_scheme,
            card_id=selected_scheme.value,
            card_copy_id=(
                selected_card.copy_id if selected_card is not None else None
            ),
            perk_activations=tuple(activations),
        )
        self._cycle_played_card(defense, offensive=False, card=selected_card)
        if FootballPlayerPerkKind.HOT_ROUTE in team_perks(self.state, offense):
            swapped = self._hot_route(offense, selected_scheme)
            if swapped:
                event = self.state.match_events[-1]
                events = self.state.match_events[:-1] + (replace(
                    event,
                    perk_activations=event.perk_activations + (
                        FootballPerkActivation(FootballPlayerPerkKind.HOT_ROUTE, offense),
                    ),
                ),)
                self.state = replace(self.state, match_events=events)
        return self.state

    def _finish_action(
        self,
        state: FootballMatchState,
        *,
        points: int = 0,
    ) -> FootballMatchState:
        if (
            points
            and state.period >= 3
            and state.awaited_action is not FootballAwaitedAction.CONVERSION
        ):
            return _complete_match(state)
        return _advance_period_if_expired(state, self.rng)


