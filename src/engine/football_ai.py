"""Deterministic local opponent generation and action selection."""

from __future__ import annotations

import random
from dataclasses import replace
from typing import Any
from enum import Enum

from src.engine.save_data import build, enum_value, required, rng_from_data, rng_to_data
from src.engine.football import (
    DEFENSIVE_SCHEME_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballCardCopy,
    FootballDeckState,
    FootballConversionAction,
    FootballCoach,
    FootballFourthDownAction,
    FootballMatchState,
    FootballMatchStatus,
    FootballPosition,
    FootballRoster,
    FootballSpecialTeams,
    FootballTeamSide,
    OffensivePlayAction,
    matchup_for_scheme,
)
from src.engine.football import (
    FOOTBALL_PLAY_MATCHUPS,
    FOOTBALL_SCHEME_MATCHUPS,
    FootballPlayerPerkKind,
)
from src.engine.football_coaches import COACH_PAIR_OFFERS, FootballCoachPair
from src.engine.football_perk_context import perk_history, team_perks
from src.engine.football_player_catalog import (
    FootballPlayerType,
    FootballTransferPick,
    player_type_offer,
    roll_prospect,
    roll_transfer_stats,
    transfer_player,
)
from src.engine.football_simulator import (
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
    field_goal_distance_for_position,
    field_goal_success_probability_for_team,
)
from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    FootballPlayDefinition,
    FootballSchemeDefinition,
    starting_defensive_deck,
    starting_offensive_deck,
)
from src.engine.football_coaches import coaches_for_assignment
from src.engine.football_player_catalog import player_contribution_modifier


class FootballAIDifficulty(str, Enum):
    EASY = "easy"
    STANDARD = "standard"
    HARD = "hard"


# Small additive power offsets applied after generating each player's base power.
EASY_POWER_ADJUSTMENT = -0.5
STANDARD_POWER_ADJUSTMENT = 0.0
HARD_POWER_ADJUSTMENT = 0.5

AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY = 0.5
LATE_GAME_SECONDS = 120
# The end-of-half field goal: on 3rd down with this little time left in the
# half (or overtime period), from this distance or shorter.
AI_EARLY_FIELD_GOAL_SECONDS = 20
AI_EARLY_FIELD_GOAL_MAX_DISTANCE = 50.0

# Draft weights for one offered player (two specialists and a basic player).
DRAFT_BASE_WEIGHT = 1.0
DRAFT_BASIC_WEIGHT = 0.6
DRAFT_PARTNER_WEIGHT = 1.5  # the candidate is the partner of an already-drafted player
DRAFT_MUTUAL_WEIGHT = 0.5  # ...and that player is the candidate's own partner too
DRAFT_DECK_FIT_WEIGHT = 1.0  # the perk's families are among the coach's three best
# Read Keys: Standard's bonus per revealed rival card a scheme counters.
READ_KEYS_COUNTER_BONUS = 1.2

