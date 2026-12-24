# Strategy redesign: everything that changes (2026-12-23)

The agreed direction for plan steps 23-33 ([FUTURE_WORK.md](../FUTURE_WORK.md)). Nothing here
is built yet, so the rules files still describe today's game. Numbers are left out on
purpose: step 33 sets them. Points marked **(open)** are not decided.

## The goal

Your coaches and players point you toward a build, and the shop completes it. No pick should
decide the whole run. Runs and passes start equal, and so does every player.

## 1. Plays

* **Four plays replace six:** Inside Run (safe), Outside Run (risky), Short Pass (safe), Deep
  Pass (risky). Every deck built from them should win equally often. Risky plays gain about 1.5
  yards more on average, because steady plays earn first downs more reliably
  ([four-play-fairness.md](four-play-fairness.md)).
* **Each play card names one lead player.** Only the lead's power, stamina, and "when leading"
  perk count, and only the lead gets tired.
* Any of the four offensive players can lead any play, so there are 16 play cards.
* **You start with 8:** every player leads one run and one pass, and every play appears twice.
  The other 8 come from the shop.

| Lead | Inside Run | Outside Run | Short Pass | Deep Pass |
|---|---|---|---|---|
| QB | QB Sneak | Read Option (start) | Rollout | Deep Bomb (start) |
| RB | RB Dive (start) | Toss Run | Screen Pass (start) | Wheel Route |
| WR | WR Reverse | Jet Sweep (start) | Slant (start) | Go Route |
| O-line | Power Run (start) | Pulling Guard | Quick Pass | Play-Action (start) |

  The card itself shows only the play type and the lead's position (INSIDE RUN, RB). These
  football names appear only in the detailed description: the hover box and the Collection.
* **Removed:** plays setting each other up, and the penalty for repeating a play.

## 2. Defense calls

* **Four calls**, one to stop each play, each led by one of the four defenders: 16 call cards,
  start with 8, built the same way as the offense.
* **Three results instead of two:** the exact play is a big stop; the right type (run or pass)
  but the wrong play is a small stop; the wrong type gives the offense the advantage.
* You still make one call per drive, and the rival's call stays secret. The small stop must
  be kept secret too.
* Rivals still learn your habits, more as difficulty rises: they pick their call at random,
  leaning toward your recent plays by 25% on Easy, 50% on Standard, and 75% on Hard. They never
  always take the best guess, which would bring back the repeat penalty in disguise.

## 3. Players and perks

* **Perks are separate from positions.** 10 offense perks and 10 defense perks; any offensive
  player can have any offense perk, and the same on defense.
* Each run pairs positions and perks at random. **The draft never guarantees a perk that fits
  your coach.** The three choices always have different perks.
* Players are named perk + position: Bulldozer QB, Clutch WR.
* Each perk has its own face, reused on every body (20 faces).
* Today's 56 named players, their perks, and the Basic players go away.
* A few rerolls for the whole draft, about three **(open)**.
* Whether two of your players can have the same perk **(open)**; suggested: no.

| Offense perk | Idea | Defense perk | Idea |
|---|---|---|---|
| Bulldozer | Runs led by this player gain more yards. | Brick Wall | Rival runs lose yards when this player leads. |
| Sky High | Passes led by this player gain more yards. | No-Fly | Rival passes lose yards when this player leads. |
| Broken Record | Repeating a play with this lead gains more yards. | Stubborn | Same call as last drive: stronger defense. |
| Wild Card | Each new play this drive adds yards. | Shapeshifter | Different call from last drive: stronger defense. |
| Spark Plug | First downs led by this player draw a card. | Pickpocket | A 3rd-down stop makes the rival discard. |
| Moneybags | Unspent AP makes your team stronger. | Bounty Hunter | Each takeaway gives you AP. |
| Clock Killer | While leading, your plays use more time. | Closer | While leading, your defense gets stronger. |
| Clutch | 4th-down plays led by this player gain more. | Last Stand | Stronger defense inside your own 20. |
| Iron Man | This player never gets tired. | Bruiser | Rival players tire faster. |
| Home Run | Big plays are more likely with this lead. | Ball Hawk | Takeaways are more likely with this lead. |

  Defense perks are slightly stronger than their offense partners. Run and pass are true
  counters; the rest share a theme but always have a use, since you draft before knowing your
  opponents. Shapeshifter should be a bit stronger than Stubborn.

