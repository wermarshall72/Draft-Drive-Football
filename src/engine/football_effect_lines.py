"""The one line that says what each coach, perk, card, and service does.

This is the only place those words live (docs/step31-wording-draft.md): every screen, hover
box, and list shows the same ``EffectLine``. Its numbers come from the values the rules
themselves use, so the words can't drift from the game. A line starts with a trigger from
``TRIGGERS``, drawn as a small gold tag, or has none.

``rival=True`` tells a rival's public item from the human's side ("YOUR RUN: -1 yard").
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Mapping

from src.engine.football_card_effects import (
    BALL_HUNTER_TURNOVER,
    COMEBACK_POWER_PER_POINT,
    COPIES_CAP,
    COPIES_PER_YARD,
    FIRST_DOWN_DRAWS,
    FIRST_DOWN_POWER,
    GOAL_LINE_STOP_YARDS,
    GOAL_LINE_ZONE,
    GROWS_YARDS_PER_RUN,
    LATER_DOWNS_POWER,
    NEW_CALL_YARDS,
    NEW_PLAY_YARDS,
    RED_ZONE_BIG_PLAY,
    RED_ZONE_YARDS,
    REPEAT_YARDS,
    SAME_CALL_YARDS,
    SAME_LEAD_YARDS,
    STAYS_UP_CAP,
    STAYS_UP_POWER_PER_SNAP,
    STRONG_EARLY_POWER,
    STRONG_EARLY_SNAPS,
    THIRD_DOWN_POWER,
    TWO_MINUTE_CLOCK_SCALE,
)
from src.engine.football_card_upgrades import CARD_UPGRADE_POWER
from src.engine.football_coaches import FootballCoachKind, FootballCoachProfile
from src.engine.football_decks import BONUS_CARD_CATALOG
from src.engine.football_enums import (
    FootballBonusCardAction,
    FootballCardEffect,
    FootballCardUpgrade,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPlayerPerkKind,
)
from src.engine.football_fatigue import TIRES_EXTRA_BARS
from src.engine.football_head_coaches import OFFENSE_HAND_SIZE
from src.engine.football_player_catalog import PLAYER_PERKS, POSITION_CODES
from src.engine.football_rules import (
    HAND_COUNT_START,
    IDENTITY_MIN_COPIES,
    MAIN_LEAD_MIN_CARDS,
    MAX_COACH_OF_THE_YEAR_POWER,
    MAX_FAMILY_VARIETY_YARDS,
    MAX_FIRST_DOWN_YARDS,
    MAX_WAR_CHEST_POWER,
    MAX_WIN_STREAK_POWER,
    SMALL_PLAYBOOK_MAX_CARDS,
    SPECIAL_TEAMS_BLOCK_REDUCTION,
    SPECIAL_TEAMS_FIELD_GOAL_BONUS,
    WAR_CHEST_AP_STEP,
)

if TYPE_CHECKING:
    from src.engine.football_shop_models import FootballUpgrade

# Every trigger in the game and what it means, in How to Play's order.
TRIGGERS: Mapping[str, str] = MappingProxyType({
    "ALWAYS": "All the time",
    "START OF GAME": "At kickoff",
    "START OF DRIVE": "Each time your team gets the ball",
    "RIVAL DRIVE": "Each time the rival gets the ball",
    "HALFTIME": "When the 1st half ends",
    "SHOP": "Each time the shop opens",
    "BUY": "Right when you buy it",
    "RUN": "When you run the ball",
    "PASS": "When you pass",
    "DEEP PASS": "When you throw a deep pass",
    "REPEAT": "Same play as your last play this drive",
    "SWITCH": "You go from run to pass, or pass to run",
    "NEW PLAY": "The first time you run that play this drive",
    "SAME LEADER": "The same player leads twice in a row",
    "4TH DOWN": "On 4th down",
    "3RD OR 4TH DOWN": "On 3rd or 4th down",
    "EACH USE": "Each time you play this exact card",
    "LAST 2:00": "In the last 2:00 of either half",
    "FIRST DOWN": "When you get a first down",
    "RIVAL PLAY": "On every rival play",
    "RIVAL RUN": "When the rival runs the ball",
    "RIVAL PASS": "When the rival passes",
    "RIVAL REPEAT": "The rival runs the same play again",
    "RIVAL FIRST DOWN": "When the rival gets a first down",
    "3RD-DOWN STOP": "The rival fails on 3rd down",
    "TAKEAWAY": "You get an interception or fumble",
    "SAME DEFENSE": "The same defense as last drive's",
    "NEW DEFENSE": "Not the same defense as last drive's",
    "AHEAD": "While you lead",
    "BEHIND": "While you trail",
    "RED ZONE": f"You are inside the rival's {RED_ZONE_YARDS:g}",
    "GOAL LINE": f"The rival is inside your {GOAL_LINE_ZONE:g}",
    "TIRED": "While a player is tired",
})
# The same triggers seen from the other bench, for a rival's public coaches and perks. One
# that isn't here reads the same for both teams.
RIVAL_TRIGGERS: Mapping[str, str] = MappingProxyType({
    "START OF DRIVE": "RIVAL DRIVE", "RIVAL DRIVE": "START OF DRIVE",
    "RUN": "RIVAL RUN", "PASS": "RIVAL PASS", "REPEAT": "RIVAL REPEAT",
    "NEW PLAY": "RIVAL NEW PLAY", "SAME LEADER": "RIVAL SAME LEADER", "FIRST DOWN": "RIVAL FIRST DOWN",
    "RIVAL RUN": "YOUR RUN", "RIVAL PASS": "YOUR PASS", "RIVAL PLAY": "YOUR PLAY",
    "GOAL LINE": "YOUR PLAY",  # and the line says where: their goal line, not yours
    "AHEAD": "BEHIND", "BEHIND": "AHEAD",
})


@dataclass(frozen=True)
class EffectLine:
    """A trigger (None for the few lines without one), then what happens."""

    trigger: str | None
    effect: str

    @property
    def text(self) -> str:
        return f"{self.trigger}: {self.effect}" if self.trigger else self.effect

    def __str__(self) -> str:
        return self.text


# -- numbers --------------------------------------------------------------------------------


def whole(amount: float) -> str:
    """A number a line may show: always whole."""
    if abs(amount - round(amount)) > 1e-9:
        raise ValueError(f"An effect line can't show {amount!r}: use whole numbers.")
    return str(round(amount))


def yards(amount: float) -> str:
    """'+2 yards', '-1 yard'."""
    return f"{'+' if amount > 0 else '-'}{whole(abs(amount))} yard{'' if abs(amount) == 1 else 's'}"


def _percent(chance: float) -> str:
    return f"{whole(round(chance * 100, 6))}%"


def _cards(count: float, what: str = "card") -> str:
    return f"{whole(count)} {what}{'' if count == 1 else 's'}"


def _seen(line: EffectLine, rival: bool, rival_effect: str | None) -> EffectLine:
    """``line``, or the same line from the human's side of a rival's item."""
    if not rival:
        return line
    trigger = RIVAL_TRIGGERS.get(line.trigger, line.trigger)
    return EffectLine(trigger, rival_effect if rival_effect is not None else line.effect)


# -- head coaches ---------------------------------------------------------------------------


def head_coach_line(coach: FootballCoachProfile, *, rival: bool = False) -> EffectLine:
    """A rival's secret coach has no line for the human: never ask for one."""
    if rival and coach.secret:
        raise ValueError("A rival's secret coach is never described.")
    K = FootballCoachKind
    kind, value, extra = coach.kind, coach.value, coach.extra
    if kind is K.BIG_SAVER:
        end = f"(max +{whole(extra['cap'])})"
        line = f"Every {whole(extra['step'])} unspent AP gives {yards(value)} a play {end}"
        return _seen(EffectLine("START OF GAME", line), rival,
                     f"Every {whole(extra['step'])} AP they saved gives {yards(value)} a play {end}")
    if kind is K.FOURTH_DOWN:
        kicks = f". Punts {yards(extra['punt'])}. Field goals +{_percent(extra['field_goal'])}"
        return _seen(EffectLine("4TH DOWN", yards(value) + kicks), rival, f"Rival plays {yards(value)}{kicks}")
    trigger, effect, seen = {
        K.RUN_HEAVY: lambda: ("RUN", yards(value), None),
        K.PASS_HEAVY: lambda: ("PASS", yards(value), None),
        K.MANY_PLAYS: lambda: ("NEW PLAY", yards(value), None),
        K.SAME_PLAY: lambda: ("REPEAT", yards(value), None),
        K.STAR_PLAYER: lambda: ("SAME LEADER", yards(value), None),
        K.BIG_HAND: lambda: ("START OF DRIVE", f"Hold {whole(OFFENSE_HAND_SIZE + value)} cards, not {OFFENSE_HAND_SIZE}",
                     f"They hold {whole(OFFENSE_HAND_SIZE + value)} cards, not {OFFENSE_HAND_SIZE}"),
        K.RUN_WALL: lambda: ("RIVAL RUN", yards(-value), None),
        K.PASS_WALL: lambda: ("RIVAL PASS", yards(-value), None),
        K.MANY_CALLS: lambda: ("NEW DEFENSE", f"Rival plays {yards(-value)}", None),
        K.SAME_CALL: lambda: ("SAME DEFENSE", f"Rival plays {yards(-value)}", None),
        K.TAKEAWAYS: lambda: ("RIVAL PLAY", f"+{_percent(value)} takeaway chance", None),
        K.HAND_RAID: lambda: ("RIVAL DRIVE", f"They hold {whole(value)} fewer card{'' if value == 1 else 's'}",
                      f"You hold {whole(value)} fewer card{'' if value == 1 else 's'}"),
        K.WEAR_DOWN: lambda: ("RIVAL PLAY", f"Their leader loses {whole(value)} extra energy",
                      f"Your leader loses {whole(value)} extra energy"),
        K.LAST_LINE: lambda: ("GOAL LINE", f"Rival plays {yards(-value)}",
                      f"Inside their {whole(extra.get('zone', 0))}, {yards(-value)}"),
    }[kind]()
    return _seen(EffectLine(trigger, effect), rival, seen)