class FootballAI:
    """One local AI identity with a persistent, explicitly seeded random stream.

    Generate a roster once per AI instance before asking for Easy choices if
    identical action sequences across instances are required. The stream is
    never shared with or re-seeded from a match simulator.
    """

    def __init__(
        self,
        team_side: FootballTeamSide,
        difficulty: FootballAIDifficulty,
        seed: int,
        team_name: str = "Local AI",
    ) -> None:
        if not isinstance(team_side, FootballTeamSide):
            raise ValueError("AI team side must be a FootballTeamSide.")
        if not isinstance(difficulty, FootballAIDifficulty):
            raise ValueError("AI difficulty must be a FootballAIDifficulty.")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("AI seed must be an integer.")
        if not isinstance(team_name, str) or not team_name.strip():
            raise ValueError("AI team name must be a non-empty string.")

        self.team_side = team_side
        self.difficulty = difficulty
        self.seed = seed
        self.team_name = team_name
        self._rng = random.Random(seed)

    def to_save_data(self) -> dict[str, Any]:
        """Identity plus the exact state of the AI's persistent random stream."""
        return {
            "team_side": self.team_side.value,
            "difficulty": self.difficulty.value,
            "seed": self.seed,
            "team_name": self.team_name,
            "rng": rng_to_data(self._rng),
        }

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballAI":
        what = "AI"
        ai = build("AI", lambda: cls(
            enum_value(FootballTeamSide, required(data, "team_side", str, what), "team"),
            enum_value(
                FootballAIDifficulty, required(data, "difficulty", str, what), "difficulty"
            ),
            required(data, "seed", int, what),
            required(data, "team_name", str, what),
        ))
        ai._rng = rng_from_data(required(data, "rng", list, what), "AI RNG")
        return ai

    def generate_opponent_roster(
        self, *, team_name: str | None = None, power_bonus: float = 0.0,
        transfers: tuple[FootballTransferPick, ...] = (),
    ) -> FootballRoster:
        """Create a catalog-based roster with the existing difficulty offset.

        Easy, Standard, and Hard apply named offsets of -0.5, 0, and +0.5.
        A playoff opponent passes its bracket ``team_name`` and a ``power_bonus``
        added to every player's power. ``transfers`` (unused until AI shopping,
        Project plan step 6) replaces each listed position's drafted player with a
        Transfer rolled on the AI's own RNG after the whole draft, so an empty
        tuple leaves the roster and the RNG stream unchanged.
        """
        if not isinstance(transfers, tuple) or any(
            not isinstance(pick, FootballTransferPick) for pick in transfers
        ) or len({pick.position for pick in transfers}) != len(transfers):
            raise ValueError("Transfers must be FootballTransferPicks, one per position.")
        if team_name is not None and (not isinstance(team_name, str) or not team_name.strip()):
            raise ValueError("Opponent team name must be a non-empty string.")
        name = team_name if team_name is not None else self.team_name
        power_adjustment = {
            FootballAIDifficulty.EASY: EASY_POWER_ADJUSTMENT,
            FootballAIDifficulty.STANDARD: STANDARD_POWER_ADJUSTMENT,
            FootballAIDifficulty.HARD: HARD_POWER_ADJUSTMENT,
        }[self.difficulty] + power_bonus
        coach_pair = self._rng.choice(COACH_PAIR_OFFERS)
        players = {}
        drafted: list[FootballPlayerType] = []
        for position in FootballPosition:
            offer = player_type_offer(position, self._rng)
            weights = [draft_weight(item, drafted, coach_pair) for item in offer]
            selected_type = self._rng.choices(offer, weights)[0]
            drafted.append(selected_type)
            # The drafted prospect rolls its spread from the AI's own seeded RNG.
            players[position] = roll_prospect(
                selected_type, self._rng,
                name=f"{name} {selected_type.name}",
                power_adjustment=power_adjustment,
            )
        for pick in transfers:
            player = transfer_player(
                pick.position, pick.tier, pick.type_id,
                roll_transfer_stats(pick.position, pick.tier, self._rng),
                power_adjustment=power_adjustment,
            )
            players[pick.position] = replace(player, name=f"{name} {player.name}")
        return FootballRoster(
            team_name=name,
            players=players,
            coach=FootballCoach(
                f"{coach_pair.offense.name} / {coach_pair.defense.name}"
            ),
            special_teams=FootballSpecialTeams(f"{name} Special Teams"),
            coach_assignment=coach_pair.assignment,
        )

    def generate_opponent_decks(
        self, game_number: int, roster: FootballRoster, *, bonus_cards: int = 0,
    ) -> tuple[tuple[FootballCardCopy, ...], tuple[FootballCardCopy, ...]]:
        """Return deterministic run decks using an RNG separate from AI decisions.

        ``bonus_cards`` (playoff rounds) adds that many extra cards per deck
        beyond the difficulty's cap.
        """
        if isinstance(bonus_cards, bool) or not isinstance(bonus_cards, int) or bonus_cards < 0:
            raise ValueError("Bonus card count must be a non-negative integer.")
        if isinstance(game_number, bool) or not isinstance(game_number, int) or game_number < 1:
            raise ValueError("AI deck game number must be a positive integer.")
        if not isinstance(roster, FootballRoster):
            raise ValueError("AI deck generation requires a FootballRoster.")
        rng = random.Random(self.seed ^ (game_number * 0x9E3779B1))
        extra_count = min(
            {
                FootballAIDifficulty.EASY: 2,
                FootballAIDifficulty.STANDARD: 3,
                FootballAIDifficulty.HARD: 4,
            }[self.difficulty],
            1 + (game_number - 1) // 3,
        ) + bonus_cards
        offense, defense = coaches_for_assignment(roster.coach_assignment)
        offense_cards = list(starting_offensive_deck(f"ai:{game_number}"))
        defense_cards = list(starting_defensive_deck(f"ai:{game_number}"))

        def weighted_choice(
            definitions: (
                tuple[FootballPlayDefinition, ...]
                | tuple[FootballSchemeDefinition, ...]
            ),
            *,
            is_offense: bool,
        ) -> FootballPlayDefinition | FootballSchemeDefinition:
            by_family: dict[
                FootballCardFamily,
                list[FootballPlayDefinition | FootballSchemeDefinition],
            ] = {}
            for definition in definitions:
                by_family.setdefault(definition.family, []).append(definition)
            scored = []
            for family, family_cards in by_family.items():
                positions = family_cards[0].contributors
                players = tuple(roster.players[position] for position in positions)
                coach = offense if is_offense else defense
                strength = sum(
                    player.power
                    * player_contribution_modifier(
                        player,
                        players,
                        coach.position_modifiers[player.position]
                        if coach is not None
                        else 0.0,
                    )
                    for player in players
                )
                scored.append((strength, family))
            scored.sort(key=lambda item: item[0], reverse=True)
            pool_size = (
                len(scored)
                if self.difficulty is FootballAIDifficulty.EASY
                else min(5, len(scored))
                if self.difficulty is FootballAIDifficulty.STANDARD
                else min(3, len(scored))
            )
            family = rng.choice(scored[:pool_size])[1]
            return rng.choice(by_family[family])

        for index in range(extra_count):
            play = weighted_choice(
                tuple(OFFENSIVE_PLAY_CATALOG.values()),
                is_offense=True,
            )
            scheme = weighted_choice(
                tuple(DEFENSIVE_SCHEME_CATALOG.values()),
                is_offense=False,
            )
            offense_cards.append(
                FootballCardCopy(
                    f"ai:{game_number}:offense:purchased:{index + 1}",
                    play.card_id,
                )
            )
            defense_cards.append(
                FootballCardCopy(
                    f"ai:{game_number}:defense:purchased:{index + 1}",
                    scheme.card_id,
                )
            )
        return tuple(offense_cards), tuple(defense_cards)

    def choose_action(
        self, state: FootballMatchState
    ) -> (
        DefensiveSchemeAction
        | OffensivePlayAction
        | FootballFourthDownAction
        | FootballConversionAction
    ):
        """Select an action for this AI without changing the supplied match state."""
        if not isinstance(state, FootballMatchState):
            raise ValueError("AI action selection requires a FootballMatchState.")
        if (
            state.status is not FootballMatchStatus.IN_PROGRESS
            or (
                state.game_clock_seconds == 0
                and state.awaited_action is not FootballAwaitedAction.CONVERSION
            )
        ):
            raise ValueError("AI cannot act after the match or period clock has ended.")

        awaited_action = state.awaited_action
        if awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
            if state.possession is self.team_side:
                raise ValueError("AI cannot choose a defensive scheme while on offense.")
            schemes = self._hand_schemes(state)
            if not schemes:
                return DefensiveSchemeAction.RB_RUN
            if self.difficulty is FootballAIDifficulty.EASY:
                return self._rng.choice(schemes)
            return self._choose_defensive_scheme(state, schemes)

        if awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY:
            if state.possession is not self.team_side:
                raise ValueError("AI cannot choose an offensive play while on defense.")
            if self.wants_early_field_goal(state):
                return FootballFourthDownAction.FIELD_GOAL
            plays = self._hand_plays(state)
            if not plays:
                return OffensivePlayAction.RB_RUN
            if self.difficulty is FootballAIDifficulty.EASY:
                return self._rng.choice(plays)
            return self._choose_offensive_play(state, plays)

        if awaited_action is FootballAwaitedAction.FOURTH_DOWN_DECISION:
            if state.possession is not self.team_side:
                raise ValueError("AI cannot make a fourth-down decision while on defense.")
            if state.down != 4:
                raise ValueError("A fourth-down decision must be awaited on fourth down.")
            if self.difficulty is FootballAIDifficulty.EASY:
                actions = [FootballFourthDownAction.GO_FOR_IT, FootballFourthDownAction.PUNT]
                distance = field_goal_distance_for_position(
                    state.offense_field_position
                )
                if (
                    field_goal_success_probability_for_team(
                        state, self.team_side, distance
                    )
                    >= AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY
                ):
                    actions.append(FootballFourthDownAction.FIELD_GOAL)
                return self._rng.choice(actions)
            return self._choose_fourth_down(state)

        if awaited_action is FootballAwaitedAction.CONVERSION:
            if state.possession is not self.team_side:
                raise ValueError("AI cannot choose a conversion for the other team.")
            margin = self._score_margin(state)
            if state.period >= 2 and margin in (-2, -1):
                return FootballConversionAction.TWO_POINT
            if self._keep_read_play(state) is not None:
                # Keep Read makes a Play-Action try nearly certain: two beats one.
                return FootballConversionAction.TWO_POINT
            return FootballConversionAction.EXTRA_POINT

        raise ValueError(f"AI cannot act while awaiting {awaited_action!r}.")

    def wants_early_field_goal(self, state: FootballMatchState) -> bool:
        """The only early kick the AI makes (every difficulty, no random draws):
        a 3rd-down field goal of 50 yards or less with 20 seconds or less left in
        the half or overtime period, unless three points would still leave it
        losing by more than 3 at the end of regulation. It never punts early."""
        if (
            state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
            or state.possession is not self.team_side
            or state.down != 3
            or not 0 < state.game_clock_seconds <= AI_EARLY_FIELD_GOAL_SECONDS
            or field_goal_distance_for_position(state.offense_field_position)
            > AI_EARLY_FIELD_GOAL_MAX_DISTANCE
        ):
            return False
        return not (state.period == 2 and self._score_margin(state) + 3 < -3)

    def choose_green_dog(self, state: FootballMatchState) -> str | None:
        """Green Dog (L6): swap to the best hand scheme when it outscores the active one.

        Every difficulty uses the same estimate-based rule; the answer is a
        scheme card copy id from this AI's defensive hand, or None to decline.
        """
        if (
            state.awaited_action is not FootballAwaitedAction.GREEN_DOG_DECISION
            or state.possession is self.team_side
        ):
            raise ValueError("AI can answer Green Dog only for its own defense.")
        active = state.current_drive_defensive_scheme
        deck = self._deck_for_state(state, offensive=False)
        if active is None or not deck.hand:
            return None
        offense = self._roster_for_side(state, self._opponent(self.team_side))
        defense = self._roster_for_side(state, self.team_side)

        def score(scheme: DefensiveSchemeAction) -> float:
            return self._hard_defensive_scheme_score(state, scheme, offense, defense)

        best = max(
            deck.hand,
            key=lambda card: (score(DEFENSIVE_SCHEME_CATALOG[card.card_id].action), -deck.hand.index(card)),
        )
        if score(DEFENSIVE_SCHEME_CATALOG[best.card_id].action) > score(active) + 1e-9:
            return best.copy_id
        return None

    def _keep_read_play(self, state: FootballMatchState) -> str | None:
        """A Toss Run card copy when this AI's unused Keep Read covers the try."""
        if (
            state.awaited_action is not FootballAwaitedAction.CONVERSION
            or FootballPlayerPerkKind.KEEP_READ not in team_perks(state, self.team_side)
            or perk_history(state).used(FootballPlayerPerkKind.KEEP_READ, self.team_side, "half")
        ):
            return None
        deck = self._deck_for_state(state, offensive=True)
        return next(
            (
                card.copy_id for card in deck.hand
                if card.card_id in OFFENSIVE_PLAY_CATALOG
                and OFFENSIVE_PLAY_CATALOG[card.card_id].family is FootballCardFamily.TOSS_RUN
            ),
            None,
        )

    def revealed_rival_plays(
        self, state: FootballMatchState
    ) -> tuple[OffensivePlayAction, ...] | None:
        """Read Keys (L4): the rival's offensive hand while this AI picks a scheme."""
        if FootballPlayerPerkKind.READ_KEYS not in team_perks(state, self.team_side):
            return None
        rival = self._opponent(self.team_side)
        deck = getattr(state, f"{rival.value}_offense_deck")
        if not isinstance(deck, FootballDeckState):
            return None
        return tuple(
            OFFENSIVE_PLAY_CATALOG[card.card_id].action
            for card in deck.hand
            if card.card_id in OFFENSIVE_PLAY_CATALOG
        )

    def _hand_plays(self, state: FootballMatchState) -> tuple[OffensivePlayAction, ...]:
        deck = self._deck_for_state(state, offensive=True)
        return tuple(OFFENSIVE_PLAY_CATALOG[card.card_id].action for card in deck.hand)

    def _hand_schemes(self, state: FootballMatchState) -> tuple[DefensiveSchemeAction, ...]:
        deck = self._deck_for_state(state, offensive=False)
        return tuple(DEFENSIVE_SCHEME_CATALOG[card.card_id].action for card in deck.hand)

    def choose_conversion_card(self, state: FootballMatchState) -> str | None:
        if (
            state.awaited_action is not FootballAwaitedAction.CONVERSION
            or state.conversion_team is not self.team_side
            or state.possession is not self.team_side
        ):
            raise ValueError("AI can choose a card only for its own conversion.")
        deck = self._deck_for_state(state, offensive=True)
        if not deck.hand:
            return None
        keep_read = self._keep_read_play(state)
        if keep_read is not None:
            return keep_read
        plays = tuple(OFFENSIVE_PLAY_CATALOG[card.card_id].action for card in deck.hand)
        play = (
            self._rng.choice(plays)
            if self.difficulty is FootballAIDifficulty.EASY
            else self._choose_offensive_play(state, plays)
        )
        return next(
            card.copy_id
            for card in deck.hand
            if OFFENSIVE_PLAY_CATALOG[card.card_id].action is play
        )

    def _deck_for_state(
        self, state: FootballMatchState, *, offensive: bool
    ) -> FootballDeckState:
        group = "offense" if offensive else "defense"
        deck = getattr(state, f"{self.team_side.value}_{group}_deck")
        if not isinstance(deck, FootballDeckState):
            raise ValueError("AI requires initialized match decks.")
        return deck

    def _choose_offensive_play(
        self,
        state: FootballMatchState,
        plays: tuple[OffensivePlayAction, ...],
    ) -> OffensivePlayAction:
        if self.difficulty is FootballAIDifficulty.HARD:
            return max(
                plays,
                key=lambda play: self._hard_play_score(state, play),
            )
        return max(
            plays,
            key=lambda play: self._situational_play_score(state, play)
            + self._perk_play_bonus(state, play),
        )

    def _perk_play_bonus(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """Standard's nudge toward plays its own perks improve (Hard sees them in the estimate).

        Blind like every AI offensive choice: only perks that fire whatever the
        rival's secret defense call is count.
        """
        if not team_perks(state, self.team_side):
            return 0.0
        estimate = calculate_blind_play_estimate(
            state, play, offense_side=self.team_side,
            is_conversion=state.awaited_action is FootballAwaitedAction.CONVERSION,
        )
        return 0.3 * sum(
            activation.team is self.team_side and not activation.applied
            for activation in estimate.player_perks
        )

    def _situational_play_score(
        self, state: FootballMatchState, play: OffensivePlayAction
    ) -> float:
        F = FootballCardFamily
        family = OFFENSIVE_PLAY_CATALOG[play.value].family
        scores = {
            F.INSIDE_RUN: 0.9,
            F.TOSS_RUN: 0.7,
            F.OPTION: 0.4,
            F.SCREEN_PASS: 0.7,
            F.PA_PASS: 0.5,
            F.DEEP_PASS: 0.2,
        }
        if state.yards_to_go >= 8:
            scores[F.PA_PASS] += 1.2
            scores[F.DEEP_PASS] += 1.2
            scores[F.OPTION] += 0.3
            scores[F.INSIDE_RUN] -= 0.8
            scores[F.TOSS_RUN] -= 0.4
        elif state.yards_to_go <= 2:
            scores[F.INSIDE_RUN] += 1.0
            scores[F.OPTION] += 0.8
            scores[F.TOSS_RUN] += 0.3
            scores[F.DEEP_PASS] -= 1.0

        if state.down >= 3 and state.yards_to_go >= 6:
            scores[F.PA_PASS] += 0.8
            scores[F.DEEP_PASS] += 0.8
        if 100.0 - state.offense_field_position <= 10:
            scores[F.INSIDE_RUN] += 0.8
            scores[F.OPTION] += 0.6
            scores[F.SCREEN_PASS] += 0.3
            scores[F.DEEP_PASS] -= 0.8

        score_margin = self._score_margin(state)
        if self._is_late_game(state) and score_margin < 0:
            scores[F.DEEP_PASS] += 1.8
            scores[F.PA_PASS] += 1.0
        elif self._is_late_game(state) and score_margin > 0:
            scores[F.INSIDE_RUN] += 1.0
            scores[F.TOSS_RUN] += 0.6
            scores[F.DEEP_PASS] -= 0.8
        return scores[family]

    def _hard_play_score(
        self, state: FootballMatchState, play: OffensivePlayAction
    ) -> float:
        # The rival's defense call is secret: score against its whole owned deck.
        estimate = calculate_blind_play_estimate(
            state,
            play,
            offense_side=self.team_side,
            is_conversion=(
                state.awaited_action is FootballAwaitedAction.CONVERSION
            ),
        )
        clock_value = 0.0
        if (
            state.awaited_action is not FootballAwaitedAction.CONVERSION
            and self._is_late_game(state)
        ):
            margin = self._score_margin(state)
            if margin:
                duration = OFFENSIVE_PLAY_CATALOG[play.value].clock_seconds
                clock_value = 0.03 * duration * (1 if margin > 0 else -1)
        probability = estimate.first_down_probability(state.yards_to_go)
        return (
            self._situational_play_score(state, play)
            + 1.2 * estimate.expected_yards
            + 8.0 * probability
            - 12.0 * estimate.turnover_probability
            + clock_value
        )

    def _choose_defensive_scheme(
        self,
        state: FootballMatchState,
        schemes: tuple[DefensiveSchemeAction, ...],
    ) -> DefensiveSchemeAction:
        if self.difficulty is FootballAIDifficulty.STANDARD:
            revealed = self.revealed_rival_plays(state) or ()

            def standard_score(scheme: DefensiveSchemeAction) -> float:
                _, counters = matchup_for_scheme(scheme)
                read = READ_KEYS_COUNTER_BONUS * sum(play in counters for play in revealed)
                return self._likely_offensive_play_score(state, scheme) + read

            return max(schemes, key=standard_score)

        offense = self._roster_for_side(state, self._opponent(self.team_side))
        defense = self._roster_for_side(state, self.team_side)
        return max(
            schemes,
            key=lambda scheme: self._hard_defensive_scheme_score(
                state, scheme, offense, defense
            ),
        )

    def _likely_offensive_play_score(
        self, state: FootballMatchState, scheme: DefensiveSchemeAction
    ) -> float:
        F = FootballCardFamily
        family = DEFENSIVE_SCHEME_FAMILIES[scheme]
        short_yardage = (F.INSIDE_RUN, F.OPTION)
        long_yardage = (F.PA_PASS, F.DEEP_PASS)
        score = 1.0
        if state.yards_to_go <= 2:
            score += 1.8 if family in short_yardage else 0.0
        elif state.yards_to_go >= 8:
            score += 1.5 if family in long_yardage else 0.0
        if state.down >= 3 and state.yards_to_go >= 6:
            score += 1.2 if family in long_yardage else 0.0
        if 100.0 - state.offense_field_position <= 10:
            score += 1.0 if family in short_yardage else 0.0
        return score

    def _hard_defensive_scheme_score(
        self,
        state: FootballMatchState,
        scheme: DefensiveSchemeAction,
        offense: FootballRoster,
        defense: FootballRoster,
    ) -> float:
        _, counters = matchup_for_scheme(scheme)
        revealed = (
            self.revealed_rival_plays(state)
            if self.difficulty is FootballAIDifficulty.HARD
            else None
        )
        if revealed:
            # Read Keys: assume the rival calls its best revealed card into this scheme.
            def rival_value(play: OffensivePlayAction) -> float:
                estimate = calculate_match_play_estimate(
                    state, play, scheme=scheme, offense_side=self._opponent(self.team_side),
                )
                return (
                    1.2 * estimate.expected_yards
                    + 8.0 * estimate.first_down_probability(state.yards_to_go)
                    - 12.0 * estimate.turnover_probability
                )

            return self._likely_offensive_play_score(state, scheme) - max(
                rival_value(play) for play in revealed
            )
        if not counters:
            return self._likely_offensive_play_score(state, scheme)
        play = max(
            counters,
            key=lambda action: (
                self._situational_play_score(state, action),
                action.value,
            ),
        )
        estimate = calculate_match_play_estimate(
            state,
            play,
            scheme=scheme,
            offense_side=self._opponent(self.team_side),
        )
        return (
            self._likely_offensive_play_score(state, scheme)
            - 1.2 * estimate.expected_yards
            - 8.0 * estimate.first_down_probability(state.yards_to_go)
            + 12.0 * estimate.turnover_probability
        )

    def _choose_fourth_down(
        self, state: FootballMatchState
    ) -> FootballFourthDownAction:
        field_goal_distance = field_goal_distance_for_position(
            state.offense_field_position
        )
        field_goal_is_reliable = (
            field_goal_success_probability_for_team(
                state, self.team_side, field_goal_distance
            )
            >= AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY
        )
        score_margin = self._score_margin(state)
        late = self._is_late_game(state)

        if late and score_margin < 0:
            if score_margin >= -3 and field_goal_is_reliable:
                return FootballFourthDownAction.FIELD_GOAL
            return FootballFourthDownAction.GO_FOR_IT
        if state.yards_to_go <= 2:
            return FootballFourthDownAction.GO_FOR_IT
        if (
            field_goal_is_reliable
            and state.yards_to_go >= 3
            and score_margin <= 3
        ):
            return FootballFourthDownAction.FIELD_GOAL
        if state.offense_field_position < 55.0:
            return FootballFourthDownAction.PUNT
        return FootballFourthDownAction.GO_FOR_IT

    @staticmethod
    def _roster_for_side(
        state: FootballMatchState, side: FootballTeamSide
    ) -> FootballRoster:
        return state.team_a if side is FootballTeamSide.TEAM_A else state.team_b

    @staticmethod
    def _opponent(side: FootballTeamSide) -> FootballTeamSide:
        return (
            FootballTeamSide.TEAM_B
            if side is FootballTeamSide.TEAM_A
            else FootballTeamSide.TEAM_A
        )

    def _score_margin(self, state: FootballMatchState) -> int:
        if self.team_side is FootballTeamSide.TEAM_A:
            return state.team_a_score - state.team_b_score
        return state.team_b_score - state.team_a_score

    @staticmethod
    def _is_late_game(state: FootballMatchState) -> bool:
        return state.period >= 3 or (
            state.period == 2 and state.game_clock_seconds <= LATE_GAME_SECONDS
        )


def _perk_families(player_type: FootballPlayerType) -> frozenset[FootballCardFamily]:
    """The families where a specialist's perk can matter.

    Partner-required perks need the pair's own family; the rest work in every
    family the player contributes to.
    """
    perk = player_type.perk
    if perk is None:
        return frozenset()
    offense = player_type.position in (
        FootballPosition.QB, FootballPosition.RB, FootballPosition.WR, FootballPosition.O_LINE,
    )
    families = []
    for family in FootballCardFamily:
        contributors = (
            FOOTBALL_PLAY_MATCHUPS[family][0] if offense else FOOTBALL_SCHEME_MATCHUPS[family][0]
        )
        if player_type.position not in contributors:
            continue
        if perk.partner_required and player_type.partner_position not in contributors:
            continue
        families.append(family)
    return frozenset(families)


def _coach_families(pair: FootballCoachPair, offense: bool) -> frozenset[FootballCardFamily]:
    """The three families whose contributors this coach pair boosts most (deck tilt)."""
    coach = pair.offense if offense else pair.defense
    scored = []
    for index, family in enumerate(FootballCardFamily):
        contributors = (
            FOOTBALL_PLAY_MATCHUPS[family][0] if offense else FOOTBALL_SCHEME_MATCHUPS[family][0]
        )
        scored.append((sum(coach.position_modifiers[position] for position in contributors), -index, family))
    scored.sort(reverse=True)
    return frozenset(family for _, _, family in scored[:3])


def draft_weight(
    candidate: FootballPlayerType,
    drafted: list[FootballPlayerType],
    coach_pair: FootballCoachPair,
) -> float:
    """How much the AI likes one offered player, given its picks so far.

    It favors partners of players it already drafted (more when the link is
    mutual) and perks that fit the families its coach pair tilts its deck
    toward. The pick itself is a seeded weighted choice, so drafts still vary.
    """
    if candidate.partner_position is None:
        return DRAFT_BASIC_WEIGHT
    weight = DRAFT_BASE_WEIGHT
    for player in drafted:
        if player.partner_position is candidate.position:
            weight += DRAFT_PARTNER_WEIGHT
            if candidate.partner_position is player.position:
                weight += DRAFT_MUTUAL_WEIGHT
            break
    offense = candidate.position in (
        FootballPosition.QB, FootballPosition.RB, FootballPosition.WR, FootballPosition.O_LINE,
    )
    if _perk_families(candidate) & _coach_families(coach_pair, offense):
        weight += DRAFT_DECK_FIT_WEIGHT
    return weight
