"""Read-only interpretation of match events for the match screen.

Everything here is pure: it turns recorded ``FootballMatchEvent`` snapshots into
field play lines, outcome-strip text, and display snapshots. Field positions in
this module are *absolute*: 0 is Team A's goal line (left end zone) and 100 is
Team B's goal line (right end zone).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import Enum

from src.engine.football import FootballMatchEvent, FootballMatchState, FootballPerkActivation
from src.engine.football_enums import (
    FALLBACK_PLAY,
    FootballStopResult,
    stop_result,
    DefensiveSchemeAction,
    FootballAutomaticAction,
    FootballBonusCardAction,
    FootballCoinTossAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballPerkDecision,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTeamSide,
    FootballTurnoverType,
    OffensivePlayAction,
    TOSS_CALLS,
)
from src.engine.football_fatigue import bonus_card_owners, is_tired, team_energy
from src.engine.football_perk_context import scheme_keyed_defense
from src.engine.football_clock import (
    card_clock_seconds,
    full_clock_seconds,
    is_two_minute_warning,
)
from src.engine.football_estimates import SCHEME_KEYED_COACH_EFFECT_PREFIXES
from src.engine.football_rules import BONUS_CARD_CLOCK_SECONDS, NOTHING_TO_DISCARD
from src.ui.football_card_tags import card_title
from src.ui.football_player_perks import POSITION_SHORT, activation_callout, activation_log_text
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    ENERGY_BONUS_ACTIONS,
    bonus_offense_bars,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
)
from src.ui.football_match_lines import (
    HUMAN_SIDE,
    kicking_side,
    opponent,
    play_family_kind,
    play_kind,
    play_line,
    PlayLineKind,
    RIVAL_SIDE,
    SAFETY_POINTS,
)


class OutcomeEmphasis(Enum):
    NORMAL = "normal"
    SCORE = "score"
    TURNOVER = "turnover"


@dataclass(frozen=True)
class Outcome:
    headline: str
    detail: str
    kind: PlayLineKind
    emphasis: OutcomeEmphasis = OutcomeEmphasis.NORMAL
    # The player perks the human may see on this event, the most important first.
    perks: tuple[FootballPerkActivation, ...] = ()
    # One short reason the snap went as it did (docs/strategy-proposal.md §3), or "".
    why: str = ""
    # The end of ``detail`` the strip keeps readable when it must shorten the rest:
    # the clock reason and the period end (" · CLOCK RAN OUT · HALFTIME"), or "".
    tail: str = ""
    # The team whose play it was: a line of its own, which the box drops first.
    team: str = ""
    # The field and the box under it (plan step 22M) share the result out between them:
    # ``plate`` is the big result on the field ("+19"; "" for an event with no play line),
    # ``play`` the name that leads the box, and ``notes`` what neither of them says.
    plate: str = ""
    touchdown: bool = False  # the plate opens as the TOUCHDOWN! banner
    play: str = ""
    notes: tuple[str, ...] = ()
    team_first: bool = False  # the notes tell what the other team did

    @property
    def callouts(self) -> tuple[str, ...]:
        """Each perk in words: "PYLON REACH · Boundary Route · TD"."""
        return tuple(activation_callout(activation) for activation in self.perks)


def team_name(side: FootballTeamSide | None, team_a: str, team_b: str) -> str:
    return team_a if side is FootballTeamSide.TEAM_A else team_b


def whole_yards(yards: float) -> int:
    """Yards as a whole number for the match screen: half up for gains, half away
    from zero for losses (6.5 -> 7, -0.5 -> -1), never banker's rounding."""
    magnitude = math.floor(abs(yards) + 0.5)
    return magnitude if yards >= 0 else -magnitude


def format_yards(yards: float, *, to_go: float | None = None, reached: bool = False) -> str:
    """'+7 YARDS', '+1 YARD', or 'NO GAIN', always a whole number.

    With ``to_go`` (the distance the snap needed), a gain short of the line rounds
    toward zero (9.6 on 3rd & 10 is '+9 YARDS') and a gain that reaches it
    (``yards >= to_go`` or ``reached``, a first down) never shows less than the
    distance rounded up (0.3 on 4th & inches is '+1 YARD').
    """
    value = whole_yards(yards)
    if to_go is not None and yards > 0:
        if reached or yards >= to_go:
            value = max(value, math.ceil(to_go - 1e-9))
        else:
            value = math.floor(yards)
    if value == 0:
        return "NO GAIN"
    unit = "YARD" if abs(value) == 1 else "YARDS"
    return f"{value:+d} {unit}"


def plate_yards(yards: str) -> str:
    """``format_yards``'s text as the field's plate shows it: '+7', '-3', or 'NO GAIN'."""
    return yards.removesuffix("S").removesuffix(" YARD")


