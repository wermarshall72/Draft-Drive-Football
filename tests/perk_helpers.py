"""Builders for player-perk scenarios: rosters with chosen perks, scripted RNGs."""

from __future__ import annotations

import random
from dataclasses import replace

from src.engine.football import (
    FootballCardCopy,
    FootballDeckState,
    FootballMatchState,
    FootballPerkActivation,
)
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTeamSide,
    FootballTransferTier,
    OffensivePlayAction,
)
from src.engine.football_roster import FootballCoach, FootballPlayer, FootballRoster, FootballSpecialTeams
from src.engine.football_player_catalog import (
    DEFENSE_PERKS,
    DEFENSIVE_POSITIONS,
    OFFENSE_PERKS,
    OFFENSIVE_POSITIONS,
    PLAYER_BASE_POWER,
    PLAYER_BASE_STAMINA,
    PLAYER_BASE_VOLATILITY,
    PLAYER_PERKS,
    player_name,
)
from src.engine.football_estimates import calculate_match_play_estimate
from src.engine.football_simulator import FootballMatchSimulator

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
K = FootballPlayerPerkKind
# Perk math is checked on the old uniform 50 / 10% / 50% players, not the per-type stats.
NEUTRAL_STATS = {
    "power": PLAYER_BASE_POWER, "volatility": PLAYER_BASE_VOLATILITY,
    "stamina": PLAYER_BASE_STAMINA,
}
BASIC_PLAYS = ("outside_run_qb", "outside_run_wr", "inside_run_rb", "short_pass_wr", "deep_pass_ol", "deep_pass_qb")
BASIC_SCHEMES = ("stop_inside_run_dl", "stop_short_pass_lb", "stop_deep_pass_dl", "stop_outside_run_cb", "stop_outside_run_s", "stop_deep_pass_s")


def perk_places(*perks) -> dict[FootballPosition, tuple[FootballPlayerPerkKind, ...]]:
    """Who has which perk. ``perks`` holds kinds, given to QB, RB, WR, OL (offense) and DL,
    LB, CB, S (defense) in the order listed, or (position, kind, ...) for a chosen player."""
    places: dict[FootballPosition, tuple[FootballPlayerPerkKind, ...]] = {
        entry[0]: tuple(entry[1:]) for entry in perks if isinstance(entry, tuple)}
    for kind in (entry for entry in perks if not isinstance(entry, tuple)):
        side = OFFENSIVE_POSITIONS if PLAYER_PERKS[kind].offense else DEFENSIVE_POSITIONS
        places[next(position for position in side if position not in places)] = (kind,)
    return places


def roster(name: str, *perks) -> FootballRoster:
    """Players with the same neutral stats and no perk except those listed (``perk_places``).
    Two perks make a Very Rare Transfer."""
    places = perk_places(*perks)
    players = {}
    for position in FootballPosition:
        kinds = places.get(position, ())
        players[position] = FootballPlayer(
            player_name(position, kinds) if kinds else f"{name} {position.value}", position, perks=kinds,
            transfer=FootballTransferTier.VERY_RARE if len(kinds) == 2 else None, **NEUTRAL_STATS)
    return FootballRoster(name, players, FootballCoach(f"{name} Coach"), FootballSpecialTeams())


def every_player() -> list[FootballPlayer]:
    """Drafted players that together cover every perk (twice) and every position."""
    players = []
    for positions, perks in ((OFFENSIVE_POSITIONS, OFFENSE_PERKS), (DEFENSIVE_POSITIONS, DEFENSE_PERKS)):
        order = [position for position in FootballPosition if position in positions]
        for index, perk in enumerate(perks):
            for position in (order[index % 4], order[(index + 1) % 4]):
                players.append(FootballPlayer(
                    player_name(position, (perk.kind,)), position, perks=(perk.kind,), **NEUTRAL_STATS))
    return players


def deck(prefix: str, card_ids, hand: int) -> FootballDeckState:
    copies = tuple(FootballCardCopy(f"{prefix}:{index}:{card_id}", card_id)
                   for index, card_id in enumerate(card_ids))
    return FootballDeckState(copies, draw_pile=copies[hand:], hand=copies[:hand])


def full_decks(side_prefix: str) -> dict[str, FootballDeckState]:
    """Every basic play and scheme in hand, plus a second copy of each to draw."""
    return {
        "offense": deck(f"{side_prefix}:o", BASIC_PLAYS * 2, 6),
        "defense": deck(f"{side_prefix}:d", BASIC_SCHEMES * 2, 6),
    }


