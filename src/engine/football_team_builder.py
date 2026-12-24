"""Seeded, framework-independent opening roster draft for interactive football."""

from __future__ import annotations

import random
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from src.engine.football_enums import FootballPosition
from src.engine.football_roster import (
    FootballCoach,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)
from src.engine.football_coaches import (
    COACHES_BY_ID,
    FootballCoachOffer,
    FootballCoachPair,
    coach_for_id,
    random_offer,
)
from src.engine.football_player_catalog import (
    draft_offer,
)
from src.engine.save_data import (
    UnsupportedSave,
    build,
    required,
    items,
    lookup,
    optional,
    optional_enum,
    rng_from_data,
    rng_to_data,
)

PLAYER_DRAFT_ORDER = (
    FootballPosition.QB,
    FootballPosition.RB,
    FootballPosition.WR,
    FootballPosition.O_LINE,
    FootballPosition.D_LINE,
    FootballPosition.LINEBACKERS,
    FootballPosition.CORNERBACKS,
    FootballPosition.SAFETIES,
)

# The offered coaches have their own stream from the run's seed, so they change no draft.
COACH_OFFER_SEED_SALT = 0xC0AC_0FFE


@dataclass(frozen=True)
class FootballPlayerCandidate:
    """An offered player."""

    player: FootballPlayer

    @property
    def name(self) -> str:
        return self.player.name

    @property
    def position(self) -> FootballPosition:
        return self.player.position


@dataclass(frozen=True)
class FootballTeamBuilderState:
    """Immutable view of the current coach/player choice and draft progress."""

    coach_offer: FootballCoachOffer
    selected_coach_pair: FootballCoachPair | None
    required_position: FootballPosition | None
    current_offer: tuple[FootballPlayerCandidate, ...]  # none while hiring the staff
    selected_players: Mapping[FootballPosition, FootballPlayer]
    completed: bool


