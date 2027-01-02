# The match (Godot)

The rules of the match in `godot/`, the game this project is moving to. No other file in `docs/rules/` applies to it, except
the wording, secrecy, and code rules in AGENTS.md. Code: `godot/rules/`. What each view shows: [godot/VIEWS.md](../../godot/VIEWS.md).
It began as the Python [practice match](practice-match.md). Since steps 4D-1 and 4D-1B who faces whom, stamina, and when bonuses are added are its own, so the comparison
(`tests/compare_python.gd`) holds only what is still the same: a push turned into a window and chances, the scheme matrix, field goal odds, and how downs, clock, tries, and halves go.
The run around it, and saving: [season.md](season.md).

## A play

* Four plays, each run by one player. **He faces the defender who leads the drive's scheme**, whichever play it is: with Inside Run D, the D-line meets their O-line, RB, QB, or WR. In an even matchup (`PLAYS` in `play_rules.gd`):

  | Play | Player, and who leads the scheme that stops it | Bar | Window | Big play | Turnover | Incompletion | Loss or sack | Clock |
  |---|---|---|---|---|---|---|---|---|
  | Inside Run | O-line, D-line | 1 to 9 | 4 to 6 | 5%: +10 to 30 | 2% | - | 3%: 1 to 2 | 30 s |
  | Outside Run | RB, LB | -1 to 12 | 4 to 8 | 9%: +10 to 40 | 3% | - | 6%: 2 to 4 | 30 s |
  | Short Pass | QB, safety | 2 to 14 | 6 to 10 | 7%: +10 to 30 | 3% | 25% | 3%: 3 to 6 | 25 s |
  | Deep Pass | WR, CB | 4 to 22 | 9 to 17 | 10%: +15 to 45 | 4% | 45% | 6%: 4 to 8 | 25 s |

* The play lands anywhere in its WINDOW, each yard alike, unless one of the four chances happens. An incompletion uses 5 seconds.
* **The window moves in two steps** (`play_rules.gd`). First the matchup: scheme (BAD -5, OK 0, GOOD +4) and power (each 10 more than the leader of the scheme is +1), held to the bar. Then the
  bonuses of perks, coaches, cards, and upgrades, held to the bar again. So a bonus always moves the window, however badly the play is beaten, unless it is already at that end of its bar.
  It stays at least two yards wide.
* The chances follow matchup and bonuses together: about 1% per 2 yards, 1% a yard for incompletions, for the first 10 yards. Items that change a chance are added after that.
  A chance that exists never goes under 1%; one that doesn't (a run's incompletion) stays 0.
* **No chance has a ceiling**, but a play's four add up to 100% at most. When they would pass it, incompletion gives way first, then loss or sack, then the smaller
  of big play and turnover (`_make_room`, the one place).
* **"Max yards +10"** raises the end of the bar and the top of the window alike.
* The card and the snap read the same numbers (`Match._read_card`).

## Items: one table

`TABLE` in `perks.gd` holds the head coaches, assistant coaches, perks, special cards, and upgrades. A row is
`[when it works, which plays, what it moves, how much]`; two effects are two rows. The row changes the numbers, writes the words,
and lights up the coach. **No item has code of its own**; add a row, and its test in `godot/tests/test_items.gd`.

* An offense player's perk and upgrades work on his own play, a card's row on that card, a coach's on the whole team. **A defender's work on every play of a drive whose scheme he leads**, and never otherwise.
  Effects add up.
* A player's upgrades come in sizes, one a rarity: `POWER`, `POWER 2`, `POWER 3`, `POWER 4`. Turnover has only three, starting at Uncommon:

  | | Common | Uncommon | Rare | Very Rare |
  |---|---|---|---|---|
  | Power, for an offense player or a defender | +2 | +4 | +6 | +8 |
  | Big play | +2% | +4% | +6% | +8% |
  | Stamina, for an offense player or a defender | +4 | +8 | +12 | +16 |
  | Turnover (defenders) | - | +1% | +2% | +3% |

