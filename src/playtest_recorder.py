"""Builds the opt-in playtest log's events from what the desktop shows each frame.

The desktop calls ``observe`` once a frame with the run's current controller
state and an *activity* (what the player is doing: drafting, shopping, calling a
play, watching a replay, ...), ``decision`` after every successful human
decision, ``note_input`` / ``set_focused`` from window events, and
``end_run`` / ``end_session`` when the run ends or the app closes. It only reads
the immutable state views the screens already use: it never touches the
controller, a random stream, or the run save. File writing is
``src/persistence/playtest_log.py``. No pygame here.

Time is split into **active** time (counted only while the window has focus,
no pause menu is open, and there was input in the last ``IDLE_SECONDS``) and
raw **wall** time (everything while the run screen is showing). A run is cut
into segments (the draft, each shop visit, each match with its result screen,
a Bye Week's BYE WEEK screen); each closed segment is one event. A sold coach, a Payday
card's payout, and a new Sponsor are written at once as events of their own. When the app
closes mid-segment, ``session_end`` stores the open segment's partial totals so
a resumed run continues them in the same file.
"""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballBonusCardAction,
    FootballCoinTossAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballPerkDecision,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_run_state import (
    FootballGameControllerState,
    FootballRunPhase,
    FootballSeasonOutcome,
)
from src.engine.football_match_stats import match_team_stats
from src.engine.football_playoffs import FINAL_GAME_NUMBER, game_label
from src.engine.football_shop_models import FootballShopState
from src.persistence.playtest_log import (
    PLAYTEST_LOG_FORMAT, PlaytestLogFile, source_commit, utc_now, utc_stamp,
)
from src.persistence.version import game_version

IDLE_SECONDS = 120.0

# Activities, as reported by the run screen each frame.
DRAFT = "draft"
SHOP = "shop"
OFFENSE_CALL = "offense_call"
DEFENSE_CALL = "defense_call"
OTHER_DECISION = "other_decision"
REPLAY = "replay"
RESULT_BOX = "result_box"
RESULT_SCREEN = "result_screen"
PAUSED = "paused"
OUTSIDE = "outside"  # the main menu, Settings, or How to Play: not run time
MATCH_ACTIVITIES = (OFFENSE_CALL, DEFENSE_CALL, OTHER_DECISION, REPLAY, RESULT_BOX,
                    RESULT_SCREEN)
SEGMENT_EVENTS = ("draft", "shop", "match", "bye")

ENDED = {
    FootballRunPhase.FIRED: "FIRED",
    FootballRunPhase.ELIMINATED: "ELIMINATED",
    FootballRunPhase.CHAMPION: "CHAMPION",
}


class ActiveClock:
    """Splits elapsed time into active and wall seconds (``now`` is monotonic seconds)."""

    def __init__(self, now: Callable[[], float], idle_seconds: float = IDLE_SECONDS) -> None:
        self._now = now
        self.idle_seconds = idle_seconds
        self._last = now()
        self._last_input = self._last
        self.focused = True

    def note_input(self) -> None:
        self._last_input = self._now()

    def set_focused(self, focused: bool) -> None:
        self.focused = focused

    @property
    def idle(self) -> bool:
        return self._now() - self._last_input >= self.idle_seconds

    def advance(self, counting: bool) -> tuple[float, float]:
        """(active, wall) seconds since the last call; active is 0 unless ``counting``."""
        now = self._now()
        start, self._last = self._last, now
        wall = max(0.0, now - start)
        if not counting or not self.focused:
            return 0.0, wall
        active = max(0.0, min(now, self._last_input + self.idle_seconds) - start)
        return min(active, wall), wall


