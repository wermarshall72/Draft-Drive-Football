"""Short simulations of the practice match's real engine, for tuning (docs/rules/practice-match.md).

.venv/bin/python scripts/measure_practice_match.py [--games 1500]

GOOD is a careful person: the best card by its shown numbers and the down, sensible kicks, and a
rested scheme of the type the rival's label names. Drives cut off by the clock don't count in TD%. BLIND is GOOD without the rival's scheme in its numbers. RANDOM picks cards and schemes blindly but
kicks sensibly. Runs on several cores; the default takes well under a minute.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from random import Random

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engine import practice_ai as ai  # noqa: E402
from src.engine.football_enums import FootballCardFamily as F  # noqa: E402
from src.engine.practice_match import DriveEnd, Phase, PracticeMatch, Side  # noqa: E402
from src.engine.practice_rules import LEADS  # noqa: E402
from src.engine.practice_teams import BALANCED, PASS, RUN, make_team, pick_rival  # noqa: E402

ONE_PLAY = {family: make_team(f"only-{family.value}", family.label, {
    family: (None,) * 8, **{other: (None,) for other in list(F) if other is not family and other.is_run != family.is_run}})
    for family in F}


def good_card(match: PracticeMatch, blind: bool = False):
    left = 5 - match.down

    def worth(card):
        reach = sum(yards >= match.to_go for yards in range(card.low, card.high + 1)) / (card.high - card.low + 1)
        reach *= (100 - card.turnover - card.miss - card.loss) / 100
        value = ai.expected_gain(card) + (3 + match.down) * reach
        if match.down >= 3:
            value -= 1.5 * (1 - reach) * max(0, match.to_go - card.average) / left
        return value
    if blind:  # as if the cards didn't count the rival's scheme and defenders
        shown = max(match._read_hand(Side.YOU, blind=True), key=worth)
        return next(card for card in match.hand() if card.card == shown.card)
    return max(match.hand(), key=worth)


def play_match(team, seed: int, style, bonus: int = 0, tells: Counter | None = None) -> tuple[PracticeMatch, int]:
    if bonus:
        team = replace(team, power={**team.power, **{p: team.power[p] + bonus for p in LEADS.values()}})
    match, rng, choices = PracticeMatch(team, pick_rival(seed), seed), Random(f"user-{seed}"), 0
    while match.phase is not Phase.OVER:
        choices += 1
        if match.phase is Phase.KICK:
            match.kick()
        elif match.phase is Phase.SCHEME:
            options = [s for s in match.schemes() if style == "random" or s.family.is_run is match.rival.run_heavy]
            best = max(s.stops for s in options)
            match.choose_scheme(rng.choice([s for s in options if style == "random" or s.stops == best]).family)
        else:
            lead = match.score[0] - match.score[1]
            now = (match.spot, match.game_clock_seconds, match.period, lead)
            kick = "field_goal" if match.can_field_goal() and ai.last_chance_kick(*now) else (
                ai.fourth_down(match.spot, match.to_go, *now[1:]) if match.down == 4 else "go")
            if kick == "field_goal" and match.can_field_goal():
                match.field_goal()
            elif kick == "punt":
                match.punt()
            else:
                hand = match.hand()
                if tells is not None and match.down == 1 and (not match.events or match.events[-1].side is not Side.YOU or match.events[-1].kind != "play"):
                    tells["first hands"] += 1
                    # Further than a rival's best or worst defender can push a box alone: it must be the scheme.
                    fair = {c.card: c.push for c in match._read_hand(Side.YOU, blind=True)}
                    tells["gives it away"] += any(abs(c.push - fair[c.card]) > 2 for c in hand)
                if style == "random":
                    card = rng.choice(hand)
                elif isinstance(style, F):  # one play whenever it is in the hand
                    card = next((c for c in hand if c.card.family is style), None) or rng.choice(hand)
                elif style == "blind":
                    card = good_card(match, blind=True)
                else:
                    card = good_card(match)
                match.play(card.card.copy_id)
    return match, choices


def batch(job) -> Counter:
    team, seeds, style, bonus = job
    total: Counter = Counter()
    for seed in seeds:
        match, choices = play_match(team, seed, style, bonus, total)
        you, rival = match.score
        runs = [e.family.is_run for e in match.events if e.side is Side.RIVAL and e.kind == "play"]
        blitzes = [family.is_run for family in match._rival_past]
        total["run label true"] += 2 * runs.count(match.rival.run_heavy) > len(runs)
        total["blitz label true"] += 2 * blitzes.count(match.rival.blitz_heavy) > len(blitzes)
        total["own type"] += runs.count(match.rival.run_heavy)
        total["own scheme"] += blitzes.count(match.rival.blitz_heavy)
        total["schemes"] += len(blitzes)
        total.update(games=1, wins=you > rival, ties=you == rival, you=you, rival=rival, choices=choices)
        for event in match.events:
            if event.kind == "punt" and event.side is Side.RIVAL:
                continue  # counted by its "punt_next"
            name = event.side.value
            total[f"{name}-plays"] += event.kind == "play"
            total[f"{name}-yards"] += event.yards
            if event.end and event.kind != "kickoff" and event.end not in (DriveEnd.HALF, DriveEnd.GAME):
                total[f"{name}-drives"] += 1
                total[f"{name}-td"] += event.end is DriveEnd.TOUCHDOWN
                total[f"{name}-fg"] += event.end is DriveEnd.FIELD_GOAL
    return total


def run(jobs: dict, games: int) -> dict:
    with ProcessPoolExecutor(6) as pool:
        parts = {name: [pool.submit(batch, (team, range(start, min(games, start + 100)), style, bonus))
                        for start in range(0, games, 100)] for name, (team, style, bonus) in jobs.items()}
        return {name: sum((part.result() for part in futures), Counter()) for name, futures in parts.items()}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=1500)
    games = parser.parse_args().games
    jobs = {f"{t.name} good": (t, "good", 0) for t in (BALANCED, RUN, PASS)}
    jobs |= {f"{t.name} random": (t, "random", 0) for t in (BALANCED, RUN, PASS)}
    jobs["BALANCED blind"] = (BALANCED, "blind", 0)
    jobs |= {f"BALANCED good {n:+d} power": (BALANCED, "good", n) for n in (-10, 10, 20, 50)}
    jobs |= {f"only {f.label}": (ONE_PLAY[f], f, 0) for f in F}
    print(f"{games} games each, about +/-{100 / games ** .5:.1f} points on a win rate; a tie is half a win")
    print(f"{'':26}  win%  tie%  you  riv  TD%you TD%riv FG%you FG%riv  yds/play  drives  plays")
    results = run(jobs, games)
    for name, t in results.items():
        n, dy, dr = t["games"], t["you-drives"], t["rival-drives"]
        print(f"{name:26} {100 * (t['wins'] + t['ties'] / 2) / n:5.1f} {100 * t['ties'] / n:5.1f} {t['you'] / n:5.1f}"
              f"{t['rival'] / n:5.1f} {100 * t['you-td'] / dy:6.1f} {100 * t['rival-td'] / dr:6.1f}"
              f" {100 * t['you-fg'] / dy:6.1f} {100 * t['rival-fg'] / dr:6.1f}   {t['you-yards'] / t['you-plays']:.1f}"
              f" {t['rival-yards'] / t['rival-plays']:.1f}   {(dy + dr) / n:.1f}  {t['you-plays'] / n:.0f}+{t['rival-plays'] / n:.0f}")
    t = results["BALANCED good"]
    print(f"rival calls its label's play {100 * t['own type'] / t['rival-plays']:.0f}%, scheme {100 * t['own scheme'] / t['schemes']:.0f}%;"
          f" label true in {100 * t['run label true'] / t['games']:.1f}% and {100 * t['blitz label true'] / t['games']:.1f}% of matches")
    print(f"the first hand of a drive gives the rival's scheme away {100 * t['gives it away'] / t['first hands']:.0f}% of the time")


if __name__ == "__main__":
    main()
