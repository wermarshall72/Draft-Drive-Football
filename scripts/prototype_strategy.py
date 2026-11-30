"""THROWAWAY prototype for docs/strategy-proposal.md. Not game code; delete after the build.

Patches the engine in memory (never on disk) to try the six strategy ideas, then plays
seeded seasons like ``measure_football_balance.py --season`` with three stand-ins for
the human:

* ``standard``: the existing proxy (the Standard AI plays Team A);
* ``greedy``: clicks the biggest YDS LIVE number (the blind estimate) and avoids a
  family it has seen stopped (until the rival may have re-picked), like the playtest;
* ``mixer``: plays the new systems well (blind estimate plus first-down odds, minus the
  chance the rival is keying on that family).

Usage (from the repo root):
    .venv/bin/python scripts/prototype_strategy.py --snaps            # per-family table
    .venv/bin/python scripts/prototype_strategy.py --season --config before --proxy greedy
    .venv/bin/python scripts/prototype_strategy.py --season --config after --proxy mixer
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engine import football_ai as A  # noqa: E402
from src.engine import football_simulator as S  # noqa: E402
from src.engine.football import (  # noqa: E402
    DEFENSIVE_SCHEME_FAMILIES,
    PASS_FAMILIES,
    RUN_FAMILIES,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballCardCopy,
    FootballCardFamily as F,
    FootballConversionAction,
    FootballDeckState,
    FootballFourthDownAction,
    FootballMatchState,
    FootballMatchStatus,
    FootballPosition as P,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_ai import FootballAI, FootballAIDifficulty  # noqa: E402
from src.engine.football_ai_shop import stable_seed  # noqa: E402
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG  # noqa: E402
from src.engine.football_match_stats import GAIN_BUCKETS, TeamMatchStats, match_team_stats  # noqa: E402
from src.engine.football_playoffs import FINAL_GAME_NUMBER  # noqa: E402

import scripts.measure_football_balance as M  # noqa: E402

TEAM_A, TEAM_B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
D = FootballAIDifficulty
CONFIG = dict(swings=False, setups=False, traits=False, fatigue=False, tendency=False,
              repick=False)
PERIOD_SECONDS = S.REGULATION_PERIOD_SECONDS

# ---------------------------------------------------------------------------------------
# Idea 3: bigger swings. New stop penalties plus an open-play bonus per family.
import os
_OPEN_SCALE = float(os.environ.get("PROTO_OPEN", "0.5"))
OPEN_YARDS = {f: v * _OPEN_SCALE for f, v in {
    F.TOSS_RUN: 1.0, F.OPTION: 1.0, F.INSIDE_RUN: 0.5,
    F.SCREEN_PASS: 1.0, F.PA_PASS: 1.0, F.DEEP_PASS: 1.5}.items()}
EXTRA_OPTIONS = int(os.environ.get("PROTO_EXTRA", "1"))  # top draw-pile calls seen at a re-set
_ORIG_PROFILES = S.FAMILY_PROFILES
NEW_PROFILES = MappingProxyType({
    F.TOSS_RUN: replace(_ORIG_PROFILES[F.TOSS_RUN], stopped_yards=2.0, stopped_turnover=0.015,
                        stopped_loss=0.17, stopped_breakaway=0.4),
    F.OPTION: replace(_ORIG_PROFILES[F.OPTION], stopped_yards=3.0, stopped_turnover=0.035,
                      stopped_loss=0.24, stopped_breakaway=0.25),
    F.INSIDE_RUN: replace(_ORIG_PROFILES[F.INSIDE_RUN], stopped_yards=1.5, stopped_turnover=0.01,
                          stopped_loss=0.12, stopped_breakaway=0.5),
    # Passes: "loss" on a stopped pass stands for a sack / a screen blown up.
    F.SCREEN_PASS: replace(_ORIG_PROFILES[F.SCREEN_PASS], stopped_yards=2.0,
                           stopped_incomplete=0.06, stopped_turnover=0.015, stopped_loss=0.20,
                           max_loss=5.0, stopped_breakaway=0.4),
    F.PA_PASS: replace(_ORIG_PROFILES[F.PA_PASS], stopped_yards=1.5, stopped_incomplete=0.08,
                       stopped_turnover=0.02, stopped_loss=0.15, max_loss=7.0,
                       stopped_breakaway=0.4),
    F.DEEP_PASS: replace(_ORIG_PROFILES[F.DEEP_PASS], stopped_yards=2.0, stopped_incomplete=0.08,
                         stopped_turnover=0.03, stopped_loss=0.10, max_loss=8.0,
                         stopped_breakaway=0.3),
})
# Average yards lost by being stopped (open minus stopped, single snaps, after): used by
# Hard's defense call and the mixer proxy. Measured with --snaps.
SWING = {F.TOSS_RUN: 6.0, F.OPTION: 8.0, F.INSIDE_RUN: 4.5, F.SCREEN_PASS: 6.0,
         F.PA_PASS: 5.5, F.DEEP_PASS: 6.5}

# ---------------------------------------------------------------------------------------
# Idea 4: setups. What you called on the previous snap of this drive.
SETUPS = (
    # (from families, to families, yards, incompletion change, breakaway multiplier)
    (RUN_FAMILIES, {F.PA_PASS}, 2.0, -0.08, 1.0),
    ({F.PA_PASS}, {F.DEEP_PASS}, 0.0, -0.08, 1.5),
    ({F.DEEP_PASS}, {F.SCREEN_PASS}, 2.0, 0.0, 2.0),
    ({F.TOSS_RUN, F.SCREEN_PASS}, {F.INSIDE_RUN}, 1.5, 0.0, 1.0),
    ({F.INSIDE_RUN}, {F.TOSS_RUN, F.OPTION}, 1.5, 0.0, 1.0),
)
REPEAT_YARDS = 1.5
BASIC_PLAYS = {"toss_run", "read_option", "rb_run", "screen_pass", "pa_pass", "deep_pass"}
BASIC_SCHEMES = {"short_pass", "medium_pass", "rb_run", "screen_pass", "pa_pass", "deep_pass"}

# ---------------------------------------------------------------------------------------
# Idea 6: per-player fatigue.
FATIGUE_POWER = 0.30      # power x (1 - 0.30 x (1 - energy))
COST_BASE, COST_SLOPE = 0.02, 0.14   # offense: energy lost per snap = 0.02 + 0.14 x (1 - stamina)
DEFENSE_COST_SHARE = 0.5
REST = 0.05               # per snap your side runs without you
BREATHER = 0.20           # every player, at each new drive
_FAT: dict[int, float] = {}


@dataclass(frozen=True)
class ProtoEstimate(S.FootballPlayEstimate):
    breakaway_scale: float = 1.0
    loss_scale: float = 1.0

    def big_play_chances(self):
        loss, breakaway = super().big_play_chances()
        return min(0.9, loss * self.loss_scale), min(0.5, breakaway * self.breakaway_scale)


def _drive_plays(events):
    """[(event, offense side)] for offensive snaps, with the drive's offense side."""
    offense = None
    out = []
    for event in events:
        if isinstance(event.action, DefensiveSchemeAction):
            offense = event.possession
        elif isinstance(event.action, OffensivePlayAction) and event.play_result is not None:
            out.append((event, offense or event.possession))
    return out


