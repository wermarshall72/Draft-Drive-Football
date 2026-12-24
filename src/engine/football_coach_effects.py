"""The situational coaches (plan steps 22F and 22K), read from public match facts.

Halftime Adjustments (power), and Go-For-It Coach, Multiple Looks, Balanced Attack,
Keep the Chains, Small Playbook, and Identity Offense / Defense (yards) depend only
on the score, the down, this drive's history, the owned decks, and the owned
coaches, never on the defense's call, so the same numbers go into the blind estimate
(YDS LIVE and every AI offensive choice) and resolution
(``football_estimates.calculate_match_play_estimate``). Plan step 29's strategy coaches
work the same way: yards in ``strategy_yards``, Big Play, losses, and incompletions in
``snap_changes``, Star Treatment's power in ``main_lead_power``, and Run It Back in
``football_fatigue``. Two of them, Film Loop and Disguise, look back at the defense's
own secret calls: ``secret_strategy_yards`` is only for the real play. Go-For-It's free 4th-down
snap is in ``football_fatigue``; Next Man Up / Deep Rotation's power floor in
``football_rules.coach_power_floor``. All of that is rebuilt from match events. War
Chest, Win Streak, and Coach of the Year (``match_start_power``) are worked out once,
when the match is created, and saved with it (``team_a_coach_power``).
"""

from __future__ import annotations

from dataclasses import dataclass

from src.engine.football import FootballDeckState, FootballMatchState
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    PASS_FAMILIES,
    RUN_FAMILIES,
    DefensiveSchemeAction,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPosition,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_rules import (
    HAND_COUNT_START,
    IDENTITY_MIN_COPIES,
    MAIN_LEAD_MIN_CARDS,
    MAX_ALLOWED_FIRST_DOWN_YARDS,
    MAX_CALL_STREAK_YARDS,
    MAX_CALL_VARIETY_YARDS,
    MAX_COACH_OF_THE_YEAR_POWER,
    MAX_FAMILY_VARIETY_YARDS,
    MAX_FIRST_DOWN_YARDS,
    MAX_HAND_COUNT_YARDS,
    MAX_RUN_STREAK_YARDS,
    MAX_WAR_CHEST_POWER,
    MAX_WIN_STREAK_POWER,
    SMALL_PLAYBOOK_MAX_CARDS,
    WAR_CHEST_AP_STEP,
    coach_upgrade_magnitude,
)

K = FootballCoachUpgradeKind
# The coaches whose worth would tell the offense about the defense's past calls.
SECRET_COACH_KINDS = frozenset((K.SAME_CALL_STREAK_YARDS, K.CALL_VARIETY_YARDS))


def coach_upgrades(state: FootballMatchState, side: FootballTeamSide) -> tuple[FootballCoachUpgradeEffect, ...]:
    """``side``'s assistant coaches."""
    return state.team_a_coach_upgrades if side is FootballTeamSide.TEAM_A else state.team_b_coach_upgrades


def _other(side: FootballTeamSide) -> FootballTeamSide:
    return FootballTeamSide.TEAM_B if side is FootballTeamSide.TEAM_A else FootballTeamSide.TEAM_A


def halftime_margin(state: FootballMatchState, side: FootballTeamSide) -> int | None:
    """``side``'s score minus the rival's when the 1st half ended (the first event
    whose snapshot is in period 2 or later), or None while the 1st half goes on."""
    for event in state.match_events:
        if event.period >= 2:
            own, other = event.team_a_score, event.team_b_score
            return own - other if side is FootballTeamSide.TEAM_A else other - own
    return None


def halftime_power(state: FootballMatchState, side: FootballTeamSide) -> float:
    """Halftime Adjustments: flat power for each of ``side``'s players, from the 2nd
    half on (overtime included) when ``side`` trailed as the 1st half ended. It is
    set then and stays on whatever the score does later."""
    bonus = coach_upgrade_magnitude(coach_upgrades(state, side), K.HALFTIME_TRAILING_POWER)
    if not bonus or state.period < 2:
        return 0.0
    margin = halftime_margin(state, side)
    return bonus if margin is not None and margin < 0 else 0.0


