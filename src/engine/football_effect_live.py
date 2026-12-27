"""Whether an effect counts on the next play: the gold or gray of its tag in a match.

Every answer comes from the function the rules themselves use on a snap, so a tag can't
disagree with the play. A defense's items take the rival's ``play``; while it is unknown
(None) an item counts only if it would on every play the rival could run, so RIVAL RUN stays
gray until they run. ``side`` always owns the item. Ask about a rival's only for what the
human may know: its offense perks and coach, and a defense coach that isn't secret.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

from src.engine.football import FootballDeckState, FootballMatchState, FootballMatchStatus
from src.engine.football_card_effects import snap_situation
from src.engine.football_coach_effects import (
    NO_SNAP_CHANGES,
    SECRET_COACH_KINDS,
    call_strategy_yards,
    coach_upgrades,
    defense_coach_effect_yards,
    halftime_power,
    main_leads,
    offense_coach_effect_yards,
    snap_changes_of,
    start_power,
)
from src.engine.football_coaches import FootballCoachProfile, FootballCoachSide
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    FALLBACK_PLAY,
    OFFENSIVE_PLAY_FAMILIES,
    RUN_FAMILIES,
    DefensiveSchemeAction,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_fatigue import effective_stamina, power_kept, team_energy
from src.engine.football_head_coaches import (
    defense_coach_yards,
    offense_coach_yards,
    secret_coach_yards,
    takeaway_chance,
    wear_down_bars,
)
from src.engine.football_perk_context import (
    defense_perk_effects,
    defense_result_perk_value,
    offense_perk_effects,
    opponent,
)
from src.engine.football_player_catalog import PLAYER_PERKS
from src.engine.football_rules import coach_power_floor

K = FootballCoachUpgradeKind
# What each assistant coach helps; one in neither set helps all eight players, or kicks.
OFFENSE_COACH_KINDS = frozenset({
    K.OFFENSE_POWER_BOOST, K.OFFENSE_STAMINA_BOOST, K.OFFENSIVE_PLAY_CLOCK_DELTA,
    K.OFFENSIVE_FAMILY_YARDAGE_DELTA, K.INTERCEPTION_RISK_REDUCTION, K.FOURTH_DOWN_PLAY,
    K.OFFENSE_POWER_FLOOR, K.FAMILY_VARIETY_YARDS, K.OFFENSIVE_IDENTITY_YARDS,
    K.FAMILY_SWITCH_YARDS, K.DRIVE_FIRST_DOWN_YARDS, K.SMALL_PLAYBOOK_YARDS,
    K.RUN_STREAK_YARDS, K.AFTER_COMPLETION_YARDS, K.RUN_BIG_PLAY, K.PASS_BIG_PLAY,
    K.REPEAT_PLAY_ENERGY, K.MAIN_LEAD_POWER, K.HAND_COUNT_YARDS, K.TAKEAWAY_DRIVE_YARDS,
})
DEFENSE_COACH_KINDS = frozenset({
    K.DEFENSE_POWER_BOOST, K.DEFENSE_STAMINA_BOOST, K.DEFENSE_POWER_FLOOR, K.DEFENSIVE_IDENTITY_YARDS,
    K.RIVAL_RUN_LOSS, K.RIVAL_PASS_INCOMPLETE, K.RIVAL_RUN_FUMBLE, K.RIVAL_PASS_SACK,
    K.SAME_CALL_STREAK_YARDS, K.CALL_VARIETY_YARDS, K.SHORT_HAND_YARDS, K.TIRED_LEAD_YARDS,
    K.ALLOWED_FIRST_DOWN_YARDS,
})
_START_POWER_KINDS = frozenset((K.SAVED_AP_POWER, K.WIN_STREAK_POWER, K.OTHER_COACHES_POWER))
_ANY_PLAY = tuple(OffensivePlayAction)


def has_ball(state: FootballMatchState, side: FootballTeamSide) -> bool:
    """Whether ``side`` runs the next play or try."""
    return state.status is not FootballMatchStatus.COMPLETED and (
        state.conversion_team or state.possession) is side


def _on_every(play: OffensivePlayAction | None, check: Callable[[OffensivePlayAction], object]) -> bool:
    """``check`` on the rival's play, or on every play while it is unknown."""
    return all(check(one) for one in (_ANY_PLAY if play is None else (play,)))


# -- one item on one card -------------------------------------------------------------------


def offense_perk_counts(
    state: FootballMatchState, side: FootballTeamSide, kind: FootballPlayerPerkKind,
    play: OffensivePlayAction,
) -> bool:
    """A perk of ``play``'s own leader on that play."""
    if state.conversion_team is not None or not has_ball(state, side):
        return False
    return kind is FootballPlayerPerkKind.IRON_MAN or any(
        found.kind is kind for found in offense_perk_effects(state, side, play))


