"""AI offense: play calls, two-point cards, and bonus-card timing."""

from __future__ import annotations

from src.engine.football import FootballDeckState, FootballMatchState
from src.engine.football_ai_settings import (
    AI_BONUS_CARD_MIN_SECONDS,
    AI_BONUS_HOLD_UNTIL_SECONDS,
    AI_DISCARD_ACTIONS,
    AI_OFFENSIVE_DRAW_ACTIONS,
    AI_OFFENSIVE_DRAW_FIELD_POSITION,
    BARS_PER_YARD,
    DRAWS_BARS,
    FOLLOW_UP_WEIGHT,
    FREE_SNAP_BARS,
    PERK_PLAY_BARS,
    CLOCK_KIND_BARS,
    EASY_PLAY_NOISE_BARS,
    RIGHT_KIND_BARS,
    SECOND_DOWN_LONG,
    THIRD_DOWN_LONG,
    THIRD_DOWN_SHORT,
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
from src.engine.football_coach_effects import (
    coach_upgrades,
    main_lead_power,
    main_leads,
    offense_strategy_yards,
)
from src.engine.football_coaches import OFFENSIVE_POSITIONS, FootballCoachKind
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    BONUS_CARD_TEAM_BARS,
    OFFENSIVE_PLAY_CATALOG,
)
from src.engine.football_enums import (
    SAFE_FAMILIES,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCardEffect,
    FootballMatchStatus,
    OffensivePlayAction,
)
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
)
from src.engine.football_fatigue import FULL_BARS, is_tired, run_it_back_sides, team_energy
from src.engine.football_perk_context import YARD_PERKS, offense_perk_effects
from src.engine.football_head_coaches import head_coaches, offense_coach_yards
from src.engine.football_rules import POWER_YARDAGE_MULTIPLIER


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
        return self._own_copy(state, self._choose_offensive_play(state, plays)).copy_id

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
          lasts only that drive): 3rd down or inside the rival's 40, or right away with a Big
          Hand head coach, whose team wants the choice all drive.
        * Defensive Draw (and a Defensive Draw & Discard with nothing to discard)
          waits until its own defense hand is short (a lost call to replace).
        * Any held Draw is spent once ``AI_BONUS_HOLD_UNTIL_SECONDS`` or less
          remain in the half, and always in overtime: unused, it is wasted.
        * An energy card (Breather, Water Break, Second Wind) goes when the bars
          it would actually restore to its four offensive players (each player's
          min(card bars, 4 - bars), the +1 every bonus card gives included) are at
          least its own bars + 1, or, once the late-half spend window opens, when
          any offensive player is below four bars, or, with a Star Player head coach, when
          the player its deck leans on is tired; never at a drive's first snap.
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
        coach = head_coaches(state, self.team_side)[0]
        offense_moment = (
            state.down >= 3
            or coach is not None and coach.kind is FootballCoachKind.BIG_HAND  # a choice all drive
            or state.offense_field_position >= AI_OFFENSIVE_DRAW_FIELD_POSITION
        )
        defense_short = len(own_defense.hand) < 2
        energy = team_energy(state, self.team_side)
        tired = any(energy[position] < FULL_BARS for position in OFFENSIVE_POSITIONS)
        star_tired = coach is not None and coach.kind is FootballCoachKind.STAR_PLAYER and any(
            is_tired(energy[position]) for position in main_leads(deck.owned)
        )
        first_snap = snap_situation(state, self.team_side).drive_snap == 1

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
                if restores >= own + 1 or star_tired or (spend_now and tired):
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
        """The best-scoring card for the down and distance, rested leads, and card
        effects. Easy adds a random amount to every score. Always blind: nothing here
        reads the rival's defense call."""
        if self.difficulty is FootballAIDifficulty.HARD:
            return max(plays, key=lambda play: self._hard_play_score(state, play))
        noise = EASY_PLAY_NOISE_BARS if self.difficulty is FootballAIDifficulty.EASY else 0.0
        return max(plays, key=lambda play: self._sensible_play_score(state, play) + (
            self._rng.uniform(0.0, noise) if noise else 0.0
        ))

    def _own_copy(self, state: FootballMatchState, play: OffensivePlayAction):
        """The hand copy the AI would play for ``play``: the one the engine picks."""
        return hand_play_copy(state, play, self.team_side)

    def _sensible_play_score(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """Easy and Standard's score for a card, in bars of energy: its lead's bars, the
        right kind of play for the snap, and its effect, upgrades, and perks."""
        lead = OFFENSIVE_PLAY_CATALOG[play.value].lead
        power = copy_upgrade_power(self._own_copy(state, play), offensive=True)
        return (
            team_energy(state, self.team_side)[lead]
            + self._situational_play_score(state, play)
            + BARS_PER_YARD * (self._card_effect_yards(state, play) + POWER_YARDAGE_MULTIPLIER * power)
            + self._perk_play_bonus(state, play)
        )

    def _card_effect_yards(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """The yards a special play's effect adds to (or takes from) the blind estimate
        this snap, plus the late-game value of a two-minute play's saved seconds. Hard
        sees the effect in its estimate."""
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
        return gain

    def _perk_play_bonus(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """Easy and Standard's nudge toward plays whose lead's perk or whose head coach would
        work now (Hard sees both in the estimate). It reads only this AI's own team and
        public facts."""
        if state.awaited_action is FootballAwaitedAction.CONVERSION:
            return 0.0
        return BARS_PER_YARD * (
            offense_coach_yards(state, self.team_side, play) + self._strategy_coach_yards(state, play)
            + self._follow_up_yards(state, play)
        ) + self._free_play_bars(state, play) + sum(
            max(PERK_PLAY_BARS, BARS_PER_YARD * effect.value if effect.kind in YARD_PERKS else 0.0)
            for effect in offense_perk_effects(state, self.team_side, play)
        )

    def _follow_up_yards(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """What ``play`` sets up for a Same Play or Star Player head coach: the yards it pays when
        the next snap runs the same play, or uses the same leader, times how likely that is. A
        card for it already in hand makes it likely; otherwise it is the deck's share."""
        coach = head_coaches(state, self.team_side)[0]
        if coach is None or coach.kind not in (FootballCoachKind.SAME_PLAY, FootballCoachKind.STAR_PLAYER):
            return 0.0
        same_play = coach.kind is FootballCoachKind.SAME_PLAY
        chosen, deck = OFFENSIVE_PLAY_CATALOG[play.value], self._deck_for_state(state, offensive=True)

        def follows(cards) -> list[bool]:
            plays = [OFFENSIVE_PLAY_CATALOG[card.card_id] for card in cards if card.card_id in OFFENSIVE_PLAY_CATALOG]
            return [(other.family is chosen.family) if same_play else (other.lead is chosen.lead) for other in plays]

        owned = follows(deck.owned)
        chance = 1.0 if sum(follows(deck.hand)) > 1 else sum(owned) / max(1, len(owned))
        return FOLLOW_UP_WEIGHT * chance * coach.value

    def _strategy_coach_yards(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """What this AI's own assistant coaches add to ``play`` now (plan step 29): yards, and
        Star Treatment's power as yards. Open Field and Bombs Away are left out: they help
        every run or every pass all game, and leaning on one kind for that only teaches the
        rival to stop it (measured: a run team lost more with Open Field than without)."""
        lead = OFFENSIVE_PLAY_CATALOG[play.value].lead
        return sum(
            offense_strategy_yards(effect.kind, effect.magnitude, state, play, self.team_side)
            for effect in coach_upgrades(state, self.team_side)
        ) + POWER_YARDAGE_MULTIPLIER * main_lead_power(state, self.team_side, lead)

    def _free_play_bars(self, state: FootballMatchState, play: OffensivePlayAction) -> float:
        """What a play is worth beyond its yards, in bars: Run It Back when it repeats the
        last one, and a Draws card's card."""
        definition = OFFENSIVE_PLAY_CATALOG[play.value]
        bars = DRAWS_BARS if definition.effect is FootballCardEffect.DRAWS else 0.0
        if self.team_side in run_it_back_sides(state):
            repeats = snap_situation(state, self.team_side).previous_family is definition.family
            bars += FREE_SNAP_BARS if repeats else 0.0
        return bars

    def _situational_play_score(
        self, state: FootballMatchState, play: OffensivePlayAction
    ) -> float:
        """What the snap asks for, in bars: a safe or a risky play by down and distance,
        and late in the game a play that saves or burns clock."""
        family = OFFENSIVE_PLAY_CATALOG[play.value].family
        if state.awaited_action is FootballAwaitedAction.CONVERSION:
            return RIGHT_KIND_BARS if family in SAFE_FAMILIES else 0.0
        wants_safe = state.down >= 3 and state.yards_to_go <= THIRD_DOWN_SHORT
        wants_risky = (
            (state.down >= 3 and state.yards_to_go >= THIRD_DOWN_LONG)
            or (state.down == 2 and state.yards_to_go >= SECOND_DOWN_LONG)
        )
        score = 0.0
        if wants_safe if family in SAFE_FAMILIES else wants_risky:
            score += RIGHT_KIND_BARS
        margin = self._score_margin(state)
        if self._is_late_game(state) and margin and family.is_run is (margin > 0):
            score += CLOCK_KIND_BARS
        return score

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
            POWER_YARDAGE_MULTIPLIER * NO_TIRE_POWER_EQUIVALENT if copy_no_tire(copy) else 0.0
        )
        if state.awaited_action is not FootballAwaitedAction.CONVERSION:
            no_tire_yards += self._free_play_bars(state, play) / BARS_PER_YARD + self._follow_up_yards(state, play)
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