class ScriptedRNG(random.Random):
    """Queued results for the match RNG; defaults keep plays clean and kicks simple.

    ``random()`` defaults to 0.99 (a catch, no fumble, no block, no touchback),
    ``uniform()`` to the midpoint (expected yards), ``gauss()`` to its mean, and
    ``choice()`` to the first item.
    """

    def __init__(self, randoms=(), uniforms=(), gausses=(), choices=()):
        super().__init__(0)
        self.randoms = list(randoms)
        self.uniforms = list(uniforms)
        self.gausses = list(gausses)
        self.choices = list(choices)
        self.random_calls = 0

    def random(self) -> float:
        self.random_calls += 1
        return self.randoms.pop(0) if self.randoms else 0.99

    def uniform(self, low: float, high: float) -> float:
        return self.uniforms.pop(0) if self.uniforms else (low + high) / 2

    def gauss(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        return self.gausses.pop(0) if self.gausses else mu

    def choice(self, seq):
        index = self.choices.pop(0) if self.choices else 0
        return seq[index]


def match(
    a=(), b=(), *, a_decks=None, b_decks=None, **overrides,
) -> FootballMatchState:
    a_decks = a_decks or full_decks("a")
    b_decks = b_decks or full_decks("b")
    values = dict(
        team_a=roster("Home", *a),
        team_b=roster("Away", *b),
        random_seed=11,
        team_a_score=0,
        team_b_score=0,
        possession=A,
        down=1,
        yards_to_go=10.0,
        offense_field_position=40.0,
        game_clock_seconds=800,
        period=1,
        awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
        team_a_offense_deck=a_decks["offense"],
        team_a_defense_deck=a_decks["defense"],
        team_b_offense_deck=b_decks["offense"],
        team_b_defense_deck=b_decks["defense"],
    )
    values.update(overrides)
    return FootballMatchState(**values)


def simulator(a=(), b=(), *, scheme: DefensiveSchemeAction | str | None = "stop_inside_run_dl",
              offense: FootballTeamSide = A, **overrides) -> FootballMatchSimulator:
    """A simulator whose drive has started with ``scheme`` (unless None)."""
    sim = FootballMatchSimulator(match(a, b, possession=offense, **overrides))
    sim.rng = ScriptedRNG()
    if scheme is not None:
        scheme = DefensiveSchemeAction(scheme)
        ensure_in_hand(sim, B if offense is A else A, scheme.value, offensive=False)
        sim.select_defensive_scheme(scheme)
    return sim


def ensure_in_hand(sim: FootballMatchSimulator, side: FootballTeamSide, card_id: str,
                   *, offensive: bool = True) -> None:
    """Move a copy of ``card_id`` into the hand from the draw or discard pile if needed
    (a new copy when the deck has none)."""
    field = f"{side.value}_{'offense' if offensive else 'defense'}_deck"
    current = getattr(sim.state, field)
    if any(card.card_id == card_id for card in current.hand):
        return
    for zone in ("draw_pile", "discard_pile"):
        card = next((card for card in getattr(current, zone) if card.card_id == card_id), None)
        if card is not None:
            sim.state = replace(sim.state, **{field: replace(
                current,
                hand=current.hand + (card,),
                **{zone: tuple(other for other in getattr(current, zone) if other != card)},
            )})
            return
    new = FootballCardCopy(f"extra:{field}:{len(current.owned)}:{card_id}", card_id)
    sim.state = replace(sim.state, **{field: replace(
        current, owned=current.owned + (new,), hand=current.hand + (new,))})


def snap(sim: FootballMatchSimulator, play: str, *, yards: float | None = None,
         randoms=(), choices=()) -> FootballMatchState:
    """Resolve one play with exact pre-cap yards (when given) and queued rolls. A roll
    may be named: "turnover", "loss", or "incomplete" (``result_roll``)."""
    action = OffensivePlayAction(play)
    ensure_in_hand(sim, sim.state.possession, play)
    estimate = calculate_match_play_estimate(sim.state, action)
    uniforms = [] if yards is None else [yards - estimate.yards_on_success]
    rolls = [result_roll(sim, play, roll) if isinstance(roll, str) else roll for roll in randoms]
    sim.rng = ScriptedRNG(randoms=rolls, uniforms=uniforms, choices=choices)
    return sim.resolve_offensive_play(action)


def act(kind: FootballPlayerPerkKind, team: FootballTeamSide, value: float = 1.0,
        position: FootballPosition | None = None) -> FootballPerkActivation:
    """An activation as a snap records it (the RB's or the LB's perk unless told)."""
    lead = FootballPosition.RB if PLAYER_PERKS[kind].offense else FootballPosition.LINEBACKERS
    return FootballPerkActivation(kind, team, position or lead, value)


def fired(state_or_event, kind: FootballPlayerPerkKind,
          team: FootballTeamSide | None = None) -> list[FootballPerkActivation]:
    event = state_or_event.match_events[-1] if isinstance(state_or_event, FootballMatchState) else state_or_event
    return [
        activation for activation in event.perk_activations
        if activation.kind is kind and (team is None or activation.team is team)
    ]


def last_play(state: FootballMatchState):
    return next(event for event in reversed(state.match_events) if event.play_result is not None)


def with_hand(sim: FootballMatchSimulator, side: FootballTeamSide, card_ids, *, offensive=True):
    """Replace one hand (keeping zones consistent) with fresh copies of ``card_ids``."""
    field = f"{side.value}_{'offense' if offensive else 'defense'}_deck"
    current = getattr(sim.state, field)
    extra = tuple(FootballCardCopy(f"extra:{field}:{index}:{card_id}", card_id)
                  for index, card_id in enumerate(card_ids))
    new = FootballDeckState(
        current.owned + extra,
        draw_pile=current.draw_pile + current.hand,
        hand=extra,
        discard_pile=current.discard_pile,
    )
    sim.state = replace(sim.state, **{field: new})
    return new


def result_roll(sim: FootballMatchSimulator, play: str, kind: str) -> float:
    """A snap roll in the middle of ``kind``'s band ("turnover", "loss", or
    "incomplete") of the live estimate; ``roll_snap`` reads one roll in that order."""
    estimate = calculate_match_play_estimate(sim.state, OffensivePlayAction(play))
    low = 0.0
    for name, chance in (("turnover", estimate.turnover_probability),
                         ("loss", estimate.loss_probability),
                         ("incomplete", estimate.incomplete_probability)):
        if name == kind:
            assert chance > 0.0, (play, kind)
            return low + chance / 2
        low += chance
    raise ValueError(kind)
