# How strong each head coach is (plan step 28, 2026-12-24)

Starting values, so the coaches help about the same. Step 33 does the real balancing. Rules:
[rules/shop.md](rules/shop.md#head-coaches). Step 26's own numbers are at the end.

## How

`scripts/measure_head_coaches.py`: two equal teams with the starting decks and no player perks. One
team has one coach, the teams swap who starts, and the computer plays both. 2,400 games a row, so
the margin of error is ±2 points. No coach at all won 49.3% here.

    SDL_VIDEODRIVER=dummy PYTHONPATH=. .venv/bin/python scripts/measure_head_coaches.py --games 2400
    ... --coaches big_saver --saved 9 --spent 9     (the tested team saves 9 AP, the other spends 9)
    ... --builds --games 1200                       (with decks that suit each coach)

**As a rival uses it:** the computer leans toward what its coach rewards. **On purpose:** it does what the
coach's sentence asks whenever its hand allows, like a player who hired it. **At random:** it never
thinks of the coach. "Worked" is plays a game it helped on.

## Win rates: goal 55-59%

| Coach | Value | As a rival | On purpose | At random | Worked | In the goal |
|---|---|---|---|---|---|---|
| Run Heavy | +2 yards | 58.8% | | | 16.6 | yes |
| Many Plays | +2 yards | 58.3% | | | 13.6 | yes |
| Pass Heavy | +2 yards | 55.7% | | | 14.1 | yes |
| Same Play | +4 yards | 56.0% | 56.7% | 53.6% | 9.1 | yes |
| Star Player | +5 yards | 54.1% | 54.8% | 49.8% | 9.3 | just under |
| Big Saver, 9 AP saved | +1½ yards | 57.7% | | | 24.7 | yes (below) |
| 4th Down | +4 yards, kicks | 53.2% | 54.5% | 53.2% | 0.7 | just under |
| Big Hand | +1 card | 49.7% | 46.8% | 49.7% | | **no** |
| Takeaways | +1 point | 58.3% | | | 0.9 | yes |
| Same Call | −2 yards | 54.0% | 54.8% | 53.0% | 6.2 | just under |
| Run Wall | −1 yard | 56.0% | | | 12.8 | yes |
| Pass Wall | −2 yards | 58.7% | | | 11.6 | yes |
| Many Calls | −1 yard | 58.1% | 58.6% | 56.0% | 18.7 | yes |
| Wear Down | 1 bar | 56.7% | | | 33.2 | yes |
| Last Line | −3 yards | 56.6% | | | 7.3 | yes |
| Hand Raid | −1 card | 49.7% | 52.6% | 51.8% | | **no** |

Big Hand and Hand Raid "on purpose" are a team that weighs every card in its hand with the live estimate
(for Hand Raid, the other team does).

**Big Saver** depends on what you save. The other team spends the same AP on power upgrades:

| AP saved | 0 | 3 | 6 | 9 | 12 or more |
|---|---|---|---|---|---|
| Yards on every play | 0 | +½ | +1 | +1½ | +2 |
| Win rate | 49.3% | 53.2% | 54.8% | 57.7% | 59.7% |

## Not reached

* **Big Hand and Hand Raid do almost nothing for the computer.** Most rows are within the luck of no coach;
  Hand Raid's best is 52.6%, and Big Hand's 46.8% is if anything worse. The computer gets little from having more or fewer cards to choose from, so this
  can't show what a person would get from them.
  * Big Hand at +2 cards still won only 51%, so no number fixes it.
  * Hand Raid at −2 cards won 57.8%, but it leaves the rival one card, no choice at all, on every play. Not used.
  * Hands don't break: with either coach nobody was ever out of cards or had only one. Against Hand Raid,
    both cards were the same kind of play on 15% of snaps (never with three cards).
* **4th Down** comes up less than once a game. At +6 yards, +10 points, and +10 punt yards it still won 54.8%,
  so its values stay at the first ones.
* **Star Player** at 6 yards won 58.2%, but one-star decks already gain about 20 points from it at 5.
* **Same Call** keeps its step 26 value.

## Changed after measuring (new coaches only)

| Coach | First value | Won | Now |
|---|---|---|---|
| Same Play | +3 | 55.2% | +4 |
| Star Player | +3 | 51.7% | +5 |
| Big Saver | +1 a step, up to +4 | 69.8% with 12 AP | +½ a step, up to +2 |
| Run Wall | −2 | 62.4% | −1 |
| Many Calls | −2 | 64.2% | −1 |
| Wear Down | ½ bar | 51.6% | 1 bar |

The first values were measured over 1,200 games (±2.8).

## One player leading the cards (Star Player)

Step 24 found that a deck led by one player wins only 6%. 1,200 games a row, ±2.8; the RB is the star.

| Deck | Without | With |
|---|---|---|
| RB leads all eight, no perks | 6.9% | 46.4% |
| RB leads all eight, Home Run on the RB | | 53.8% |
| RB leads all eight, Iron Man on the RB | 52.8% | 72.5% |
| RB leads four of eight, two perks, played as usual | 55.5% | 59.8% |
| RB leads four of eight, the RB again whenever possible | 55.5% | 55.5% |

One star is now a real strategy, once the star has a perk. With half the cards, always going back to the star
tires them out and gains nothing: mix.

## Three builds each

The deck and two player perks that suit the coach, against a plain starting team, without and then with the
coach. 1,200 games a row, ±2.8 points. Coaches measured on purpose where that matters.

| Coach | Build | Without | With | Adds |
|---|---|---|---|---|
| Pass Heavy | Air show: six deep passes and two short | 49.8% | 58.2% | +8.4 |
| Pass Heavy | Quick game: six short passes and two runs | 52.3% | 59.3% | +7.0 |
| Pass Heavy | Late downs: passes that shine later | 51.6% | 59.2% | +7.6 |
| Same Play | Ground hammer: six inside runs | 60.9% | 71.8% | +10.9 |
| Same Play | Short-pass machine: six short passes | 54.9% | 65.2% | +10.3 |
| Same Play | Two halves: four outside runs, four deep passes | 51.7% | 62.9% | +11.2 |
| Star Player | One star: the RB leads every play | 52.8% | 72.5% | +19.7 |
| Star Player | Half a star: the RB leads four of eight | 55.5% | 55.5% | +0.0 |
| Star Player | Two stars: the QB and WR lead four each | 45.0% | 56.5% | +11.5 |
| Big Hand | Specialists: a special card for each moment | 55.5% | 57.3% | +1.8 |
| Big Hand | Card engine: draws, energy, and eight plays | 42.3% | 42.2% | -0.2 |
| Big Hand | Perk chooser: four leads with four perks | 56.5% | 54.8% | -1.7 |
| Big Saver | Miser: two Moneybags on a starting deck | 61.8% | 70.2% | +8.4 |
| Big Saver | Saved up: long runs and passes | 52.0% | 62.2% | +10.2 |
| Big Saver | Steady saver: inside runs and short passes | 48.8% | 65.2% | +16.4 |
| 4th Down | Never punt: later-down cards and Clutch | 49.6% | 53.2% | +3.6 |
| 4th Down | Four-down ground game | 54.3% | 61.3% | +6.9 |
| 4th Down | Field position: kicks and a defense | 57.7% | 60.8% | +3.2 |
| Run Wall | Pass calls only: the coach has the runs | 56.9% | 62.0% | +5.1 |
| Run Wall | No run at all: run calls and Brick Walls | 62.7% | 69.4% | +6.8 |
| Run Wall | Bounty: takeaways behind the wall | 61.6% | 66.8% | +5.2 |
| Pass Wall | Run calls only: the coach has the passes | 60.4% | 69.1% | +8.7 |
| Pass Wall | Lockdown: pass calls and No Fly | 57.2% | 68.9% | +11.7 |
| Pass Wall | Third-down defense: Closer and Last Stand | 55.1% | 65.0% | +9.9 |
| Many Calls | Shapeshifters: a new call every drive | 61.5% | 72.4% | +10.9 |
| Many Calls | Back and forth: inside runs, then deep passes | 63.0% | 71.2% | +8.3 |
| Many Calls | Changing hawks: Ball Hawks on every kind of call | 70.2% | 75.6% | +5.3 |
| Hand Raid | Empty hands: two Pickpockets | 50.5% | 53.2% | +2.7 |
| Hand Raid | No good card: two Bruisers tire what is left | 54.2% | 54.5% | +0.3 |
| Hand Raid | Punish repeats: calls that punish the same play | 57.8% | 57.8% | +0.0 |
| Wear Down | Grinder: two Bruisers | 54.2% | 61.2% | +6.9 |
| Wear Down | Heavy legs: calls that tire | 53.9% | 62.7% | +8.8 |
| Wear Down | Thin and tired: Pickpockets take the fresh leads | 50.5% | 56.8% | +6.3 |
| Last Line | Goal-line stand: two Last Stands | 52.8% | 64.7% | +11.9 |
| Last Line | Bend, don't break: calls that stay up | 56.1% | 63.0% | +6.9 |
| Last Line | Give up yards, take the ball | 60.4% | 66.8% | +6.4 |

* Eight of the twelve new coaches add 5 points or more to each of three builds. Star Player adds
  that to two (and nothing to the half-star deck when the star is overused). 4th Down adds it to one.
  **Big Hand and Hand Raid add nothing that can be told from luck to any build:** for them, and
  4th Down, "three builds" is not shown.
* **Watch in step 33:** Star Player with Iron Man (+20) and Big Saver with 12 AP every week (+8 to +16) gain
  the most.

### The first four coaches again

| Coach | Build | Without | With | Adds |
|---|---|---|---|---|
| Run Heavy | Power runs: inside runs led by the RB and OL | 55.7% | 66.6% | +10.9 |
| Run Heavy | Speed: outside runs, red-zone and grows cards | 52.5% | 59.2% | +6.8 |
| Run Heavy | Run first: half runs, half short passes, and the clock | 48.5% | 58.5% | +10.0 |
| Many Plays | One of each: all four plays, a Wild Card | 57.1% | 64.0% | +6.9 |
| Many Plays | Pass spread: three short, three deep, two runs | 51.9% | 57.3% | +5.4 |
| Many Plays | Two stars: the RB and WR lead all four plays | 52.4% | 57.7% | +5.2 |
| Takeaways | Ball hawks: two Ball Hawks lead every call | 70.2% | 73.7% | +3.4 |
| Takeaways | Shapeshifter: a new call every drive | 61.5% | 67.8% | +6.3 |
| Takeaways | Bend, don't break: Last Stand and Brick Wall | 56.8% | 61.6% | +4.7 |
| Same Call | Run wall: mostly inside-run calls | 59.6% | 73.8% | +14.2 |
| Same Call | No-fly zone: mostly deep-pass calls | 57.8% | 75.6% | +17.8 |
| Same Call | Two-way: half short-pass calls, half outside-run calls | 54.5% | 67.7% | +13.2 |

## Step 26's own measurement

6,000 games a row (±1.3), with a computer that never thought of the coach's defense call. No coach 50.2%, Run Heavy
58.5%, Takeaways 58.2%, Many Plays 57.3%, Same Call 55.6% on purpose and 53.1% at random. Takeaways went from
3 points to 1 (3 won 69.5%). Same Call at 3 yards was tried and put back: decks built for it gained 15 to 19.
