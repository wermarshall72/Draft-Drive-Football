"""What drafts and shop offers are worth to a rival with a plan (plan step 32).

``PlannedTeamValues`` is ``football_ai_shop``'s value model for a team that knows what it
wants to become (``football_rival_plans``). Three things are added:

* **the effects a team already has.** Every play and call is valued with its lead's perks, the
  head coach, and the assistant coaches, at the numbers the engine uses, times how often the
  deck lets them work (``play_yards``, ``call_yards``). So a perk, coach, card, or Transfer is
  worth what it adds to this team, not a flat amount;
* **where the plan is going.** ``PLAN_AHEAD`` of those shares comes from the finished deck the
  plan describes instead of today's, so a rival can hire a coach before it owns the cards;
* **the plan itself.** ``PLAN_PULL`` yards a snap are lost by a deck that has nothing in common
  with the plan, falling to none as it gets there. Several plans are worth about the same in
  yards, so this is what makes a rival finish the one it picked. A great offer outside
  the plan is still worth more.

Nothing here knows anything about the human: the other side is always the reference team.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from functools import lru_cache

from src.engine.football_ai_settings import (
    AI_COMPLETION_SHARE,
    AI_DRAWN_CARD_YARDS,
    AI_FIRST_DOWN_SHARE,
    AI_GOAL_LINE_SHARE,
    COACH_CALL_LEAN,
    FootballAIDifficulty,
    tires_extra_bars_lost,
)
from src.engine.football_ai_shop import (
    DEFENSE_WEIGHT,
    OFFENSE_HAND,
    REFERENCE_CALLS,
    REFERENCE_PLAYS,
    REFERENCE_ROSTER,
    RIVAL_RUN_SHARE,
    SNAPS_PER_GAME,
    TURNOVER_YARDS,
    _leaned,
    _snap_value,
    _TeamValues,
    _upgrade_yards,
    expected_best,
)
from src.engine.football_card_upgrades import upgradable
from src.engine.football_coaches import DEFENSIVE_POSITIONS, OFFENSIVE_POSITIONS, FootballCoachKind, coach_for_id
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    CALL_KEYS,
    PLAY_KEYS,
    FootballCardFamily,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPlayerPerkKind,
    FootballPosition,
)
from src.engine.football_estimates import calculate_play_estimate
from src.engine.football_fatigue import AVERAGE_DRIVE_SNAPS, average_drive_power
from src.engine.football_habits import SMALL_STOP_CREDIT
from src.engine.football_player_catalog import DRAFT_BASE_STATS, PLAYER_PERKS, stat_trade
from src.engine.football_rival_plans import RivalPlan, RivalPlans
from src.engine.football_roster import FootballPlayer
from src.engine.football_rules import (
    IDENTITY_MIN_COPIES,
    MAX_WAR_CHEST_POWER,
    POWER_YARDAGE_MULTIPLIER,
    WAR_CHEST_AP_STEP,
)

_D, _F = FootballAIDifficulty, FootballCardFamily
_P, _C, _K = FootballPlayerPerkKind, FootballCoachKind, FootballCoachUpgradeKind

# How strongly each difficulty wants its plan (yards a snap between a deck with nothing of the
# plan and one that has all of it), and how much of a value looks ahead to the finished plan.
PLAN_PULL = {_D.EASY: 1.8, _D.STANDARD: 2.0, _D.HARD: 3.0}
PLAN_AHEAD = {_D.EASY: 0.2, _D.STANDARD: 0.4, _D.HARD: 0.75}
# How much leading its cards with the wrong players counts beside running the wrong plays, by
# how many leaders the plan wants.
LEADER_PULL = {1: 1.0, 2: 0.3, 4: 0.0}
# The same pull for a perk (power on its player's snaps): of two about as good, a rival takes
# the one its later cards will suit.
PLAN_PERK_POWER = {_D.EASY: 1.0, _D.STANDARD: 3.0, _D.HARD: 4.5}
# And for an assistant coach, in yards a game. The estimates undersell the strategy coaches in
# a deck built for them by about this much: they measured 1 to 2 points a game there, 30 yards
# a point (docs/shop-build-balance.md). Weaker rivals see less of it.
PLAN_COACH_YARDS = {_D.EASY: 8.0, _D.STANDARD: 18.0, _D.HARD: 24.0}
# How much of its saved AP's worth each difficulty sees.
SAVING_CARE = {_D.EASY: 0.5, _D.STANDARD: 0.9, _D.HARD: 1.0}
# The share of the cards one leader leads in a finished plan, by how many leaders it wants.
LEADER_SHARE = {1: 0.6, 2: 0.4, 4: 0.25}
# A finished plan's deck, for valuing an assistant coach before the cards are there.
PLAN_DECK_SIZE = 12
# How far the average opponent's defense leans toward a team's recent plays.
OPPONENT_LEAN = 0.5
# What the perks that pay in something other than yards are worth, in yards a snap their
# player leads (docs/player-perk-balance.md: about nothing on their own).
SPARK_PLUG_YARDS = AI_FIRST_DOWN_SHARE * AI_DRAWN_CARD_YARDS
CLOCK_KILLER_YARDS = 0.25
PICKPOCKET_YARDS = 0.3
BOUNTY_YARDS = 0.4
# An offense rests its tired players, so Iron Man saves less than a tired lead loses unless
# the plan is to use one player anyway.
RESTED_LEAD_SHARE = 0.5
AHEAD_SHARE = 0.4  # snaps a defense plays with the lead (Closer)
FOURTH_DOWN_SHARE = 0.035  # snaps on 4th down; a 4th Down head coach goes for it more
FOURTH_DOWN_COACH_SHARE = 0.06
# The AP a team without a savings plan has left at kickoff (Moneybags).
USUAL_SAVED_AP = 2
LATER_SNAPS = (AVERAGE_DRIVE_SNAPS - 1) / AVERAGE_DRIVE_SNAPS  # snaps with one before them this drive

# The assistant coaches that pay in yards on a play, which count only when it gains.
_YARD_COACHES = frozenset((
    _K.FAMILY_VARIETY_YARDS, _K.FAMILY_SWITCH_YARDS, _K.DRIVE_FIRST_DOWN_YARDS,
    _K.OFFENSIVE_IDENTITY_YARDS, _K.DEFENSIVE_IDENTITY_YARDS, _K.RUN_STREAK_YARDS,
    _K.HAND_COUNT_YARDS, _K.SAME_CALL_STREAK_YARDS, _K.CALL_VARIETY_YARDS,
    _K.TAKEAWAY_DRIVE_YARDS, _K.SHORT_HAND_YARDS, _K.TIRED_LEAD_YARDS, _K.ALLOWED_FIRST_DOWN_YARDS,
))

Shares = Mapping[FootballCardFamily, float]


@lru_cache(maxsize=1)
def _reference_yards() -> tuple[dict, dict, dict]:
    """Between two average teams: each play's yards against a call on each play, the part of a
    yard an effect adds to it that counts (it needs a gain), and the same part for a call."""
    value, gain = {}, {}
    for play in REFERENCE_PLAYS:
        for call in REFERENCE_CALLS:
            key = PLAY_KEYS[play].family, CALL_KEYS[call].family
            plain, more = (
                calculate_play_estimate(REFERENCE_ROSTER, REFERENCE_ROSTER, play, call, yardage_bonus=bonus)
                for bonus in (0.0, 1.0)
            )
            value[key] = _snap_value(plain)
            gain[key] = more.expected_yards - plain.expected_yards
    run_gain = {family: sum(gain[family, call] for call in _F) / 4 for family in _F}
    call_gain = {call: sum(gain[family, call] for family in _F) / 4 for call in _F}
    return value, run_gain, call_gain


def _stop_cost(plays: Shares) -> dict[FootballCardFamily, float]:
    """Yards a snap each play loses because a team that runs it this much gets it stopped
    more: a defense that leans toward recent plays, like every rival's own (``call_weights``)."""
    value = _reference_yards()[0]
    odds = {}
    for call in _F:
        sibling = next(f for f in _F if f is not call and f.is_run is call.is_run)
        liked = (plays[call] + SMALL_STOP_CREDIT * plays[sibling]) / (1.0 + SMALL_STOP_CREDIT)
        odds[call] = (1.0 - OPPONENT_LEAN) / len(_F) + OPPONENT_LEAN * liked
    return {
        family: sum((1.0 / len(_F) - odds[call]) * value[family, call] for call in _F) for family in _F
    }


