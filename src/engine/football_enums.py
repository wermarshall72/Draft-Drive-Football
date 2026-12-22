"""Football enums and lookup tables: positions, sides, awaited actions, perk kinds, card families,
coach-upgrade effects, plays, schemes, and their matchups."""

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

    POWER = "power"  # both of the card's players +3 power when it is played / in force
    NO_TIRE = "no_tire"  # its players lose no bars when it is played / in force


class FootballTransferTier(str, Enum):
    """A Transfer player's tier (docs/transfers-proposal.md); None for drafted players."""

    RARE = "rare"
    VERY_RARE = "very_rare"


class FootballTurnoverType(str, Enum):
    INTERCEPTION = "interception"
    FUMBLE = "fumble"


class FootballCardFamily(str, Enum):
    TOSS_RUN = "toss_run"
    OPTION = "option"
    INSIDE_RUN = "inside_run"
    SCREEN_PASS = "screen_pass"
    PA_PASS = "pa_pass"
    DEEP_PASS = "deep_pass"

    @property
    def label(self) -> str:
        return {
            FootballCardFamily.TOSS_RUN: "Toss Run",
            FootballCardFamily.OPTION: "Option",
            FootballCardFamily.INSIDE_RUN: "Inside Run",
            FootballCardFamily.SCREEN_PASS: "Screen Pass",
            FootballCardFamily.PA_PASS: "Play-Action Pass",
            FootballCardFamily.DEEP_PASS: "Deep Pass",
        }[self]

    @property
    def is_run(self) -> bool:
        return self in RUN_FAMILIES


RUN_FAMILIES = frozenset((
    FootballCardFamily.TOSS_RUN, FootballCardFamily.OPTION, FootballCardFamily.INSIDE_RUN,
))
PASS_FAMILIES = frozenset(
    family for family in FootballCardFamily if family not in RUN_FAMILIES
)


class FootballCoachUpgradeKind(str, Enum):
    OFFENSE_POWER_BOOST = "offense_power_boost"
    DEFENSE_POWER_BOOST = "defense_power_boost"
    OFFENSE_VOLATILITY_REDUCTION = "offense_volatility_reduction"
    DEFENSE_VOLATILITY_REDUCTION = "defense_volatility_reduction"
    OFFENSE_STAMINA_BOOST = "offense_stamina_boost"
    DEFENSE_STAMINA_BOOST = "defense_stamina_boost"
    FUTURE_SHOP_AP = "future_shop_ap"
    OFFENSIVE_PLAY_CLOCK_DELTA = "offensive_play_clock_delta"
    OFFENSIVE_FAMILY_YARDAGE_DELTA = "offensive_family_yardage_delta"
    INTERCEPTION_RISK_REDUCTION = "interception_risk_reduction"
    FIELD_GOAL_ACCURACY_BONUS = "field_goal_accuracy_bonus"
    BLOCKED_KICK_RISK_REDUCTION = "blocked_kick_risk_reduction"
    PUNT_RETURN_YARDS_BONUS = "punt_return_yards_bonus"
    KICKOFF_RETURN_YARDS_BONUS = "kickoff_return_yards_bonus"
    BYE_WEEK = "bye_week"
    # Plan step 22F.
    HALFTIME_TRAILING_POWER = "halftime_trailing_power"
    FOURTH_DOWN_PLAY = "fourth_down_play"
    OFFENSE_POWER_FLOOR = "offense_power_floor"
    DEFENSE_POWER_FLOOR = "defense_power_floor"
    FAMILY_VARIETY_YARDS = "family_variety_yards"
    OFFENSIVE_IDENTITY_YARDS = "offensive_identity_yards"
    DEFENSIVE_IDENTITY_YARDS = "defensive_identity_yards"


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
        if self.kind is FootballCoachUpgradeKind.BYE_WEEK:
            if self.magnitude != 0:
                raise ValueError("Bye Week must not have a numeric match effect.")
        elif self.kind in (
            FootballCoachUpgradeKind.OFFENSIVE_PLAY_CLOCK_DELTA,
            FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
        ):
            if self.magnitude == 0:
                raise ValueError("Coach upgrade magnitude must not be zero.")
        elif self.magnitude <= 0:
            raise ValueError("Coach upgrade magnitude must be positive.")
        if self.kind is FootballCoachUpgradeKind.FUTURE_SHOP_AP and (
            self.magnitude <= 0 or int(self.magnitude) != self.magnitude
        ):
            raise ValueError("Future-shop AP bonuses must be positive whole numbers.")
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


