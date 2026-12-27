"""The plans rivals are built around (plan step 32): one table, and how a rival gets its two.

A plan says what a rival that hired a head coach is trying to become: which plays it runs
or stops, how many players lead them, and the perks, assistant coaches, special cards, and
saved AP it wants. Drafting (``football_ai_draft``) and shopping
(``football_ai_plan_values``) read it; a match never does, because a plan works through
the team it built. Docs: docs/rival-plans.md, docs/rules/ai.md.

SECRET: nothing in the UI, a log, or a save may name, store, or hint at a plan. A built
rival (``FootballRivalTeam``) doesn't carry one.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from src.engine.football_coaches import FootballCoachKind, FootballCoachPair
from src.engine.football_enums import (
    FootballBonusCardAction,
    FootballCardEffect,
    FootballCardFamily,
    FootballPlayerPerkKind,
)

_C, _F = FootballCoachKind, FootballCardFamily
_P, _E, _B = FootballPlayerPerkKind, FootballCardEffect, FootballBonusCardAction


@dataclass(frozen=True, eq=False)  # each plan is one row of the table
class RivalPlan:
    """What one side of a rival is built toward."""

    plan_id: str
    coach: FootballCoachKind
    # The share of the deck each play should be: the plays it runs, or the ones it stops.
    plays: Mapping[FootballCardFamily, float]
    # How many players should lead most of those cards (4: everyone the same). Which ones
    # depends on whom the rival drafted and signed.
    leaders: int
    perks: tuple[FootballPlayerPerkKind, ...]
    coaches: tuple[str, ...]  # assistant coaches, by card id
    cards: tuple[FootballCardEffect, ...] = ()  # special versions
    bonus: tuple[FootballBonusCardAction, ...] = ()
    saved_ap: int = 0  # the AP it wants to keep unspent

    @property
    def main_plays(self) -> tuple[FootballCardFamily, ...]:
        """The plays it wants more of than a starting deck has (all four when it is even)."""
        more = tuple(family for family, share in self.plays.items() if share > 0.25)
        return more or tuple(self.plays)


@dataclass(frozen=True)
class RivalPlans:
    offense: RivalPlan
    defense: RivalPlan


def _plan(plan_id, coach, plays, leaders, perks, coaches, cards=(), bonus=(), saved_ap=0) -> RivalPlan:
    """``plays``: percent inside run, outside run, short pass, deep pass."""
    return RivalPlan(
        plan_id, coach, MappingProxyType({family: share / 100 for family, share in zip(_F, plays)}),
        leaders, perks, coaches, cards, bonus, saved_ap,
    )


# Percents are inside run, outside run, short pass, deep pass. Nobody plans to run one play
# all game: a player who keeps stopping it would win easily (docs/rival-plans.md).
OFFENSE_PLANS = (
    _plan("run_inside", _C.RUN_HEAVY, (50, 30, 15, 5), 2,
          (_P.BULLDOZER, _P.BROKEN_RECORD, _P.HOME_RUN),
          ("ground_game", "open_field", "identity_offense", "run_it_back"), (_E.COPIES, _E.GROWS)),
    _plan("run_outside", _C.RUN_HEAVY, (30, 50, 5, 15), 2,
          (_P.BULLDOZER, _P.HOME_RUN, _P.CLOCK_KILLER),
          ("open_field", "identity_offense", "ground_game", "star_treatment"), (_E.COPIES, _E.RED_ZONE)),

    _plan("all_four", _C.MANY_PLAYS, (25, 25, 25, 25), 4,
          (_P.WILD_CARD, _P.HOME_RUN),
          ("multiple_looks", "balanced_attack", "card_counter", "keep_the_chains"), (_E.NEW_PLAY, _E.DRAWS)),
    _plan("mix_it_up", _C.MANY_PLAYS, (35, 15, 35, 15), 2,
          (_P.WILD_CARD, _P.IRON_MAN),
          ("balanced_attack", "multiple_looks", "star_treatment", "two_minute_drill"), (_E.NEW_PLAY, _E.SAME_LEAD)),

    _plan("throw_deep", _C.PASS_HEAVY, (15, 5, 35, 45), 2,
          (_P.SKY_HIGH, _P.HOME_RUN),
          ("bombs_away", "vertical_threat", "identity_offense", "air_show"), (_E.COPIES, _E.COMEBACK)),
    _plan("throw_short", _C.PASS_HEAVY, (5, 15, 50, 30), 2,
          (_P.SKY_HIGH, _P.BROKEN_RECORD, _P.SPARK_PLUG),
          ("air_show", "identity_offense", "bombs_away", "ball_security_clinic"), (_E.COPIES, _E.DRAWS)),

    _plan("repeat_runs", _C.SAME_PLAY, (55, 15, 20, 10), 2,
          (_P.BROKEN_RECORD, _P.BULLDOZER, _P.IRON_MAN),
          ("run_it_back", "ground_game", "open_field", "next_man_up"), (_E.COPIES, _E.GROWS)),
    _plan("repeat_passes", _C.SAME_PLAY, (20, 10, 55, 15), 2,
          (_P.BROKEN_RECORD, _P.SKY_HIGH, _P.IRON_MAN),
          ("run_it_back", "air_show", "bombs_away", "next_man_up"), (_E.COPIES, _E.GROWS)),
    _plan("repeat_two", _C.SAME_PLAY, (10, 40, 40, 10), 4,
          (_P.BROKEN_RECORD, _P.HOME_RUN, _P.IRON_MAN),
          ("run_it_back", "keep_the_chains", "ground_game", "air_show"), (_E.COPIES, _E.GROWS)),

    _plan("star_runner", _C.STAR_PLAYER, (35, 35, 20, 10), 1,
          (_P.IRON_MAN, _P.BULLDOZER, _P.HOME_RUN),
          ("star_treatment", "next_man_up", "open_field", "fourth_quarter_conditioning"),
          (_E.SAME_LEAD,), (_B.BREATHER, _B.WATER_BREAK, _B.SECOND_WIND)),
    _plan("star_passer", _C.STAR_PLAYER, (20, 10, 35, 35), 1,
          (_P.IRON_MAN, _P.SKY_HIGH, _P.HOME_RUN),
          ("star_treatment", "next_man_up", "bombs_away", "fourth_quarter_conditioning"),
          (_E.SAME_LEAD,), (_B.BREATHER, _B.WATER_BREAK, _B.SECOND_WIND)),

    # Big Hand's own items are weak, so both plans want plenty that helps any team.
    _plan("draw_cards", _C.BIG_HAND, (30, 20, 30, 20), 2,
          (_P.SPARK_PLUG, _P.HOME_RUN, _P.WILD_CARD),
          ("card_counter", "star_treatment", "keep_the_chains", "two_minute_drill"),
          (_E.DRAWS, _E.SAME_LEAD), (_B.OFFENSIVE_DRAW, _B.OFFENSIVE_DRAW_DISCARD)),
    _plan("always_an_answer", _C.BIG_HAND, (20, 30, 20, 30), 4,
          (_P.WILD_CARD, _P.SPARK_PLUG, _P.HOME_RUN),
          ("card_counter", "multiple_looks", "balanced_attack", "two_minute_drill"),
          (_E.NEW_PLAY, _E.DRAWS), (_B.OFFENSIVE_DRAW, _B.OFFENSIVE_DRAW_DISCARD)),

    _plan("save_and_run", _C.BIG_SAVER, (40, 25, 20, 15), 2,
          (_P.MONEYBAGS, _P.BULLDOZER, _P.HOME_RUN),
          ("war_chest", "star_treatment", "open_field", "two_minute_drill"), saved_ap=12),
    _plan("save_and_throw", _C.BIG_SAVER, (15, 20, 40, 25), 2,
          (_P.MONEYBAGS, _P.SKY_HIGH, _P.HOME_RUN),
          ("war_chest", "star_treatment", "bombs_away", "two_minute_drill"), saved_ap=12),

    # So are 4th Down's.
    _plan("four_down_runs", _C.FOURTH_DOWN, (45, 20, 25, 10), 2,
          (_P.CLUTCH, _P.BULLDOZER, _P.HOME_RUN),
          ("go_for_it_coach", "ground_game", "star_treatment", "two_minute_drill"), (_E.LATER_DOWNS,)),
    _plan("four_down_passes", _C.FOURTH_DOWN, (20, 15, 40, 25), 2,
          (_P.CLUTCH, _P.SKY_HIGH, _P.HOME_RUN),
          ("go_for_it_coach", "special_teams_coach", "keep_the_chains", "two_minute_drill"), (_E.LATER_DOWNS,)),
)

# A defense may go almost all in on one play: the human can find it and beat it. Coaches the
# human can see have plans that lean toward different plays, so the name gives nothing away.
DEFENSE_PLANS = (
    _plan("takeaways_deep", _C.TAKEAWAYS, (15, 10, 30, 45), 2,
          (_P.BALL_HAWK, _P.BOUNTY_HUNTER, _P.NO_FLY),
          ("takeaway_spark", "pass_rush", "pass_blanket", "front_seven_film"), (_E.BALL_HUNTER,)),
    _plan("takeaways_inside", _C.TAKEAWAYS, (45, 30, 15, 10), 2,
          (_P.BALL_HAWK, _P.BOUNTY_HUNTER, _P.BRICK_WALL),
          ("takeaway_spark", "run_blitz", "run_stuffers", "front_seven_film"), (_E.BALL_HUNTER,)),

    *(
        _plan(f"same_{family.value}", _C.SAME_CALL,
              tuple(70 if other is family else 10 for other in _F), 2,
              (_P.STUBBORN, _P.BRICK_WALL if family.is_run else _P.NO_FLY),
              ("film_loop", "bend_dont_break", "front_seven_film",
               "run_stuffers" if family.is_run else "pass_blanket"),
              (_E.SAME_CALL, _E.STAYS_UP))
        for family in _F
    ),

    # Run Wall already hurts every run, so it stops passes.
    _plan("wall_then_short", _C.RUN_WALL, (10, 10, 55, 25), 2,
          (_P.NO_FLY, _P.CLOSER), ("run_stuffers", "pass_blanket", "identity_defense", "run_blitz"),
          (_E.THIRD_DOWN, _E.STRONG_EARLY)),
    _plan("wall_then_deep", _C.RUN_WALL, (10, 10, 25, 55), 2,
          (_P.NO_FLY, _P.BALL_HAWK), ("run_stuffers", "pass_rush", "identity_defense", "run_blitz"),
          (_E.THIRD_DOWN, _E.STAYS_UP)),
    # And Pass Wall stops runs.
    _plan("wall_then_inside", _C.PASS_WALL, (55, 25, 10, 10), 2,
          (_P.BRICK_WALL, _P.CLOSER), ("pass_blanket", "run_stuffers", "identity_defense", "pass_rush"),
          (_E.STRONG_EARLY, _E.THIRD_DOWN)),
    _plan("wall_then_outside", _C.PASS_WALL, (25, 55, 10, 10), 2,
          (_P.BRICK_WALL, _P.BALL_HAWK), ("pass_blanket", "run_blitz", "identity_defense", "pass_rush"),
          (_E.STRONG_EARLY, _E.STAYS_UP)),

    _plan("change_all_four", _C.MANY_CALLS, (25, 25, 25, 25), 4,
          (_P.SHAPESHIFTER, _P.BALL_HAWK), ("disguise", "bend_dont_break", "front_seven_film", "pass_blanket"),
          (_E.NEW_CALL,)),
    _plan("change_two", _C.MANY_CALLS, (40, 10, 10, 40), 2,
          (_P.SHAPESHIFTER, _P.CLOSER), ("disguise", "bend_dont_break", "front_seven_film", "run_stuffers"),
          (_E.NEW_CALL,)),

    _plan("raid_outside", _C.HAND_RAID, (25, 40, 20, 15), 2,
          (_P.PICKPOCKET, _P.BRICK_WALL), ("empty_hands", "run_stuffers", "front_seven_film", "bend_dont_break"),
          (_E.PUNISHES_REPEATS, _E.THIRD_DOWN)),
    _plan("raid_short", _C.HAND_RAID, (15, 20, 40, 25), 2,
          (_P.PICKPOCKET, _P.NO_FLY), ("empty_hands", "pass_blanket", "front_seven_film", "bend_dont_break"),
          (_E.PUNISHES_REPEATS, _E.THIRD_DOWN)),

    _plan("tire_runners", _C.WEAR_DOWN, (40, 30, 15, 15), 2,
          (_P.BRUISER, _P.BRICK_WALL), ("heavy_legs", "run_stuffers", "bend_dont_break", "front_seven_film"),
          (_E.TIRES, _E.STAYS_UP)),
    _plan("tire_passers", _C.WEAR_DOWN, (15, 15, 30, 40), 2,
          (_P.BRUISER, _P.NO_FLY), ("heavy_legs", "pass_blanket", "bend_dont_break", "front_seven_film"),
          (_E.TIRES, _E.STAYS_UP)),

    _plan("goal_line_inside", _C.LAST_LINE, (45, 25, 20, 10), 2,
          (_P.LAST_STAND, _P.BRICK_WALL), ("bend_dont_break", "run_stuffers", "front_seven_film", "run_blitz"),
          (_E.GOAL_LINE, _E.FIRST_DOWNS)),
    _plan("goal_line_short", _C.LAST_LINE, (20, 10, 45, 25), 2,
          (_P.LAST_STAND, _P.NO_FLY), ("bend_dont_break", "pass_blanket", "front_seven_film", "pass_rush"),
          (_E.GOAL_LINE, _E.FIRST_DOWNS)),
)
RIVAL_PLANS: Mapping[FootballCoachKind, tuple[RivalPlan, ...]] = MappingProxyType({
    coach: tuple(plan for plan in OFFENSE_PLANS + DEFENSE_PLANS if plan.coach is coach) for coach in _C
})


def pick_plans(staff: FootballCoachPair, rng: random.Random) -> RivalPlans:
    """One plan for each head coach, each of a coach's plans as likely as its others."""
    return RivalPlans(
        rng.choice(RIVAL_PLANS[staff.offense.kind]), rng.choice(RIVAL_PLANS[staff.defense.kind]),
    )
