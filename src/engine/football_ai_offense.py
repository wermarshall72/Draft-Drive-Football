"""AI offense: play calls, two-point cards, and bonus-card timing."""

from __future__ import annotations

from src.engine.football import FootballDeckState, FootballMatchState
from src.engine.football_ai_settings import (
    AI_BONUS_CARD_MIN_SECONDS,
    AI_BONUS_HOLD_UNTIL_SECONDS,
    AI_DISCARD_ACTIONS,
    AI_OFFENSIVE_DRAW_ACTIONS,
    AI_OFFENSIVE_DRAW_FIELD_POSITION,
    FATIGUE_NUDGE_PER_BAR,
    STANDARD_FATIGUE_WEIGHT,
    STANDARD_CARD_EFFECT_WEIGHT,
    STANDARD_SETUP_WEIGHT,
    FootballAIDifficulty,
    energy_card_restores,
)
from src.engine.football_bonus_cards import bonus_card_required, playable_bonus_copy_ids
from src.engine.football_card_upgrades import (
    NO_TIRE_POWER_EQUIVALENT,
    copy_no_tire,
    copy_upgrade_power,
)
from src.engine.football_card_effects import hand_play_copy, play_reading, scaled_play_clock, snap_situation
from src.engine.football_coaches import OFFENSIVE_POSITIONS
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    BONUS_CARD_TEAM_BARS,
    OFFENSIVE_PLAY_CATALOG,
)
from src.engine.football_enums import (
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCardFamily,
    FootballMatchStatus,
    FootballPlayerPerkKind,
    OffensivePlayAction,
)
from src.engine.football_estimates import (
    blind_player_perks,
    calculate_blind_play_estimate,
    current_drive_events,
)
from src.engine.football_fatigue import FULL_BARS, team_energy
from src.engine.football_perk_context import team_perks
from src.engine.football_rules import POWER_YARDAGE_MULTIPLIER
from src.engine.football_setups import drive_snap_families, setup_effect