class OffensivePlayAction(str, Enum):
    TOSS_RUN = "toss_run"
    POWER_TOSS = "power_toss"
    JET_SWEEP = "jet_sweep"
    PITCH_SWEEP = "pitch_sweep"
    STRETCH_TOSS = "stretch_toss"
    CRACK_TOSS = "crack_toss"
    READ_OPTION = "read_option"
    ZONE_READ = "zone_read"
    SPEED_OPTION = "speed_option"
    QB_SNEAK = "qb_sneak"
    BOOTLEG_KEEPER = "bootleg_keeper"
    QB_KEEPER_PA = "qb_keeper_pa"
    RB_RUN = "rb_run"
    INSIDE_ZONE = "inside_zone"
    COUNTER_RUN = "counter_run"
    POWER_RUN = "power_run"
    TRAP_RUN = "trap_run"
    DRAW_PLAY = "draw_play"
    SCREEN_PASS = "screen_pass"
    BUBBLE_SCREEN = "bubble_screen"
    TUNNEL_SCREEN = "tunnel_screen"
    RB_SCREEN = "rb_screen"
    WR_SCREEN = "wr_screen"
    DELAY_SCREEN = "delay_screen"
    PA_PASS = "pa_pass"
    BOOT_FLOOD = "boot_flood"
    POST_WHEEL = "post_wheel"
    PA_CROSSER = "pa_crosser"
    PA_DIG = "pa_dig"
    MAX_PROTECT_SHOT = "max_protect_shot"
    DEEP_PASS = "deep_pass"
    GO_ROUTE = "go_route"
    POST_ROUTE = "post_route"
    CORNER_ROUTE = "corner_route"
    DOUBLE_MOVE = "double_move"
    GO_BALL = "go_ball"
    # Plan step 22D card cycles (Uncommon later downs and red zone, Rare two-minute
    # and comeback), one per family; ``FootballCardEffect`` names each effect.
    THIRD_DOWN_TOSS = "third_down_toss"
    HURRY_UP_SWEEP = "hurry_up_sweep"
    GOAL_LINE_PITCH = "goal_line_pitch"
    COMEBACK_SWEEP = "comeback_sweep"
    SHORT_YARDAGE_KEEPER = "short_yardage_keeper"
    HURRY_UP_OPTION = "hurry_up_option"
    GOAL_LINE_OPTION = "goal_line_option"
    RALLY_OPTION = "rally_option"
    FOURTH_DOWN_DIVE = "fourth_down_dive"
    HURRY_UP_DRAW = "hurry_up_draw"
    GOAL_LINE_PLUNGE = "goal_line_plunge"
    RALLY_RUN = "rally_run"
    THIRD_DOWN_SCREEN = "third_down_screen"
    HURRY_UP_SCREEN = "hurry_up_screen"
    RED_ZONE_SCREEN = "red_zone_screen"
    COMEBACK_SCREEN = "comeback_screen"
    THIRD_DOWN_PLAY_ACTION = "third_down_play_action"
    HURRY_UP_BOOT = "hurry_up_boot"
    RED_ZONE_PLAY_ACTION = "red_zone_play_action"
    COMEBACK_PLAY_ACTION = "comeback_play_action"
    THIRD_AND_LONG_SHOT = "third_and_long_shot"
    TWO_MINUTE_BOMB = "two_minute_bomb"
    FADE_ROUTE = "fade_route"
    HAIL_MARY = "hail_mary"
    # Plan step 22E: Rare grows-each-time-you-run-it plays, one per family.
    STAPLE_TOSS = "staple_toss"
    STAPLE_OPTION = "staple_option"
    STAPLE_DIVE = "staple_dive"
    STAPLE_SCREEN = "staple_screen"
    STAPLE_PLAY_FAKE = "staple_play_fake"
    STAPLE_SHOT = "staple_shot"


