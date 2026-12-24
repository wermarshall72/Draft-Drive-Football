"""Framework-independent orchestration for an interactive football run."""

from __future__ import annotations

import random
from collections.abc import Mapping
from types import MappingProxyType

from src.engine.football import FootballDeckState, FootballMatchState
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCoinTossAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_roster import FootballPlayer
from src.engine.football_appearance import FootballPlayerAppearance, POSITION_ART
from src.engine.football_ai import FootballAI
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import RivalBuild, build_rival, rival_staff, stable_seed
from src.engine.football_ai_teams import (
    SCHEDULED_AI_TEAMS,
    FootballAITeam,
    ai_team,
    draw_run_ai_teams,
    playoff_pool,
)
from src.engine.football_shop import FootballShop
from src.engine.football_coach_effects import match_start_power
from src.engine.football_shop_models import (
    FootballByeWeek,
    FootballShopCard,
    FootballShopSection,
    FootballUpgrade,
)
from src.engine.football_match_flow import toss_winner
from src.engine.football_perk_context import perk_history
from src.engine.football_rules import REGULATION_PERIOD_SECONDS
from src.engine.football_simulator import FootballMatchSimulator
from src.engine.football_playoffs import (
    FINAL_GAME_NUMBER,
    FootballPlayoffBracket,
    FootballPlayoffRound,
    playoff_round_for_game,
)
from src.engine.football_team_builder import (
    FootballPlayerCandidate,
    FootballTeamBuilder,
)
from src.engine.football_controller_save import ControllerSaveMixin
from src.engine.football_run_state import (
    FootballGameControllerState,
    FootballHumanDecision,
    FootballRunPhase,
    FootballSeasonGame,
    FootballSeasonOutcome,
    win_streak,
)


PLAYOFF_BRACKET_SEED_SALT = 0x5EED_B4AC
# The run's AI-team draw has its own stream from the AI seed, so it consumes
# none of the AI's running RNG.
AI_TEAMS_SEED_SALT = 0x7EA4_5C4D


