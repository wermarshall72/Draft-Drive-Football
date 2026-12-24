"""How often does a season's shopping show each kind of offer? Plan step 29, part 2.

Seeded seasons of ten weekly shops with four slots a section, each looked at when it opens and
after one Next Day. Nothing is bought, so every coach stays open. Results:
docs/shop-build-balance.md.

    .venv/bin/python scripts/measure_shop_sightings.py --seasons 2000
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.measure_head_coaches import team
from src.engine.football_shop import FootballShop
from src.engine.football_shop_models import FootballShopSection


def _kind(card) -> str:
    if card is None:
        return "empty"
    if card.coach_upgrade_effect is not None:
        return "coach"
    if card.football_card is not None:
        return "plain card" if card.football_card.effect is None else "special version"
    if card.bonus_card is not None:
        return "bonus card"
    if card.is_card_pick:
        return "service"
    return "Payday" if card.payday is not None else "player upgrade" if card.upgrade is not None else "other"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seasons", type=int, default=2000)
    args = parser.parse_args()
    offers: Counter = Counter()  # how many a season, by kind
    seen: Counter = Counter()  # seasons a given coach showed up in
    items: Counter = Counter()
    for seed in range(args.seasons):
        shop = FootballShop(team("Shop"), seed=seed, game_number=1)
        coaches = set()
        for week in range(1, 11):
            for look in range(2):
                if look:
                    shop._remaining_ap = 99
                    shop.move_to_next_day()
                for section in FootballShopSection:
                    for slot in shop.state.section(section).slots:
                        if not slot.unlocked:
                            continue
                        kind = _kind(slot.card)
                        offers[kind] += 1
                        if kind == "coach":
                            coaches.add(slot.card.card_id)
                        elif kind in ("plain card", "special version"):
                            card = slot.card.football_card
                            items[card.family.value, getattr(card.effect, "value", "plain"),
                                  type(card).__name__] += 1
            if week < 10:
                shop.finish()
                shop.open_next_visit(week + 1)
        seen.update(coaches)
    print("| Offers a season | Number |\n|---|---|")
    for kind, count in offers.most_common():
        print(f"| {kind} | {count / args.seasons:.1f} |")
    shares = sorted(count / args.seasons for count in seen.values())
    print(f"\nDifferent coaches seen a season: {sum(shares):.1f}. A given coach shows up in "
          f"{shares[0]:.0%}-{shares[-1]:.0%} of seasons, {sum(shares) / len(shares):.0%} on average ({len(shares)} coaches).")
    plain = [count for (_f, effect, _k), count in items.items() if effect == "plain"]
    special = [count for (_f, effect, _k), count in items.items() if effect != "plain"]
    print(f"One plain play or call, any lead: {sum(plain) / len(plain) / args.seasons:.2f} a season; "
          f"one play in one special version: {sum(special) / len(special) / args.seasons:.2f}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