def offense_side(
    event: FootballMatchEvent, previous: FootballMatchEvent | None
) -> FootballTeamSide:
    """The team that snapped the ball for an offensive-play event."""
    if previous is not None:
        return previous.possession
    result = event.play_result
    if result is not None and result.points_scored and not result.turnover and event.scoring_team:
        # A touchdown keeps the scorer on offense for the conversion; a safety does not.
        if result.points_scored == SAFETY_POINTS:
            return opponent(event.scoring_team)
        return event.scoring_team
    if result is not None and result.possession_changed:
        return opponent(event.possession)
    return event.possession


def _play_name(action: OffensivePlayAction) -> str:
    """The play with its tag ("OUTSIDE RUN · LAST 2:00"): both teams' plays are public."""
    return card_title(OFFENSIVE_PLAY_CATALOG[action.value]).upper()


def outcome(
    event: FootballMatchEvent,
    previous: FootballMatchEvent | None,
    team_a: str,
    team_b: str,
    why: str = "",
    clock: str = "",
    owner: FootballTeamSide | None = None,
) -> Outcome:
    """Outcome-strip headline, detail, perk callouts, and WHY line for one event.

    ``clock`` is ``clock_note``'s short reason, joined after the detail and before
    any period end ("· HALFTIME"). ``owner`` is a bonus card's team, its copy's
    owner (``bonus_owner``); without it the event's possession is used, which is
    the wrong team when the card ran out the half.
    """
    base = _base_outcome(event, previous, team_a, team_b, owner)
    if why:
        base = replace(base, why=why)
    ended = _clock_end_label(event, previous)
    # Why the snap or kick took less time than its card ("5 S · INCOMPLETE"), then
    # the period end: the half (or regulation) ran out on this snap, so a turnover
    # followed by the second-half kickoff reads as halftime, not a wrong spot.
    tail = " · ".join(part for part in (clock, ended) if part)
    if tail:
        base = replace(
            base, detail=f"{base.detail} · {tail}" if base.detail else tail,
            tail=tail if base.detail else "",
        )
    perks = shown_perks(event)
    if base.plate.startswith("-") and any(
        perk.kind is FootballPlayerPerkKind.STUNT_SACK for perk in perks
    ):
        base = replace(base, plate=f"SACK {base.plate}")  # the human's own perk, never the rival's
    return replace(base, perks=perks) if perks else base


def bonus_owner(match: FootballMatchState, index: int) -> FootballTeamSide | None:
    """The team that played the bonus card at ``match_events[index]`` (its copy's
    owner, ``bonus_card_owners``), or None for any other event or an unknown copy."""
    events = match.match_events
    if not 0 <= index < len(events) or not isinstance(events[index].action, FootballBonusCardAction):
        return None
    return bonus_card_owners(match).get(events[index].card_copy_id)


# (id of the events tuple, index) -> (that tuple, text); keeping the tuple stops id reuse.
_WHY_CACHE: dict[tuple[int, int], tuple[tuple, str]] = {}


# What your own defense call did to the rival's play.
STOP_WORDS = {FootballStopResult.BIG_STOP: "STOPPED", FootballStopResult.SMALL_STOP: "SLOWED"}


def why_line(match: FootballMatchState, index: int) -> str:
    events = match.match_events
    key = (id(events), index)
    cached = _WHY_CACHE.get(key)
    if cached is not None and cached[0] is events:
        return cached[1]
    text = _why_line(match, index)
    if len(_WHY_CACHE) > 2000:
        _WHY_CACHE.clear()
    _WHY_CACHE[key] = (events, text)
    return text


def _why_line(match: FootballMatchState, index: int) -> str:
    """One short reason for an offensive snap, or "" (docs/strategy-proposal.md §3).

    The game never judges matchups for you, and whether the rival's call stopped
    your play stays secret, so your snaps get no reason. On the rival's snaps you
    know your own call, so what it did is named first ("STOPPED" for a big
    stop, "SLOWED" for a small one); else a rival lead who was TIRED at the snap ("THEIR RB TIRED"). Two-point
    tries get no reason.
    """
    events = match.match_events
    if not 0 <= index < len(events):
        return ""
    event = events[index]
    result = event.play_result
    if (
        not isinstance(event.action, OffensivePlayAction)
        or result is None
        or result.conversion_attempt
    ):
        return ""
    previous = events[index - 1] if index else None
    if offense_side(event, previous) is not RIVAL_SIDE:
        return ""
    kinds = {activation.kind for activation in event.perk_activations}
    if FootballPlayerPerkKind.FILM_STUDY in kinds:
        return STOP_WORDS[FootballStopResult.BIG_STOP]
    if result.defensive_scheme is not None:
        stop = stop_result(result.defensive_scheme, result.offensive_play)
        if stop in STOP_WORDS:
            return STOP_WORDS[stop]
    # A tired rival lead (their offense only: a defender's energy would reveal
    # their past calls). Energy as it was at the snap.
    energy = team_energy(replace(match, match_events=events[:index]), RIVAL_SIDE)
    position = OFFENSIVE_PLAY_CATALOG[result.offensive_play.value].lead
    if is_tired(energy[position]):
        return f"THEIR {POSITION_SHORT[position]} TIRED"
    return ""


