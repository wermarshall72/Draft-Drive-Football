# The four head coaches: first measurements (plan step 26, 2026-12-24)

Starting values, so every coach helps about the same. Step 33 does the real balancing. Rules:
[rules/shop.md](rules/shop.md#head-coaches).

## How

`scripts/measure_head_coaches.py`: two equal teams with the starting decks and no player perks. One
team has one coach, the teams swap who starts, and the computer plays both. 6,000 games a row, so
the margin of error is ±1.3 points: a gap of less than about 2 points may be luck.

    SDL_VIDEODRIVER=dummy PYTHONPATH=. .venv/bin/python scripts/measure_head_coaches.py --games 6000

## Win rates

"Worked" is how many plays a game it helped on (for Takeaways, every takeaway, even ones that would have happened anyway).

| Coach | Value | Win rate (±1.3) | Worked per game |
|---|---|---|---|
| No coach | | 50.2% | |
| Run Heavy | +2 yards | 58.5% | 16.6 |
| Takeaways | +1 point | 58.2% | 0.9 |
| Many Plays | +2 yards | 57.3% | 13.5 |
| Same Call, repeating on purpose | −2 yards | 55.6% | 6.1 |
| Same Call, calls picked at random | −2 yards | 53.1% | 3.2 |

All four are inside the 55-59% goal, 2.9 points apart, when Same Call is played the way it asks.
**Not reached:** Same Call played by chance wins only 53.1%. The computer picks calls without
thinking of the coach, so a rival with Same Call gets this smaller help until step 32.

* **Changed after measuring:** Takeaways from 3 points to 1. At 3 it won 69.5%: a takeaway ends a
  drive and starts one of yours.
* **Tried and put back:** Same Call at 3 yards won 58.6% on purpose and 54.7% by chance, but a deck
  built for it then gained 15 to 19 points, more than any other coach's best (12).

## Three builds each

`--builds`: the deck and two player perks that suit the coach, against a plain starting team, without
and then with the coach. 3,000 games a row, ±1.8 points.

| Coach | Build | Without | With | Adds |
|---|---|---|---|---|
| Run Heavy | Power runs: inside runs led by the RB and OL | 54.3% | 66.4% | +12.1 |
| Run Heavy | Run first: half runs, half short passes, and the clock | 49.0% | 58.4% | +9.4 |
| Run Heavy | Speed: outside runs, red-zone and grows cards | 52.9% | 59.4% | +6.5 |
| Many Plays | Two stars: the RB and WR lead all four plays | 52.0% | 59.2% | +7.2 |
| Many Plays | Pass spread: three short, three deep, two runs | 53.1% | 59.1% | +5.9 |
| Many Plays | One of each: all four plays, a Wild Card | 58.2% | 63.8% | +5.6 |
| Takeaways | Shapeshifter: a new call every drive | 60.4% | 68.3% | +7.9 |
| Takeaways | Ball hawks: two Ball Hawks lead every call | 68.4% | 74.5% | +6.1 |
| Takeaways | Bend, don't break: Last Stand and Brick Wall | 57.5% | 63.6% | +6.1 |
| Same Call | No-fly zone: mostly deep-pass calls | 62.5% | 74.9% | +12.3 |
| Same Call | Two-way: half short-pass calls, half outside-run calls | 54.7% | 66.7% | +12.0 |
| Same Call | Run wall: mostly inside-run calls | 63.5% | 74.4% | +10.9 |

Every coach has three different builds that win 58% or more, and adds at least 5 points to each.

* **Watch in step 33:** Same Call and Run Heavy reward a focused deck about twice as much as Many
  Plays and Takeaways do. The computer never punishes a repeated call on purpose, so a real rival
  that learns your habits would trim Same Call.
