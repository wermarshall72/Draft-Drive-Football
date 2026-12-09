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
    FootballCoinTossAction,
    FootballDeckState,
    FootballConversionAction,
    FootballCoach,
    FootballFourthDownAction,
    FootballMatchState,
    FootballMatchStatus,
    FootballPlayerPerkKind,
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
    PASS_FAMILIES,
)
from src.engine.football_coaches import COACH_PAIR_OFFERS, FootballCoachPair
from src.engine.football_perk_context import perk_history, team_perks
from src.engine.football_player_catalog import (
    FootballPlayerType,
    player_type_offer,
    roll_prospect,
)
from src.engine.football_coaches import OFFENSIVE_POSITIONS
from src.engine.football_fatigue import FULL_BARS, team_energy
from src.engine.football_habits import blend_guess, habit_shares, recent_families
from src.engine.football_setups import drive_snap_families, set_up_families, setup_effect
from src.engine.football_simulator import (
    adjusted_offensive_play_clock_seconds,
    bonus_card_required,
    calculate_blind_play_estimate,
    calculate_match_play_estimate,
    current_drive_events,
    defense_reset_allowed,
    field_goal_distance_for_position,
    field_goal_success_probability_for_team,
    overtime_possession_number,
    playable_bonus_copy_ids,
    run_clock,
)
from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    BONUS_CARD_CATALOG,
    BONUS_CARD_TEAM_BARS,
    OFFENSIVE_PLAY_CATALOG,
)
from src.engine.football import FootballBonusCardAction


class FootballAIDifficulty(str, Enum):
    EASY = "easy"
    STANDARD = "standard"
    HARD = "hard"


# How strongly a defense leans on the offense's last 6 calls rather than the
# situation (docs/strategy-proposal.md §2.2): Easy barely, Hard strongly.
HABIT_WEIGHTS = {
    FootballAIDifficulty.EASY: 0.25,
    FootballAIDifficulty.STANDARD: 0.60,
    FootballAIDifficulty.HARD: 0.90,
}
# Easy picks at random, weighted by its guess plus this floor.
EASY_GUESS_FLOOR = 0.15
# Hard's defense knows the setup chains: this much guess goes to the families the
# offense's previous snap sets up (docs/strategy-proposal.md §2.2, §5).
HARD_CHAIN_GUESS = 0.15
# Standard's offense nudges its play score toward set-up plays (and away from
# repeats) by this much per yard-equivalent of setup (Hard sees it in its estimate).
STANDARD_SETUP_WEIGHT = 0.35
# Standard's offense steers away from a card whose most tired contributor has lost
# bars: 0.35 x (-3 x bars lost) (docs/card-energy-redesign-proposal.md §2.3).
STANDARD_FATIGUE_WEIGHT = 0.35
FATIGUE_NUDGE_PER_BAR = 3.0


# Additive power offsets applied to every rival player after its shopping
# (docs/ai-shopping-proposal.md §6.4, §8 #2), retuned in strategy step 6 so the
# greedy stand-in (``measure_football_balance.py --season --proxy greedy``)
# wins about 75% / 60% / 45% against Easy / Standard / Hard: Easy plays and
# shops loosely, so it gets the most power; Hard plays best and gets the
# least. A rival has shopped little early on, so each offset eases in: it
# starts at the week-1 value and moves linearly to the tuned value by
# ``POWER_OFFSET_FULL_WEEK`` (``difficulty_power_offset``). Win rates are
# gentle here: one point of power moves a win rate about 3-7 points.
EASY_POWER_ADJUSTMENT = 3.75
STANDARD_POWER_ADJUSTMENT = 0.5
HARD_POWER_ADJUSTMENT = 0.25
EASY_WEEK_ONE_POWER_ADJUSTMENT = -1.0
STANDARD_WEEK_ONE_POWER_ADJUSTMENT = -0.5
HARD_WEEK_ONE_POWER_ADJUSTMENT = -1.0
POWER_OFFSET_FULL_WEEK = 3

AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY = 0.5  # "reliable"
# A "real chance" (plan step 16): the last-chance kick that ties or wins.
AI_REAL_FIELD_GOAL_CHANCE = 0.10
# Overtime, second team, 4th down: kick at this make chance or better when
# tied or down 1-3, else go for it.
AI_OVERTIME_FIELD_GOAL_CHANCE = 0.30
# Overtime, first team, in reliable range: go for it on 4th and this or less.
AI_OVERTIME_GO_FOR_IT_YARDS = 4.0
LATE_GAME_SECONDS = 120

