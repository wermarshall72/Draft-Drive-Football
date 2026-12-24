# Are the four plays fair? (plan step 23, 2026-12-23)

A small simulation outside the game, [prototype_four_plays.py](../scripts/prototype_four_plays.py),
played whole games under sections 1 and 2 of [strategy-redesign.md](strategy-redesign.md). No
game rule or file under `src/` changed.

## The short answer

* **The fairness goal is met.** Against a defense that calls evenly, every deck in groups 1-4
  wins between 47.5% and 51.8% against the balanced starting deck (goal: 47-53%).
* **The plays feel different.** Risky plays swing about 1.5 times as much as safe ones.
* **One catch: the averages are close, not equal.** Risky plays gain about 1.5 yards more than
  safe ones (6.8 against 5.3). They have to: see [below](#why-risky-plays-gain-more).
* **A defense that learns decides everything.** A light one costs one-play decks 2-3 points; a
  strong one drops them to 34-38%.
* **Star decks don't work**: 6%. One player leading every card is exhausted all game.

Two runs with new seeds (2300 and 77001), which were never used for tuning, both met the goal.
The tables below combine them.

## Win rates against the balanced starting deck

Both teams have equal players, the same starting defense deck, the same kind of defense, and the
same sensible way of picking plays. Accurate to about ±0.5 points for the even defense (36,000
games a deck) and ±0.7 for the others (18,000).

| Group | Deck | Even defense | Light learner | Strong learner |
|---|---|---|---|---|
| 1 | Balanced starting deck | 49.8% | 50.3% | 51.2% |
| 2 | All runs | 48.2% | 45.9% | 33.8% |
| 2 | All passes | 50.0% | 46.5% | 36.6% |
| 3 | Only Inside Run | 51.8% | 49.0% | 36.1% |
| 3 | Only Outside Run | 49.1% | 46.4% | 34.9% |
| 3 | Only Short Pass | 49.2% | 46.5% | 34.2% |
| 3 | Only Deep Pass | 50.4% | 48.2% | 38.4% |
| 4 | All safe plays | 49.6% | 50.0% | 44.7% |
| 4 | All risky plays | 47.5% | 47.5% | 43.8% |
| 5 | Star deck | 6.3% | 6.2% | 6.0% |

* The first row must be 50%, so it shows the luck left in the table. Its 51.2% looked high; 60,000
  more games gave 50.0% for all three defenses, so it was luck, not a bug.
* All players have equal stats, so a QB, RB, WR, or O-line star deck is the same deck. It was
  run once.

## How the plays differ

Fresh players, all four calls equally likely, 200,000 snaps a play. Incomplete passes, sacks, and
turnovers are included; a turnover counts as 0 yards.

| Play | Average | Open | Small stop | Big stop | Swing | Loses yards | 0 or less | 15+ yards | Turnover |
|---|---|---|---|---|---|---|---|---|---|
| Inside Run (safe) | 5.2 | 7.5 | 4.3 | 1.6 | 5.9 | 10% | 17% | 3.7% | 1.6% |
| Outside Run (risky) | 6.8 | 9.4 | 5.4 | 2.8 | 9.3 | 20% | 26% | 8.6% | 1.9% |
| Short Pass (safe) | 5.5 | 7.7 | 4.3 | 2.2 | 5.6 | 3% | 26% | 3.3% | 1.6% |
| Deep Pass (risky) | 6.8 | 9.0 | 6.3 | 3.0 | 8.5 | 5% | 38% | 7.2% | 2.0% |

"Swing" is the standard deviation: how far a typical result lands from the average.

* Inside Run nearly always gains a little. Outside Run loses yards twice as often and breaks
  15+ twice as often. Short Pass is steady but sometimes incomplete. Deep Pass gains nothing 4
  times in 10, and usually gets a first down when it is caught.

### Why risky plays gain more

A team needs 10 yards in three plays, so a steady play is worth more than a wild one with the same
average. The simulation tried it: with only the yards changed so that all four plays average about
6.0, "Only Inside Run" and "All safe plays" win 60%, "Only Outside Run" 41%, and "All risky plays"
39%. No settings tried gave equal averages and equal win rates while the plays still felt
different.

The closest averages found with every deck still in range were about 1.3 yards apart, with no room
to spare. If exactly equal averages matter more, the smallest change is to make the risky plays
less wild, which also makes the plays feel more alike.

## Do choices matter?

The same balanced deck on both sides, even defense, average of the two runs (±0.7):

| Player | Against | Wins |
|---|---|---|
| Sensible (down and distance, then the freshest lead) | Random | 56.4% |
| Sensible | Only picks the freshest lead | 53.0% |
| Only picks the freshest lead | Random | 53.5% |
| Sensible, and backs off plays that are failing this drive | Sensible | 52.8% |

* Sensible play clearly beats random. About half of the gain is down and distance, half is
  resting players.
* The last row is a warning. The rival's call lasts the whole drive, so a player who notices a
  play failing can switch, and a one-play deck can't. Against a balanced deck played this way, the
  decks in groups 2-4 win 45-50% instead of 47.5-52%. The balanced deck played the usual way also
  drops, to 47%, so one-play decks don't suffer more than others.

## What a defense that learns does

It looks at the offense's last six plays, across drives, before it makes its one call. It never
sees the next play.

* **Light** picks at random from its hand, leaning 25% toward what it has seen (like today's
  Easy). One-play decks lose 2-3 points.
* **Strong** always picks the call in hand that best fits what it has seen (as today's Standard and
  Hard do, though they also weigh down and distance). One-play decks lose 12-16 points. All-run and
  all-pass decks lose about as much, because the small stop catches both plays of a type.
* A deck with one run and one pass (all safe, all risky) loses far less, 4-5 points.

So a strong learner punishes any run-heavy or pass-heavy build, not only one-play decks. This was
measured, not tuned: the user decides.

## Final settings

All in the settings block of the script. Groups of three are open / small stop / big stop.

| | Inside Run | Outside Run | Short Pass | Deep Pass |
|---|---|---|---|---|
| Middle of a normal gain | 7.1 / 4.2 / 1.7 | 9.0 / 6.5 / 5.8 | 8.2 / 5.2 / 3.7 | 12.0 / 9.6 / 6.0 |
| Normal gain varies by | ±3.5 | ±8 | ±4 | ±4.5 |
| Breakaway chance | 6 / 3.5 / 1% | 6 / 3.5 / 1% | 6 / 3.5 / 1% | 4 / 2 / 1% |
| Breakaway yards | 15-42 | 18-65 | 15-38 | 25-75 |
| Loss or sack chance | 8 / 10 / 14% | 11 / 22 / 37% | 1 / 3 / 6% | 3 / 5 / 9% |
| Loss or sack yards | 1-3 | 1-4 | 1-5 | 1-6 |
| Fumble or interception | 1.1 / 1.6 / 2.6% | 1.3 / 1.9 / 3.2% | 1.1 / 1.6 / 2.6% | 1.4 / 2.0 / 3.4% |
| Incomplete | | | 15 / 22 / 31% | 28 / 31 / 36% |
| Clock (incomplete: 5 s) | 22 s | 22 s | 24 s | 28 s |

* Every player: 50 power, 50 stamina. Yards gained or lost from power, tiredness, and rest use
  today's numbers. Only the lead of the play and the lead of the call count and tire.
* Starting defense deck: Stop Inside Run (D-line, linebackers), Stop Outside Run (cornerbacks,
  safeties), Stop Short Pass (linebackers, cornerbacks), Stop Deep Pass (D-line, safeties).
* Sensible picker: a safe play on 3rd and 5 or less, a risky one on 3rd and 7 or more or 2nd and 12
  or more, otherwise the freshest lead.

### Simple stand-ins

* **Kicks:** on 4th down only, a field goal if it is at least 50% likely (today's odds), otherwise
  a punt. Nobody goes for it, no kick is blocked, and every kickoff starts at the 25.
* **Ties:** overtime with no clock. Each team gets one drive from the rival's 25, a coin picks who
  goes first, and the order swaps each round until a round has a winner. About 1 game in 10.
* **Turnovers** give the rival the ball where the play started. Extra points use today's odds;
  there are no two-point tries.
* Games are the size of today's: about 16-17 points and 33 snaps a team.

## What steps 24-33 should carry over

1. **Start step 24 from these settings**, and keep risky plays about 1.5 yards ahead of safe ones.
2. **Judge fairness by wins, not average yards.** Small numbers matter: 0.1 yards on a play moves
   its one-play deck about 1 point.
3. **Set how strongly rivals learn on purpose** (24A). Always answering
   the offense's habits, close to what Standard and Hard do today, could drop run-heavy,
   pass-heavy, and one-play builds to about 34-38%.
4. **Star builds need help** (steps 25-29). A star leading everything averages 2.3 bars. Iron Man,
   stamina, and No-Tire upgrades have to do real work, and a coach should favor a kind of play
   rather than one position. Spread leads first; stack the star on some cards, not all.
5. **Coaches and perks sit on top of a level field.** A bonus of half a yard on one play is worth
   about 5 points to a deck built on it, so size build bonuses with that in mind.
6. **Re-run this script when play numbers change**, and again at step 33 with real perks, coaches,
   and the real AI, none of which were tested here.

## Run it again

`.venv/bin/python scripts/prototype_four_plays.py` takes about 40 seconds on six processes and
leaves two cores free. `--seed` plays other games; `--games 1000` is a quick look.
