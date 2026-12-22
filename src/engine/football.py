"""Validated domain models for interactive football matches: card copies, decks,
perk activations, play results, match events and results, and the match state.

Enums live in ``football_enums``, rosters in ``football_roster``, and match save
data in ``football_match_save``. Match resolution must create a ``random.Random``
instance from the match's ``random_seed`` and use it for all match randomness.
"""

from dataclasses import dataclass
from typing import Any

from src.engine.save_data import (
    UnsupportedSave,
    build,
    enum_value,
    required,
    items,
    lookup,
)
from src.engine.football_enums import (
    COIN_SIDES,
    DefensiveSchemeAction,
    FootballAutomaticAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballCardUpgrade,
    FootballCoachUpgradeEffect,
    FootballCoinTossAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballPerkDecision,
    FootballPlayerPerkKind,
    FootballTeamSide,
    FootballTurnoverType,
    OffensivePlayAction,
    TOSS_CALLS,
    _validate_finite_number,
    _validate_name,
    _validate_nonnegative_int,
)
from src.engine.football_roster import FootballRoster


@dataclass(frozen=True)
class FootballCardCopy:
    """One owned copy of a play or scheme, identified independently of its type.

    ``upgrades`` are the shop's card upgrades bought for this exact copy (plan
    step 22G), in ``FootballCardUpgrade`` order; another copy of the same card
    keeps its own. Removing the copy removes them.
    """

    copy_id: str
    card_id: str
    upgrades: tuple[FootballCardUpgrade, ...] = ()

    def __post_init__(self) -> None:
        _validate_name(self.copy_id, "Card copy identifier")
        _validate_name(self.card_id, "Card identifier")
        if (
            not isinstance(self.upgrades, tuple)
            or any(not isinstance(item, FootballCardUpgrade) for item in self.upgrades)
            or list(self.upgrades) != [item for item in FootballCardUpgrade if item in self.upgrades]
        ):
            raise ValueError("Card upgrades must be distinct FootballCardUpgrade values in order.")

    def has_upgrade(self, upgrade: FootballCardUpgrade) -> bool:
        return upgrade in self.upgrades

    def with_upgrade(self, upgrade: FootballCardUpgrade) -> "FootballCardCopy":
        """This copy with ``upgrade`` added (same copy id)."""
        if upgrade in self.upgrades:
            raise ValueError("This card copy already has that upgrade.")
        return FootballCardCopy(
            self.copy_id, self.card_id,
            tuple(item for item in FootballCardUpgrade if item in self.upgrades or item is upgrade),
        )

    def to_save_data(self) -> list[Any]:
        """[copy_id, card_id], plus a list of upgrade values when it has any."""
        if self.upgrades:
            return [self.copy_id, self.card_id, [item.value for item in self.upgrades]]
        return [self.copy_id, self.card_id]

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballCardCopy":
        from src.engine.football_decks import (
            BONUS_CARD_CATALOG,
            DEFENSIVE_SCHEME_CATALOG,
            OFFENSIVE_PLAY_CATALOG,
        )

        if (
            not isinstance(data, list)
            or len(data) not in (2, 3)
            or not all(isinstance(value, str) for value in data[:2])
            or (len(data) == 3 and (
                not isinstance(data[2], list) or not data[2]
                or not all(isinstance(value, str) for value in data[2])
            ))
        ):
            raise UnsupportedSave("A card copy must be [copy_id, card_id] or [copy_id, card_id, upgrades].")
        copy_id, card_id = data[:2]
        upgrades = tuple(
            enum_value(FootballCardUpgrade, value, "card upgrade") for value in (data[2] if len(data) == 3 else ())
        )
        if upgrades and card_id in BONUS_CARD_CATALOG:
            raise UnsupportedSave("A bonus card copy cannot have a card upgrade.")
        if not any(
            card_id in catalog
            for catalog in (
                OFFENSIVE_PLAY_CATALOG,
                DEFENSIVE_SCHEME_CATALOG,
                BONUS_CARD_CATALOG,
            )
        ):
            raise UnsupportedSave(f"Unknown card: {card_id!r}.")
        return build("card copy", lambda: cls(copy_id, card_id, upgrades))


def card_copies_to_save_data(cards: tuple[FootballCardCopy, ...]) -> list[list[Any]]:
    return [card.to_save_data() for card in cards]


