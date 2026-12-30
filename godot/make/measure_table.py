"""Turns tests/measure.gd's scores into a table. Every team played the same matches, so each is compared match by match: with a team
without the item. An upgrade was given to four players at once, so it shows a quarter."""
import json
import sys
from math import sqrt

teams, rows = [], []
for line in sys.stdin:
    if line.startswith("TEAMS|"):
        teams = json.loads(line[6:])
    elif line.startswith("BY|"):
        rows.append(json.loads(line[3:]))
count = len(rows)
names = [name for _, name in teams]
print(f"{count} matches each. Without any: {100 * sum(row[0] > 0 for row in rows) / count:.1f}% wins")


def gap(numbers):
    mean = sum(numbers) / count
    return mean, 1.96 * sqrt((sum(n * n for n in numbers) / count - mean * mean) / count)


for i, (kind, name) in list(enumerate(teams))[1:]:
    plan = "THE PLAN FOR " + name.removesuffix(" WITH A PLAN")
    base = names.index(plan) if name.endswith(" WITH A PLAN") else 0
    wins, error = gap([100 * ((row[i] > 0) - (row[base] > 0)) for row in rows])
    points, close = gap([row[i] - row[base] for row in rows])
    share = 4 if kind in ("PLAYER", "DEFENDER") else 1
    wins, error, points, close = wins / share, error / share, points / share, close / share
    print(f"{kind:10} {name or 'PLAIN':36} wins {wins:+5.1f} (+/- {error:.1f})   points {points:+5.2f} (+/- {close:.2f})")
