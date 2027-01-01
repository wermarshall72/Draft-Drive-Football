# The match (Godot)

The rules of the match in `godot/`, the game this project is moving to. No other file in `docs/rules/` applies to it, except
the wording, secrecy, and code rules in AGENTS.md. Code: `godot/rules/`. What each view shows: [godot/VIEWS.md](../../godot/VIEWS.md).
With no coaches, stats, or upgrades, and a hand of 4, it plays exactly like the Python [practice match](practice-match.md), plus perks and tries, but for two numbers the comparison asks for: a bar
costs 10 power there, and some perks and cards still have their old size (`tests/compare_python.gd`).
The run around it, and saving: [season.md](season.md).

## A play

* Four plays, each led by one player against the same defender. In an even matchup (`PLAYS` in `play_rules.gd`):

  | Play | Player vs defender | Bar | Window | Big play | Turnover | Incompletion | Loss or sack | Clock |
  |---|---|---|---|---|---|---|---|---|
  | Inside Run | O-line vs D-line | 1 to 9 | 4 to 6 | 5%: +10 to 30 | 2% | - | 3%: 1 to 2 | 30 s |
  | Outside Run | RB vs LB | -1 to 12 | 4 to 8 | 9%: +10 to 40 | 3% | - | 6%: 2 to 4 | 30 s |
  | Short Pass | QB vs safety | 2 to 14 | 6 to 10 | 7%: +10 to 30 | 3% | 25% | 3%: 3 to 6 | 25 s |
  | Deep Pass | WR vs CB | 4 to 22 | 9 to 17 | 10%: +15 to 45 | 4% | 45% | 6%: 4 to 8 | 25 s |

* The play lands anywhere in its WINDOW, each yard alike, unless one of the four chances happens. An incompletion uses 5 seconds.
* The window moves by whole yards, all added into one push: scheme (BAD -5, OK 0, GOOD +4), power (each 10 more than the defender
  is +1), and every item. It never leaves its bar and stays at least two yards wide.
* The chances follow the push: about 1% per 2 yards, 1% a yard for incompletions, for the first 10 yards. Items are added after that.
  A chance that exists never goes under 1%; one that doesn't (a run's incompletion) stays 0.
* **No chance has a ceiling**, but a play's four add up to 100% at most. When they would pass it, incompletion gives way first, then loss or sack, then the smaller
  of big play and turnover (`_make_room`, the one place).
* **"Max yards +10"** raises the end of the bar and the top of the window alike.
* The card and the snap read the same numbers (`Match._read_card`).

## Items: one table

`TABLE` in `perks.gd` holds the head coaches, assistant coaches, perks, special cards, and upgrades. A row is
`[when it works, which plays, what it moves, how much]`; two effects are two rows. The row changes the numbers, writes the words,
and lights up the coach. **No item has code of its own**; add a row, and its test in `godot/tests/test_items.gd`.

* A perk and a player's upgrade work on that player's own play, a card's row on that card, a coach's on the whole team. Effects add up.
* A player's upgrades come in sizes, one a rarity: `POWER`, `POWER 2`, `POWER 3`, `POWER 4`. Turnover has only three, starting at Uncommon:

  | | Common | Uncommon | Rare | Very Rare |
  |---|---|---|---|---|
  | Power, for an offense player or a defender | +2 | +4 | +6 | +8 |
  | Big play | +2% | +4% | +6% | +8% |
  | Stamina, as shown (each 20 is half a bar less a play) | +20 | +40 | +60 | never loses stamina |
  | Turnover (defenders) | - | +1% | +2% | +3% |

* **Small power upgrades count because rivals are uneven.** Power still turns into whole yards, to the nearest 10. A rival's players differ by steps of 2, so +2 adds a yard against one
  rival player in five, +4 against two in five. A player's power is always shown exactly, such as 52. Nothing says when an upgrade adds a yard; the card's window just has it.
* Each trigger means one thing (`Perks.times`):

  | Trigger | True when |
  |---|---|
  | REPEAT | This play was the last one this drive |
  | SWITCH | The last play this drive was the other type, run or pass |
  | NEW PLAY | This play hasn't been used this drive |
  | 4TH DOWN | It is 4th down |
  | RED ZONE | You are inside their 20 |
  | GOAL LINE | The rival is inside your 30 |
  | LAST 2:00 | 2:00 or less in the half |
  | AHEAD | Your score is higher |
  | SAME SCHEME, NEW SCHEME | The scheme is, or isn't, the one from your last defensive drive. On your first, every scheme is new |
  | EACH USE, EACH 2 IN DECK | Counts: this card's plays this match; pairs of this play in the deck |

* The 4th Down coach's field goal bonus works on every down.

## Player stats

* **Power** 40, 50, or 60. **Big play** -3%, normal, or +3%. **Takeaways** (defense) -2%, normal, or +2% turnover on his own play.
* **Stamina** GOOD, NORMAL, or BAD: how fast he tires. The numbers are `PLAY_COSTS` and `TIRED_COSTS` in `play_rules.gd`.

  | | GOOD | NORMAL | BAD |
  |---|---|---|---|
  | Offense: a play costs him | half a bar | 1 bar | 2 bars |
  | Defense: his scheme, used two drives in a row, stops | 1 fewer yard | 2 fewer | 3 fewer |

