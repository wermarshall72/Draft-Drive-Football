"""AI rivals built from a seeded, simulated shopping history.

Approved spec: docs/ai-shopping-proposal.md. When a match starts, the rival is
rebuilt from scratch: its draft on its own stream, then one simulated visit to
the real ``FootballShop`` before each week it has played (weeks 1..N-1 for a
week-N rival), driven by a difficulty policy that scores every offer in
"yards per game, times the games it lasts". Everything comes from fixed seeds
(the AI seed, the team id, the difficulty), so the same rival always comes out
the same, and building it reads or advances no other random stream.
"""

from __future__ import annotations

import hashlib
import random
from collections import Counter
from collections.abc import Callable, Generator
from dataclasses import dataclass
from functools import lru_cache
from math import comb
from types import MappingProxyType

from src.engine.football import FootballCardCopy
from src.engine.football_card_upgrades import NO_TIRE_POWER_EQUIVALENT, copy_upgrade_power, upgradable
from src.engine.football_enums import (
    FootballBonusCardAction,
    FootballCardEffect,
    FootballCardUpgrade,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPlayerPerkKind,
    FootballPosition,
    PASS_FAMILIES,
    RUN_FAMILIES,
    DefensiveSchemeAction,
    OffensivePlayAction,
    plain_call,
    plain_play,
)
from src.engine.football_roster import (
    MAX_BIG_PLAY,
    FootballCoach,
    FootballPlayer,
    FootballRoster,
    FootballSpecialTeams,
)
from src.engine.football_coach_effects import main_leads, match_start_power, start_power
from src.engine.football_ai_draft import PLAN_DRAFT_TASTE, draft_roster, with_power_bonus
from src.engine.football_ai_settings import (
    AI_BEHIND_MARGIN,
    AI_BEHIND_SHARE,
    AI_CLOCK_SECOND_YARDS,
    AI_LATE_DOWN_SHARE,
    AI_OFF_SITUATION_WEIGHT,
    AI_RED_ZONE_SHARE,
    AI_TWO_MINUTE_SHARE,
    AI_GROWS_RUNS,
    AI_FIRST_DOWN_SHARE,
    AI_REPEAT_SHARE,
    AI_COMPLETION_SHARE,
    AI_DRAWN_CARD_YARDS,
    AI_GOAL_LINE_SHARE,
    AI_HAND_CHANGE,
    AI_HAND_CHANGE_PER_SOURCE,
    AI_INCOMPLETE_YARDS,
    AI_LOST_RUN_YARDS,
    AI_SACK_YARDS,
    AI_NEW_PLAY_SHARE,
    AI_REPEAT_LEAN,
    AI_TAKEAWAY_DRIVE_SHARE,
    FootballAIDifficulty,
    difficulty_power_offset,
    expected_call_effect_power,
    expected_first_down_count,
    expected_stays_up_count,
    tires_extra_bars_lost,
)
from src.engine.football_card_effects import (
    COMEBACK_POWER_PER_POINT,
    FIRST_DOWN_POWER,
    GROWS_YARDS_PER_RUN,
    REPEAT_YARDS,
    STAYS_UP_POWER_PER_SNAP,
    LATER_DOWNS_POWER,
    RED_ZONE_BIG_PLAY,
    STRONG_EARLY_POWER,
    THIRD_DOWN_POWER,
    TWO_MINUTE_CLOCK_SCALE,
    BALL_HUNTER_TURNOVER,
    COPIES_CAP,
    COPIES_PER_YARD,
    GOAL_LINE_STOP_YARDS,
    NEW_CALL_YARDS,
    NEW_PLAY_YARDS,
    SAME_CALL_YARDS,
    SAME_LEAD_YARDS,
)
from src.engine.football_ai_teams import ai_team
from src.engine.football_coaches import (
    FootballCoachKind,
    FootballCoachPair,
    coaches_for_assignment,
    random_staff,
)
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    BONUS_CARD_TEAM_BARS,
    ENERGY_BONUS_ACTIONS,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    FootballPlayDefinition,
)
from src.engine.football_player_catalog import DRAFT_BASE_STATS, OFFENSIVE_POSITIONS, stat_trade
from src.engine.football_playoffs import (
    FINAL_GAME_NUMBER,
    PLAYOFF_POWER_STEP,
    playoff_round_for_game,
)
from src.engine.football_rival_plans import RivalPlans, pick_plans
from src.engine.football_shop import FootballShop
from src.engine.football_shop_models import (
    FootballShopCard,
    FootballShopSection,
    FootballUpgrade,
    FootballUpgradeDuration,
    FootballUpgradeStat,
    MIN_PLAYBOOK_DECK_SIZE,
    coach_sale_price,
    payday_payout,
)
from src.engine.football_fatigue import (
    AVERAGE_DRIVE_SNAPS,
    FULL_BARS,
    MIN_BARS,
    OFFENSE_BAR_COST,
    average_call_power,
    average_drive_power,
    drive_bar_odds,
    is_tired,
    restored_drive_power,
)
from src.engine.football_estimates import calculate_play_estimate
from src.engine.football_rules import (
    IDENTITY_MIN_COPIES,
    KICKOFF_TOUCHBACK_CHANCE,
    MAX_COACH_OF_THE_YEAR_POWER,
    MAX_FAMILY_VARIETY_YARDS,
    MAX_FIRST_DOWN_YARDS,
    MAX_WAR_CHEST_POWER,
    PUNT_RETURN_CHANCE,
    SMALL_PLAYBOOK_MAX_CARDS,
    SPECIAL_TEAMS_FIELD_GOAL_BONUS,
    WAR_CHEST_AP_STEP,
    coach_power_floor,
    coach_stamina_bonus,
    effective_player_stamina,
    POWER_YARDAGE_MULTIPLIER,
)

# Saved with the run (save format 9): which rival builder made this run's rivals.
RIVAL_BUILDER_VERSION = 1