# -- why a snap took little time, and the two-minute warning (plan step 14) ------

CLOCK_STOPPED_NOTE = "CLOCK STOPPED AT 2:00"
CLOCK_RAN_OUT_NOTE = "CLOCK RAN OUT"


def _bonus_seconds(event: FootballMatchEvent) -> str:
    """'10s' for a bonus card, or the seconds it really took when the clock cut it
    short; '' in overtime (no clock)."""
    if event.period >= 3 and not event.clock_seconds_used:
        return ""
    used = event.clock_seconds_used
    return f"{used}s" if 0 < used < BONUS_CARD_CLOCK_SECONDS else f"{BONUS_CARD_CLOCK_SECONDS}s"


def _bonus_tail(bars: str, event: FootballMatchEvent) -> str:
    """' · +1 STA · 10s' after a bonus line's effect (no seconds in overtime)."""
    tail = f"{bars}{_bonus_seconds(event)}".rstrip(" ·")
    return f" · {tail}" if tail else ""


def clock_note(match: FootballMatchState, index: int) -> str:
    """A short reason when a snap, kick, or bonus card used less clock than usual.

    "CLOCK STOPPED AT 2:00" (the two-minute warning cut it short), "CLOCK RAN
    OUT" (the period ended mid-play), "5 S · INCOMPLETE", or "8 S · HURRY-UP"
    (Hurry-Up Captain); else "". Both teams' snaps; none of these depend on (or
    reveal) a defense call. Two-point tries are untimed and get none.
    """
    events = match.match_events
    if not 0 <= index < len(events):
        return ""
    event = events[index]
    previous = events[index - 1] if index else None
    if (previous.period if previous is not None else event.period) >= 3:
        return ""  # overtime has no clock
    used = event.clock_seconds_used
    action = event.action
    if isinstance(action, FootballBonusCardAction):
        full = 0 if action is FootballBonusCardAction.CHALLENGE else BONUS_CARD_CLOCK_SECONDS
    else:
        full = full_clock_seconds(match, event) or 0
    if not full:
        return ""
    if used < full:
        if is_two_minute_warning(event):
            return CLOCK_STOPPED_NOTE
        if event.game_clock_seconds == 0 or _clock_end_label(event, previous) is not None:
            return CLOCK_RAN_OUT_NOTE
        return ""
    result = event.play_result
    if not isinstance(action, OffensivePlayAction) or result is None:
        return ""
    side = offense_side(event, previous)
    upgrades = match.team_a_coach_upgrades if side is HUMAN_SIDE else match.team_b_coach_upgrades
    card = card_clock_seconds(match, event, upgrades)  # two-minute plays: half time
    if used >= card:
        return ""
    if result.incomplete:
        return f"{used} S · INCOMPLETE"
    if any(a.kind is FootballPlayerPerkKind.HURRY_UP_CAPTAIN for a in result.perk_activations):
        return f"{used} S · HURRY-UP"
    return ""


def shown_activations(event: FootballMatchEvent) -> tuple:
    """The event's perk activations the human may see.

    Perks whose firing depends on the rival's secret defense call (its own
    defensive perks keyed to its call or to its defenders, and Screen Wall's
    standing effect against it) still work but are never shown.
    """
    return tuple(
        activation for activation in event.perk_activations
        if scheme_keyed_defense(activation) is not RIVAL_SIDE
    )


def shown_perk_effects(
    event: FootballMatchEvent, previous: FootballMatchEvent | None
) -> tuple[str, ...]:
    """Coach-perk effect lines, without those that reveal a stop by the rival's defense."""
    if not event.perk_effects:
        return ()
    defense = opponent(offense_side(event, previous))
    if defense is not RIVAL_SIDE:
        return tuple(event.perk_effects)
    return tuple(
        effect for effect in event.perk_effects
        if not effect.startswith(SCHEME_KEYED_COACH_EFFECT_PREFIXES)
    )


# Perks that change the yards or the result itself; the others help before it (power, odds)
# or do something beside it (cards, clock, where the next drive starts).
_RESULT_PERKS = frozenset((
    FootballPlayerPerkKind.CHECKDOWN, FootballPlayerPerkKind.ORBIT_BREAKAWAY,
    FootballPlayerPerkKind.DOWNHILL, FootballPlayerPerkKind.FALL_FORWARD,
    FootballPlayerPerkKind.CONTESTED_CATCH, FootballPlayerPerkKind.MOVE_THE_STICKS,
    FootballPlayerPerkKind.PYLON_REACH, FootballPlayerPerkKind.PASS_PRO,
    FootballPlayerPerkKind.CONTAIN, FootballPlayerPerkKind.KICK_RUSH,
    FootballPlayerPerkKind.STUNT_SACK, FootballPlayerPerkKind.HOLD_THE_LINE,
    FootballPlayerPerkKind.DEEP_LOCK, FootballPlayerPerkKind.LAST_LINE,
    FootballPlayerPerkKind.TIP_DRILL, FootballPlayerPerkKind.SHORT_MEMORY,
    FootballPlayerPerkKind.SECOND_GEAR, FootballPlayerPerkKind.SPECTACULAR_GRAB,
    FootballPlayerPerkKind.PUSH_THE_PILE, FootballPlayerPerkKind.WRECKING_BALL,
    FootballPlayerPerkKind.FILM_STUDY, FootballPlayerPerkKind.HOUSE_CALL,
    FootballPlayerPerkKind.ANGLE_TACKLE,
))


