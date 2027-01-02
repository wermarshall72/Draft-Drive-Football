"""Adds up the HAND lines of tests/first_hand.gd: how often a first hand leaves only one possible scheme, by week (11 to 13 are the playoffs)."""
import json
import sys
from collections import defaultdict

weeks = defaultdict(lambda: [0, 0, 0, 0])
for line in sys.stdin:
    if line.startswith("HAND|"):
        for week, counts in json.loads(line[5:]).items():
            weeks[week] = [a + b for a, b in zip(weeks[week], counts)]
drives, windows, everything, left = map(sum, zip(*weeks.values()))
print(f"{drives} first hands. Only one scheme possible from the windows alone: {100 * windows / drives:.0f}%, with the chances too: {100 * everything / drives:.0f}%. "
      f"Schemes the windows leave, on average: {left / drives:.2f}")
print("  windows, by week: " + " ".join(f"{100 * one[1] / one[0]:.0f}" for _, one in sorted(weeks.items())))
