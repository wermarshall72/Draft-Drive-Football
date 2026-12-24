"""Summarize playtest logs into a plain-text report to paste back.

Usage:
    python scripts/summarize_playtest_log.py <log file or folder>

A folder summarizes every ``*.jsonl`` log in it (one run per file), then adds a
combined line when there is more than one. The logs come from Settings >
RECORD PLAYTEST LOG (``<app-data>/playtest/``; see docs/playtest-checklist.md).
Standard library only, so it runs from any folder.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

GOAL_MINUTES = (15, 30)
GAIN_BUCKETS = ("loss", "0-5", "6-14", "15-19", "20+")
MATCH_TIME = (
    ("offense_call", "Choosing plays"),
    ("defense_call", "Defense calls"),
    ("other_decision", "Other decisions"),
    ("replay", "Replays"),
    ("result_box", "Drive result boxes"),
    ("result_screen", "Result screens"),
)
# Match time that shorter halves would shrink (everything but the result screen).
# The game has used 12-minute halves since strategy step 6; this projection only
# applies to logs recorded with the old 15-minute halves.
ON_FIELD = ("offense_call", "defense_call", "other_decision", "replay", "result_box")
REGULATION_HALF_SECONDS = 900
SHORT_HALF_SECONDS = 720


def read_events(path: Path) -> list[dict]:
    events = []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as error:
        print(f"Could not read {path.name}: {error}", file=sys.stderr)
        return events
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue  # a line cut short by a crash
        if isinstance(event, dict) and isinstance(event.get("event"), str):
            events.append(event)
    return events


def _num(value, default: float = 0.0) -> float:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) \
        else default


def _minutes(seconds: float) -> str:
    return f"{seconds / 60:.1f}"


def _pct(part: float, whole: float) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "-"


def _merge_segments(events: list[dict], kind: str) -> list[dict]:
    """One entry per segment; a segment logged twice (e.g. a crash) keeps the later one."""
    by_key: dict = {}
    for event in events:
        if event.get("event") == kind:
            by_key[event.get("week", 0)] = event
    return [by_key[key] for key in sorted(by_key, key=lambda k: (k is None, k))]


class RunSummary:
    def __init__(self, name: str, events: list[dict]) -> None:
        self.name = name
        self.events = events
        self.start = next((e for e in events if e["event"] == "run_start"), {})
        self.end = next((e for e in reversed(events) if e["event"] == "run_end"), None)
        self.draft = next((e for e in reversed(events) if e["event"] == "draft"), None)
        self.shops = _merge_segments(events, "shop")
        self.matches = _merge_segments(events, "match")
        self.byes = _merge_segments(events, "bye")
        self.resumes = sum(e["event"] == "resumed" for e in events)

    def shop_notes(self, week) -> list[str]:
        """The week's coach sales, Payday payouts, and new Sponsors (plan step 22K)."""
        notes = []
        for event in self.events:
            if event.get("week") != week:
                continue
            if event.get("event") == "coach_sold":
                notes.append(f"sold {event.get('card_id')} (+{event.get('ap')} AP)")
            elif event.get("event") == "payday":
                notes.append(f"{event.get('card_id')} (+{event.get('ap')} AP)")
            elif event.get("event") == "sponsor":
                notes.append(f"{event.get('position')} sponsor")
        return notes

    @property
    def segments(self) -> list[dict]:
        return ([self.draft] if self.draft else []) + self.shops + self.matches + self.byes

    def active(self, segments=None) -> float:
        return sum(_num(s.get("active_seconds")) for s in (segments or self.segments))

    def wall(self, segments=None) -> float:
        return sum(_num(s.get("wall_seconds")) for s in (segments or self.segments))

    def match_time(self, key: str) -> float:
        return sum(_num(m.get("time", {}).get(key)) for m in self.matches)