@dataclass
class _Segment:
    kind: str
    week: int
    time: dict[str, float] = field(default_factory=dict)
    wall: float = 0.0
    decisions: Counter = field(default_factory=Counter)
    partial: bool = False  # joined after it began (a resume without saved totals)
    shop: dict[str, Any] = field(default_factory=dict)
    info: dict[str, Any] = field(default_factory=dict)
    last_state: FootballGameControllerState | None = None

    @property
    def key(self) -> tuple[str, int]:
        return self.kind, self.week

    @property
    def active(self) -> float:
        return sum(self.time.values())

    def to_partial(self) -> dict[str, Any]:
        return {
            "kind": self.kind, "week": self.week, "time": dict(self.time),
            "wall_seconds": self.wall, "decisions": dict(self.decisions),
            "partial": self.partial, "shop": self.shop, "info": self.info,
        }

    @classmethod
    def from_partial(cls, data: dict[str, Any]) -> "_Segment":
        return cls(
            kind=str(data["kind"]), week=int(data["week"]),
            time={str(k): float(v) for k, v in dict(data.get("time", {})).items()},
            wall=float(data.get("wall_seconds", 0.0)),
            decisions=Counter({str(k): int(v)
                               for k, v in dict(data.get("decisions", {})).items()}),
            partial=bool(data.get("partial", False)),
            shop=dict(data.get("shop", {})), info=dict(data.get("info", {})),
        )


def segment_key(state: FootballGameControllerState, activity: str) -> tuple[str, int] | None:
    if activity == DRAFT:
        return "draft", 0
    if activity == SHOP:
        return "shop", state.game_number
    if activity in MATCH_ACTIVITIES:
        if state.game_number in state.skipped_games:
            return "bye", state.game_number  # a Bye Week's BYE WEEK screen
        return "match", state.game_number
    return None


def toss_summary(events) -> list[dict[str, Any]]:
    """Each coin toss in a match (the opening one, then overtime's): the human's
    call, the coin, who won, and the winner's choice. Read from the events only."""
    tosses: list[dict[str, Any]] = []
    for event in events:
        action = event.action
        if not isinstance(action, FootballCoinTossAction):
            continue
        winner = "human" if event.toss_winner is FootballTeamSide.TEAM_A else "rival"
        if event.toss_result is not None:
            tosses.append({
                "overtime": event.period >= 3,
                "call": "heads" if action is FootballCoinTossAction.CALL_HEADS else "tails",
                "coin": event.toss_result, "winner": winner, "choice": None,
            })
        elif tosses:
            tosses[-1]["choice"] = action.value
    return tosses


def overtime_rounds(events) -> list[dict[str, Any]]:
    """Each overtime round played: its number and who had the ball first."""
    rounds: list[dict[str, Any]] = []
    for event in events:
        # A round's first defense call opens its first drive.
        if event.period >= 3 and isinstance(event.action, DefensiveSchemeAction) and (
            not rounds or rounds[-1]["round"] != event.period - 2
        ):
            rounds.append({
                "round": event.period - 2,
                "first": "human" if event.possession is FootballTeamSide.TEAM_A else "rival",
            })
    return rounds


def _new_shop_totals(shop: FootballShopState | None) -> dict[str, Any]:
    return {
        "ap_start": shop.remaining_ap if shop is not None else None,
        "ap_left": shop.remaining_ap if shop is not None else None,
        "ap_spent": 0, "purchases": [], "next_days": 0, "next_day_ap": 0,
        "unlocks": [], "removals": [], "card_upgrades": [], "transfers": [],
        "coach_upgrades": [], "finished": False,
    }


def _card_entry(card) -> dict[str, Any]:
    return {"card_id": card.card_id, "section": card.section.value, "cost": card.cost,
            "rarity": card.rarity.value}


