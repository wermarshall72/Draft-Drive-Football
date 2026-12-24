"""The run's phases, human decisions, season records, and the controller's immutable state view."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType

from src.engine.football import FootballMatchState
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_teams import FootballAITeam
from src.engine.football_appearance import FootballPlayerAppearance
from src.engine.football_coaches import FootballCoachPair
from src.engine.football_enums import FootballPosition
from src.engine.football_playoffs import (
    REGULAR_SEASON_GAMES,
    FootballPlayoffBracketState,
    FootballPlayoffRound,
)
from src.engine.football_roster import FootballPlayer
from src.engine.football_shop_models import FootballShopState
from src.engine.football_team_builder import FootballTeamBuilderState


class FootballRunPhase(str, Enum):
    COACH_DRAFT = "coach_draft"
    PLAYER_DRAFT = "player_draft"
    PRE_MATCH_SHOP = "pre_match_shop"
    MATCH = "match"
    READY_FOR_NEXT_GAME = "ready_for_next_game"
    # Run endings: three regular-season losses, a playoff loss, or the title.
    FIRED = "fired"
    ELIMINATED = "eliminated"
    CHAMPION = "champion"


class FootballHumanDecision(str, Enum):
    CHOOSE_COACH = "choose_coach"
    DRAFT_PLAYER = "draft_player"
    SHOP = "shop"
    OPEN_NEXT_SHOP = "open_next_shop"
    OFFENSIVE_PLAY = "offensive_play"
    DEFENSIVE_SCHEME = "defensive_scheme"
    FOURTH_DOWN = "fourth_down"
    CONVERSION = "conversion"
    CHALLENGE = "challenge"
    # The coin toss (plan step 15): the human always calls it; TOSS_CHOICE only
    # when the human won (the AI's choice is made at once).
    COIN_TOSS = "coin_toss"
    TOSS_CHOICE = "toss_choice"


class FootballSeasonOutcome(str, Enum):
    WIN = "W"
    LOSS = "L"
    BYE = "BYE"


@dataclass(frozen=True)
class FootballSeasonGame:
    """Read-only record of one scheduled game: a played result or a Bye Week skip."""

    game_number: int
    outcome: FootballSeasonOutcome
    team_score: int | None = None
    opponent_score: int | None = None
    overtime: bool = False


def win_streak(history: tuple[FootballSeasonGame, ...], game_number: int) -> int:
    """Wins in a row before week ``game_number``'s match (the Win Streak coach): back to
    the last loss, passing over a Bye Week. In the playoffs every earlier round was
    a win, since a loss ends the run."""
    wins = max(0, game_number - REGULAR_SEASON_GAMES - 1)
    for game in reversed(history):
        if game.outcome is FootballSeasonOutcome.LOSS:
            break
        if game.outcome is FootballSeasonOutcome.WIN and game.game_number < game_number:
            wins += 1
    return wins


@dataclass(frozen=True)
class FootballGameControllerState:
    """Immutable view of run progress and the data needed by a future UI."""

    phase: FootballRunPhase
    team_builder: FootballTeamBuilderState
    shop: FootballShopState | None
    match: FootballMatchState | None
    human_decision: FootballHumanDecision | None
    opponent_name: str
    opponent_difficulty: FootballAIDifficulty
    selected_coach_pair: FootballCoachPair | None
    game_number: int
    wins: int
    losses: int
    games_played: int = 0
    skipped_games: tuple[int, ...] = ()
    # Bye Week is bought in this shop: Finish Shop skips the week instead of a match.
    bye_week_pending: bool = False
    transition_message: str | None = None
    player_appearances: Mapping[FootballPosition, FootballPlayerAppearance] = field(
        default_factory=lambda: MappingProxyType({})
    )
    drafted_players: Mapping[FootballPosition, FootballPlayer] = field(
        default_factory=lambda: MappingProxyType({})
    )
    challenge_available: bool = False
    season_history: tuple[FootballSeasonGame, ...] = ()
    # The bracket exists once the regular season is complete (game 10 played or
    # skipped without a third loss). ``playoff_round`` is the current game's round.
    playoffs: FootballPlayoffBracketState | None = None
    playoff_round: FootballPlayoffRound | None = None
    # The current game's AI team (the bracket opponent in the playoffs) and the
    # ten regular-season rivals in schedule order (``regular_season_teams[n - 1]``
    # is scheduled game n, including a game later skipped by Bye Week).
    opponent_team: FootballAITeam | None = None
    regular_season_teams: tuple[FootballAITeam, ...] = ()
    # That rival's head coaches. A screen names them only through
    # ``football_head_coaches.rival_coach_name``, which keeps a secret one secret.
    opponent_staff: FootballCoachPair | None = None

    @property
    def win_streak(self) -> int:
        """Wins in a row before the current week's match."""
        return win_streak(self.season_history, self.game_number)
