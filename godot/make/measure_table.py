"""Turns tests/measure.gd's scores into a table. Every team played the same matches, so each is compared match by match: with a team
without the item. An upgrade was given to four players at once, so it shows a quarter."""
import json
import sys
from math import sqrt

teams, rows, drives, points_made, chances = [], [], [], [], {}
for line in sys.stdin:
    if line.startswith("TEAMS|"):
        teams = json.loads(line[6:])
    elif line.startswith("BY|"):
        rows.append(json.loads(line[3:]))
    elif line.startswith("DRIVES|"):
        drives += json.loads(line[7:])
    elif line.startswith("POINTS|"):
        points_made += json.loads(line[7:])
    elif line.startswith("CHANCES|"):
        for name, more in json.loads(line[8:]).items():
            chances[name] = [a + b for a, b in zip(chances.get(name, [0] * 5), more)]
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
    if name.endswith(" 70"):  # a stat is worth what it adds from 40 to 70
        low = names.index(name.replace(" 70", " 40"))
        wins, error = gap([100 * ((row[i] > 0) - (row[low] > 0)) for row in rows])
        print(f"{'':10} {name.replace(' 70', ' FROM 40 TO 70'):36} wins {wins:+5.1f} (+/- {error:.1f})")
if drives:
    mean = lambda numbers: sum(numbers) / len(numbers)
    full = drives[0][3]
    print(f"Without any: {mean([one[0] for one in drives]):.1f} plays in a rival drive ({mean([one[0] >= 8 for one in drives]):.0%} have 8 or more). Its leader starts with "
          f"{mean([one[1] for one in drives]) / full:.0%} of his stamina and ends with {mean([one[2] for one in drives]) / full:.0%}; {mean([one[2] == 0 for one in drives]):.0%} end with none")
    print(f"  {len(drives) / count:.1f} rival drives a match. Points: {mean([one[0] for one in points_made]):.1f} yours, {mean([one[1] for one in points_made]):.1f} theirs")
for name, (undoable, held, lost, held_then, used) in chances.items():
    print(f"CHALLENGE, {name}: in hand after {held / undoable:.0%} of the plays and kicks it could undo, and {held_then / lost:.0%} of those that lost the ball. {used / count:.2f} used a match")