# -- the value model (docs/ai-shopping-proposal.md §2) ------------------------
SNAPS_PER_GAME = 42  # offensive snaps per team per game
TURNOVER_YARDS = 25.0
DEFENSE_WEIGHT = 0.6  # a call lasts a drive and stops only one type of play
OFFENSE_HAND = 3
DEFENSE_HAND = 2
# Hard values stamina by how much power it protects over an average drive
# (``football_fatigue.average_drive_power``), measured over this much stamina.
STAMINA_VALUE_STEP = 0.10
# Stat weights in power per unit: (power, stamina per 1.0). Big Play's is the draft's own
# rate for the player's side (``stat_trade``). Hard values stamina by the power it protects.
SCORE_STAT_WEIGHTS = (1.0, 40.0)
HARD_STAT_WEIGHTS = (1.0, None)
# Each perk a player has, in power on their own snaps, to a shopper without a plan (the
# balance scripts' stand-in for the human). Rivals have plans: ``football_ai_plan_values``.
PERK_POWER = 5.0
# What Bounty Hunter pays a rival: its pretend games are not played, so each of its Bounty
# Hunters brings a flat 1 AP after every one.
RIVAL_BOUNTY_AP = 1
# A Sponsor's +1 AP, for each later rival shop.
FUTURE_AP_VALUE_PER_SHOP = 10.0
# Special Teams Coach (plan step 22K): kicks a team receives and field goals it tries
# in a game, a field goal's points in yards, and a flat yard for the fewer blocks.
KICKOFFS_RECEIVED_PER_GAME = 4.0
PUNTS_RECEIVED_PER_GAME = 3.0
FIELD_GOALS_PER_GAME = 1.5
FIELD_GOAL_YARDS = 21.0
FEWER_BLOCKS_YARDS = 1.0
# A full five-coach staff (Standard and Hard): a new coach replaces the weakest one only
# when it is worth at least this many times as much.
COACH_SWAP_MARGIN = 1.25
# Plan step 22F's coach upgrades, in yards a game (first guesses; step 23 tunes).
# Halftime Adjustments: the chance a team trails as the 1st half ends, times the
# 2nd half's share of the game (overtime ignored).
HALFTIME_TRAIL_CHANCE = 0.40
SECOND_HALF_SHARE = 0.5
# Go-For-It Coach: 4th-down plays a team runs a game (the free bars are not valued).
FOURTH_DOWN_PLAYS_PER_GAME = 1.5
# Next Man Up / Deep Rotation: a long drive in the average-drive energy model
# (``average_drive_power``), since the floor only helps players several bars down.
FLOOR_DRIVE_SNAPS = 10
# Identity Defense: the rival's runs' (and passes') share of its plays, unknown here.
RIVAL_RUN_SHARE = 0.5
# Bonus cards (each copy once per half: a played copy is out until halftime). A
# copy is worth at most two plays a game, one per half: ``bonus_plays_per_game``.
# A team sees about BONUS_HALF_CARDS_SEEN offensive cards a half (its deal plus
# one per snap), so in a deck that small or smaller every copy reaches the hand
# each half. Each card already owned with the same effect (offensive draw,
# defensive draw, discard) divides the next one's share of that effect by
# 1 + that count (``bonus_value``): one discard already leaves the rival short,
# and an extra card on top of an extra card adds less. Without it, rivals valued
# every copy fully and stacked Draw cards (up to 14 bonus cards in a deck, 46
# plays and 460 s of clock in one game).
BONUS_HALF_CARDS_SEEN = 24
# Discounts each play for its 10 s of clock and the hand slot until it is drawn.
# The limit caps the clock a copy can cost (20 s a game), so this rose from 0.5
# (which also had to stop Draw cards chaining).
BONUS_CARD_VALUE_WEIGHT = 0.75
# Yards per play of a discard (Opponent Discard, and the discard half of the Draw &
# Discard cards). Set by the design goal, not the value model: the human should
# normally pick a defense call from at least two cards. A discarded call stays
# gone until halftime, so every rival discard leaves the human choosing from
# one card for the rest of the half. In seeded games (a Standard-shopping proxy
# vs shopping Standard rivals, weeks 3/7/11/13), the proxy picked from 2+ cards on
# 74% of its calls at 2.0 yards with no discount for extra discards, 86% at 1.0
# with the discount, and 91.5% at 0.5 (1-card 8%, empty 0.3%; 68% of rivals own
# no discard card). The value model alone puts a discard near 2 yards (0.3 yards
# per rival defensive snap over about 15 snaps left in the half, less when the
# hand is already short); the measured effect of owning one discard card is small
# (+0.3 to +0.5 points a game, each +-1.4). It was 2.0 before this goal, 1.5 with
# unlimited bonus cards, and 0.2 when hands refilled at every drive's end.
OPPONENT_DISCARD_VALUE = 0.5
# Bars back. Every bonus card gives both teams +1 (nobody plays during the
# break): your offense and their defenders both recover, so it is not valued.
# An energy card's own bars (for the team that plays it) are valued by
# ``energy_play_value`` from the energy model: the power the four offensive
# players keep over the rest of an average drive
# (``football_fatigue.restored_drive_power``). A bonus card is played around the
# middle of a drive, each player as far down as the energy model's odds there
# (``drive_bar_odds``: one lead may be two bars down, the rest fresh); the AI holds an energy card until its
# offense is tired (its play rule in ``FootballAI.choose_bonus_card``), modeled
# as each player ENERGY_CARD_EXTRA_LOST bars further down per bar of the card's
# own. Its defenders' extra bars are not valued: bonus cards are played at
# offensive decisions and every drive starts fresh. Each energy card already
# owned divides the next one's own share, as owned Draw cards do.
ENERGY_CARD_EXTRA_LOST = 0.5
# The average drive's midpoint, where its players are in the energy model.
ENERGY_MID_DRIVE_SNAP = AVERAGE_DRIVE_SNAPS // 2
ENERGY_REMAINING_SNAPS = AVERAGE_DRIVE_SNAPS - ENERGY_MID_DRIVE_SNAP
OFFENSIVE_DRAW_BONUS_ACTIONS = frozenset((
    FootballBonusCardAction.OFFENSIVE_DRAW,
    FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
))
DEFENSIVE_DRAW_BONUS_ACTIONS = frozenset((
    FootballBonusCardAction.DEFENSIVE_DRAW,
    FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
))
DISCARD_BONUS_ACTIONS = frozenset((
    FootballBonusCardAction.OPPONENT_DISCARD,
    FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
    FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
))
# Value per later shop of one more offer slot (section, slot number).
UNLOCK_VALUE_PER_SHOP = {
    (FootballShopSection.TEAM, 5): 6.0,
    (FootballShopSection.TEAM, 6): 5.0,
    (FootballShopSection.PLAYBOOK, 5): 1.8,
    (FootballShopSection.PLAYBOOK, 6): 1.2,
}
UNLOCK_SHOP_CAP = 6
# AP a Next Day must leave to spend on its new offers, after its (rising) price.
NEXT_DAY_AP_LEFT = 3
# Hard saves AP on purpose (plan step 22I): what an AP is worth to it in a later shop,
# in yards per AP, by the shop's own week (never by which week's rival is being built).
# It passes on offers worth less and carries the AP over, up to HARD_SAVE_LIMIT; above
# that it buys whatever helps, so it never hoards. Weeks 1-2 don't save: early buys
# help the most games. Later weeks save for the next unlock or a better offer, tailing
# off as fewer shops remain. With War Chest its saved AP is also worth power in every
# match, up to WAR_CHEST_FULL_AP (``_TeamValues.war_chest_ap_value``).
# Tuned head to head against a Hard that only carries leftovers
# (docs/plan-history.md, step 22I). Step 24A scaled this, ``BUY_THRESHOLD``, and
# ``UNLOCK_VALUE_PER_SHOP`` by about 0.6: with one lead per card, an AP buys that much less.
HARD_SAVE_VALUE = MappingProxyType({
    **{week: 6.0 for week in range(3, 10)}, 10: 5.0, 11: 3.7,
})
HARD_SAVE_LIMIT = 12
WAR_CHEST_FULL_AP = int(MAX_WAR_CHEST_POWER) * WAR_CHEST_AP_STEP
# A rival's last shop is before week 12 (it is met in week 13 at the latest): nothing to
# save for from here on.
LAST_RIVAL_SHOP_WEEK = FINAL_GAME_NUMBER - 1

_D = FootballAIDifficulty
BUY_THRESHOLD = {_D.EASY: 0.0, _D.STANDARD: 2.4, _D.HARD: 1.8}  # value per AP
HORIZON_CAP = {_D.EASY: 3, _D.STANDARD: 5, _D.HARD: 8}
NEXT_DAYS_PER_VISIT = {_D.EASY: 0, _D.STANDARD: 1, _D.HARD: 2}
EASY_RANDOM_PICK_CHANCE = 0.40
EASY_STOP_CHANCE = 0.30
EASY_NOISE = (0.5, 1.5)
# A planned Easy rival wastes less AP: it may only wander off once it has this little left, looks
# at one Next Day if nothing helps before that, and with a pile left buys something anyway.
EASY_STOP_AP = 6
EASY_PILE_AP = 10
EASY_PLAN_NEXT_DAYS = 1
EASY_PLAN_RANDOM_CHANCE = 0.25
STANDARD_NOISE = (0.85, 1.15)

_K = FootballCoachUpgradeKind
# The coaches a play estimate itself reads; the others never change a family's value.
_ESTIMATE_COACH_KINDS = frozenset((
    _K.OFFENSE_POWER_BOOST, _K.DEFENSE_POWER_BOOST, _K.OFFENSE_STAMINA_BOOST,
    _K.DEFENSE_STAMINA_BOOST, _K.OFFENSE_POWER_FLOOR, _K.DEFENSE_POWER_FLOOR,
    _K.INTERCEPTION_RISK_REDUCTION,
))
# The versions worth more or less with the rest of the deck.
_DECK_EFFECTS = frozenset((
    FootballCardEffect.COPIES, FootballCardEffect.SAME_LEAD, FootballCardEffect.SAME_CALL,
    FootballCardEffect.NEW_CALL,
))
# One card for each play and each call, every one with a different lead: what a team's
# own cards are valued against.
REFERENCE_PLAYS = (
    OffensivePlayAction.INSIDE_RUN_RB, OffensivePlayAction.OUTSIDE_RUN_WR,
    OffensivePlayAction.SHORT_PASS_OL, OffensivePlayAction.DEEP_PASS_QB,
)
REFERENCE_CALLS = (
    DefensiveSchemeAction.STOP_INSIDE_RUN_DL, DefensiveSchemeAction.STOP_OUTSIDE_RUN_CB,
    DefensiveSchemeAction.STOP_SHORT_PASS_LB, DefensiveSchemeAction.STOP_DEEP_PASS_S,
)
# The team every rival scores its cards against: eight drafted players with no strong or weak
# stat, so no position's own split colors a card's value.
REFERENCE_ROSTER = FootballRoster(
    team_name="Reference",
    players={
        position: FootballPlayer(
            name=f"Reference {position.value}", position=position, power=float(DRAFT_BASE_STATS[0]),
            big_play=DRAFT_BASE_STATS[1] / 100, stamina=DRAFT_BASE_STATS[2] / 100,
        )
        for position in FootballPosition
    },
    coach=FootballCoach("Reference Coach"),
    special_teams=FootballSpecialTeams("Reference Special Teams"),
)


def stable_seed(*parts: object) -> int:
    """A 64-bit seed from ``parts`` that is the same in every process (unlike
    Python's salted ``hash`` of a string)."""
    text = "|".join(str(part) for part in parts)
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")


@lru_cache(maxsize=64)
def rival_staff(ai_seed: int, team_id: str) -> FootballCoachPair:
    """A rival's two head coaches: the same all run, known before the rest is built."""
    return random_staff(random.Random(stable_seed(ai_seed, team_id, "coaches")))


@lru_cache(maxsize=64)
def rival_plans(ai_seed: int, team_id: str) -> RivalPlans | None:
    """What a rival builds toward: the same all run and at every difficulty, on a stream of
    its own. SECRET: only building a rival (and tests and balance scripts) may ask. None, which
    only a script asks for, builds a rival as before plan step 32."""
    return pick_plans(rival_staff(ai_seed, team_id), random.Random(stable_seed(ai_seed, team_id, "plans")))


@dataclass(frozen=True)
class FootballRivalTeam:
    """One built rival: what it brings to the match, plus its shopping record."""

    team_id: str
    roster: FootballRoster
    offensive_deck: tuple[FootballCardCopy, ...]
    defensive_deck: tuple[FootballCardCopy, ...]
    coach_upgrades: tuple[FootballCoachUpgradeEffect, ...]
    # (week of the shop, card id) for every purchase, in order; removals and
    # unlocks are counted separately.
    purchases: tuple[tuple[int, str], ...] = ()
    shops: int = 0
    # AP left at the end of each shop, carried into the next one.
    saved_ap: tuple[int, ...] = ()
    unspent_ap: int = 0  # at kickoff: what its Moneybags and War Chest count
    next_days: int = 0
    unlocks: int = 0
    removals: int = 0
    coaches_sold: int = 0
    # Flat power from War Chest (its real leftover AP) and Coach of the Year.
    coach_power: float = 0.0