class DefensiveSchemeAction(str, Enum):
    RB_RUN = "rb_run"
    SCREEN_PASS = "screen_pass"
    PA_PASS = "pa_pass"
    SHORT_PASS = "short_pass"
    MEDIUM_PASS = "medium_pass"
    DEEP_PASS = "deep_pass"
    GOAL_LINE_FRONT = "goal_line_front"
    COVER_TWO_SHELL = "cover_two_shell"
    FIRE_ZONE_BLITZ = "fire_zone_blitz"
    SPILL_FRONT = "spill_front"
    PERIMETER_CHECK = "perimeter_check"
    READ_REACT = "read_react"
    NICKEL_UNDER = "nickel_under"
    TWO_HIGH_PRESSURE = "two_high_pressure"
    QUARTERS_COVERAGE = "quarters_coverage"
    BEAR_FRONT = "bear_front"
    MAN_PRESS = "man_press"
    SCREEN_BLITZ = "screen_blitz"
    ROBBER_COVERAGE = "robber_coverage"
    SINKING_ZONE = "sinking_zone"
    TWO_MAN_UNDER = "two_man_under"
    HOT_BLITZ = "hot_blitz"
    THREE_DEEP_BLITZ = "three_deep_blitz"
    PREVENT_COVERAGE = "prevent_coverage"
    # Plan step 22D call cycles (both Uncommon), one per family stopped.
    OPENING_EDGE = "opening_edge"
    THIRD_DOWN_EDGE = "third_down_edge"
    OPENING_SPY = "opening_spy"
    THIRD_DOWN_SPY = "third_down_spy"
    OPENING_FRONT = "opening_front"
    SHORT_YARDAGE_FRONT = "short_yardage_front"
    OPENING_SCREEN_JUMP = "opening_screen_jump"
    THIRD_DOWN_SCREEN_JUMP = "third_down_screen_jump"
    OPENING_ROBBER = "opening_robber"
    THIRD_DOWN_ROBBER = "third_down_robber"
    OPENING_SHELL = "opening_shell"
    THIRD_AND_LONG_SHELL = "third_and_long_shell"
    # Plan step 22E call cycles, one per family stopped: punishes repeats
    # (Uncommon), stays up and stronger when they convert (Rare), tires the rival
    # (Very Rare).
    SCOUTED_EDGE = "scouted_edge"
    SCOUTED_SPY = "scouted_spy"
    SCOUTED_FRONT = "scouted_front"
    SCOUTED_SCREEN = "scouted_screen"
    SCOUTED_ROBBER = "scouted_robber"
    SCOUTED_SHELL = "scouted_shell"
    IRON_EDGE = "iron_edge"
    IRON_SPY = "iron_spy"
    IRON_FRONT = "iron_front"
    IRON_SCREEN = "iron_screen"
    IRON_ROBBER = "iron_robber"
    IRON_SHELL = "iron_shell"
    GRUDGE_EDGE = "grudge_edge"
    GRUDGE_SPY = "grudge_spy"
    GRUDGE_FRONT = "grudge_front"
    GRUDGE_SCREEN = "grudge_screen"
    GRUDGE_ROBBER = "grudge_robber"
    GRUDGE_SHELL = "grudge_shell"
    GRIND_EDGE = "grind_edge"
    GRIND_SPY = "grind_spy"
    GRIND_FRONT = "grind_front"
    GRIND_SCREEN = "grind_screen"
    GRIND_ROBBER = "grind_robber"
    GRIND_SHELL = "grind_shell"