# -- player perks ---------------------------------------------------------------------------


def perk_line(kind: FootballPlayerPerkKind, *, rival: bool = False) -> EffectLine:
    """A rival's defense perk is secret: never ask for one."""
    perk = PLAYER_PERKS[kind]
    if rival and not perk.offense:
        raise ValueError("A rival's defense perk is never described.")
    K, value = FootballPlayerPerkKind, perk.values.get
    if kind is K.MONEYBAGS:
        gives = f"gives {yards(value('yards'))} (max +{whole(value('cap'))})"
        return _seen(EffectLine("START OF GAME", f"Every {whole(value('step'))} unspent AP {gives}"),
                     rival, f"Every {whole(value('step'))} AP they saved {gives}")
    trigger, effect, seen = {
        K.BULLDOZER: lambda: ("RUN", yards(value("yards")), None),
        K.SKY_HIGH: lambda: ("PASS", yards(value("yards")), None),
        K.CLUTCH: lambda: ("4TH DOWN", yards(value("yards")), f"Rival play {yards(value('yards'))}"),
        K.SPARK_PLUG: lambda: ("FIRST DOWN", f"Draw {_cards(value('cards'))}", f"They draw {_cards(value('cards'))}"),
        K.IRON_MAN: lambda: ("ALWAYS", "Never gets tired", None),
        K.HOME_RUN: lambda: ("ALWAYS", f"+{_percent(value('chance'))} big play chance", None),
        K.CLOCK_KILLER: lambda: ("AHEAD", f"Burn {whole(value('seconds'))} extra seconds",
                                 f"They burn {whole(value('seconds'))} extra seconds"),
        K.BROKEN_RECORD: lambda: ("REPEAT", f"{yards(value('yards'))} (max +{whole(value('cap'))})", None),
        K.WILD_CARD: lambda: ("NEW PLAY", yards(value("yards")), None),
        K.BRICK_WALL: lambda: ("RIVAL RUN", yards(-value("yards")), None),
        K.NO_FLY: lambda: ("RIVAL PASS", yards(-value("yards")), None),
        K.CLOSER: lambda: ("AHEAD", f"Rival plays {yards(-value('yards'))}", None),
        K.PICKPOCKET: lambda: ("3RD-DOWN STOP", f"Rival discards {_cards(value('cards'))}", None),
        K.BRUISER: lambda: ("RIVAL PLAY", f"Their leader loses {whole(value('bars'))} extra energy", None),
        K.BALL_HAWK: lambda: ("RIVAL PLAY", f"+{_percent(value('chance'))} takeaway chance", None),
        K.LAST_STAND: lambda: ("GOAL LINE", f"Rival plays {yards(-value('yards'))}", None),
        K.STUBBORN: lambda: ("SAME DEFENSE", f"Rival plays {yards(-value('yards'))}", None),
        K.SHAPESHIFTER: lambda: ("NEW DEFENSE", f"Rival plays {yards(-value('yards'))}", None),
        K.BOUNTY_HUNTER: lambda: ("TAKEAWAY", f"+{whole(value('ap'))} AP after the game (max +{whole(value('cap'))})",
                                  None),
    }[kind]()
    return _seen(EffectLine(trigger, effect), rival, seen)