class RivalBuild:
    """``build_rival`` a shop visit at a time, so the desktop can build the next rival
    in the shop's idle moments instead of all at once on START MATCH."""

    def __init__(
        self, ai_seed: int, team_id: str, game_number: int, difficulty: FootballAIDifficulty,
    ) -> None:
        self.args = (ai_seed, team_id, game_number, difficulty)
        self._rival: FootballRivalTeam | None = None
        self._steps = _build_steps(*self.args)

    def step(self) -> bool:
        """Do one slice of the work; True once the rival is ready."""
        if self._rival is None:
            try:
                next(self._steps)
            except StopIteration as done:
                self._rival = done.value
        return self._rival is not None

    def finish(self) -> FootballRivalTeam:
        while not self.step():
            pass
        return self._rival


def build_rival(
    ai_seed: int,
    team_id: str,
    game_number: int,
    difficulty: FootballAIDifficulty,
) -> FootballRivalTeam:
    """The rival you meet in week ``game_number`` (1-13).

    It drafts on its own stream, then shops before weeks 1..N-1 (its pretend
    games are not played), then gets the week's difficulty offset
    (``difficulty_power_offset``) and, in the
    playoffs, ``PLAYOFF_POWER_STEP`` per round. Its first k shops are the same
    in every rebuild, so a playoff rematch continues the regular-season team.
    """
    return RivalBuild(ai_seed, team_id, game_number, difficulty).finish()


def _build_steps(
    ai_seed: int,
    team_id: str,
    game_number: int,
    difficulty: FootballAIDifficulty,
) -> Generator[None, None, FootballRivalTeam]:
    """``build_rival``, pausing after each shop visit."""
    if isinstance(ai_seed, bool) or not isinstance(ai_seed, int):
        raise ValueError("The AI seed must be an integer.")
    if isinstance(game_number, bool) or not isinstance(game_number, int) or not (
        1 <= game_number <= FINAL_GAME_NUMBER
    ):
        raise ValueError("The rival's week must be 1 to 13.")
    if not isinstance(difficulty, FootballAIDifficulty):
        raise ValueError("Difficulty must be a FootballAIDifficulty.")
    from src.engine.football_ai_plan_values import draft_perk_power  # it builds on this module

    team = ai_team(team_id)
    plans = rival_plans(ai_seed, team_id)
    draft_style = {} if plans is None else dict(
        perk_power=lambda position, perk: draft_perk_power(
            plans.offense if position in OFFENSIVE_POSITIONS else plans.defense, perk, difficulty),
        taste=PLAN_DRAFT_TASTE[difficulty],
    )
    roster = draft_roster(
        random.Random(stable_seed(ai_seed, team_id, "draft")), team.name,
        rival_staff(ai_seed, team_id), **draft_style,
    )
    shop = FootballShop(
        roster,
        rng=random.Random(stable_seed(ai_seed, team_id, "shop")),
        game_number=1,
        deck_owner=f"ai:{team_id}",
    )
    policy = FootballAIShopPolicy(
        difficulty, random.Random(stable_seed(ai_seed, team_id, "policy", difficulty.value)), plans,
    )
    shops = game_number - 1
    for week in range(1, shops + 1):
        if week > 1:
            shop.complete_match(bounty_ap=rival_bounty_ap(shop.roster))
            shop.open_next_visit(week)
        policy.shop_visit(shop)
        yield
    if shops:
        # Its last pretend game: temporaries expire.
        shop.complete_match(bounty_ap=rival_bounty_ap(shop.roster))
    playoff_round = playoff_round_for_game(game_number)
    bonus = difficulty_power_offset(difficulty, game_number) + (
        PLAYOFF_POWER_STEP * playoff_round.value if playoff_round is not None else 0.0
    )
    coach_upgrades = tuple(
        card.coach_upgrade_effect for card in shop.owned_coach_upgrades
        if card.coach_upgrade_effect is not None
    )
    return FootballRivalTeam(
        team_id=team_id,
        roster=with_power_bonus(shop.roster, bonus),
        offensive_deck=shop.offensive_deck,
        defensive_deck=shop.defensive_deck,
        coach_upgrades=coach_upgrades,
        coach_power=match_start_power(coach_upgrades, saved_ap=shop.remaining_ap),
        unspent_ap=shop.remaining_ap,
        coaches_sold=policy.coaches_sold,
        purchases=tuple(policy.purchases),
        shops=shops,
        saved_ap=tuple(policy.saved_ap),
        next_days=policy.next_days,
        unlocks=policy.unlocks,
        removals=policy.removals,
    )


def _snap_value(estimate) -> float:
    return estimate.expected_yards - TURNOVER_YARDS * estimate.turnover_probability


def bonus_plays_per_game(copies: int, deck_size: int) -> float:
    """Expected plays a game of ``copies`` copies of one bonus card.

    Each copy is once per half, so at most two plays a game, and reaches the
    hand in a half with chance ``BONUS_HALF_CARDS_SEEN / deck_size`` (capped at 1).
    """
    seen = min(1.0, BONUS_HALF_CARDS_SEEN / max(1, deck_size))
    return 2.0 * seen * max(0, copies)


def expected_best(values: list[float], hand: int) -> float:
    """The expected best of ``hand`` cards drawn without replacement."""
    ordered = sorted(values)
    count = len(ordered)
    if count == 0:
        return 0.0
    hand = min(hand, count)
    return sum(value * comb(index, hand - 1) for index, value in enumerate(ordered)) / comb(
        count, hand
    )


class _OnDemand(dict):
    """A dict that works out ``compute(key)`` the first time ``key`` is read."""

    def __init__(self, compute) -> None:
        super().__init__()
        self.compute = compute

    def __missing__(self, key):
        value = self[key] = self.compute(key)
        return value


@dataclass(frozen=True)
class _CardValues:
    """Yards per snap of a team's plain cards against the reference team (averaged over
    the other side's four plays or calls), and the extra yards each card effect adds
    (plan step 22D; keys are (plain card, effect)). All worked out when first read."""

    plays: _OnDemand
    calls: _OnDemand
    play_effects: _OnDemand
    call_effects: _OnDemand


# ``_card_values`` results by the repr of (roster, coach upgrades): a rival's
# roster is often unchanged between shop days, and each week's rebuild replays the
# same earlier shops. The values depend on nothing else.
_CARD_VALUES: dict[str, _CardValues] = {}
_CARD_VALUES_SIZE = 512


def _card_values(
    roster: FootballRoster, upgrades: tuple[FootballCoachUpgradeEffect, ...],
) -> _CardValues:
    key = repr((roster, upgrades))
    cached = _CARD_VALUES.get(key)
    if cached is not None:
        return cached

    def offense_yards(play, **effect) -> float:
        return sum(
            _snap_value(calculate_play_estimate(
                roster, REFERENCE_ROSTER, play, call, offense_coach_upgrades=upgrades, **effect,
            ))
            for call in REFERENCE_CALLS
        ) / len(REFERENCE_CALLS)

    def defense_yards(call, **effect) -> float:
        return -sum(
            _snap_value(calculate_play_estimate(
                REFERENCE_ROSTER, roster, play, call, defense_coach_upgrades=upgrades, **effect,
            ))
            for play in REFERENCE_PLAYS
        ) / len(REFERENCE_PLAYS)

    plays, calls = _OnDemand(offense_yards), _OnDemand(defense_yards)

    def play_effect(key) -> float:
        play, effect = key
        return _play_effect_yards(
            lambda **change: offense_yards(play, **change) - plays[play],
            OFFENSIVE_PLAY_CATALOG[play.value].clock_seconds, effect,
        )

    def call_effect(key) -> float:
        call, effect = key
        return _scheme_effect_yards(
            lambda **change: defense_yards(call, **change) - calls[call], effect,
        )

    if len(_CARD_VALUES) >= _CARD_VALUES_SIZE:
        del _CARD_VALUES[next(iter(_CARD_VALUES))]
    _CARD_VALUES[key] = _CardValues(plays, calls, _OnDemand(play_effect), _OnDemand(call_effect))
    return _CARD_VALUES[key]


def _play_effect_yards(gain, clock: int, effect: FootballCardEffect) -> float:
    """A play effect's expected extra yards per snap of its card, from ``gain``
    (yards per snap with the effect's power or Big Play, minus without): the
    share of snaps in its situation times its gain there, plus the rest of the
    snaps' change at ``AI_OFF_SITUATION_WEIGHT`` (the AI mostly calls another card
    then)."""
    E = FootballCardEffect
    if effect is E.LATER_DOWNS:
        later_on = gain(offense_card_power=LATER_DOWNS_POWER)
        later_off = gain(offense_card_power=-LATER_DOWNS_POWER)
        return (AI_LATE_DOWN_SHARE * later_on
                + (1.0 - AI_LATE_DOWN_SHARE) * AI_OFF_SITUATION_WEIGHT * later_off)
    if effect is E.RED_ZONE:
        return AI_RED_ZONE_SHARE * gain(offense_card_big_play=RED_ZONE_BIG_PLAY)
    if effect is E.COMEBACK:
        return AI_BEHIND_SHARE * gain(offense_card_power=AI_BEHIND_MARGIN * COMEBACK_POWER_PER_POINT)
    if effect is E.TWO_MINUTE:
        return (AI_TWO_MINUTE_SHARE * clock * (1.0 - TWO_MINUTE_CLOCK_SCALE)
                * AI_CLOCK_SECOND_YARDS)
    if effect is E.GROWS:
        # Plan step 22E: its yards at the count a Grows card averages when called.
        return gain(yardage_bonus=AI_GROWS_RUNS * GROWS_YARDS_PER_RUN)
    if effect is E.NEW_PLAY:
        return AI_NEW_PLAY_SHARE * gain(yardage_bonus=NEW_PLAY_YARDS)
    if effect is E.DRAWS:
        return AI_FIRST_DOWN_SHARE * AI_DRAWN_CARD_YARDS
    # The two that depend on the deck, at full strength (``_play_deck_share`` scales them).
    if effect is E.COPIES:
        return gain(yardage_bonus=COPIES_CAP)
    if effect is E.SAME_LEAD:
        return gain(yardage_bonus=SAME_LEAD_YARDS)
    raise KeyError(effect)