class FootballTeamBuilder:
    """Hire one head coach per side, then draft one player for each position."""

    def __init__(
        self,
        team_name: str,
        seed: int,
        special_teams: FootballSpecialTeams | None = None,
    ) -> None:
        if not isinstance(team_name, str) or not team_name.strip():
            raise ValueError("Team name must be a non-empty string.")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("Builder seed must be an integer.")
        if special_teams is not None and not isinstance(
            special_teams, FootballSpecialTeams
        ):
            raise ValueError("Special teams must be a FootballSpecialTeams object.")

        self.team_name = team_name
        self.seed = seed
        self._special_teams = (
            special_teams if special_teams is not None else FootballSpecialTeams()
        )
        self._rng = random.Random(seed)
        self._coach_offer = random_offer(random.Random(seed ^ COACH_OFFER_SEED_SALT))
        self._selected_coach_pair: FootballCoachPair | None = None
        self._selected_players: dict[FootballPosition, FootballPlayer] = {}
        self._required_position: FootballPosition | None = None
        self._current_offer: tuple[FootballPlayerCandidate, ...] = ()
        self._roster: FootballRoster | None = None

    @property
    def coach_offer(self) -> FootballCoachOffer:
        return self._coach_offer

    @property
    def selected_coach_pair(self) -> FootballCoachPair | None:
        return self._selected_coach_pair

    @property
    def required_position(self) -> FootballPosition | None:
        return self._required_position

    @property
    def current_offer(self) -> tuple[FootballPlayerCandidate, ...]:
        return self._current_offer

    @property
    def completed(self) -> bool:
        return self._roster is not None

    @property
    def state(self) -> FootballTeamBuilderState:
        return FootballTeamBuilderState(
            coach_offer=self.coach_offer,
            selected_coach_pair=self._selected_coach_pair,
            required_position=self._required_position,
            current_offer=self._current_offer,
            selected_players=MappingProxyType(dict(self._selected_players)),
            completed=self.completed,
        )

    def hire_staff(self, offense_id: str, defense_id: str) -> FootballCoachPair:
        """Hire one offered coach per side, by coach ID."""
        self._require_active()
        if self._selected_coach_pair is not None:
            raise ValueError("The staff has already been hired.")
        offense, defense = coach_for_id(offense_id), coach_for_id(defense_id)
        if offense not in self._coach_offer.offense or defense not in self._coach_offer.defense:
            raise ValueError("Pick one offered offense coach and one offered defense coach.")
        self._selected_coach_pair = FootballCoachPair(offense, defense)
        self._required_position = PLAYER_DRAFT_ORDER[0]
        self._current_offer = self._player_offer(self._required_position)
        return self._selected_coach_pair

    def choose_player(
        self, position: FootballPosition, choice: FootballPlayerCandidate | int
    ) -> FootballPlayer:
        self._require_active()
        if self._selected_coach_pair is None:
            raise ValueError("Hire the staff before drafting players.")
        if not isinstance(position, FootballPosition):
            raise ValueError("Draft position must be a FootballPosition.")
        if position is not self._required_position:
            raise ValueError(
                f"The next required position is {self._required_position.value}."
            )

        player = self._offered_choice(choice).player
        if player.position is not position:
            raise ValueError(f"Offered player must play {position.value}.")

        self._selected_players[position] = player
        next_index = len(self._selected_players)
        if next_index == len(PLAYER_DRAFT_ORDER):
            self._required_position = None
            self._current_offer = ()
            self._roster = self._build_completed_roster()
        else:
            self._required_position = PLAYER_DRAFT_ORDER[next_index]
            self._current_offer = self._player_offer(self._required_position)
        return player

    def build_roster(self) -> FootballRoster:
        if self._roster is None:
            raise ValueError("The roster is not complete.")
        return self._roster

    def _player_offer(
        self, position: FootballPosition
    ) -> tuple[FootballPlayerCandidate, ...]:
        drafted = [kind for player in self._selected_players.values() for kind in player.perks]
        return tuple(
            FootballPlayerCandidate(player) for player in draft_offer(position, self._rng, drafted)
        )

    def _build_completed_roster(self) -> FootballRoster:
        assert self._selected_coach_pair is not None
        return FootballRoster(
            team_name=self.team_name,
            players=self._selected_players,
            coach=FootballCoach(
                f"{self._selected_coach_pair.offense.name} / "
                f"{self._selected_coach_pair.defense.name}"
            ),
            special_teams=self._special_teams,
            coach_assignment=self._selected_coach_pair.assignment,
        )

    # -- save data -------------------------------------------------------------
    # Saved: team name, seed, special teams, the exact draft RNG state, the coaches
    # offered on each side and the chosen pair (by coach IDs), drafted players, the required
    # position, and the current offer (each prospect, rolled).
    # Rebuilt: the completed roster, which is derived from the saved picks the
    # same way ``choose_player`` builds it.

    def to_save_data(self) -> dict[str, Any]:
        return {
            "team_name": self.team_name,
            "seed": self.seed,
            "special_teams": self._special_teams.name,
            "rng": rng_to_data(self._rng),
            "coach_offer": [
                [coach.coach_id for coach in coaches]
                for coaches in (self._coach_offer.offense, self._coach_offer.defense)
            ],
            "selected_coach_pair": (
                _coach_pair_to_save_data(self._selected_coach_pair)
                if self._selected_coach_pair is not None else None
            ),
            "selected_players": [
                player.to_save_data() for player in self._selected_players.values()
            ],
            "required_position": (
                self._required_position.value
                if self._required_position is not None else None
            ),
            "current_offer": [candidate.player.to_save_data() for candidate in self._current_offer],
        }

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballTeamBuilder":
        what = "Team builder"
        builder = build("team builder", lambda: cls(
            required(data, "team_name", str, what),
            required(data, "seed", int, what),
            FootballSpecialTeams(required(data, "special_teams", str, what)),
        ))
        builder._rng = rng_from_data(required(data, "rng", list, what), "draft RNG")
        offer = optional(data, "coach_offer", list, what)
        if offer is not None:  # null: the offer just rolled from the seed (an upgraded save)
            builder._coach_offer = _coach_offer_from_save_data(offer)
        selected = optional(data, "selected_coach_pair", list, what)
        builder._selected_coach_pair = (
            _coach_pair_from_save_data(selected) if selected is not None else None
        )
        players = [
            FootballPlayer.from_save_data(item)
            for item in items(required(data, "selected_players", list, what), "Drafted players")
        ]
        builder._selected_players = {player.position: player for player in players}
        builder._required_position = optional_enum(
            FootballPosition, optional(data, "required_position", str, what), "position"
        )
        builder._current_offer = tuple(
            FootballPlayerCandidate(FootballPlayer.from_save_data(item))
            for item in items(required(data, "current_offer", list, what), "Draft offer")
        )
        if len(builder._selected_players) == len(PLAYER_DRAFT_ORDER):
            if builder._selected_coach_pair is None:
                raise UnsupportedSave("A completed draft must have two head coaches.")
            builder._roster = build("drafted roster", builder._build_completed_roster)
        return builder

    def _offered_choice(self, choice: FootballPlayerCandidate | int) -> FootballPlayerCandidate:
        offer = self._current_offer
        if isinstance(choice, int) and not isinstance(choice, bool):
            if not 0 <= choice < len(offer):
                raise ValueError("Offer index is out of range.")
            return offer[choice]
        if not isinstance(choice, FootballPlayerCandidate):
            raise ValueError("Choice must be an offered item or a valid offer index.")
        selected = next((item for item in offer if item is choice), None)
        if selected is None:
            raise ValueError("Choice was not included in the current offer.")
        return selected

    def _require_active(self) -> None:
        if self.completed:
            raise ValueError("The team-building flow is already complete.")


def _coach_pair_to_save_data(pair: FootballCoachPair) -> list[str]:
    return [pair.offense.coach_id, pair.defense.coach_id]


def _coach_pair_from_save_data(data: Any) -> FootballCoachPair:
    """A saved [offense_id, defense_id]."""
    if not isinstance(data, list) or len(data) != 2:
        raise UnsupportedSave("A staff must list two coach IDs.")
    coaches = [lookup(COACHES_BY_ID, coach_id, "coach") for coach_id in data]
    return build("staff", lambda: FootballCoachPair(*coaches))


def _coach_offer_from_save_data(data: Any) -> FootballCoachOffer:
    """The saved coach IDs on offer: [offense ids, defense ids]."""
    if len(data) != 2 or not all(isinstance(side, list) for side in data):
        raise UnsupportedSave("A coach offer must list two sides.")
    sides = [tuple(lookup(COACHES_BY_ID, coach_id, "coach") for coach_id in side) for side in data]
    return build("coach offer", lambda: FootballCoachOffer(*sides))