## 4. Transfers

* A Transfer is a random position with random perks and better stats: one perk or two.
  Suggested **(open)**: Rare has one perk and costs 4 AP, Very Rare has two and costs 6 AP.

## 5. Head coaches

* **Built in step 26:** Run Heavy, Many Plays, Takeaways, and Same Call
  ([rules](rules/shop.md#head-coaches), [measurements](head-coach-balance.md)).
* Decided: a head coach is one simple rule and nothing else. No position or power bonus, no
  weakness, and no Balanced coaches. You pick one a side, not a pair.
* Each coach must support at least three different winning builds.
* Up to eight themes per side; the rest come in step 28.

| Offense theme | Defense theme |
|---|---|
| Run heavy | Stop the run |
| Pass heavy | Stop the pass |
| Same play | Same call |
| Many plays | Many calls |
| Draw cards | Mess with their hand |
| Save AP | Takeaways |
| Control the clock | Wear them down |
| 4th Down Specialist: 4th-down plays gain more, field goals are likelier, punts go farther | Bend, don't break |

* Takeaways can work: in 900-game week 1 tests, raising the chance on every rival play by 2 / 4 /
  6 points moved wins from 36% to 44 / 55 / 62%. The total bonus needs a cap. (Step 26 measured
  even teams: 3 points won 69.5%, so the coach gives 1, and at most 6 with Ball Hawk.)

## 6. The shop

* **Play and call cards** are sold by play and lead, so you can chase a play or a player.
* **Special versions** stay, on the new cards. Add some that reward a strategy (today only
  Grows does) and one defense version for takeaways.
* **Shop coaches:** fewer that suit any team, more that fit one strategy. Next Man Up and Deep
  Rotation overlap with Fourth-Quarter Conditioning and Iron Lungs. Anything about repeats,
  Deep Pass only, or six-card counts needs a new rule. List: [shop-review-23.md](shop-review-23.md).
* **Player upgrades** matter more: a player's power counts only on cards they lead, so
  upgrading a star means buying cards for them.
* **Card services:** Power Upgrade and No-Tire Upgrade affect the card's lead.
* **Shop odds** are set per item in step 33.

## 7. Card look

* The lead player must be recognized at once, at every card size.
* **Chosen: idea C** in [lead-cards.png](mockups/balatro/lead-cards.png), the whole player in
  action with the position in the corner. The position label always shows.
* **Every position gets its own stance.** Today O-line and D-line share a picture, and so do
  cornerbacks and safeties. New art, in the same pixel style, from the user's three reference
  photos (not kept in the project, since they are other people's pictures):

| Position | Stance |
|---|---|
| D-line | Low three-point stance facing left: one hand on the ground, back flat, hips high, head down and forward, the other arm bent by the knee. |
| Linebackers | Ready to strike: chest up, head up, knees bent, feet wide and staggered, arms out at the sides. |
| Cornerbacks | Facing the viewer: feet close together, knees bent, leaning forward at the waist, head up, both arms hanging loose by the knees. |
| O-line, safeties | Keep today's pictures. |

  D-line faces left because the O-line's picture is already a three-point stance facing right.
  Linebackers must stay clearly wider and more aggressive than the upright safety.

## 8. Wording

* Every effect is one line of 5-10 plain words, everywhere it appears. Exact limits and
  exceptions live only in the Collection.
* If an effect can't be said that way, the effect changes.

## 9. What must change with it

* **Rivals:** drafting, shopping, choosing plays, and choosing calls.
* **Saves:** a new format. A run started before the change can't be converted fairly. Suggested
  **(open)**: move it aside, never delete it, and explain; profile and settings are kept.
* **Screens:** hand, defense strip, field replay, shop, Playbook, Depth Chart, draft, coach
  pick, Collection, How to Play, and the perk tray.
* **Tests and rules files** for all of the above.

## What stays the same

Downs, scoring, halves, overtime, kicks, and the 2:00 warning; ten weeks, three playoff
rounds, and three losses; AP, Next Day, rarity weeks, Sponsor, Bye Week, and Payday cards;
bonus and energy cards; one defense call per drive and the rival's secret call; the look,
movement, popups, and Collection.