def _scheme_effect_yards(gain, effect: FootballCardEffect) -> float:
    """A defense-call effect's expected yards saved per rival snap: its power
    for the lead (``gain``) times the snaps it helps on average
    (``expected_call_effect_power`` / the effect's power)."""
    E = FootballCardEffect
    if effect is E.THIRD_DOWN:
        third_down = gain(defense_card_power=THIRD_DOWN_POWER)
        return third_down * expected_call_effect_power(E.THIRD_DOWN) / THIRD_DOWN_POWER
    if effect is E.PUNISHES_REPEATS:
        return AI_REPEAT_SHARE * gain(yardage_bonus=REPEAT_YARDS)
    if effect is E.TIRES:
        return _tires_yards(gain)
    if effect is E.GOAL_LINE:
        return AI_GOAL_LINE_SHARE * gain(yardage_bonus=GOAL_LINE_STOP_YARDS)
    if effect is E.BALL_HUNTER:
        return BALL_HUNTER_TURNOVER * TURNOVER_YARDS
    # At full strength: ``_call_deck_share`` says how often the deck lets them work.
    if effect is E.SAME_CALL:
        return gain(yardage_bonus=SAME_CALL_YARDS)
    if effect is E.NEW_CALL:
        return gain(yardage_bonus=NEW_CALL_YARDS)
    strong_early = gain(defense_card_power=STRONG_EARLY_POWER)
    # Plan step 22E: power counts scale strong early's gain (yards are linear in
    # power away from the -5 / 25 clamps), which keeps rival building cheap.
    per_power = strong_early / STRONG_EARLY_POWER
    if effect is E.STRONG_EARLY:
        return strong_early * expected_call_effect_power(E.STRONG_EARLY) / STRONG_EARLY_POWER
    # The counts expected per snap over an average drive.
    if effect is E.STAYS_UP:
        return per_power * STAYS_UP_POWER_PER_SNAP * expected_stays_up_count()
    if effect is E.FIRST_DOWNS:
        return per_power * FIRST_DOWN_POWER * expected_first_down_count()
    raise KeyError(effect)


def _leaned(share: float) -> float:
    """How often a team repeats something that makes up ``share`` of its deck, when it
    would rather."""
    return min(1.0, AI_REPEAT_LEAN * share)