_cache: dict = {}


def _cached(name, state, build):
    key = (name, id(state.match_events), len(state.match_events))
    if key not in _cache:
        if len(_cache) > 4000:
            _cache.clear()
        _cache[key] = build()
    return _cache[key]


def energies(state: FootballMatchState) -> dict[tuple, float]:
    def build():
        energy = {(side, pos): 1.0 for side in FootballTeamSide for pos in P}
        period = 1
        offense = None
        for event in state.match_events:
            if event.period > period and event.period in (2, 3):
                energy = {key: 1.0 for key in energy}  # halftime / overtime: fresh
            period = max(period, event.period)
            if isinstance(event.action, DefensiveSchemeAction):
                offense = event.possession
                energy = {key: min(1.0, value + BREATHER) for key, value in energy.items()}
                continue
            result = event.play_result
            if (not isinstance(event.action, OffensivePlayAction) or result is None
                    or result.conversion_attempt or offense is None):
                continue
            defense = S._opponent(offense)
            plays = OFFENSIVE_PLAY_CATALOG[result.offensive_play.value].contributors
            scheme = result.defensive_scheme
            calls = DEFENSIVE_SCHEME_CATALOG[scheme.value].contributors if scheme else ()
            card_scale = 0.5 if event.card_id == "stretch_toss" else 1.0
            for side, slots, share, positions in (
                (offense, plays, card_scale, (P.QB, P.RB, P.WR, P.O_LINE)),
                (defense, calls, DEFENSE_COST_SHARE * (0.5 if scheme and scheme.value in BASIC_SCHEMES else 1.0),
                 (P.D_LINE, P.LINEBACKERS, P.CORNERBACKS, P.SAFETIES)),
            ):
                roster = state.team_a if side is TEAM_A else state.team_b
                for pos in positions:
                    if pos in slots:
                        stamina = roster.players[pos].stamina
                        cost = (COST_BASE + COST_SLOPE * (1.0 - stamina)) * share
                        energy[(side, pos)] = max(0.0, energy[(side, pos)] - cost)
                    else:
                        energy[(side, pos)] = min(1.0, energy[(side, pos)] + REST)
        return energy
    return _cached("energy", state, build)