def card_copies_from_save_data(data: Any, what: str) -> tuple[FootballCardCopy, ...]:
    return tuple(FootballCardCopy.from_save_data(item) for item in items(data, what))


@dataclass(frozen=True)
class FootballPerkActivation:
    """One player perk that fired (or whose standing effect applied) on an event.

    ``value`` is the perk's measured effect on that event (yards, seconds,
    cards, power), or 0 when the perk has no single number. ``applied`` marks
    a standing effect from an earlier trigger (for example Screen Wall's rival
    debuff on a later snap); only non-applied activations spend a perk's limit.
    """

    kind: FootballPlayerPerkKind
    team: "FootballTeamSide"
    value: float = 0.0
    applied: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.kind, FootballPlayerPerkKind):
            raise ValueError("Perk activation kind must be a FootballPlayerPerkKind.")
        if not isinstance(self.team, FootballTeamSide):
            raise ValueError("Perk activation team must be a FootballTeamSide.")
        _validate_finite_number(self.value, "Perk activation value")
        if not isinstance(self.applied, bool):
            raise ValueError("Perk activation applied flag must be a boolean.")

    def to_save_data(self) -> list[Any]:
        data: list[Any] = [self.kind.value, self.team.value]
        if self.value or self.applied:
            data.append(self.value)
        if self.applied:
            data.append(True)
        return data

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballPerkActivation":
        if not isinstance(data, list) or not 2 <= len(data) <= 4:
            raise UnsupportedSave("A perk activation must be [kind, team, value?, applied?].")
        kind = enum_value(FootballPlayerPerkKind, data[0], "player perk")
        team = enum_value(FootballTeamSide, data[1], "team")
        value = data[2] if len(data) > 2 else 0.0
        applied = data[3] if len(data) > 3 else False
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise UnsupportedSave("A perk activation value must be a number.")
        if not isinstance(applied, bool):
            raise UnsupportedSave("A perk activation applied flag must be a boolean.")
        return build("perk activation", lambda: cls(kind, team, float(value), applied))


def _validate_activations(activations: Any) -> None:
    if not isinstance(activations, tuple) or any(
        not isinstance(activation, FootballPerkActivation) for activation in activations
    ):
        raise ValueError("Perk activations must be a tuple of FootballPerkActivation.")


def activations_to_save_data(
    activations: tuple[FootballPerkActivation, ...],
) -> list[list[Any]]:
    return [activation.to_save_data() for activation in activations]


def activations_from_save_data(data: Any) -> tuple[FootballPerkActivation, ...]:
    return tuple(
        FootballPerkActivation.from_save_data(item)
        for item in items(data, "Perk activations")
    )


@dataclass(frozen=True)
class FootballDeckState:
    """Owned cards and their match-local draw, hand, and discard zones."""

    owned: tuple[FootballCardCopy, ...]
    draw_pile: tuple[FootballCardCopy, ...] = ()
    hand: tuple[FootballCardCopy, ...] = ()
    discard_pile: tuple[FootballCardCopy, ...] = ()

    def __post_init__(self) -> None:
        zones = (self.owned, self.draw_pile, self.hand, self.discard_pile)
        if any(
            not isinstance(zone, tuple)
            or any(not isinstance(card, FootballCardCopy) for card in zone)
            for zone in zones
        ):
            raise ValueError("Deck cards and zones must be immutable tuples of card copies.")
        owned_ids = {card.copy_id for card in self.owned}
        if len(owned_ids) != len(self.owned):
            raise ValueError("Owned card copy identifiers must be unique.")
        zone_count = len(self.draw_pile) + len(self.hand) + len(self.discard_pile)
        zone_ids = {card.copy_id for zone in zones[1:] for card in zone}
        if len(zone_ids) != zone_count:
            raise ValueError("A card copy cannot be in more than one deck zone.")
        if zone_count and zone_ids != owned_ids:
            raise ValueError("Every owned card copy must be in exactly one deck zone.")

    def to_save_data(self) -> dict[str, Any]:
        """Owned copies in order; each zone lists copy IDs in its exact order."""
        return {
            "owned": card_copies_to_save_data(self.owned),
            "draw_pile": [card.copy_id for card in self.draw_pile],
            "hand": [card.copy_id for card in self.hand],
            "discard_pile": [card.copy_id for card in self.discard_pile],
        }

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballDeckState":
        owned = card_copies_from_save_data(required(data, "owned", list, "Deck"), "Deck cards")
        by_copy_id = {card.copy_id: card for card in owned}

        def zone(name: str) -> tuple[FootballCardCopy, ...]:
            return tuple(
                lookup(by_copy_id, copy_id, f"card copy in the {name}")
                for copy_id in items(required(data, name, list, "Deck"), f"Deck {name}")
            )

        return build(
            "deck",
            lambda: cls(owned, zone("draw_pile"), zone("hand"), zone("discard_pile")),
        )