* **Small power upgrades count because rivals are uneven.** Power still turns into whole yards, to the nearest 10. A rival's players differ by steps of 2, so +2 adds a yard against one
  rival player in five, +4 against two in five. A player's power is always shown exactly, such as 52. Nothing says when an upgrade adds a yard; the card's window just has it.
* Each trigger means one thing (`Perks.times`):

  | Trigger | True when |
  |---|---|
  | SAME PLAY AGAIN | This play was the last one this drive |
  | SWITCH | The last play this drive was the other type, run or pass |
  | FIRST USE THIS DRIVE | This play hasn't been used this drive |
  | 4TH DOWN | It is 4th down |
  | RED ZONE | You are inside their 20 |
  | GOAL LINE | The rival is inside your 30 |
  | LAST 2:00 | 2:00 or less in the half |
  | AHEAD | Your score is higher |
  | USED LAST DRIVE, NOT USED LAST DRIVE | The scheme is, or isn't, the one from your last defensive drive. On your first, none was used |
  | EACH USE, EACH 2 IN DECK | Counts: this card's plays this match; pairs of this play in the deck |

* The 4th Down coach's field goal bonus works on every down.

## Player stats

* **Power** 40, 50, or 60. **Big play** -3%, normal, or +3%. **Takeaways** (defense) -2%, normal, or +2% turnover.
* **Stamina** 60, 50, or 40; a Transfer has 10 more. It is a rating, higher is better, the same for both sides and on every screen (what it costs: below).

## Getting tired

* Everyone starts a match full: four bars, which fill smoothly to the real amount. The rules count in whole parts of 960, so a bar is 240 and nothing is ever rounded (`PlayRules.FULL`).
  Only a screen says a percent, to the nearest whole one (`PlayRules.percent`).
* **What one play takes**, by his rating. Every point counts the same up to 70, and then a third as much, down to nothing at 100. Never more than he has left:

  | Rating | 30 | 40 | 50 | 60 | 70 | 80 | 90 | 100 |
  |---|---|---|---|---|---|---|---|---|
  | Offense, the player who runs it (`play_cost`) | 62.5% | 50%, 2 bars | 37.5% | 25%, 1 bar | 12.5% | 8.3% | 4.2% | 0 |
  | Defense, the leader of the scheme (`lead_cost`) | 15.6% | 12.5% | 9.4% | 6.25% | 3.1% | 2.1% | 1% | 0 |

* **The leader of a scheme pays after every play he faces**, a quarter of what the same rating costs on offense, and nothing more when the drive ends. A rival's drive is about 5 plays, so a 50 loses
  about 2 bars. A 2-point try is a play; kicks and punts are not. His power and his extra turnover chance drop as he tires; what the scheme stops and gives up doesn't.
* **Rest:** an offense player gets half a bar back for each snap he sits out, and every offense player gets a bar back between your drives. A defender gets a bar back for each defensive drive he
  sits out. Everyone is full at halftime and at the start of overtime.
* **Being tired costs power smoothly:** 20 for each bar lost, in between for less, to the nearest whole number. 20 power is 2 yards. All of this is the same for the rival.
* A Challenge puts back exactly what the undone play took, on both sides.
* **It cuts extra chances by the same share.** At 60%, 60% is left of everything that raises his big play or turnover chance: stat, perk, upgrades, coaches, and card. A minus
  never fades, and neither does the play's own chance. Rounded once, to a whole percent.
* A card never shows less than 0 power. The window still loses every yard.
* Items change the rating, and 100 is the most that helps: Wear Down -20 and Bruiser -40 for the rival's player (they add up, and a play still takes no more than he has left), Fourth-Quarter Conditioning +10 for your offense, Iron Lungs +10 for
  your defense. Iron Man and Fresh Legs cost nothing, whoever they face, and show MAX.
* **Stubborn and Same Defense** make up for a leader used twice in a row: USED LAST DRIVE takes 3 yards (Stubborn) or 2 (Same Defense, which
  works for all four defenders) off every play of the drive. Together they take 5.