_orig_adjusted = S._adjusted_player_power


def _adjusted(player, prior_plays, *, stamina_bonus=0.0, power_delta=0.0):
    if not CONFIG["fatigue"]:
        return _orig_adjusted(player, prior_plays, stamina_bonus=stamina_bonus,
                              power_delta=power_delta)
    energy = _FAT.get(id(player), 1.0)
    # Stamina upgrades from coaches: count as extra energy (prototype shortcut).
    energy = min(1.0, energy + stamina_bonus * 0.5)
    return max(0.0, player.power + power_delta) * (1.0 - FATIGUE_POWER * (1.0 - energy))


def previous_families(state, side):
    """Families of this drive's earlier snaps by ``side``, oldest first (no conversions)."""
    events = S._drive_events_for_state(state, side)
    return [OFFENSIVE_PLAY_CATALOG[e.action.value].family for e in events
            if isinstance(e.action, OffensivePlayAction) and e.play_result is not None
            and not e.play_result.conversion_attempt]


def setup_mods(state, side, play, scheme_id, family):
    """(yards, incompletion, breakaway x) from setups and the repeat penalty."""
    yards, inc, brk = 0.0, 0.0, 1.0
    history = previous_families(state, side)
    if not history:
        return yards, inc, brk
    last = history[-1]
    if True:
        for sources, targets, y, i, b in SETUPS:
            if last in sources and family in targets:
                double = (
                    (play.value == "pitch_sweep" and last is F.INSIDE_RUN)
                    or (play.value == "counter_run" and last is F.TOSS_RUN)
                    or (play.value == "tunnel_screen" and last is F.DEEP_PASS)
                    or (play.value == "post_route" and last is F.PA_PASS)
                )
                scale = 2.0 if double else 1.0
                yards += y * scale
                inc += i * scale
                brk *= b ** scale
                break
    if last is family and play.value not in BASIC_PLAYS:
        streak = 0
        for item in reversed(history):
            if item is not family:
                break
            streak += 1
        penalty = REPEAT_YARDS * streak * (2.0 if scheme_id == "read_react" else 1.0)
        yards -= penalty
    return yards, inc, brk


def trait_mods(state, side, play, scheme_id, family, stopped):
    """Card traits (offense card and active defense call): yards, inc, turnover, brk x, loss x."""
    y = inc = to = 0.0
    brk = loss = 1.0
    down, togo = state.down, state.yards_to_go
    pos = state.offense_field_position
    remaining = 100.0 - pos
    short = down >= 3 and togo <= 3
    history = previous_families(state, side)
    last = history[-1] if history else None
    margin = (state.team_a_score - state.team_b_score) * (1 if side is TEAM_A else -1)
    card = play.value
    if card == "power_toss" and short: y += 2.0
    elif card == "jet_sweep" and down == 1: brk *= 2.0
    elif card == "crack_toss" and stopped: loss = 0.0
    elif card == "zone_read" and down == 2: y += 1.5
    elif card == "speed_option": brk *= 1.5; loss *= 1.5
    elif card == "qb_sneak" and togo <= 2 and down >= 3: y += 3.0
    elif card == "bootleg_keeper" and last is F.PA_PASS: y += 2.0
    elif card == "qb_keeper_pa" and remaining <= 10: y += 1.0; to = -1.0
    elif card == "inside_zone": loss *= 0.5
    elif card == "power_run" and (short or togo >= remaining): y += 2.0
    elif card == "trap_run" and down == 1: y += 1.5
    elif card == "draw_play" and down == 3 and togo >= 7: y += 3.0
    elif card == "bubble_screen": to = -1.0
    elif card == "rb_screen" and stopped: loss = 0.0
    elif card == "wr_screen" and down == 1: y += 1.5
    elif card == "delay_screen" and down == 3 and togo >= 6: brk *= 2.0
    elif card == "boot_flood" and down == 1: inc -= 0.08
    elif card == "post_wheel" and len(history) >= 2 and all(f in RUN_FAMILIES for f in history[-2:]):
        brk *= 2.0
    elif card == "pa_crosser" and down == 3 and 4 <= togo <= 8: y += 2.0
    elif card == "pa_dig" and remaining <= 20: inc -= 0.08
    elif card == "max_protect_shot" and stopped: loss = 0.0
    elif card == "go_route" and state.period >= 2 and margin < 0: inc -= 0.08
    elif card == "corner_route" and remaining <= 30: inc -= 0.10
    elif card == "double_move" and stopped: to = -0.5
    elif card == "go_ball": brk *= 1.5; to += 0.01
    # Defense call traits (active whether or not the call stops the play).
    s = scheme_id
    is_pass = family in PASS_FAMILIES
    if s == "nickel_under" and down == 3 and is_pass: inc += 0.04
    elif s == "two_man_under" and stopped and family in RUN_FAMILIES: y -= 1.0
    elif s == "hot_blitz":
        if stopped: loss *= 1.0 + 0.10 / max(0.05, NEW_PROFILES[family].loss_probability(True))
        else: y += 1.0
    elif s == "fire_zone_blitz": loss *= 1.3; brk *= 1.5
    elif s == "two_high_pressure": brk *= 0.5
    elif s == "three_deep_blitz" and down >= 3: y -= 1.0
    elif s == "goal_line_front" and remaining <= 10 and family in RUN_FAMILIES: y -= 2.0
    elif s == "spill_front" and family is F.TOSS_RUN: y -= 1.5
    elif s == "bear_front" and togo <= 3 and family in RUN_FAMILIES: y -= 1.5
    elif s == "perimeter_check" and family in (F.TOSS_RUN, F.SCREEN_PASS): brk *= 0.5
    elif s == "man_press" and family is F.DEEP_PASS: inc += 0.05
    elif s == "screen_blitz" and down == 1: y -= 1.5
    elif s == "robber_coverage" and down == 3 and is_pass: to += 0.01
    elif s == "sinking_zone" and is_pass and togo >= 8: inc += 0.04
    elif s == "cover_two_shell" and family is F.SCREEN_PASS: y -= 1.5
    elif s == "quarters_coverage" and family is F.PA_PASS: inc += 0.04
    elif s == "prevent_coverage": brk = 0.0; y += 1.5 if is_pass else 0.0
    return y, inc, to, brk, loss