@dataclass(frozen=True)
class FootballPlayResult:
    offensive_play: OffensivePlayAction
    yards_gained: float
    clock_seconds_used: int
    points_scored: int = 0
    turnover: bool = False
    possession_changed: bool = False
    defensive_scheme: DefensiveSchemeAction | None = None
    incomplete: bool = False
    offense_power: float = 0.0
    defense_power: float = 0.0
    perk_effects: tuple[str, ...] = ()
    turnover_on_downs: bool = False
    turnover_type: FootballTurnoverType | None = None
    conversion_attempt: bool = False
    perk_activations: tuple[FootballPerkActivation, ...] = ()
    # A breakaway whose long gain survived to the final result (a breakaway
    # capped by a defensive perk is recorded as an ordinary play).
    breakaway: bool = False

    def __post_init__(self) -> None:
        _validate_activations(self.perk_activations)
        if not isinstance(self.breakaway, bool):
            raise ValueError("Breakaway must be a boolean.")
        if not isinstance(self.offensive_play, OffensivePlayAction):
            raise ValueError("Offensive play must be an OffensivePlayAction.")
        _validate_finite_number(self.yards_gained, "Yards gained")
        _validate_nonnegative_int(self.clock_seconds_used, "Clock seconds used")
        _validate_nonnegative_int(self.points_scored, "Points scored")
        if not isinstance(self.turnover, bool):
            raise ValueError("Turnover must be a boolean.")
        if not isinstance(self.possession_changed, bool):
            raise ValueError("Possession changed must be a boolean.")
        if not isinstance(self.turnover_on_downs, bool):
            raise ValueError("Turnover on downs must be a boolean.")
        if not isinstance(self.conversion_attempt, bool):
            raise ValueError("Conversion attempt must be a boolean.")
        if self.turnover_type is not None and not self.turnover:
            raise ValueError("A turnover type can only be set for a turnover.")
        if self.turnover_type is not None and not isinstance(
            self.turnover_type, FootballTurnoverType
        ):
            raise ValueError("Turnover type must be a FootballTurnoverType or None.")
        if self.turnover_on_downs and (
            self.turnover or not self.possession_changed
        ):
            raise ValueError(
                "A turnover on downs must change possession without a play turnover."
            )
        if not isinstance(self.incomplete, bool):
            raise ValueError("Incomplete must be a boolean.")
        if (
            self.defensive_scheme is not None
            and not isinstance(self.defensive_scheme, DefensiveSchemeAction)
        ):
            raise ValueError("Defensive scheme must be a DefensiveSchemeAction or None.")
        _validate_finite_number(self.offense_power, "Offense power")
        _validate_finite_number(self.defense_power, "Defense power")
        if self.offense_power < 0 or self.defense_power < 0:
            raise ValueError("Play powers must be non-negative.")
        if not isinstance(self.perk_effects, tuple) or any(
            not isinstance(effect, str) or not effect.strip()
            for effect in self.perk_effects
        ):
            raise ValueError("Perk effects must be a tuple of non-empty strings.")


