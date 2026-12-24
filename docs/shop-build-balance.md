# How strong the strategy coaches and versions are (plan step 29, 2026-12-24)

Starting values. Step 33 does the real balancing. Rules: [rules/shop.md](rules/shop.md#strategy-coaches-plan-step-29),
[rules/plays.md](rules/plays.md#special-plays-plan-step-22d), [rules/defense.md](rules/defense.md#more-special-calls-plan-step-22e).

## How

`scripts/measure_shop_builds.py`: two equal teams of average drafted players. The other team keeps the starting
decks with no perks and no coaches. The computer plays both, and the tested team plays what its own items ask for
when its hand allows, like a player who built the deck. The teams swap who starts. 2,400 games a row: each win rate is
within ±2 points, and a *difference* between two rows within ±2.8. "Points" is how many more points a game the team
scored than its rival; it settles sooner than the win rate.

    .venv/bin/python scripts/measure_shop_builds.py --games 2400
    ... --versions --games 2400        ... --combos --games 1200        ... --hands --games 2400

## Assistant coaches: goal 4-7 points in a deck that suits them, clearly less in a plain one

| Coach | First number | Now | Suited deck | Points | Plain starting deck | In the goal |
|---|---|---|---|---|---|---|
| Ground Game | 1 yard, up to 3 | ½, up to 1½ | +6.0 | +1.5 | +0.0 | yes |
| Air Show | 2 yards | 2½ | +4.4 | +1.3 | −0.9 | yes |
| Open Field | 4% | 15% | +5.9 | +1.6 | +3.2 | yes |
| Bombs Away | 4% | 15% | +3.9 | +1.0 | +1.0 | about |
| Run It Back | no energy | the same | +7.9 | +1.9 | −2.9 (below) | a little over |
| Star Treatment | +5 power | the same | +5.8 | +1.9 | 0 | yes |
| Card Counter | 1 yard, up to 3 | ½, up to 1½ | +7.2 | +2.1 | 0 | yes |
| Film Loop | 1 yard, up to 3 | ½, up to 1½ | +5.0 | +1.4 | +2.5 | yes |
| Disguise | ½ yard, up to 2 | 0.4, up to 1½ | +5.0 | +1.5 | +5.4 | no: as good in a plain deck |
| Takeaway Spark | 2 yards | 5 | +2.9 | +1.4 | +1.7 | **no**, a little weak |
| Empty Hands | 1 yard | ½ | +5.0 | +1.5 | 0 | yes |
| Heavy Legs | 2 yards | 5 | +3.1 | +1.1 | 0 | **no**, a little weak |
| Bend Don't Break | 1 yard, up to 3 | ½, up to 1½ | +3.8 | +1.1 | +3.9 | no: as good in a plain deck |

Any deck (goal 3-4). The last columns are what rivals' plays did; with no coach: 14.5%, 24%, 4%, 0.58.

| Coach | First number | Now | Adds | Points | Runs that lost yards | Passes incomplete | Sacks | Takeaways a game |
|---|---|---|---|---|---|---|---|---|
| Run Stuffers | 4 points | 5 | +4.1 | +1.3 | **19.5%** | 23.8% | 4.0% | 0.58 |
| Run Blitz | 4% | 8% | +3.8 | +1.2 | **18.2%** | 23.8% | 4.0% | **0.63** |
| Pass Blanket | 4 points | 6 | +3.6 | +1.5 | 14.6% | **30.2%** | 4.0% | 0.59 |
| Pass Rush | 4% | 8% | +4.1 | +1.3 | 14.5% | 24.0% | **7.5%** | **0.62** |

So the cousins differ: Run Stuffers and Pass Blanket are steadier, and Run Blitz and Pass Rush add sacks or losses and about one
more takeaway every 20 to 25 games. That is few. Big Play's own rule makes ten losses for each takeaway, and that rule wasn't touched.

What didn't get there, and why:

* **Disguise and Bend Don't Break work in any deck.** The starting deck already stops all four plays, and every rival makes first
  downs. No number fixes that; only another rule would.
* **Takeaway Spark** needs a takeaway. Even a team built for them gets 1.4 a game, so it helps on little more than one drive. 4 and 6 yards measured the same.
* **Heavy Legs** needs a tired lead. The computer gives the ball to one on about 1% of plays unless you wear its players down, so it is worth
  nothing in a plain deck. It could be stronger against a person.
* **Run It Back** has no number to tune. In a plain deck it measured 2-3 points *worse*, which is at the edge of luck: free energy can't
  hurt, but the computer repeats plays more for it, and the rival learns. Its lean was cut from ½ bar to 0.2 after this table and the
  rival seasons below were measured; the plain deck then measured −2.1.
* **Open Field and Bombs Away** needed a big number: 4 points of Big Play on one kind of play were worth nothing measurable. They still stop at the 40% limit.

## Special versions: four of them against the same deck with plain cards (goal: better, by 8 points at most)

| Version | First number | Now | Suited deck | Points | Plain starting deck |
|---|---|---|---|---|---|
| COPIES | 1 yard per 2 cards, up to 4 | per 4 cards, up to 3 | +6.0 | +1.5 | 0 |
| NEW PLAY | 3 yards | the same | +7.0 | +2.2 | +7.0 |
| SAME LEAD | 3 yards | the same | +7.6 | +2.5 | +0.8 |
| DRAWS | 1 card | the same | +1.9 | +0.5 | +0.2 |
| BALL HUNTER | 1 point | the same | +2.4 | +0.8 | +2.4 |
| SAME CALL | 2 yards | the same | +6.5 | +1.9 | +2.5 |
| NEW CALL | 2 yards | 1½ | +7.5 | +2.0 | +7.8 |
| GOAL LINE | 3 yards | the same | +2.1 | +0.7 | +2.1 |

All help and none passes 8. DRAWS is the weakest and is within luck of nothing: the computer gets little from more cards.

## Big Hand and Hand Raid

| Starting decks with | Win rate | Points a game |
|---|---|---|
| Nothing | 51.0% | 0.0 |
| Big Hand | 49.6% | −0.1 |
| **Big Hand + Card Counter** | 53.6% | +1.1 |
| Hand Raid | 49.2% | 0.0 |
| **Hand Raid + Empty Hands** | 56.3% | +1.7 |

Yes to both: each coach gives its head coach a use, Empty Hands more than Card Counter. Without the head coach both are worth nothing
in a plain deck.

## The strongest builds for each head coach

Whole builds with two perks and three shop coaches, against a team with nothing. 1,200 games a row (±2.8). A real rival has perks and coaches
too, so read these beside each other, not as the odds of a season.

| Head coach | Build | Perks and plain cards | With the versions | And the shop coaches |
|---|---|---|---|---|
| Run Heavy | Ground Game + Open Field, COPIES inside runs, Bulldozer + Broken Record | 68.6% | 72.9% | 77.3% |
| Run Heavy | Ground Game + Run It Back, outside runs, Home Run | 55.1% | 58.8% | 70.2% |
| Many Plays | Card Counter, NEW PLAY on all four plays, two Wild Cards | 61.3% | 64.2% | 69.1% |
| Pass Heavy | Bombs Away + Air Show, COPIES deep passes, Home Run + Sky High | 49.2% | 51.1% | 57.4% |
| Pass Heavy | Air Show + Card Counter, short passes that draw | 54.7% | 59.7% | 64.9% |
| Same Play | Run It Back + Ground Game, COPIES inside runs, Broken Record | 72.9% | 78.9% | 83.6% |
| Same Play | Run It Back + Air Show, COPIES short passes, Broken Record | 70.2% | 72.8% | 76.8% |
| Star Player | Star Treatment, SAME LEAD, Iron Man RB | 71.3% | 77.5% | 80.4% |
| Star Player | Star Treatment, SAME LEAD runs, Bulldozer RB, Run It Back | 58.8% | 70.3% | 82.8% |
| Big Hand | Card Counter, DRAWS and Spark Plug | 34.9% | 34.1% | 53.5% |
| Big Saver | Star Treatment + Ground Game, two Moneybags, 12 AP saved | 72.8% | 72.8% | 76.9% |
| 4th Down | Go-For-It, Ground Game, Clutch | 36.8% | 37.5% | 46.9% |
| Takeaways | Takeaway Spark + Run Blitz + Pass Rush, BALL HUNTER, Ball Hawks | 71.8% | 75.8% | 83.9% |
| Same Call | Film Loop, SAME CALL deep, Stubborn | 88.1% | 95.9% | 98.7% |
| Same Call | Film Loop, SAME CALL inside run, Stubborn | 86.6% | 93.7% | 98.6% |
| Run Wall | Run Stuffers + Run Blitz, pass calls, No Fly | 66.8% | 66.8% | 83.2% |
| Pass Wall | Pass Blanket + Pass Rush, run calls, Brick Wall | 77.0% | 77.0% | 88.4% |
| Many Calls | Disguise, NEW CALL, Shapeshifters | 81.6% | 90.9% | 97.2% |
| Hand Raid | Empty Hands, Pickpockets | 50.8% | 50.8% | 61.3% |
| Wear Down | Heavy Legs, TIRES calls, Bruisers | 61.7% | 61.8% | 78.6% |
| Last Line | Bend Don't Break, GOAL LINE calls, Last Stands | 72.7% | 81.8% | 88.2% |

* **Far above the rest: Same Call (99%) and Many Calls (97%).** Mostly not new: with their old perks and plain cards they already won
  87-88% and 82%, because Stubborn and Shapeshifter add to a head coach that rewards the very same thing. The new cards and coaches add about 11 and 16 points.
  Step 33 should start with those two perks. Last Line and Pass Wall (88%) and Takeaways and Same Play (84%) come next.
* **Far below: 4th Down (47%) and Big Hand (54%).** Both decks start at 35-38%, worse than no build at all.
* Every build plays the same few cards on purpose. Rivals on Hard change their call in the middle of a drive, so one-play decks do worse there.

## What fits each head coach

| Head coach | Assistant coaches | Versions | Perks | How good the set is |
|---|---|---|---|---|
| Run Heavy | Ground Game, Open Field | COPIES | Bulldozer, Broken Record, Home Run | strong |
| Many Plays | Card Counter, Multiple Looks, Balanced Attack | NEW PLAY | Wild Card | fair |
| Pass Heavy | Air Show, Bombs Away | COPIES | Sky High, Home Run | weaker |
| Same Play | Run It Back, Ground Game or Air Show | COPIES | Broken Record | strong |
| Star Player | Star Treatment, Run It Back | SAME LEAD | Iron Man, Bulldozer | strong |
| Big Hand | Card Counter | DRAWS | Spark Plug | **weak** |
| Big Saver | War Chest, Star Treatment | any | Moneybags | fair (nothing new made for it) |
| 4th Down | Go-For-It Coach | 3RD & 4TH DOWN | Clutch | **weak**, nothing new for it |
| Takeaways | Takeaway Spark, Run Blitz, Pass Rush | BALL HUNTER | Ball Hawk | strong |
| Same Call | Film Loop | SAME CALL | Stubborn | **far too strong** |
| Run Wall | Run Stuffers, Run Blitz, Pass Blanket | none of its own | No-Fly (calls that stop passes) | strong |
| Pass Wall | Pass Blanket, Pass Rush, Run Stuffers | none of its own | Brick Wall (calls that stop runs) | strong |
| Many Calls | Disguise | NEW CALL | Shapeshifter | **far too strong** |
| Hand Raid | Empty Hands | none of its own | Pickpocket | fair |
| Wear Down | Heavy Legs | TIRES | Bruiser | strong |
| Last Line | Bend Don't Break | GOAL LINE | Last Stand | strong |

## What a season of shops shows

`scripts/measure_shop_sightings.py`: 700 seasons of ten weekly shops, each looked at when it opens and after one Next Day, four slots a section, nothing bought.

| Offers seen in a season | Before | After |
|---|---|---|
| Assistant coaches | 8.2 | 30.2 |
| Different ones | 6.6 of 20 | 20.3 of 37 |
| A given coach shows up in | 33% of seasons (15-53%) | 55% (27-78%, by rarity) |
| Player upgrades | 68.5 | 47.5 |
| Plain plays and calls | 25.2 | 21.1 |
| Special versions | 43.6 | 47.8 |
| Bonus cards, services, Payday | 11.3 | 11.1 |
| One given plain play or call, any lead | 3.2 times | 2.6 times |
| One given play in one given version | 1.0 times | 0.6 times |

Plays and calls together stay at 69 a season. The coach slot takes its 20 offers from TEAM, mostly from player upgrades.

## Rivals

* **Building a rival** takes longer but stays quick, and the game does it in the shop's idle moments. The slowest case, week 13 on Hard, went from 73 to 112 ms
  (typical), 80 to 123 ms at worst. Week 8: 43 to 51 ms on Hard. Week 13 on Easy: 30 to 41 ms.
* **They own more coaches:** by week 8 all five on every difficulty (before: 2.3 on Easy, 3.6 on Standard, 4.4 on Hard).
* **Win rate of the stand-in players,** who shop with the same new rules (80 seasons, 1,040 games a number, ±3; rivals not retuned):

| Stand-in | Easy | Standard | Hard |
|---|---|---|---|
| Plays like the computer | 53.2% → 56.6% | 54.4% → 55.1% | 43.5% → 43.1% |
| Always the most yards | 54.8% → 57.4% | 54.7% → 51.4% | 43.8% → 45.4% |
| Mixes its plays | 53.4% → 56.3% | 54.2% → 52.0% | 45.8% → 46.6% |

Easy got about 3 points easier, Standard about 1½ harder, and Hard is about the same. Each step is near the margin. Plays gain about half a yard
more than before, for both teams on Standard and for the stand-ins everywhere.