_orig_match_estimate = S.calculate_match_play_estimate


def match_estimate(state, play, *, scheme=None, offense_side=None, is_conversion=False):
    side = offense_side or state.possession
    if CONFIG["fatigue"]:
        energy = energies(state)
        _FAT.clear()
        for team_side, roster in ((TEAM_A, state.team_a), (TEAM_B, state.team_b)):
            for pos, player in roster.players.items():
                rested = _BLIND[0] and team_side is not side and pos in DEFENSIVE_POSITIONS
                _FAT[id(player)] = 1.0 if rested else energy[(team_side, pos)]
    estimate = _orig_match_estimate(state, play, scheme=scheme, offense_side=side,
                                    is_conversion=is_conversion)
    if not any(CONFIG[k] for k in ("swings", "setups", "traits")):
        return estimate
    active = scheme or state.current_drive_defensive_scheme
    family = estimate.family
    stopped = estimate.matchup.scheme_matches_play
    yards = inc = to = 0.0
    brk = loss = 1.0
    if not is_conversion:
        if CONFIG["swings"] and not stopped:
            yards += OPEN_YARDS[family]
        if CONFIG["setups"]:
            y, i, b = setup_mods(state, side, play, active.value, family)
            yards, inc, brk = yards + y, inc + i, brk * b
        if CONFIG["traits"]:
            y, i, t, b, l = trait_mods(state, side, play, active.value, family, stopped)
            yards, inc, brk, loss = yards + y, inc + i, brk * b, loss * l
            if t == -1.0:
                to = -1.0
            elif t == -0.5:
                to = -0.5
            else:
                to += t
    turnover = estimate.turnover_probability
    if to == -1.0:
        turnover = 0.0
    elif to == -0.5:
        turnover *= 0.5
    else:
        turnover = max(0.0, turnover + to)
    incomplete = estimate.incomplete_probability
    if family in PASS_FAMILIES:
        incomplete = S._clamp(incomplete + inc, S.MIN_INCOMPLETE_PROBABILITY,
                              S.MAX_INCOMPLETE_PROBABILITY)
    fields = {name: getattr(estimate, name) for name in estimate.__dataclass_fields__}
    fields.update(
        yards_on_success=S._clamp(estimate.yards_on_success + yards, S.MIN_PLAY_YARDAGE,
                                  S.MAX_PLAY_YARDAGE),
        incomplete_probability=incomplete,
        turnover_probability=turnover,
    )
    return ProtoEstimate(**fields, breakaway_scale=brk, loss_scale=loss)


_BLIND = [False]
DEFENSIVE_POSITIONS = {P.D_LINE, P.LINEBACKERS, P.CORNERBACKS, P.SAFETIES}
_orig_blind = S.calculate_blind_play_estimate


def blind_estimate(*args, **kwargs):
    _BLIND[0] = True
    try:
        return _orig_blind(*args, **kwargs)
    finally:
        _BLIND[0] = False


def apply_config(**flags):
    CONFIG.update(flags)
    S.FAMILY_PROFILES = NEW_PROFILES if CONFIG["swings"] else _ORIG_PROFILES
    S.calculate_match_play_estimate = match_estimate
    A.calculate_match_play_estimate = match_estimate
    S._adjusted_player_power = _adjusted
    S.calculate_blind_play_estimate = blind_estimate
    A.calculate_blind_play_estimate = blind_estimate
    _cache.clear()


