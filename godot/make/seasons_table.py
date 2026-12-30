"""Adds up the RUN lines of tests/season.gd, one block for each difficulty and player."""
import json
import sys
from collections import Counter, defaultdict
from math import sqrt

runs = defaultdict(list)
for line in sys.stdin:
    if line.startswith("RUN|"):
        _, level, player, *rest = line.strip().split("|")
        runs[["EASY", "STANDARD", "HARD"].index(level), level, player].append(rest)
for (_, level, player), all_runs in sorted(runs.items()):
    count = len(all_runs)
    ended = Counter(run[0] for run in all_runs)
    share = ended["CHAMPION"] / count
    won, played, spent = Counter(), Counter(), Counter()
    late = 0
    for _, _, _, results, _, bought in all_runs:
        for i, result in enumerate(results):
            if result != "B":
                played[i] += 1
                won[i] += result == "W"
        bought = json.loads(bought)
        late += "cards" in bought
        spent.update(bought)
    plays, cards = spent.pop("plays", 0), spent.pop("cards", 0)
    print(f"{level}, {player}: {count} runs. FIRED {100 * ended['FIRED'] / count:.0f}%, ELIMINATED {100 * ended['ELIMINATED'] / count:.0f}%, "
          f"CHAMPION {100 * share:.1f}% (+/- {196 * sqrt(share * (1 - share) / count):.1f})")
    print(f"  average record {sum(int(run[1]) for run in all_runs) / count:.1f}-{sum(int(run[2]) for run in all_runs) / count:.1f}, {100 * won.total() / played.total():.1f}% of all matches won")
    rate = lambda weeks: " ".join(f"{100 * won[i] / played[i]:.0f}" for i in weeks if played[i])
    print(f"  wins by week: {rate(range(10))} | playoffs: {rate(range(10, 13))}")
    total = sum(spent.values())
    print("  AP: " + ", ".join(f"{kind.replace('_', ' ')} {100 * ap / total:.0f}%" for kind, ap in spent.most_common()))
    if late:
        print(f"  in week 10: {plays / late:.1f} special plays in a deck of {cards / late:.1f}")