def _same_call_odds(share: float, coach: FootballCoachKind | None) -> float:
    """How often the last drive's call was on this play too, when ``share`` of the deck is: one of
    a two-card hand, drawn with the lean its Same Defense or New Defense head coach gives."""
    lean = {_C.SAME_CALL: COACH_CALL_LEAN, _C.MANY_CALLS: 1.0 / COACH_CALL_LEAN}.get(coach, 1.0)
    return share ** 2 + 2 * share * (1.0 - share) * lean / (1.0 + lean)


def _new_play_odds(share: float) -> float:
    """How often a play this common has not been run yet this drive."""
    return sum((1.0 - share) ** earlier for earlier in range(AVERAGE_DRIVE_SNAPS)) / AVERAGE_DRIVE_SNAPS


def perk_play_yards(
    kind: FootballPlayerPerkKind, family: FootballCardFamily, plays: Shares, *,
    saved_ap: float = USUAL_SAVED_AP, coach: FootballCoachKind | None = None,
) -> float:
    """Yards an offense perk adds to its player's ``family`` plays, for a team that runs
    ``plays``. Iron Man depends on who leads what, so ``perk_power`` counts it."""
    perk, gain = PLAYER_PERKS[kind], _reference_yards()[1][family]
    if kind is _P.BULLDOZER:
        return perk.value("yards") * gain if family.is_run else 0.0
    if kind is _P.SKY_HIGH:
        return 0.0 if family.is_run else perk.value("yards") * gain
    if kind is _P.BROKEN_RECORD:
        once = LATER_SNAPS * _leaned(plays[family])
        return perk.value("yards") * (once + once * _leaned(plays[family])) * gain
    if kind is _P.WILD_CARD:
        return perk.value("yards") * _new_play_odds(plays[family]) * gain
    if kind is _P.MONEYBAGS:
        return min(perk.value("cap"), saved_ap // perk.value("step") * perk.value("yards")) * gain
    if kind is _P.CLUTCH:
        share = FOURTH_DOWN_COACH_SHARE if coach is _C.FOURTH_DOWN else FOURTH_DOWN_SHARE
        return perk.value("yards") * share * gain
    if kind is _P.HOME_RUN:
        return _TeamValues._big_play_yards(perk.value("chance"), FootballPosition.QB)
    return {_P.SPARK_PLUG: SPARK_PLUG_YARDS, _P.CLOCK_KILLER: CLOCK_KILLER_YARDS}.get(kind, 0.0)


def perk_call_yards(
    kind: FootballPlayerPerkKind, family: FootballCardFamily, calls: Shares,
    coach: FootballCoachKind | None = None,
) -> float:
    """Yards a snap a defense perk saves while its player leads a call on ``family``."""
    perk, gain = PLAYER_PERKS[kind], _reference_yards()[2][family]
    if kind is _P.BRICK_WALL:
        return perk.value("yards") * RIVAL_RUN_SHARE * gain
    if kind is _P.NO_FLY:
        return perk.value("yards") * (1.0 - RIVAL_RUN_SHARE) * gain
    if kind is _P.STUBBORN:
        return perk.value("yards") * LATER_SNAPS * _same_call_odds(calls[family], coach) * gain
    if kind is _P.SHAPESHIFTER:
        return perk.value("yards") * LATER_SNAPS * (1.0 - _same_call_odds(calls[family], coach)) * gain
    if kind is _P.CLOSER:
        return perk.value("yards") * AHEAD_SHARE * gain
    if kind is _P.LAST_STAND:
        return perk.value("yards") * AI_GOAL_LINE_SHARE * gain
    if kind is _P.BALL_HAWK:
        return perk.value("chance") * TURNOVER_YARDS
    if kind is _P.BRUISER:
        lost = DRAFT_BASE_STATS[0] * tires_extra_bars_lost() * 0.5 * (1.0 - DRAFT_BASE_STATS[2] / 100)
        return lost * POWER_YARDAGE_MULTIPLIER
    return {_P.PICKPOCKET: PICKPOCKET_YARDS, _P.BOUNTY_HUNTER: BOUNTY_YARDS}[kind]


def perk_power(
    kind: FootballPlayerPerkKind, plan: RivalPlan, plays: Shares | None = None, *,
    lead_share: float | None = None, saved_ap: float | None = None,
    power: float = DRAFT_BASE_STATS[0], stamina: float = DRAFT_BASE_STATS[2] / 100,
) -> float:
    """What a perk is worth in this plan, in power on the snaps its player leads. ``plays`` are
    the shares of the plays run (or stopped); by default the finished plan's."""
    plays = plan.plays if plays is None else plays
    if not PLAYER_PERKS[kind].offense:
        return sum(plays[f] * perk_call_yards(kind, f, plays, plan.coach) for f in _F) / POWER_YARDAGE_MULTIPLIER
    if kind is _P.IRON_MAN:
        share = LEADER_SHARE[plan.leaders] if lead_share is None else lead_share
        lost = power * (1.0 - average_drive_power(round(stamina, 2), share=round(share, 1)))
        return lost * (1.0 if plan.leaders == 1 else RESTED_LEAD_SHARE)
    saved = max(USUAL_SAVED_AP, plan.saved_ap) if saved_ap is None else saved_ap
    return sum(
        plays[f] * perk_play_yards(kind, f, plays, saved_ap=saved, coach=plan.coach) for f in _F
    ) / POWER_YARDAGE_MULTIPLIER


@lru_cache(maxsize=512)
def draft_perk_power(plan: RivalPlan, kind: FootballPlayerPerkKind, difficulty: FootballAIDifficulty) -> float:
    """What a drafted player's perk adds to them, in power."""
    return perk_power(kind, plan) + PLAN_PERK_POWER[difficulty] * (kind in plan.perks)


_PLAIN = {
    (card.family, card.lead): card
    for catalog in (OFFENSIVE_PLAY_CATALOG, DEFENSIVE_SCHEME_CATALOG)
    for card in catalog.values() if card.effect is None
}


@lru_cache(maxsize=1024)
def plan_deck(plan: RivalPlan, leaders: tuple[FootballPosition, ...]) -> tuple:
    """The finished plan's deck, in plain cards. ``leaders`` is its side's four positions, the
    ones it would rather have lead first."""
    exact = {family: share * PLAN_DECK_SIZE for family, share in plan.plays.items()}
    counts = {family: int(count) for family, count in exact.items()}
    by_rest = sorted(_F, key=lambda f: counts[f] - exact[f])
    for family in by_rest[:PLAN_DECK_SIZE - sum(counts.values())]:
        counts[family] += 1
    first, second, third, fourth = leaders
    order = {
        1: (first, first, second, first, third, first),
        2: (first, second, first, second, third),
        4: leaders,
    }[plan.leaders]
    families = [family for family in _F for _ in range(counts[family])]
    return tuple(_PLAIN[family, order[index % len(order)]] for index, family in enumerate(families))


def _shares(cards, keys, part) -> dict:
    counts = Counter(part(card) for card in cards)
    total = max(1, len(cards))
    return {key: counts[key] / total for key in keys}


class PlannedTeamValues(_TeamValues):
    """The value model (yards per game) for a rival building toward its plans."""

    def __init__(self, shop, difficulty: FootballAIDifficulty, last_saved_ap: int, plans: RivalPlans) -> None:
        self.plans = plans
        self.ahead = PLAN_AHEAD[difficulty]
        self.coach_kinds = {plan.coach for plan in (plans.offense, plans.defense)}
        self.hand = OFFENSE_HAND + (_C.BIG_HAND in self.coach_kinds)
        self._finished = False  # valuing the finished plan's deck, not today's
        super().__init__(shop, difficulty, last_saved_ap)

    def _plan_of(self, position: FootballPosition) -> RivalPlan:
        return self.plans.offense if position in OFFENSIVE_POSITIONS else self.plans.defense

    # -- who leads, and how often ------------------------------------------------
    def _refresh(self) -> None:
        self._owned_values = {}
        self._leaders = {
            plan: tuple(sorted(positions, key=lambda p: (-self._lead_worth(p), positions.index(p))))
            for plan, positions in (
                (self.plans.offense, OFFENSIVE_POSITIONS), (self.plans.defense, DEFENSIVE_POSITIONS))
        }

    def rescore(self) -> None:
        self._leaders, self._owned_values = {}, {}
        super().rescore()
        self._refresh()

    def after_purchase(self) -> None:
        super().after_purchase()
        self._refresh()

    def _lead_worth(self, position: FootballPosition) -> float:
        player = self.roster.players[position]
        power, big_play, stamina = player.power, player.big_play, player.stamina
        return (power + 100 * big_play / stat_trade(position).big_play
                + 100 * stamina / stat_trade(position).stamina + self.perks_power(player))

    def _finished_cards(self, plan: RivalPlan) -> tuple:
        return plan_deck(plan, self._leaders[plan])

    def play_cards(self) -> list:
        return list(self._finished_cards(self.plans.offense)) if self._finished else super().play_cards()

    def call_cards(self) -> list:
        return list(self._finished_cards(self.plans.defense)) if self._finished else super().call_cards()

    def usage(self) -> Counter:
        if self._usage is not None:
            return self._usage
        today = super().usage()
        for plan, weight in ((self.plans.offense, 1.0), (self.plans.defense, DEFENSE_WEIGHT)):
            cards = self._finished_cards(plan)
            for lead, count in Counter(card.lead for card in cards).items():
                today[lead] = (1.0 - self.ahead) * today[lead] + self.ahead * weight * count / len(cards)
        return today

    def _mixed(self, cards, plan: RivalPlan) -> dict[FootballCardFamily, float]:
        """How often each play comes up: today's deck, looking ``ahead`` to the finished one."""
        today = _shares(cards, _F, lambda card: card.family)
        return {f: (1.0 - self.ahead) * today[f] + self.ahead * plan.plays[f] for f in _F}

    # -- perks -------------------------------------------------------------------
    def perks_power(self, player: FootballPlayer) -> float:
        plan = self._plan_of(player.position)
        offense = plan is self.plans.offense
        plays = self._mixed(_TeamValues.play_cards(self) if offense else _TeamValues.call_cards(self), plan)
        return sum(
            perk_power(
                kind, plan, plays, power=player.power, stamina=player.stamina,
                saved_ap=max(USUAL_SAVED_AP, plan.saved_ap if self.ahead else self.last_saved_ap),
            ) + PLAN_PERK_POWER[self.difficulty] * (kind in plan.perks)
            for kind in player.perks
        )

    # -- decks -------------------------------------------------------------------
    def _pull(self, cards, plan: RivalPlan, positions) -> float:
        """Yards a snap a deck of ``cards`` is short of the plan."""
        shares = _shares(cards, _F, lambda card: card.family)
        plays_off = sum(abs(shares[f] - plan.plays[f]) for f in _F) / 2
        lead_part = LEADER_PULL[plan.leaders]
        if not lead_part:
            return PLAN_PULL[self.difficulty] * plays_off
        leads = _shares(cards, positions, lambda card: card.lead)
        missing = max(0.0, LEADER_SHARE[plan.leaders] * plan.leaders - sum(
            leads[lead] for lead in self._leaders[plan][:plan.leaders]))
        return PLAN_PULL[self.difficulty] * (plays_off + lead_part * missing)

    def offense_values(self, deck=None, extra=None) -> list[float]:
        if deck is None and extra is None:
            if "offense" not in self._owned_values:
                self._owned_values["offense"] = self._offense_values()
            return self._owned_values["offense"]
        return self._offense_values(deck, extra)

    def _offense_values(self, deck=None, extra=None) -> list[float]:
        values = super().offense_values(deck, extra)
        cards = [OFFENSIVE_PLAY_CATALOG[c.card_id] for c in (self.shop.offensive_deck if deck is None else deck)
                 if c.card_id in OFFENSIVE_PLAY_CATALOG]
        if extra is not None:
            cards.append(OFFENSIVE_PLAY_CATALOG[extra])
        plan = self.plans.offense
        plays = self._mixed(cards, plan)
        leads = _shares(cards, OFFENSIVE_POSITIONS, lambda card: card.lead)
        pull = self._pull(cards, plan, OFFENSIVE_POSITIONS)
        stopped = _stop_cost(plays)
        team = self._team_play_yards(cards, plays)
        worth = {
            (family, lead): team[family] - stopped[family] - pull + self._lead_play_yards(family, lead, plays, leads)
            for family, lead in {(card.family, card.lead) for card in cards}
        }
        return [value + worth[card.family, card.lead] for value, card in zip(values, cards)]

    def _team_play_yards(self, cards, plays: Shares) -> dict[FootballCardFamily, float]:
        """Yards the head coach and the assistant coaches add to each play, whoever leads it."""
        gain = _reference_yards()[1]
        coach = coach_for_id(self.plans.offense.coach.value)
        kinds = {effect.kind: effect.magnitude for effect in self.coach_effects()}
        found = {}
        for family in _F:
            again, other_kind = LATER_SNAPS * _leaned(plays[family]), LATER_SNAPS * sum(
                plays[f] for f in _F if f.is_run is not family.is_run)
            yards = {
                _C.RUN_HEAVY: family.is_run, _C.PASS_HEAVY: not family.is_run,
                _C.MANY_PLAYS: _new_play_odds(plays[family]), _C.SAME_PLAY: again,
            }.get(coach.kind, 0.0) * coach.value
            yards += kinds.get(_K.FAMILY_SWITCH_YARDS, 0.0) * other_kind
            if family.is_run:
                yards += kinds.get(_K.RUN_STREAK_YARDS, 0.0) * again
            else:
                yards += kinds.get(_K.AFTER_COMPLETION_YARDS, 0.0) * AI_COMPLETION_SHARE
            if _K.OFFENSIVE_IDENTITY_YARDS in kinds and sum(
                    card.family.is_run is family.is_run for card in cards) >= IDENTITY_MIN_COPIES:
                yards += kinds[_K.OFFENSIVE_IDENTITY_YARDS]
            big_play = kinds.get(_K.RUN_BIG_PLAY if family.is_run else _K.PASS_BIG_PLAY, 0.0)
            found[family] = yards * gain[family] + self._big_play_yards(big_play, FootballPosition.QB)
        return found

    def _lead_play_yards(self, family, lead, plays: Shares, leads) -> float:
        """Yards the lead's own perks, and a Star Player head coach, add to one of their plays."""
        plan, player = self.plans.offense, self.roster.players[lead]
        saved = max(USUAL_SAVED_AP, plan.saved_ap if self.ahead else self.last_saved_ap)
        yards = sum(
            self.tired_yards(lead, leads[lead]) * (1.0 if plan.leaders == 1 else RESTED_LEAD_SHARE) if kind is _P.IRON_MAN
            else perk_play_yards(kind, family, plays, saved_ap=saved, coach=plan.coach)
            for kind in player.perks
        )
        if plan.coach is _C.STAR_PLAYER:
            coach = coach_for_id(plan.coach.value)
            yards += coach.value * LATER_SNAPS * _leaned(leads[lead]) * _reference_yards()[1][family]
        return yards

    def defense_values(self, deck=None, extra=None) -> list[float]:
        if deck is None and extra is None:
            if "defense" not in self._owned_values:
                self._owned_values["defense"] = self._defense_values()
            return self._owned_values["defense"]
        return self._defense_values(deck, extra)

    def _defense_values(self, deck=None, extra=None) -> list[float]:
        values = super().defense_values(deck, extra)
        cards = [DEFENSIVE_SCHEME_CATALOG[c.card_id]
                 for c in (self.shop.defensive_deck if deck is None else deck)]
        if extra is not None:
            cards.append(DEFENSIVE_SCHEME_CATALOG[extra])
        plan = self.plans.defense
        calls = self._mixed(cards, plan)
        pull = self._pull(cards, plan, DEFENSIVE_POSITIONS)
        coach, gain = coach_for_id(plan.coach.value), _reference_yards()[2]
        kinds = {effect.kind: effect.magnitude for effect in self.coach_effects()}
        same = kinds.get(_K.SAME_CALL_STREAK_YARDS, 0.0) + coach.value * (coach.kind is _C.SAME_CALL)
        new = kinds.get(_K.CALL_VARIETY_YARDS, 0.0) + coach.value * (coach.kind is _C.MANY_CALLS)
        repeats = {family: _same_call_odds(calls[family], plan.coach) for family in _F}
        worth = {
            (family, lead): LATER_SNAPS * gain[family] * (
                same * repeats[family] + new * (1.0 - repeats[family])
            ) - pull + sum(
                perk_call_yards(kind, family, calls, plan.coach) for kind in self.roster.players[lead].perks)
            for family, lead in {(card.family, card.lead) for card in cards}
        }
        return [value + worth[card.family, card.lead] for value, card in zip(values, cards)]

    def deck_value(self, offense=None, defense=None) -> float:
        """A rival plays the best card of its offense hand, but draws its call at random from its
        defense hand, so a defense is worth its average call."""
        offense = self.offense_values() if offense is None else offense
        defense = self.defense_values() if defense is None else defense
        return SNAPS_PER_GAME * (
            expected_best(offense, self.hand) + DEFENSE_WEIGHT * sum(defense) / max(1, len(defense))
        )

    def best_card_upgrade(self, upgrade) -> tuple[str, float] | None:
        """The base's search, but an upgrade changes only its own copy's value."""
        best, base = None, self.deck_value()
        for offense, deck in ((True, self.shop.offensive_deck), (False, self.shop.defensive_deck)):
            values = self.offense_values() if offense else self.defense_values()
            valued = [card for card in deck if not offense or card.card_id in OFFENSIVE_PLAY_CATALOG]
            for index, card in enumerate(valued):
                if not upgradable(card, upgrade):
                    continue
                more = _upgrade_yards(card.with_upgrade(upgrade), offensive=offense) - _upgrade_yards(card, offensive=offense)
                changed = values[:index] + [values[index] + more] + values[index + 1:]
                gain = (self.deck_value(offense=changed) if offense else self.deck_value(defense=changed)) - base
                if best is None or gain > best[1]:
                    best = card.copy_id, gain
        return best

    # -- assistant coaches ---------------------------------------------------------
    def _own_coach_value(self, effect: FootballCoachUpgradeEffect) -> float:
        value = super()._own_coach_value(effect)
        if self.ahead:
            self._finished = True
            value = (1.0 - self.ahead) * value + self.ahead * super()._own_coach_value(effect)
            self._finished = False
        if effect.kind is _K.SAVED_AP_POWER:  # what it would do with what the plan saves
            value = max(value, self.ahead * self.team_power_yards(self.plans.offense.saved_ap // WAR_CHEST_AP_STEP))
        if effect.kind in _YARD_COACHES:
            value *= sum(_reference_yards()[1].values()) / len(_F)
        wanted = effect.upgrade_id in self.plans.offense.coaches + self.plans.defense.coaches
        return value + PLAN_COACH_YARDS[self.difficulty] * wanted

    # -- saved AP ------------------------------------------------------------------
    def worth_keeping(self, ap: int) -> float:
        """What ``ap`` left over is worth, against offers valued for the same games. An Easy
        rival only half believes in saving."""
        return self.saved_ap_yards(ap) * self.horizon() * SAVING_CARE[self.difficulty]

    def saved_ap_yards(self, ap: int) -> float:
        """Yards a game from kicking off with ``ap`` unspent: Big Saver, Moneybags, and War
        Chest, up to the amount each still pays for. Counted evenly up to that, so a rival
        keeps saving between two steps."""
        def part(step: float, cap: float) -> float:
            """How much of ``cap`` that much AP is worth."""
            full = min(cap, ap // step)
            return min(full, cap) if ap >= cap * step else (full + min(cap, ap / step)) / 2

        gain = sum(_reference_yards()[1].values()) / 4
        total = 0.0
        if self.plans.offense.coach is _C.BIG_SAVER:
            coach = coach_for_id(_C.BIG_SAVER.value)
            total += SNAPS_PER_GAME * gain * coach.value * part(coach.extra["step"], coach.extra["cap"])
        perk = PLAYER_PERKS[_P.MONEYBAGS]
        for position in OFFENSIVE_POSITIONS:
            if _P.MONEYBAGS in self.roster.players[position].perks:
                total += SNAPS_PER_GAME * gain * self.usage()[position] * perk.value("yards") * part(
                    perk.value("step"), perk.value("cap") / perk.value("yards"))
        if self.owns_coach(_K.SAVED_AP_POWER):
            total += self.team_power_yards(part(WAR_CHEST_AP_STEP, MAX_WAR_CHEST_POWER))
        return total