# Perks that only add (or take) player power, many of them on most plays: a badge in the box
# is enough for them, so they get no line on the plate and no extra time in a replay.
_POWER_PERKS = frozenset((
    FootballPlayerPerkKind.POCKET_PRESENCE, FootballPlayerPerkKind.MOTION_JUMP,
    FootballPlayerPerkKind.PULL_LEAD, FootballPlayerPerkKind.SCREEN_WALL,
    FootballPlayerPerkKind.CLOSER, FootballPlayerPerkKind.WAKES_UP_LATE,
    FootballPlayerPerkKind.MOMENTUM, FootballPlayerPerkKind.HOT_HAND,
    FootballPlayerPerkKind.DECOY, FootballPlayerPerkKind.EDGE_SET,
    FootballPlayerPerkKind.CAPTAINS_ADJUSTMENT, FootballPlayerPerkKind.NICKEL_LOCK,
    FootballPlayerPerkKind.DOWNHILL_FILL, FootballPlayerPerkKind.FRESH_LEGS,
    FootballPlayerPerkKind.INSPIRE, FootballPlayerPerkKind.SIDELINE_HELP,
    FootballPlayerPerkKind.GROWS_EACH_WEEK,
))


def main_perk(perks: tuple[FootballPerkActivation, ...]) -> FootballPerkActivation | None:
    """The one of ``shown_perks`` that the plate names, or None when all of them are only
    power bonuses."""
    return next((perk for perk in perks if perk.kind not in _POWER_PERKS), None)


def _changed_result(activation: FootballPerkActivation) -> bool:
    if activation.kind is FootballPlayerPerkKind.CONTESTED_CATCH:
        return activation.value > 0  # the second try was caught
    return activation.kind in _RESULT_PERKS


def shown_perks(event: FootballMatchEvent) -> tuple[FootballPerkActivation, ...]:
    """The perks the human may see on this event, both teams', the closest to the result
    first: those that changed it (the last to act had the final say), then the others that
    triggered, then power bonuses, then the standing effects that applied."""
    shown = shown_activations(event)
    changed = tuple(activation for activation in reversed(shown) if _changed_result(activation))
    others = [activation for activation in shown if not _changed_result(activation)]
    return (*changed, *sorted(
        others, key=lambda activation: (activation.applied, activation.kind in _POWER_PERKS)))


def perk_callouts(event: FootballMatchEvent) -> tuple[str, ...]:
    """``shown_perks`` in words."""
    return tuple(activation_callout(activation) for activation in shown_perks(event))


def perk_log_text(event: FootballMatchEvent) -> str:
    """'Perks: Pylon Reach (td), Last Line (stopped at the 1)' or ''."""
    shown = shown_activations(event)
    if not shown:
        return ""
    return "Perks: " + ", ".join(activation_log_text(activation) for activation in shown)