* **The gold STOPS MORE YARDS line** on a scheme card is only for what scheme upgrades, coaches, and a WEAR DOWN play add. What his perk adds (Shapeshifter) is said by the perk's own line (`perk_stops`), and counts in the scheme all the same.
* A picked card or scheme shows hollow exactly what one play will take (`uses`): "-38%" on a card, "-9% A PLAY" on a scheme. While the rival's drive runs, your leader's bars and power
  stand with his picture and drop after each play (`your_leader` in each of their plays). Theirs is never in an event, on a screen, or in a log.
* The bars' color runs from red (one bar or less) through orange and yellow to green (full) (`Parts.stamina_color`).

## Schemes

One a drive. GOOD, OK, and BAD come from opposites: Inside Run and Deep Pass, Outside Run and Short Pass. A scheme stops its own play, is beaten by that play's
opposite, and does nothing to the other two, where only the two players' power counts. **"Stops more yards" counts only against the play it stops.** Every other defensive row works on the whole drive.

* **STOPPED! or SLOWED** (`Rules.matchup`, the one place): when the scheme matches the rival's play, STOPPED! if they gain 3 yards or fewer and get no
  first down, else SLOWED. BIG PLAY, TOUCHDOWN, TURNOVER!, INCOMPLETION, LOSS, and SACK! win over both. A failed 4th down's headline is always STOPPED!.
  Your own plays never say either: it would name the rival's scheme.

## The match

* **Coin toss:** you call HEADS or TAILS. The winner picks RECEIVE or KICK; a rival picks at random. The other team receives in the second half.
  Overtime starts with the same kicker as the first half, with no new toss.
* Two 8:00 halves; the clock stops once at 2:00. Overtime has no clock, and the next score wins. No safeties, blocks, or return touchdowns.
* **After a touchdown:** KICK (always good) or GO FOR 2 (one play from the 3, no clock). KICK INSTEAD stays until a card is played.
* **Kicks:** PUNT on 4th down. FIELD GOAL on 4th down, or any down in the last 2:00, from 10% up.
* **Hands:** a fresh 3 cards each drive (4 with Big Hand), and a played card is replaced. A hand always has at least one play: when a draw would leave only special cards, the next play in the deck
  comes instead. With nothing left to draw, you hold fewer.
* **Two kinds of card.** A play, or a **special card**, which does something else. `Perks.is_play(card)` is the one place that says which. A special card is a row of kind SPECIAL CARD in `perks.gd`, and never
  counts where plays are counted (COPIES, stats, the last play). The rival has none.
* **CHALLENGE** is the only special card so far. It takes a spot in your hand, and undoes your last play (a 2-point try too) or missed field goal, until your next decision. One in your hand when the
  drive ends can still be played then.
  * It costs no down, clock, or stamina. Everything goes back, the rival's scheme too, except the clock and the dice: the next roll is new. Not after a made field goal, a punt, or the
    kick after a touchdown, or once the half or match has ended.
  * The undone play goes back to your hand, and what it had drawn goes back to the deck, unless that was the Challenge itself. The Challenge goes to the discard pile, and another card takes its spot.
  * Each copy works **once a match**. Used, it stays in the discard pile as USED, through new drives, halftime, and overtime, and is never shuffled back in. Next match it is in the deck again.
* **Piles** (`Match.piles()`): the deck is only a number, never its cards or order. The discard pile is a list, face up. They are always your offense's, also while the rival has the ball.

## The rival and secrets

* **The rival's scheme and its defenders' power are never shown, named, or logged.** They live in `Match`'s private parts and a card's `inside`,
  which `Match.hand()` removes. Nothing lights up, dims, or changes color because of them.
* The rival guesses: it reads its hand without your scheme, defenders, or items, and picks its schemes without your hand. It has special cards and scheme upgrades, but no coaches or perks.
* **It rests its defenders** (`rival_ai.gd`): a scheme is less likely the more power its leader has lost. It never looks at your hand.
* **The windows still give a scheme away.** `make/first_hand.sh` measures how often your first hand, compared with every scheme, leaves only one possible:
  about 88% from the windows alone or with the chances. The user decided to leave it (2027-01-01). A person has to work it out from both teams' numbers; nothing on the screen says it.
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
* 2-point tries and kicks don't count, and neither does a Challenge, or the play it undid.
* Rushing plus passing is always total yards.
