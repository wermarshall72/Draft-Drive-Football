# How much each player stat is worth (plan step 29, 2026-12-24)

Starting values. Step 33 does the real balancing. Rules: [rules/plays.md](rules/plays.md#the-numbers),
[rules/perks.md](rules/perks.md#drafting).

## How

`scripts/measure_big_play.py`: two equal teams of average drafted players (53 power, 6% Big Play, 53%
stamina) with the starting decks, no perks, and no coaches. One team is changed, the teams swap who
starts, and the computer plays both. Every row plays the same games. "Points" is how many more points a
game the changed team scored: it settles sooner than the win rate.

    .venv/bin/python scripts/measure_big_play.py --sets offense-8 defense-8 --games 5000

## Average players play as before

40 seeded games (3,768 events) with average players came out identical, event for event, before and after
the change. So these are both: 6.9 yards a play and, for each team in a game, 1.0 big plays, 3.0 losses and
sacks, and 0.61 giveaways.

## More of one stat, on all four players of a side

2,400 games a row (±2) for +4, 5,000 (±1.4) for +8. Unchanged teams won 49.9%.

| | Offense: wins | Points | Defense: wins | Points |
|---|---|---|---|---|
| +4 power | 53.4% | +1.1 | 53.2% | +0.9 |
| +4% Big Play | 51.7% | +0.6 | 53.5% | +1.0 |
| +20% stamina | 49.6% | −0.2 | 57.0% | +1.7 |
| +8 power | 58.3% | +2.3 | 59.7% | +2.8 |
| +8% Big Play | 53.3% | +1.1 | 59.8% | +2.9 |
| +40% stamina | 50.6% | +0.2 | 65.9% | +4.2 |

* **Defense: 1% Big Play is worth 1 power**, the goal. +8% gave the rival 4.1 losses and sacks a game, not
  3.0, and 0.72 giveaways, not 0.61. At its first strength (every point a full point of loss chance) +4% won
  60%, so it was cut to 0.45 points of loss and 0.045 of turnover for each point.
* **Offense: 1% Big Play is worth about half a point of power** with a spread-out deck, and nearly one for a star
  (below). It can't be raised: an average player has to play as before, and the number shown has to be the
  real chance. Instead an offensive player gets more of it for the same price, in the draft and in
  upgrades.
* **Stamina** is worth little on offense when four players share the plays: everyone rests between turns. On
  defense one player leads the whole drive, so it matters a lot.

## A star who leads 6 of the 8 cards

2,400 games a row (±2). Only the star has more.

| Star | RB on offense: wins | Points | Linebackers on defense: wins | Points |
|---|---|---|---|---|
| Average | 25.3% | −7.1 | 49.6% | −0.3 |
| +8 power | 31.7% | −4.9 | 56.6% | +1.7 |
| +8% Big Play | 31.3% | −5.1 | 57.7% | +2.0 |
| +40% stamina | 49.6% | −0.3 | 62.5% | +3.2 |

A star offense wears its star out (25%), and stamina is what fixes it. On defense it makes no difference who
leads when all four are equal: everyone starts each drive fresh.

## Drafts

What a point of power trades for in the draft, between a starting deck's rate and a star's:

| | Big Play | Stamina | How far a split goes |
|---|---|---|---|
| Offense | 1.5% | 8% | 3 to 3.6 power |
| Defense | 1% | 6% | 3.5 to 4.5 power |

A whole team drafted one way, against average players, 4,000 games a row (±1.5):

| Draft | Wins | Points | Its big plays | Rival's losses and sacks | Rival's giveaways |
|---|---|---|---|---|---|
| Average | 50.5% | 0.0 | 0.98 | 3.04 | 0.61 |
| Power | 51.4% | +0.1 | 0.67 | 2.72 | 0.56 |
| Big Play | 50.2% | 0.0 | 1.81 | 3.63 | 0.67 |
| Stamina | 48.5% | −0.5 | 0.66 | 2.79 | 0.58 |

With 5% stamina a point on defense, the stamina draft won 47.1%. It is still a little behind with the starting
deck, but worth far more to a star (above). For a single pick, a defender's stamina is worth more than an
offensive player's.

## Upgrades

| | Common | Uncommon | Rare | Very Rare |
|---|---|---|---|---|
| Power, whole run | +1 | +2 | +3 | +4 |
| Big Play on defense, whole run | +1% | +2% | +3% | +4% |
| Big Play on offense, whole run | +2% | +3% | +5% | +6% |

Next-game ones add twice as much. Prices, odds, and weeks did not change.

## RED ZONE cards

All 8 plays the same special version, 4,000 games a row (±1.5):

| Version | Lead's Big Play | Wins | Points |
|---|---|---|---|
| Plain | | 50.5% | 0.0 |
| 3RD & 4TH DOWN (the other Uncommon one) | | 48.2% | −0.4 |
| RED ZONE, first try | +15 near the goal, −2 elsewhere | 47.4% | −0.7 |
| **RED ZONE** | **+20 near the goal, −1 elsewhere** | 49.7% | −0.2 |

The computer plays them whenever they come up. Both are better held for their moment.

## Limits

No player goes above 40% Big Play. A play's chance of a long gain stays within 0-50%, of a loss or sack within
0-50%, and of a turnover within 0-12%, perks included.