def decision_kind(old: FootballGameControllerState, new: FootballGameControllerState) -> str:
    """What kind of human decision moved ``old`` to ``new`` (for the counts)."""
    if old.phase is FootballRunPhase.MATCH and old.match is not None and new.match is not None:
        events = new.match.match_events[len(old.match.match_events):]
        action = events[0].action if events else None
        result = events[0].play_result if events else None
        if isinstance(action, OffensivePlayAction):
            return "conversion" if result is not None and result.conversion_attempt \
                else "offensive_play"
        if isinstance(action, DefensiveSchemeAction):
            return "defense_call"
        if isinstance(action, FootballConversionAction):
            return "conversion"
        if isinstance(action, FootballFourthDownAction):
            return "early_kick" if events[0].kick_down is not None else "fourth_down"
        if action is FootballBonusCardAction.CHALLENGE:
            return "challenge"
        if isinstance(action, FootballBonusCardAction):
            return "bonus_card"
        if isinstance(action, FootballPerkDecision):
            return "green_dog"  # only in matches saved before plan step 22G
        if isinstance(action, FootballCoinTossAction):
            return "toss_choice" if events[0].toss_result is None else "coin_toss"
    if old.phase is FootballRunPhase.PRE_MATCH_SHOP and old.shop is not None:
        return _shop_decision_kind(old.shop, new.shop)
    if old.human_decision is not None:
        return old.human_decision.value
    return old.phase.value


def _shop_decision_kind(old: FootballShopState, new: FootballShopState | None) -> str:
    if new is None:
        return "buy"
    if new.finished and not old.finished:
        return "finish_shop"
    if new.day != old.day:
        return "next_day"
    if old.pending_removal is None and new.pending_removal is not None:
        return "start_card_upgrade" if new.pending_removal.card_upgrade else "start_removal"
    if old.pending_removal is not None and new.pending_removal is None:
        if old.pending_removal.card_upgrade is not None:  # plan step 22G
            return "upgrade_card" if new.remaining_ap < old.remaining_ap else "cancel_card_upgrade"
        return "remove_card" if new.remaining_ap < old.remaining_ap else "cancel_removal"
    unlocked = sum(slot.unlocked for section in old.sections for slot in section.slots)
    if sum(slot.unlocked for section in new.sections for slot in section.slots) > unlocked:
        return "unlock_slot"
    if len(new.owned_coach_upgrades) < len(old.owned_coach_upgrades):
        return "sell_coach"
    return "buy"