def _base_outcome(
    event: FootballMatchEvent,
    previous: FootballMatchEvent | None,
    team_a: str,
    team_b: str,
    owner: FootballTeamSide | None = None,
) -> Outcome:
    action = event.action
    if isinstance(action, FootballCoinTossAction):
        return toss_outcome(event, team_a, team_b)
    if isinstance(action, FootballPerkDecision):
        defense_side = opponent(event.possession)
        defense = team_name(defense_side, team_a, team_b).upper()
        if defense_side is RIVAL_SIDE:
            # The rival's call stays secret: say only whether it changed.
            if action is FootballPerkDecision.GREEN_DOG_SWAP:
                return Outcome("GREEN DOG · DEFENSE CHANGED",
                               f"{defense} CHANGED THEIR DEFENSE", PlayLineKind.OTHER)
            return Outcome("GREEN DOG · DEFENSE KEPT",
                           f"{defense} KEPT THEIR DEFENSE", PlayLineKind.OTHER)
        if action is FootballPerkDecision.GREEN_DOG_SWAP and event.card_id in DEFENSIVE_SCHEME_CATALOG:
            scheme = DEFENSIVE_SCHEME_CATALOG[event.card_id]
            return Outcome(
                f"GREEN DOG · {card_title(scheme).upper()}",
                f"{defense} · NOW STOPS {scheme.family.label.upper()}",
                PlayLineKind.OTHER,
            )
        return Outcome("GREEN DOG · SCHEME KEPT", f"{defense} · NO SWAP", PlayLineKind.OTHER)
    if isinstance(action, OffensivePlayAction):
        side = offense_side(event, previous)
        return replace(_offensive_outcome(event, previous, team_a, team_b),
                       play=_play_name(action), team=team_name(side, team_a, team_b).upper())
    if isinstance(action, DefensiveSchemeAction):
        scheme = DEFENSIVE_SCHEME_CATALOG[action.value]
        defense_side = opponent(event.possession)
        defense = team_name(defense_side, team_a, team_b)
        if defense_side is RIVAL_SIDE:
            return Outcome(
                f"{defense.upper()} SET THEIR DEFENSE",
                "THEIR SCHEME IS HIDDEN",
                PlayLineKind.OTHER,
            )
        return Outcome(
            f"DEFENSE SET · {card_title(scheme).upper()}",
            f"{defense.upper()} · STOPS {scheme.family.label.upper()}",
            play_family_kind(scheme.family),  # your own call: the color of its card
        )
    if isinstance(action, FootballBonusCardAction):
        bonus = BONUS_CARD_CATALOG[action.value]
        if action is FootballBonusCardAction.CHALLENGE:
            # Challenge is human-only.
            return Outcome(
                "CHALLENGE · PLAY OVERTURNED",
                f"{team_a.upper()} · BALL RESTORED TO THE PREVIOUS SPOT · {bars_gained_text(action)}",
                PlayLineKind.OTHER,
                OutcomeEmphasis.TURNOVER,
            )
        # The team that played it is its copy's owner: a card that runs out the
        # half is recorded after the half switched, so the possession may not be.
        side = owner if owner is not None else event.possession
        player = team_name(side, team_a, team_b).upper()
        # The human's lines add their team's nominal stamina; a rival's never
        # mention it (a rival's energy is never shown).
        bars = f"{bars_gained_text(action)} · " if side is not RIVAL_SIDE else ""
        if action in DISCARD_ACTIONS:
            # Only that a defense call was discarded, never which one.
            victim = team_name(opponent(side), team_a, team_b).upper()
            drew = {
                FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD: "+1 PLAY · ",
                FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD: "+1 SCHEME · ",
            }.get(action, "")
            if NOTHING_TO_DISCARD in (event.description or ""):
                return Outcome(bonus.name.upper(),
                               f"{drew}{victim} HAD NO DEFENSE CALL TO DISCARD{_bonus_tail(bars, event)}",
                               PlayLineKind.OTHER)
            return Outcome(bonus.name.upper(), f"{drew}{victim} DISCARDED A DEFENSE CALL{_bonus_tail(bars, event)}",
                           PlayLineKind.OTHER)
        if action in ENERGY_BONUS_ACTIONS and bars:
            return Outcome(bonus.name.upper(), f"{player}{_bonus_tail(bars, event)}", PlayLineKind.OTHER)
        return Outcome(
            bonus.name.upper(),
            # The team that played it: the human, or a rival that bought it.
            f"{player} · {bonus_effect(action)}{_bonus_tail(bars, event)}",
            PlayLineKind.OTHER,
        )
    kicking = previous.possession if previous is not None else event.possession
    kicking_name = team_name(kicking, team_a, team_b).upper()
    if action is FootballFourthDownAction.GO_FOR_IT:
        return Outcome("GOING FOR IT", f"{kicking_name} · 4TH DOWN", PlayLineKind.OTHER)
    early = early_kick_tag(event)
    if action is FootballFourthDownAction.PUNT:
        punt = f"PUNT ON {early}" if early else "PUNT"
        if event.blocked:
            return _blocked_outcome(event, punt, kicking_name, team_a, team_b)
        gross = whole_yards(event.gross_yards or 0.0)
        returned = whole_yards(event.return_yards or 0.0)
        description = (event.description or "").lower()
        if "touchback" in description:
            detail = "TOUCHBACK"
        elif returned:
            detail = f"RETURNED {returned}"
        else:
            detail = "NO RETURN"
        return Outcome(f"{punt} · {gross} YARDS", f"{detail} · {kicking_name}", PlayLineKind.OTHER,
                       plate=f"PUNT {gross}", play=punt, notes=(detail,), team=kicking_name)
    if action is FootballFourthDownAction.FIELD_GOAL:
        if event.blocked:
            kick = f"FIELD GOAL ON {early}" if early else "FIELD GOAL"
            return _blocked_outcome(event, kick, kicking_name, team_a, team_b)
        distance = whole_yards(event.field_goal_distance or 0.0)
        on_down = f" · ON {early}" if early else ""
        notes = (f"{distance} YDS",) + ((f"ON {early}",) if early else ())
        if event.points_scored:
            return Outcome(
                f"FIELD GOAL GOOD · {distance} YDS",
                f"+3{on_down} · {kicking_name}",
                PlayLineKind.OTHER,
                OutcomeEmphasis.SCORE,
                plate="FIELD GOAL GOOD", play="FIELD GOAL", notes=(*notes, "+3"), team=kicking_name,
            )
        return Outcome(
            f"FIELD GOAL MISSED · {distance} YDS",
            f"NO GOOD{on_down} · {kicking_name}",
            PlayLineKind.OTHER,
            plate="FIELD GOAL MISSED", play="FIELD GOAL", notes=notes, team=kicking_name,
        )
    if action is FootballAutomaticAction.KICKOFF:
        kicking = kicking_side(event, previous)
        receiving = team_name(opponent(kicking), team_a, team_b).upper()
        kicker = team_name(kicking, team_a, team_b).upper()
        if event.points_scored:
            return Outcome(
                "KICKOFF RETURN TOUCHDOWN!", f"+6 · {receiving}",
                PlayLineKind.OTHER, OutcomeEmphasis.SCORE,
                plate="TOUCHDOWN", touchdown=True, play="KICKOFF RETURN", notes=("+6",), team=receiving,
            )
        returned = whole_yards(event.return_yards or 0.0)
        ball = {"play": "KICKOFF", "notes": (f"{receiving} BALL",), "team": f"{kicker} KICKS", "team_first": True}
        if not returned:
            return Outcome("KICKOFF · TOUCHBACK", f"{kicker} KICKS · {receiving} BALL", PlayLineKind.OTHER,
                           plate="TOUCHBACK", **ball)
        return Outcome(
            f"KICKOFF · RETURNED {returned}",
            f"{kicker} KICKS · {receiving} BALL",
            PlayLineKind.OTHER,
            plate=f"RETURNED {returned}", **ball,
        )
    if isinstance(action, FootballConversionAction):
        return _conversion_outcome(event, kicking, team_a, team_b)
    return Outcome(action.value.replace("_", " ").upper(), "", PlayLineKind.OTHER)


