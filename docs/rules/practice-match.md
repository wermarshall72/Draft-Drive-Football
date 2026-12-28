# Practice match

One match on the simpler rules ([docs/simpler-game.md](../simpler-game.md)), from PRACTICE MATCH on the main menu. Code:
`src/engine/practice_*.py` (rules), `src/ui/practice_*.py` (screens), `src/practice_settings.py`. It shares no rule with the run:
the other rules files don't apply here unless this one says so, except the wording, secrecy, and code rules in AGENTS.md.

It is never saved: no run save, profile, or playtest log. Only `practice_intro_seen` in `settings.json` remembers that the picture
page was shown; SHOW TIPS AGAIN clears it. Leaving a match ends it.

## What a play does

* Four plays, one player each, and each player always faces the same defender. `PLAYS` in `practice_rules.py`; in an even matchup:

  | Play | Player vs defender | Range | Green box | Big play | Turnover | Miss | Loss or sack | Clock |
  |---|---|---|---|---|---|---|---|---|
  | Inside Run | O-line vs D-line | 1 to 9 | 4 to 6 | 5%: +10 to 30 | 2% | - | 3%: 1 to 2 | 30 s |
  | Outside Run | RB vs linebackers | -1 to 12 | 4 to 8 | 9%: +10 to 40 | 3% | - | 6%: 2 to 4 | 30 s |
  | Short Pass | QB vs safeties | 2 to 14 | 6 to 10 | 7%: +10 to 30 | 3% | 25% | 3%: 3 to 6 | 25 s |
  | Deep Pass | WR vs cornerbacks | 4 to 22 | 9 to 17 | 10%: +15 to 45 | 4% | 45% | 6%: 4 to 8 | 25 s |

* **The range never changes. The green box is where the play lands**, on any of its yards alike, unless one of those four things
  happens (or the goal line comes first; a big play adds on top). Nothing pushes the box outside the range, and it stays at least two yards wide.
* The box moves by whole yards, all added up into one `push`:
  * Scheme: BAD -5, OK 0, GOOD +4.
  * Power: 10 more than the defender is +1 yard, 10 less is -1. 50 is average.
  * Stamina: 4 bars. Each whole bar lost is 10 less power. A play costs its player 1 bar, every other player gets half a bar back, and
    everyone is rested at the start of a drive.
  * The card's own bonus.
* **The chances follow the box:** about every 2 yards of push is 1% more big plays, and 1% less turnovers and losses; misses move 1% a yard. Never
  under 1%, and only the first 10 yards of push count. Push past the end of the range still moves them.
* The card and the snap read the same `CardReading`, so they can't differ.
* The range, its box, and the chances keep the same colors whether the play is helped or hurt: the user reads where the box is. Only their own
  player's power turns red, when tired.
* The box and its chances are the only hint about the rival's scheme. No word, event, or log names it. **A rival defenders' power is never shown**:
  a low box can be the scheme or a great defender.
* PLAYBOOK, beside the hand, shows every play's defaults. Pointing at a card adds its sack or loss, big play yards, clock, and matrix.

## Schemes and matrices

* One a drive, for the whole drive. A scheme is GOOD against its own play, BAD against that play's opposite, and OK against the other
  two. Opposites: Inside Run and Deep Pass, Outside Run and Short Pass.
* Each play and each scheme has its own small 2x2 matrix (Inside Run, Outside Run, Short Pass, Deep Pass), always from the side of the
  one it belongs to. Never one big table. A play card also wears its GOOD scheme in green and its BAD one in red.
* A scheme used last drive has 2 fewer bars and stops 2 fewer yards; one drive off brings it back.
* The popup shows STOPS, BEATEN BY, the bars, and the defender with their power, with the rival's two labels. Pointing at a scheme shows its matrix.

## Special cards

`EFFECTS` in `practice_rules.py` is the one source of their names and lines. A bonus moves the green box the moment it applies.

| Card | What it does |
|---|---|
| GROWS | +1 yard for each time this card was played this match |
| COPIES | +1 yard for every 2 of this play in the deck |
| REPEAT | +2 yards if this play was your last one this drive |
| SWITCH | +2 yards if your last play this drive was the other type |
| RED ZONE | +3 yards inside the 20 |
| LAST 2:00 | Half the clock in the last 2:00 of a half |
| WEAR DOWN | Your next scheme stops 2 more yards; two of them add up |
| FRESH LEGS | Costs no stamina |

## Teams and the rival

* `practice_teams.py`: BALANCED (all 50 power), RUN (60 on the runs, 30 on the passes), and PASS (60 on the passes, 40 on the
  runs), 10 cards each, 4 or 5 special. A
  drive starts with a fresh hand of 4; a played card is replaced.
* A RUN HEAVY rival plays the RUN team, a PASS HEAVY one the PASS team, by the same rules. Its four players have
  10 more power (`RIVAL_EDGE`), which the setup screen shows: the user sees the green box, and the rival has to guess. Its defenders' power is secret:
  70, 60, 40, and 30, dealt by the seed. BLITZ HEAVY mostly picks
  run-stopping schemes, COVERAGE HEAVY pass-stopping ones. Both labels must stay true in nearly every match.
* The rival (`practice_ai.py`) never sees the user's scheme or hand, and chooses its card without its real green box. It only notices how
  its own plays went this drive.

## The match

* Two 8:00 halves. Touchdowns are 7 points, with no try. No safeties, blocks, or return touchdowns, and a turnover gives the ball over
  at the line of scrimmage. Tied: overtime with no clock, and the next score wins.
* PUNT shows on 4th down. FIELD GOAL shows on 4th down, or on any down in the last 2:00, from 10% up. Kicks use the main game's distances.
* The engine plays a rival's drive at once, but the screen shows only what has finished on it (`shown`), never the final score early.
* The rival's plays show STOPPED! when the user's scheme stopped one, how it beat them when its opposite came, else the play and its
  yards. SKIP goes to the end of the drive, which ends with one box.
* Buttons: KICKOFF when the user kicks off, RETURN when the rival kicks or punts, PUNT when the user punts.

## Balance

`scripts/measure_practice_match.py --games N` measures it. Goals: choosing well wins about 60%, the three teams within about 6 points of
each other, touchdowns on 35-50% of drives, and one play over and over loses badly.