# Draft weights for one offered player (two specialists and a basic player).
DRAFT_BASE_WEIGHT = 1.0
DRAFT_BASIC_WEIGHT = 0.6
DRAFT_PARTNER_WEIGHT = 1.5  # the candidate is the partner of an already-drafted player
DRAFT_MUTUAL_WEIGHT = 0.5  # ...and that player is the candidate's own partner too
DRAFT_DECK_FIT_WEIGHT = 1.0  # the perk's families are among the coach's three best

DIFFICULTY_POWER_ADJUSTMENTS = {
    FootballAIDifficulty.EASY: EASY_POWER_ADJUSTMENT,
    FootballAIDifficulty.STANDARD: STANDARD_POWER_ADJUSTMENT,
    FootballAIDifficulty.HARD: HARD_POWER_ADJUSTMENT,
}
WEEK_ONE_POWER_ADJUSTMENTS = {
    FootballAIDifficulty.EASY: EASY_WEEK_ONE_POWER_ADJUSTMENT,
    FootballAIDifficulty.STANDARD: STANDARD_WEEK_ONE_POWER_ADJUSTMENT,
    FootballAIDifficulty.HARD: HARD_WEEK_ONE_POWER_ADJUSTMENT,
}


def difficulty_power_offset(difficulty: FootballAIDifficulty, game_number: int) -> float:
    """The power offset for a rival met in week ``game_number``: the week-1
    value, moving linearly to the tuned value by ``POWER_OFFSET_FULL_WEEK``."""
    start = WEEK_ONE_POWER_ADJUSTMENTS[difficulty]
    end = DIFFICULTY_POWER_ADJUSTMENTS[difficulty]
    progress = min(1.0, max(0.0, (game_number - 1) / (POWER_OFFSET_FULL_WEEK - 1)))
    return start + (end - start) * progress


# Bonus cards the AI plays at its own offensive decisions (never Challenge),
# only while more than this much time is left in the period.
AI_BONUS_CARD_MIN_SECONDS = 10
AI_DISCARD_ACTIONS = frozenset((
    FootballBonusCardAction.OPPONENT_DISCARD,
    FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
    FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
))
AI_OFFENSIVE_DRAW_ACTIONS = frozenset((
    FootballBonusCardAction.OFFENSIVE_DRAW,
    FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
))
# A Draw card (each copy once per half) is held for a moment that matters and
# spent anyway once this little of the period remains: unused, it is wasted at
# halftime. Overtime has no clock, so it never holds there.
AI_BONUS_HOLD_UNTIL_SECONDS = 240  # a third of a 12-minute half
# Offensive Draw's moment: 3rd down, or inside the rival's 40.
AI_OFFENSIVE_DRAW_FIELD_POSITION = 60.0


def energy_card_restores(energy, card_bars: float) -> float:
    """Bars an energy card giving ``card_bars`` to each offensive player would
    actually restore (each player capped at four)."""
    return sum(min(card_bars, FULL_BARS - energy[position]) for position in OFFENSIVE_POSITIONS)


def draft_roster(rng: random.Random, team_name: str) -> FootballRoster:
    """An AI team's draft on ``rng``: a seeded coach pair, then one weighted pick
    from each position's three-type offer, each rolling the draft spread. No
    difficulty offset is applied."""
    if not isinstance(rng, random.Random):
        raise ValueError("An AI draft requires a random.Random instance.")
    if not isinstance(team_name, str) or not team_name.strip():
        raise ValueError("Opponent team name must be a non-empty string.")
    coach_pair = rng.choice(COACH_PAIR_OFFERS)
    players = {}
    drafted: list[FootballPlayerType] = []
    for position in FootballPosition:
        offer = player_type_offer(position, rng)
        weights = [draft_weight(item, drafted, coach_pair) for item in offer]
        selected_type = rng.choices(offer, weights)[0]
        drafted.append(selected_type)
        players[position] = roll_prospect(
            selected_type, rng, name=f"{team_name} {selected_type.name}",
        )
    return FootballRoster(
        team_name=team_name,
        players=players,
        coach=FootballCoach(f"{coach_pair.offense.name} / {coach_pair.defense.name}"),
        special_teams=FootballSpecialTeams(f"{team_name} Special Teams"),
        coach_assignment=coach_pair.assignment,
    )