def toss_outcome(event: FootballMatchEvent, team_a: str, team_b: str) -> Outcome:
    """Strip and Play Log wording for a coin-toss call or the winner's choice."""
    action = event.action
    winner_side = event.toss_winner
    winner = team_name(winner_side, team_a, team_b).upper()
    other = team_name(opponent(winner_side), team_a, team_b).upper()
    if action in TOSS_CALLS:
        called = "HEADS" if action is FootballCoinTossAction.CALL_HEADS else "TAILS"
        coin = (event.toss_result or "").upper()
        return Outcome(
            f"COIN TOSS · {coin}",
            f"{team_a.upper()} CALLED {called} · {winner} WON THE TOSS",
            PlayLineKind.OTHER,
        )
    if action is FootballCoinTossAction.RECEIVE:
        return Outcome(f"{winner} WILL RECEIVE",
                       f"{other} RECEIVES TO START THE 2ND HALF", PlayLineKind.OTHER)
    if action is FootballCoinTossAction.KICK:
        return Outcome(f"{winner} WILL KICK OFF",
                       f"{winner} RECEIVES TO START THE 2ND HALF", PlayLineKind.OTHER)
    first = winner if action is FootballCoinTossAction.OFFENSE_FIRST else other
    side = "OFFENSE" if action is FootballCoinTossAction.OFFENSE_FIRST else "DEFENSE"
    return Outcome(f"{winner} TAKES {side} FIRST",
                   f"OVERTIME · ROUND 1 · {first} BALL AT THE 25", PlayLineKind.OTHER)


def early_kick_tag(event: FootballMatchEvent) -> str | None:
    """'2ND DOWN' for a punt or field goal kicked early from the KICK menu."""
    if event.kick_down is None:
        return None
    suffix = {1: "ST", 2: "ND", 3: "RD"}[event.kick_down]
    return f"{event.kick_down}{suffix} DOWN"


def _blocked_outcome(
    event: FootballMatchEvent, kick: str, kicking_name: str, team_a: str, team_b: str
) -> Outcome:
    if event.points_scored:
        scorer = team_name(event.scoring_team, team_a, team_b).upper()
        return Outcome(
            "BLOCKED KICK · RETURNED FOR TD!", f"+6 · {scorer}",
            PlayLineKind.OTHER, OutcomeEmphasis.SCORE,
            plate="TOUCHDOWN", touchdown=True, play=kick, notes=("BLOCKED", "RETURNED FOR TD"),
            team=kicking_name, team_first=True,
        )
    return Outcome(
        "BLOCKED KICK", f"{kick} · {kicking_name} · TURNOVER", PlayLineKind.OTHER,
        OutcomeEmphasis.TURNOVER, plate="BLOCKED!", play=kick, notes=("TURNOVER",), team=kicking_name,
    )