# -- assistant coaches ----------------------------------------------------------------------


def coach_line(effect: FootballCoachUpgradeEffect) -> EffectLine:
    """An assistant coach's line, with this effect's own magnitude in it."""
    K, value = FootballCoachUpgradeKind, effect.magnitude
    power = f"+{value:g} power"

    def all_power(limit: float) -> str:
        return f"gives all players {power} (max +{whole(limit)})"

    return EffectLine(*{
        K.OFFENSE_POWER_BOOST: lambda: ("ALWAYS", f"Offense players +{whole(value)} power"),
        K.DEFENSE_POWER_BOOST: lambda: ("ALWAYS", f"Defense players +{whole(value)} power"),
        K.OFFENSE_STAMINA_BOOST: lambda: ("ALWAYS", f"Offense players +{_percent(value)} stamina"),
        K.DEFENSE_STAMINA_BOOST: lambda: ("ALWAYS", f"Defense players +{_percent(value)} stamina"),
        K.SPECIAL_TEAMS: lambda: ("ALWAYS", (
            f"Kick returns {yards(value)}. Field goals +{_percent(SPECIAL_TEAMS_FIELD_GOAL_BONUS)}. "
            f"{_percent(SPECIAL_TEAMS_BLOCK_REDUCTION)} fewer blocked kicks")),
        K.FOURTH_DOWN_PLAY: lambda: ("4TH DOWN", f"{yards(value)} and no energy lost"),
        K.OFFENSIVE_FAMILY_YARDAGE_DELTA: lambda: (effect.family.label.upper(), yards(value)),
        K.RUN_BIG_PLAY: lambda: ("RUN", f"+{_percent(value)} big play chance"),
        K.PASS_BIG_PLAY: lambda: ("PASS", f"+{_percent(value)} big play chance"),
        K.RIVAL_RUN_LOSS: lambda: ("RIVAL RUN", f"+{_percent(value)} chance to lose yards"),
        K.RIVAL_PASS_INCOMPLETE: lambda: ("RIVAL PASS", f"+{_percent(value)} incomplete chance"),
        K.OFFENSIVE_PLAY_CLOCK_DELTA: lambda: ("ALWAYS", f"Your plays use {_percent(-value)} less clock"),
        K.INTERCEPTION_RISK_REDUCTION: lambda: ("PASS", f"{_percent(value)} fewer interceptions"),
        K.FAMILY_SWITCH_YARDS: lambda: ("SWITCH", yards(value)),
        K.RUN_STREAK_YARDS: lambda: ("REPEAT", f"Runs {yards(value)}"),
        K.AFTER_COMPLETION_YARDS: lambda: ("PASS", f"Next pass {yards(value)}"),
        K.REPEAT_PLAY_ENERGY: lambda: ("REPEAT", "No energy lost"),
        K.RIVAL_RUN_FUMBLE: lambda: ("RIVAL RUN", f"+{_percent(value)} fumble chance"),
        K.RIVAL_PASS_SACK: lambda: ("RIVAL PASS", f"+{_percent(value)} sack chance"),
        K.TAKEAWAY_DRIVE_YARDS: lambda: ("TAKEAWAY", f"Your next drive's plays {yards(value)}"),
        K.TIRED_LEAD_YARDS: lambda: ("TIRED", f"Tired rival leaders gain {whole(value)} fewer yards"),
        K.OFFENSE_POWER_FLOOR: lambda: ("TIRED", f"Offense players keep {_percent(value)} power"),
        K.DEFENSE_POWER_FLOOR: lambda: ("TIRED", f"Defense players keep {_percent(value)} power"),
        K.DRIVE_FIRST_DOWN_YARDS: lambda: ("FIRST DOWN", f"{yards(value)} this drive (max +{whole(MAX_FIRST_DOWN_YARDS)})"),
        K.ALLOWED_FIRST_DOWN_YARDS: lambda: ("RIVAL FIRST DOWN", f"Rival plays {yards(-value)} for the rest of the drive"),
        K.HALFTIME_TRAILING_POWER: lambda: ("HALFTIME", f"If behind, all players {power}"),
        K.HAND_COUNT_YARDS: lambda: ("ALWAYS", f"With {HAND_COUNT_START + 1} or more cards in hand, {yards(value)}"),
        K.SHORT_HAND_YARDS: lambda: ("RIVAL PLAY", f"If they hold {HAND_COUNT_START - 1} or fewer cards, {yards(-value)}"),
        K.SAME_CALL_STREAK_YARDS: lambda: ("SAME DEFENSE", f"Rival plays {yards(-value)}"),
        K.CALL_VARIETY_YARDS: lambda: ("NEW DEFENSE", f"Rival plays {yards(-value)}"),
        K.MAIN_LEAD_POWER: lambda: ("START OF GAME", f"Players who lead {MAIN_LEAD_MIN_CARDS} of your cards get {power}"),
        K.OFFENSIVE_IDENTITY_YARDS: lambda: ("START OF GAME", (
            f"Own {IDENTITY_MIN_COPIES} runs or {IDENTITY_MIN_COPIES} passes, and that kind gains {yards(value)}")),
        K.DEFENSIVE_IDENTITY_YARDS: lambda: ("START OF GAME", (
            f"Own {IDENTITY_MIN_COPIES} run or {IDENTITY_MIN_COPIES} pass defenses, "
            f"and that kind gives up {whole(value)} fewer yards")),
        K.FAMILY_VARIETY_YARDS: lambda: ("NEW PLAY", (
            f"Later plays {yards(value)} this drive (max +{whole(MAX_FAMILY_VARIETY_YARDS)})")),
        K.SMALL_PLAYBOOK_YARDS: lambda: ("ALWAYS", (
            f"With {SMALL_PLAYBOOK_MAX_CARDS} or fewer offense cards owned, {yards(value)}")),
        K.SAVED_AP_POWER: lambda: ("START OF GAME", f"Every {WAR_CHEST_AP_STEP} unspent AP {all_power(MAX_WAR_CHEST_POWER)}"),
        K.WIN_STREAK_POWER: lambda: ("START OF GAME", f"Each win in a row {all_power(MAX_WIN_STREAK_POWER)}"),
        K.OTHER_COACHES_POWER: lambda: ("START OF GAME", (
            f"Each other assistant coach {all_power(MAX_COACH_OF_THE_YEAR_POWER)}")),
    }[effect.kind]())