class PlaytestRecorder:
    """One run's playtest log while the RECORD PLAYTEST LOG setting is on."""

    def __init__(
        self, log: PlaytestLogFile, run_id: str, *,
        now: Callable[[], float] = time.monotonic,
        utc: Callable[[], datetime] = utc_now,
    ) -> None:
        self.log = log
        self.run_id = run_id
        self.clock = ActiveClock(now)
        self._utc = utc
        self.segment: _Segment | None = None
        self.last_state: FootballGameControllerState | None = None
        self.totals: dict[str, float] = {"active": 0.0, "wall": 0.0}
        self.kind_totals: Counter = Counter()
        self._restore: dict[str, Any] | None = None
        self._resumed = False
        self._activity: str | None = None  # what the last frame showed
        self.ended = False

    # -- starting ------------------------------------------------------------------

    @classmethod
    def start(
        cls, log: PlaytestLogFile, existed: bool, run_id: str,
        state: FootballGameControllerState, *, source: str,
        now: Callable[[], float] = time.monotonic,
        utc: Callable[[], datetime] = utc_now,
    ) -> "PlaytestRecorder":
        """Begin (``existed`` False) or continue (True) the run's log file.

        ``source``: "new" for a run that just started, "save" for one loaded from
        disk, "setting" when the switch was turned on mid-run.
        """
        recorder = cls(log, run_id, now=now, utc=utc)
        recorder.last_state = state
        fresh = source == "new" and not existed
        if existed:
            recorder._load_previous(log.events())
            recorder._write("resumed", source=source, **recorder._where(state))
        else:
            recorder._write(
                "run_start", format=PLAYTEST_LOG_FORMAT, run_id=run_id,
                difficulty=state.opponent_difficulty.value, app_version=game_version(),
                commit=source_commit(), resumed=not fresh, source=source,
                **recorder._where(state),
            )
        recorder._resumed = not fresh
        return recorder

    def _load_previous(self, events: list[dict[str, Any]]) -> None:
        for event in events:
            if event.get("event") in SEGMENT_EVENTS:
                self._count_totals(event.get("event"), event.get("active_seconds", 0),
                                   event.get("wall_seconds", 0))
        if events and events[-1].get("event") == "session_end":
            partial = events[-1].get("open_segment")
            self._restore = partial if isinstance(partial, dict) else None

    def _count_totals(self, kind: Any, active: Any, wall: Any) -> None:
        try:
            active, wall = float(active), float(wall)
        except (TypeError, ValueError):
            return
        self.totals["active"] += active
        self.totals["wall"] += wall
        self.kind_totals[str(kind)] += active

    @staticmethod
    def _where(state: FootballGameControllerState) -> dict[str, Any]:
        return {"phase": state.phase.value, "week": state.game_number}

    # -- per frame and per input -----------------------------------------------------

    def note_input(self) -> None:
        self.clock.note_input()

    def set_focused(self, focused: bool) -> None:
        self.clock.set_focused(focused)
        if focused:
            self.clock.note_input()  # clicking back into the window is input

    def observe(self, state: FootballGameControllerState | None, activity: str) -> None:
        """One frame: credit the time since the last frame, then note what shows now."""
        if self.ended:
            return
        self._tick()
        self._activity = activity
        if state is None or activity == OUTSIDE:
            return
        self.last_state = state
        key = segment_key(state, activity)
        if key is not None and (self.segment is None or key != self.segment.key):
            self._close_segment()
            self._open_segment(key, state)
        if self.segment is not None and key == self.segment.key:
            self._note_state(self.segment, state)

    def _tick(self) -> None:
        """Credit the time since the last frame to what was showing during it."""
        shown = self._activity
        active, wall = self.clock.advance(shown not in (None, PAUSED, OUTSIDE))
        segment = self.segment
        if segment is None or shown in (None, OUTSIDE):
            return
        segment.wall += wall
        if shown != PAUSED:
            segment.time[shown] = segment.time.get(shown, 0.0) + active

    def _open_segment(self, key: tuple[str, int], state: FootballGameControllerState) -> None:
        restore, self._restore = self._restore, None
        resumed, self._resumed = self._resumed, False
        if restore is not None and (restore.get("kind"), restore.get("week")) == key:
            try:
                self.segment = _Segment.from_partial(restore)
                return
            except (KeyError, TypeError, ValueError):
                pass
        kind, week = key
        segment = _Segment(kind, week, partial=resumed)
        if kind == "shop":
            shop = state.shop if state.shop is not None and state.shop.game_number == week else None
            segment.shop = _new_shop_totals(shop)
        if kind == "match":
            rival = state.opponent_team
            segment.info = {
                "rival": rival.name if rival is not None else state.opponent_name,
                "rival_id": rival.team_id if rival is not None else None,
                "difficulty": state.opponent_difficulty.value,
                "playoff_round": (state.playoff_round.name.lower()
                                  if state.playoff_round is not None else None),
            }
        self.segment = segment

    def _note_state(self, segment: _Segment, state: FootballGameControllerState) -> None:
        segment.last_state = state
        if segment.kind == "shop" and state.shop is not None \
                and state.shop.game_number == segment.week:
            if segment.shop.get("ap_start") is None:
                segment.shop["ap_start"] = state.shop.remaining_ap
            segment.shop["ap_left"] = state.shop.remaining_ap
            segment.shop["finished"] = state.shop.finished
        if segment.kind == "draft" and state.selected_coach_pair is not None:
            pair = state.selected_coach_pair
            segment.info["coach_pair"] = [pair.offense.coach_id, pair.defense.coach_id]

    # -- decisions -----------------------------------------------------------------

    def decision(self, old: FootballGameControllerState, new: FootballGameControllerState) -> None:
        if self.ended:
            return
        self.last_state = new
        segment = self.segment
        if segment is None:
            return
        segment.decisions[decision_kind(old, new)] += 1
        if (
            segment.kind == "shop" and old.phase is FootballRunPhase.PRE_MATCH_SHOP
            and old.shop is not None and old.shop.game_number == segment.week
        ):
            self._shop_change(segment, old.shop, new.shop)

    def _shop_change(self, segment: _Segment, old: FootballShopState,
                     new: FootballShopState | None) -> None:
        totals = segment.shop
        if totals.get("ap_start") is None:
            totals["ap_start"] = old.remaining_ap
        if new is None or new.game_number != old.game_number:
            return
        kept = {card.card_id for card in new.owned_coach_upgrades}
        for card in old.owned_coach_upgrades:
            if card.card_id not in kept:
                self._write("coach_sold", week=segment.week, day=old.day, card_id=card.card_id,
                            ap=new.remaining_ap - old.remaining_ap)
        # A Payday card pays back at once: count its price as spent and its payout apart.
        payouts = {
            card.card_id: old.payday_payout(card) for card in new.purchased_cards
            if card.payday is not None and card not in old.purchased_cards
        }
        spent = max(0, old.remaining_ap + sum(payouts.values()) - new.remaining_ap)
        totals["ap_spent"] += spent
        totals["ap_left"] = new.remaining_ap
        totals["finished"] = new.finished
        if new.day != old.day:
            totals["next_days"] += 1
            totals["next_day_ap"] += spent
            return
        upgrade = old.pending_removal.card_upgrade if old.pending_removal is not None else None
        if upgrade is not None and new.pending_removal is None and spent:
            # A card upgrade: the copy that gained it (plan step 22G).
            before = {c.copy_id: c for c in old.offensive_deck + old.defensive_deck}
            upgraded = [c.card_id for c in new.offensive_deck + new.defensive_deck
                        if c.copy_id in before and len(c.upgrades) > len(before[c.copy_id].upgrades)]
            if upgraded:
                totals["card_upgrades"].append(
                    {"upgrade": upgrade.value, "card_id": upgraded[0], "cost": spent})
        elif old.pending_removal is not None and new.pending_removal is None:
            old_copies = {c.copy_id: c.card_id for c in old.offensive_deck + old.defensive_deck}
            new_copies = {c.copy_id for c in new.offensive_deck + new.defensive_deck}
            removed = [card_id for copy_id, card_id in old_copies.items()
                       if copy_id not in new_copies]
            if removed:
                totals["removals"].append({"card_id": removed[0], "cost": spent})
        old_slots = {(slot.section, slot.slot_number): slot
                     for section in old.sections for slot in section.slots}
        bought: set[tuple[str, str]] = set()
        for section in new.sections:
            for slot in section.slots:
                before = old_slots.get((slot.section, slot.slot_number))
                if before is None:
                    continue
                if not before.unlocked and slot.unlocked:
                    totals["unlocks"].append({"section": slot.section.value,
                                              "slot": slot.slot_number,
                                              "cost": before.unlock_cost})
                card = slot.card
                if (
                    card is None or card.is_card_pick or before.purchased or not slot.purchased
                    or before.card is None or before.card.card_id != card.card_id
                    or (card.section.value, card.card_id) in bought
                ):
                    continue
                bought.add((card.section.value, card.card_id))
                totals["purchases"].append(_card_entry(card))
                if card.transfer is not None:
                    totals["transfers"].append({
                        "position": card.transfer.position.value,
                        "tier": card.transfer.tier.value,
                        "type_id": card.transfer.type_id, "cost": card.cost,
                    })
                if card.coach_upgrade_effect is not None:
                    totals["coach_upgrades"].append(card.card_id)
                if card.payday is not None:
                    self._write("payday", week=segment.week, day=old.day, card_id=card.card_id,
                                cost=card.cost, ap=payouts.get(card.card_id, 0))
                if card.sponsor is not None:
                    self._write("sponsor", week=segment.week, day=old.day,
                                position=card.sponsor.value, sponsors=len(new.sponsors))

    # -- closing segments and the run ------------------------------------------------

    def _close_segment(self) -> None:
        segment, self.segment = self.segment, None
        if segment is None:
            return
        event: dict[str, Any] = {
            "week": segment.week,
            "active_seconds": round(segment.active, 1),
            "wall_seconds": round(segment.wall, 1),
            "time": {name: round(value, 1) for name, value in segment.time.items()},
            "decisions": dict(segment.decisions),
            "partial": segment.partial,
        }
        if segment.kind == "draft":
            event.pop("week")
            event.update(segment.info)
        elif segment.kind == "shop":
            shop = dict(segment.shop)
            # Leftover AP carries over; only the last shop's is wasted.
            left = shop.get("ap_left") if shop.get("finished") else None
            last = segment.week >= FINAL_GAME_NUMBER
            shop["ap_saved"] = left if left is None or not last else 0
            shop["ap_wasted"] = left if left is None or last else 0
            event.update(shop)
            event["label"] = game_label(segment.week)
        elif segment.kind == "match":
            event.update(segment.info)
            event.update(self._match_result(segment))
        elif segment.kind == "bye":
            event["label"] = game_label(segment.week)
        self._count_totals(segment.kind, segment.active, segment.wall)
        self._write(segment.kind, **event)

    def _match_result(self, segment: _Segment) -> dict[str, Any]:
        state = segment.last_state
        match = state.match if state is not None else None
        data: dict[str, Any] = {"label": game_label(segment.week), "complete": False}
        if match is None:
            return data
        result = match.final_result
        complete = result is not None and result.completed and result.winner is not None
        stats = match_team_stats(match.match_events)
        data.update(
            complete=complete,
            score=[match.team_a_score, match.team_b_score],
            result=(("W" if result.winner is FootballTeamSide.TEAM_A else "L")
                    if complete else None),
            overtime=match.period > 2,
            tosses=toss_summary(match.match_events),
            overtime_rounds=overtime_rounds(match.match_events),
            teams={"human": stats[FootballTeamSide.TEAM_A].to_data(),
                   "rival": stats[FootballTeamSide.TEAM_B].to_data()},
        )
        return data

    def end_run(self, outcome: str | None = None) -> None:
        """The run is over (an ending, QUIT RUN, or replaced by a new run)."""
        if self.ended:
            return
        state = self.last_state
        if outcome is None:
            outcome = ENDED.get(state.phase, "quit") if state is not None else "quit"
        self._tick()
        self._close_segment()
        weeks = state.game_number if state is not None else 0
        active = self.totals["active"]
        self._write(
            "run_end", outcome=outcome,
            record=f"{state.wins}-{state.losses}" if state is not None else None,
            wins=state.wins if state is not None else 0,
            losses=state.losses if state is not None else 0,
            weeks_reached=weeks,
            byes=sum(game.outcome is FootballSeasonOutcome.BYE
                     for game in state.season_history) if state is not None else 0,
            active_minutes=round(active / 60, 2),
            wall_minutes=round(self.totals["wall"] / 60, 2),
            minutes_per_week=round(active / 60 / weeks, 2) if weeks else None,
            minutes_by_kind={kind: round(value / 60, 2)
                             for kind, value in self.kind_totals.items()},
        )
        self.ended = True

    def end_session(self) -> None:
        """The app is closing (or the switch was turned off) with the run unfinished."""
        if self.ended:
            return
        if self.last_state is not None and self.last_state.phase in ENDED:
            self.end_run()
            return
        self._tick()
        segment = self.segment
        self._write("session_end",
                    open_segment=segment.to_partial() if segment is not None else None,
                    **(self._where(self.last_state) if self.last_state is not None else {}))
        self.ended = True

    def _write(self, kind: str, **fields: Any) -> None:
        self.log.append({"event": kind, "utc": utc_stamp(self._utc()), **fields})