def _offensive_outcome(
    event: FootballMatchEvent,
    previous: FootballMatchEvent | None,
    team_a: str,
    team_b: str,
) -> Outcome:
    result = event.play_result
    assert result is not None
    side = offense_side(event, previous)
    kind = play_kind(result.offensive_play)
    offense = team_name(side, team_a, team_b).upper()
    detail = f"{_play_name(result.offensive_play)} · {offense}"
    defense = opponent(side)
    if result.turnover:
        if result.turnover_type is not None:
            interception = result.turnover_type is FootballTurnoverType.INTERCEPTION
        else:
            interception = kind is PlayLineKind.PASS
        name = "INTERCEPTION" if interception else "FUMBLE"
        if event.points_scored == SAFETY_POINTS:
            return Outcome(f"{name} · SAFETY", detail, kind, OutcomeEmphasis.TURNOVER,
                           plate="SAFETY", notes=(name,))
        if event.points_scored and event.scoring_team is defense:
            return Outcome(f"{name} · RETURNED FOR TD!", detail, kind, OutcomeEmphasis.TURNOVER,
                           plate="TOUCHDOWN", touchdown=True, notes=(name, "RETURNED FOR TD"), team_first=True)
        line = play_line(event, previous) if previous is not None else None
        returned = 0
        if line is not None and len(line.segments) and line.turnover_at is not None:
            last = line.segments[-1]
            if last.kind is PlayLineKind.OTHER and last.start == line.turnover_at:
                returned = whole_yards(abs(last.end - last.start))
        headline = f"{name} · RETURNED {returned}" if returned else name
        return Outcome(headline, detail, kind, OutcomeEmphasis.TURNOVER, plate=f"{name}!",
                       notes=(f"RETURNED {returned}",) if returned else ())
    if event.points_scored and event.scoring_team is side:
        headline = "BREAKAWAY TOUCHDOWN!" if result.breakaway else "TOUCHDOWN!"
        # A touchdown reached the goal line: at least the distance it needed.
        to_go = previous.yards_to_go if previous is not None else None
        scored = format_yards(result.yards_gained, to_go=to_go, reached=True)
        return Outcome(headline, f"{detail} · {scored}", kind, OutcomeEmphasis.SCORE,
                       plate="TOUCHDOWN", touchdown=True,
                       notes=(("BREAKAWAY!",) if result.breakaway else ()) + (scored,))
    if event.points_scored:
        lost = format_yards(result.yards_gained)
        return Outcome("SAFETY", f"{detail} · {lost}", kind, OutcomeEmphasis.TURNOVER,
                       plate="SAFETY", notes=(lost,))
    if result.incomplete:
        if result.turnover_on_downs:
            return Outcome("INCOMPLETE · TURNOVER ON DOWNS", detail, kind, OutcomeEmphasis.TURNOVER,
                           plate="TURNOVER ON DOWNS", notes=("INCOMPLETE",))
        return Outcome("INCOMPLETE", detail, kind, plate="INCOMPLETE")
    first_down = (
        previous is not None
        and event.possession is side
        and event.down == 1
        and event.period == previous.period
    )
    # A gain short of the line rounds toward zero (9.6 on 3rd & 10 is +9); one that
    # reaches it never shows less than the distance.
    to_go = previous.yards_to_go if previous is not None else None
    yards = format_yards(result.yards_gained, to_go=to_go, reached=first_down)
    gained = yards
    notes: tuple[str, ...] = ()
    if result.breakaway:
        yards, notes = f"BREAKAWAY! {yards}", ("BREAKAWAY!",)
    if result.turnover_on_downs:
        return Outcome(f"{yards} · TURNOVER ON DOWNS", detail, kind, OutcomeEmphasis.TURNOVER,
                       plate="TURNOVER ON DOWNS", notes=(*notes, gained))
    # A sack is only ever a loss here ("-6"): the event doesn't mark one, and calling the
    # human's a sack would say the rival's secret call stopped it.
    return Outcome(f"{yards} · FIRST DOWN" if first_down else yards, detail, kind,
                   plate=plate_yards(gained), notes=notes + (("FIRST DOWN",) if first_down else ()))


def offensive_lead(event: FootballMatchEvent, told: Outcome) -> FootballPosition | None:
    """Who led the play the plate is about: a snap's or a two-point try's offensive lead,
    either team's. None for a kick, and when the other team ran it back to score."""
    if told.touchdown and told.emphasis is not OutcomeEmphasis.SCORE or told.plate == RETURNED_FOR_2:
        return None
    if event.play_result is not None and isinstance(event.action, OffensivePlayAction):
        return OFFENSIVE_PLAY_CATALOG[event.play_result.offensive_play.value].lead
    if isinstance(event.action, FootballConversionAction) and event.action is not FootballConversionAction.EXTRA_POINT:
        return OFFENSIVE_PLAY_CATALOG[
            event.card_id if event.card_id in OFFENSIVE_PLAY_CATALOG else FALLBACK_PLAY.value].lead
    return None


RETURNED_FOR_2 = "RETURNED FOR 2"