def _play_deck_share(definition, deck: list) -> float:
    """How much of its full strength a play's effect has in a deck of these play
    definitions, itself included: 1 for an effect the deck doesn't change."""
    if definition.effect is FootballCardEffect.COPIES:
        copies = sum(other.family is definition.family for other in deck)
        return min(COPIES_CAP, copies // COPIES_PER_YARD) / COPIES_CAP
    if definition.effect is FootballCardEffect.SAME_LEAD:
        later = (AVERAGE_DRIVE_SNAPS - 1) / AVERAGE_DRIVE_SNAPS
        return later * _leaned(sum(other.lead is definition.lead for other in deck) / len(deck))
    return 1.0


def _call_deck_share(definition, deck: list) -> float:
    """The same for a defense call's effect."""
    if definition.effect in (FootballCardEffect.SAME_CALL, FootballCardEffect.NEW_CALL):
        same = sum(other.family is definition.family for other in deck) / len(deck)
        return _leaned(same if definition.effect is FootballCardEffect.SAME_CALL else 1.0 - same)
    return 1.0


def _tired_lead_share(extra_cost: float) -> float:
    """How often the average rival play is led by a tired player, when each costs its lead
    ``extra_cost`` more bars than usual."""
    snaps = drive_bar_odds(cost=OFFENSE_BAR_COST + extra_cost)
    return sum(chance for odds in snaps for bars, chance in odds if is_tired(bars)) / len(snaps)


def _upgrade_yards(card: FootballCardCopy, *, offensive: bool) -> float:
    """A copy's card upgrades in yards per snap it is played or in force: its lead's
    extra power (a No-Tire copy's saved bars counted as power)."""
    power = copy_upgrade_power(card, offensive=offensive)
    return POWER_YARDAGE_MULTIPLIER * power


def _tires_yards(gain) -> float:
    """A Tires call's expected yards saved per rival snap: what the rival's typical lead
    loses to the extra bars it drains (``tires_extra_bars_lost``). Power kept is linear
    in bars above the last bar, so that is a fresh lead missing that many."""
    return gain(offense_energy=dict.fromkeys(FootballPosition, FULL_BARS - tires_extra_bars_lost()))


class _TeamValues:
    """The linear value model for one shop's team (yards per game)."""

    def __init__(
        self, shop: FootballShop, difficulty: FootballAIDifficulty, last_saved_ap: int = 0,
    ) -> None:
        self.shop = shop
        self.difficulty = difficulty
        self.last_saved_ap = last_saved_ap  # what its last shop left (War Chest's guess)
        self._ignored_coach: str | None = None
        self.rescore()

    # Card values come from play estimates; they are refreshed at the start of
    # each shop day and after a Transfer or coach upgrade (lazy re-scoring).
    def rescore(self) -> None:
        self.roster = self.shop.match_roster()
        values = _card_values(
            self.roster,
            tuple(e for e in self.coach_effects() if e.kind in _ESTIMATE_COACH_KINDS),
        )

        # Per card: its plain card plus its effect's extra (plan steps 22D, 22H), an effect
        # that depends on the deck at full strength.
        def play_value(card_id: str) -> float:
            definition = OFFENSIVE_PLAY_CATALOG[card_id]
            plain = plain_play(definition.action)
            return values.plays[plain] + self.family_coach_yards(definition.family) + (
                values.play_effects[plain, definition.effect] if definition.effect else 0.0
            )

        def call_value(card_id: str) -> float:
            definition = DEFENSIVE_SCHEME_CATALOG[card_id]
            plain = plain_call(definition.action)
            return values.calls[plain] + (
                values.call_effects[plain, definition.effect] if definition.effect else 0.0
            )

        self._card_yards = values
        self.play_value = _OnDemand(play_value)
        self.scheme_value = _OnDemand(call_value)
        self._usage: Counter | None = None

    def after_purchase(self) -> None:
        self.roster = self.shop.match_roster()
        self._usage = None

    def coach_effects(self) -> tuple[FootballCoachUpgradeEffect, ...]:
        return tuple(
            card.coach_upgrade_effect for card in self.shop.owned_coach_upgrades
            if card.coach_upgrade_effect is not None and card.card_id != self._ignored_coach
        )

    def family_coach_yards(self, family) -> float:
        """Vertical Threat's yards a snap on this play: it counts only when the play gains."""
        return AI_COMPLETION_SHARE * sum(
            effect.magnitude for effect in self.coach_effects()
            if effect.kind is _K.OFFENSIVE_FAMILY_YARDAGE_DELTA and effect.family is family
        )

    def owns_coach(self, kind: FootballCoachUpgradeKind) -> bool:
        return any(effect.kind is kind for effect in self.coach_effects())

    def team_power_yards(self, power: float) -> float:
        """Yards a game from ``power`` more for all 8 players."""
        return sum(self.yards_per_game(position, power) for position in FootballPosition)

    def war_chest_ap_value(self) -> float:
        """Yards one saved AP is worth in the next match with War Chest, else 0."""
        if not self.owns_coach(_K.SAVED_AP_POWER):
            return 0.0
        return self.team_power_yards(1.0) / WAR_CHEST_AP_STEP

    def later_shops(self) -> int:
        return max(0, LAST_RIVAL_SHOP_WEEK - self.shop.game_number)

    def small_playbook_change(self, before: int, after: int) -> float:
        """Yards a game Small Playbook gains or loses as the offensive deck changes size."""
        magnitude = sum(e.magnitude for e in self.coach_effects() if e.kind is _K.SMALL_PLAYBOOK_YARDS)
        limit = SMALL_PLAYBOOK_MAX_CARDS
        return SNAPS_PER_GAME * magnitude * ((after <= limit) - (before <= limit)) if magnitude else 0.0

    def power_floor(self, offense: bool) -> float | None:
        return coach_power_floor(self.coach_effects(), offense=offense)

    # -- decks ------------------------------------------------------------------
    def play_cards(self) -> list[FootballPlayDefinition]:
        """The plays an assistant coach is valued for: the owned ones."""
        return [OFFENSIVE_PLAY_CATALOG[card.card_id] for card in self.shop.offensive_deck
                if card.card_id in OFFENSIVE_PLAY_CATALOG]

    def call_cards(self) -> list:
        return [DEFENSIVE_SCHEME_CATALOG[card.card_id] for card in self.shop.defensive_deck]

    def stamina_of(self, position: FootballPosition) -> float:
        offense = position in OFFENSIVE_POSITIONS
        return effective_player_stamina(
            self.roster.players[position], coach_stamina_bonus(self.coach_effects(), offense=offense),
        )

    def tired_yards(self, position: FootballPosition, share: float) -> float:
        """Yards a snap led by an offensive player who leads ``share`` of the deck loses
        to tiredness: a deck that leans on one player wears them out."""
        kept = average_drive_power(
            self.stamina_of(position), floor=self.power_floor(True), share=round(share, 3),
        )
        return self.roster.players[position].power * (1.0 - kept) * POWER_YARDAGE_MULTIPLIER

    def offense_values(
        self, deck: tuple[FootballCardCopy, ...] | None = None, extra: str | None = None,
    ) -> list[float]:
        """Every play card's value in ``deck`` (default: the owned one) plus an offered
        ``extra`` card id."""
        deck = self.shop.offensive_deck if deck is None else deck
        cards = [(c.card_id, _upgrade_yards(c, offensive=True)) for c in deck
                 if c.card_id in OFFENSIVE_PLAY_CATALOG]
        if extra is not None:
            cards.append((extra, 0.0))
        leads = Counter(OFFENSIVE_PLAY_CATALOG[card_id].lead for card_id, _ in cards)
        tired = {lead: self.tired_yards(lead, count / len(cards)) for lead, count in leads.items()}
        power = {lead: POWER_YARDAGE_MULTIPLIER * bonus for lead, bonus in self.star_power(cards).items()}
        definitions = [OFFENSIVE_PLAY_CATALOG[card_id] for card_id, _ in cards]
        return [
            self.play_value[card_id] + upgrade - tired[definition.lead] + power.get(definition.lead, 0.0)
            - (1.0 - _play_deck_share(definition, definitions))
            * (self._card_yards.play_effects[plain_play(definition.action), definition.effect]
               if definition.effect in _DECK_EFFECTS else 0.0)
            for (card_id, upgrade), definition in zip(cards, definitions)
        ]

    def star_power(self, cards) -> dict[FootballPosition, float]:
        """Star Treatment's power for the leads of these (card id, _) pairs, if it is owned."""
        bonus = sum(e.magnitude for e in self.coach_effects() if e.kind is _K.MAIN_LEAD_POWER)
        if not bonus:
            return {}
        copies = [FootballCardCopy(str(index), card_id) for index, (card_id, _) in enumerate(cards)]
        return dict.fromkeys(main_leads(copies), bonus)

    def defense_values(
        self, deck: tuple[FootballCardCopy, ...] | None = None, extra: str | None = None,
    ) -> list[float]:
        deck = self.shop.defensive_deck if deck is None else deck
        cards = [(c.card_id, _upgrade_yards(c, offensive=False)) for c in deck]
        if extra is not None:
            cards.append((extra, 0.0))
        definitions = [DEFENSIVE_SCHEME_CATALOG[card_id] for card_id, _ in cards]
        return [
            self.scheme_value[card_id] + upgrade
            - (1.0 - _call_deck_share(definition, definitions))
            * (self._card_yards.call_effects[plain_call(definition.action), definition.effect]
               if definition.effect in _DECK_EFFECTS else 0.0)
            for (card_id, upgrade), definition in zip(cards, definitions)
        ]

    def deck_value(self, offense: list[float] | None = None,
                   defense: list[float] | None = None) -> float:
        offense = self.offense_values() if offense is None else offense
        defense = self.defense_values() if defense is None else defense
        return SNAPS_PER_GAME * (
            expected_best(offense, OFFENSE_HAND)
            + DEFENSE_WEIGHT * expected_best(defense, DEFENSE_HAND)
        )

    # -- positions --------------------------------------------------------------
    def usage(self) -> Counter:
        """Per position: the share of its deck it leads."""
        if self._usage is not None:
            return self._usage
        weights: Counter = Counter()
        for offense, definitions in (
            (True, [OFFENSIVE_PLAY_CATALOG[c.card_id] for c in self.shop.offensive_deck
                    if c.card_id in OFFENSIVE_PLAY_CATALOG]),
            (False, [DEFENSIVE_SCHEME_CATALOG[c.card_id] for c in self.shop.defensive_deck]),
        ):
            for lead, count in Counter(definition.lead for definition in definitions).items():
                weights[lead] += count / len(definitions) * (1.0 if offense else DEFENSE_WEIGHT)
        self._usage = weights
        return weights

    def power_equivalent(self, position: FootballPosition, power: float,
                         stamina: float, big_play: float) -> float:
        weights = HARD_STAT_WEIGHTS if self.difficulty is _D.HARD else SCORE_STAT_WEIGHTS
        stamina_weight = weights[1]
        if stamina_weight is None:
            stamina_weight = self.stamina_power_per_point(position)
        return weights[0] * power + stamina_weight * stamina + 100 * big_play / stat_trade(position).big_play

    def stamina_power_per_point(self, position: FootballPosition) -> float:
        """Power one full point of stamina is worth to this player (Hard's weight).

        From the energy model: the average power the player keeps over a typical
        drive (``average_drive_power``, ``average_call_power``) at their effective stamina and
        ``STAMINA_VALUE_STEP`` more, scaled to a full point of stamina.
        """
        stamina = self.stamina_of(position)
        higher = min(1.0, stamina + STAMINA_VALUE_STEP)
        if higher <= stamina:
            return 0.0
        offense = position in OFFENSIVE_POSITIONS
        model = average_drive_power if offense else average_call_power
        floor = self.power_floor(offense)
        gain = model(higher, floor=floor) - model(stamina, floor=floor)
        return self.roster.players[position].power * gain / (higher - stamina)

    def yards_per_game(self, position: FootballPosition, power_equivalent: float) -> float:
        return (
            power_equivalent * self.usage()[position] * POWER_YARDAGE_MULTIPLIER * SNAPS_PER_GAME
        )

    def horizon(self) -> int:
        remaining = FINAL_GAME_NUMBER - self.shop.game_number + 1
        return max(1, min(remaining, HORIZON_CAP[self.difficulty]))

    # -- offers -----------------------------------------------------------------
    def upgrade_per_game(self, upgrade: FootballUpgrade) -> float:
        player = self.roster.players[upgrade.position]
        if upgrade.stat is FootballUpgradeStat.POWER:
            deltas = (upgrade.amount, 0.0, 0.0)
        elif upgrade.stat is FootballUpgradeStat.STAMINA:
            deltas = (0.0, min(upgrade.amount, 1.0 - player.stamina), 0.0)
        else:
            deltas = (0.0, 0.0, min(upgrade.amount, MAX_BIG_PLAY - player.big_play))
        return self.yards_per_game(
            upgrade.position, self.power_equivalent(upgrade.position, *deltas)
        )

    def card_value(self, card: FootballShopCard) -> float | None:
        """The offer's value (yards per game x games), or None to never buy it."""
        horizon = self.horizon()
        if card.upgrade is not None:
            games = (
                1 if card.upgrade.duration is FootballUpgradeDuration.TEMPORARY else horizon
            )
            return self.upgrade_per_game(card.upgrade) * games
        if card.transfer is not None:
            return self._transfer_value(card, horizon)
        if card.coach_upgrade_effect is not None:
            value = self.coach_value(card.coach_upgrade_effect)
            return None if value is None else value * horizon
        if card.sponsor is not None:
            return self.later_shops() * FUTURE_AP_VALUE_PER_SHOP
        if card.payday is not None:
            profit = self.payday_profit(card)
            return profit * FUTURE_AP_VALUE_PER_SHOP if profit > 0 else None
        if card.is_bye_week:
            return None  # a rival has no schedule to skip
        size = len(self.shop.offensive_deck)
        if card.football_card is not None:
            base = self.deck_value()
            if isinstance(card.football_card, FootballPlayDefinition):
                offense = self.offense_values(extra=card.football_card.card_id)
                return (
                    self.deck_value(offense=offense) - base
                    + self.small_playbook_change(size, size + 1)
                ) * horizon
            defense = self.defense_values(extra=card.football_card.card_id)
            return (self.deck_value(defense=defense) - base) * horizon
        if card.bonus_card is not None:
            value = self.bonus_value(card.bonus_card.action)
            if value is None:
                return None
            return (value + self.small_playbook_change(size, size + 1)) * horizon
        if card.is_removal:
            best = self.best_removal()
            return None if best is None else best[1] * horizon
        if card.card_upgrade is not None:
            best = self.best_card_upgrade(card.card_upgrade)
            return None if best is None else best[1] * horizon
        return None

    def payday_profit(self, card: FootballShopCard) -> int:
        """AP a Payday card brings beyond its price, with the decks as they are."""
        assert card.payday is not None
        return payday_payout(
            card.payday, self.shop.offensive_deck, self.shop.defensive_deck,
        ) - card.cost

    def perks_power(self, player: FootballPlayer) -> float:
        """A player's perks as power on the snaps they lead. Without a plan all 20 count the same."""
        return PERK_POWER * len(player.perks)

    def _transfer_value(self, card: FootballShopCard, horizon: int) -> float | None:
        transfer = card.transfer
        assert transfer is not None
        player = self.shop.state.transfer_offers.get(card.card_id)
        if player is None:
            return None
        current = self.shop.roster.players[transfer.position]  # run stats, no temporaries
        equivalent = self.power_equivalent(
            transfer.position, player.power - current.power,
            player.stamina - current.stamina, player.big_play - current.big_play,
        ) + self.perks_power(player) - self.perks_power(current)
        lost = sum(
            self.upgrade_per_game(upgrade)
            for upgrade in self.shop.state.pending_player_upgrades
            if upgrade.position is transfer.position
        )
        if transfer.position in self.shop.sponsors:
            lost += self.later_shops() * FUTURE_AP_VALUE_PER_SHOP
        return self.yards_per_game(transfer.position, equivalent) * horizon - lost

    def energy_play_value(self, bars_lost: float, bars: float) -> float:
        """Yards from giving ``bars`` back to the four offensive players, each
        ``bars_lost`` down, for the rest of an average drive
        (``ENERGY_REMAINING_SNAPS`` snaps): each player's average power kept
        gained at the snaps they play (``restored_drive_power``) times their share
        of snaps (usage)."""
        usage = self.usage()
        total = 0.0
        for position in OFFENSIVE_POSITIONS:
            player = self.roster.players[position]
            gained = restored_drive_power(self.stamina_of(position), bars_lost, bars, floor=self.power_floor(True))
            total += (
                player.power * gained * POWER_YARDAGE_MULTIPLIER * usage[position]
                * ENERGY_REMAINING_SNAPS
            )
        return total

    def bonus_value(self, action: FootballBonusCardAction) -> float | None:
        if action is FootballBonusCardAction.CHALLENGE:
            return None  # the AI has no challenge moment
        offense = self.offense_values()
        defense = self.defense_values()
        extra_offense = expected_best(offense, OFFENSE_HAND + 1) - expected_best(offense, OFFENSE_HAND)
        extra_defense = DEFENSE_WEIGHT * (
            expected_best(defense, DEFENSE_HAND + 1) - expected_best(defense, DEFENSE_HAND)
        )
        # An extra offensive card helps for the rest of the drive (about 3
        # snaps); an extra scheme for the next defensive drive (about 6).
        # Each card already owned with the same effect halves, thirds, ... the
        # next one's share of it: after one discard the rival's hand is already
        # short, and an extra card on top of an extra card adds less.
        def owned_with(actions: frozenset[FootballBonusCardAction]) -> int:
            return sum(
                1 for c in self.shop.offensive_deck
                if c.card_id in BONUS_CARD_CATALOG
                and BONUS_CARD_CATALOG[c.card_id].action in actions
            )

        offense_draw = 3 * extra_offense / (1 + owned_with(OFFENSIVE_DRAW_BONUS_ACTIONS))
        defense_draw = 6 * extra_defense / (1 + owned_with(DEFENSIVE_DRAW_BONUS_ACTIONS))
        discard = OPPONENT_DISCARD_VALUE / (1 + owned_with(DISCARD_BONUS_ACTIONS))
        own = BONUS_CARD_CATALOG[action.value].offense_bars
        if own:
            value = 0.0
            for bars, chance in drive_bar_odds()[ENERGY_MID_DRIVE_SNAP]:
                lost = min(FULL_BARS - MIN_BARS, FULL_BARS - bars + ENERGY_CARD_EXTRA_LOST * own)
                value += chance * (
                    self.energy_play_value(lost, BONUS_CARD_TEAM_BARS + own)
                    - self.energy_play_value(lost, BONUS_CARD_TEAM_BARS)
                )
            value /= 1 + owned_with(ENERGY_BONUS_ACTIONS)
        else:
            value = {
                FootballBonusCardAction.OFFENSIVE_DRAW: offense_draw,
                FootballBonusCardAction.DEFENSIVE_DRAW: defense_draw,
                FootballBonusCardAction.OPPONENT_DISCARD: discard,
                FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD: offense_draw + discard,
                FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD: defense_draw + discard,
            }[action]
        deck_size = len(self.shop.offensive_deck) + 1  # with the offered copy
        owned = sum(1 for c in self.shop.offensive_deck if c.card_id == action.value)
        extra_plays = (
            bonus_plays_per_game(owned + 1, deck_size) - bonus_plays_per_game(owned, deck_size)
        )
        return value * extra_plays * BONUS_CARD_VALUE_WEIGHT

    def best_card_upgrade(self, upgrade: FootballCardUpgrade) -> tuple[str, float] | None:
        """(copy id, value gain per game) of the owned play or call copy that gains
        most from ``upgrade`` (plan step 22G): a copy that is often the best in
        hand gains most. None when no copy can take it."""
        best: tuple[str, float] | None = None
        base = self.deck_value()
        for offense, deck in ((True, self.shop.offensive_deck), (False, self.shop.defensive_deck)):
            for index, card in enumerate(deck):
                if not upgradable(card, upgrade):
                    continue
                changed = deck[:index] + (card.with_upgrade(upgrade),) + deck[index + 1:]
                value = (
                    self.deck_value(offense=self.offense_values(changed)) if offense
                    else self.deck_value(defense=self.defense_values(changed))
                ) - base
                if best is None or value > best[1]:
                    best = (card.copy_id, value)
        return best

    def best_removal(self) -> tuple[str, float] | None:
        """(copy id, value gain per game) of the best play or call copy to remove.

        Never a bonus card, never the last card of a play, never below the deck minimum.
        """
        best: tuple[str, float] | None = None
        base = self.deck_value()
        for offense, deck, catalog in (
            (True, self.shop.offensive_deck, OFFENSIVE_PLAY_CATALOG),
            (False, self.shop.defensive_deck, DEFENSIVE_SCHEME_CATALOG),
        ):
            if len(deck) <= MIN_PLAYBOOK_DECK_SIZE:
                continue
            family_counts = Counter(
                catalog[c.card_id].family for c in deck if c.card_id in catalog
            )
            for index, card in enumerate(deck):
                if card.card_id not in catalog or family_counts[catalog[card.card_id].family] == 1:
                    continue
                rest = deck[:index] + deck[index + 1:]
                value = (
                    self.deck_value(offense=self.offense_values(rest))
                    + self.small_playbook_change(len(deck), len(rest)) if offense
                    else self.deck_value(defense=self.defense_values(rest))
                ) - base
                if best is None or value > best[1]:
                    best = (card.copy_id, value)
        return best

    def weakest_coach(self) -> tuple[FootballShopCard, float] | None:
        """The owned coach worth least to this team, and its yards a game."""
        worst: tuple[FootballShopCard, float] | None = None
        for card in self.shop.owned_coach_upgrades:
            self._ignored_coach = card.card_id  # its value over not having it
            value = self.coach_value(card.coach_upgrade_effect) or 0.0
            self._ignored_coach = None
            if worst is None or value < worst[1]:
                worst = (card, value)
        return worst

    def coach_value(self, effect: FootballCoachUpgradeEffect) -> float | None:
        """Yards a game this coach adds to the ones already owned (None: never buy)."""
        if effect.kind is _K.WIN_STREAK_POWER:
            return None  # a rival plays no schedule, so it has no wins in a row
        value = self._own_coach_value(effect)
        if effect.kind is not _K.OTHER_COACHES_POWER:
            # One more coach for a Coach of the Year already on the staff.
            others = len(self.coach_effects()) - 1
            value += sum(
                self.team_power_yards(
                    min(MAX_COACH_OF_THE_YEAR_POWER, owned.magnitude * (others + 1))
                    - min(MAX_COACH_OF_THE_YEAR_POWER, owned.magnitude * others)
                )
                for owned in self.coach_effects() if owned.kind is _K.OTHER_COACHES_POWER
            )
        return value

    def _own_coach_value(self, effect: FootballCoachUpgradeEffect) -> float:
        kind = effect.kind
        roster = self.roster
        offense = [p for p in FootballPosition if p in OFFENSIVE_POSITIONS]
        defense = [p for p in FootballPosition if p not in OFFENSIVE_POSITIONS]
        if kind in (_K.OFFENSE_POWER_BOOST, _K.DEFENSE_POWER_BOOST):
            positions = offense if kind is _K.OFFENSE_POWER_BOOST else defense
            return sum(
                self.yards_per_game(p, effect.magnitude) for p in positions
            )
        if kind in (_K.OFFENSE_STAMINA_BOOST, _K.DEFENSE_STAMINA_BOOST):
            positions = offense if kind is _K.OFFENSE_STAMINA_BOOST else defense
            return sum(
                self.yards_per_game(p, self.power_equivalent(
                    p, 0.0, min(effect.magnitude, 1.0 - roster.players[p].stamina), 0.0))
                for p in positions
            )
        if kind in (_K.SAVED_AP_POWER, _K.OTHER_COACHES_POWER):
            return self.team_power_yards(start_power(
                effect, saved_ap=self.last_saved_ap, win_streak=0,
                coaches=len(self.coach_effects()) + 1,
            ))
        if kind is _K.OFFENSIVE_FAMILY_YARDAGE_DELTA:
            plays = self.play_cards()
            share = sum(p.family is effect.family for p in plays) / max(1, len(plays))
            # A play the deck has few of comes up oftener than its share when it is worth more.
            return SNAPS_PER_GAME * share * 1.5 * effect.magnitude * AI_COMPLETION_SHARE
        if kind is _K.INTERCEPTION_RISK_REDUCTION:
            return SNAPS_PER_GAME * 0.5 * 0.02 * effect.magnitude * TURNOVER_YARDS
        if kind is _K.SPECIAL_TEAMS:
            returns = (KICKOFFS_RECEIVED_PER_GAME * (1.0 - KICKOFF_TOUCHBACK_CHANCE)
                       + PUNTS_RECEIVED_PER_GAME * PUNT_RETURN_CHANCE)
            return (returns * effect.magnitude + FEWER_BLOCKS_YARDS
                    + FIELD_GOALS_PER_GAME * SPECIAL_TEAMS_FIELD_GOAL_BONUS * FIELD_GOAL_YARDS)
        if kind is _K.OFFENSIVE_PLAY_CLOCK_DELTA:
            return 0.5 if effect.magnitude < 0 else 0.0
        return self._situational_coach_value(effect)

    def _situational_coach_value(self, effect: FootballCoachUpgradeEffect) -> float:
        """The situational coaches (plan steps 22F and 22K), in yards a game for this team's roster
        and decks (``football_coach_effects`` has the rules)."""
        kind = effect.kind
        roster = self.roster
        plays = self.play_cards()
        if kind is _K.HALFTIME_TRAILING_POWER:
            return HALFTIME_TRAIL_CHANCE * SECOND_HALF_SHARE * sum(
                self.yards_per_game(p, effect.magnitude) for p in FootballPosition
            )
        if kind is _K.FOURTH_DOWN_PLAY:
            return FOURTH_DOWN_PLAYS_PER_GAME * effect.magnitude
        if kind in (_K.OFFENSE_POWER_FLOOR, _K.DEFENSE_POWER_FLOOR):
            offense = kind is _K.OFFENSE_POWER_FLOOR
            current = self.power_floor(offense)
            floor = effect.magnitude if current is None else max(current, effect.magnitude)
            total = 0.0
            for p in FootballPosition:
                if (p in OFFENSIVE_POSITIONS) is not offense:
                    continue
                stamina = self.stamina_of(p)
                kept = (
                    average_drive_power(stamina, FLOOR_DRIVE_SNAPS, floor)
                    - average_drive_power(stamina, FLOOR_DRIVE_SNAPS, current)
                )
                total += self.yards_per_game(p, roster.players[p].power * kept)
            return total
        if kind is _K.FAMILY_VARIETY_YARDS:
            # Expected different families among a drive's earlier snaps when each
            # snap's family follows the deck's shares, averaged over the drive.
            counts = Counter(p.family for p in plays)
            shares = [count / max(1, len(plays)) for count in counts.values()]
            per_snap = sum(
                min(MAX_FAMILY_VARIETY_YARDS, effect.magnitude * sum(
                    1.0 - (1.0 - share) ** earlier for share in shares
                ))
                for earlier in range(AVERAGE_DRIVE_SNAPS)
            ) / AVERAGE_DRIVE_SNAPS
            return SNAPS_PER_GAME * per_snap
        if kind is _K.FAMILY_SWITCH_YARDS:
            # A snap after the drive's first follows the other kind this often.
            run_share = sum(p.family in RUN_FAMILIES for p in plays) / max(1, len(plays))
            later = (AVERAGE_DRIVE_SNAPS - 1) / AVERAGE_DRIVE_SNAPS
            return SNAPS_PER_GAME * effect.magnitude * 2 * run_share * (1.0 - run_share) * later
        if kind is _K.DRIVE_FIRST_DOWN_YARDS:
            return SNAPS_PER_GAME * sum(
                min(MAX_FIRST_DOWN_YARDS, effect.magnitude * AI_FIRST_DOWN_SHARE * earlier)
                for earlier in range(AVERAGE_DRIVE_SNAPS)
            ) / AVERAGE_DRIVE_SNAPS
        if kind is _K.SMALL_PLAYBOOK_YARDS:
            small = len(self.shop.offensive_deck) <= SMALL_PLAYBOOK_MAX_CARDS
            return SNAPS_PER_GAME * effect.magnitude if small else 0.0
        if kind is _K.OFFENSIVE_IDENTITY_YARDS:
            runs = sum(p.family in RUN_FAMILIES for p in plays)
            passes = sum(p.family in PASS_FAMILIES for p in plays)
            total = max(1, len(plays))
            return SNAPS_PER_GAME * effect.magnitude * (
                (runs / total if runs >= IDENTITY_MIN_COPIES else 0.0)
                + (passes / total if passes >= IDENTITY_MIN_COPIES else 0.0)
            )
        if kind is _K.DEFENSIVE_IDENTITY_YARDS:
            calls = self.call_cards()
            runs = sum(call.family in RUN_FAMILIES for call in calls)
            passes = sum(call.family in PASS_FAMILIES for call in calls)
            return SNAPS_PER_GAME * effect.magnitude * (
                (RIVAL_RUN_SHARE if runs >= IDENTITY_MIN_COPIES else 0.0)
                + (1.0 - RIVAL_RUN_SHARE if passes >= IDENTITY_MIN_COPIES else 0.0)
            )
        return SNAPS_PER_GAME * self._strategy_coach_yards(effect, plays)

    def _strategy_coach_yards(self, effect: FootballCoachUpgradeEffect, plays: list) -> float:
        """Plan step 29's coaches, in yards a snap for this team's decks, perks, and head
        coaches as they are."""
        kind, magnitude = effect.kind, effect.magnitude
        run_share = sum(p.family in RUN_FAMILIES for p in plays) / max(1, len(plays))
        later = (AVERAGE_DRIVE_SNAPS - 1) / AVERAGE_DRIVE_SNAPS
        if kind is _K.RUN_STREAK_YARDS:
            counts = Counter(p.family for p in plays if p.family in RUN_FAMILIES)
            repeats = sum((count / max(1, len(plays))) ** 2 for count in counts.values())
            return magnitude * later * _leaned(repeats)
        if kind is _K.AFTER_COMPLETION_YARDS:
            return magnitude * (1.0 - run_share) * AI_COMPLETION_SHARE ** 2  # caught, then caught again
        if kind in (_K.RUN_BIG_PLAY, _K.PASS_BIG_PLAY):
            share = run_share if kind is _K.RUN_BIG_PLAY else 1.0 - run_share
            return share * self._big_play_yards(magnitude, FootballPosition.QB)
        if kind is _K.RIVAL_RUN_FUMBLE:
            return RIVAL_RUN_SHARE * magnitude * TURNOVER_YARDS
        if kind is _K.RIVAL_PASS_SACK:
            return (1.0 - RIVAL_RUN_SHARE) * magnitude * AI_SACK_YARDS
        if kind is _K.RIVAL_RUN_LOSS:
            return RIVAL_RUN_SHARE * magnitude * AI_LOST_RUN_YARDS
        if kind is _K.RIVAL_PASS_INCOMPLETE:
            return (1.0 - RIVAL_RUN_SHARE) * magnitude * AI_INCOMPLETE_YARDS
        if kind is _K.REPEAT_PLAY_ENERGY:
            counts = Counter(p.family for p in plays)
            repeats = sum((count / max(1, len(plays))) ** 2 for count in counts.values())
            return later * _leaned(repeats) * NO_TIRE_POWER_EQUIVALENT * POWER_YARDAGE_MULTIPLIER
        if kind is _K.MAIN_LEAD_POWER:
            leads = main_leads(plays)
            return sum(p.lead in leads for p in plays) / max(1, len(plays)) * magnitude * POWER_YARDAGE_MULTIPLIER
        head = coaches_for_assignment(self.roster.coach_assignment)
        perks = Counter(perk for player in self.roster.players.values() for perk in player.perks)
        owned = Counter(card.card_id for card in self.shop.offensive_deck)
        if kind is _K.HAND_COUNT_YARDS:
            sources = perks[FootballPlayerPerkKind.SPARK_PLUG] + sum(
                p.effect is FootballCardEffect.DRAWS for p in plays
            ) + sum(owned[action.value] for action in OFFENSIVE_DRAW_BONUS_ACTIONS)
            extra = AI_HAND_CHANGE + AI_HAND_CHANGE_PER_SOURCE * sources
            if head[0] is not None and head[0].kind is FootballCoachKind.BIG_HAND:
                extra += head[0].value
            return magnitude * min(1.0, extra)
        if kind is _K.SHORT_HAND_YARDS:
            short = AI_HAND_CHANGE + AI_HAND_CHANGE_PER_SOURCE * perks[FootballPlayerPerkKind.PICKPOCKET]
            if head[1] is not None and head[1].kind is FootballCoachKind.HAND_RAID:
                short += head[1].value
            return magnitude * min(1.0, short)
        calls = self.call_cards()
        shares = [count / max(1, len(calls)) for count in Counter(call.family for call in calls).values()]
        # Every defensive drive but the first; a game has about as many as a drive has snaps.
        if kind is _K.SAME_CALL_STREAK_YARDS:
            return magnitude * later * _leaned(sum(share * share for share in shares))
        if kind is _K.CALL_VARIETY_YARDS:
            return magnitude * later * _leaned(1.0 - sum(share * share for share in shares))
        if kind is _K.TAKEAWAY_DRIVE_YARDS:
            hunters = (perks[FootballPlayerPerkKind.BALL_HAWK]
                       + (head[1] is not None and head[1].kind is FootballCoachKind.TAKEAWAYS))
            return magnitude * AI_TAKEAWAY_DRIVE_SHARE * (1.0 + 0.5 * hunters)
        if kind is _K.TIRED_LEAD_YARDS:
            extra = (head[1].value if head[1] is not None and head[1].kind is FootballCoachKind.WEAR_DOWN else 0.0)
            return magnitude * _tired_lead_share(extra + 0.25 * perks[FootballPlayerPerkKind.BRUISER])
        if kind is _K.ALLOWED_FIRST_DOWN_YARDS:
            return magnitude * expected_first_down_count()
        raise KeyError(kind)

    @staticmethod
    def _big_play_yards(big_play: float, position: FootballPosition) -> float:
        """Yards a snap that much more Big Play is worth to the snap's lead, at the draft's rate."""
        return 100 * big_play / stat_trade(position).big_play * POWER_YARDAGE_MULTIPLIER


def _knapsack(
    options: list[tuple[float, int, tuple]], capacity: int, keep: Callable[[int], float] | None = None,
) -> list:
    """The most valuable set of options whose costs fit ``capacity`` (0/1), with what the AP
    left over is worth (``keep``)."""
    best: dict[int, tuple[float, list]] = {0: (0.0, [])}
    for option in options:
        value, cost, _action = option
        for used, (total, chosen) in sorted(best.items(), reverse=True):
            spent = used + cost
            if spent <= capacity and (spent not in best or best[spent][0] < total + value):
                best[spent] = (total + value, chosen + [option])
    if keep is not None:
        return max(best.items(), key=lambda item: item[1][0] + keep(capacity - item[0]))[1][1]
    return max(best.values(), key=lambda item: item[0])[1]


def rival_bounty_ap(roster: FootballRoster) -> int:
    return RIVAL_BOUNTY_AP * sum(
        FootballPlayerPerkKind.BOUNTY_HUNTER in player.perks for player in roster.players.values()
    )


class FootballAIShopPolicy:
    """One difficulty's shopping (docs/ai-shopping-proposal.md §2.3), toward ``plans`` if it has
    any (every rival does)."""

    def __init__(
        self, difficulty: FootballAIDifficulty, rng: random.Random, plans: RivalPlans | None = None,
    ) -> None:
        self.difficulty = difficulty
        self.rng = rng
        self.plans = plans
        self.purchases: list[tuple[int, str]] = []
        self.saved_ap: list[int] = []
        self.next_days = 0
        self.unlocks = 0
        self.removals = 0
        self.coaches_sold = 0

    def _coach_swaps(self, shop: FootballShop, values: _TeamValues) -> list[tuple[float, int, tuple]]:
        """With a full staff, offers that replace the weakest coach: worth the gain, for
        the price less what the sale brings back. Easy never sells."""
        if self.difficulty is _D.EASY or not shop.state.coaches_full:
            return []
        offers = [
            (index, slot.card) for index, slot in enumerate(shop.state.section(FootballShopSection.TEAM).slots)
            if slot.card is not None and slot.card.coach_upgrade_effect is not None and not slot.purchased
        ]
        weakest = values.weakest_coach() if offers else None
        if weakest is None:
            return []
        sold, kept_value = weakest
        swaps = []
        values._ignored_coach = sold.card_id  # what the offer adds to the other four
        for index, card in offers:
            back = coach_sale_price(sold.cost)
            if card.cost > shop.remaining_ap + back:
                continue
            value = values.coach_value(card.coach_upgrade_effect)
            if value is not None and value > 0 and value >= COACH_SWAP_MARGIN * kept_value:
                swaps.append((
                    (value - kept_value) * values.horizon(), max(1, card.cost - back),
                    ("swap", FootballShopSection.TEAM, index, card, sold.card_id),
                ))
        values._ignored_coach = None
        return swaps

    def _buy_profitable_paydays(self, shop: FootballShop, values: _TeamValues) -> None:
        """Standard and Hard take a Payday card that pays more than it costs at once."""
        if self.difficulty is _D.EASY:
            return
        slots = shop.state.section(FootballShopSection.PLAYBOOK).slots
        for index, slot in enumerate(slots):
            card = slot.card
            if (card is None or card.payday is None or slot.purchased
                    or card.cost > shop.remaining_ap or values.payday_profit(card) <= 0):
                continue
            shop.buy_card(FootballShopSection.PLAYBOOK, index)
            self.purchases.append((shop.game_number, card.card_id))

    def _options(self, shop: FootballShop, values: _TeamValues) -> list[tuple[float, int, tuple]]:
        ap = shop.remaining_ap
        owned_coach = {card.card_id for card in shop.state.owned_coach_upgrades}
        options = []
        for section_state in shop.state.sections:
            for index, slot in enumerate(section_state.slots):
                card = slot.card
                if (
                    not slot.unlocked or card is None or slot.purchased
                    or slot.disabled_reason or card.cost > ap
                    or card.card_id in owned_coach
                    # Easy never removes cards (§8 #5), so it never sees the offer.
                    or (card.is_removal and self.difficulty is _D.EASY)
                ):
                    continue
                value = values.card_value(card)
                if value is not None:
                    options.append((value, card.cost, ("buy", section_state.section, index, card)))
        if self.difficulty is not _D.EASY:
            later = FINAL_GAME_NUMBER - shop.game_number + 1
            for (section, slot_number), per_shop in UNLOCK_VALUE_PER_SHOP.items():
                cost = shop.unlock_cost(section, slot_number)
                available, _reason = shop.unlock_availability(section, slot_number)
                if available and cost is not None and cost <= ap:
                    options.append((
                        per_shop * min(later, UNLOCK_SHOP_CAP), cost,
                        ("unlock", section, slot_number, None),
                    ))
        return options + self._coach_swaps(shop, values)

    def _next_day_worth_it(self, shop: FootballShop, days_left: int) -> bool:
        """Whether its rising price still leaves enough AP to use the new offers."""
        return days_left > 0 and shop.remaining_ap - shop.next_day_price >= NEXT_DAY_AP_LEFT

    def _values(self, shop: FootballShop) -> _TeamValues:
        last_saved = self.saved_ap[-1] if self.saved_ap else 0
        if self.plans is None:
            return _TeamValues(shop, self.difficulty, last_saved)
        from src.engine.football_ai_plan_values import PlannedTeamValues

        return PlannedTeamValues(shop, self.difficulty, last_saved, self.plans)

    def _choose(
        self, options, ap: int, next_day: bool, week: int, war_chest: float = 0.0,
        keep: Callable[[int], float] | None = None,
    ):
        """The offer to take now, or None. ``keep`` is what a planned rival's unspent AP is
        worth to it by the amount: an offer has to beat what spending it loses."""
        threshold = BUY_THRESHOLD[self.difficulty]
        if not options:
            return None
        if self.difficulty is _D.EASY:
            if self.rng.random() < (EASY_RANDOM_PICK_CHANCE if keep is None else EASY_PLAN_RANDOM_CHANCE):
                return self.rng.choice(options)
            low, high = EASY_NOISE
        elif self.difficulty is _D.STANDARD:
            low, high = STANDARD_NOISE
        else:
            # Hard plans the visit: the best set within its AP, Transfers first.
            # Each offer counts for what it adds over keeping its AP (``HARD_SAVE_VALUE``).
            saving = HARD_SAVE_VALUE.get(week, 0.0) if week < LAST_RIVAL_SHOP_WEEK else 0.0
            limit = HARD_SAVE_LIMIT
            if war_chest and ap <= WAR_CHEST_FULL_AP:  # more saved AP adds no more power
                saving, limit = saving + war_chest, WAR_CHEST_FULL_AP
            chosen = _knapsack([
                (value - saving * cost, cost, action) for value, cost, action in options
                if value / cost >= threshold and value > saving * cost
            ], ap, keep)
            if not chosen and not next_day and (not saving or ap > limit):
                # Nothing to reroll or save for: anything that helps at all.
                chosen = _knapsack([o for o in options if o[0] > 0], ap, keep)
            if not chosen:
                return None
            return max(chosen, key=lambda o: (
                o[2][3] is not None and o[2][3].transfer is not None, o[0],
            ))
        lost = {cost: keep(ap) - keep(ap - cost) if keep is not None else 0.0 for _v, cost, _a in options}
        scored = [((value * self.rng.uniform(low, high) - lost[cost]) / cost, (value, cost, action))
                  for value, cost, action in options]
        best_score, best = max(scored, key=lambda item: item[0])
        if self.difficulty is _D.EASY:
            burning = keep is not None and not next_day and ap > EASY_PILE_AP
            return best if best_score > threshold or burning else None
        return best if best_score >= threshold else None

    def shop_visit(self, shop: FootballShop) -> None:
        values = self._values(shop)
        easy_planner = self.difficulty is _D.EASY and self.plans is not None
        days_left = EASY_PLAN_NEXT_DAYS if easy_planner else NEXT_DAYS_PER_VISIT[self.difficulty]
        while not shop.finished:
            self._buy_profitable_paydays(shop, values)
            next_day = self._next_day_worth_it(shop, days_left) and (
                not easy_planner or shop.remaining_ap > EASY_STOP_AP)
            choice = self._choose(
                self._options(shop, values), shop.remaining_ap, next_day, shop.game_number,
                values.war_chest_ap_value() if self.difficulty is _D.HARD and self.plans is None else 0.0,
                values.worth_keeping if self.plans is not None else None,
            )
            if choice is None:
                if next_day:
                    shop.move_to_next_day()
                    days_left -= 1
                    self.next_days += 1
                    values.rescore()
                    continue
                break
            _value, _cost, action = choice
            if action[0] == "unlock":
                shop.unlock_slot(action[1], action[2])
                self.unlocks += 1
                continue
            section, index, card = action[1:4]
            if action[0] == "swap":
                shop.sell_coach(action[4])
                self.coaches_sold += 1
                shop.buy_card(section, index)
            elif card.is_removal:
                target = values.best_removal()
                if target is None:
                    break
                shop.buy_card(section, index)
                shop.remove_owned_card(target[0])
                self.removals += 1
            elif card.card_upgrade is not None:
                target = values.best_card_upgrade(card.card_upgrade)
                if target is None:
                    break
                shop.buy_card(section, index)
                shop.upgrade_owned_card(target[0])
            else:
                shop.buy_card(section, index)
            self.purchases.append((shop.game_number, card.card_id))
            if card.transfer is not None or card.coach_upgrade_effect is not None:
                values.rescore()
            else:
                values.after_purchase()
            if (self.difficulty is _D.EASY and self.rng.random() < EASY_STOP_CHANCE
                    and (self.plans is None or shop.remaining_ap <= EASY_STOP_AP)):
                break
        self.saved_ap.append(shop.remaining_ap)
        shop.finish()