* **On screen stamina is a number like power, higher is better** (`PlayRules.stamina()`, the one place). It says what one play costs him: nothing is 100, half a bar 80, 1 bar 60, 1 and a half
  bars 40, 2 bars 20. So GOOD is 80, NORMAL 60, BAD 20, and only someone who never loses stamina shows 100. Lines say what they add to it: "+20 STAMINA", "THEIR PLAYER -20 STAMINA".
  No line talks about parts of a bar. The bars on match cards, and a defender's USED AGAIN, stay as they are.
* **Every offense player has 4 bars** and starts each drive full. **Each whole bar lost costs 20 power, which is 2 yards**, with no exceptions and for the
  rival too (`BAR_POWER`). Everyone but the player who just played gets half a bar back.
* A card never shows less than 0 power, in red like any tired player's. The window still loses every yard, and always keeps two ends.
* Items that save stamina never bring a play under half a bar. Wear Down and Bruiser add their loss after that. Iron Man and Fresh Legs cost nothing,
  whoever he faces. A play never takes more than he has left.
* **Being tired cuts extra big plays too.** Each whole bar lost takes away a quarter of everything that raises his big play chance: his stat, perk, upgrades, coaches, and
  card. A minus never fades, and neither does the play's own chance. **A tired scheme** gives half its defender's extra turnover chance, unless something keeps it
  from tiring (Stubborn, Same Defense, Iron Lungs). Rounded once, to a whole percent (`left_of`). Cards, schemes, and coaches show what is really left.
* Same Defense, Stubborn, and Iron Lungs turn it around: their scheme, used again, stops more yards than a rested one, not fewer. The best one counts, not the sum.
* A defender's stamina can't be upgraded.
* A picked card shows as hollow bars exactly what its play will take (`uses` on the card).

## Schemes

One a drive. GOOD, OK, and BAD come from opposites: Inside Run and Deep Pass, Outside Run and Short Pass. A scheme stops its own play and
is beaten by that play's opposite. What makes a scheme stop more yards counts only against the play it stops.

* A picked scheme says what using it two drives in a row costs: "USED AGAIN: STOPS 2 FEWER YARDS, -3% TURNOVER". That counts everything, so it includes a bonus
  for a new scheme (New Defense, Shapeshifter) that would be gone.
* **STOPPED! or SLOWED** (`Rules.matchup`, the one place): when the scheme matches the rival's play, STOPPED! if they gain 3 yards or fewer and get no
  first down, else SLOWED. BIG PLAY, TOUCHDOWN, TURNOVER!, INCOMPLETION, LOSS, and SACK! win over both. A failed 4th down's headline is always STOPPED!.
  Your own plays never say either: it would name the rival's scheme.

## The match

* **Coin toss:** you call HEADS or TAILS. The winner picks RECEIVE or KICK; a rival picks at random. The other team receives in the second half.
  Overtime starts with the same kicker as the first half, with no new toss.
* Two 8:00 halves; the clock stops once at 2:00. Overtime has no clock, and the next score wins. No safeties, blocks, or return touchdowns.
* **After a touchdown:** KICK (always good) or GO FOR 2 (one play from the 3, no clock). KICK INSTEAD stays until a card is played.
* **Kicks:** PUNT on 4th down. FIELD GOAL on 4th down, or any down in the last 2:00, from 10% up.
* **Hands:** a fresh 3 cards each drive (4 with Big Hand), and a played card is replaced.
* **CHALLENGE**, once a match, only for a team that has it: undoes your last play (a 2-point try too) or missed field goal, until your next decision.
  Everything goes back, the rival's scheme too, except the clock and the dice: the next roll is new. Not after a made field goal, a punt, or the
  kick after a touchdown, or once the half or match has ended.

## The rival and secrets

* **The rival's scheme and its defenders' power are never shown, named, or logged.** They live in `Match`'s private parts and a card's `inside`,
  which `Match.hand()` removes. Nothing lights up, dims, or changes color because of them.
* The rival guesses: it reads its hand without your scheme, defenders, or items, and picks its schemes without your hand. It has special cards and scheme upgrades, but no coaches or perks.
* Its two labels are true in nearly every match. RUN HEAVY or PASS HEAVY is its plays, BLITZ HEAVY (run) or COVERAGE HEAVY (pass) its schemes.

## Your coaches on the sideline

* Pick a card or scheme and the coaches changing it light up with what they add, from the same rows that moved the numbers. A scheme lights
  those who would help against the play it stops.
* A coach lights up when his row counts, even if the window is already at the end of its bar. One who saves stamina lights up only when he really saves some.
* A lit head coach shows his name and what he adds.
* When a play lands, only coaches with a part in the result flash (`Perks.helped`): more big plays only on a big play, more turnovers only on a turnover.

## Dice

Every kind of chance has its own stream, seeded by our own text-to-number function (`Dice.number_from`), never Godot's `hash`. The stream itself is
Godot's `RandomNumberGenerator`; a test holds its first rolls, so an engine update that changed them would fail.

## Team stats

For each team, counted as plays end (`_count`): total yards, rushing, passing, plays, big plays, turnovers, longest play (`Match.stats()`).

* Turnovers are fumbles and interceptions only. An incompletion gains 0 yards. A sack is a pass play, and its lost yards count against passing.
* 2-point tries and kicks don't count. A play undone by CHALLENGE doesn't count.
* Rushing plus passing is always total yards.
