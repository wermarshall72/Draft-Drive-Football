"""Football enums and lookup tables: positions, sides, awaited actions, perk kinds, card families,
coach-upgrade effects, plays, defense calls, and what a call does to a play."""

from dataclasses import dataclass
from enum import Enum
from math import isfinite
from numbers import Real
from types import MappingProxyType
from typing import Any

from src.engine.save_data import lookup


def _validate_name(value: str, field_name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")


def _validate_finite_number(value: Real, field_name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{field_name} must be a finite number.")
    try:
        finite = isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError(f"{field_name} must be a finite number.")


def _validate_nonnegative_int(value: int, field_name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer.")


class FootballPosition(str, Enum):
    QB = "QB"
    RB = "RB"
    WR = "WR"
    O_LINE = "O_LINE"
    D_LINE = "D_LINE"
    LINEBACKERS = "LINEBACKERS"
    CORNERBACKS = "CORNERBACKS"
    SAFETIES = "SAFETIES"


class FootballTeamSide(str, Enum):
    TEAM_A = "team_a"
    TEAM_B = "team_b"


class FootballMatchStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class FootballAwaitedAction(str, Enum):
    OFFENSIVE_PLAY = "offensive_play"
    DEFENSIVE_SCHEME = "defensive_scheme"
    FOURTH_DOWN_DECISION = "fourth_down_decision"
    CONVERSION = "conversion"
    # The coin toss (plan step 15): Team A (the human) calls it, then the winner
    # chooses. Before the opening kickoff and again before overtime.
    COIN_TOSS = "coin_toss"
    TOSS_CHOICE = "toss_choice"


class FootballConversionAction(str, Enum):
    EXTRA_POINT = "extra_point"
    TWO_POINT = "two_point"


class FootballAutomaticAction(str, Enum):
    KICKOFF = "kickoff"


class FootballCoinTossAction(str, Enum):
    """A coin-toss call (Team A's) or the toss winner's choice.

    The opening toss winner chooses RECEIVE (the opening kickoff) or KICK
    (receive to start the second half); the overtime toss winner chooses
    OFFENSE_FIRST or DEFENSE_FIRST for round 1 (the order alternates after).
    """

    CALL_HEADS = "call_heads"
    CALL_TAILS = "call_tails"
    RECEIVE = "receive"
    KICK = "kick"
    OFFENSE_FIRST = "offense_first"
    DEFENSE_FIRST = "defense_first"


TOSS_CALLS = frozenset((FootballCoinTossAction.CALL_HEADS, FootballCoinTossAction.CALL_TAILS))
OPENING_TOSS_CHOICES = (FootballCoinTossAction.RECEIVE, FootballCoinTossAction.KICK)
OVERTIME_TOSS_CHOICES = (FootballCoinTossAction.OFFENSE_FIRST, FootballCoinTossAction.DEFENSE_FIRST)
COIN_SIDES = ("heads", "tails")


class FootballPerkDecision(str, Enum):
    """The defense's answer to a Green Dog offer (perk L6, removed in plan step
    22G). Kept only so older saved match events still load and replay; nothing
    records a new one."""

    GREEN_DOG_SWAP = "green_dog_swap"
    GREEN_DOG_DECLINE = "green_dog_decline"


class FootballPlayerPerkKind(str, Enum):
    """One specialist player perk; each specialist player type owns exactly one."""

    HOT_HAND = "hot_hand"
    OPTION_LEDGER = "option_ledger"
    HURRY_UP_CAPTAIN = "hurry_up_captain"
    WAKES_UP_LATE = "wakes_up_late"
    POCKET_PRESENCE = "pocket_presence"
    CLOSER = "closer"
    CHECKDOWN = "checkdown"
    MOMENTUM = "momentum"
    ORBIT_BREAKAWAY = "orbit_breakaway"
    OUTLET_REPEAT = "outlet_repeat"
    DOWNHILL = "downhill"
    FALL_FORWARD = "fall_forward"
    DECOY = "decoy"
    CONTESTED_CATCH = "contested_catch"
    MOVE_THE_STICKS = "move_the_sticks"
    MOTION_JUMP = "motion_jump"
    PYLON_REACH = "pylon_reach"
    RELEASE_READ = "release_read"
    PASS_PRO = "pass_pro"
    TEMPO_READ = "tempo_read"
    FOUR_MINUTE_DRILL = "four_minute_drill"
    PULL_LEAD = "pull_lead"
    SCREEN_WALL = "screen_wall"
    BREATHING_ROOM = "breathing_room"
    FRESH_LEGS = "fresh_legs"
    EDGE_SET = "edge_set"
    CONTAIN = "contain"
    COLLAPSE = "collapse"
    KICK_RUSH = "kick_rush"
    STUNT_SACK = "stunt_sack"
    FIT_AND_SHED = "fit_and_shed"
    CAPTAINS_ADJUSTMENT = "captains_adjustment"
    HOLD_THE_LINE = "hold_the_line"
    READ_KEYS = "read_keys"
    SHORT_FIELD = "short_field"
    GROWS_EACH_WEEK = "grows_each_week"
    KEEP_IT_INBOUNDS = "keep_it_inbounds"
    SIDELINE_HELP = "sideline_help"
    NICKEL_LOCK = "nickel_lock"
    BRACKET = "bracket"
    DEEP_LOCK = "deep_lock"
    INSPIRE = "inspire"
    LAST_LINE = "last_line"
    SAFETY_BLITZ = "safety_blitz"
    DOWNHILL_FILL = "downhill_fill"
    TIP_DRILL = "tip_drill"
    SUDDEN_CHANGE = "sudden_change"
    RANGE_DENIAL = "range_denial"
    # Very Rare Transfer perks (docs/transfers-proposal.md §4), one per position.
    SHORT_MEMORY = "short_memory"
    SECOND_GEAR = "second_gear"
    SPECTACULAR_GRAB = "spectacular_grab"
    PUSH_THE_PILE = "push_the_pile"
    WRECKING_BALL = "wrecking_ball"
    FILM_STUDY = "film_study"
    HOUSE_CALL = "house_call"
    ANGLE_TACKLE = "angle_tackle"


class FootballCardUpgrade(str, Enum):
    """A permanent upgrade bought for one owned play or defense-call copy (plan
    step 22G). A copy can hold each once, in this order."""

    POWER = "power"  # the card's lead +3 power when it is played / in force
    NO_TIRE = "no_tire"  # its lead loses no bars when it is played / in force


class FootballTransferTier(str, Enum):
    """A Transfer player's tier (docs/transfers-proposal.md); None for drafted players."""

    RARE = "rare"
    VERY_RARE = "very_rare"


class FootballTurnoverType(str, Enum):
    INTERCEPTION = "interception"
    FUMBLE = "fumble"


class FootballCardFamily(str, Enum):
    """The four plays. A play card runs one; a defense call stops one."""

    INSIDE_RUN = "inside_run"
    OUTSIDE_RUN = "outside_run"
    SHORT_PASS = "short_pass"
    DEEP_PASS = "deep_pass"

    @property
    def label(self) -> str:
        return self.value.replace("_", " ").title()

    @property
    def is_run(self) -> bool:
        return self in RUN_FAMILIES


RUN_FAMILIES = frozenset((FootballCardFamily.INSIDE_RUN, FootballCardFamily.OUTSIDE_RUN))
PASS_FAMILIES = frozenset((FootballCardFamily.SHORT_PASS, FootballCardFamily.DEEP_PASS))
# The safe play of each type; the other one gains more on average but misses more often.
SAFE_FAMILIES = frozenset((FootballCardFamily.INSIDE_RUN, FootballCardFamily.SHORT_PASS))


class FootballStopResult(str, Enum):
    """What the defense's call does to a play: the exact play is a big stop, the other
    play of the same type (run or pass) a small stop, and the wrong type leaves it open."""

    OPEN = "open"
    SMALL_STOP = "small_stop"
    BIG_STOP = "big_stop"

    @property
    def level(self) -> int:
        """0 open, 1 small stop, 2 big stop: the column of a play's profile numbers."""
        return _STOP_LEVELS[self]


_STOP_LEVELS = {result: level for level, result in enumerate(FootballStopResult)}


class FootballCoachUpgradeKind(str, Enum):
    OFFENSE_POWER_BOOST = "offense_power_boost"
    DEFENSE_POWER_BOOST = "defense_power_boost"
    OFFENSE_STAMINA_BOOST = "offense_stamina_boost"
    DEFENSE_STAMINA_BOOST = "defense_stamina_boost"
    OFFENSIVE_PLAY_CLOCK_DELTA = "offensive_play_clock_delta"
    OFFENSIVE_FAMILY_YARDAGE_DELTA = "offensive_family_yardage_delta"
    INTERCEPTION_RISK_REDUCTION = "interception_risk_reduction"
    # Plan step 22F.
    HALFTIME_TRAILING_POWER = "halftime_trailing_power"
    FOURTH_DOWN_PLAY = "fourth_down_play"
    OFFENSE_POWER_FLOOR = "offense_power_floor"
    DEFENSE_POWER_FLOOR = "defense_power_floor"
    FAMILY_VARIETY_YARDS = "family_variety_yards"
    OFFENSIVE_IDENTITY_YARDS = "offensive_identity_yards"
    DEFENSIVE_IDENTITY_YARDS = "defensive_identity_yards"
    # Plan step 22K. SPECIAL_TEAMS is one coach with three kicking effects: its
    # magnitude is the return yards, the rest are constants in football_rules.py.
    SPECIAL_TEAMS = "special_teams"
    FAMILY_SWITCH_YARDS = "family_switch_yards"
    DRIVE_FIRST_DOWN_YARDS = "drive_first_down_yards"
    SMALL_PLAYBOOK_YARDS = "small_playbook_yards"
    SAVED_AP_POWER = "saved_ap_power"
    WIN_STREAK_POWER = "win_streak_power"
    OTHER_COACHES_POWER = "other_coaches_power"


@dataclass(frozen=True)
class FootballCoachUpgradeEffect:
    """A typed, run-owned coach effect consumed by the shop and match engine."""

    upgrade_id: str
    kind: FootballCoachUpgradeKind
    magnitude: float
    family: FootballCardFamily | None = None

    def __post_init__(self) -> None:
        _validate_name(self.upgrade_id, "Coach upgrade identifier")
        if not isinstance(self.kind, FootballCoachUpgradeKind):
            raise ValueError("Coach upgrade kind must be a FootballCoachUpgradeKind.")
        if isinstance(self.magnitude, bool):
            raise ValueError("Coach upgrade magnitude must be numeric.")
        _validate_finite_number(self.magnitude, "Coach upgrade magnitude")
        if self.kind in (
            FootballCoachUpgradeKind.OFFENSIVE_PLAY_CLOCK_DELTA,
            FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
        ):
            if self.magnitude == 0:
                raise ValueError("Coach upgrade magnitude must not be zero.")
        elif self.magnitude <= 0:
            raise ValueError("Coach upgrade magnitude must be positive.")
        if self.kind in (
            FootballCoachUpgradeKind.OFFENSE_POWER_FLOOR,
            FootballCoachUpgradeKind.DEFENSE_POWER_FLOOR,
        ) and self.magnitude > 1:
            raise ValueError("A power floor is a share of power, at most 1.")
        family_required = self.kind is FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA
        if family_required != (self.family is not None):
            raise ValueError(
                "Only family-specific coach upgrades may specify a card family."
            )
        if self.family is not None and not isinstance(self.family, FootballCardFamily):
            raise ValueError("Coach upgrade family must be a FootballCardFamily.")

    def to_save_data(self) -> str:
        """Saved by its stable upgrade ID; magnitudes come from the current catalog."""
        return self.upgrade_id

    @classmethod
    def from_save_data(cls, data: Any) -> "FootballCoachUpgradeEffect":
        from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG

        effects = {
            card.coach_upgrade_effect.upgrade_id: card.coach_upgrade_effect
            for card in COACH_UPGRADE_CATALOG
            if card.coach_upgrade_effect is not None
        }
        return lookup(effects, data, "coach upgrade")


class FootballCardEffect(str, Enum):
    """A play's or defense call's situational effect (plan step 22D). Plain cards
    have none. Rules: ``football_card_effects``; docs/rules/plays.md and defense.md."""

    LATER_DOWNS = "later_downs"
    TWO_MINUTE = "two_minute"
    RED_ZONE = "red_zone"
    COMEBACK = "comeback"
    STRONG_EARLY = "strong_early"
    THIRD_DOWN = "third_down"
    # Plan step 22E (counts rebuilt from match events; nothing saved).
    GROWS = "grows"
    PUNISHES_REPEATS = "punishes_repeats"
    STAYS_UP = "stays_up"
    FIRST_DOWNS = "first_downs"
    TIRES = "tires"

    @property
    def defensive(self) -> bool:
        return self in (
            FootballCardEffect.STRONG_EARLY,
            FootballCardEffect.THIRD_DOWN,
            FootballCardEffect.PUNISHES_REPEATS,
            FootballCardEffect.STAYS_UP,
            FootballCardEffect.FIRST_DOWNS,
            FootballCardEffect.TIRES,
        )


OFFENSIVE_LEADS = (
    FootballPosition.QB, FootballPosition.RB, FootballPosition.WR, FootballPosition.O_LINE,
)
DEFENSIVE_LEADS = (
    FootballPosition.D_LINE, FootballPosition.LINEBACKERS,
    FootballPosition.CORNERBACKS, FootballPosition.SAFETIES,
)
# A lead's name inside a card id. Saves store card ids: never change these.
_LEAD_IDS = MappingProxyType({
    FootballPosition.QB: "qb", FootballPosition.RB: "rb",
    FootballPosition.WR: "wr", FootballPosition.O_LINE: "ol",
    FootballPosition.D_LINE: "dl", FootballPosition.LINEBACKERS: "lb",
    FootballPosition.CORNERBACKS: "cb", FootballPosition.SAFETIES: "s",
})


@dataclass(frozen=True)
class FootballCardKey:
    """What a play or defense-call card is: its play, its lead, and its version."""

    family: FootballCardFamily  # the play it runs, or stops
    lead: FootballPosition
    effect: FootballCardEffect | None = None  # None on the plain card


def _card_keys(leads, defensive: bool) -> dict[str, FootballCardKey]:
    """Card id -> key for every play (``inside_run_rb``, ``inside_run_rb_grows``) or
    call (``stop_inside_run_dl``, ``stop_inside_run_dl_tires``), plain cards first."""
    prefix = "stop_" if defensive else ""
    versions = (None, *(e for e in FootballCardEffect if e.defensive is defensive))
    return {
        f"{prefix}{family.value}_{_LEAD_IDS[lead]}" + (f"_{effect.value}" if effect else ""):
            FootballCardKey(family, lead, effect)
        for effect in versions for family in FootballCardFamily for lead in leads
    }


_PLAY_KEYS = _card_keys(OFFENSIVE_LEADS, False)
_CALL_KEYS = _card_keys(DEFENSIVE_LEADS, True)

# One member per card, named like its id in capitals (``INSIDE_RUN_RB``).
OffensivePlayAction = Enum(
    "OffensivePlayAction", {card_id.upper(): card_id for card_id in _PLAY_KEYS},
    type=str, module=__name__,
)
DefensiveSchemeAction = Enum(
    "DefensiveSchemeAction", {card_id.upper(): card_id for card_id in _CALL_KEYS},
    type=str, module=__name__,
)
PLAY_KEYS = MappingProxyType({OffensivePlayAction(card_id): key for card_id, key in _PLAY_KEYS.items()})
CALL_KEYS = MappingProxyType({DefensiveSchemeAction(card_id): key for card_id, key in _CALL_KEYS.items()})
_PLAIN_CALLS = {
    (key.family, key.lead): call for call, key in CALL_KEYS.items() if key.effect is None
}


_PLAIN_PLAYS = {
    (key.family, key.lead): play for play, key in PLAY_KEYS.items() if key.effect is None
}


def plain_play(play: OffensivePlayAction) -> OffensivePlayAction:
    """The plain version of ``play``: the same play and lead."""
    key = PLAY_KEYS[play]
    return _PLAIN_PLAYS[key.family, key.lead]


def plain_call(call: DefensiveSchemeAction) -> DefensiveSchemeAction:
    """The plain version of ``call``: the same play stopped by the same lead."""
    key = CALL_KEYS[call]
    return _PLAIN_CALLS[key.family, key.lead]


# What an empty hand falls back to.
FALLBACK_PLAY = OffensivePlayAction.INSIDE_RUN_RB
FALLBACK_CALL = DefensiveSchemeAction.STOP_INSIDE_RUN_DL


class FootballBonusCardAction(str, Enum):
    OFFENSIVE_DRAW = "offensive_draw"
    DEFENSIVE_DRAW = "defensive_draw"
    OPPONENT_DISCARD = "opponent_discard"
    OFFENSIVE_DRAW_DISCARD = "offensive_draw_discard"
    DEFENSIVE_DRAW_DISCARD = "defensive_draw_discard"
    CHALLENGE = "challenge"
    BREATHER = "breather"
    WATER_BREAK = "water_break"
    SECOND_WIND = "second_wind"


class FootballFourthDownAction(str, Enum):
    GO_FOR_IT = "go_for_it"
    PUNT = "punt"
    FIELD_GOAL = "field_goal"


OFFENSIVE_PLAY_FAMILIES = MappingProxyType({play: key.family for play, key in PLAY_KEYS.items()})
DEFENSIVE_SCHEME_FAMILIES = MappingProxyType({call: key.family for call, key in CALL_KEYS.items()})


def family_stop_result(
    stopped: FootballCardFamily, played: FootballCardFamily,
) -> FootballStopResult:
    """What a call that stops ``stopped`` does to the play ``played``."""
    if stopped is played:
        return FootballStopResult.BIG_STOP
    if stopped.is_run is played.is_run:
        return FootballStopResult.SMALL_STOP
    return FootballStopResult.OPEN


def stop_result(scheme: DefensiveSchemeAction, play: OffensivePlayAction) -> FootballStopResult:
    if not isinstance(play, OffensivePlayAction):
        raise ValueError(f"Unsupported play: {play!r}")
    if not isinstance(scheme, DefensiveSchemeAction):
        raise ValueError(f"Unsupported scheme: {scheme!r}")
    return family_stop_result(DEFENSIVE_SCHEME_FAMILIES[scheme], OFFENSIVE_PLAY_FAMILIES[play])