class FootballGameController(ControllerSaveMixin):
    """Coordinate drafting, recurring shops, local AI, the season, and the playoffs.

    Each random stream has its own seed: builder, shop, AI, and match. Team A
    is always the human roster and Team B is always the local AI roster. The
    playoff bracket's RNG is seeded from the AI seed when the regular season ends. Scheduled games 11-13 are the playoff rounds; ``wins``,
    ``losses``, ``games_played``, and ``season_history`` stay regular-season only.
    Save data is in ``ControllerSaveMixin`` (``football_controller_save.py``):
    a new ``__init__`` attribute must be saved there or documented.
    """

    REGULAR_SEASON_GAMES = 10
    LOSSES_TO_BE_FIRED = 3
    # This week's rival, partly or fully built. Not saved: it depends only on its
    # arguments, so a restored run just builds it again.
    _prepared_rival: RivalBuild | None = None

    def __init__(
        self,
        team_name: str,
        *,
        difficulty: FootballAIDifficulty,
        builder_seed: int,
        shop_seed: int,
        ai_seed: int,
        match_seed: int,
        team_primary_color_id: str | None = None,
        shop_catalogs: Mapping[
            FootballShopSection, tuple[FootballShopCard, ...]
        ] | None = None,
    ) -> None:
        if not isinstance(team_name, str) or not team_name.strip():
            raise ValueError("Team name must be a non-empty string.")
        if team_primary_color_id is not None and not isinstance(team_primary_color_id, str):
            raise ValueError("Team primary color must be a color id or None.")
        if not isinstance(difficulty, FootballAIDifficulty):
            raise ValueError("Difficulty must be a FootballAIDifficulty.")
        for seed_name, seed in (
            ("Builder", builder_seed),
            ("Shop", shop_seed),
            ("AI", ai_seed),
            ("Match", match_seed),
        ):
            if isinstance(seed, bool) or not isinstance(seed, int):
                raise ValueError(f"{seed_name} seed must be an integer.")

        self._builder = FootballTeamBuilder(team_name, builder_seed)
        self._shop_rng = random.Random(shop_seed)
        self._shop_catalogs = (
            {
                section: tuple(cards)
                for section, cards in shop_catalogs.items()
            }
            if shop_catalogs is not None
            else None
        )
        self._ai = FootballAI(FootballTeamSide.TEAM_B, difficulty, ai_seed)
        # Ten scheduled rivals, then ten playoff reserves; teams named like the
        # human's or sharing its primary color are never drawn.
        self._ai_teams = draw_run_ai_teams(
            random.Random(ai_seed ^ AI_TEAMS_SEED_SALT), team_name, team_primary_color_id
        )
        self._match_seed_rng = random.Random(match_seed)
        self._difficulty = difficulty
        self._shop: FootballShop | None = None
        self._simulator: FootballMatchSimulator | None = None
        self._phase = FootballRunPhase.COACH_DRAFT
        self._game_number = 1
        self._wins = 0
        self._losses = 0
        self._games_played = 0
        self._skipped_games: list[int] = []
        self._season_history: list[FootballSeasonGame] = []
        self._transition_message: str | None = None
        self._challenge_prompt = False
        self._player_appearances: dict[FootballPosition, FootballPlayerAppearance] = {}
        self._drafted_players: dict[FootballPosition, FootballPlayer] = {}
        self._playoffs: FootballPlayoffBracket | None = None

    @property
    def team_name(self) -> str:
        return self._builder.team_name

    @property
    def run_id(self) -> str:
        """A short, anonymous id for this run, derived from its fixed AI seed.

        Read-only and not saved (a restored run derives the same id); the opt-in
        playtest log names its file with it. Reads no running random stream.
        """
        return f"{stable_seed(self._ai.seed, 'playtest-run') & 0xFFFFFFFF:08x}"

    @property
    def state(self) -> FootballGameControllerState:
        match = self._simulator.state if self._simulator is not None else None
        playoff_round = playoff_round_for_game(self._game_number)
        return FootballGameControllerState(
            phase=self._phase,
            team_builder=self._builder.state,
            shop=self._shop.state if self._shop is not None else None,
            match=match,
            human_decision=self._human_decision(match),
            opponent_name=self._current_opponent().name,
            opponent_difficulty=self._difficulty,
            selected_coach_pair=self._builder.selected_coach_pair,
            game_number=self._game_number,
            wins=self._wins,
            losses=self._losses,
            games_played=self._games_played,
            skipped_games=tuple(self._skipped_games),
            bye_week_pending=self.bye_week_pending,
            transition_message=self._transition_message,
            player_appearances=MappingProxyType(dict(self._player_appearances)),
            drafted_players=MappingProxyType(dict(self._drafted_players)),
            challenge_available=(
                self._simulator.available_challenge_copy_id is not None
                if self._simulator is not None
                else False
            ),
            season_history=tuple(self._season_history),
            playoffs=self._playoffs.state if self._playoffs is not None else None,
            playoff_round=playoff_round,
            opponent_team=self._current_opponent(),
            opponent_staff=rival_staff(self._ai.seed, self._current_opponent().team_id),
            regular_season_teams=tuple(
                ai_team(team_id) for team_id in self._ai_teams[:SCHEDULED_AI_TEAMS]
            ),
        )

    def _current_opponent(self) -> FootballAITeam:
        """The scheduled rival in the regular season; the bracket opponent in the playoffs."""
        playoff_round = playoff_round_for_game(self._game_number)
        if playoff_round is not None and self._playoffs is not None:
            bracket = self._playoffs.state
            game = bracket.human_game(playoff_round)
            if game is not None:
                rival = bracket.team(game.opponent_of(bracket.human_seed)).ai_team
                assert rival is not None
                return rival
        game = min(self._game_number, SCHEDULED_AI_TEAMS)
        return ai_team(self._ai_teams[game - 1])

    def hire_staff(self, offense_id: str, defense_id: str) -> FootballGameControllerState:
        """Hire one offered offense coach and one offered defense coach, by coach ID."""
        self._require_phase(FootballRunPhase.COACH_DRAFT)
        self._builder.hire_staff(offense_id, defense_id)
        self._phase = FootballRunPhase.PLAYER_DRAFT
        return self.state

    def choose_player(
        self,
        position: FootballPosition,
        choice: FootballPlayerCandidate | int,
        *,
        appearance: FootballPlayerAppearance | None = None,
    ) -> FootballGameControllerState:
        self._require_phase(FootballRunPhase.PLAYER_DRAFT)
        if appearance is not None:
            if not isinstance(appearance, FootballPlayerAppearance):
                raise ValueError("Appearance must be a FootballPlayerAppearance.")
            if not isinstance(position, FootballPosition) or appearance.asset_key != POSITION_ART[position]:
                raise ValueError("Appearance artwork must match the draft position.")
        player = self._builder.choose_player(position, choice)
        self._drafted_players[position] = player
        if appearance is not None:
            self._player_appearances[position] = appearance
        if self._builder.completed:
            self._shop = FootballShop(
                self._builder.build_roster(),
                rng=self._shop_rng,
                catalogs=self._shop_catalogs,
                game_number=self._game_number,
            )
            self._phase = FootballRunPhase.PRE_MATCH_SHOP
        return self.state

    def buy_upgrade(
        self, upgrade: FootballUpgrade | int
    ) -> FootballGameControllerState:
        self._require_phase(FootballRunPhase.PRE_MATCH_SHOP)
        self._require_shop().buy_upgrade(upgrade)
        return self.state

    def buy_shop_card(
        self,
        section: FootballShopSection,
        card_id: str | int,
    ) -> FootballGameControllerState:
        self._require_phase(FootballRunPhase.PRE_MATCH_SHOP)
        shop = self._require_shop()
        # Bye Week only marks the week: Finish Shop skips it (``bye_week_pending``).
        shop.buy_card(section, card_id)
        # A signed Transfer becomes that slot's starting player (the Depth Chart's
        # STARTING stats show the player as they joined the team).
        # One Transfer per position, so this happens once, right after the purchase.
        for position, player in shop.roster.players.items():
            starting = self._drafted_players.get(position)
            if player.transfer is not None and (starting is None or starting.transfer is None):
                self._drafted_players[position] = player
        return self.state

    def sell_coach(self, card_id: str) -> FootballGameControllerState:
        """Sell an owned coach for half its price, back into this shop's AP."""
        self._require_phase(FootballRunPhase.PRE_MATCH_SHOP)
        self._require_shop().sell_coach(card_id)
        return self.state

    def remove_owned_card(self, copy_id: str) -> FootballGameControllerState:
        self._require_phase(FootballRunPhase.PRE_MATCH_SHOP)
        self._require_shop().remove_owned_card(copy_id)
        return self.state

    def upgrade_owned_card(self, copy_id: str) -> FootballGameControllerState:
        """Finish a bought Power or No-Tire Upgrade on one owned copy."""
        self._require_phase(FootballRunPhase.PRE_MATCH_SHOP)
        self._require_shop().upgrade_owned_card(copy_id)
        return self.state

    def pick_owned_card(self, copy_id: str) -> FootballGameControllerState:
        """The Playbook pick for the pending service: a removal or a card upgrade."""
        self._require_phase(FootballRunPhase.PRE_MATCH_SHOP)
        self._require_shop().pick_owned_card(copy_id)
        return self.state

    def cancel_card_removal(self) -> FootballGameControllerState:
        self._require_phase(FootballRunPhase.PRE_MATCH_SHOP)
        self._require_shop().cancel_card_removal()
        return self.state

    def unlock_shop_slot(
        self,
        section: FootballShopSection,
        slot_number: int,
    ) -> FootballGameControllerState:
        self._require_phase(FootballRunPhase.PRE_MATCH_SHOP)
        self._require_shop().unlock_slot(section, slot_number)
        return self.state

    def move_to_next_day(self) -> FootballGameControllerState:
        self._require_phase(FootballRunPhase.PRE_MATCH_SHOP)
        self._require_shop().move_to_next_day()
        return self.state

    def finish_shop(self) -> FootballGameControllerState:
        self._require_phase(FootballRunPhase.PRE_MATCH_SHOP)
        bye_pending = self.bye_week_pending
        self._require_shop().finish()
        self._transition_message = None
        if bye_pending:
            self._apply_bye_week()
        else:
            self._start_match()
        return self.state

    @property
    def bye_week_pending(self) -> bool:
        """Bye Week is bought and waits for Finish Shop in the current visit."""
        return (
            self._phase is FootballRunPhase.PRE_MATCH_SHOP
            and self._shop is not None
            and self._shop.bye_week is FootballByeWeek.PENDING
        )

    def enter_next_shop(self) -> FootballGameControllerState:
        self._require_phase(FootballRunPhase.READY_FOR_NEXT_GAME)
        if self._game_number >= FINAL_GAME_NUMBER:
            raise RuntimeError("No scheduled week remains after the championship.")
        self._transition_message = None
        self._require_shop().open_next_visit(self._game_number + 1)
        self._game_number += 1
        self._phase = FootballRunPhase.PRE_MATCH_SHOP
        return self.state

    def call_coin_toss(self, call: FootballCoinTossAction) -> FootballGameControllerState:
        """The human calls heads or tails (the opening toss or overtime's)."""
        if not isinstance(call, FootballCoinTossAction):
            raise ValueError("A coin-toss call must be a FootballCoinTossAction.")
        self._require_decision(FootballHumanDecision.COIN_TOSS)
        self._require_simulator().resolve_coin_toss(call)
        self._advance_match()
        return self.state

    def choose_toss(self, choice: FootballCoinTossAction) -> FootballGameControllerState:
        """The human won the toss: RECEIVE / KICK, or OFFENSE_FIRST / DEFENSE_FIRST."""
        if not isinstance(choice, FootballCoinTossAction):
            raise ValueError("A toss choice must be a FootballCoinTossAction.")
        self._require_decision(FootballHumanDecision.TOSS_CHOICE)
        self._require_simulator().resolve_toss_choice(choice)
        self._advance_match()
        return self.state

    def choose_offensive_play(
        self, action: OffensivePlayAction | str | None
    ) -> FootballGameControllerState:
        if (
            action is not None
            and not isinstance(action, OffensivePlayAction)
            and type(action) is not str
        ):
            raise ValueError("Action must be an OffensivePlayAction or card copy id.")
        self._require_decision(FootballHumanDecision.OFFENSIVE_PLAY)
        simulator = self._require_simulator()
        simulator.resolve_offensive_play(action)
        last_event = simulator.state.match_events[-1]
        result = last_event.play_result
        if (
            result is not None
            and (result.turnover or result.turnover_on_downs)
            and simulator.available_challenge_copy_id is not None
        ):
            self._challenge_prompt = True
            return self.state
        self._advance_match()
        return self.state

    def respond_to_challenge(self, accept: bool) -> FootballGameControllerState:
        if not isinstance(accept, bool):
            raise ValueError("Challenge response must be a boolean.")
        self._require_decision(FootballHumanDecision.CHALLENGE)
        simulator = self._require_simulator()
        if accept:
            copy_id = simulator.available_challenge_copy_id
            if copy_id is None:
                raise RuntimeError("The available Challenge card is no longer in hand.")
            simulator.resolve_bonus_card(copy_id)
        else:
            simulator.decline_challenge()
        self._challenge_prompt = False
        self._advance_match()
        return self.state

    def challenge_touchdown(self) -> FootballGameControllerState:
        self._require_decision(FootballHumanDecision.CONVERSION)
        simulator = self._require_simulator()
        copy_id = simulator.available_challenge_copy_id
        if copy_id is None:
            raise ValueError("No Challenge card is available for this conversion.")
        simulator.resolve_bonus_card(copy_id)
        self._advance_match()
        return self.state

    def choose_defensive_scheme(
        self, action: DefensiveSchemeAction | str | None
    ) -> FootballGameControllerState:
        if (
            action is not None
            and not isinstance(action, DefensiveSchemeAction)
            and type(action) is not str
        ):
            raise ValueError("Action must be a DefensiveSchemeAction or card copy id.")
        self._require_decision(FootballHumanDecision.DEFENSIVE_SCHEME)
        self._require_simulator().select_defensive_scheme(action)
        self._advance_match()
        return self.state

    def choose_fourth_down(
        self, action: FootballFourthDownAction
    ) -> FootballGameControllerState:
        if not isinstance(action, FootballFourthDownAction):
            raise ValueError("Action must be a FootballFourthDownAction.")
        self._require_decision(FootballHumanDecision.FOURTH_DOWN)
        simulator = self._require_simulator()
        simulator.resolve_fourth_down(action)
        if action is not FootballFourthDownAction.GO_FOR_IT and simulator.kick_challenge_pending:
            self._challenge_prompt = True  # a missed or blocked kick may be challenged
            return self.state
        self._advance_match()
        return self.state

    def choose_early_kick(
        self, action: FootballFourthDownAction
    ) -> FootballGameControllerState:
        """Punt or kick a field goal on downs 1-3 instead of playing a card."""
        if action not in (FootballFourthDownAction.PUNT, FootballFourthDownAction.FIELD_GOAL):
            raise ValueError("An early kick must be a punt or a field goal.")
        self._require_decision(FootballHumanDecision.OFFENSIVE_PLAY)
        simulator = self._require_simulator()
        simulator.resolve_early_kick(action)
        if simulator.kick_challenge_pending:
            self._challenge_prompt = True  # a missed or blocked kick may be challenged
            return self.state
        self._advance_match()
        return self.state

    def choose_conversion(
        self,
        action: FootballConversionAction,
        play: OffensivePlayAction | str | None = None,
    ) -> FootballGameControllerState:
        if not isinstance(action, FootballConversionAction):
            raise ValueError("Action must be a FootballConversionAction.")
        if (
            play is not None
            and not isinstance(play, OffensivePlayAction)
            and type(play) is not str
        ):
            raise ValueError("Play must be an OffensivePlayAction or card copy id.")
        self._require_decision(FootballHumanDecision.CONVERSION)
        self._require_simulator().resolve_conversion(action, play)
        self._advance_match()
        return self.state

    def _rival_args(self) -> tuple[int, str, int, FootballAIDifficulty]:
        return (
            self._ai.seed, self._current_opponent().team_id, self._game_number, self._difficulty,
        )

    def prepare_rival(self) -> None:
        """While the player shops, do a slice of building this week's rival, so
        START MATCH doesn't wait for it. Cheap once built; changes nothing about
        the run."""
        if self._phase is not FootballRunPhase.PRE_MATCH_SHOP:
            return
        args = self._rival_args()
        if self._prepared_rival is None or self._prepared_rival.args != args:
            self._prepared_rival = RivalBuild(*args)
        self._prepared_rival.step()

    def _start_match(self) -> None:
        if (
            self._shop is None
            or not self._shop.finished
            or self._shop.game_number != self._game_number
        ):
            raise ValueError("The pre-match shop must be finished before a match.")
        # The rival is rebuilt from its own seeded draft and simulated shopping
        # history (football_ai_shop.py); no saved stream is read or advanced.
        args = self._rival_args()
        prepared, self._prepared_rival = self._prepared_rival, None
        rival = (
            prepared.finish() if prepared is not None and prepared.args == args
            else build_rival(*args)
        )
        opponent = rival.roster
        opponent_offense, opponent_defense = rival.offensive_deck, rival.defensive_deck
        shop = self._require_shop()
        coaches = tuple(
            card.coach_upgrade_effect for card in shop.owned_coach_upgrades
            if card.coach_upgrade_effect is not None
        )
        match_seed = self._match_seed_rng.getrandbits(64)
        match_state = FootballMatchState(
            team_a=self._shop.match_roster(),
            team_b=opponent,
            random_seed=match_seed,
            team_a_score=0,
            team_b_score=0,
            # Placeholders until the opening coin toss: its winner's choice sets
            # the opening possession (and so the second-half kickoff).
            possession=FootballTeamSide.TEAM_A,
            down=1,
            yards_to_go=10.0,
            offense_field_position=25.0,
            game_clock_seconds=REGULATION_PERIOD_SECONDS,
            period=1,
            awaited_action=FootballAwaitedAction.COIN_TOSS,
            team_a_offense_deck=FootballDeckState(self._require_shop().offensive_deck),
            team_a_defense_deck=FootballDeckState(self._require_shop().defensive_deck),
            team_b_offense_deck=FootballDeckState(opponent_offense),
            team_b_defense_deck=FootballDeckState(opponent_defense),
            team_a_coach_upgrades=coaches,
            team_b_coach_upgrades=rival.coach_upgrades,
            team_a_coach_power=match_start_power(
                coaches, saved_ap=shop.remaining_ap,
                win_streak=win_streak(tuple(self._season_history), self._game_number),
            ),
            team_b_coach_power=rival.coach_power,
            team_a_saved_ap=shop.remaining_ap,
            team_b_saved_ap=rival.unspent_ap,
        )
        self._simulator = FootballMatchSimulator(match_state)
        self._challenge_prompt = False
        self._phase = FootballRunPhase.MATCH
        self._advance_match()

    def _advance_match(self) -> None:
        simulator = self._require_simulator()
        while simulator.state.status is FootballMatchStatus.IN_PROGRESS:
            # A Hard rival may silently change its call once per drive, right after
            # the human's first down (before the human's next choice).
            reset = self._ai.choose_defense_reset(simulator.state)
            if reset is not None:
                simulator.reset_defense(reset)
            if self._human_decision(simulator.state) is not None:
                return

            awaited = simulator.state.awaited_action
            if awaited is FootballAwaitedAction.TOSS_CHOICE:
                # The rival won the toss and chooses on its own decision stream.
                simulator.resolve_toss_choice(self._ai.choose_toss_choice(simulator.state))
                continue
            bonus = self._ai.choose_bonus_card(simulator.state)
            if bonus is not None:
                simulator.resolve_bonus_card(bonus)  # a bought Draw/Discard card first
                continue
            action = self._ai.choose_action(simulator.state)
            if awaited is FootballAwaitedAction.DEFENSIVE_SCHEME:
                if not isinstance(action, DefensiveSchemeAction):
                    raise RuntimeError("AI returned an invalid defensive-scheme action.")
                simulator.select_defensive_scheme(action)
            elif awaited is FootballAwaitedAction.OFFENSIVE_PLAY:
                if isinstance(action, FootballFourthDownAction):
                    simulator.resolve_early_kick(action)  # the end-of-half field goal
                    continue
                if not isinstance(action, OffensivePlayAction):
                    raise RuntimeError("AI returned an invalid offensive-play action.")
                simulator.resolve_offensive_play(action)
            elif awaited is FootballAwaitedAction.FOURTH_DOWN_DECISION:
                if not isinstance(action, FootballFourthDownAction):
                    raise RuntimeError("AI returned an invalid fourth-down action.")
                simulator.resolve_fourth_down(action)
            elif awaited is FootballAwaitedAction.CONVERSION:
                if not isinstance(action, FootballConversionAction):
                    raise RuntimeError("AI returned an invalid conversion action.")
                play = (
                    self._ai.choose_conversion_card(simulator.state)
                    if action is FootballConversionAction.TWO_POINT
                    else None
                )
                simulator.resolve_conversion(action, play)
            else:
                raise RuntimeError(
                    f"AI cannot act while awaiting {simulator.state.awaited_action!r}."
                )

        self._record_match_result(simulator.state)

    def _record_match_result(self, match: FootballMatchState) -> None:
        if self._phase is not FootballRunPhase.MATCH:
            raise RuntimeError("A match result can only be recorded during a match.")
        result = match.final_result
        if result is None or not result.completed or result.winner is None:
            raise RuntimeError("A completed match must include a decisive result.")
        self._require_shop().complete_match(
            bounty_ap=perk_history(match).bounty(FootballTeamSide.TEAM_A),
        )
        playoff_round = playoff_round_for_game(self._game_number)
        if playoff_round is not None:
            self._require_playoffs().record_human_result(
                playoff_round, result.team_a_score, result.team_b_score,
                overtime=match.period > 2,
            )
            if result.winner is not FootballTeamSide.TEAM_A:
                self._phase = FootballRunPhase.ELIMINATED
            elif playoff_round is FootballPlayoffRound.CHAMPIONSHIP:
                self._phase = FootballRunPhase.CHAMPION
            else:
                self._phase = FootballRunPhase.READY_FOR_NEXT_GAME
            return
        if result.winner is FootballTeamSide.TEAM_A:
            self._wins += 1
        else:
            self._losses += 1
        self._games_played += 1
        self._season_history.append(
            FootballSeasonGame(
                self._game_number,
                FootballSeasonOutcome.WIN
                if result.winner is FootballTeamSide.TEAM_A
                else FootballSeasonOutcome.LOSS,
                result.team_a_score,
                result.team_b_score,
                overtime=match.period > 2,
            )
        )

        if self._losses >= self.LOSSES_TO_BE_FIRED:
            self._phase = FootballRunPhase.FIRED
        else:
            if self._game_number == self.REGULAR_SEASON_GAMES:
                self._create_playoffs()
            self._phase = FootballRunPhase.READY_FOR_NEXT_GAME

    def _create_playoffs(self) -> None:
        if self._playoffs is not None:
            raise RuntimeError("The playoff bracket already exists.")
        played = [
            game.game_number for game in self._season_history
            if game.outcome is not FootballSeasonOutcome.BYE
        ]
        self._playoffs = FootballPlayoffBracket(
            self._builder.team_name,
            self._losses,
            # Seeded from the AI's fixed seed so creating the bracket consumes no
            # running stream (a game-10 Bye Week still leaves them untouched).
            random.Random(self._ai.seed ^ PLAYOFF_BRACKET_SEED_SALT),
            # Rivals played this season plus the reserves: rematches and new teams.
            playoff_pool(self._ai_teams, played),
        )

    def _require_playoffs(self) -> FootballPlayoffBracket:
        if self._playoffs is None:
            raise RuntimeError("The playoff bracket is unavailable.")
        return self._playoffs

    def _apply_bye_week(self) -> None:
        """Finish Shop with Bye Week pending: record the week as a BYE (no win, loss,
        or match; pending next-match upgrades stay) and show the BYE WEEK screen.
        Week 10 also completes the regular season and seeds the bracket."""
        scheduled_game = self._game_number
        if not self._require_shop().finished:
            raise RuntimeError("Bye Week must finish the current shop before advancing.")
        if scheduled_game in self._skipped_games:
            raise RuntimeError("A scheduled week cannot be skipped twice.")
        self._require_shop().use_bye_week()
        self._skipped_games.append(scheduled_game)
        self._season_history.append(
            FootballSeasonGame(scheduled_game, FootballSeasonOutcome.BYE)
        )
        self._phase = FootballRunPhase.READY_FOR_NEXT_GAME
        if scheduled_game == self.REGULAR_SEASON_GAMES:
            self._create_playoffs()
            self._transition_message = (
                "Bye Week skipped week 10 without a match result. "
                "The regular season is complete: on to the playoffs."
            )
            return
        self._transition_message = (
            f"Bye Week skipped week {scheduled_game} without a win or "
            f"loss. Next up: the shop before week {scheduled_game + 1}."
        )

    def _human_decision(
        self, match: FootballMatchState | None
    ) -> FootballHumanDecision | None:
        if self._phase is FootballRunPhase.COACH_DRAFT:
            return FootballHumanDecision.CHOOSE_COACH
        if self._phase is FootballRunPhase.PLAYER_DRAFT:
            return FootballHumanDecision.DRAFT_PLAYER
        if self._phase is FootballRunPhase.PRE_MATCH_SHOP:
            return FootballHumanDecision.SHOP
        if self._phase is FootballRunPhase.READY_FOR_NEXT_GAME:
            return FootballHumanDecision.OPEN_NEXT_SHOP
        if self._phase is not FootballRunPhase.MATCH or match is None:
            return None
        if self._challenge_prompt:
            return FootballHumanDecision.CHALLENGE
        if match.awaited_action is FootballAwaitedAction.COIN_TOSS:
            return FootballHumanDecision.COIN_TOSS
        if match.awaited_action is FootballAwaitedAction.TOSS_CHOICE:
            if toss_winner(match) is FootballTeamSide.TEAM_A:
                return FootballHumanDecision.TOSS_CHOICE
            return None

        if match.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
            if match.possession is FootballTeamSide.TEAM_B:
                return FootballHumanDecision.DEFENSIVE_SCHEME
        elif match.awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY:
            if match.possession is FootballTeamSide.TEAM_A:
                return FootballHumanDecision.OFFENSIVE_PLAY
        elif match.awaited_action is FootballAwaitedAction.FOURTH_DOWN_DECISION:
            if match.possession is FootballTeamSide.TEAM_A:
                return FootballHumanDecision.FOURTH_DOWN
        elif match.awaited_action is FootballAwaitedAction.CONVERSION:
            if match.possession is FootballTeamSide.TEAM_A:
                return FootballHumanDecision.CONVERSION
        return None

    def _require_phase(self, expected: FootballRunPhase) -> None:
        if self._phase is not expected:
            raise ValueError(
                f"Action is not valid during the {self._phase.value} phase."
            )

    def _require_decision(self, expected: FootballHumanDecision) -> None:
        actual = self._human_decision(
            self._simulator.state if self._simulator is not None else None
        )
        if actual is not expected:
            raise ValueError(
                f"Human decision {expected.value!r} is not currently required."
            )

    def _require_shop(self) -> FootballShop:
        if self._shop is None:
            raise RuntimeError("The pre-match shop is unavailable.")
        return self._shop

    def _require_simulator(self) -> FootballMatchSimulator:
        if self._simulator is None:
            raise RuntimeError("The match simulator is unavailable.")
        return self._simulator