def start_power(
    effect: FootballCoachUpgradeEffect, *, saved_ap: int, win_streak: int, coaches: int,
) -> float:
    """What one War Chest, Win Streak, or Coach of the Year is worth to each player of a
    match created now; 0 for every other coach. ``coaches`` counts the owned coaches,
    this one included."""
    if effect.kind is K.SAVED_AP_POWER:
        return min(MAX_WAR_CHEST_POWER, effect.magnitude * (saved_ap // WAR_CHEST_AP_STEP))
    if effect.kind is K.WIN_STREAK_POWER:
        return min(MAX_WIN_STREAK_POWER, effect.magnitude * win_streak)
    if effect.kind is K.OTHER_COACHES_POWER:
        return min(MAX_COACH_OF_THE_YEAR_POWER, effect.magnitude * max(0, coaches - 1))
    return 0.0


def match_start_power(
    upgrades: tuple[FootballCoachUpgradeEffect, ...], *, saved_ap: int, win_streak: int = 0,
) -> float:
    """The flat power a team's coaches fix at match creation, for all 8 players."""
    return float(sum(
        start_power(effect, saved_ap=saved_ap, win_streak=win_streak, coaches=len(upgrades))
        for effect in upgrades
    ))


def coach_flat_power(state: FootballMatchState, side: FootballTeamSide) -> float:
    """All of ``side``'s flat coach power on this snap (added before energy)."""
    fixed = state.team_a_coach_power if side is FootballTeamSide.TEAM_A else state.team_b_coach_power
    return fixed + halftime_power(state, side)


def owned_family_kinds(cards, catalog) -> tuple[int, int]:
    """(run, pass) copies among owned ``cards`` from ``catalog`` (plays by
    their family, defense calls by the family they stop); others don't count."""
    runs = passes = 0
    for card in cards:
        definition = catalog.get(card.card_id)
        if definition is None:
            continue
        if definition.family in RUN_FAMILIES:
            runs += 1
        elif definition.family in PASS_FAMILIES:
            passes += 1
    return runs, passes


def identity_kinds(state: FootballMatchState, side: FootballTeamSide, *, offense: bool) -> tuple[bool, bool]:
    """(runs on, passes on) of ``side``'s Identity Offense (its offensive deck) or
    Identity Defense (its defense calls): 6 or more owned copies of that kind."""
    if offense:
        deck = state.team_a_offense_deck if side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
        runs, passes = owned_family_kinds(deck.owned if deck else (), OFFENSIVE_PLAY_CATALOG)
    else:
        deck = state.team_a_defense_deck if side is FootballTeamSide.TEAM_A else state.team_b_defense_deck
        runs, passes = owned_family_kinds(deck.owned if deck else (), DEFENSIVE_SCHEME_CATALOG)
    return runs >= IDENTITY_MIN_COPIES, passes >= IDENTITY_MIN_COPIES


def drive_families_run(state: FootballMatchState, side: FootballTeamSide) -> int:
    """Different play families ``side``'s offense has run this drive (no tries,
    no Challenge-overturned snaps; halftime ends a drive)."""
    from src.engine.football_perk_context import perk_history

    return len({snap.family for snap in perk_history(state).drive_snaps(side)})


def switches_kind(state: FootballMatchState, side: FootballTeamSide, is_run: bool) -> bool:
    """Whether a run (or pass) now follows the other kind on ``side``'s drive (Balanced
    Attack); the first play of a drive follows nothing."""
    from src.engine.football_perk_context import perk_history

    snaps = perk_history(state).drive_snaps(side)
    return bool(snaps) and (snaps[-1].family in RUN_FAMILIES) is not is_run


def drive_first_downs(state: FootballMatchState, side: FootballTeamSide) -> int:
    """First downs ``side`` has earned so far this drive (Keep the Chains)."""
    from src.engine.football_perk_context import perk_history

    return sum(1 for snap in perk_history(state).drive_snaps(side) if snap.first_down)


def coach_play_yards(
    state: FootballMatchState,
    play: OffensivePlayAction,
    offense_side: FootballTeamSide,
    *,
    is_conversion: bool = False,
) -> float:
    """Both teams' situational coach-upgrade yards on ``offense_side``'s ``play``:
    Go-For-It Coach (4th down, not a try), Multiple Looks, Balanced Attack, Keep the
    Chains, Small Playbook, Identity Offense (all for the offense), and Identity
    Defense (against it). Added with the perks'
    yards, before the coach family multiplier and the -5 to 25 cap."""
    offense = coach_upgrades(state, offense_side)
    defense = coach_upgrades(state, _other(offense_side))
    family = OFFENSIVE_PLAY_CATALOG[play.value].family
    is_run = family in RUN_FAMILIES
    yards = 0.0
    fourth = coach_upgrade_magnitude(offense, K.FOURTH_DOWN_PLAY)
    if fourth and not is_conversion and state.down == 4:
        yards += fourth
    variety = coach_upgrade_magnitude(offense, K.FAMILY_VARIETY_YARDS)
    if variety:
        yards += min(MAX_FAMILY_VARIETY_YARDS, variety * drive_families_run(state, offense_side))
    switch = coach_upgrade_magnitude(offense, K.FAMILY_SWITCH_YARDS)
    if switch and switches_kind(state, offense_side, is_run):
        yards += switch
    chains = coach_upgrade_magnitude(offense, K.DRIVE_FIRST_DOWN_YARDS)
    if chains:
        yards += min(MAX_FIRST_DOWN_YARDS, chains * drive_first_downs(state, offense_side))
    small = coach_upgrade_magnitude(offense, K.SMALL_PLAYBOOK_YARDS)
    if small:
        deck = state.team_a_offense_deck if offense_side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
        if deck is not None and len(deck.owned) <= SMALL_PLAYBOOK_MAX_CARDS:
            yards += small
    identity = coach_upgrade_magnitude(offense, K.OFFENSIVE_IDENTITY_YARDS)
    if identity:
        runs, passes = identity_kinds(state, offense_side, offense=True)
        if runs if is_run else passes:
            yards += identity
    stop = coach_upgrade_magnitude(defense, K.DEFENSIVE_IDENTITY_YARDS)
    if stop:
        runs, passes = identity_kinds(state, _other(offense_side), offense=False)
        if runs if is_run else passes:
            yards -= stop
    if not is_conversion:
        yards += strategy_yards(state, play, offense_side)
    return yards


# -- plan step 29, part 2 ----------------------------------------------------------------


def _offense_deck(state: FootballMatchState, side: FootballTeamSide) -> FootballDeckState | None:
    deck = state.team_a_offense_deck if side is FootballTeamSide.TEAM_A else state.team_b_offense_deck
    return deck if isinstance(deck, FootballDeckState) else None


def _hand_count(state: FootballMatchState, side: FootballTeamSide) -> int:
    """The cards in ``side``'s offense hand, the one about to be played included. Both teams
    know it (the rival's hand shows face down)."""
    deck = _offense_deck(state, side)
    return len(deck.hand) if deck is not None else HAND_COUNT_START


def offense_strategy_yards(
    kind: FootballCoachUpgradeKind, magnitude: float, state: FootballMatchState,
    play: OffensivePlayAction, side: FootballTeamSide,
) -> float:
    """What one of the offense's strategy coaches adds to ``play`` as things stand now."""
    from src.engine.football_perk_context import perk_history

    definition = OFFENSIVE_PLAY_CATALOG[play.value]
    is_run = definition.family in RUN_FAMILIES
    if kind is K.RUN_STREAK_YARDS:
        if not is_run:
            return 0.0
        ran = [snap.family in RUN_FAMILIES for snap in perk_history(state).drive_snaps(side)]
        streak = next((index for index, run in enumerate(reversed(ran)) if not run), len(ran))
        return min(MAX_RUN_STREAK_YARDS, magnitude * streak)
    if kind is K.AFTER_COMPLETION_YARDS:
        snaps = perk_history(state).drive_snaps(side)
        completed = bool(snaps) and snaps[-1].family in PASS_FAMILIES and not (
            snaps[-1].incomplete or snaps[-1].turnover or snaps[-1].yards < 0)  # under 0: a sack
        return magnitude if completed and not is_run else 0.0
    if kind is K.HAND_COUNT_YARDS:
        extra = max(0, _hand_count(state, side) - HAND_COUNT_START)
        return min(MAX_HAND_COUNT_YARDS, magnitude * extra)
    if kind is K.TAKEAWAY_DRIVE_YARDS:
        return magnitude if perk_history(state).takeaway_drive is side else 0.0
    return 0.0


def defense_strategy_yards(
    kind: FootballCoachUpgradeKind, magnitude: float, state: FootballMatchState,
    play: OffensivePlayAction, offense_side: FootballTeamSide,
) -> float:
    """What one of the defense's strategy coaches takes from ``offense_side``'s ``play``,
    whatever the call. All of it is known to both teams."""
    if kind is K.SHORT_HAND_YARDS:
        return magnitude * max(0, HAND_COUNT_START - _hand_count(state, offense_side))
    if kind is K.TIRED_LEAD_YARDS:
        from src.engine.football_fatigue import is_tired, team_energy

        lead = OFFENSIVE_PLAY_CATALOG[play.value].lead
        return magnitude if is_tired(team_energy(state, offense_side)[lead]) else 0.0
    if kind is K.ALLOWED_FIRST_DOWN_YARDS:
        return min(MAX_ALLOWED_FIRST_DOWN_YARDS, magnitude * drive_first_downs(state, offense_side))
    return 0.0


def strategy_yards(
    state: FootballMatchState, play: OffensivePlayAction, offense_side: FootballTeamSide,
) -> float:
    """Both teams' strategy coaches' yards on ``play``, without the two secret ones."""
    return sum(
        offense_strategy_yards(effect.kind, effect.magnitude, state, play, offense_side)
        for effect in coach_upgrades(state, offense_side)
    ) - sum(
        defense_strategy_yards(effect.kind, effect.magnitude, state, play, offense_side)
        for effect in coach_upgrades(state, _other(offense_side))
    )


def call_strategy_yards(
    kind: FootballCoachUpgradeKind, magnitude: float, state: FootballMatchState,
    side: FootballTeamSide, scheme: DefensiveSchemeAction,
) -> float:
    """What ``side``'s Film Loop or Disguise takes from every rival play into ``scheme``."""
    from src.engine.football_perk_context import perk_history

    if kind not in SECRET_COACH_KINDS:
        return 0.0
    past = perk_history(state).past_calls(side)
    if kind is K.CALL_VARIETY_YARDS:
        return min(MAX_CALL_VARIETY_YARDS, magnitude * len(set(past)))
    stopped = DEFENSIVE_SCHEME_FAMILIES[scheme]
    streak = next((index for index, call in enumerate(reversed(past)) if call is not stopped), len(past))
    return min(MAX_CALL_STREAK_YARDS, magnitude * streak)


def secret_strategy_yards(
    state: FootballMatchState, side: FootballTeamSide, scheme: DefensiveSchemeAction,
) -> float:
    """Film Loop and Disguise together. SECRET from the offense, like the Same Call head
    coach: only the real play and the defense's own side may use it."""
    return sum(
        call_strategy_yards(effect.kind, effect.magnitude, state, side, scheme)
        for effect in coach_upgrades(state, side)
    )


@dataclass(frozen=True)
class FootballSnapChanges:
    """What both teams' coaches change about a snap's chances: more Big Play for the lead of
    the play and of the call, and added chances of a loss and an incompletion."""

    offense_big_play: float = 0.0
    defense_big_play: float = 0.0
    loss: float = 0.0
    incomplete: float = 0.0


NO_SNAP_CHANGES = FootballSnapChanges()


def big_play_bonus(
    upgrades: tuple[FootballCoachUpgradeEffect, ...], is_run: bool, *, offense: bool,
) -> float:
    """The Big Play Open Field or Bombs Away (Run Blitz or Pass Rush) adds to the lead of
    each of the team's runs or passes (of its call, on rival runs or passes)."""
    kinds = (K.RUN_BIG_PLAY, K.PASS_BIG_PLAY) if offense else (K.RIVAL_RUN_BIG_PLAY, K.RIVAL_PASS_BIG_PLAY)
    return coach_upgrade_magnitude(upgrades, kinds[0 if is_run else 1])


def snap_changes(
    state: FootballMatchState, play: OffensivePlayAction, offense_side: FootballTeamSide,
    *, is_conversion: bool = False,
) -> FootballSnapChanges:
    """Open Field, Bombs Away, Run Stuffers, Pass Blanket, Run Blitz, and Pass Rush on
    ``play``. The same whatever the call and whoever leads it, so both teams know them."""
    offense, defense = coach_upgrades(state, offense_side), coach_upgrades(state, _other(offense_side))
    if is_conversion or not (offense or defense):
        return NO_SNAP_CHANGES
    is_run = OFFENSIVE_PLAY_CATALOG[play.value].family in RUN_FAMILIES
    return FootballSnapChanges(
        big_play_bonus(offense, is_run, offense=True),
        big_play_bonus(defense, is_run, offense=False),
        coach_upgrade_magnitude(defense, K.RIVAL_RUN_LOSS) if is_run else 0.0,
        0.0 if is_run else coach_upgrade_magnitude(defense, K.RIVAL_PASS_INCOMPLETE),
    )


def main_leads(cards) -> frozenset[FootballPosition]:
    """The offensive players who lead enough of ``cards`` for Star Treatment."""
    counts: dict[FootballPosition, int] = {}
    for card in cards:
        definition = OFFENSIVE_PLAY_CATALOG.get(card.card_id)
        if definition is not None:
            counts[definition.lead] = counts.get(definition.lead, 0) + 1
    return frozenset(lead for lead, count in counts.items() if count >= MAIN_LEAD_MIN_CARDS)


def main_lead_power(
    state: FootballMatchState, side: FootballTeamSide, position: FootballPosition,
) -> float:
    """Star Treatment: flat power for a player who leads five or more owned offense cards."""
    bonus = coach_upgrade_magnitude(coach_upgrades(state, side), K.MAIN_LEAD_POWER)
    deck = _offense_deck(state, side) if bonus else None
    return bonus if deck is not None and position in main_leads(deck.owned) else 0.0