def _goal_note(minutes: float, finished: bool) -> str:
    low, high = GOAL_MINUTES
    if minutes > high:
        return f"OVER the {low}-{high} minute goal"
    if minutes < low:
        return (f"under the {low}-{high} minute goal" if finished
                else f"so far (goal {low}-{high} minutes for a whole run)")
    return f"inside the {low}-{high} minute goal"


def _team(match: dict, side: str = "human") -> dict:
    team = match.get("teams", {}).get(side)
    return team if isinstance(team, dict) else {}


def _rate(numerator: float, denominator: float) -> str:
    return f"{numerator / denominator:.2f}" if denominator else "-"


def _gain_cells(totals: dict, snaps: float) -> str:
    return " ".join(f"{_pct(_num(totals.get(name)), snaps):>5}" for name in GAIN_BUCKETS)


def _sum_teams(matches: list[dict], side: str) -> dict:
    total = {"snaps": 0, "yards": 0.0, "drives": 0, "scoring_drives": 0, "drive_points": 0.0,
             "three_and_outs": 0, "breakaways": 0, "turnovers": 0,
             "gains": dict.fromkeys(GAIN_BUCKETS, 0)}
    for match in matches:
        team = _team(match, side)
        total["snaps"] += _num(team.get("snaps"))
        total["yards"] += _num(team.get("yards"))
        total["drives"] += _num(team.get("drives"))
        total["scoring_drives"] += _num(team.get("scoring_drives"))
        total["drive_points"] += _num(team.get("drive_points"),
                                      _num(team.get("points_per_drive")) * _num(team.get("drives")))
        total["three_and_outs"] += _num(team.get("three_and_outs"))
        total["breakaways"] += _num(team.get("breakaways"))
        total["turnovers"] += _num(team.get("turnovers"))
        for name in GAIN_BUCKETS:
            total["gains"][name] += _num(team.get("gains", {}).get(name))
    return total


def _team_line(label: str, total: dict) -> str:
    snaps, drives = total["snaps"], total["drives"]
    return (f"{label:<14} {_rate(total['yards'], snaps):>8} {_pct(total['scoring_drives'], drives):>8}"
            f" {_rate(total['drive_points'], drives):>7} {_pct(total['three_and_outs'], drives):>6}"
            f"  {_gain_cells(total['gains'], snaps)}"
            f"  {int(total['breakaways']):>3} {int(total['turnovers']):>3}")