# ---------------------------------------------------------------------------------------
# Idea 1: the defense learns your habits.
TENDENCY_WEIGHT = dict(zip((D.EASY, D.STANDARD, D.HARD), map(float, os.environ.get("PROTO_W", "0.25,0.6,0.9").split(","))))
WINDOW = 6
REPRESENTATIVE = {}
for _scheme, _family in DEFENSIVE_SCHEME_FAMILIES.items():
    REPRESENTATIVE.setdefault(_family, _scheme)


def recent_calls(state, side, window=WINDOW):
    def build():
        return [OFFENSIVE_PLAY_CATALOG[e.action.value].family
                for e, offense in _drive_plays(state.match_events) if offense is side]
    return _cached(("calls", side), state, build)[-window:]


def predicted(ai: FootballAI, state, offense_side, weight=None):
    """The defense's guess at the offense's next family: situation mixed with habits."""
    w = TENDENCY_WEIGHT[ai.difficulty] if weight is None else weight
    prior = {f: ai._likely_offensive_play_score(state, REPRESENTATIVE[f]) for f in F}
    total = sum(prior.values())
    calls = recent_calls(state, offense_side)
    counts = Counter(calls)
    p = {f: (1 - w) * prior[f] / total + w * (counts[f] + 0.5) / (len(calls) + 3) for f in F}
    if ai.difficulty is D.HARD and CONFIG["setups"]:
        history = previous_families(state, offense_side)
        if history:
            for sources, targets, *_ in SETUPS:
                if history[-1] in sources:
                    for f in targets:
                        p[f] += 0.15 / len(targets)
    revealed = ai.revealed_rival_plays(state) if hasattr(ai, "revealed_rival_plays") else None
    if revealed:
        families = {OFFENSIVE_PLAY_CATALOG[play.value].family for play in revealed}
        p = {f: (p[f] if f in families else 0.0) for f in F}
    norm = sum(p.values()) or 1.0
    return {f: value / norm for f, value in p.items()}


def tendency_pick(ai: FootballAI, state, schemes, rng):
    p = predicted(ai, state, S._opponent(ai.team_side))

    def value(scheme):
        family = DEFENSIVE_SCHEME_FAMILIES[scheme]
        return p[family] * (SWING[family] if ai.difficulty is D.HARD else 1.0)

    if ai.difficulty is D.EASY:
        weights = [p[DEFENSIVE_SCHEME_FAMILIES[s]] + 0.15 for s in schemes]
        return rng.choices(schemes, weights=weights)[0]
    return max(schemes, key=lambda s: (value(s), s.value))


_orig_choose_action = FootballAI.choose_action


def choose_action(self, state):
    if (CONFIG["tendency"] and state.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME
            and state.possession is not self.team_side):
        schemes = self._hand_schemes(state)
        if schemes:
            return tendency_pick(self, state, schemes, self._rng)
    return _orig_choose_action(self, state)


def public_mods(state, side, play):
    """What an AI offense can see before the snap: setups, repeats, traits, fatigue."""
    family = OFFENSIVE_PLAY_CATALOG[play.value].family
    yards = 0.0
    if CONFIG["setups"]:
        yards += setup_mods(state, side, play, "", family)[0]
    if CONFIG["traits"]:
        yards += trait_mods(state, side, play, "", family, False)[0]
    if CONFIG["fatigue"]:
        energy = energies(state)
        low = min(energy[(side, pos)] for pos in OFFENSIVE_PLAY_CATALOG[play.value].contributors)
        yards -= 8.0 * max(0.0, 0.75 - low)
    return yards


_orig_choose_play = FootballAI._choose_offensive_play


def choose_offensive_play(self, state, plays):
    if not any(CONFIG[k] for k in ("setups", "traits", "fatigue", "tendency")):
        return _orig_choose_play(self, state, plays)
    rival = S._opponent(self.team_side)
    mix = predicted(_Probe(rival, D.STANDARD), state, self.team_side) if CONFIG["tendency"] else None

    def score(play):
        family = OFFENSIVE_PLAY_CATALOG[play.value].family
        if self.difficulty is D.HARD:
            base = self._hard_play_score(state, play)
            if mix:
                base -= 1.2 * mix[family] * SWING[family]
            return base
        base = self._situational_play_score(state, play) + self._perk_play_bonus(state, play)
        return base + 0.35 * public_mods(state, self.team_side, play)

    return max(plays, key=score)


class _Probe:
    """A stand-in defender used to predict how a rival reads your habits."""

    def __init__(self, side, difficulty):
        self.team_side = side
        self.difficulty = difficulty

    _likely_offensive_play_score = FootballAI._likely_offensive_play_score

    def revealed_rival_plays(self, state):
        return None


