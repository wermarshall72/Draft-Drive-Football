# Rebuild plan: the whole game on the simpler match

Agreed with the user 2026-12-27 (answers in section 15). The match it is built on is played and approved in direction:
[rules/practice-match.md](rules/practice-match.md). This plan replaces step 2 of the build order in [simpler-game.md](simpler-game.md).
Step 3 measured and set the numbers in sections 4 to 8 (2026-12-29).

**The game moves to Godot** (the user's decision, 2026-12-27, after playing step 0). Everything new is built in `godot/`. The Python game gets no
new work: it stays playable as the reference until step 5 deletes it.

## 1. What we are aiming for

1. **One base game that is easy to follow.** Depth comes later, from the "Later" list, one idea at a time.
2. **Everything a player buys, drafts, or picks visibly moves something on a card.** If it can't be seen, it is cut.
3. **The season stays the same:** two head coaches, eight drafted players, a shop before each of ten weeks, three playoff
   rounds, three losses and you are fired.
4. **Much less code.** The Python game today, the Godot match today, and the goal for the whole Godot game, in lines:

   | | Python game | Godot match, step 0 | After step 1 | After step 2 | After step 3 | After step 4B | Goal |
   |---|---|---|---|---|---|---|---|
   | Rules | 17,900 | 900 | 1,300 | 2,300 | 2,300 | 2,500 | 5,000 or less |
   | Screens | 29,900 | 1,600 | 1,900, plus 200 for the try-out page | The same | The same | 4,100, plus 300 for the try-out page | 10,000 or less |
   | Saving, settings, sound | 1,900 | - | - | 150 | 170 | 380 | 1,000 or less |
   | Tests | 44,300 | 700 | 1,600 | 3,000 | 3,500 | 4,800, plus 874 only for the picked looks' pictures | 5,000 or less |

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
| How strong a player is | POWER | RB: +4 power |
| How rested | STAMINA, as four bars | |
| How fast a player tires | STAMINA, a number | ALWAYS: Defense players +10 stamina |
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
* `godot/rules/perks.gd` is that table (step 1). No item needed code of its own. Challenge is a row too, of its own kind: SPECIAL CARD (step 4D-2).
* **"Max yards +3" moves two things:** the end of the bar and the top of the window. Moving only the end of the bar would almost never be felt.

**10 power is 1 yard, and power upgrades are +2, 4, 6, and 8** (step 3B). Yards are whole, so a small upgrade doesn't always move the window. Rivals' power isn't in
tens, so every +2 matters against someone.

## 4. Players

* Eight positions, one play or scheme each: O-line and D-line (Inside Run), RB and linebackers (Outside Run), QB and safeties (Short
  Pass), WR and cornerbacks (Deep Pass).
* Three stats: **power** (40, 50, or 60 when drafted), **stamina** (40, 50, or 60), **big play** (normal, or a few % more or less). Every draft
  choice trades one for another, as today. A defender's big play stat becomes **takeaways**.
* **Everyone has 4 stamina bars, and his stamina says how fast they drain,** offense and defense alike: a play costs the one who runs it 2 bars at 40, 1 at 60, and half at 70, and the leader of the scheme a quarter of that, and each bar
  lost is 20 power, 2 yards. The card shows the cost before you play it. Every rule: [rules/match.md](rules/match.md#getting-tired).
* **The defender who leads the scheme faces every play of the drive.** The other three rest (step 4D-1).
* **One perk each.** An offense player's works on his play, a defender's on every play of a drive he leads.
* Every perk has a face already made in `godot/art/heads/`. Sure Hands is new and borrows the unused Bulldozer face for now. Unused faces are kept for later perks.
* Draft: eight picks, three choices each, three different perks, no perk twice. Six perks a side is enough for that.

| Offense perk | Decision | New line |
|---|---|---|
| Clutch | Change | 4TH DOWN: Window +4 yards |
| Broken Record | Change | SAME PLAY AGAIN: Window +3 yards |
| Wild Card | Change | FIRST USE THIS DRIVE: Window +2 yards |
| Iron Man | Keep | ALWAYS: Never loses stamina |
| Home Run | Change | ALWAYS: +8% big play |
| Sure Hands (new, from Ball-Security Clinic) | New | ALWAYS: -3% turnover |
| Bulldozer, Sky High | Cut | A player now has only one play, so these are just power |
| Spark Plug | Cut | Draws cards |
| Clock Killer, Moneybags | Later | |

| Defense perk | Decision | New line |
|---|---|---|
| Closer | Change | AHEAD: Rival window -2 yards |
| Last Stand | Change | GOAL LINE: Rival window -3 yards |
| Ball Hawk | Keep | RIVAL PLAY: +2% turnover |
| Bruiser | Change | RIVAL PLAY: Their player -40 stamina |
| Stubborn | Change | USED LAST DRIVE: Rival window -3 yards |
| Shapeshifter | Change | NOT USED LAST DRIVE: Stops 2 more yards |
| Brick Wall, No-Fly | Cut | Just power now |
| Pickpocket | Cut | Discards cards |
| Bounty Hunter | Later | |

## 5. Head coaches

Two for the run, three offered a side, as today. Six a side instead of eight.

| Offense | Decision | New line | Defense | Decision | New line |
|---|---|---|---|---|---|
| Run Heavy | Change | RUN: Window +1 yard | Run Wall | Change | RIVAL RUN: Window -1 yard |
| Pass Heavy | Change | PASS: Window +1 yard | Pass Wall | Change | RIVAL PASS: Window -1 yard |
| Many Plays | Change | FIRST USE THIS DRIVE: Window +1 yard | New Defense | Change | NOT USED LAST DRIVE: Stops 2 more yards |
| Same Play | Change | SAME PLAY AGAIN: Window +3 yards | Same Defense | Change | USED LAST DRIVE: Rival window -2 yards |
| 4th Down | Change | 4TH DOWN: Window +3 yards. Field goals +5% | Takeaways | Keep | RIVAL PLAY: +1% turnover |
| Big Hand | Change | START OF DRIVE: Hold 4 cards, not 3 | Wear Down | Change | RIVAL PLAY: Their player -20 stamina |
| Star Player | Cut (now the same as Same Play) | | Hand Raid | Cut (hands are smaller and matter more) | |
| Big Saver | Later | | Last Line | Later (Last Stand does it) | |

## 6. Assistant coaches: 14 of today's 37

At most five owned, sold for half, one always on offer, as today.

Every one costs 4 AP; a rarer one is stronger and unlocks later.

| Rarity | Coach | New line | Moves |
|---|---|---|---|
| Common | Iron Lungs | ALWAYS: Defense players +10 stamina | Stamina |
| Common | Go-For-It Coach | 4TH DOWN: Window +2 yards | Window |
| Common | Vertical Threat | DEEP PASS: Max yards +10 | Range |
| Common | Open Field | RUN: +5% big play | Chance |
| Common | Bombs Away | PASS: +6% big play | Chance |
| Uncommon | Ball-Security Clinic | PASS: -3% turnover | Chance |
| Uncommon | Air Show | PASS: -6% incompletion | Chance |
| Uncommon | Run Stuffers | RIVAL RUN: +8% loss | Chance |
| Uncommon | Fourth-Quarter Conditioning | ALWAYS: Offense players +10 stamina | Stamina |
| Rare | Ground Game | RUN: Window +1 yard | Window |
| Rare | Balanced Attack | SWITCH: Window +1 yard | Window |
| Rare | Pass Blanket | RIVAL PASS: +8% incompletion | Chance |
| Very Rare | Two-Minute Drill | ALWAYS: Offense players +8 power | Power |
| Very Rare | Front Seven Film | ALWAYS: Defense players +8 power | Power |

* **Later (good ideas, second wave):** Special Teams Coach, Tempo Install, Run It Back, Run Blitz, Pass Rush, Takeaway Spark, Heavy Legs, Next Man Up, Keep the Chains,
  Bend Don't Break, Halftime Adjustments, Film Loop, Disguise, Star Treatment, Multiple Looks, War Chest, Win Streak, Coach of the Year.
* **Cut:** Deep Rotation (Iron Lungs does it), Card Counter and Empty Hands (hand size), Identity Offense and Identity Defense (counting cards; no defense
  cards), Small Playbook (already paused).
* +8 power for four players is worth the most of any coach, so those two are Very Rare. They cost no more than the others.

## 7. Cards

* **Deck:** 8 offense cards to start, all plain: 2 of each play. Hand of 3 (4 with Big Hand). A played card is replaced. New plays bought in the
  shop join the deck; Remove One Card takes one out, never below 4 cards, nor the last play.
* **No defense cards or deck.** You pick one of four schemes each defensive drive, and buy upgrades for them in the shop.
* **Rarity is strength** (2026-12-29): a Common play is a basic one, and each rarity above it has a stronger effect. New plays always join the deck; they
  never replace a card. Every one costs 2 AP.
* **Eight special cards:**

  | Rarity | Card | Line |
  |---|---|---|
  | Uncommon | REPEAT | +3 if just played |
  | Uncommon | RED ZONE | +4 inside the 20 |
  | Uncommon | LAST 2:00 | Half the clock |
  | Rare | SWITCH | +2 after a pass (or a run) |
  | Rare | COPIES | +1 yard per 2 in deck |
  | Rare | FRESH LEGS | No stamina. +8% big play |
  | Very Rare | GROWS | +1 yard each use |
  | Very Rare | WEAR DOWN | Next scheme stops +4 |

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
| Challenge | Keep, changed: a card in the deck, sold like any Rare card (2027-01-02). Each copy works once a match. It undoes your last play or missed field goal. Everything goes back but the clock |

## 8. Shop

| Today | Decision |
|---|---|
| TEAM and PLAYBOOK, 12 AP a week, AP carries over, Next Day, two more slots a section | Keep |
| Rarities unlock at weeks 3, 5, and 7 | Keep |
| Prices | **One for each kind**, whatever the rarity: player upgrade 2, new card 2, assistant coach 4, Transfer 5, scheme upgrade 2, Bye Week 6, card upgrade 4, Remove One Card 2 |
| Rarity | When it unlocks, and how strong it is. Every unlocked rarity is equally likely. Never dearer |
| Player upgrades, whole run | Change: one size a rarity. Power +2, 4, 6, 8. Big play +2, 4, 6, 8%. Stamina +4, 8, 12, 16. Defenders: power, stamina, or turnover +1, 2, 3%, starting at Uncommon. **No limit on how many one player holds**, but never offer one that would do nothing, or a stamina size that helps no more than a smaller one |
| Player upgrades, next game only | Cut |
| Transfers | Keep the Rare one, with one perk. Cut the two-perk Very Rare one. The old player's upgrades are lost, as today, so a Transfer has two strengths, no weakness, and 8 more power than a drafted player |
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
* **Built in step 1** ([rules/match.md](rules/match.md)): Challenge (a card since step 4D-2), one more card for Big Hand, and the coin toss: call HEADS or TAILS, and the winner picks RECEIVE or KICK.
* **Your coaches stand on the sideline**, beside your cards, all match: head coaches left, assistants right. Pick a card or a scheme and the ones
  helping it light up with what they add ("+1 YARD"). The rest are dim. Sketch: look C in [mockups/godot/step1/who-helped.png](mockups/godot/step1/who-helped.png).
* An incompletion never looks like yards gained and then taken back.
* **Not in the base game:** blocked kicks, kick return touchdowns, safeties, early punts, the 2:00 warning popup, trailing hands from drive to drive.
* A run is 10 to 13 matches of about 3 minutes, plus shops. Step 3 measures the whole run against the 15 to 30 minute goal, which is still being revisited.

## 10. Rivals

* The 100 teams, their colors, and two true labels stay. **No rival coaches, plans, secret perks, habits, or pretend shopping:** that is about 3,000 lines of today's code.
* A rival is a small table: week, difficulty, labels. It gives players' power, scheme strength, and how many special cards. The setup screen before a
  match shows their four offense players' power; their defenders' stays secret.
* Rivals must grow with the user, in steps of 2 power, so that a +2 upgrade counts. +20 power on all four players already wins 75% against a rival that doesn't grow.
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
| 1B. A real iPhone, **after the big playtest** (the user, 2026-12-29) | The game on the user's own phone. Needs Xcode (free) installed by the user. Until then every screen is drawn at an iPhone's shape and tested by touch | It is smooth, and readable at arm's length |
| 2. Run core. **Done 2026-12-29** ([rules/season.md](rules/season.md)) | Draft, deck, shop, rivals by week, season, playoffs, the new save. No screens | A script plays whole seasons; a saved run continues exactly |
| 3. Balance. **Done 2026-12-29** ([measurements](plan-history.md#rebuild-step-3-balance-2026-12-29)) | Simulated seasons with a good player and a new one | Targets in section 13 |
| 3B. Smaller upgrades. **Done 2026-12-29** ([measurements](plan-history.md#rebuild-step-3b-smaller-upgrades-and-equal-rarities-2026-12-29)) | Power +2 to +8, every unlocked rarity equally likely, and no kind of upgrade that beats the rest | Players who favor any one kind win about as much |
| 4A. Pictures first. **Done 2026-12-29: every screen and the match's new look are picked** ([final pictures](mockups/godot/step4/round3/), [the match](mockups/godot/step4/round3/compare-match.png)) | Real pictures, not playable, of the shop, draft, coach pick, and match result in the match's style, with side-by-side choices | The user picks one of each |
| 4B. A run you can play. **Built 2026-12-29, not yet tried by the user** ([the picked looks of the missing screens](mockups/godot/step4b/final/)) | The match in its new look, and the approved coach pick, draft, shop, and result, joined into one saved run from start to finish, with plain stand-ins for the screens still missing. Also the playtest log, and pictures to choose from: main menu, team page, playbook and pick a card, depth chart, bracket, endings, pause, and Collection | A whole run can be played and continued, and the user picks the missing screens' looks |
| 4C. The last screens, then the big playtest. **Done 2026-12-31: the user played it, and it is much less confusing** ([details](plan-history.md#rebuild-step-4c-the-last-screens-2026-12-31)) | The picked screens, built in place of the stand-ins, plus the Collection, settings, playbook cards like the match's, and stamina as a number ([pictures](mockups/godot/step4c/)). No sound or How to Play yet | The user **plays full runs of the whole game and says if it is right.** Rules change here, not after |
| 4D. What the big playtest asked for ([the list](playtest-2026-12-31.md)), in parts. **4D-1 built 2026-12-31 and 4D-1B 2027-01-01, not yet tried by the user** ([details](plan-history.md#rebuild-step-4d-1b-stamina-that-matters-2027-01-01)) | 4D-1: the scheme's leader faces every play, one kind of stamina for both sides, bonuses that always show, clearer words. 4D-1B: stamina that matters. 4D-2: the match layout, with deck and discard pile, and Challenge as a card (**built 2027-01-02, not yet tried by the user**, [details](plan-history.md#rebuild-step-4d-2-the-match-layout-and-challenge-as-a-card-2027-01-02)). 4D-3: the shop and small fixes (**built 2027-01-02, not yet tried by the user**, [details](plan-history.md#rebuild-step-4d-3-the-shop-and-small-fixes-2027-01-02)). 4D-4: sharper pictures | The user plays again and is happy |
| 5. Switch over | Godot becomes the game. `src/`, the Python tests, scripts, and old rules files are deleted, and the rejected looks in `godot/looks/`; docs and AGENTS.md rewritten short. Git keeps the old game | Line goals met, nothing needs Python but the art scripts |
| 6. Sound | Sounds and music move over | The user approves them |
| 7. Tutorial | One play side by side: good scheme, bad scheme, low stamina, better player, with its window and chances moving | Someone new plays a match without help |
| 8. Friends' playtest | Friends who have never seen it play whole runs | Then pick from the "Later" list |
| 9. Stores | Mac and Windows builds for Steam, then the App Store | Both stores accept a build |

Order matters: the user wants one big playtest of the whole game, not feedback on pieces, so steps 2 to 4 come first (2026-12-29). The old game is deleted only
after the user likes the new one, and the tutorial waits because the playtest may change what it teaches.

**Checks in Godot.** `make/check_rules.sh` runs every rules check in about a minute, `make/pictures.sh` draws every moment at three sizes, and `tests/play_window.gd`
plays whole matches by mouse or touch. The comparison with the Python match keeps only the parts that step 4D-1 didn't change on purpose.
A step that changes no Python file doesn't need the Python tests.

**Costs** (checked 2026-12-27). Trying the game on the user's own iPhone is free with Xcode. The App Store needs Apple's program,
[$99 a year](https://developer.apple.com/help/account/membership/program-enrollment). Steam is
[$100 a game](https://partner.steamgames.com/doc/gettingstarted/appfee), given back after $1,000 of sales. Nothing needs paying before step 9.

## 13. Balance targets

Measured again with step 4D-1B's rules (2027-01-01); every table is in [plan-history.md](plan-history.md#rebuild-step-4d-1b-stamina-that-matters-2027-01-01).

* **What decides a play** (the user, 2027-01-01): power about 50%, stamina 30%, big play or turnover 20%. It is 63, 30, 7 on offense and 43, 30, 27 on defense.
* **Titles for a good player who builds a smart team** (2026-12-29): Standard about 1 in 5, Easy 1 in 2, Hard 1 in 15. On Standard that means winning about 85% of
  matches in week 1, 75% by week 10, and 65% in the playoffs. (The old target, 55 to 60% at the start, would reach the playoffs in only about 1 run in 7.)
  A real player already beat the old simulations, so don't ease difficulty from them alone.
* **Where it stands:** the good simulated player wins it all in 61% of Easy runs, 26% of Standard, and 8% of Hard (2027-01-02, with Challenge as a card). The "new player" wins 61% of its Standard matches and 1% of titles.
* **Kinds of upgrade:** a player who favors stamina wins 80% of matches, as a mix does. Power, big play, and turnover were last measured in step 4D-1 (75 to 77%).
* **Too strong:** every defender's upgrade into one of them, 28% of Standard titles against 21% for a mix. Left alone until the user has playtested it (2027-01-02).
* **The final is the hardest match:** the same playoff teams win 64, 54, and 43% against the three rounds of Standard. Inside runs it looks flatter, because only the strongest teams get there.
* **Don't make up for a thin game** (the user, 2026-12-29): trimming the deck beats adding plays partly because most of the options aren't built yet. Leave it alone.
* **Trimming is still strong:** 8 plain cards cut down to 4 is +10 points of wins, nearly all of it from the third and fourth card. Buying plays adds little: 2% of the good player's AP.
* **Windows** leave only one possible scheme on about 88% of first hands, to someone who works it out. The user decided to leave it (2027-01-01).
* No assistant coach moves wins by more than about 12 points, and no head coach by more than about 10.
* Run, pass, balanced, and defense-first builds finish within about 6 points of each other (measured: 74 to 79% of matches). One play over and over loses. Putting every
  upgrade into one player is strong but no better than the best balanced builds.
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
| Stamina bars | 4 for everyone, and a player's stamina is how fast they drain (2026-12-28) |
| When your scheme matches their play | STOPPED! for 3 yards or fewer and no first down, else SLOWED (2026-12-28) |
| Upgrades on one player | No limit (2026-12-29) |
| Upgrades when a Transfer replaces a player | Lost, as today: signing one is still a big win, above all for a player without upgrades (2026-12-29) |
| Season length | 10 weeks and three playoff rounds. Judge it in the big playtest (2026-12-29) |
| What the big playtest needs | The whole game with real screens. Sound and the tutorial come after (2026-12-29) |
| The starting deck | 8 cards, 2 of each play, and a hand of 3; Big Hand holds 4. Something to work on from the first shop (2026-12-29) |
| Limits on big play and turnover chances | None. Being tired cuts them instead: a player's extra big play or turnover chance shrinks for both sides by the percent he has lost (2026-12-29, 2026-12-31) |
| Where assistant coaches are bought | As today: TEAM's first slot (2026-12-29) |
| New plays | Always added to the deck. Common is a basic play, and each rarity above is stronger (2026-12-29) |
| Player upgrades | Bigger ones unlock with the rarities. Power, big play, and stamina of one rarity should add about the same wins. (2026-12-29) |
| Prices | **One price for each kind of item, whatever its rarity:** every player upgrade costs the same, every new play the same, every assistant coach the same. A Transfer costs a little more than a coach, 4 to 6 AP. Rarer is stronger, never dearer (2026-12-29) |
| Rarity odds | Every unlocked rarity is equally likely. Rarity means when it unlocks, not how often it shows up (built 2026-12-29) |
| Power upgrades | +2, 4, 6, 8, not +10 to 40. Big play, turnover, and rivals' growth shrank with them (built 2026-12-29) |
| Being tired | Hurts more: each whole bar lost is 2 yards, not 1 (2026-12-29) |
| Defenders' stamina upgrade | Sold, the same sizes as for offense (2026-12-31; not sold before) |
| Selling an assistant coach | Still half price (2026-12-29) |
| How often a good player wins it all | Standard about 1 in 5, Easy 1 in 2, Hard 1 in 15 (2026-12-29) |
| How step 4's looks are approved | Pictures of the main screens first, then everything is built in the picked style (2026-12-29) |
| The new shop's style | Today's layout, drawn in the match's style (2026-12-29) |
| Pointing at a player upgrade in the shop | His stats before and after: POWER 50 becomes 54 (2026-12-29) |
| Players on the draft screen | Big faces, like the match (2026-12-29) |
| The result screen | Keep the old one's content: score, team stats, and season. Add big plays for both teams; it already has turnovers. Picture: [result](mockups/retro/step22/05-result-win-bright-after-1280x720.png) (2026-12-29) |
| Team colors | One, picked at the start (2026-12-29) |
| Extras before the big playtest | The playtest log and the Collection. No How to Play page (2026-12-29) |
| Colors | Everything for the offense is red and everything for the defense is blue, the match included, in place of runs red and passes blue (2026-12-29) |
| Background and boxes | The old game's plain green field, gray boxes, and one flat color behind each face, the match included (2026-12-29) |
| Rarity and bought offers | A thick border with the rarity's name on a tab of its color; a gray BOUGHT stamp. The game never suggests which coach to sell (2026-12-29) |
| The season's progress bar | On top of every screen of a run but the match, with DRAFT set apart from week 1 (2026-12-29) |
| How step 4B is split | First what is approved, playable, plus pictures of the rest (4B); then the rest (4C) (2026-12-30) |
| PLAYBOOK button | Your deck by play, with how many and their effects, and your four schemes with their upgrades. It never says what is left to draw (2027-01-02). Same screen in the shop and the match. The table of basic numbers goes (2026-12-30) |
| Main menu | The old night stadium in the new style, with small repeating movement: the flags and the crowd (2026-12-30) |
| Team name and color | Set once, remembered, and changed from the main menu. A run asks only for the difficulty (2026-12-30) |
| Buying in the shop | Select, then buy: the first click or tap selects and shows the details, and a BUY button buys (2026-12-30) |
| Depth chart | Everyone on one page: both head coaches, all eight players with perk, stats, and upgrades bought, and the assistant coaches. No flipping (2026-12-30) |
| Movement outside the match | Quick and snappy: the old shop's five animations, cards that lift, and screens that change in about a quarter second. A click skips any of it (2026-12-30) |
| Playtest log | On until the friends' playtest (step 8), then off unless they turn it on. A switch in settings (2026-12-30) |
| Playbook cards | Small upright cards like the match's: face, symbol, red name band, and a gold strip with a special card's name and line, two across in each column ([picture](mockups/godot/step4c/playbook-late-1280x720.png)) (2026-12-31) |
| How stamina shows | A number like power, higher is better ([picture A](mockups/godot/step4c/stamina-picked-A.png)). Since step 4D-1 it is the real rating: drafted players have 60, 50, or 40 (2026-12-31) |
| Settings | Only what works: FULL SCREEN (starts in a window) and PLAYTEST LOG. MUSIC and SOUND come in step 6 (2026-12-31) |
| Collection | Shows everything from the start, and opens from the main menu and from pause (2026-12-31) |
| NEW RUN after a run ends | Starts at once on the same difficulty; MENU to change it (2026-12-31) |
| Who a player faces | The defender who leads the drive's scheme, on every play. The other three rest: only the leader's power, perk, and stamina count (2026-12-31) |
| Stamina between drives | One bar back for everyone on offense; full at halftime (2026-12-31) |
| What tires a player | A play takes 2 bars at a rating of 40, 1 at 60, half at 70, none at 100, and half a bar comes back for a snap off. The scheme's leader pays a quarter of that on every play he faces (2027-01-01) |
| Confusing triggers | They say when it happens: FIRST USE THIS DRIVE, SAME PLAY AGAIN, NOT USED LAST DRIVE, USED LAST DRIVE (2026-12-31) |
| Art | No 8-bit: today's screens with sharper player and coach pictures (2026-12-31) |