def with_power_bonus(roster: FootballRoster, bonus: float) -> FootballRoster:
    """Every player's power plus ``bonus`` (difficulty offset, playoff step)."""
    if not bonus:
        return roster
    players = {
        position: replace(player, power=player.power + bonus)
        for position, player in roster.players.items()
    }
    return replace(roster, players=players)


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
    ) -> FootballRoster:
        """A drafted roster on this AI's own stream, plus the difficulty offset.

        Matches build their rivals with ``football_ai_shop.build_rival`` (a draft
        on the team's own stream and a simulated shopping history); this AI-vs-AI
        form remains for measurement and tests. ``power_bonus`` is added to every
        player's power on top of the difficulty offset.
        """
        name = team_name if team_name is not None else self.team_name
        roster = draft_roster(self._rng, name)
        return with_power_bonus(
            roster, DIFFICULTY_POWER_ADJUSTMENTS[self.difficulty] + power_bonus
        )

    def choose_action(
        self, state: FootballMatchState
    ) -> (
        DefensiveSchemeAction
        | OffensivePlayAction
        | FootballFourthDownAction
        | FootballConversionAction
        | FootballCoinTossAction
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
        if awaited_action is FootballAwaitedAction.COIN_TOSS:
            # Team A calls the toss (only an AI playing Team A, as in the
            # balance script, is asked).
            return self._rng.choice(
                (FootballCoinTossAction.CALL_HEADS, FootballCoinTossAction.CALL_TAILS)
            )
        if awaited_action is FootballAwaitedAction.TOSS_CHOICE:
            return self.choose_toss_choice(state)
        if awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
            if state.possession is self.team_side:
                raise ValueError("AI cannot choose a defensive scheme while on offense.")
            schemes = self._hand_schemes(state)
            if not schemes:
                return DefensiveSchemeAction.RB_RUN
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
            situational = self._situational_fourth_down(state)
            if situational is not None:
                return situational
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

    def choose_toss_choice(self, state: FootballMatchState) -> FootballCoinTossAction:
        """The toss winner's choice: receive or kick 50/50 on this AI's own
        decision stream (never the match RNG) before the opening kickoff;
        always DEFENSE_FIRST before overtime round 1."""
        if state.awaited_action is not FootballAwaitedAction.TOSS_CHOICE:
            raise ValueError("AI can choose only after winning a coin toss.")
        if state.period >= 3:
            return FootballCoinTossAction.DEFENSE_FIRST
        return self._rng.choice((FootballCoinTossAction.RECEIVE, FootballCoinTossAction.KICK))

    def wants_early_field_goal(self, state: FootballMatchState) -> bool:
        """The only early kicks (downs 1-3) the AI makes, at every difficulty
        with no random draws (plan step 16); it never punts early:

        * the last-chance field goal at the end of a regulation half
          (``_last_chance_field_goal``), on any of downs 1-3;
        * overtime, as the round's second team, tied, on 3rd down, when the
          kick is reliable (a make wins the game).
        """
        if (
            state.status is not FootballMatchStatus.IN_PROGRESS
            or state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
            or state.possession is not self.team_side
            or not 1 <= state.down <= 3
        ):
            return False
        if state.period >= 3:
            return (
                state.down == 3
                and overtime_possession_number(state) == 2
                and self._score_margin(state) == 0
                and self._field_goal_chance(state) >= AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY
            )
        return self._last_chance_field_goal(state)

    def _situational_fourth_down(
        self, state: FootballMatchState
    ) -> FootballFourthDownAction | None:
        """The 4th-down choice the end-of-half and overtime rules make at every
        difficulty (plan step 16), or None to use the difficulty's normal choice.

        Overtime, first team in the round: in reliable range, go for it on 4th
        and ``AI_OVERTIME_GO_FOR_IT_YARDS`` or less, else kick; out of reliable
        range, go for it. Second team: tied or down 1-3, kick at
        ``AI_OVERTIME_FIELD_GOAL_CHANCE`` or better, else go for it; down 4 or
        more, go for it. It never punts in overtime. In regulation: the
        last-chance field goal (``_last_chance_field_goal``).
        """
        go, kick = FootballFourthDownAction.GO_FOR_IT, FootballFourthDownAction.FIELD_GOAL
        if state.period >= 3:
            chance = self._field_goal_chance(state)
            if overtime_possession_number(state) == 2:
                if self._score_margin(state) >= -3 and chance >= AI_OVERTIME_FIELD_GOAL_CHANCE:
                    return kick
                return go
            if chance >= AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY:
                return go if state.yards_to_go <= AI_OVERTIME_GO_FOR_IT_YARDS else kick
            return go
        return kick if self._last_chance_field_goal(state) else None

    def _last_chance_field_goal(self, state: FootballMatchState) -> bool:
        """True when this snap is the last chance to kick in a regulation half
        and the kick is worth it.

        Last chance: the AI's next snap could end the half, so the clock left is
        no more than the longest clock a play card in its offensive hand would
        use (``_longest_snap_clock``), counting the two-minute stop (a snap that
        starts above 2:00 stops there and never ends the half). Worth it: in
        the 2nd half, tied or down 1-3, at a real chance
        (``AI_REAL_FIELD_GOAL_CHANCE``); leading, only when reliable; down more
        than 3, never (it plays on). In the 1st half, when reliable, at any score.
        """
        if state.period not in (1, 2) or state.game_clock_seconds <= 0:
            return False
        if run_clock(state, self._longest_snap_clock(state)) > 0:
            return False
        chance = self._field_goal_chance(state)
        margin = self._score_margin(state)
        if state.period == 2 and -3 <= margin <= 0:
            return chance >= AI_REAL_FIELD_GOAL_CHANCE
        if state.period == 2 and margin < -3:
            return False
        return chance >= AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY

    def _longest_snap_clock(self, state: FootballMatchState) -> int:
        """The most clock any play card in this AI's offensive hand would use
        (the basic run's for an empty or bonus-only hand): the engine's clock
        step, card time with its coach clock upgrades, then Hurry-Up Captain's
        cap on a pass inside its window. Reads only its own cards."""
        upgrades = (
            state.team_a_coach_upgrades
            if self.team_side is FootballTeamSide.TEAM_A
            else state.team_b_coach_upgrades
        )
        hurry = team_perks(state, self.team_side).get(FootballPlayerPerkKind.HURRY_UP_CAPTAIN)
        hurry_perk = hurry[1] if hurry is not None else None
        plays = self._hand_plays(state) or (OffensivePlayAction.RB_RUN,)
        longest = 0
        for play in plays:
            definition = OFFENSIVE_PLAY_CATALOG[play.value]
            seconds = adjusted_offensive_play_clock_seconds(definition.clock_seconds, upgrades)
            if (
                hurry_perk is not None
                and definition.family in PASS_FAMILIES
                and state.period <= 2
                and state.game_clock_seconds <= hurry_perk.value("window_seconds")
            ):
                seconds = min(seconds, int(hurry_perk.value("seconds")))
            longest = max(longest, seconds)
        return longest

    def _field_goal_chance(self, state: FootballMatchState) -> float:
        """This AI's make chance from the live spot, with every bonus."""
        return field_goal_success_probability_for_team(
            state, self.team_side,
            field_goal_distance_for_position(state.offense_field_position),
        )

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
        return tuple(
            OFFENSIVE_PLAY_CATALOG[card.card_id].action
            for card in deck.hand if card.card_id in OFFENSIVE_PLAY_CATALOG
        )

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
        plays = self._hand_plays(state)
        if not plays:
            return None
        keep_read = self._keep_read_play(state)
        if keep_read is not None:
            return keep_read
        play = (
            self._rng.choice(plays)
            if self.difficulty is FootballAIDifficulty.EASY
            else self._choose_offensive_play(state, plays)
        )
        return next(
            card.copy_id
            for card in deck.hand
            if card.card_id in OFFENSIVE_PLAY_CATALOG
            and OFFENSIVE_PLAY_CATALOG[card.card_id].action is play
        )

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
            + self._fatigue_play_bonus(state, play),
        )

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

    def offense_guess(self, state: FootballMatchState) -> dict[FootballCardFamily, float]:
        """How likely the rival offense is to call each family next (§2.2).

        Blends the down-and-distance guess (``_likely_offensive_play_score``) with
        the rival's last 6 snaps, by this difficulty's ``HABIT_WEIGHTS``. With Read
        Keys only the families in the rival's revealed hand count.
        """
        situation = {
            family: self._situation_score(state, family) for family in FootballCardFamily
        }
        rival = self._opponent(self.team_side)
        habits = habit_shares(recent_families(state.match_events, rival))
        revealed = self.revealed_rival_plays(state)
        allowed = (
            frozenset(OFFENSIVE_PLAY_CATALOG[play.value].family for play in revealed)
            if revealed else None
        )
        bonus = None
        if self.difficulty is FootballAIDifficulty.HARD:
            chained = set_up_families(current_drive_events(state, rival))
            if chained:
                bonus = {family: HARD_CHAIN_GUESS / len(chained) for family in chained}
        return blend_guess(situation, habits, HABIT_WEIGHTS[self.difficulty], allowed, bonus)

    def _call_value(
        self,
        state: FootballMatchState,
        guess: dict[FootballCardFamily, float],
        scheme: DefensiveSchemeAction,
    ) -> float:
        """How good ``scheme`` is for the rival's next snap.

        Easy and Standard: the guess for the family it stops. Hard keeps its
        matchup scoring (``_hard_defensive_scheme_score``) with the down-and-
        distance term replaced by the habit-blended guess, scaled to the same size
        (with no habit weight it is exactly the old Hard score).
        """
        family = DEFENSIVE_SCHEME_FAMILIES[scheme]
        if self.difficulty is not FootballAIDifficulty.HARD:
            return guess[family]
        scale = sum(self._situation_score(state, item) for item in FootballCardFamily)
        offense = self._roster_for_side(state, self._opponent(self.team_side))
        defense = self._roster_for_side(state, self.team_side)
        return self._hard_defensive_scheme_score(
            state, scheme, offense, defense, likely=scale * guess[family],
        )

    def _choose_defensive_scheme(
        self,
        state: FootballMatchState,
        schemes: tuple[DefensiveSchemeAction, ...],
    ) -> DefensiveSchemeAction:
        """The drive's call: the hand call that stops the most likely family.

        Easy picks at random, weighted by its guess (plus a floor); Standard takes
        the highest guess; Hard its matchup score with the habit-blended guess
        (``_call_value``). Ties keep the earlier hand card.
        """
        guess = self.offense_guess(state)
        if self.difficulty is FootballAIDifficulty.EASY:
            weights = [
                guess[DEFENSIVE_SCHEME_FAMILIES[scheme]] + EASY_GUESS_FLOOR for scheme in schemes
            ]
            return self._rng.choices(schemes, weights=weights)[0]
        values = [self._call_value(state, guess, scheme) for scheme in schemes]
        return schemes[values.index(max(values))]

    def choose_defense_reset(self, state: FootballMatchState) -> str | None:
        """Hard only: the one silent change of call per drive, after a rival first down.

        Returns the hand card's copy id to switch to (``reset_defense``) when it
        beats the call in force for the rival's next snap, else None. No random
        draws. Easy and Standard never change their call mid-drive.
        """
        if (
            self.difficulty is not FootballAIDifficulty.HARD
            or state.possession is self.team_side
            or not defense_reset_allowed(state)
        ):
            return None
        active = state.current_drive_defensive_scheme
        deck = self._deck_for_state(state, offensive=False)
        guess = self.offense_guess(state)
        current = self._call_value(state, guess, active)
        values = [
            self._call_value(state, guess, DEFENSIVE_SCHEME_CATALOG[card.card_id].action)
            for card in deck.hand
        ]
        best = max(values)
        if best <= current + 1e-9:
            return None
        return deck.hand[values.index(best)].copy_id

    def _likely_offensive_play_score(
        self, state: FootballMatchState, scheme: DefensiveSchemeAction
    ) -> float:
        return self._situation_score(state, DEFENSIVE_SCHEME_FAMILIES[scheme])

    @staticmethod
    def _situation_score(state: FootballMatchState, family: FootballCardFamily) -> float:
        """Down-and-distance odds that the offense calls ``family`` (unscaled)."""
        F = FootballCardFamily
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
        *,
        likely: float | None = None,
    ) -> float:
        """Hard's matchup score for a call; ``likely`` replaces the down-and-distance
        term (``_likely_offensive_play_score``) when given. Green Dog uses the
        plain form."""
        if likely is None:
            likely = self._likely_offensive_play_score(state, scheme)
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

            return likely - max(rival_value(play) for play in revealed)
        if not counters:
            return likely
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
            likely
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
        if state.offense_field_position < 55.0 and state.period <= 2:
            return FootballFourthDownAction.PUNT  # never in overtime (it scores nothing)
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