@dataclass(frozen=True)
class FootballMatchEvent:
    """Immutable record of one caller action and the resulting match snapshot."""

    sequence: int
    action: (
        OffensivePlayAction
        | FootballBonusCardAction
        | DefensiveSchemeAction
        | FootballFourthDownAction
        | FootballConversionAction
        | FootballAutomaticAction
        | FootballPerkDecision
        | FootballCoinTossAction
    )
    team_a_score: int
    team_b_score: int
    possession: FootballTeamSide
    offense_field_position: float
    down: int
    yards_to_go: float
    game_clock_seconds: int
    period: int
    status: FootballMatchStatus
    clock_seconds_used: int = 0
    play_result: FootballPlayResult | None = None
    points_scored: int = 0
    scoring_team: FootballTeamSide | None = None
    field_goal_distance: float | None = None
    perk_effects: tuple[str, ...] = ()
    description: str | None = None
    gross_yards: float | None = None
    return_yards: float | None = None
    blocked: bool = False
    card_id: str | None = None
    card_copy_id: str | None = None
    reverses_event_sequences: tuple[int, ...] = ()
    perk_activations: tuple[FootballPerkActivation, ...] = ()
    # The down (1-3) of an early punt or field goal from the KICK menu; None for
    # every other event, fourth-down kicks included.
    kick_down: int | None = None
    # (card id, card copy id) of the defense call a Hard AI switched to, silently,
    # right after this offensive snap gave the offense a first down (once per
    # drive; docs/strategy-proposal.md §2.3). Never shown to the human.
    defense_reset: tuple[str, str] | None = None
    # Coin toss events (plan step 15): a call records the coin ("heads" or
    # "tails") and the winner; the winner's choice records the winner too.
    toss_result: str | None = None
    toss_winner: FootballTeamSide | None = None

    def __post_init__(self) -> None:
        _validate_activations(self.perk_activations)
        is_toss = isinstance(self.action, FootballCoinTossAction)
        if (self.toss_winner is not None) != is_toss or (
            is_toss and not isinstance(self.toss_winner, FootballTeamSide)
        ):
            raise ValueError("Only coin-toss events record the toss winner.")
        if (self.toss_result is not None) != (self.action in TOSS_CALLS) or (
            self.toss_result is not None and self.toss_result not in COIN_SIDES
        ):
            raise ValueError("Only a coin-toss call records the coin, heads or tails.")
        if self.defense_reset is not None:
            if (
                not isinstance(self.defense_reset, tuple)
                or len(self.defense_reset) != 2
                or not isinstance(self.action, OffensivePlayAction)
            ):
                raise ValueError("A defense reset is a (card id, copy id) pair on a snap.")
            _validate_name(self.defense_reset[0], "Defense reset card identifier")
            _validate_name(self.defense_reset[1], "Defense reset card-copy identifier")
        _validate_nonnegative_int(self.sequence, "Event sequence")
        if self.sequence == 0:
            raise ValueError("Event sequence must be positive.")
        if not isinstance(
            self.action,
            (
                OffensivePlayAction,
                FootballBonusCardAction,
                DefensiveSchemeAction,
                FootballFourthDownAction,
                FootballConversionAction,
                FootballAutomaticAction,
                FootballPerkDecision,
                FootballCoinTossAction,
            ),
        ):
            raise ValueError("Event action must be a supported football action.")
        if self.play_result is not None and not isinstance(
            self.play_result, FootballPlayResult
        ):
            raise ValueError("Play result must be a FootballPlayResult or None.")
        if isinstance(self.action, OffensivePlayAction):
            if self.play_result is None or self.play_result.offensive_play is not self.action:
                raise ValueError("Offensive-play events must include their matching result.")
        elif self.play_result is not None:
            raise ValueError("Only offensive-play events can include a play result.")
        if self.card_id is not None:
            _validate_name(self.card_id, "Event card identifier")
        if self.card_copy_id is not None:
            _validate_name(self.card_copy_id, "Event card-copy identifier")
            if self.card_id is None:
                raise ValueError("An event card copy must identify its catalog card.")
        if not isinstance(self.reverses_event_sequences, tuple) or any(
            isinstance(sequence, bool)
            or not isinstance(sequence, int)
            or sequence < 1
            or sequence >= self.sequence
            for sequence in self.reverses_event_sequences
        ) or len(self.reverses_event_sequences) != len(
            set(self.reverses_event_sequences)
        ):
            raise ValueError("Reversed event sequences must be unique earlier events.")
        if isinstance(
            self.action,
            (
                OffensivePlayAction,
                FootballBonusCardAction,
                DefensiveSchemeAction,
            ),
        ):
            if self.card_id is not None and self.card_id != self.action.value:
                raise ValueError("Event card identifier must match its selected action.")
        if self.action is FootballConversionAction.EXTRA_POINT and self.card_id is not None:
            raise ValueError("An extra-point event cannot identify an offensive card.")
        _validate_nonnegative_int(self.points_scored, "Event points scored")
        if self.points_scored and not isinstance(self.scoring_team, FootballTeamSide):
            raise ValueError("Scoring events must identify the scoring team.")
        if not self.points_scored and self.scoring_team is not None:
            raise ValueError("Non-scoring events cannot identify a scoring team.")
        if self.description is not None:
            _validate_name(self.description, "Event description")
        if not isinstance(self.blocked, bool):
            raise ValueError("Blocked must be a boolean.")
        for value, label in (
            (self.gross_yards, "Gross yards"),
            (self.return_yards, "Return yards"),
        ):
            if value is not None:
                _validate_finite_number(value, label)
                if value < 0:
                    raise ValueError(f"{label} must be non-negative.")
        if not isinstance(self.possession, FootballTeamSide):
            raise ValueError("Event possession must be a FootballTeamSide.")
        _validate_finite_number(self.offense_field_position, "Event field position")
        if not 0 <= self.offense_field_position <= 100:
            raise ValueError("Event field position must be between 0 and 100.")
        if isinstance(self.down, bool) or not isinstance(self.down, int) or not 1 <= self.down <= 4:
            raise ValueError("Event down must be an integer from 1 through 4.")
        _validate_finite_number(self.yards_to_go, "Event yards to go")
        if self.yards_to_go <= 0:
            raise ValueError("Event yards to go must be positive.")
        _validate_nonnegative_int(self.game_clock_seconds, "Event game clock seconds")
        _validate_nonnegative_int(self.clock_seconds_used, "Event clock seconds used")
        _validate_nonnegative_int(self.period, "Event period")
        if self.period == 0:
            raise ValueError("Event period must be positive.")
        if not isinstance(self.status, FootballMatchStatus):
            raise ValueError("Event status must be a FootballMatchStatus.")
        _validate_nonnegative_int(self.team_a_score, "Event team A score")
        _validate_nonnegative_int(self.team_b_score, "Event team B score")
        if self.field_goal_distance is not None:
            _validate_finite_number(self.field_goal_distance, "Field-goal distance")
            if self.field_goal_distance < 0:
                raise ValueError("Field-goal distance must be non-negative.")
        if isinstance(self.action, FootballFourthDownAction):
            if (
                self.action is FootballFourthDownAction.FIELD_GOAL
            ) != (self.field_goal_distance is not None):
                raise ValueError("Only field-goal events must record field-goal distance.")
            if self.action is FootballFourthDownAction.FIELD_GOAL and self.points_scored not in (0, 3, 6):
                raise ValueError("Field-goal events can score zero, three, or six points.")
        elif self.field_goal_distance is not None:
            raise ValueError("Only field-goal events can record field-goal distance.")
        if self.kick_down is not None and (
            self.action not in (FootballFourthDownAction.PUNT, FootballFourthDownAction.FIELD_GOAL)
            or isinstance(self.kick_down, bool)
            or not isinstance(self.kick_down, int)
            or not 1 <= self.kick_down <= 3
        ):
            raise ValueError("Only an early punt or field goal records its down, from 1 to 3.")
        if (
            self.play_result is not None
            and self.clock_seconds_used != self.play_result.clock_seconds_used
        ):
            raise ValueError("Event clock use must match its play result.")
        if self.play_result is not None and self.points_scored != self.play_result.points_scored:
            raise ValueError("Event scoring must match its play result.")
        if not isinstance(self.perk_effects, tuple) or any(
            not isinstance(effect, str) or not effect.strip()
            for effect in self.perk_effects
        ):
            raise ValueError("Perk effects must be a tuple of non-empty strings.")
        if self.play_result is not None and self.perk_effects != self.play_result.perk_effects:
            raise ValueError("Event perk effects must match its play result.")
        if (
            self.play_result is not None
            and self.perk_activations != self.play_result.perk_activations
        ):
            raise ValueError("Event perk activations must match its play result.")


