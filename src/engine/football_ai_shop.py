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
from dataclasses import dataclass
from math import comb

from src.engine.football import FootballCardCopy
from src.engine.football_enums import (
    FOOTBALL_PLAY_MATCHUPS,
    FOOTBALL_SCHEME_MATCHUPS,
    FootballBonusCardAction,
    FootballCardFamily,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPosition,
    FootballTransferTier,
    PASS_FAMILIES,
)
from src.engine.football_roster import FootballRoster
from src.engine.football_ai_draft import draft_roster, with_power_bonus
from src.engine.football_ai_settings import difficulty_power_offset, FootballAIDifficulty
from src.engine.football_ai_teams import ai_team
from src.engine.football_coaches import coaches_for_assignment
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    BONUS_CARD_TEAM_BARS,
    ENERGY_BONUS_ACTIONS,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    FootballPlayDefinition,
)
from src.engine.football_player_catalog import (
    OFFENSIVE_POSITIONS,
    player_contribution_modifier,
)
from src.engine.football_playoffs import (
    FINAL_GAME_NUMBER,
    PLAYOFF_POWER_STEP,
    playoff_round_for_game,
)
from src.engine.football_shop import FootballShop
from src.engine.football_shop_models import (
    FootballShopCard,
    FootballShopSection,
    FootballUpgrade,
    FootballUpgradeDuration,
    FootballUpgradeStat,
    MIN_PLAYBOOK_DECK_SIZE,
)
from src.engine.football_fatigue import (
    AVERAGE_DRIVE_SNAPS,
    FULL_BARS,
    MIN_BARS,
    average_drive_bars,
    average_drive_power,
    restored_drive_power,
)
from src.engine.football_estimates import calculate_play_estimate
from src.engine.football_rules import (
    coach_power_multiplier,
    coach_stamina_bonus,
    effective_player_stamina,
    POWER_YARDAGE_MULTIPLIER,
)

# Saved with the run (save format 9): which rival builder made this run's rivals.
RIVAL_BUILDER_VERSION = 1

# -- the value model (docs/ai-shopping-proposal.md §2) ------------------------
SNAPS_PER_GAME = 42  # offensive snaps per team per game
TURNOVER_YARDS = 25.0
DEFENSE_WEIGHT = 0.6  # a call lasts a drive and stops only one family
OFFENSE_HAND = 3
DEFENSE_HAND = 2
# Hard values stamina by how much power it protects over an average drive
# (``football_fatigue.average_drive_power``), measured over this much stamina.
STAMINA_VALUE_STEP = 0.10
NAMED_CARD_YARDS_WEIGHT = 0.75  # a named card's base-yard edge over its family's first card
# Stat weights in power per unit: (power, stamina per 1.0, volatility per 1.0).
# Easy and Standard use the draft's overall score; Hard the simulator's real
# effect (stamina by the power it protects, volatility only lightly).
SCORE_STAT_WEIGHTS = (1.0, 40.0, 100.0)
HARD_STAT_WEIGHTS = (1.0, None, 10.0)
VERY_RARE_PERK_POWER = 3.0
RARE_FROM_BASIC_PERK_POWER = 2.0
FUTURE_AP_VALUE_PER_SHOP = 10.0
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
# (``football_fatigue.restored_drive_power``). A bonus card is played at an
# arbitrary point of a drive, when each player is as far down as the average
# drive's midpoint (``average_drive_bars``); the AI holds an energy card until its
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
    (FootballShopSection.COACH_UPGRADES, 1): 25.0,
    (FootballShopSection.COACH_UPGRADES, 2): 15.0,
    (FootballShopSection.PLAYER_UPGRADES, 4): 6.0,
    (FootballShopSection.PLAYS_SCHEMES, 5): 3.0,
    (FootballShopSection.PLAYS_SCHEMES, 6): 2.0,
}
UNLOCK_SHOP_CAP = 6
NEXT_DAY_MIN_AP = 4