def defense_perk_counts(
    state: FootballMatchState, side: FootballTeamSide, kind: FootballPlayerPerkKind,
    scheme: DefensiveSchemeAction, play: OffensivePlayAction | None = None,
) -> bool:
    """A perk of ``scheme``'s own leader while that call is in force."""
    if state.conversion_team is not None or not has_ball(state, opponent(side)):
        return False
    if defense_result_perk_value(state, side, DEFENSIVE_SCHEME_CATALOG[scheme.value].lead, kind):
        return True
    return _on_every(play, lambda one: any(
        found.kind is kind for found in defense_perk_effects(state, side, one, scheme)))


def offense_head_coach_counts(
    state: FootballMatchState, side: FootballTeamSide, play: OffensivePlayAction,
) -> bool:
    """``side``'s offense coach on its ``play``. Big Hand changes the hand, never a play."""
    return state.conversion_team is None and has_ball(state, side) and offense_coach_yards(state, side, play) > 0


def defense_head_coach_counts(
    state: FootballMatchState, side: FootballTeamSide, scheme: DefensiveSchemeAction | None,
    play: OffensivePlayAction | None = None,
) -> bool:
    """``side``'s defense coach while ``scheme`` is in force (None: unknown, or none yet).
    Hand Raid changes the rival's hand, never a play."""
    if state.conversion_team is not None or not has_ball(state, opponent(side)):
        return False
    if takeaway_chance(state, side) or wear_down_bars(state, side):
        return True
    if scheme is not None and secret_coach_yards(state, side, scheme):
        return True
    return _on_every(play, lambda one: defense_coach_yards(state, side, one))


def _team_power_counts(state: FootballMatchState, side: FootballTeamSide, effect: FootballCoachUpgradeEffect) -> bool:
    """The coaches that give all eight players power."""
    if effect.kind is K.HALFTIME_TRAILING_POWER:
        return halftime_power(state, side) > 0
    first = side is FootballTeamSide.TEAM_A
    saved = state.team_a_saved_ap if first else state.team_b_saved_ap
    owned = coach_upgrades(state, side)

    def worth(one: FootballCoachUpgradeEffect) -> float:
        return start_power(one, saved_ap=saved, win_streak=0, coaches=len(owned))

    if effect.kind is K.WIN_STREAK_POWER:  # the match keeps only the total
        total = state.team_a_coach_power if first else state.team_b_coach_power
        return total - sum(worth(one) for one in owned) > 0
    return worth(effect) > 0


def _floor_counts(
    state: FootballMatchState, side: FootballTeamSide, position: FootballPosition,
    effect: FootballCoachUpgradeEffect,
) -> bool:
    """Whether Next Man Up or Deep Rotation leaves this player more power than they'd have."""
    bars, stamina = team_energy(state, side)[position], effective_stamina(state, side, position)
    floor = coach_power_floor((effect,), offense=effect.kind is K.OFFENSE_POWER_FLOOR)
    return power_kept(bars, stamina, floor) > power_kept(bars, stamina)


def offense_coach_counts(
    state: FootballMatchState, side: FootballTeamSide, effect: FootballCoachUpgradeEffect,
    play: OffensivePlayAction,
) -> bool:
    """One of ``side``'s assistant coaches on its own ``play``, or on a try with it."""
    kind, a_try = effect.kind, state.conversion_team is not None
    if not has_ball(state, side) or kind in DEFENSE_COACH_KINDS or kind is K.SPECIAL_TEAMS:
        return False
    if kind in _START_POWER_KINDS or kind is K.HALFTIME_TRAILING_POWER:
        return _team_power_counts(state, side, effect)
    definition = OFFENSIVE_PLAY_CATALOG[play.value]
    if kind in (K.OFFENSE_POWER_BOOST, K.OFFENSE_STAMINA_BOOST):
        return True
    if kind is K.OFFENSE_POWER_FLOOR:
        return _floor_counts(state, side, definition.lead, effect)
    if kind is K.MAIN_LEAD_POWER:
        deck = state.team_a_offense_deck if side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
        return isinstance(deck, FootballDeckState) and definition.lead in main_leads(deck.owned)
    if offense_coach_effect_yards(effect, state, play, side, is_conversion=a_try):
        return True
    if a_try:
        return False
    if kind is K.OFFENSIVE_PLAY_CLOCK_DELTA:
        return state.period <= 2  # overtime has no clock
    if kind is K.INTERCEPTION_RISK_REDUCTION:
        return OFFENSIVE_PLAY_FAMILIES[play] not in RUN_FAMILIES
    if kind is K.REPEAT_PLAY_ENERGY:
        return snap_situation(state, side).previous_family is definition.family
    return snap_changes_of((effect,), (), play) != NO_SNAP_CHANGES