def summarize(run: RunSummary) -> list[str]:
    out: list[str] = []
    start, end = run.start, run.end
    out.append(f"=== PLAYTEST RUN {run.name} ===")
    coaches = (run.draft or {}).get("coach_pair")
    version = start.get("app_version", "?")
    if start.get("commit"):
        version += f" ({start['commit']})"
    if end:
        outcome = f"{end.get('outcome')} {end.get('record', '')}, reached week {end.get('weeks_reached')}"
    else:
        outcome = "not finished (no run_end yet)"
    out.append(f"Difficulty: {start.get('difficulty', '?')} | Coaches: "
               f"{' / '.join(coaches) if coaches else '?'} | Result: {outcome}")
    out.append(f"Game version {version} | Sessions resumed: {run.resumes}"
               + (" | Log joined mid-run" if start.get("resumed") else ""))
    partial = sum(bool(s.get("partial")) for s in run.segments)
    if partial:
        out.append(f"Note: {partial} segment(s) were only partly timed (resumed after a crash "
                   "or the log was turned on mid-run).")

    active, wall = run.active(), run.wall()
    out.append("")
    out.append("TIME")
    out.append(f"  Active {_minutes(active)} min, wall {_minutes(wall)} min: "
               f"{_goal_note(active / 60, end is not None)}")
    shop_active, match_active = run.active(run.shops) if run.shops else 0.0, \
        run.active(run.matches) if run.matches else 0.0
    draft_active = _num((run.draft or {}).get("active_seconds"))
    out.append(f"  Draft {_minutes(draft_active)} min | Shops {_minutes(shop_active)} min "
               f"({len(run.shops)} visits, {_minutes(shop_active / max(1, len(run.shops)))} each) | "
               f"Matches {_minutes(match_active)} min ({len(run.matches)} matches, "
               f"{_minutes(match_active / max(1, len(run.matches)))} each)")
    weeks = (end or {}).get("weeks_reached") or max(
        [m.get("week", 0) for m in run.matches + run.shops] or [0])
    if weeks:
        out.append(f"  Minutes per week: {active / 60 / weeks:.1f} active over {weeks} weeks")

    if run.matches:
        out.append("")
        out.append("INSIDE MATCHES (active minutes, share of match time)")
        cells = [f"{label} {_minutes(run.match_time(key))} ({_pct(run.match_time(key), match_active)})"
                 for key, label in MATCH_TIME]
        out.append("  " + " | ".join(cells[:3]))
        out.append("  " + " | ".join(cells[3:]))
        decisions: dict[str, float] = {}
        for match in run.matches:
            for kind, count in match.get("decisions", {}).items():
                if kind == "open_next_shop":
                    continue  # the result screen's button, not a match decision
                decisions[kind] = decisions.get(kind, 0) + _num(count)
        if decisions:
            per = ", ".join(f"{kind.replace('_', ' ')} {count / len(run.matches):.1f}"
                            for kind, count in sorted(decisions.items(), key=lambda i: -i[1]))
            out.append(f"  Decisions per match: {per}")
            calls = decisions.get("offensive_play", 0)
            if calls:
                out.append(f"  Seconds per play call: {run.match_time('offense_call') / calls:.1f}")
            defense = decisions.get("defense_call", 0)
            if defense:
                out.append(f"  Seconds per defense call: "
                           f"{run.match_time('defense_call') / defense:.1f}")

        out.append("")
        out.append("PER WEEK (your offense; gains are shares of your snaps)")
        out.append(f"{'Wk':<3} {'Res':<4} {'Score':<7} {'Rival':<22} {'Yds/snap':>8} {'ScorDr':>7}"
                   f" {'Pts/dr':>6}  " + " ".join(f"{b:>5}" for b in GAIN_BUCKETS) + "   Min")
        for match in run.matches:
            team = _team(match)
            score = match.get("score") or ["?", "?"]
            result = (match.get("result") or "-") + ("/OT" if match.get("overtime") else "")
            rival = f"{match.get('rival', '?')} ({str(match.get('difficulty', '?'))[:1].upper()})"
            snaps = _num(team.get("snaps"))
            out.append(
                f"{match.get('week', '?'):<3} {result:<4} {f'{score[0]}-{score[1]}':<7} "
                f"{rival[:22]:<22} {_num(team.get('yards_per_snap')):>8.2f} "
                f"{_pct(_num(team.get('scoring_drives')), _num(team.get('drives'))):>7} "
                f"{_num(team.get('points_per_drive')):>6.2f}  "
                f"{_gain_cells(team.get('gains', {}), snaps)}  {_minutes(_num(match.get('active_seconds'))):>4}"
            )
        for bye in run.byes:
            out.append(f"{bye.get('week', '?'):<3} BYE")
        out.append("")
        out.append("TOTALS       Yds/snap ScorDr%  Pts/dr  3&out  "
                   + " ".join(f"{b:>5}" for b in GAIN_BUCKETS) + "  Brk  TO")
        early = [m for m in run.matches if _num(m.get("week")) <= 3]
        out.append(_team_line("You, all", _sum_teams(run.matches, "human")))
        if early:
            out.append(_team_line("You, wk 1-3", _sum_teams(early, "human")))
        out.append(_team_line("Rivals, all", _sum_teams(run.matches, "rival")))
        if early:
            out.append(_team_line("Rivals, wk 1-3", _sum_teams(early, "rival")))

    if run.shops:
        out.append("")
        out.append("SHOPS")
        out.append(f"{'Wk':<3} {'AP':>3} {'Spent':>5} {'Saved':>5} {'Wasted':>6} {'Buys':>4} {'NextDay':>7}"
                   f" {'Unlock':>6} {'Remove':>6}  {'Min':>4}  Transfers / coaches / sales / Paydays / Sponsors")
        wasted_total = 0.0
        wasted_visits = 0
        transfers, coach = [], []
        for shop in run.shops:
            # Logs from before AP carried over have no "ap_saved": all of it was wasted.
            wasted, saved = shop.get("ap_wasted"), shop.get("ap_saved")
            if isinstance(wasted, (int, float)):
                wasted_total += wasted
                wasted_visits += 1
            names = [f"{t.get('position')} {t.get('tier')}" for t in shop.get("transfers", [])]
            names += list(shop.get("coach_upgrades", []))
            names += run.shop_notes(shop.get("week"))
            transfers += [f"wk{shop.get('week')} {t.get('position')} {t.get('tier')} "
                          f"({' + '.join(t.get('perks', [])) or t.get('type_id')})" for t in shop.get("transfers", [])]
            coach += [f"wk{shop.get('week')} {card}" for card in shop.get("coach_upgrades", [])]
            out.append(
                f"{shop.get('week', '?'):<3} {shop.get('ap_start', '?'):>3} "
                f"{shop.get('ap_spent', '?'):>5} "
                f"{saved if saved is not None else '-':>5} "
                f"{wasted if wasted is not None else '-':>6} {len(shop.get('purchases', [])):>4} "
                f"{shop.get('next_days', 0):>7} {len(shop.get('unlocks', [])):>6} "
                f"{len(shop.get('removals', [])):>6}  {_minutes(_num(shop.get('active_seconds'))):>4}"
                f"  {', '.join(names) if names else ''}"
            )
        out.append(f"  AP wasted per visit: {wasted_total / wasted_visits:.1f}" if wasted_visits
                   else "  AP wasted per visit: -")
        out.append(f"  Transfers: {', '.join(transfers) if transfers else 'none'}")
        out.append(f"  Coach upgrades: {', '.join(coach) if coach else 'none'}")

    out.append("")
    out.extend(too_long_section(run))
    return out


