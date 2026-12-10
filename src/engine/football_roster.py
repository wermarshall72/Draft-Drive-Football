"""Players, coaches, special teams, and rosters."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from src.engine.football_enums import (
    FootballPosition,
    FootballTransferTier,
    _validate_finite_number,
    _validate_name,
)
from src.engine.save_data import (
    UnsupportedSave,
    build,
    enum_value,
    items,
    lookup,
    optional,
    required,
)


@dataclass(frozen=True)
class FootballPlayer:
    name: str
    position: FootballPosition
    power: float
    volatility: float
    stamina: float
    player_type_id: str | None = None
    # Set when the player joined through a shop Transfer; Very Rare Transfers use
    # a transfer-only type, Rare Transfers a drafted specialist type.
    transfer: FootballTransferTier | None = None

    def __post_init__(self) -> None:
        _validate_name(self.name, "Player name")
        if not isinstance(self.position, FootballPosition):
            raise ValueError("Player position must be a FootballPosition.")
        _validate_finite_number(self.power, "Power")
        if self.power < 0:
            raise ValueError("Power must be non-negative.")
        _validate_finite_number(self.volatility, "Volatility")
        if not 0 <= self.volatility <= 1:
            raise ValueError("Volatility must be between 0 and 1.")
        _validate_finite_number(self.stamina, "Stamina")
        if not 0 <= self.stamina <= 1:
            raise ValueError("Stamina must be between 0 and 1.")
        if self.player_type_id is not None:
            _validate_name(self.player_type_id, "Player type identifier")
            from src.engine.football_player_catalog import player_type_for_id

            player_type = player_type_for_id(self.player_type_id)
            if player_type.position is not self.position:
                raise ValueError("Player type position must match the player's position.")
        if self.transfer is not None and not isinstance(self.transfer, FootballTransferTier):
            raise ValueError("Player transfer must be a FootballTransferTier or None.")
        from src.engine.football_player_catalog import TRANSFER_TYPE_IDS

        transfer_only = self.player_type_id in TRANSFER_TYPE_IDS
        if self.transfer is FootballTransferTier.VERY_RARE and not transfer_only:
            raise ValueError("A Very Rare Transfer must use a transfer-only player type.")
        if transfer_only and self.transfer is not FootballTransferTier.VERY_RARE:
            raise ValueError("Transfer-only player types are always Very Rare Transfers.")
        if self.transfer is FootballTransferTier.RARE and (
            self.player_type_id is None
            or player_type_for_id(self.player_type_id).partner_position is None
        ):
            raise ValueError("A Rare Transfer must use a drafted specialist type.")

    def to_save_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name,
            "position": self.position.value,
            "power": self.power,
            "volatility": self.volatility,
            "stamina": self.stamina,
        }
        if self.player_type_id is not None:
            data["player_type_id"] = self.player_type_id
        if self.transfer is not None:
            data["transfer"] = self.transfer.value
        return data

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballPlayer":
        from src.engine.football_player_catalog import PLAYER_TYPES_BY_ID

        what = "Player"
        type_id = optional(data, "player_type_id", str, what)
        if type_id is not None:
            lookup(PLAYER_TYPES_BY_ID, type_id, "player type")
        transfer_value = optional(data, "transfer", str, what)
        transfer = (
            enum_value(FootballTransferTier, transfer_value, "transfer tier")
            if transfer_value is not None else None
        )
        return build(
            "player",
            lambda: cls(
                name=required(data, "name", str, what),
                position=enum_value(
                    FootballPosition, required(data, "position", str, what), "position"
                ),
                power=required(data, "power", float, what),
                volatility=required(data, "volatility", float, what),
                stamina=required(data, "stamina", float, what),
                player_type_id=type_id,
                transfer=transfer,
            ),
        )


@dataclass(frozen=True)
class FootballCoach:
    name: str

    def __post_init__(self) -> None:
        _validate_name(self.name, "Coach name")


@dataclass(frozen=True)
class FootballCoachAssignment:
    offensive_coach_id: str
    defensive_coach_id: str

    def __post_init__(self) -> None:
        _validate_name(self.offensive_coach_id, "Offensive coach identifier")
        _validate_name(self.defensive_coach_id, "Defensive coach identifier")


@dataclass(frozen=True)
class FootballSpecialTeams:
    name: str = "Special Teams"

    def __post_init__(self) -> None:
        _validate_name(self.name, "Special-teams name")


@dataclass(frozen=True)
class FootballRoster:
    team_name: str
    players: Mapping[FootballPosition, FootballPlayer]
    coach: FootballCoach
    special_teams: FootballSpecialTeams
    coach_assignment: FootballCoachAssignment | None = None

    def __post_init__(self) -> None:
        _validate_name(self.team_name, "Team name")
        if not isinstance(self.players, Mapping):
            raise ValueError("Players must map each FootballPosition to a player.")
        if any(not isinstance(position, FootballPosition) for position in self.players):
            raise ValueError("Player slots must use FootballPosition identifiers.")

        expected_positions = set(FootballPosition)
        actual_positions = set(self.players)
        if actual_positions != expected_positions:
            missing = expected_positions - actual_positions
            extra = actual_positions - expected_positions
            raise ValueError(
                f"Roster must contain exactly one player for each position "
                f"(missing={sorted(position.value for position in missing)}, "
                f"extra={sorted(str(position) for position in extra)})."
            )
        for position, player in self.players.items():
            if not isinstance(player, FootballPlayer):
                raise ValueError(f"The {position.value} slot must contain a FootballPlayer.")
            if player.position is not position:
                raise ValueError(
                    f"The {position.value} slot cannot contain a "
                    f"{player.position.value} player."
                )
        if not isinstance(self.coach, FootballCoach):
            raise ValueError("Coach must be a FootballCoach.")
        if not isinstance(self.special_teams, FootballSpecialTeams):
            raise ValueError("Special teams must be a FootballSpecialTeams object.")
        if self.coach_assignment is not None and not isinstance(
            self.coach_assignment, FootballCoachAssignment
        ):
            raise ValueError("Coach assignment must be a FootballCoachAssignment or None.")
        object.__setattr__(self, "players", MappingProxyType(dict(self.players)))

    def to_save_data(self) -> dict[str, Any]:
        """Players in roster order; the coach assignment by its two coach IDs."""
        data: dict[str, Any] = {
            "team_name": self.team_name,
            "players": [player.to_save_data() for player in self.players.values()],
            "coach": self.coach.name,
            "special_teams": self.special_teams.name,
        }
        if self.coach_assignment is not None:
            data["coach_assignment"] = [
                self.coach_assignment.offensive_coach_id,
                self.coach_assignment.defensive_coach_id,
            ]
        return data

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballRoster":
        from src.engine.football_coaches import COACHES_BY_ID

        what = "Roster"
        players = [
            FootballPlayer.from_save_data(item)
            for item in items(required(data, "players", list, what), "Roster players")
        ]
        assignment_data = optional(data, "coach_assignment", list, what)
        assignment = None
        if assignment_data is not None:
            if len(assignment_data) != 2:
                raise UnsupportedSave("A coach assignment must list two coach IDs.")
            for coach_id in assignment_data:
                lookup(COACHES_BY_ID, coach_id, "coach")
            assignment = FootballCoachAssignment(*assignment_data)
        return build(
            "roster",
            lambda: cls(
                team_name=required(data, "team_name", str, what),
                players={player.position: player for player in players},
                coach=FootballCoach(required(data, "coach", str, what)),
                special_teams=FootballSpecialTeams(required(data, "special_teams", str, what)),
                coach_assignment=assignment,
            ),
        )