FootballAI.choose_action = choose_action
FootballAI._choose_offensive_play = choose_offensive_play


def maybe_repick(simulator, ai: FootballAI, state, last_repick):
    """The AI defense re-sets its call on each new set of downs (Hard: also after a stop)."""
    if not CONFIG["repick"] or ai.difficulty is D.EASY:
        return None
    if (state.awaited_action is not FootballAwaitedAction.OFFENSIVE_PLAY
            or state.possession is ai.team_side or not state.match_events):
        return None
    last = state.match_events[-1]
    result = last.play_result
    if (not isinstance(last.action, OffensivePlayAction) or result is None
            or result.conversion_attempt or last.possession is ai.team_side):
        return None
    stopped = S._scheme_matches_play(result.defensive_scheme, result.offensive_play)
    if not (state.down == 1 or (ai.difficulty is D.HARD and stopped)):
        return None
    if last_repick == len(state.match_events):
        return None
    deck = getattr(state, f"{ai.team_side.value}_defense_deck")
    current = state.current_drive_defensive_scheme
    options = [current] + [DEFENSIVE_SCHEME_CATALOG[c.card_id].action for c in deck.hand]
    top = list(deck.draw_pile[:EXTRA_OPTIONS])
    options += [DEFENSIVE_SCHEME_CATALOG[c.card_id].action for c in top]
    choice = tendency_pick(ai, state, tuple(options), ai._rng)
    if choice is not current:
        in_hand = [c for c in deck.hand if DEFENSIVE_SCHEME_CATALOG[c.card_id].action is choice]
        if not in_hand:
            simulator._draw_cards(ai.team_side, offensive=False, count=1)
            deck = getattr(simulator.state, f"{ai.team_side.value}_defense_deck")
            in_hand = [c for c in deck.hand if DEFENSIVE_SCHEME_CATALOG[c.card_id].action is choice]
        card = in_hand[0]
        simulator._cycle_played_card(ai.team_side, offensive=False, card=card)
        simulator.state = replace(simulator.state, current_drive_defensive_scheme=choice)
    return len(state.match_events)


# ---------------------------------------------------------------------------------------
# Human stand-ins.

def known_stops(state):
    """Families the human has seen stopped since the rival last re-set its call."""
    known = set()
    for event in S._drive_events_for_state(state, TEAM_A):
        result = event.play_result
        if not isinstance(event.action, OffensivePlayAction) or result is None:
            continue
        if result.conversion_attempt:
            continue
        family = OFFENSIVE_PLAY_CATALOG[result.offensive_play.value].family
        if S._scheme_matches_play(result.defensive_scheme, result.offensive_play):
            known.add(family)
        if (CONFIG["repick"] and event.down == 1 and event.possession is TEAM_A
                and not result.turnover and not result.points_scored):
            known.clear()
    return known


def human_play(proxy: str, ai: FootballAI, state, plays, rival_difficulty):
    known = known_stops(state)
    open_plays = [p for p in plays if OFFENSIVE_PLAY_CATALOG[p.value].family not in known] or plays
    if proxy == "greedy":
        return max(open_plays, key=lambda p: S.calculate_blind_play_estimate(
            state, p, offense_side=TEAM_A).expected_yards)
    keyed = (predicted(_Probe(TEAM_B, D.STANDARD), state, TEAM_A)
             if CONFIG["tendency"] else None)

    def score(p):
        estimate = S.calculate_blind_play_estimate(state, p, offense_side=TEAM_A)
        family = OFFENSIVE_PLAY_CATALOG[p.value].family
        value = estimate.expected_yards + 4.0 * estimate.first_down_probability(state.yards_to_go)
        if keyed:
            value -= keyed[family] * SWING[family]
        return value

    return max(open_plays, key=score)


STATS = Counter()


