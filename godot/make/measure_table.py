"""Turns tests/measure.gd's wins into a table. Every team played the same matches, so each is compared match by match."""
import sys
from math import sqrt

won = {}
for line in sys.stdin:
    if line.startswith("WON|"):
        _, kind, name, wins = line.strip().split("|")
        won[kind, name] = [int(one) for one in wins]
base = won.pop(("", "NOTHING"))
count = len(base)
print(f"{count} matches each. With nothing: {100 * sum(base) / count:.1f}% wins")
for kind in ("LEVEL", "HEAD", "ASSISTANT", "PERK", "CARD", "PLAYER", "DEFENDER"):
    rows = []
    for (which, name), wins in won.items():
        if which == kind:
            gaps = [a - b for a, b in zip(wins, base)]
            mean = sum(gaps) / count
            error = 1.96 * sqrt((sum(g * g for g in gaps) / count - mean * mean) / count)
            rows.append((100 * mean, 100 * error, name))
    for mean, error, name in sorted(rows, reverse=True):
        flag = "  over 7" if mean > 7 else "  almost nothing" if abs(mean) < 1 else ""
        print(f"{kind:10} {name:28} {mean:+5.1f}  (+/- {error:.1f}){flag}")
