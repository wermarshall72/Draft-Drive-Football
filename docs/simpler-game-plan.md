# Rebuild plan: the whole game on the simpler match

Agreed with the user 2026-12-27 (answers in section 15). The match it is built on is played and approved in direction:
[rules/practice-match.md](rules/practice-match.md). This plan replaces step 2 of the build order in [simpler-game.md](simpler-game.md).
Every number here is a starting point until step 3 measures it.

**The game moves to Godot** (the user's decision, 2026-12-27, after playing step 0). Everything new is built in `godot/`. The Python game gets no
new work: it stays playable as the reference until step 5 deletes it.

## 1. What we are aiming for

1. **One base game that is easy to follow.** Depth comes later, from the "Later" list, one idea at a time.
2. **Everything a player buys, drafts, or picks visibly moves something on a card.** If it can't be seen, it is cut.
3. **The season stays the same:** two head coaches, eight drafted players, a shop before each of ten weeks, three playoff
   rounds, three losses and you are fired.
4. **Much less code.** The Python game today, the Godot match today, and the goal for the whole Godot game, in lines:

   | | Python game | Godot match, step 0 | After step 1 | After step 2 | Goal |
   |---|---|---|---|---|---|
   | Rules | 17,900 | 900 | 1,300 | 2,300 | 5,000 or less |
   | Screens | 29,900 | 1,600 | 1,900, plus 200 for the try-out page | The same | 10,000 or less |
   | Saving, settings, sound | 1,900 | - | - | 150 | 1,000 or less |
   | Tests | 44,300 | 700 | 1,600 | 3,000 | 5,000 or less |

   The goals are estimates and a check, not a reason to squeeze code: a step that goes over says why.

## 2. Words

**The green box is called the WINDOW.** Quarterbacks throw into windows and runners hit them, and it works in every sentence:
"Your window is 4 to 6." "A bad scheme shuts the window." "+1 yard to your window."
The tutorial teaches it, and every screen uses only that word.

| Idea | Word on every screen | Example line |
|---|---|---|
| Where a play lands | WINDOW | INSIDE RUN: Window +1 yard |
| The ends of the bar | MAX YARDS / MIN YARDS | OUTSIDE RUN: Max yards +2 |
| A pass not caught | INCOMPLETION (never "miss") | DEEP PASS: -5% incompletion |
| The other chances | BIG PLAY, TURNOVER, SACK, LOSS | RUN: +3% big play |
| How strong a player is | POWER | RB: +10 power |
| How rested | STAMINA, in bars | QB: Loses half a bar less |
| How fast a player tires | GOOD, NORMAL, or BAD stamina | |
| Your scheme matched their play | STOPPED! (3 yards or fewer, no first down) or SLOWED | |
| What a defense picks | SCHEME | Your schemes stop 1 more yard |

* Chances always say which way helps. For your own pass, minus is good (-5% incompletion). On defense, plus is good (RIVAL PASS: +5% incompletion).
* "Improved expected yardage" becomes "Window +1 yard": the same idea with its real number, which every line must have.

## 3. One table instead of many systems

This is where most of the code goes away. Every head coach, assistant coach, perk, and special card is **one row**:

`when it works` + `which plays` + `what it moves` + `how much`

* **What it moves**, the only seven: power, the stamina a play costs, window, max or min yards, a chance, a scheme's stop, the clock. (Hand size is the one exception, for Big Hand.)
* **When:** ALWAYS, REPEAT, SWITCH, NEW PLAY, 4TH DOWN, RED ZONE, LAST 2:00, EACH USE, AHEAD, SAME SCHEME, NEW SCHEME, GOAL LINE. Any other
  trigger waits for the "Later" list.
* The engine reads the row to change the card, and the same row writes its line. So the words can't be wrong, and no item needs code of its own.
* Anything that doesn't fit a row is not in the base game.
* `godot/rules/perks.gd` is that table (step 1). No item needed code of its own; Challenge is a button, not a row.
* **"Max yards +3" moves two things:** the end of the bar and the top of the window. Moving only the end of the bar would almost never be felt.

**Power comes only in tens.** 10 power is 1 yard, so every bought or drafted point is seen. Today's +2, +3, and +5 power would often show nothing.

## 4. Players

* Eight positions, one play or defender each: O-line and D-line (Inside Run), RB and linebackers (Outside Run), QB and safeties (Short
  Pass), WR and cornerbacks (Deep Pass).
* Three stats: **power** (40, 50, or 60 when drafted), **stamina** (GOOD, NORMAL, or BAD), **big play** (normal, or a few % more or less). Every draft
  choice trades one for another, as today. A defender's big play stat becomes **takeaways**.
* **Everyone has 4 stamina bars; the stat is how fast they drain.** A play costs half a bar with GOOD, 1 with NORMAL, 2 with BAD, and each whole bar lost is
  10 power. The card shows the cost before you play it. A defender's is how well his scheme handles being used twice in a row: it stops 1 fewer yard
  with GOOD, 2 with NORMAL, 3 with BAD.
* **One perk each.** A perk always works for its own player, whatever the scheme.
* Every perk has a face already made in `godot/art/heads/`. Sure Hands is new and borrows the unused Bulldozer face for now. Unused faces are kept for later perks.
* Draft: eight picks, three choices each, three different perks, no perk twice. Six perks a side is enough for that.

| Offense perk | Decision | New line |
|---|---|---|
| Clutch | Change | 4TH DOWN: Window +3 yards |
| Broken Record | Change | REPEAT: Window +2 yards |
| Wild Card | Change | NEW PLAY: Window +2 yards |
| Iron Man | Keep | ALWAYS: Never loses stamina |
| Home Run | Change | ALWAYS: +5% big play |
| Sure Hands (new, from Ball-Security Clinic) | New | ALWAYS: -2% turnover |
| Bulldozer, Sky High | Cut | A player now has only one play, so these are just power |
| Spark Plug | Cut | Draws cards |
| Clock Killer, Moneybags | Later | |

| Defense perk | Decision | New line |
|---|---|---|
| Closer | Change | AHEAD: Rival window -2 yards |
| Last Stand | Change | GOAL LINE: Rival window -2 yards |
| Ball Hawk | Keep | RIVAL PLAY: +3% turnover |
| Bruiser | Change | RIVAL PLAY: Their player loses 1 extra stamina bar |
| Stubborn | Change | SAME SCHEME: His scheme never gets tired |
| Shapeshifter | Change | NEW SCHEME: His scheme stops 2 more yards |
| Brick Wall, No-Fly | Cut | Just power now |
| Pickpocket | Cut | Discards cards |
| Bounty Hunter | Later | |

## 5. Head coaches

Two for the run, three offered a side, as today. Six a side instead of eight.

| Offense | Decision | New line | Defense | Decision | New line |
|---|---|---|---|---|---|
| Run Heavy | Change | RUN: Window +1 yard | Run Wall | Change | RIVAL RUN: Window -1 yard |
| Pass Heavy | Change | PASS: Window +1 yard | Pass Wall | Change | RIVAL PASS: Window -1 yard |
| Many Plays | Change | NEW PLAY: Window +2 yards | New Defense | Change | NEW SCHEME: Stops 2 more yards |
| Same Play | Change | REPEAT: Window +2 yards | Same Defense | Change | SAME SCHEME: Never tired |
| 4th Down | Change | 4TH DOWN: Window +3 yards. Field goals +5% | Takeaways | Keep | RIVAL PLAY: +2% turnover |
| Big Hand | Change | START OF DRIVE: Hold 4 cards, not 3 | Wear Down | Change | RIVAL PLAY: Their player loses half a bar more |
| Star Player | Cut (now the same as Same Play) | | Hand Raid | Cut (hands are smaller and matter more) | |
| Big Saver | Later | | Last Line | Later (Last Stand does it) | |

## 6. Assistant coaches: 14 of today's 37

At most five owned, sold for half, one always on offer, as today.

| Coach | New line | Moves |
|---|---|---|
| Two-Minute Drill | ALWAYS: Offense players +10 power | Power |
| Front Seven Film | ALWAYS: Defense players +10 power | Power |
| Fourth-Quarter Conditioning | ALWAYS: Your player loses half a bar less | Stamina |
| Iron Lungs | ALWAYS: Tired schemes stop only 1 fewer yard | Schemes |
| Go-For-It Coach | 4TH DOWN: Window +2 yards | Window |
| Ground Game | RUN: Window +1 yard | Window |
| Balanced Attack | SWITCH: Window +1 yard | Window |
| Vertical Threat | DEEP PASS: Max yards +3 | Range |
| Open Field | RUN: +3% big play | Chance |
| Bombs Away | PASS: +3% big play | Chance |
| Ball-Security Clinic | PASS: -2% turnover | Chance |
| Air Show | PASS: -5% incompletion | Chance |
| Run Stuffers | RIVAL RUN: +4% loss | Chance |
| Pass Blanket | RIVAL PASS: +5% incompletion | Chance |

* **Later (good ideas, second wave):** Special Teams Coach, Tempo Install, Run It Back, Run Blitz, Pass Rush, Takeaway Spark, Heavy Legs, Next Man Up, Keep the Chains,
  Bend Don't Break, Halftime Adjustments, Film Loop, Disguise, Star Treatment, Multiple Looks, War Chest, Win Streak, Coach of the Year.
* **Cut:** Deep Rotation (tired defenders are schemes now), Card Counter and Empty Hands (hand size), Identity Offense and Identity Defense (counting cards; no defense
  cards), Small Playbook (already paused).
* +10 power for four players is worth about 7 points of wins, so the first two should be rare and expensive.

## 7. Cards

* **Deck:** 8 offense cards to start, all plain: 2 of each play. Hand of 3 (4 with Big Hand). A played card is replaced. New plays bought in the
  shop join the deck; Remove One Card takes one out, never below 4.
* **No defense cards or deck.** You pick one of four schemes each defensive drive, and buy upgrades for them in the shop.
* **Eight special cards**, as in the practice match: GROWS, COPIES, REPEAT, SWITCH, RED ZONE, LAST 2:00, WEAR DOWN, FRESH LEGS.

| Today | Decision |
|---|---|
| Red Zone, Last 2:00, Grows, Copies | Keep, in their practice match form |
| No-Tire Upgrade | Becomes the FRESH LEGS card |
| Power Upgrade | Change: "Pick 1 card: Window +1 yard" |
| Remove One Card | Keep, always at the same price. Idea for later: always on offer, or more often ([FUTURE_WORK.md](../FUTURE_WORK.md)) |
| 3rd & 4th Down, New Play, When Behind, Tires | Later |
| Same Leader, Draws | Cut |
| All special defense cards | Cut; their best ideas are scheme upgrades and perks |
| Offensive, Defensive, and Discard draw cards | Cut |
| Breather, Water Break, Second Wind | Cut |
| Challenge | Keep, changed: bought in the shop, then a CHALLENGE button in every match, once a match. It undoes your last play or missed field goal. Everything goes back but the clock |

## 8. Shop

| Today | Decision |
|---|---|
| TEAM and PLAYBOOK, 12 AP a week, AP carries over, Next Day, two more slots a section | Keep |
| Rarities unlock at weeks 3, 5, and 7 | Keep |
| Player upgrades, whole run | Change: only "+10 power", "Loses half a bar less", or "+3% big play" (defenders: "+10 power", "Tired scheme stops 1 more yard", or "+2% turnover"). Don't offer the stamina one to a player who already has GOOD. **No limit on how many one player holds**, but never sell one that would do nothing |
| Player upgrades, next game only | Cut |
| Transfers | Keep the Rare one, with one perk. Cut the two-perk Very Rare one. The old player's upgrades are lost, as today, so a Transfer has two strengths and no weakness |
| **Scheme upgrades** | **New:** "INSIDE RUN D: Stops 1 more yard", one for each scheme |
| Bye Week | Keep: skip this week's match |
| Sponsor, four Paydays | Later |

**Its layout and feel stay today's** (the user, 2026-12-29; picture: [week-8-shop.png](mockups/balatro/step32/week-8-shop.png)): TEAM on the left, whose first
slot always offers an assistant coach under its own tab; PLAYBOOK in the middle, where scheme upgrades take the old defense calls' place; YOUR PLAYERS on
the right with the assistant coaches you own under them, each with SELL. The season, next opponent, and AP stay along the top, and NEXT DAY, PLAYBOOK,
DEPTH CHART, and START MATCH along the bottom.

## 9. The match

* As the practice match: two 8:00 halves, downs, windows, schemes, kicks, and next score wins in overtime (instead of today's college overtime).
* **Built in step 0:** two halves, overtime, perks for the user, tries, mouse and touch, in the approved look ([../godot/VIEWS.md](../godot/VIEWS.md)). After a touchdown the result box shows two big buttons, KICK (always good, 7 points) and GO FOR 2.
  GO FOR 2 shows your hand, with KICK INSTEAD still there **until you play a card**: looking at your plays never costs you the kick.
* **Built in step 1** ([rules/match.md](rules/match.md)): Challenge, one more card for Big Hand, and the coin toss: call HEADS or TAILS, and the winner picks RECEIVE or KICK.
* **Your coaches stand on the sideline**, beside your cards, all match: head coaches left, assistants right. Pick a card or a scheme and the ones
  helping it light up with what they add ("+1 YARD"). The rest are dim. Sketch: look C in [mockups/godot/step1/who-helped.png](mockups/godot/step1/who-helped.png).
* An incompletion never looks like yards gained and then taken back.
* **Not in the base game:** blocked kicks, kick return touchdowns, safeties, early punts, the 2:00 warning popup, trailing hands from drive to drive.
* A run is 10 to 13 matches of about 3 minutes, plus shops. Step 3 measures the whole run against the 15 to 30 minute goal, which is still being revisited.

## 10. Rivals

* The 100 teams, their colors, and two true labels stay. **No rival coaches, plans, secret perks, habits, or pretend shopping:** that is about 3,000 lines of today's code.
* A rival is a small table: week, difficulty, labels. It gives players' power, scheme strength, and how many special cards. The setup screen before a
  match shows their four offense players' power; their defenders' stays secret.
* Rivals must grow with the user. +20 power on all four players already wins 75% against a rival that doesn't grow.
* Easy, Standard, and Hard change only that table. Every rival plays by the user's rules and never reads their scheme or hand.
* Still secret, everywhere: the rival's scheme and their defenders' power.

## 11. Saves

* One new, small format, written by Godot in its own folder. Nothing Godot builds reads or writes the Python game's folder before step 5.
* **Runs from the Python game are cleared at the switch** (the user's decision), with a message that says so. Team profile and
  settings are copied over once.
* New save steps start from 1. The old ones go away with the old game.
* Everything in AGENTS.md "Saving and files" about safety (backup, checksum, no absolute paths, exact random states) stays.
* Godot's JSON turns whole numbers into decimals and can round very large ones, so random states are saved as text and whole numbers are
  turned back when loaded. Seeds come from our own small function, not Godot's `hash`, so an engine update can't change them.

## 12. Steps

One session and one prompt each, committed only after the user has checked it. The Python game keeps working until step 5.

| Step | What | Done when |
|---|---|---|
| 0. Prove Godot | The match, playable, in the approved look | **Done 2026-12-27.** "10 times better": the user moved the game to Godot |
| 1. Finish the match rules. **Done 2026-12-28** | One table for every coach, perk, card, and upgrade in sections 4 to 8 that acts in a match; the player stats; coin toss, Challenge, and a fifth card; a plain TRY-OUT page that turns any of them on | Every row has a test that its line is true, and the user can feel each one on the cards |
| 1B. A real iPhone | The match on the user's own phone. Needs Xcode (free) installed by the user. Before step 4, so a surprise is cheap | It is smooth, and readable at arm's length |
| 2. Run core. **Built 2026-12-29, waiting for the user to check it** ([rules/season.md](rules/season.md)) | Draft, deck, shop, rivals by week, season, playoffs, the new save. No screens | A script plays whole seasons; a saved run continues exactly |
| 3. Balance | Simulated seasons with good and random players | Targets in section 13 |
| 4. Every screen, then the big playtest | Every screen a run needs, built once in its proper look: section 14, a few screens at a time, from the current game's layouts and the match's approved parts. No sound yet. Its own save folder | The user approves each screen, then **plays full runs of the whole game and says if it is right.** Rules change here, not after |
| 5. Switch over | Godot becomes the game. `src/`, the Python tests, scripts, and old rules files are deleted, and the rejected looks in `godot/looks/`; docs and AGENTS.md rewritten short. Git keeps the old game | Line goals met, nothing needs Python but the art scripts |
| 6. Sound | Sounds and music move over | The user approves them |
| 7. Tutorial | One play side by side: good scheme, bad scheme, low stamina, better player, with its window and chances moving | Someone new plays a match without help |
| 8. Friends' playtest | Friends who have never seen it play whole runs | Then pick from the "Later" list |
| 9. Stores | Mac and Windows builds for Steam, then the App Store | Both stores accept a build |

Order matters: the user wants one big playtest of the whole game, not feedback on pieces, so steps 2 to 4 come first (2026-12-29). The old game is deleted only
after the user likes the new one, and the tutorial waits because the playtest may change what it teaches.

**Checks in Godot.** `make/check_rules.sh` runs every rules check in about 30 seconds, `make/pictures.sh` draws every moment at three sizes, and `tests/play_window.gd`
plays whole matches by mouse or touch. The comparison with the Python match stays as a safety net, with new features off, until a rule changes on purpose.
A step that changes no Python file doesn't need the Python tests.

**Costs** (checked 2026-12-27). Trying the game on the user's own iPhone is free with Xcode. The App Store needs Apple's program,
[$99 a year](https://developer.apple.com/help/account/membership/program-enrollment). Steam is
[$100 a game](https://partner.steamgames.com/doc/gettingstarted/appfee), given back after $1,000 of sales. Nothing needs paying before step 9.

## 13. Balance targets

* **Where it stands** (2,100 matches each, 2026-12-27): a careful simulated player wins about 59% without perks and 70% with eight, against a rival that has none.
  Section 10's growing rivals must absorb that; the rules don't need weakening for it.
* **After step 1**, four items move wins more than 7 points (Two-Minute Drill, Takeaways, Front Seven Film, Many Plays) and four less than 1 (Same Defense,
  Vertical Threat, Iron Lungs, Stubborn). The whole table: [plan-history.md](plan-history.md#rebuild-step-1-the-rest-of-the-match-rules-built-2026-12-27-not-yet-tried-by-the-user).
* **Stamina** (2026-12-28): all four offense players GOOD is +3.6 points and all four BAD is -6.2, but a defender's stamina and the items that keep schemes
  from tiring move almost nothing.
* **Open: windows still give the rival's scheme away** on 89% of first hands (measured in the Python match). The user reported no confusion, so step 3 measures it again
  with rivals that differ more before changing anything.
* A good player wins 55 to 60% of matches at the start of a run on Standard. Whole-run targets (playoffs, titles) are set in step 3; a real player already beat today's
  simulations, so don't ease difficulty from them alone.
* **Decks** (2026-12-29, 1,500 matches each, against a rival with the same deck; hand of 3): a careful player wins 63% with 8 plain cards, 69% with Big Hand, and
  74% cut down to 4 plain cards. **Adding 4 GROWS cards does nothing (61%), while a deck of only 4 GROWS wins 84%.** So a small deck beats new cards today; step 3 must
  make buying cards worth it.
* **Big chances:** 5 turnover upgrades on every defender win 88%. 30 big play upgrades on the RB win 84% with the tired rule in section 15.
* Choosing a scheme and a play matters more than any single purchase. No single item moves wins by more than about 7 points.
* Run, pass, and balanced builds finish within about 6 points of each other. One play over and over loses.
* Every head coach and perk is worth taking in some build.

## 14. Doing the screens better this time

Why it has been hard, looking back: each screen was fixed many times in small pieces, pictures were approved in one tool and rebuilt by hand in another, and screens kept
gaining boxes. The idea for step 4:

1. **One question per screen.** Write what the player must decide there and what they must see to do it. Everything else is hover or gone. The hover matrix worked
   because it answered one question at the moment it came up.
2. **A parts page first.** Started in step 0: `godot/parts_page.tscn`, drawn by `godot/parts/parts.gd`, holds the match's approved parts. New screens use those, and a new
   part is approved there first.
3. **Three real choices.** Three layouts of a screen, made with the real parts at 1280x720, 960x540, and an iPhone's shape. Start from the current game's screen and vary
   it: brand-new layouts felt generic. The user picks.
4. **A five-second test.** Someone who hasn't seen it looks for five seconds and says what they would do. If they can't, it isn't done.
5. **A written checklist** for each screen: contrast, alignment, one focal point, no crowding, nothing cut off, movement that explains something.
6. **Design for touch from the start.** An iPhone has no hover. Whatever hovering shows on a computer, a first tap (select) shows on a phone; a second tap plays.
   Text and buttons must work on a small screen held sideways.
7. **Consider a real artist** for the few pictures people see first: the logo, players, and helmets.

## 15. Decisions (2026-12-27)

| Question | The user's answer |
|---|---|
| The green box's name | WINDOW |
| Tries | Big KICK and GO FOR 2 buttons, and you can still change to the kick until you play a card |
| Smaller lists | Keep it basic, but keep Challenge and Bye Week |
| Old saved runs | Clear them at the switch |
| Tools | Open to whatever reaches Steam and iPhone and looks at least as good as Balatro: decide first, in step 0 |
| Godot or Python, after playing step 0 | Godot: "10 times better", perfect speed, no confusion |
| How a coach shows it is helping | On the sideline, lighting up |
| Size of effects | Small when always on (+1 yard), +2 or +3 when it needs the right moment |
| Coin toss | Call it, and the winner chooses RECEIVE or KICK |
| What Challenge undoes | Your last play or missed field goal |
| Stamina bars | 4 for everyone. A player's stamina, GOOD, NORMAL, or BAD, is how fast they drain (2026-12-28) |
| When your scheme matches their play | STOPPED! for 3 yards or fewer and no first down, else SLOWED (2026-12-28) |
| Upgrades on one player | No limit (2026-12-29) |
| Upgrades when a Transfer replaces a player | Lost, as today: signing one is still a big win, above all for a player without upgrades (2026-12-29) |
| Season length | 10 weeks and three playoff rounds. Judge it in the big playtest (2026-12-29) |
| What the big playtest needs | The whole game with real screens. Sound and the tutorial come after (2026-12-29) |
| The starting deck | 8 cards, 2 of each play, and a hand of 3; Big Hand holds 4. Something to work on from the first shop (2026-12-29) |
| Limits on big play and turnover chances | None. Being tired cuts them instead: each whole bar lost takes away a quarter of a player's extra big play chance, and a scheme used twice in a row gives half its defender's extra turnover chance (2026-12-29) |
| Where assistant coaches are bought | As today: TEAM's first slot (2026-12-29) |