def defense_coach_counts(
    state: FootballMatchState, side: FootballTeamSide, effect: FootballCoachUpgradeEffect,
    scheme: DefensiveSchemeAction, play: OffensivePlayAction | None = None,
) -> bool:
    """One of ``side``'s assistant coaches while its ``scheme`` is in force."""
    kind, rival = effect.kind, opponent(side)
    a_try = state.conversion_team is not None
    if not has_ball(state, rival) or kind in OFFENSE_COACH_KINDS or kind is K.SPECIAL_TEAMS:
        return False
    if kind in _START_POWER_KINDS or kind is K.HALFTIME_TRAILING_POWER:
        return _team_power_counts(state, side, effect)
    if kind in (K.DEFENSE_POWER_BOOST, K.DEFENSE_STAMINA_BOOST):
        return True
    if kind is K.DEFENSE_POWER_FLOOR:
        return _floor_counts(state, side, DEFENSIVE_SCHEME_CATALOG[scheme.value].lead, effect)
    if kind in SECRET_COACH_KINDS:
        return not a_try and call_strategy_yards(kind, effect.magnitude, state, side, scheme) > 0
    return _on_every(play, lambda one: (
        defense_coach_effect_yards(effect, state, one, rival, is_conversion=a_try)
        or (not a_try and snap_changes_of((), (effect,), one) != NO_SNAP_CHANGES)))


# -- one item with no card in mind ------------------------------------------------------------
# On the match's Depth Chart, perk chips, and coach chips nothing is about to be played, so an
# item counts when it would on some play in ``side``'s own hand, or with its call in force.


def hand_plays(state: FootballMatchState, side: FootballTeamSide) -> tuple[OffensivePlayAction, ...]:
    """The plays ``side`` could run now."""
    deck = state.team_a_offense_deck if side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
    held = tuple(OffensivePlayAction(card.card_id) for card in deck.hand
                 if card.card_id in OFFENSIVE_PLAY_CATALOG) if isinstance(deck, FootballDeckState) else ()
    return held or (FALLBACK_PLAY,)


def _call(state: FootballMatchState, side: FootballTeamSide) -> DefensiveSchemeAction | None:
    """``side``'s own call in force."""
    call = state.current_drive_defensive_scheme
    return call if has_ball(state, opponent(side)) and isinstance(call, DefensiveSchemeAction) else None


def perk_counts_now(
    state: FootballMatchState, side: FootballTeamSide, position: FootballPosition,
    kind: FootballPlayerPerkKind,
) -> bool:
    """One of ``side``'s own players' perks."""
    if PLAYER_PERKS[kind].offense:
        return any(offense_perk_counts(state, side, kind, play) for play in hand_plays(state, side)
                   if OFFENSIVE_PLAY_CATALOG[play.value].lead is position)
    call = _call(state, side)
    return (call is not None and DEFENSIVE_SCHEME_CATALOG[call.value].lead is position
            and defense_perk_counts(state, side, kind, call))


def head_coach_counts_now(
    state: FootballMatchState, side: FootballTeamSide, coach: FootballCoachProfile,
) -> bool:
    """One of ``side``'s own head coaches."""
    if coach.side is FootballCoachSide.OFFENSE:
        return any(offense_head_coach_counts(state, side, play) for play in hand_plays(state, side))
    call = _call(state, side)
    return call is not None and defense_head_coach_counts(state, side, call)


def coach_counts_now(
    state: FootballMatchState, side: FootballTeamSide, effect: FootballCoachUpgradeEffect,
) -> bool:
    """One of ``side``'s own assistant coaches. Kicks are always open to the team with the ball."""
    if effect.kind is K.SPECIAL_TEAMS:
        return has_ball(state, side)
    if any(offense_coach_counts(state, side, effect, play) for play in hand_plays(state, side)):
        return True
    call = _call(state, side)
    return call is not None and defense_coach_counts(state, side, effect, call)


def rival_head_coach_counts(
    state: FootballMatchState, rival: FootballTeamSide, coach: FootballCoachProfile,
    plays: Iterable[OffensivePlayAction] | None = None,
) -> bool:
    """A rival's public head coach, from what the other team knows: never the rival's hand or
    call. ``plays`` are the human's (their hand unless given)."""
    if coach.secret:
        raise ValueError("A rival's secret coach is never described.")
    if coach.side is FootballCoachSide.OFFENSE:
        return _on_every(None, lambda play: offense_head_coach_counts(state, rival, play))
    plays = hand_plays(state, opponent(rival)) if plays is None else plays
    return any(defense_head_coach_counts(state, rival, None, play) for play in plays)


__all__ = [
    "DEFENSE_COACH_KINDS", "OFFENSE_COACH_KINDS", "coach_counts_now", "defense_coach_counts",
    "defense_head_coach_counts", "defense_perk_counts", "has_ball", "hand_plays",
    "head_coach_counts_now", "offense_coach_counts", "offense_head_coach_counts", "offense_perk_counts",
    "perk_counts_now", "rival_head_coach_counts",
]