class AIOffenseMixin:
    """Offensive play, conversion-card, and bonus-card choices for ``FootballAI``."""

    def _hand_plays(self, state: FootballMatchState) -> tuple[OffensivePlayAction, ...]:
        deck = self._deck_for_state(state, offensive=True)
        return tuple(
            OFFENSIVE_PLAY_CATALOG[card.card_id].action
            for card in deck.hand if card.card_id in OFFENSIVE_PLAY_CATALOG
        )

    def choose_conversion_card(self, state: FootballMatchState) -> str | None:
        if (
            state.awaited_action is not FootballAwaitedAction.CONVERSION
            or state.conversion_team is not self.team_side
            or state.possession is not self.team_side
        ):
            raise ValueError("AI can choose a card only for its own conversion.")
        plays = self._hand_plays(state)
        if not plays:
            return None
        play = (
            self._rng.choice(plays)
            if self.difficulty is FootballAIDifficulty.EASY
            else self._choose_offensive_play(state, plays)
        )
        return self._own_copy(state, play).copy_id

    def choose_bonus_card(self, state: FootballMatchState) -> str | None:
        """A bonus card to play before this AI's offensive play, or None.

        Each bonus-card copy is once per half (a played copy is out until
        halftime), so the AI times each one.
        It plays at most one per snap, none with ``AI_BONUS_CARD_MIN_SECONDS`` or
        less left in the period, and none when trailing late in the game (it
        keeps the clock). For the bonus cards in its hand:

        * A discard card (Opponent Discard, either Draw & Discard) goes as early
          in the half as possible while the opponent holds a defense call: the
          lost call stays gone until halftime, so early lasts longest.
        * Offensive Draw (and an Offensive Draw & Discard with nothing to
          discard) waits for a moment that matters in a drive (its extra card
          lasts only that drive): 3rd down or inside the rival's 40.
        * Defensive Draw (and a Defensive Draw & Discard with nothing to discard)
          waits until its own defense hand is short (a lost call to replace).
        * Any held Draw is spent once ``AI_BONUS_HOLD_UNTIL_SECONDS`` or less
          remain in the half, and always in overtime: unused, it is wasted.
        * An energy card (Breather, Water Break, Second Wind) goes when the bars
          it would actually restore to its four offensive players (each player's
          min(card bars, 4 - bars), the +1 every bonus card gives included) are at
          least its own bars + 1, or, once the late-half spend window opens, when
          any offensive player is below four bars; never at a drive's first snap.
          The biggest card that qualifies goes first.

        Discards come first, then energy cards, then offensive, then defensive
        draws, among the copies it may play now (``playable_bonus_copy_ids``).
        Challenge stays a human-only card. No random draws, at every
        difficulty.

        A hand with no play card but a playable bonus card must play one (plan
        step 13; ``bonus_card_required``): every hold above is ignored (trailing
        late, the last 10 s, one per snap, a drive's first snap, the timing),
        and the same order picks the card. The end-of-half field goal still
        comes first: a kick plays no card.
        """
        if (
            state.status is not FootballMatchStatus.IN_PROGRESS
            or state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
            or state.possession is not self.team_side
            or self.wants_early_field_goal(state)
        ):
            return None
        if bonus_card_required(state, self.team_side):
            return self._forced_bonus_card(state)
        if (
            state.game_clock_seconds <= AI_BONUS_CARD_MIN_SECONDS
            or (self._is_late_game(state) and self._score_margin(state) < 0)
        ):
            return None
        last = state.match_events[-1] if state.match_events else None
        if (
            last is not None
            and isinstance(last.action, FootballBonusCardAction)
            and last.possession is self.team_side
        ):
            return None  # one bonus card per snap
        deck = self._deck_for_state(state, offensive=True)
        own_defense = self._deck_for_state(state, offensive=False)
        opponent_defense = getattr(state, f"{self._opponent(self.team_side).value}_defense_deck")
        can_discard = isinstance(opponent_defense, FootballDeckState) and bool(opponent_defense.hand)
        spend_now = state.period >= 3 or state.game_clock_seconds <= AI_BONUS_HOLD_UNTIL_SECONDS
        offense_moment = (
            state.down >= 3
            or state.offense_field_position >= AI_OFFENSIVE_DRAW_FIELD_POSITION
        )
        defense_short = len(own_defense.hand) < 2
        energy = team_energy(state, self.team_side)
        tired = any(energy[position] < FULL_BARS for position in OFFENSIVE_POSITIONS)
        first_snap = not drive_snap_families(current_drive_events(state, self.team_side))

        def priority(card) -> tuple[int, int] | None:
            definition = BONUS_CARD_CATALOG[card.card_id]
            action = definition.action
            if action is FootballBonusCardAction.CHALLENGE:
                return None
            if definition.offense_bars:
                if first_snap:
                    return None
                own = definition.offense_bars
                restores = energy_card_restores(energy, BONUS_CARD_TEAM_BARS + own)
                if restores >= own + 1 or (spend_now and tired):
                    return (1, -own)
                return None
            if action in AI_DISCARD_ACTIONS and can_discard:
                return (0, 0)
            if action in AI_OFFENSIVE_DRAW_ACTIONS:
                return (2, 0) if offense_moment or spend_now else None
            return (3, 0) if defense_short or spend_now else None

        playable = playable_bonus_copy_ids(state, self.team_side)
        ranked = [
            (rank, index, card)
            for index, card in enumerate(deck.hand)
            if card.copy_id in playable
            and (rank := priority(card)) is not None
        ]
        return min(ranked)[2].copy_id if ranked else None

    def _forced_bonus_card(self, state: FootballMatchState) -> str:
        """The bonus card to play when the hand holds no play (``choose_bonus_card``).

        Its usual order with no holds: a discard while the rival holds a defense
        call, then energy cards (biggest first), offensive draws, defensive
        draws, then any other playable copy.
        """
        playable = playable_bonus_copy_ids(state, self.team_side)
        deck = self._deck_for_state(state, offensive=True)
        opponent_defense = getattr(state, f"{self._opponent(self.team_side).value}_defense_deck")
        can_discard = isinstance(opponent_defense, FootballDeckState) and bool(opponent_defense.hand)

        def rank(card) -> tuple[int, int]:
            definition = BONUS_CARD_CATALOG[card.card_id]
            action = definition.action
            if action in AI_DISCARD_ACTIONS and can_discard:
                return (0, 0)
            if definition.offense_bars:
                return (1, -definition.offense_bars)
            if action in AI_OFFENSIVE_DRAW_ACTIONS:
                return (2, 0)
            if action in AI_DISCARD_ACTIONS or action is FootballBonusCardAction.DEFENSIVE_DRAW:
                return (3, 0)
            return (4, 0)

        ranked = [
            (rank(card), index, card)
            for index, card in enumerate(deck.hand)
            if card.copy_id in playable
        ]
        return min(ranked)[2].copy_id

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
            + self._perk_play_bonus(state, play)
            + self._setup_play_bonus(state, play)
            + self._fatigue_play_bonus(state, play)
            + self._card_effect_play_bonus(state, play)
            + self._upgrade_play_bonus(state, play),
        )

    def _own_copy(self, state: FootballMatchState, play: OffensivePlayAction):
        """The hand copy the AI would play for ``play``: the one the engine picks."""
        return hand_play_copy(state, play, self.team_side)

    def _upgrade_play_bonus(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """Easy and Standard's nudge for a copy with card upgrades (plan step 22G):
        the yards its players' extra power is worth this snap (a No-Tire copy's
        saved bars counted as power). Only the AI's own cards."""
        power = copy_upgrade_power(self._own_copy(state, play), offensive=True)
        return STANDARD_CARD_EFFECT_WEIGHT * 2 * POWER_YARDAGE_MULTIPLIER * power if power else 0.0

    def _card_effect_play_bonus(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """Easy and Standard's nudge for a plan step 22D play: the yards its effect
        adds to (or takes from) the blind estimate this snap, plus the late-game
        clock value of a two-minute play's saved seconds (Hard's clock term). Blind
        like every AI offensive choice; Hard sees the effect in its estimate."""
        definition = OFFENSIVE_PLAY_CATALOG[play.value]
        if definition.effect is None:
            return 0.0
        conversion = state.awaited_action is FootballAwaitedAction.CONVERSION
        gain = (
            calculate_blind_play_estimate(
                state, play, offense_side=self.team_side, is_conversion=conversion,
            ).expected_yards
            - calculate_blind_play_estimate(
                state, play, offense_side=self.team_side, is_conversion=conversion,
                card_effects=False,
            ).expected_yards
        )
        if not conversion and self._is_late_game(state):
            margin = self._score_margin(state)
            saved = definition.clock_seconds - scaled_play_clock(
                definition.clock_seconds, play_reading(play, snap_situation(state, self.team_side)),
            )
            if margin:
                gain += 0.03 * saved * (1 if margin < 0 else -1)
        return STANDARD_CARD_EFFECT_WEIGHT * gain

    def _fatigue_play_bonus(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """Standard's nudge away from a card whose most tired contributor lost bars."""
        energy = team_energy(state, self.team_side)
        lowest = min(energy[position] for position in OFFENSIVE_PLAY_CATALOG[play.value].contributors)
        return STANDARD_FATIGUE_WEIGHT * -FATIGUE_NUDGE_PER_BAR * (FULL_BARS - lowest)

    def _setup_play_bonus(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """Standard's nudge toward a play its previous snap set up (and away from a
        repeat), in yard-equivalents: yards, -8 per point of incompletion, +2 per
        extra breakaway multiple. No setups on a two-point try."""
        if state.awaited_action is FootballAwaitedAction.CONVERSION:
            return 0.0
        effect = setup_effect(current_drive_events(state, self.team_side), play)
        value = effect.yards - 8.0 * effect.incomplete + 2.0 * (effect.breakaway - 1.0)
        return STANDARD_SETUP_WEIGHT * value

    def _perk_play_bonus(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """Standard's nudge toward plays its own perks improve (Hard sees them in the estimate).

        Blind like every AI offensive choice: only perks that fire whatever the
        rival's secret defense call is count.
        """
        if not team_perks(state, self.team_side):
            return 0.0
        player_perks = blind_player_perks(
            state, play, offense_side=self.team_side,
            is_conversion=state.awaited_action is FootballAwaitedAction.CONVERSION,
        )
        # A perk that lowers power (Wakes Up Late in the 1st half) counts against.
        late = FootballPlayerPerkKind.WAKES_UP_LATE
        return 0.3 * sum(
            -1 if activation.kind is late and activation.value < 0 else 1
            for activation in player_perks
            if activation.team is self.team_side and not activation.applied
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
        # Its own copy's Power Upgrade is in the estimate (plan step 22G).
        copy = self._own_copy(state, play)
        estimate = calculate_blind_play_estimate(
            state,
            play,
            offense_side=self.team_side,
            is_conversion=(
                state.awaited_action is FootballAwaitedAction.CONVERSION
            ),
            offense_copy=copy,
        )
        no_tire_yards = (
            2 * POWER_YARDAGE_MULTIPLIER * NO_TIRE_POWER_EQUIVALENT if copy_no_tire(copy) else 0.0
        )
        clock_value = 0.0
        if (
            state.awaited_action is not FootballAwaitedAction.CONVERSION
            and self._is_late_game(state)
        ):
            margin = self._score_margin(state)
            if margin:
                # The card's clock after its effect (a two-minute play's half time).
                duration = scaled_play_clock(
                    OFFENSIVE_PLAY_CATALOG[play.value].clock_seconds,
                    play_reading(play, snap_situation(state, self.team_side)),
                )
                clock_value = 0.03 * duration * (1 if margin > 0 else -1)
        probability = estimate.first_down_probability(state.yards_to_go)
        return (
            self._situational_play_score(state, play)
            + 1.2 * estimate.expected_yards
            + 8.0 * probability
            - 12.0 * estimate.turnover_probability
            + 1.2 * no_tire_yards
            + clock_value
        )