class FootballCardEffect(str, Enum):
    """A play's or defense call's situational effect (plan step 22D). Common cards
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


OFFENSIVE_PLAY_FAMILIES = MappingProxyType(
    {
        OffensivePlayAction.TOSS_RUN: FootballCardFamily.TOSS_RUN,
        OffensivePlayAction.POWER_TOSS: FootballCardFamily.TOSS_RUN,
        OffensivePlayAction.JET_SWEEP: FootballCardFamily.TOSS_RUN,
        OffensivePlayAction.PITCH_SWEEP: FootballCardFamily.TOSS_RUN,
        OffensivePlayAction.STRETCH_TOSS: FootballCardFamily.TOSS_RUN,
        OffensivePlayAction.CRACK_TOSS: FootballCardFamily.TOSS_RUN,
        OffensivePlayAction.READ_OPTION: FootballCardFamily.OPTION,
        OffensivePlayAction.ZONE_READ: FootballCardFamily.OPTION,
        OffensivePlayAction.SPEED_OPTION: FootballCardFamily.OPTION,
        OffensivePlayAction.QB_SNEAK: FootballCardFamily.OPTION,
        OffensivePlayAction.BOOTLEG_KEEPER: FootballCardFamily.OPTION,
        OffensivePlayAction.QB_KEEPER_PA: FootballCardFamily.OPTION,
        OffensivePlayAction.RB_RUN: FootballCardFamily.INSIDE_RUN,
        OffensivePlayAction.INSIDE_ZONE: FootballCardFamily.INSIDE_RUN,
        OffensivePlayAction.COUNTER_RUN: FootballCardFamily.INSIDE_RUN,
        OffensivePlayAction.POWER_RUN: FootballCardFamily.INSIDE_RUN,
        OffensivePlayAction.TRAP_RUN: FootballCardFamily.INSIDE_RUN,
        OffensivePlayAction.DRAW_PLAY: FootballCardFamily.INSIDE_RUN,
        OffensivePlayAction.SCREEN_PASS: FootballCardFamily.SCREEN_PASS,
        OffensivePlayAction.BUBBLE_SCREEN: FootballCardFamily.SCREEN_PASS,
        OffensivePlayAction.TUNNEL_SCREEN: FootballCardFamily.SCREEN_PASS,
        OffensivePlayAction.RB_SCREEN: FootballCardFamily.SCREEN_PASS,
        OffensivePlayAction.WR_SCREEN: FootballCardFamily.SCREEN_PASS,
        OffensivePlayAction.DELAY_SCREEN: FootballCardFamily.SCREEN_PASS,
        OffensivePlayAction.PA_PASS: FootballCardFamily.PA_PASS,
        OffensivePlayAction.BOOT_FLOOD: FootballCardFamily.PA_PASS,
        OffensivePlayAction.POST_WHEEL: FootballCardFamily.PA_PASS,
        OffensivePlayAction.PA_CROSSER: FootballCardFamily.PA_PASS,
        OffensivePlayAction.PA_DIG: FootballCardFamily.PA_PASS,
        OffensivePlayAction.MAX_PROTECT_SHOT: FootballCardFamily.PA_PASS,
        OffensivePlayAction.DEEP_PASS: FootballCardFamily.DEEP_PASS,
        OffensivePlayAction.GO_ROUTE: FootballCardFamily.DEEP_PASS,
        OffensivePlayAction.POST_ROUTE: FootballCardFamily.DEEP_PASS,
        OffensivePlayAction.CORNER_ROUTE: FootballCardFamily.DEEP_PASS,
        OffensivePlayAction.DOUBLE_MOVE: FootballCardFamily.DEEP_PASS,
        OffensivePlayAction.GO_BALL: FootballCardFamily.DEEP_PASS,
        OffensivePlayAction.THIRD_DOWN_TOSS: FootballCardFamily.TOSS_RUN,
        OffensivePlayAction.HURRY_UP_SWEEP: FootballCardFamily.TOSS_RUN,
        OffensivePlayAction.GOAL_LINE_PITCH: FootballCardFamily.TOSS_RUN,
        OffensivePlayAction.COMEBACK_SWEEP: FootballCardFamily.TOSS_RUN,
        OffensivePlayAction.SHORT_YARDAGE_KEEPER: FootballCardFamily.OPTION,
        OffensivePlayAction.HURRY_UP_OPTION: FootballCardFamily.OPTION,
        OffensivePlayAction.GOAL_LINE_OPTION: FootballCardFamily.OPTION,
        OffensivePlayAction.RALLY_OPTION: FootballCardFamily.OPTION,
        OffensivePlayAction.FOURTH_DOWN_DIVE: FootballCardFamily.INSIDE_RUN,
        OffensivePlayAction.HURRY_UP_DRAW: FootballCardFamily.INSIDE_RUN,
        OffensivePlayAction.GOAL_LINE_PLUNGE: FootballCardFamily.INSIDE_RUN,
        OffensivePlayAction.RALLY_RUN: FootballCardFamily.INSIDE_RUN,
        OffensivePlayAction.THIRD_DOWN_SCREEN: FootballCardFamily.SCREEN_PASS,
        OffensivePlayAction.HURRY_UP_SCREEN: FootballCardFamily.SCREEN_PASS,
        OffensivePlayAction.RED_ZONE_SCREEN: FootballCardFamily.SCREEN_PASS,
        OffensivePlayAction.COMEBACK_SCREEN: FootballCardFamily.SCREEN_PASS,
        OffensivePlayAction.THIRD_DOWN_PLAY_ACTION: FootballCardFamily.PA_PASS,
        OffensivePlayAction.HURRY_UP_BOOT: FootballCardFamily.PA_PASS,
        OffensivePlayAction.RED_ZONE_PLAY_ACTION: FootballCardFamily.PA_PASS,
        OffensivePlayAction.COMEBACK_PLAY_ACTION: FootballCardFamily.PA_PASS,
        OffensivePlayAction.THIRD_AND_LONG_SHOT: FootballCardFamily.DEEP_PASS,
        OffensivePlayAction.TWO_MINUTE_BOMB: FootballCardFamily.DEEP_PASS,
        OffensivePlayAction.FADE_ROUTE: FootballCardFamily.DEEP_PASS,
        OffensivePlayAction.HAIL_MARY: FootballCardFamily.DEEP_PASS,
        OffensivePlayAction.STAPLE_TOSS: FootballCardFamily.TOSS_RUN,
        OffensivePlayAction.STAPLE_OPTION: FootballCardFamily.OPTION,
        OffensivePlayAction.STAPLE_DIVE: FootballCardFamily.INSIDE_RUN,
        OffensivePlayAction.STAPLE_SCREEN: FootballCardFamily.SCREEN_PASS,
        OffensivePlayAction.STAPLE_PLAY_FAKE: FootballCardFamily.PA_PASS,
        OffensivePlayAction.STAPLE_SHOT: FootballCardFamily.DEEP_PASS,
    }
)

DEFENSIVE_SCHEME_FAMILIES = MappingProxyType(
    {
        DefensiveSchemeAction.SHORT_PASS: FootballCardFamily.TOSS_RUN,
        DefensiveSchemeAction.NICKEL_UNDER: FootballCardFamily.TOSS_RUN,
        DefensiveSchemeAction.TWO_MAN_UNDER: FootballCardFamily.TOSS_RUN,
        DefensiveSchemeAction.HOT_BLITZ: FootballCardFamily.TOSS_RUN,
        DefensiveSchemeAction.MEDIUM_PASS: FootballCardFamily.OPTION,
        DefensiveSchemeAction.FIRE_ZONE_BLITZ: FootballCardFamily.OPTION,
        DefensiveSchemeAction.TWO_HIGH_PRESSURE: FootballCardFamily.OPTION,
        DefensiveSchemeAction.THREE_DEEP_BLITZ: FootballCardFamily.OPTION,
        DefensiveSchemeAction.RB_RUN: FootballCardFamily.INSIDE_RUN,
        DefensiveSchemeAction.GOAL_LINE_FRONT: FootballCardFamily.INSIDE_RUN,
        DefensiveSchemeAction.SPILL_FRONT: FootballCardFamily.INSIDE_RUN,
        DefensiveSchemeAction.BEAR_FRONT: FootballCardFamily.INSIDE_RUN,
        DefensiveSchemeAction.SCREEN_PASS: FootballCardFamily.SCREEN_PASS,
        DefensiveSchemeAction.PERIMETER_CHECK: FootballCardFamily.SCREEN_PASS,
        DefensiveSchemeAction.MAN_PRESS: FootballCardFamily.SCREEN_PASS,
        DefensiveSchemeAction.SCREEN_BLITZ: FootballCardFamily.SCREEN_PASS,
        DefensiveSchemeAction.PA_PASS: FootballCardFamily.PA_PASS,
        DefensiveSchemeAction.READ_REACT: FootballCardFamily.PA_PASS,
        DefensiveSchemeAction.ROBBER_COVERAGE: FootballCardFamily.PA_PASS,
        DefensiveSchemeAction.SINKING_ZONE: FootballCardFamily.PA_PASS,
        DefensiveSchemeAction.DEEP_PASS: FootballCardFamily.DEEP_PASS,
        DefensiveSchemeAction.COVER_TWO_SHELL: FootballCardFamily.DEEP_PASS,
        DefensiveSchemeAction.QUARTERS_COVERAGE: FootballCardFamily.DEEP_PASS,
        DefensiveSchemeAction.PREVENT_COVERAGE: FootballCardFamily.DEEP_PASS,
        DefensiveSchemeAction.OPENING_EDGE: FootballCardFamily.TOSS_RUN,
        DefensiveSchemeAction.THIRD_DOWN_EDGE: FootballCardFamily.TOSS_RUN,
        DefensiveSchemeAction.OPENING_SPY: FootballCardFamily.OPTION,
        DefensiveSchemeAction.THIRD_DOWN_SPY: FootballCardFamily.OPTION,
        DefensiveSchemeAction.OPENING_FRONT: FootballCardFamily.INSIDE_RUN,
        DefensiveSchemeAction.SHORT_YARDAGE_FRONT: FootballCardFamily.INSIDE_RUN,
        DefensiveSchemeAction.OPENING_SCREEN_JUMP: FootballCardFamily.SCREEN_PASS,
        DefensiveSchemeAction.THIRD_DOWN_SCREEN_JUMP: FootballCardFamily.SCREEN_PASS,
        DefensiveSchemeAction.OPENING_ROBBER: FootballCardFamily.PA_PASS,
        DefensiveSchemeAction.THIRD_DOWN_ROBBER: FootballCardFamily.PA_PASS,
        DefensiveSchemeAction.OPENING_SHELL: FootballCardFamily.DEEP_PASS,
        DefensiveSchemeAction.THIRD_AND_LONG_SHELL: FootballCardFamily.DEEP_PASS,
        DefensiveSchemeAction.SCOUTED_EDGE: FootballCardFamily.TOSS_RUN,
        DefensiveSchemeAction.SCOUTED_SPY: FootballCardFamily.OPTION,
        DefensiveSchemeAction.SCOUTED_FRONT: FootballCardFamily.INSIDE_RUN,
        DefensiveSchemeAction.SCOUTED_SCREEN: FootballCardFamily.SCREEN_PASS,
        DefensiveSchemeAction.SCOUTED_ROBBER: FootballCardFamily.PA_PASS,
        DefensiveSchemeAction.SCOUTED_SHELL: FootballCardFamily.DEEP_PASS,
        DefensiveSchemeAction.IRON_EDGE: FootballCardFamily.TOSS_RUN,
        DefensiveSchemeAction.IRON_SPY: FootballCardFamily.OPTION,
        DefensiveSchemeAction.IRON_FRONT: FootballCardFamily.INSIDE_RUN,
        DefensiveSchemeAction.IRON_SCREEN: FootballCardFamily.SCREEN_PASS,
        DefensiveSchemeAction.IRON_ROBBER: FootballCardFamily.PA_PASS,
        DefensiveSchemeAction.IRON_SHELL: FootballCardFamily.DEEP_PASS,
        DefensiveSchemeAction.GRUDGE_EDGE: FootballCardFamily.TOSS_RUN,
        DefensiveSchemeAction.GRUDGE_SPY: FootballCardFamily.OPTION,
        DefensiveSchemeAction.GRUDGE_FRONT: FootballCardFamily.INSIDE_RUN,
        DefensiveSchemeAction.GRUDGE_SCREEN: FootballCardFamily.SCREEN_PASS,
        DefensiveSchemeAction.GRUDGE_ROBBER: FootballCardFamily.PA_PASS,
        DefensiveSchemeAction.GRUDGE_SHELL: FootballCardFamily.DEEP_PASS,
        DefensiveSchemeAction.GRIND_EDGE: FootballCardFamily.TOSS_RUN,
        DefensiveSchemeAction.GRIND_SPY: FootballCardFamily.OPTION,
        DefensiveSchemeAction.GRIND_FRONT: FootballCardFamily.INSIDE_RUN,
        DefensiveSchemeAction.GRIND_SCREEN: FootballCardFamily.SCREEN_PASS,
        DefensiveSchemeAction.GRIND_ROBBER: FootballCardFamily.PA_PASS,
        DefensiveSchemeAction.GRIND_SHELL: FootballCardFamily.DEEP_PASS,
    }
)

FOOTBALL_PLAY_MATCHUPS = MappingProxyType({
    FootballCardFamily.TOSS_RUN: (
        (FootballPosition.QB, FootballPosition.RB),
        (FootballPosition.LINEBACKERS, FootballPosition.CORNERBACKS),
    ),
    FootballCardFamily.OPTION: (
        (FootballPosition.QB, FootballPosition.O_LINE),
        (FootballPosition.SAFETIES, FootballPosition.D_LINE),
    ),
    FootballCardFamily.INSIDE_RUN: (
        (FootballPosition.O_LINE, FootballPosition.RB),
        (FootballPosition.D_LINE, FootballPosition.LINEBACKERS),
    ),
    FootballCardFamily.SCREEN_PASS: (
        (FootballPosition.RB, FootballPosition.WR),
        (FootballPosition.D_LINE, FootballPosition.CORNERBACKS),
    ),
    FootballCardFamily.PA_PASS: (
        (FootballPosition.O_LINE, FootballPosition.WR),
        (FootballPosition.SAFETIES, FootballPosition.LINEBACKERS),
    ),
    FootballCardFamily.DEEP_PASS: (
        (FootballPosition.QB, FootballPosition.WR),
        (FootballPosition.SAFETIES, FootballPosition.CORNERBACKS),
    ),
})

FOOTBALL_SCHEME_MATCHUPS = MappingProxyType({
    FootballCardFamily.TOSS_RUN: (
        (FootballPosition.LINEBACKERS, FootballPosition.CORNERBACKS),
    ),
    FootballCardFamily.OPTION: (
        (FootballPosition.SAFETIES, FootballPosition.D_LINE),
    ),
    FootballCardFamily.INSIDE_RUN: (
        (FootballPosition.D_LINE, FootballPosition.LINEBACKERS),
    ),
    FootballCardFamily.SCREEN_PASS: (
        (FootballPosition.D_LINE, FootballPosition.CORNERBACKS),
    ),
    FootballCardFamily.PA_PASS: (
        (FootballPosition.SAFETIES, FootballPosition.LINEBACKERS),
    ),
    FootballCardFamily.DEEP_PASS: (
        (FootballPosition.SAFETIES, FootballPosition.CORNERBACKS),
    ),
})

def matchup_for_play(
    play: OffensivePlayAction,
) -> tuple[tuple[FootballPosition, ...], tuple[FootballPosition, ...]]:
    if not isinstance(play, OffensivePlayAction) or play not in OFFENSIVE_PLAY_FAMILIES:
        raise ValueError(f"Unsupported play: {play!r}")
    return FOOTBALL_PLAY_MATCHUPS[OFFENSIVE_PLAY_FAMILIES[play]]


def matchup_for_scheme(
    scheme: DefensiveSchemeAction,
) -> tuple[tuple[FootballPosition, ...], frozenset[OffensivePlayAction]]:
    if not isinstance(scheme, DefensiveSchemeAction) or scheme not in _SCHEME_ANSWERS:
        raise ValueError(f"Unsupported scheme: {scheme!r}")
    return _SCHEME_ANSWERS[scheme]


# Built once: every play estimate asks several times.
_SCHEME_ANSWERS = MappingProxyType({
    scheme: (
        FOOTBALL_SCHEME_MATCHUPS[family][0],
        frozenset(play for play, stopped in OFFENSIVE_PLAY_FAMILIES.items() if stopped is family),
    )
    for scheme, family in DEFENSIVE_SCHEME_FAMILIES.items()
})