_D = FootballAIDifficulty
BUY_THRESHOLD = {_D.EASY: 0.0, _D.STANDARD: 4.0, _D.HARD: 3.0}  # value per AP
HORIZON_CAP = {_D.EASY: 3, _D.STANDARD: 5, _D.HARD: 8}
NEXT_DAYS_PER_VISIT = {_D.EASY: 0, _D.STANDARD: 1, _D.HARD: 2}
EASY_RANDOM_PICK_CHANCE = 0.40
EASY_STOP_CHANCE = 0.30
EASY_NOISE = (0.5, 1.5)
STANDARD_NOISE = (0.85, 1.15)

_K = FootballCoachUpgradeKind
_FAMILIES = tuple(FootballCardFamily)
_REPRESENTATIVE_PLAY = {}
for _definition in OFFENSIVE_PLAY_CATALOG.values():
    _REPRESENTATIVE_PLAY.setdefault(_definition.family, _definition.action)
_REPRESENTATIVE_SCHEME = {}
for _definition in DEFENSIVE_SCHEME_CATALOG.values():
    _REPRESENTATIVE_SCHEME.setdefault(_definition.family, _definition.action)
REFERENCE_SEED = 424242
# A fixed Standard draft every rival scores its cards against.
REFERENCE_ROSTER = draft_roster(random.Random(REFERENCE_SEED), "Reference")


def stable_seed(*parts: object) -> int:
    """A 64-bit seed from ``parts`` that is the same in every process (unlike
    Python's salted ``hash`` of a string)."""
    text = "|".join(str(part) for part in parts)
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")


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
    wasted_ap: int = 0
    next_days: int = 0
    unlocks: int = 0
    removals: int = 0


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
    if isinstance(ai_seed, bool) or not isinstance(ai_seed, int):
        raise ValueError("The AI seed must be an integer.")
    if isinstance(game_number, bool) or not isinstance(game_number, int) or not (
        1 <= game_number <= FINAL_GAME_NUMBER
    ):
        raise ValueError("The rival's week must be 1 to 13.")
    if not isinstance(difficulty, FootballAIDifficulty):
        raise ValueError("Difficulty must be a FootballAIDifficulty.")
    team = ai_team(team_id)
    roster = draft_roster(random.Random(stable_seed(ai_seed, team_id, "draft")), team.name)
    shop = FootballShop(
        roster,
        rng=random.Random(stable_seed(ai_seed, team_id, "shop")),
        game_number=1,
        deck_owner=f"ai:{team_id}",
    )
    policy = FootballAIShopPolicy(
        difficulty, random.Random(stable_seed(ai_seed, team_id, "policy", difficulty.value))
    )
    shops = game_number - 1
    for week in range(1, shops + 1):
        if week > 1:
            shop.complete_match()
            shop.open_next_visit(week)
        policy.shop_visit(shop)
    if shops:
        shop.complete_match()  # its last pretend game: temporaries expire
    playoff_round = playoff_round_for_game(game_number)
    bonus = difficulty_power_offset(difficulty, game_number) + (
        PLAYOFF_POWER_STEP * playoff_round.value if playoff_round is not None else 0.0
    )
    return FootballRivalTeam(
        team_id=team_id,
        roster=with_power_bonus(shop.roster, bonus),
        offensive_deck=shop.offensive_deck,
        defensive_deck=shop.defensive_deck,
        coach_upgrades=tuple(
            card.coach_upgrade_effect for card in shop.state.owned_coach_upgrades
            if card.coach_upgrade_effect is not None
        ),
        purchases=tuple(policy.purchases),
        shops=shops,
        wasted_ap=policy.wasted_ap,
        next_days=policy.next_days,
        unlocks=policy.unlocks,
        removals=policy.removals,
    )


def _snap_value(estimate) -> float:
    turnover = estimate.turnover_probability * (
        1.0 - estimate.incomplete_probability if estimate.family in PASS_FAMILIES else 1.0
    )
    return estimate.expected_yards - TURNOVER_YARDS * turnover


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


# ``_family_values`` results by the repr of (roster, coach upgrades): a rival's
# roster is often unchanged between shop days, and each week's rebuild replays the
# same earlier shops. The values depend on nothing else.
_FAMILY_VALUES: dict[str, tuple[dict, dict]] = {}
_FAMILY_VALUES_SIZE = 512


