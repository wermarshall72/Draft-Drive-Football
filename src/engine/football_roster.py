"""Players, coaches, special teams, and rosters."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from src.engine.football_enums import (
    FootballPlayerPerkKind,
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


# The most Big Play a player can have, however many upgrades they get.
MAX_BIG_PLAY = 0.40


@dataclass(frozen=True)
class FootballPlayer:
    name: str
    position: FootballPosition
    power: float
    # On offense, the chance their play breaks for a long gain; on defense, the chance they
    # wreck a rival's play. Higher is better; an average player has 6%.
    big_play: float
    stamina: float
    # What they are good at (docs/rules/perks.md): one, or two different ones on a Very
    # Rare Transfer. None only on hand-built rosters.
    perks: tuple[FootballPlayerPerkKind, ...] = ()
    # Set when the player joined through a shop Transfer.
    transfer: FootballTransferTier | None = None

    def __post_init__(self) -> None:
        _validate_name(self.name, "Player name")
        if not isinstance(self.position, FootballPosition):
            raise ValueError("Player position must be a FootballPosition.")
        _validate_finite_number(self.power, "Power")
        if self.power < 0:
            raise ValueError("Power must be non-negative.")
        _validate_finite_number(self.big_play, "Big Play")
        if not 0 <= self.big_play <= MAX_BIG_PLAY:
            raise ValueError(f"Big Play must be between 0 and {MAX_BIG_PLAY:g}.")
        _validate_finite_number(self.stamina, "Stamina")
        if not 0 <= self.stamina <= 1:
            raise ValueError("Stamina must be between 0 and 1.")
        if self.transfer is not None and not isinstance(self.transfer, FootballTransferTier):
            raise ValueError("Player transfer must be a FootballTransferTier or None.")
        self._validate_perks()

    def _validate_perks(self) -> None:
        from src.engine.football_player_catalog import TRANSFER_PERKS, perks_for_position

        if not isinstance(self.perks, tuple) or any(
            not isinstance(kind, FootballPlayerPerkKind) for kind in self.perks
        ):
            raise ValueError("Player perks must be a tuple of FootballPlayerPerkKind.")
        if len(set(self.perks)) != len(self.perks):
            raise ValueError("A player cannot have the same perk twice.")
        if not set(self.perks) <= {perk.kind for perk in perks_for_position(self.position)}:
            raise ValueError("A player's perks must be their side's.")
        if self.transfer is not None and len(self.perks) != TRANSFER_PERKS[self.transfer]:
            raise ValueError("A Transfer must have its rarity's number of perks.")
        if self.transfer is None and len(self.perks) > 1:
            raise ValueError("Only a Very Rare Transfer has two perks.")

    def to_save_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name,
            "position": self.position.value,
            "power": self.power,
            "big_play": self.big_play,
            "stamina": self.stamina,
            "perks": [kind.value for kind in self.perks],
        }
        if self.transfer is not None:
            data["transfer"] = self.transfer.value
        return data

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballPlayer":
        what = "Player"
        perks = tuple(
            enum_value(FootballPlayerPerkKind, item, "player perk")
            for item in items(required(data, "perks", list, what), "Player perks")
        )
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
                big_play=required(data, "big_play", float, what),
                stamina=required(data, "stamina", float, what),
                perks=perks,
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