@dataclass(frozen=True)
class FootballMatchResult:
    team_a_score: int
    team_b_score: int
    winner: FootballTeamSide | None
    completed: bool

    def __post_init__(self) -> None:
        _validate_nonnegative_int(self.team_a_score, "Team A score")
        _validate_nonnegative_int(self.team_b_score, "Team B score")
        if self.winner is not None and not isinstance(self.winner, FootballTeamSide):
            raise ValueError("Winner must be a FootballTeamSide or None.")
        if not isinstance(self.completed, bool):
            raise ValueError("Completed must be a boolean.")


# Histories that already passed the state checks (id -> the tuple, kept alive so
# its id stays unique). Histories are immutable and most new states reuse one.
_CHECKED_HISTORIES: dict[int, tuple] = {}
_UNCHECKED = object()


@dataclass(frozen=True)
class FootballMatchState:
    """Match snapshot; field position is yards from the offense's own goal line.

    Position 0 is the offense's own goal line and 100 is the opponent's goal
    line. Resolution must use a per-match ``random.Random`` initialized from
    ``random_seed`` rather than module-global randomness.
    """

    team_a: FootballRoster
    team_b: FootballRoster
    random_seed: int
    team_a_score: int
    team_b_score: int
    possession: FootballTeamSide
    down: int
    yards_to_go: float
    offense_field_position: float
    game_clock_seconds: int
    period: int
    status: FootballMatchStatus = FootballMatchStatus.IN_PROGRESS
    awaited_action: FootballAwaitedAction | None = None
    current_drive_defensive_scheme: DefensiveSchemeAction | None = None
    final_result: FootballMatchResult | None = None
    match_events: tuple[FootballMatchEvent, ...] = ()
    team_a_offense_deck: FootballDeckState | None = None
    team_a_defense_deck: FootballDeckState | None = None
    team_b_offense_deck: FootballDeckState | None = None
    team_b_defense_deck: FootballDeckState | None = None
    conversion_team: FootballTeamSide | None = None
    team_a_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = ()
    team_b_coach_upgrades: tuple[FootballCoachUpgradeEffect, ...] = ()
    # The team that received the opening kickoff (it kicks to start period 2).
    # ``None`` means the current possession when the match is created.
    opening_possession: FootballTeamSide | None = None

    def __post_init__(self) -> None:
        if self.opening_possession is None:
            object.__setattr__(self, "opening_possession", self.possession)
        if not isinstance(self.opening_possession, FootballTeamSide):
            raise ValueError("Opening possession must be a FootballTeamSide.")
        if not isinstance(self.team_a, FootballRoster) or not isinstance(
            self.team_b, FootballRoster
        ):
            raise ValueError("Both teams must be FootballRoster objects.")
        if (
            isinstance(self.random_seed, bool)
            or not isinstance(self.random_seed, int)
        ):
            raise ValueError("Random seed must be an integer.")
        _validate_nonnegative_int(self.team_a_score, "Team A score")
        _validate_nonnegative_int(self.team_b_score, "Team B score")
        if not isinstance(self.possession, FootballTeamSide):
            raise ValueError("Possession must be a FootballTeamSide.")
        if (
            isinstance(self.down, bool)
            or not isinstance(self.down, int)
            or not 1 <= self.down <= 4
        ):
            raise ValueError("Down must be an integer from 1 through 4.")
        _validate_finite_number(self.yards_to_go, "Yards to go")
        if self.yards_to_go <= 0:
            raise ValueError("Yards to go must be positive.")
        _validate_finite_number(self.offense_field_position, "Offense field position")
        if not 0 <= self.offense_field_position <= 100:
            raise ValueError("Offense field position must be between 0 and 100.")
        _validate_nonnegative_int(self.game_clock_seconds, "Game clock seconds")
        if (
            isinstance(self.period, bool)
            or not isinstance(self.period, int)
            or self.period < 1
        ):
            raise ValueError("Period must be a positive integer.")
        # The old 15-minute halves and 5-minute overtime periods: a match saved
        # before step 6 keeps its clock (new periods start at 720 / 240 seconds).
        maximum_clock = 900 if self.period <= 2 else 300
        if self.game_clock_seconds > maximum_clock:
            raise ValueError(
                f"Game clock seconds cannot exceed {maximum_clock} in period {self.period}."
            )
        if not isinstance(self.status, FootballMatchStatus):
            raise ValueError("Status must be a FootballMatchStatus.")
        if self.awaited_action is not None and not isinstance(
            self.awaited_action, FootballAwaitedAction
        ):
            raise ValueError("Awaited action must be a FootballAwaitedAction or None.")
        if self.current_drive_defensive_scheme is not None and not isinstance(
            self.current_drive_defensive_scheme, DefensiveSchemeAction
        ):
            raise ValueError(
                "Current defensive scheme must be a DefensiveSchemeAction or None."
            )
        if self.conversion_team is not None and not isinstance(
            self.conversion_team, FootballTeamSide
        ):
            raise ValueError("Conversion team must be a FootballTeamSide or None.")
        if self.final_result is not None and not isinstance(
            self.final_result, FootballMatchResult
        ):
            raise ValueError("Final result must be a FootballMatchResult or None.")
        events = self.match_events
        unchecked = _CHECKED_HISTORIES.get(id(events), _UNCHECKED) is not events
        if unchecked and (not isinstance(events, tuple) or any(
            not isinstance(event, FootballMatchEvent) for event in events
        )):
            raise ValueError("Match events must be an immutable tuple of football events.")
        if any(
            deck is not None and not isinstance(deck, FootballDeckState)
            for deck in (
                self.team_a_offense_deck,
                self.team_a_defense_deck,
                self.team_b_offense_deck,
                self.team_b_defense_deck,
            )
        ):
            raise ValueError("Match decks must be FootballDeckState instances or None.")
        if any(
            not isinstance(upgrades, tuple)
            or any(
                not isinstance(upgrade, FootballCoachUpgradeEffect)
                for upgrade in upgrades
            )
            or len({upgrade.upgrade_id for upgrade in upgrades}) != len(upgrades)
            for upgrades in (
                self.team_a_coach_upgrades,
                self.team_b_coach_upgrades,
            )
        ):
            raise ValueError(
                "Match coach upgrades must be unique immutable effect tuples."
            )
        if unchecked:
            if any(event.sequence != index for index, event in enumerate(events, 1)):
                raise ValueError("Match event sequence numbers must be contiguous.")
            if len(_CHECKED_HISTORIES) >= 64:
                _CHECKED_HISTORIES.clear()
            _CHECKED_HISTORIES[id(events)] = events
        if self.status is FootballMatchStatus.COMPLETED:
            if self.final_result is None or not self.final_result.completed:
                raise ValueError("A completed match must have a completed final result.")
            if self.team_a_score == self.team_b_score:
                raise ValueError("A completed match cannot end in a tie.")
            if (
                self.final_result.team_a_score != self.team_a_score
                or self.final_result.team_b_score != self.team_b_score
            ):
                raise ValueError("Final result scores must match the match state.")
            if self.final_result.winner is not (
                FootballTeamSide.TEAM_A
                if self.team_a_score > self.team_b_score
                else FootballTeamSide.TEAM_B
            ):
                raise ValueError("Final result winner must match the match scores.")
            if self.awaited_action is not None or self.current_drive_defensive_scheme is not None:
                raise ValueError("A completed match cannot await an action or retain a scheme.")
            if self.conversion_team is not None:
                raise ValueError("A completed match cannot await a conversion.")
        elif self.final_result is not None:
            raise ValueError("An in-progress match cannot have a final result.")
        if self.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
            if self.down != 1:
                raise ValueError("A new defensive drive must start on first down.")
            if self.current_drive_defensive_scheme is not None:
                raise ValueError("A new defensive drive cannot already have a scheme.")
        elif self.awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY:
            if self.current_drive_defensive_scheme is None:
                raise ValueError("An active drive must have a defensive scheme.")
        elif self.awaited_action is FootballAwaitedAction.FOURTH_DOWN_DECISION:
            if self.current_drive_defensive_scheme is None:
                raise ValueError("An active drive must have a defensive scheme.")
        elif self.awaited_action is FootballAwaitedAction.CONVERSION:
            if (
                self.conversion_team is None
                or self.conversion_team is not self.possession
                or self.current_drive_defensive_scheme is None
                or self.down != 1
                or self.yards_to_go != 2.0
                or self.offense_field_position != 98.0
            ):
                raise ValueError(
                    "A conversion must identify its team and use the two-yard line."
                )
        elif self.conversion_team is not None:
            raise ValueError("A conversion team is only valid while awaiting a conversion.")
        if (
            self.awaited_action is FootballAwaitedAction.FOURTH_DOWN_DECISION
            and self.down != 4
        ):
            raise ValueError("A fourth-down decision must be awaited on fourth down.")


# -- save data for match history and match state ---------------------------------
#
# Match events and play results are the bulk of a mid-match save, so fields
# that hold their default value are omitted and an event's sequence number is
# implied by its position in the history.