def _family_values(
    roster: FootballRoster, upgrades: tuple[FootballCoachUpgradeEffect, ...],
) -> tuple[dict, dict]:
    """Each family's offensive play value and defense-call value for ``roster``
    (yards per snap against the reference team, averaged over the other side's
    six families)."""
    key = repr((roster, upgrades))
    cached = _FAMILY_VALUES.get(key)
    if cached is not None:
        return cached
    offense = {}
    for family in _FAMILIES:
        offense[family] = sum(
            _snap_value(calculate_play_estimate(
                roster, REFERENCE_ROSTER, _REPRESENTATIVE_PLAY[family],
                _REPRESENTATIVE_SCHEME[other], offense_coach_upgrades=upgrades,
            ))
            for other in _FAMILIES
        ) / len(_FAMILIES)
    scheme_value = {
        family: -sum(
            _snap_value(calculate_play_estimate(
                REFERENCE_ROSTER, roster, _REPRESENTATIVE_PLAY[other],
                _REPRESENTATIVE_SCHEME[family], defense_coach_upgrades=upgrades,
            ))
            for other in _FAMILIES
        ) / len(_FAMILIES)
        for family in _FAMILIES
    }
    if len(_FAMILY_VALUES) >= _FAMILY_VALUES_SIZE:
        del _FAMILY_VALUES[next(iter(_FAMILY_VALUES))]
    _FAMILY_VALUES[key] = (offense, scheme_value)
    return offense, scheme_value