def play_out(state, ais, proxy, rival_difficulty):
    simulator = S.FootballMatchSimulator(state)
    actions = 0
    last_repick = -1
    while simulator.state.status is FootballMatchStatus.IN_PROGRESS:
        current = simulator.state
        repicked = maybe_repick(simulator, ais[1], current, last_repick)
        if repicked is not None:
            last_repick = repicked
            current = simulator.state
        if current.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
            actor = 1 if current.possession is TEAM_A else 0
        else:
            actor = 0 if current.possession is TEAM_A else 1
        if current.awaited_action is FootballAwaitedAction.GREEN_DOG_DECISION:
            defender = 1 if current.possession is TEAM_A else 0
            simulator.resolve_green_dog(ais[defender].choose_green_dog(current))
            continue
        bonus = ais[actor].choose_bonus_card(current)
        if bonus is not None:
            simulator.resolve_bonus_card(bonus)
            continue
        if (actor == 0 and proxy != "standard"
                and current.awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY
                and not ais[0].wants_early_field_goal(current)):
            plays = ais[0]._hand_plays(current) or (OffensivePlayAction.RB_RUN,)
            action = human_play(proxy, ais[0], current, plays, rival_difficulty)
        else:
            action = ais[actor].choose_action(current)
        if current.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME:
            simulator.select_defensive_scheme(action)
        elif current.awaited_action is FootballAwaitedAction.OFFENSIVE_PLAY:
            if action in (FootballFourthDownAction.PUNT, FootballFourthDownAction.FIELD_GOAL):
                simulator.resolve_early_kick(action)
            else:
                simulator.resolve_offensive_play(action)
                if actor == 0:
                    result = next(
                        e.play_result for e in reversed(simulator.state.match_events)
                        if isinstance(e.action, OffensivePlayAction) and e.play_result)
                    STATS["human_snaps"] += 1
                    STATS["fam:" + OFFENSIVE_PLAY_CATALOG[result.offensive_play.value].family.name] += 1
                    STATS["human_stopped"] += S._scheme_matches_play(
                        result.defensive_scheme, result.offensive_play)
        elif current.awaited_action is FootballAwaitedAction.FOURTH_DOWN_DECISION:
            simulator.resolve_fourth_down(action)
        elif current.awaited_action is FootballAwaitedAction.CONVERSION:
            play = (ais[actor].choose_conversion_card(current)
                    if action is FootballConversionAction.TWO_POINT else None)
            simulator.resolve_conversion(action, play)
        actions += 1
        if actions > 1500:
            raise RuntimeError("runaway game")
    return simulator.state


def season_run(job):
    seed, difficulty, proxy, flags, period = job
    apply_config(**flags)
    S.REGULATION_PERIOD_SECONDS = period
    M.REGULATION_PERIOD_SECONDS = period
    STATS.clear()
    weeks = M._proxy_weeks(seed)
    rows = []
    for week in range(1, FINAL_GAME_NUMBER + 1):
        team_b, b_decks, b_upgrades = M._season_rival(seed, week, difficulty, "shopping")
        team_a, a_decks, a_upgrades = weeks[week]
        match_seed = stable_seed(seed, "match", week) & 0xFFFFFFFF
        ais = (FootballAI(TEAM_A, D.STANDARD, match_seed + 1),
               FootballAI(TEAM_B, difficulty, match_seed + 2))
        state = M._new_match(team_a, team_b, match_seed, a_decks=a_decks, b_decks=b_decks,
                             a_upgrades=a_upgrades, b_upgrades=b_upgrades)
        state = play_out(state, ais, proxy, difficulty)
        stats = match_team_stats(state.match_events)
        rows.append(dict(week=week, win=state.final_result.winner is TEAM_A,
                         points=(state.final_result.team_a_score, state.final_result.team_b_score),
                         stats=(stats[TEAM_A], stats[TEAM_B])))
    return difficulty, rows, dict(STATS)


BUCKETS = (("1-3", range(1, 4)), ("4-6", range(4, 7)), ("7-10", range(7, 11)),
           ("11-13", range(11, 14)))


def run_season(runs, seed, proxy, flags, workers, period):
    from multiprocessing import Pool

    jobs = [(seed + run, difficulty, proxy, flags, period) for difficulty in D
            for run in range(runs)]
    start = time.time()
    with Pool(workers) as pool:
        results = pool.map(season_run, jobs, chunksize=1)
    by = {}
    extra = Counter()
    for difficulty, rows, stats in results:
        by.setdefault(difficulty, []).extend(rows)
        extra.update(stats)
    label = ",".join(k for k, v in flags.items() if v) or "today"
    print(f"\n## proxy={proxy} config={label} period={period}s runs={runs} "
          f"({time.time() - start:.0f}s)")
    print("rival | win | " + " | ".join(f"wk {n}" for n, _ in BUCKETS)
          + " | pts A;B | scoring drives A;B | pts/drive A;B | 3&out A;B | yds/snap A;B"
          " | snaps/game A+B | loss% A | 20+% A | TO/game A")
    for difficulty in D:
        rows = by[difficulty]

        def rate(subset):
            return sum(r["win"] for r in subset) / max(1, len(subset))

        totals = [TeamMatchStats(), TeamMatchStats()]
        for r in rows:
            totals[0].add(r["stats"][0])
            totals[1].add(r["stats"][1])
        n = len(rows)
        a, b = totals
        shares = a.bucket_shares()
        print(f"{difficulty.value} | {rate(rows):.3f} | "
              + " | ".join(f"{rate([r for r in rows if r['week'] in w]):.3f}" for _, w in BUCKETS)
              + f" | {sum(r['points'][0] for r in rows) / n:.1f};"
              f"{sum(r['points'][1] for r in rows) / n:.1f}"
              f" | {a.scoring_drive_rate:.0%};{b.scoring_drive_rate:.0%}"
              f" | {a.points_per_drive:.2f};{b.points_per_drive:.2f}"
              f" | {a.three_and_out_rate:.0%};{b.three_and_out_rate:.0%}"
              f" | {a.yards_per_snap:.2f};{b.yards_per_snap:.2f}"
              f" | {(a.snaps + b.snaps) / n:.1f}"
              f" | {shares['loss']:.1%} | {shares['20+']:.1%} | {a.turnovers / n:.2f}")
    if extra["human_snaps"]:
        print(f"human snaps stopped: {extra['human_stopped'] / extra['human_snaps']:.1%} "
              f"of {extra['human_snaps']}")
        fams = {k[4:]: v / extra["human_snaps"] for k, v in extra.items() if k.startswith("fam:")}
        print("human call shares: " + ", ".join(f"{k} {v:.0%}" for k, v in sorted(fams.items())))


