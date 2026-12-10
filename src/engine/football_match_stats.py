"""Per-team snap and drive totals read from a match's recorded events.

Pure and read-only: used by the opt-in playtest log and by
``scripts/measure_football_balance.py --season`` so real and simulated games
are measured the same way. Nothing here touches a random stream.

* A **snap** is an offensive-play event with a play result that is not a
  two-point try and was not overturned by a Challenge. Incomplete passes and
  interceptions gain 0 yards; a fumble keeps the yards gained before it.
* A **drive** starts at each defense-call event (one per drive) and runs to
  the next one; its offense is the team with the ball when the call is made.
  Its points are the offense's score change over the drive (conversions
  included, overturned scores excluded).
* A **three-and-out** is a drive that earned no first down and ended in a
  punt or a turnover on downs.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src.engine.football import FootballMatchEvent
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballFourthDownAction,
    FootballTeamSide,
    FootballTurnoverType,
    OFFENSIVE_PLAY_FAMILIES,
    OffensivePlayAction,
    PASS_FAMILIES,
)

# Gain buckets (yards per snap), in report order.
GAIN_BUCKETS = ("loss", "0-5", "6-14", "15-19", "20+")


def gain_bucket(yards: float) -> str:
    if yards < 0:
        return "loss"
    if yards < 6:
        return "0-5"
    if yards < 15:
        return "6-14"
    if yards < 20:
        return "15-19"
    return "20+"


def snap_yards(event: FootballMatchEvent) -> float:
    """Yards credited to the offense for one snap (0 for incompletions and interceptions)."""
    result = event.play_result
    assert result is not None
    if result.incomplete:
        return 0.0
    if result.turnover:
        interception = (
            result.turnover_type is FootballTurnoverType.INTERCEPTION
            if result.turnover_type is not None
            else OFFENSIVE_PLAY_FAMILIES[result.offensive_play] in PASS_FAMILIES
        )
        if interception:
            return 0.0
    return result.yards_gained


@dataclass
class TeamMatchStats:
    """One team's offense in one or more games (totals; rates are properties)."""

    games: int = 0
    snaps: int = 0
    yards: float = 0.0
    buckets: dict[str, int] = field(default_factory=lambda: dict.fromkeys(GAIN_BUCKETS, 0))
    incompletions: int = 0
    breakaways: int = 0
    turnovers: int = 0
    drives: int = 0
    touchdown_drives: int = 0
    field_goal_drives: int = 0
    drive_points: int = 0
    three_and_outs: int = 0
    punts: int = 0

    @property
    def yards_per_snap(self) -> float:
        return self.yards / self.snaps if self.snaps else 0.0

    @property
    def scoring_drives(self) -> int:
        return self.touchdown_drives + self.field_goal_drives

    @property
    def scoring_drive_rate(self) -> float:
        return self.scoring_drives / self.drives if self.drives else 0.0

    @property
    def points_per_drive(self) -> float:
        return self.drive_points / self.drives if self.drives else 0.0

    @property
    def three_and_out_rate(self) -> float:
        return self.three_and_outs / self.drives if self.drives else 0.0

    def bucket_shares(self) -> dict[str, float]:
        return {name: (count / self.snaps if self.snaps else 0.0)
                for name, count in self.buckets.items()}

    def add(self, other: "TeamMatchStats") -> None:
        for name in ("games", "snaps", "yards", "incompletions", "breakaways", "turnovers",
                     "drives", "touchdown_drives", "field_goal_drives", "drive_points",
                     "three_and_outs", "punts"):
            setattr(self, name, getattr(self, name) + getattr(other, name))
        for name, count in other.buckets.items():
            self.buckets[name] = self.buckets.get(name, 0) + count

    def to_data(self) -> dict:
        """JSON-ready totals plus the derived rates."""
        return {
            "snaps": self.snaps,
            "yards": round(self.yards, 1),
            "yards_per_snap": round(self.yards_per_snap, 2),
            "gains": dict(self.buckets),
            "incompletions": self.incompletions,
            "breakaways": self.breakaways,
            "turnovers": self.turnovers,
            "drives": self.drives,
            "touchdown_drives": self.touchdown_drives,
            "field_goal_drives": self.field_goal_drives,
            "scoring_drives": self.scoring_drives,
            "drive_points": self.drive_points,
            "points_per_drive": round(self.points_per_drive, 2),
            "three_and_outs": self.three_and_outs,
            "punts": self.punts,
        }


def _score(event: FootballMatchEvent, side: FootballTeamSide) -> int:
    return event.team_a_score if side is FootballTeamSide.TEAM_A else event.team_b_score


def match_team_stats(
    events: tuple[FootballMatchEvent, ...] | list[FootballMatchEvent],
) -> dict[FootballTeamSide, TeamMatchStats]:
    """Both teams' offensive totals for one match's events."""
    events = tuple(events)
    overturned = {seq for event in events for seq in event.reverses_event_sequences}
    stats = {side: TeamMatchStats(games=1) for side in FootballTeamSide}
    starts = [index for index, event in enumerate(events)
              if isinstance(event.action, DefensiveSchemeAction)]
    for number, start in enumerate(starts):
        end = starts[number + 1] if number + 1 < len(starts) else len(events)
        offense = events[start].possession
        team = stats[offense]
        team.drives += 1
        first_down = False
        punted = on_downs = False
        for event in events[start + 1:end]:
            action = event.action
            if action is FootballFourthDownAction.PUNT:
                punted = True
                team.punts += 1
                continue
            result = event.play_result
            if (
                not isinstance(action, OffensivePlayAction)
                or result is None
                or result.conversion_attempt
                or event.sequence in overturned
            ):
                continue
            yards = snap_yards(event)
            team.snaps += 1
            team.yards += yards
            team.buckets[gain_bucket(yards)] += 1
            team.incompletions += result.incomplete
            team.breakaways += result.breakaway
            team.turnovers += result.turnover
            on_downs = on_downs or result.turnover_on_downs
            if (
                event.possession is offense and event.down == 1
                and not result.turnover and not result.points_scored
            ):
                first_down = True
        last = events[end - 1]
        points = _score(last, offense) - _score(events[start], offense)
        team.drive_points += max(0, points)
        if points >= 6:
            team.touchdown_drives += 1
        elif points >= 3:
            team.field_goal_drives += 1
        elif not first_down and (punted or on_downs):
            team.three_and_outs += 1
    return stats