class _TeamValues:
    """The linear value model for one shop's team (yards per game)."""

    def __init__(self, shop: FootballShop, difficulty: FootballAIDifficulty) -> None:
        self.shop = shop
        self.difficulty = difficulty
        self.rescore()

    # Card values come from play estimates; they are refreshed at the start of
    # each shop day and after a Transfer or coach upgrade (lazy re-scoring).
    def rescore(self) -> None:
        self.roster = self.shop.match_roster()
        offense, scheme_value = _family_values(self.roster, self.coach_effects())
        self.play_value = {
            definition.card_id: offense[definition.family] + NAMED_CARD_YARDS_WEIGHT * (
                definition.base_yards
                - OFFENSIVE_PLAY_CATALOG[_REPRESENTATIVE_PLAY[definition.family].value].base_yards
            )
            for definition in OFFENSIVE_PLAY_CATALOG.values()
        }
        self.scheme_value = dict(scheme_value)
        self._usage: Counter | None = None

    def after_purchase(self) -> None:
        self.roster = self.shop.match_roster()
        self._usage = None

    def coach_effects(self) -> tuple[FootballCoachUpgradeEffect, ...]:
        return tuple(
            card.coach_upgrade_effect for card in self.shop.state.owned_coach_upgrades
            if card.coach_upgrade_effect is not None
        )

    # -- decks ------------------------------------------------------------------
    def offense_values(self, deck: tuple[FootballCardCopy, ...] | None = None) -> list[float]:
        deck = self.shop.offensive_deck if deck is None else deck
        return [self.play_value[c.card_id] for c in deck if c.card_id in OFFENSIVE_PLAY_CATALOG]

    def defense_values(self, deck: tuple[FootballCardCopy, ...] | None = None) -> list[float]:
        deck = self.shop.defensive_deck if deck is None else deck
        return [self.scheme_value[DEFENSIVE_SCHEME_CATALOG[c.card_id].family] for c in deck]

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
        """Per position: share of own deck families it plays in x its modifiers."""
        if self._usage is not None:
            return self._usage
        roster = self.roster
        offense_coach, defense_coach = coaches_for_assignment(roster.coach_assignment)
        upgrades = self.coach_effects()
        weights: Counter = Counter()
        for offense, definitions in (
            (True, [OFFENSIVE_PLAY_CATALOG[c.card_id] for c in self.shop.offensive_deck
                    if c.card_id in OFFENSIVE_PLAY_CATALOG]),
            (False, [DEFENSIVE_SCHEME_CATALOG[c.card_id] for c in self.shop.defensive_deck]),
        ):
            coach = offense_coach if offense else defense_coach
            multiplier = coach_power_multiplier(upgrades, offense=offense) * (
                1.0 if offense else DEFENSE_WEIGHT
            )
            counts = Counter(definition.family for definition in definitions)
            total = sum(counts.values()) or 1
            for family, count in counts.items():
                matchups = FOOTBALL_PLAY_MATCHUPS if offense else FOOTBALL_SCHEME_MATCHUPS
                players = tuple(roster.players[position] for position in matchups[family][0])
                for player in players:
                    modifier = player_contribution_modifier(
                        player, players,
                        coach.position_modifiers[player.position] if coach is not None else 0.0,
                    )
                    weights[player.position] += count / total * modifier * multiplier
        self._usage = weights
        return weights

    def power_equivalent(self, position: FootballPosition, power: float,
                         stamina: float, volatility: float) -> float:
        weights = HARD_STAT_WEIGHTS if self.difficulty is _D.HARD else SCORE_STAT_WEIGHTS
        stamina_weight = weights[1]
        if stamina_weight is None:
            stamina_weight = self.stamina_power_per_point(position)
        return weights[0] * power + stamina_weight * stamina + weights[2] * volatility

    def stamina_power_per_point(self, position: FootballPosition) -> float:
        """Power one full point of stamina is worth to this player (Hard's weight).

        From the energy model: the average power the player keeps over a typical
        drive (``average_drive_power``) at their effective stamina and
        ``STAMINA_VALUE_STEP`` more, scaled to a full point of stamina.
        """
        player = self.roster.players[position]
        stamina = effective_player_stamina(
            player,
            coach_stamina_bonus(self.coach_effects(), offense=position in OFFENSIVE_POSITIONS),
        )
        higher = min(1.0, stamina + STAMINA_VALUE_STEP)
        if higher <= stamina:
            return 0.0
        gain = average_drive_power(higher) - average_drive_power(stamina)
        return player.power * gain / (higher - stamina)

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
            deltas = (0.0, 0.0, min(upgrade.amount, player.volatility))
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
            if value is None:
                return None
            if card.coach_upgrade_effect.kind is _K.FUTURE_SHOP_AP:
                return value
            return value * horizon
        if card.football_card is not None:
            base = self.deck_value()
            if isinstance(card.football_card, FootballPlayDefinition):
                offense = self.offense_values() + [self.play_value[card.football_card.card_id]]
                return (self.deck_value(offense=offense) - base) * horizon
            defense = self.defense_values() + [self.scheme_value[card.football_card.family]]
            return (self.deck_value(defense=defense) - base) * horizon
        if card.bonus_card is not None:
            value = self.bonus_value(card.bonus_card.action)
            return None if value is None else value * horizon
        if card.is_removal:
            best = self.best_removal()
            return None if best is None else best[1] * horizon
        return None

    def _transfer_value(self, card: FootballShopCard, horizon: int) -> float | None:
        transfer = card.transfer
        assert transfer is not None
        stats = self.shop.state.transfer_offer_stats.get(card.card_id)
        if stats is None:
            return None
        power, volatility_pct, stamina_pct = stats
        current = self.shop.roster.players[transfer.position]  # run stats, no temporaries
        equivalent = self.power_equivalent(
            transfer.position, power - current.power,
            stamina_pct / 100 - current.stamina, current.volatility - volatility_pct / 100,
        )
        if transfer.tier is FootballTransferTier.VERY_RARE:
            equivalent += VERY_RARE_PERK_POWER
        elif current.player_type_id is None or current.player_type_id.startswith("basic_"):
            equivalent += RARE_FROM_BASIC_PERK_POWER
        lost = sum(
            self.upgrade_per_game(upgrade)
            for upgrade in self.shop.state.pending_player_upgrades
            if upgrade.position is transfer.position
        )
        return self.yards_per_game(transfer.position, equivalent) * horizon - lost

    def energy_play_value(self, bars_lost: float, bars: float) -> float:
        """Yards from giving ``bars`` back to the four offensive players, each
        ``bars_lost`` down, for the rest of an average drive
        (``ENERGY_REMAINING_SNAPS`` snaps): each player's average power kept
        gained at the snaps they play (``restored_drive_power``) times their share
        of snaps (usage)."""
        usage = self.usage()
        effects = self.coach_effects()
        total = 0.0
        for position in OFFENSIVE_POSITIONS:
            player = self.roster.players[position]
            stamina = effective_player_stamina(player, coach_stamina_bonus(effects, offense=True))
            gained = restored_drive_power(stamina, bars_lost, bars)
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
        mid_lost = FULL_BARS - average_drive_bars(ENERGY_MID_DRIVE_SNAP)
        own = BONUS_CARD_CATALOG[action.value].offense_bars
        if own:
            lost = min(FULL_BARS - MIN_BARS, mid_lost + ENERGY_CARD_EXTRA_LOST * own)
            value = (
                self.energy_play_value(lost, BONUS_CARD_TEAM_BARS + own)
                - self.energy_play_value(lost, BONUS_CARD_TEAM_BARS)
            ) / (1 + owned_with(ENERGY_BONUS_ACTIONS))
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

    def best_removal(self) -> tuple[str, float] | None:
        """(copy id, value gain per game) of the best named card to remove.

        Never a bonus card, never a family's last card, never below the deck minimum.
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
                    self.deck_value(offense=self.offense_values(rest)) if offense
                    else self.deck_value(defense=self.defense_values(rest))
                ) - base
                if best is None or value > best[1]:
                    best = (card.copy_id, value)
        return best

    def coach_value(self, effect: FootballCoachUpgradeEffect) -> float | None:
        kind = effect.kind
        roster = self.roster
        offense = [p for p in FootballPosition if p in OFFENSIVE_POSITIONS]
        defense = [p for p in FootballPosition if p not in OFFENSIVE_POSITIONS]
        if kind in (_K.OFFENSE_POWER_BOOST, _K.DEFENSE_POWER_BOOST):
            positions = offense if kind is _K.OFFENSE_POWER_BOOST else defense
            return sum(
                self.yards_per_game(p, effect.magnitude * roster.players[p].power)
                for p in positions
            )
        if kind in (_K.OFFENSE_VOLATILITY_REDUCTION, _K.DEFENSE_VOLATILITY_REDUCTION):
            positions = offense if kind is _K.OFFENSE_VOLATILITY_REDUCTION else defense
            return sum(
                self.yards_per_game(p, self.power_equivalent(
                    p, 0.0, 0.0, effect.magnitude * roster.players[p].volatility))
                for p in positions
            )
        if kind in (_K.OFFENSE_STAMINA_BOOST, _K.DEFENSE_STAMINA_BOOST):
            positions = offense if kind is _K.OFFENSE_STAMINA_BOOST else defense
            return sum(
                self.yards_per_game(p, self.power_equivalent(
                    p, 0.0, min(effect.magnitude, 1.0 - roster.players[p].stamina), 0.0))
                for p in positions
            )
        if kind is _K.FUTURE_SHOP_AP:
            if self.shop.state.future_shop_ap_bonus >= 2:
                return 0.0
            return (FINAL_GAME_NUMBER - self.shop.game_number) * FUTURE_AP_VALUE_PER_SHOP
        if kind is _K.BYE_WEEK:
            return None  # a rival has no schedule to skip
        if kind is _K.OFFENSIVE_FAMILY_YARDAGE_DELTA:
            plays = [OFFENSIVE_PLAY_CATALOG[c.card_id] for c in self.shop.offensive_deck
                     if c.card_id in OFFENSIVE_PLAY_CATALOG]
            share = sum(p.family is effect.family for p in plays) / max(1, len(plays))
            return SNAPS_PER_GAME * share * 1.5 * effect.magnitude * 7.0
        if kind is _K.DEFENSIVE_FAMILY_YARDAGE_REDUCTION:
            schemes = [DEFENSIVE_SCHEME_CATALOG[c.card_id] for c in self.shop.defensive_deck]
            share = sum(s.family is effect.family for s in schemes) / max(1, len(schemes))
            return SNAPS_PER_GAME * share / 6 * effect.magnitude * 5.0
        if kind is _K.INTERCEPTION_RISK_REDUCTION:
            return SNAPS_PER_GAME * 0.5 * 0.03 * effect.magnitude * TURNOVER_YARDS
        if kind is _K.FIELD_GOAL_ACCURACY_BONUS:
            return 1.5 * effect.magnitude * 3 * 7.0
        if kind is _K.BLOCKED_KICK_RISK_REDUCTION:
            return 1.0
        if kind is _K.PUNT_RETURN_YARDS_BONUS:
            return 2 * effect.magnitude
        if kind is _K.KICKOFF_RETURN_YARDS_BONUS:
            return 3 * effect.magnitude
        if kind is _K.OFFENSIVE_PLAY_CLOCK_DELTA:
            return 0.5 if effect.magnitude < 0 else 0.0
        return 0.0


def _knapsack(options: list[tuple[float, int, tuple]], capacity: int) -> list:
    """The most valuable set of options whose costs fit ``capacity`` (0/1)."""
    best: dict[int, tuple[float, list]] = {0: (0.0, [])}
    for option in options:
        value, cost, _action = option
        for used, (total, chosen) in sorted(best.items(), reverse=True):
            spent = used + cost
            if spent <= capacity and (spent not in best or best[spent][0] < total + value):
                best[spent] = (total + value, chosen + [option])
    return max(best.values(), key=lambda item: item[0])[1]


class FootballAIShopPolicy:
    """One difficulty's shopping (docs/ai-shopping-proposal.md §2.3)."""

    def __init__(self, difficulty: FootballAIDifficulty, rng: random.Random) -> None:
        self.difficulty = difficulty
        self.rng = rng
        self.purchases: list[tuple[int, str]] = []
        self.wasted_ap = 0
        self.next_days = 0
        self.unlocks = 0
        self.removals = 0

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
        return options

    def _choose(self, options, ap: int, days_left: int):
        threshold = BUY_THRESHOLD[self.difficulty]
        if not options:
            return None
        if self.difficulty is _D.EASY:
            if self.rng.random() < EASY_RANDOM_PICK_CHANCE:
                return self.rng.choice(options)
            low, high = EASY_NOISE
        elif self.difficulty is _D.STANDARD:
            low, high = STANDARD_NOISE
        else:
            # Hard plans the visit: the best set within its AP, Transfers first.
            chosen = _knapsack([o for o in options if o[0] / o[1] >= threshold], ap)
            if not chosen and (days_left == 0 or ap < NEXT_DAY_MIN_AP):
                chosen = _knapsack([o for o in options if o[0] > 0], ap)
            if not chosen:
                return None
            return max(chosen, key=lambda o: (
                o[2][0] == "buy" and o[2][3].transfer is not None, o[0],
            ))
        scored = [(value * self.rng.uniform(low, high) / cost, (value, cost, action))
                  for value, cost, action in options]
        best_score, best = max(scored, key=lambda item: item[0])
        if self.difficulty is _D.EASY:
            return best if best_score > threshold else None
        return best if best_score >= threshold else None

    def shop_visit(self, shop: FootballShop) -> None:
        values = _TeamValues(shop, self.difficulty)
        days_left = NEXT_DAYS_PER_VISIT[self.difficulty]
        while not shop.finished:
            choice = self._choose(self._options(shop, values), shop.remaining_ap, days_left)
            if choice is None:
                if days_left > 0 and shop.remaining_ap >= NEXT_DAY_MIN_AP:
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
            _kind, section, index, card = action
            if card.is_removal:
                target = values.best_removal()
                if target is None:
                    break
                shop.buy_card(section, index)
                shop.remove_owned_card(target[0])
                self.removals += 1
            else:
                shop.buy_card(section, index)
            self.purchases.append((shop.game_number, card.card_id))
            if card.transfer is not None or card.coach_upgrade_effect is not None:
                values.rescore()
            else:
                values.after_purchase()
            if self.difficulty is _D.EASY and self.rng.random() < EASY_STOP_CHANCE:
                break
        self.wasted_ap += shop.remaining_ap
        shop.finish()