def too_long_section(run: RunSummary) -> list[str]:
    total = run.active()
    replay = run.match_time("replay")
    on_field = sum(run.match_time(key) for key in ON_FIELD)
    share = 1 - SHORT_HALF_SECONDS / REGULATION_HALF_SECONDS
    lines = ["IF TOO LONG (estimates from this log's measured split)"]
    for speed in (1.5, 2.0):
        saved = replay * (1 - 1 / speed)
        lines.append(f"  Replays {speed:g}x faster: saves {_minutes(saved)} min "
                     f"-> {_minutes(total - saved)} min total")
    saved = on_field * share
    lines.append(f"  12-minute halves (logs from 15-minute builds only): about {share:.0%} fewer snaps, saves "
                 f"{_minutes(saved)} min -> {_minutes(total - saved)} min total")
    both = replay * 0.5 * (1 - share) + on_field * share
    lines.append(f"  Both 2x replays and 12-minute halves: saves {_minutes(both)} min "
                 f"-> {_minutes(total - both)} min total")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", type=Path, help="a playtest .jsonl file or a folder of them")
    args = parser.parse_args(argv)
    path: Path = args.path.expanduser()
    files = sorted(path.glob("*.jsonl")) if path.is_dir() else [path]
    if not files or not all(f.is_file() for f in files):
        print(f"No playtest logs found at {path}.", file=sys.stderr)
        return 1
    runs = [RunSummary(f.name, read_events(f)) for f in files]
    for index, run in enumerate(runs):
        if index:
            print()
        print("\n".join(summarize(run)))
    if len(runs) > 1:
        active = sum(r.active() for r in runs)
        finished = [r for r in runs if r.end]
        print()
        print(f"=== ALL {len(runs)} RUNS === active {_minutes(active)} min total, "
              f"{_minutes(active / len(runs))} min per run; {len(finished)} finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