# ---------------------------------------------------------------------------------------
# Single-snap family table (idea 3).

def snap_table(samples, seed):
    rng = random.Random(seed)
    print("\nfamily | call | mean yds | loss % | turnover % | incomplete % | 20+ %")
    for label, flags in (("today", dict(swings=False)), ("proposal", dict(swings=True))):
        apply_config(**{**{k: False for k in CONFIG}, **flags})
        for family in F:
            plays = [d.action for d in OFFENSIVE_PLAY_CATALOG.values() if d.family is family]
            for stopped in (False, True):
                values = []
                losses = turnovers = incompletes = big = 0
                for _ in range(samples):
                    play = rng.choice(plays)
                    result = _snap(rng.randrange(1 << 30), play, stopped)
                    values.append(result.yards_gained)
                    losses += result.yards_gained < 0 and not result.turnover
                    turnovers += result.turnover
                    incompletes += result.incomplete
                    big += result.yards_gained >= 20
                n = len(values)
                print(f"{label} {family.label} | {'stopped' if stopped else 'open'} | "
                      f"{sum(values) / n:.2f} | {losses / n:.1%} | {turnovers / n:.1%} | "
                      f"{incompletes / n:.1%} | {big / n:.1%}")


def _snap(seed, play, stopped):
    family = OFFENSIVE_PLAY_CATALOG[play.value].family
    families = list(F)
    target = family if stopped else families[(families.index(family) + 1) % len(families)]
    scheme = next(s for s, f in DEFENSIVE_SCHEME_FAMILIES.items()
                  if f is target and s.value in BASIC_SCHEMES)
    offense_card = FootballCardCopy(f"o:{play.value}", play.value)
    defense_card = FootballCardCopy(f"d:{scheme.value}", scheme.value)
    state = FootballMatchState(
        team_a=M._roster("Offense", 50.0, 0.55), team_b=M._roster("Defense", 50.0, 0.55),
        random_seed=seed, team_a_score=0, team_b_score=0, possession=TEAM_A, down=1,
        yards_to_go=10.0, offense_field_position=30.0,
        game_clock_seconds=S.REGULATION_PERIOD_SECONDS, period=1,
        awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        team_a_offense_deck=FootballDeckState((offense_card,), hand=(offense_card,)),
        team_a_defense_deck=FootballDeckState(()), team_b_offense_deck=FootballDeckState(()),
        team_b_defense_deck=FootballDeckState((defense_card,), hand=(defense_card,)),
    )
    simulator = S.FootballMatchSimulator(state)
    simulator.select_defensive_scheme(scheme)
    simulator.resolve_offensive_play(play)
    return simulator.state.match_events[-1].play_result


ALL_ON = dict(swings=True, setups=True, traits=True, fatigue=True, tendency=True, repick=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snaps", action="store_true")
    parser.add_argument("--samples", type=int, default=6000)
    parser.add_argument("--season", action="store_true")
    parser.add_argument("--config", default="before",
                        help="before, after, or a comma list of idea flags")
    parser.add_argument("--proxy", default="greedy", choices=("standard", "greedy", "mixer"))
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20261129)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--period", type=int, default=S.REGULATION_PERIOD_SECONDS)
    args = parser.parse_args()
    if args.snaps:
        snap_table(args.samples, args.seed)
    if args.season:
        if args.config == "before":
            flags = {k: False for k in CONFIG}
        elif args.config == "after":
            flags = dict(ALL_ON)
        else:
            chosen = set(args.config.split(","))
            unknown = chosen - set(CONFIG)
            if unknown:
                parser.error(f"unknown flags {unknown}")
            flags = {k: k in chosen for k in CONFIG}
        run_season(args.runs, args.seed, args.proxy, flags, args.workers, args.period)


if __name__ == "__main__":
    main()