# -- special plays and defenses --------------------------------------------------------------

_E = FootballCardEffect
_HALF_CLOCK = {0.5: "Uses half the clock"}
CARD_LINES: Mapping[FootballCardEffect, EffectLine] = MappingProxyType({
    _E.LATER_DOWNS: EffectLine(
        "3RD OR 4TH DOWN", f"+{whole(LATER_DOWNS_POWER)} power. Other downs -{whole(LATER_DOWNS_POWER)}"),
    _E.THIRD_DOWN: EffectLine("3RD OR 4TH DOWN", f"+{whole(THIRD_DOWN_POWER)} power"),
    _E.RED_ZONE: EffectLine("RED ZONE", f"+{_percent(RED_ZONE_BIG_PLAY)} big play chance"),
    _E.NEW_PLAY: EffectLine("NEW PLAY", yards(NEW_PLAY_YARDS)),
    _E.SAME_LEAD: EffectLine("SAME LEADER", yards(SAME_LEAD_YARDS)),
    _E.DRAWS: EffectLine("FIRST DOWN", f"Draw {_cards(FIRST_DOWN_DRAWS)}"),
    _E.STRONG_EARLY: EffectLine(
        "RIVAL DRIVE", f"+{whole(STRONG_EARLY_POWER)} power for {STRONG_EARLY_SNAPS} plays"),
    _E.PUNISHES_REPEATS: EffectLine("RIVAL REPEAT", yards(REPEAT_YARDS)),
    _E.SAME_CALL: EffectLine("SAME DEFENSE", f"Rival plays {yards(SAME_CALL_YARDS)}"),
    _E.NEW_CALL: EffectLine("NEW DEFENSE", f"Rival plays {yards(NEW_CALL_YARDS)}"),
    _E.GOAL_LINE: EffectLine("GOAL LINE", f"Rival plays {yards(GOAL_LINE_STOP_YARDS)}"),
    _E.TWO_MINUTE: EffectLine("LAST 2:00", _HALF_CLOCK[TWO_MINUTE_CLOCK_SCALE]),
    _E.BALL_HUNTER: EffectLine("RIVAL PLAY", f"+{_percent(BALL_HUNTER_TURNOVER)} takeaway chance"),
    _E.COMEBACK: EffectLine("BEHIND", f"+{whole(COMEBACK_POWER_PER_POINT)} power for each point"),
    _E.GROWS: EffectLine("EACH USE", f"{yards(GROWS_YARDS_PER_RUN)} this game"),
    _E.COPIES: EffectLine(
        "START OF GAME", f"Every {COPIES_PER_YARD} copies you own gives +1 yard (max +{whole(COPIES_CAP)})"),
    _E.FIRST_DOWNS: EffectLine("RIVAL FIRST DOWN", f"+{whole(FIRST_DOWN_POWER)} power this drive"),
    _E.STAYS_UP: EffectLine("RIVAL PLAY", (
        f"+{whole(STAYS_UP_POWER_PER_SNAP)} power until they get a first down "
        f"(max +{whole(STAYS_UP_CAP * STAYS_UP_POWER_PER_SNAP)})")),
    _E.TIRES: EffectLine("RIVAL PLAY", f"Their leader loses {whole(TIRES_EXTRA_BARS)} extra energy"),
})