def _conversion_outcome(
    event: FootballMatchEvent, side: FootballTeamSide, team_a: str, team_b: str
) -> Outcome:
    name = team_name(side, team_a, team_b).upper()
    description = (event.description or "").lower()
    if event.action is FootballConversionAction.EXTRA_POINT:
        box = {"play": "EXTRA POINT", "team": name}
        if event.points_scored and event.scoring_team is side:
            return Outcome("EXTRA POINT GOOD", f"+1 · {name}", PlayLineKind.OTHER, OutcomeEmphasis.SCORE,
                           plate="EXTRA POINT GOOD", notes=("+1",), **box)
        if event.points_scored:
            scorer = team_name(event.scoring_team, team_a, team_b).upper()
            return Outcome("BLOCKED XP · RETURNED FOR 2", f"+2 · {scorer}", PlayLineKind.OTHER, OutcomeEmphasis.TURNOVER,
                           plate=RETURNED_FOR_2, play="EXTRA POINT", notes=("BLOCKED", "+2"), team=scorer)
        if event.blocked:
            return Outcome("EXTRA POINT BLOCKED", name, PlayLineKind.OTHER, OutcomeEmphasis.TURNOVER,
                           plate="BLOCKED!", **box)
        return Outcome("EXTRA POINT MISSED", name, PlayLineKind.OTHER, plate="EXTRA POINT MISSED", **box)
    play = (
        OffensivePlayAction(event.card_id)
        if event.card_id in OFFENSIVE_PLAY_CATALOG
        else FALLBACK_PLAY
    )
    kind = play_kind(play)
    detail = f"{_play_name(play)} · {name}"

    def tried(*notes: str, team: str = name) -> dict:
        return {"play": _play_name(play), "notes": ("2-PT TRY", *notes), "team": team}

    if event.points_scored and event.scoring_team is side:
        return Outcome("2-PT GOOD", f"+2 · {detail}", kind, OutcomeEmphasis.SCORE,
                       plate="2-PT GOOD", **tried("+2"))
    if event.points_scored:
        scorer = team_name(event.scoring_team, team_a, team_b).upper()
        return Outcome("2-PT RETURNED FOR 2", f"+2 · {scorer}", kind, OutcomeEmphasis.TURNOVER,
                       plate=RETURNED_FOR_2, **tried("+2", team=scorer))
    if "incomplete" in description:
        return Outcome("2-PT FAILED · INCOMPLETE", detail, kind, plate="2-PT FAILED", **tried("INCOMPLETE"))
    if "intercepted" in description or "fumbled" in description:
        return Outcome("2-PT FAILED · TURNOVER", detail, kind, OutcomeEmphasis.TURNOVER,
                       plate="2-PT FAILED", **tried("TURNOVER"))
    # A failed try fell short of the goal line: its gain rounds toward zero.
    gained = format_yards(event.gross_yards or 0.0, to_go=math.inf)
    return Outcome("2-PT FAILED", f"{detail} · {gained}", kind, plate="2-PT FAILED", **tried(gained))


DISCARD_ACTIONS = frozenset((
    FootballBonusCardAction.OPPONENT_DISCARD,
    FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD,
    FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
))


def bonus_effect(action: FootballBonusCardAction) -> str:
    return {
        FootballBonusCardAction.OFFENSIVE_DRAW: "+1 EXTRA PLAY",
        FootballBonusCardAction.DEFENSIVE_DRAW: "+1 EXTRA SCHEME",
        FootballBonusCardAction.OPPONENT_DISCARD: "RIVAL -1 CALL TILL HALF",
        FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD: "+1 PLAY · RIVAL -1 CALL TILL HALF",
        FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD: "+1 SCHEME · RIVAL -1 CALL TILL HALF",
        FootballBonusCardAction.CHALLENGE: "UNDO YOUR LAST PLAY",
        # No bars: a rival's energy is never shown.
        FootballBonusCardAction.BREATHER: "CATCHING THEIR BREATH",
        FootballBonusCardAction.WATER_BREAK: "CATCHING THEIR BREATH",
        FootballBonusCardAction.SECOND_WIND: "CATCHING THEIR BREATH",
    }[action]


def bars_gained_text(action: FootballBonusCardAction) -> str:
    """The nominal stamina (bars) a bonus card gives the team that played it
    ('+1 STA', '+3 STA'), even when some were capped. Only for the human's own
    lines and the card box."""
    return f"+{bonus_offense_bars(action)} STA"


# -- the end of a rival drive: drive chart and result box ---------------------------


def period_end_label(
    event: FootballMatchEvent, previous: FootballMatchEvent | None
) -> str | None:
    """'HALFTIME', 'END OF REGULATION', 'END OF OT1' (a tied overtime round), or 'END OF GAME' when
    ``event`` (recorded after the period advanced) ends a period or the match."""
    if event.status is FootballMatchStatus.COMPLETED:
        if previous is not None and previous.status is FootballMatchStatus.COMPLETED:
            return None
        return "END OF GAME"
    if previous is None or event.period == previous.period:
        return None
    if event.period == 2:
        return "HALFTIME"
    return "END OF REGULATION" if previous.period == 2 else f"END OF OT{previous.period - 2}"


def _clock_end_label(
    event: FootballMatchEvent, previous: FootballMatchEvent | None
) -> str | None:
    """``period_end_label`` for a period the clock ended (not an overtime walk-off score)."""
    if event.status is FootballMatchStatus.COMPLETED and event.game_clock_seconds > 0:
        return None
    return period_end_label(event, previous)