# -- bonus cards and services ----------------------------------------------------------------


def bonus_line(action: FootballBonusCardAction) -> EffectLine:
    return EffectLine(None, BONUS_CARD_CATALOG[action.value].description)


REMOVAL_LINE = EffectLine(None, "Remove 1 card from your playbook")
BYE_WEEK_LINE = EffectLine(None, "Skip this week's game")
CARD_UPGRADE_LINES: Mapping[FootballCardUpgrade, EffectLine] = MappingProxyType({
    FootballCardUpgrade.POWER: EffectLine(None, f"Pick 1 card: +{whole(CARD_UPGRADE_POWER)} power"),
    FootballCardUpgrade.NO_TIRE: EffectLine(None, "Pick 1 card: No energy lost"),
})


def player_upgrade_line(upgrade: FootballUpgrade) -> EffectLine:
    """'QB +2 power'. How long it lasts is always its symbol, color, and words."""
    from src.engine.football_shop_models import FootballUpgradeStat

    stat, amount = upgrade.stat, upgrade.amount
    gain = {
        FootballUpgradeStat.POWER: lambda: f"+{whole(amount)} power",
        FootballUpgradeStat.STAMINA: lambda: f"+{_percent(amount)} stamina",
        FootballUpgradeStat.BIG_PLAY: lambda: f"+{_percent(amount)} Big Play",
    }[stat]()
    return EffectLine(None, f"{POSITION_CODES[upgrade.position]} {gain}")


def payday_line() -> EffectLine:
    from src.engine.football_shop_models import PAYDAY_CARDS_PER_AP

    return EffectLine("BUY", f"+1 AP for every {PAYDAY_CARDS_PER_AP} matching cards you own")


def sponsor_line() -> EffectLine:
    from src.engine.football_shop_models import SPONSOR_AP

    return EffectLine("SHOP", f"+{SPONSOR_AP} AP")
