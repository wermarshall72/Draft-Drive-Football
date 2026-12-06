# Strategy: Proposal

Status: **approved; build steps 1-4 done** (2026-11-29; steps 1-4 built
2026-12-04, see §16). Decisions 16-33 (§18) came during the build and
override the sections they name: stops on your own snaps stay secret, no
"outmatched" WHY text, no "STOPPED N TIMES" line, only Hard changes its call
(once per drive), no on-screen habit hints, and setups shown only through YDS LIVE. Every question in §18 is
answered; three answers differ from the first draft's recommendation (no
draw-pile look at a re-set, YDS LIVE includes the rival's keying, Green Dog
unchanged), and the sections below are updated to match. No game code has
changed. Every number in §13 comes from a throwaway prototype,
`scripts/prototype_strategy.py`, which patches the engine in memory (never on
disk) and plays seeded seasons the way `scripts/measure_football_balance.py
--season` does. Delete the prototype once the build's own measurement
replaces it.

This is part of Project plan step 7 in [FUTURE_WORK.md](../FUTURE_WORK.md)
(difficulty tuning). The format follows
[play-rebalance-proposal.md](play-rebalance-proposal.md),
[player-perks-proposal.md](player-perks-proposal.md),
[transfers-proposal.md](transfers-proposal.md) and
[ai-shopping-proposal.md](ai-shopping-proposal.md).

## 0. Summary

**What changes, in plain words.**

- **The rival learns your habits (idea 1).** It remembers your last 6 play
  calls and leans its defense toward what you call most. Standard and Hard
  rivals also may change their call after each of your first downs (Hard also
  right after it stops you), so one stop no longer tells you their call for
  the rest of the drive. You see a "THEY'RE KEYING ON YOUR RUNS" warning built
  from your own calls, never their call.
- **Every play explains itself (idea 2).** One tag on each card before the
  snap ("SET UP +2", "WR TIRED", "KEYED") and one short WHY line after it
  ("YOUR QB + WR OUTMATCHED THEM", "SET UP BY YOUR RUN (+2)"). Whether
  their call stopped your play stays secret (decision 16).
- **Guessing matters more (idea 3).** A stopped play now loses yards a
  quarter to half the time (passes get sacked) and turns the ball over a bit
  more; an open play gains about half a yard more. The gap between a right
  and wrong guess grows from 3.7 to 5.7 yards a snap.
- **Plays set each other up (idea 4).** Five setups (a run sets up
  Play-Action, Play-Action sets up the deep shot, a deep shot sets up the
  Screen, outside sets up inside and back) and one repeat rule (the same kind
  of play again: −1.5 yards a time). Your hand of three lets you plan it.
- **Every card has a trait (idea 5).** For example Power Toss +2 yards on 3rd
  and short, Jet Sweep's breakaways doubled on 1st down, Bubble Screen can't
  be intercepted. Basic cards are the steady "fundamentals".
- **Players get tired (idea 6).** Each snap a player is in costs energy
  (less with more stamina), sitting out rests them; a worn-out player loses
  up to 30% of their power. Energy shows on the cards and the Depth Chart.
- **Shorter halves (recommended).** 10-minute halves instead of 15 cut snaps
  by a third, which pays for the extra reading time.

**What it does, measured** (seeded seasons, §13). A stand-in that clicks the
biggest number like the playtest did is stopped on 20% of snaps instead of
8%, and wins **65%** of games against Standard rivals instead of **75%** (Hard
63% → 57%; Easy about the same, 81% → 84%). A stand-in that mixes its calls now
wins about 5 points more than the biggest-number one; today the two are equal.

**What it does not do.** It does not make Easy harder or Hard clearly harder
than Standard (those stay step-7 dials, decision 13), and it does not get a
run to 15-30 minutes: with 10-minute halves a run stays about as long as
today (about 56 minutes, §12). That needs fewer weeks or faster shops
(decision 14).

**Nothing about the secret call changes**: the rival's call, its family, its
traits and its tired defenders are never shown (§3.3, §11). Save format 10
adds one new event (the rival's re-set); everything else is rebuilt from the
match events (§14). Decisions are recorded in §18; the build order is §16.

## 1. The problem, measured

**In short.** Today the best play is almost always "the biggest YDS LIVE
number, unless you were just stopped by that family". The log and the
prototype agree.

From the first full playtest log (Standard, CHAMPION 8-1,
`summarize_playtest_log.py`):

| Measure | Playtest |
|---|---|
| Active run time | 59.2 min (draft 2.0, shops 15.4, matches 41.6) |
| Inside a match | choosing plays 36%, replays 29%, defense calls 15%, other decisions 9%, result boxes 7%, result screens 3% |
| Offensive play calls per match | 40.8, at **1.9 seconds** each |
| Your scoring drives | **62%** (3.69 points a drive, 7.39 yards a snap, 11% three-and-outs) |
| Rival scoring drives | **21%** (1.13 points a drive, 5.35 yards a snap, 37% three-and-outs) |

Why the biggest number wins today:

- **The rival never learns.** It picks one call per drive from its two-card
  hand by down and distance only (`_likely_offensive_play_score`), with no
  memory of what you have called.
- **A stop is easy to read.** The game never says your play was stopped,
  but a stopped play gains about 3 yards instead of 6.5 and the call lasts
  the whole drive, so one short gain is a strong hint and you avoid that
  family. In the prototype a player who knows every stop and does exactly
  this is stopped on only **8%** of snaps (an upper bound: a real player only
  guesses).
- **Being stopped is cheap.** A stopped play averages about 3 yards instead of
  about 6.5 (§4), and rarely loses yards or the ball.
- **Fatigue barely exists.** `_adjusted_player_power` costs at most
  10% × (1 − stamina), the same for the whole team, ramping in over the first
  30 snaps of the match. A 55%-stamina QB loses 4.5% power at most, however
  often you call him.
- **Cards in a family are the same play.** Named variants differ only in base
  yards and clock, so the strongest card of the strongest family is the call.

**The human stand-ins.** The existing season measure plays your side with the
Standard AI, which does not exploit the stop it sees and so understates you
(it scores on about 44% of drives in weeks 1-3; you scored on 62%). The
prototype adds two stand-ins for you:

- **"Biggest number" (greedy):** calls the hand card with the highest YDS LIVE
  (`calculate_blind_play_estimate`), skipping a family it has seen stopped
  until the rival may have reset its call. This is how the playtest felt.
- **"Mixer":** the player the proposal wants to reward. It scores each card by
  YDS LIVE plus its first-down chance, minus how likely the rival is to be
  keying on that family times how much a stop costs.

Both shop like the Standard AI. Today, "biggest number" scores on
**54%** of drives against Standard rivals, between the
Standard-AI stand-in and you.

## 2. Idea 1: the defense learns your habits

> **As built (decisions 19-21):** every rival leans its drive-start call on
> your habits as below, but only **Hard** changes its call mid-drive, **once
> per drive**, right after one of your first downs, by silently swapping the
> call in force with a hand card. Hard keeps its matchup scoring with the
> habit-blended guess in place of its down-and-distance term (the
> guess × stop-cost rule below measured weaker than today's Hard). Nothing in
> §2.5 or §2.6 is shown; a later tutorial teaches it.

**In short.** The rival remembers your last 6 play calls and leans toward
stopping what you call most. Standard and Hard rivals also re-set their call
on every first down, so one stop no longer tells you the call for the rest of
the drive. You see your own habits (a "they're keying on your runs" warning),
never their call.

### 2.1 What the rival remembers

- **Your last 6 offensive calls this game**, across drives and halftime;
  two-point tries count. The memory starts empty each game.
- Why 6: it is about one drive (drives average about 6 snaps), so
  a run-heavy drive is still remembered on the next drive, while a habit from
  the first quarter fades. "This drive only" forgets too fast to punish
  anything; "the whole game" punishes an early habit forever and reacts too
  slowly to be readable.
- The memory is the family of each call (Toss Run, Option, Inside Run, Screen,
  Play-Action, Deep), not the card.

### 2.2 How the rival picks its call

The rival guesses how likely you are to call each family next, then picks the
call in its options that stops the best guess:

> guess(family) = (1 − *w*) × situation(family) + *w* × habit(family)

- **situation** is today's down-and-distance guess (`_likely_offensive_play_score`:
  short yardage and the goal line favor Inside Run and Option; 8+ to go and 3rd
  and 6+ favor Play-Action and Deep), scaled so the six add to 1.
- **habit** = (your calls of that family in the last 6 + 0.5) ÷ (calls
  remembered + 3). With no calls yet every family is 1/6.
- **Options:** at the start of a drive, the two cards in its defensive hand
  (as today). At a re-set (§2.3), keep the current call or play either hand
  card instead (the played card cycles to discard and draws a replacement, as
  every played card does).

| Difficulty | Weight *w* on your habits | How it picks among its options | Re-sets its call |
|---|---|---|---|
| Easy | 0.25 ("barely") | at random, weighted by guess + 0.15 | never (one call per drive, as today) |
| Standard | 0.60 | the call that stops the highest guess | at each new set of downs |
| Hard | 0.90 ("strongly") | the highest guess × how much a stop hurts that family (§4: Option 8, Deep 6.5, Toss and Screen 6, Play-Action 5.5, Inside Run 4.5 yards) | at each new set of downs, and right after any snap of yours it stopped |

Hard also knows the setup chains (§5): after your snap, it adds 0.15 to the
guess for the families that snap sets up (after a run, Play-Action).

At a re-set the rival chooses only from what it holds: keep the current call
or play one of its two hand cards (decision 2; it does not look at its draw
pile). The rival is still limited by what it holds. Even a perfect read stops
you only when it holds the right card, so a deck's make-up (the scouting line)
still matters, and Defensive Draw cards matter more.

### 2.3 Re-sets: the guessing lasts the whole drive

- **When:** Standard and Hard may re-set the call each time you make a first
  down (a new set of downs). Hard also may re-set right after any snap of
  yours its call stopped ("they know you know"). Easy keeps one call per drive.
- **Not every snap.** A re-set on every snap would make the stop you see
  worthless and the call unreadable, and would cycle the rival's defensive
  deck about three times faster. Once per set of downs keeps a short, readable
  window: a stop tells you their call until your next first down.
- **Your defense does not change.** You still pick one call per drive (defense
  stays light), plus Green Dog.
- **No new events for you to watch.** A re-set is silent; the strip shows the
  same line after every first down whether or not they changed (§2.5).

### 2.4 Perks that touch the call

| Perk | Today | With this proposal |
|---|---|---|
| Read Keys (L4) | The owner sees the rival's offensive hand while choosing a call | **Your owner:** unchanged (you choose once per drive). **AI owner:** its guess counts only the families in your hand, at the drive start and at every re-set, so an AI Read Keys gets stronger. |
| Green Dog (L6) | After a rival 3rd/4th-down conversion, the owner may swap its call (1/game) | **Unchanged** (decision 4). The conversion is a first down, so a Standard or Hard AI owner gets a re-set then anyway; Green Dog stays your one mid-drive swap and is still worth having for an Easy owner. |
| Hot Route (W1) | At the drive start, swaps your weakest stopped card | Unchanged: it reads the opening call only. |
| Release Read (W6) | A Play-Action of 8+ yards makes the rival swap a random call | Unchanged; it is a forced random re-set. |
| Film Study, Silent Count | Stop / ignore a stop | Unchanged. |

### 2.5 What you see

All of it is computed from your own calls, with the same thresholds at every
difficulty, so it says nothing about the rival's hand or call.

| Where | What | When |
|---|---|---|
| Outcome strip, while you choose a play | **YOUR LAST 6** as six small ticks (red run, blue pass), oldest on the left | always |
| Outcome strip, warning line (replaces the tip line) | "THEY'RE KEYING ON YOUR RUNS" / "...ON YOUR PASSES" | 4+ of your last 6 calls are runs (or passes) |
| | "THEY'RE KEYING ON YOUR TOSS RUN" (any family) | 3+ of your last 6 are one family; this wins over runs/passes |
| Hand cards | a **KEYED** tag (red) on cards of the keyed family or type | while the warning shows |
| Outcome strip after your first down | "NEW SET OF DOWNS · THEY MAY RESET THEIR CALL" | every first down vs Standard and Hard |
| ~~Outcome strip after a stop~~ | ~~"STOPPED · THEY MAY RESET THEIR CALL"~~ | dropped by decision 16 (it would reveal the stop) |
| How to Play, "Offense vs defense" | "Rivals remember your last 6 calls. Mix it up: the more you repeat a kind of play, the more likely they are waiting for it." | always |

Never shown: their call, its family, whether a re-set changed anything, or
the rival's guess numbers.

### 2.6 Your defense reads their habits too

The scouting line (today "SCOUTING · HOUNDS LEAN DEEP PASS", from the rival's
whole deck) adds the rival's last 6 calls when you pick your one call per
drive: "SCOUTING · HOUNDS LEAN DEEP · LAST 6: 4 RUNS". The AI offense mixes by
difficulty (§9), so this helps most against Easy and Standard.

## 3. Idea 2: explain every play, concisely

**In short.** One short line on each card before the snap, one short "why"
line after the result. Everything said is either public (your players, your
cards, your history, the situation) or a stop you ran into, which you already
see today.

### 3.1 Where each piece goes

| Place | Today | Proposal | Budget |
|---|---|---|---|
| Hand card, family line (under the name) | family label, or a gold perk note | **one tag**, the first that applies: KEYED (red), a TIRED position ("WR TIRED", orange), SET UP +N (green), TRAIT +N (gold, the card's trait is on), REPEAT −N (red), then the perk note, then the family label | 2 words, ≤ 14 characters |
| Hand card, art tile | contributor codes ("QB+WR") | the same codes, each with a small 3-segment energy bar (§7) | no words |
| Hand tooltip (hover/focus), first line | — | **the read**: your pair and its edge, then the family's style: "QB + WR · EDGE +6 · DEEP SHOT, RISKY" | ≤ 10 words |
| Hand tooltip, then | expected yards, miss or fumble chance, clock, "Rival call: secret" | the same four, with up to three modifier lines between the clock and "Rival call: secret": "Set up by your run: +2 yds, −8% miss", "Repeat: −1.5 yds", "WR tired (52%): −14% power", "Trait: +2 yds on 3rd and short" | ≤ 8 words each |
| Outcome strip, after your snap | the result headline and perk callouts | adds a **WHY** sub-line: at most two reasons, biggest first | ≤ 8 words |
| Play Log | one line per snap | the same WHY text after the result, after a "·" | ≤ 8 words |
| Rival's snaps (you on defense) | result and callouts | the same WHY line about their snap: "RAN INTO YOUR CALL", "SET UP BY THEIR RUN", "THEIR RB TIRED" | ≤ 8 words |

**The read line's words.** EDGE is your pair's coached power against the
rival defense's average defender (the same blind average YDS LIVE uses):
"EDGE +N" when you are N% stronger, "EVEN" within 3%, "OUTMATCHED −N"
otherwise. The style word comes from the family: Inside Run "SAFE RUN", Toss
Run "EDGE RUN", Option "BOOM-OR-BUST RUN", Screen "SAFE THROW", Play-Action
"MID-RANGE THROW", Deep "DEEP SHOT, RISKY".

### 3.2 The WHY reasons, in priority order

| Reason | Text (examples) | Shown when |
|---|---|---|
| Ran into your call | "RAN INTO YOUR CALL" | **rival snaps only**: your call stopped their play (you know your own call). Your own snaps never say STOPPED (decision 16). |
| Turnover | "INTERCEPTED", "FUMBLE" | a turnover |
| Breakaway | "BREAKAWAY" | as today |
| Setup | "SET UP BY YOUR RUN (+2)" | a setup applied |
| Tired | "YOUR WR WAS TIRED (−14%)" | a contributor below 75% energy |
| Repeat | "THEY SAW IT COMING (−3)" | the repeat penalty applied |
| Trait | "POWER TOSS: SHORT-YARDAGE +2" | the card's trait applied |
| Edge | "YOUR QB + WR OUTMATCHED THEM" / "THEY OUTMATCHED YOUR RB + O-LINE" | blind edge of 10%+ either way |

### 3.3 Not revealing the call

- Before the snap everything comes from the blind estimate (§10.4) and your
  own state; YDS LIVE already works this way.
- After your snap nothing names their call or says whether it stopped you
  (decision 16): a sack on a stopped pass shows as a plain loss ("−6
  YARDS"), the same kind of hint a stopped Option's loss already gives. On the
  rival's snaps "RAN INTO YOUR CALL" is fine: you know your own call.
- **Never shown:** the rival's defense trait (§6.2) and the energy of the
  rival's defenders (both would reveal which call they made), and any reason
  that depends on the call beyond the stop. The rival's defense traits join
  `scheme_keyed_defense`: they still work, but their callouts and Play Log
  lines are hidden when the call is the AI's.
- Reasons come from a fixed list, so the reason picked never depends on the
  rival's hidden traits or tired defenders.

## 4. Idea 3: bigger swings

**In short.** A stopped play really struggles: it loses yards about a quarter
to half the time (passes get sacked or blown up) and turns the ball over a
little more. An open play gains about half a yard more than today. The gap between
guessing right and wrong grows from 3.7 yards a snap to 5.7.

### 4.1 New values in `FAMILY_PROFILES`

"Open" means the defense call does not stop the family. The stop multipliers
(defense power ×1.12, offense ×0.96) stay.

| Family | Open-play bonus (new) | Stopped: yards off (today → new) | Stopped: loss chance added (today → new) | Stopped: turnover added (today → new) | Stopped: incompletion added (today → new) | Stopped: breakaway × (today → new) |
|---|---|---|---|---|---|---|
| Toss Run | +0.5 | 0.5 → **2.0** | 8 pp → **17 pp** | 0.5 → **1.5 pp** | — | 0.5 → **0.4** |
| Option | +0.5 | 2.5 → **3.0** | 20 pp → **24 pp** | 3.0 → **3.5 pp** | — | 0.3 → **0.25** |
| Inside Run | +0.25 | 0.5 → **1.5** | 6 pp → **12 pp** | 0.5 → **1.0 pp** | — | 0.5 (same) |
| Screen Pass | +0.5 | 0.5 → **2.0** | 0 → **16% sack** before the throw (1-5 yds) | 0.5 → **1.5 pp** | 4 → **6 pp** | 0.5 → **0.4** |
| Play-Action Pass | +0.5 | 0.5 → **1.5** | 0 → **9% sack** (1-7 yds) | 0.5 → **2.0 pp** | 4 → **8 pp** | 0.5 → **0.4** |
| Deep Pass | +0.75 | 0.5 → **2.0** | 0 → **5% sack** (1-8 yds) | 0.5 → **3.0 pp** | 4 → **8 pp** | 0.5 → **0.3** |

The open bonus is added like any additive perk yard (before the coach family
multiplier and the −5 to 25 cap). The prototype first tried twice these
bonuses (+1 yard; +1.5 Deep): good guesses then paid back so much that the
greedy player lost almost nothing (§13.4), so they were halved. **Build note:** the prototype modeled a pass sack as
a loss rolled on a completed pass (20 / 15 / 10 pp of completions); the build
rolls the sack before the throw (a stopped pass: sack chance, then the catch
roll), so the chances are per attempt (16% / 9% / 5%) to keep the same
average. Two-point tries are never sacked. The sack shows only as a loss.

### 4.2 Before and after, single snaps

Equal 50-power players, stamina 55%, 1st and 10 at the own 30, every card in
the family equally, 6,000 snaps per row (prototype `--snaps`).
"Loss" is any non-turnover result below zero; incompletions count as 0 yards.

| Family | Open: mean yards (today → new) | Stopped: mean yards | Stopped: loss of yards | Stopped: turnover | Stopped: incompletion | Open − stopped gap |
|---|---|---|---|---|---|---|
| Toss Run | 6.83 → 7.36 | 3.01 → **1.23** | 17% → **39%** | 2.4% → 3.3% | — | 3.8 → **6.1** |
| Option | 6.95 → 7.46 | 0.73 → **0.10** | 47% → **53%** | 5.5% → 6.2% | — | 6.2 → **7.4** |
| Inside Run | 6.23 → 6.53 | 2.74 → **1.60** | 11% → **25%** | 2.3% → 2.5% | — | 3.5 → **4.9** |
| Screen Pass | 6.05 → 6.40 | 2.90 → **0.81** | 9% → **33%** | 1.5% → 2.3% | 20% → 22% | 3.2 → **5.6** |
| Play-Action Pass | 6.25 → 6.67 | 3.55 → **2.00** | 1% → **11%** (sacks) | 2.3% → 2.7% | 35% → 39% | 2.7 → **4.7** |
| Deep Pass | 8.23 → 8.63 | 5.26 → **3.14** | 0% → **5%** (sacks) | 2.4% → 3.5% | 50% → 55% | 3.0 → **5.5** |
| **Average** | **6.76 → 7.18** | **3.03 → 1.48** | | | | **3.7 → 5.7** |

Open plays keep today's loss and turnover rates (the new numbers only apply
when stopped). Per snap, turnovers rise less than losses: a stopped play's
turnover chance goes up about 1 point, its chance of losing yards by 10 to 24
points. The turnover risk is mostly in the passes (stopped Deep: 55% miss,
3.5% interception, 5% sack).

## 5. Idea 4: plays that set each other up

**In short.** What you called on the previous snap of this drive can set up
the next call, and calling the same family again gets weaker. Five setups and
one repeat rule; they chain into a loop, so every family both sets up and is
set up.

### 5.1 The six rules

| # | Rule | Effect on the next snap | Card tag |
|---|---|---|---|
| 1 | **Run → Play-Action.** Any run sets up a Play-Action Pass. | +2 yards, −8 pp incompletion | SET UP +2 |
| 2 | **Play-Action → Deep.** The safeties bit; go over the top. | −8 pp incompletion, breakaway chance ×1.5 | SET UP |
| 3 | **Deep → Screen.** The defense backed off; throw underneath. | +2 yards, breakaway chance ×2 | SET UP +2 |
| 4 | **Outside → Inside.** A Toss Run or Screen sets up an Inside Run. | +1.5 yards | SET UP +1.5 |
| 5 | **Inside → Outside.** An Inside Run sets up a Toss Run or Option. | +1.5 yards | SET UP +1.5 |
| 6 | **Repeat.** The same family as your previous snap. | −1.5 yards for each straight repeat (−1.5, −3, −4.5...); basic cards are exempt (§6.1) | REPEAT −1.5 |

- Only the **previous snap of this drive** counts (the first snap of a drive
  has no setup). Kicks, bonus cards and two-point tries are not snaps.
- A setup counts whatever happened on the earlier snap (an incomplete Deep
  Pass still sets up the Screen): it is about what the defense just saw.
- Setups do not depend on the rival's call, so they are in YDS LIVE, the tag,
  and the tooltip before the snap.
- The loop: Inside → Toss/Option → Play-Action → Deep → Screen → Inside.

### 5.2 Why the hand of three makes this plannable

You always see your next options: a played card is replaced and the other two
stay. So with a Play-Action card in hand you call a run first and hold the
Play-Action for next snap, and the card shows SET UP +2 before you commit.
Draw bonus cards widen the choice, and the shop's Remove One Card and new
cards let you build a deck around chains you like (for example extra Inside
Runs and Play-Action Passes). The repeat rule keeps you from leaning on one
strong card, and the rival's memory (§2) punishes a chain you run the same
way every time: Hard knows the chains too.

### 5.3 Three example drives

Hand of three each snap; the new card drawn after each call is in brackets.

**Drive A: run, then play-action, then the deep shot.** 1st and 10, own 25.
Hand: Inside Run, Play-Action Pass, Go Route.
1. Inside Run: +4 (draws Screen Pass). Play-Action now shows SET UP +2.
2. 2nd and 6: Play-Action Pass (+2 yds, −8% miss): +11, first down (draws
   Toss Run). Go Route now shows SET UP (−8% miss, more breakaways). The strip
   says NEW SET OF DOWNS · THEY MAY RESET THEIR CALL.
3. 1st and 10: Go Route: incomplete. Screen now shows SET UP +2.
4. 2nd and 10: Screen Pass: +9.

**Drive B: the predictable drive (what the playtest did).** Hand: Deep Pass,
Post Route, Screen. The QB + WR edge is big, so Deep is the biggest number.
1. Deep Pass: +14, first down.
2. Post Route: REPEAT −1.5. Incomplete.
3. Deep Pass (basic, no repeat penalty): +6. The strip now warns THEY'RE
   KEYING ON YOUR DEEP PASS, and the QB and WR are WINDED.
4. 3rd and 4: the only non-Deep card is the Screen (after a Deep: SET UP +2).
   Against Standard and Hard, the first down in step 1 let them reset, and 3
   of the last 6 calls were Deep, so a Deep call is likely waiting: calling
   Deep again risks a sack or interception.

**Drive C: inside-outside with a tired back.** Hand: Inside Zone, Power Toss,
Read Option.
1. Inside Zone: +5. Power Toss shows SET UP +1.5; Read Option too.
2. Power Toss: +7, first down. The RB (stamina 52%) has played two snaps:
   82% energy.
3. Counter Run (drawn): after a Toss Run its trait doubles the setup (+3), but
   the RB would be at 74%: WINDED. Read Option (QB + O-line) rests the RB
   instead (+5% energy a snap).

## 6. Idea 5: situational cards

**In short.** Every card gets one trait. The six basic offensive cards share
one ("Fundamental: no repeat penalty") and the six basic defense calls share
one ("Fundamental: your defenders tire half as much"), so the starter deck is
the steady one. Named cards get a situation where they shine. Card IDs,
families, base yards and clocks are unchanged. Every line is 60 characters or
less (the longest is 49).

### 6.1 Offensive cards (36)

| Family | Card ID | Card | Trait (card line) | Overlaps |
|---|---|---|---|---|
| Toss Run | `toss_run` | Toss Run (basic) | Fundamental: no repeat penalty | — |
| Toss Run | `power_toss` | Power Toss | 3rd/4th and 3 or less: +2 yards | Pull Lead (O4), Keep Read (R2), Push the Pile |
| Toss Run | `jet_sweep` | Jet Sweep | 1st down: breakaway chance doubled | Second Gear |
| Toss Run | `pitch_sweep` | Pitch Sweep | After an Inside Run: setup bonus doubled | — |
| Toss Run | `stretch_toss` | Stretch Toss | Tires your QB and RB half as much | stamina upgrades, Fourth-Quarter Conditioning |
| Toss Run | `crack_toss` | Crack Toss | If stopped: no tackle for loss | Keep Read (R2) |
| Option | `read_option` | Read Option (basic) | Fundamental: no repeat penalty | — |
| Option | `zone_read` | Zone Read | 2nd down: +1.5 yards | — |
| Option | `speed_option` | Speed Option | Breakaways and losses both 1.5x as likely | — |
| Option | `qb_sneak` | Quarterback Sneak | 3rd/4th and 2 or less: +3 yards | Pull Lead (O4), Push the Pile |
| Option | `bootleg_keeper` | Bootleg Keeper | Right after a Play-Action call: +2 yards | a seventh, card-only setup |
| Option | `qb_keeper_pa` | Keeper off Play-Action | Inside their 10: +1 yard and no fumble | Short Memory |
| Inside Run | `rb_run` | Inside Run (basic) | Fundamental: no repeat penalty | — |
| Inside Run | `inside_zone` | Inside Zone | Tackle-for-loss chance halved | Fall Forward (R6) |
| Inside Run | `counter_run` | Counter Run | After a Toss Run: setup bonus doubled | Downhill (R5) |
| Inside Run | `power_run` | Power Run | Goal to go or 3rd/4th and 3 or less: +2 yards | Pull Lead (O4), Push the Pile |
| Inside Run | `trap_run` | Trap Run | 1st down: +1.5 yards | — |
| Inside Run | `draw_play` | Draw Play | 3rd and 7 or more: +3 yards | — |
| Screen | `screen_pass` | Screen Pass (basic) | Fundamental: no repeat penalty | — |
| Screen | `bubble_screen` | Bubble Screen | Can't be intercepted | Pass Pro (O1) |
| Screen | `tunnel_screen` | Tunnel Screen | After a Deep Pass: setup bonus doubled | Checkdown (R1) |
| Screen | `rb_screen` | Running Back Screen | If stopped: no loss of yards | — |
| Screen | `wr_screen` | Wide Receiver Screen | 1st down: +1.5 yards | Pro Style (first-down pass +2) |
| Screen | `delay_screen` | Delay Screen | 3rd and 6 or more: breakaway chance doubled | Orbit Breakaway (R3) |
| Play-Action | `pa_pass` | Play-Action Pass (basic) | Fundamental: no repeat penalty | — |
| Play-Action | `boot_flood` | Boot Flood | 1st down: −8 pp incompletion | Pro Style |
| Play-Action | `post_wheel` | Post-Wheel | After two runs in a row: breakaway chance doubled | Mesh Read (Q1) |
| Play-Action | `pa_crosser` | Play-Action Crosser | 3rd and 4 to 8: +2 yards | — |
| Play-Action | `pa_dig` | Play-Action Dig | Inside their 20: −8 pp incompletion | — |
| Play-Action | `max_protect_shot` | Max-Protect Shot | If stopped: no sack | — |
| Deep | `deep_pass` | Deep Pass (basic) | Fundamental: no repeat penalty | — |
| Deep | `go_route` | Go Route | Trailing in the 2nd half: −8 pp incompletion | — |
| Deep | `post_route` | Post Route | After a Play-Action call: setup bonus doubled | — |
| Deep | `corner_route` | Corner Route | Inside their 30: −10 pp incompletion | Pylon Reach (W5) |
| Deep | `double_move` | Double Move | If stopped: interception chance halved | Pass Pro (O1), Short Memory |
| Deep | `go_ball` | Go Ball | Breakaways 1.5x as likely; +1 pp interception | Vertical Threat (coach upgrade) |

"Setup bonus doubled" doubles every part of that setup (Counter Run after a
Toss Run: +3 yards). "If stopped" traits fire only on a stop, which you see
anyway, so their callouts are always shown.

### 6.2 Defense calls (24)

A defense trait works while that call is active, whether or not it stops the
play. When the call is the AI's, the trait is secret like the call (its
callout and Play Log line are hidden, §3.3).

| Stops | Card ID | Call | Trait (card line) | Overlaps |
|---|---|---|---|---|
| Toss Run | `short_pass` | Edge Force (basic) | Fundamental: your defenders tire half as much | Iron Lungs |
| Toss Run | `nickel_under` | Nickel Force | 3rd down: rival passes +4 pp incompletion | Nickel Lock (C3) |
| Toss Run | `two_man_under` | Corner Crash | Stopped runs lose 1 more yard | Run Stop (coach) |
| Toss Run | `hot_blitz` | Hot Blitz | Stopped plays +10 pp loss; open plays +1 yard | — |
| Option | `medium_pass` | QB Spy (basic) | Fundamental: your defenders tire half as much | Iron Lungs |
| Option | `fire_zone_blitz` | Fire-Zone Blitz | Rival losses 1.3x as likely, breakaways 1.5x | Safety Blitz (S2) |
| Option | `two_high_pressure` | Alley Fill | Rival breakaways half as likely | Angle Tackle |
| Option | `three_deep_blitz` | Three-Deep Blitz | 3rd/4th down: rival plays −1 yard | Hold the Line |
| Inside Run | `rb_run` | Run Fit (basic) | Fundamental: your defenders tire half as much | Iron Lungs |
| Inside Run | `goal_line_front` | Goal-Line Front | Inside your 10: rival runs −2 yards | Last Line |
| Inside Run | `spill_front` | Spill Front | Rival Toss Runs: −1.5 yards | Force & Fold (C2) |
| Inside Run | `bear_front` | Bear Front | 3 or less to go: rival runs −1.5 yards | Wrecking Ball |
| Screen | `screen_pass` | Screen Read (basic) | Fundamental: your defenders tire half as much | Iron Lungs |
| Screen | `perimeter_check` | Perimeter Check | Rival Toss Runs and Screens: breakaways halved | Contain (D3) |
| Screen | `man_press` | Press Man | Rival Deep Passes: +5 pp incompletion | Coverage (coach) |
| Screen | `screen_blitz` | Screen Blitz | 1st down: rival plays −1.5 yards | Edge Set (D2) |
| Play-Action | `pa_pass` | Play-Action Read (basic) | Fundamental: your defenders tire half as much | Iron Lungs |
| Play-Action | `read_react` | Read and React | Rival repeat penalties doubled | — |
| Play-Action | `robber_coverage` | Robber Coverage | 3rd down: rival passes +1 pp interception | Tip Drill |
| Play-Action | `sinking_zone` | Sinking Zone | 8 or more to go: rival passes +4 pp incompletion | — |
| Deep | `deep_pass` | Deep Coverage (basic) | Fundamental: your defenders tire half as much | Iron Lungs |
| Deep | `cover_two_shell` | Cover Two Shell | Rival Screens: −1.5 yards | — |
| Deep | `quarters_coverage` | Quarters Coverage | Rival Play-Action: +4 pp incompletion | — |
| Deep | `prevent_coverage` | Prevent Coverage | No rival breakaways; rival catches +1.5 yards | Deep Lock (C5), Angle Tackle |

Traits stack with perks and coach effects by the existing rules (additive
yards, then the coach family multiplier, then the cap; probabilities inside
the existing clamps). Where a trait and a perk do the same thing (Bubble
Screen and Pass Pro both remove an interception), the trait fires first and
the perk's use is not spent.

## 7. Idea 6: tired players

> **Superseded (2026-12-05):** energy is now four bars (−1 bar a snap, −½ for
> the call's defenders, +½ resting, full every drive, stamina sets the power
> lost per bar); see
> [card-energy-redesign-proposal.md](card-energy-redesign-proposal.md) §2.
> The numbers below are the step-4 build as first made.

**In short.** Each player has energy, 100% at kickoff. Every snap they are in
costs energy (less with more stamina); every snap their side runs without them
gives some back, and so does each new drive. A tired player loses up to 30% of
their power. You see energy on the cards and the in-match Depth Chart.

### 7.1 The numbers

| Rule | Value |
|---|---|
| Energy cost of a snap you are in (offense) | 2 + 14 × (1 − stamina) points: stamina 45% → 9.7, 55% → 8.3, 60% → 7.6, 80% → 4.8, 100% → 2.0 |
| Energy cost of a snap you are in (defense) | half the offense cost (the call's two defenders play every snap of the drive) |
| Rest: a snap your side runs without you | +5 points |
| A new drive starts (either side) | +20 points for every player on both teams |
| Halftime, each overtime period | everyone back to 100% |
| Power | power × (1 − 0.30 × (1 − energy)): 75% energy −7.5%, 50% −15%, 25% −22.5% |
| Labels | FRESH 75%+, WINDED 50-74%, TIRED under 50% |
| Today's team fatigue (`FATIGUE_RAMP_PLAYS`, `MAX_FATIGUE_POWER_REDUCTION`, the `prior_plays` ramp) | removed |

Examples, one drive, starting fresh: a 55%-stamina QB called on 6 straight
snaps ends at 50% (TIRED, −15% power); called on 3 of 6, at 90%. A 58-power
Vertical Architect QB on a 7th straight Deep call plays like a 49-power
Basic QB. A defense pair on a 10-snap drive (stamina 55%) ends at 58%.

Stamina upgrades, Transfers' extra stamina, and the coach upgrades Fourth-
Quarter Conditioning and Iron Lungs (+0.10 effective stamina) lower the cost
per snap through the same formula (+0.10 stamina = 1.4 points less a snap).
(The prototype approximated the coach bonus as extra energy; the build uses
the formula.)

### 7.2 What you see

- **Hand cards:** each contributor code on the art tile gets a 3-segment
  energy bar (FRESH 3, WINDED 2, TIRED 1), and a TIRED contributor puts
  "QB TIRED" in the card's tag line (§3.1).
- **In-match Depth Chart** (pause menu): an energy bar and label on each of
  your eight player cards.
- **Tooltip:** "WR tired (52%): −14% power".
- **The rival:** you see its offensive players' energy on its snaps' WHY line
  ("THEIR RB TIRED"). Its defenders' energy is never shown: it would reveal
  which calls it made.

### 7.3 Who tires and how the AI deals with it

- **Offense:** the two contributors of each play. Each position is in three of
  the six families, so a player in every snap is a choice, not an accident.
- **Defense:** the two contributors of the active call, every snap of the
  drive. For you (one call per drive) a long drive tires that pair, and the
  basic calls' trait halves it; the rival rotates naturally through its
  re-sets.
- **AI offense:** Easy calls at random (it rotates by accident). Standard
  counts a tired contributor against a card (about −0.7 points of its play
  score at 50% energy). Hard sees fatigue in its estimate. Every AI blind
  estimate treats your defenders as rested (§10.4).
- **AI defense:** no fatigue logic (it is not worth the complexity); the basic
  calls' trait still helps it.

## 8. How the six fit together on one snap

**In short.** Nothing new is rolled. The new pieces change the existing
estimate's inputs, so resolution, previews and the AI share one model as
today. In order (new steps in bold):

1. **Power:** base power plus flat perk power, **× energy (§7)**, then the
   partnership and coach position modifiers, the stop multipliers, and the
   coach-upgrade power multipliers (as today; the old team fatigue is gone).
2. **Yards:** card base yards + power edge − the **new stop penalty** (or the
   **open-play bonus**) + **setup or repeat (§5)** + **card and call traits
   (§6)** + perk and coach yards; then the coach family multiplier and the −5
   to 25 cap (as today).
3. **Risks:** the family profile, the **new stopped increases**, then setup,
   trait, perk and coach changes, inside today's clamps.
4. **Big-play chances:** the family's loss and breakaway chances, the **new
   stopped multipliers**, then setup and trait multipliers.
5. The rolls, perk swaps, caps, spot and clock exactly as today.
6. **After the snap:** energy changes (§7), and the rival's memory (§2) and
   the setup history (§5) are rebuilt from the match events, like perk history.

How they support each other:

- **Habits (1) + swings (3):** being read now costs a sack or a loss, not a
  yard, so mixing up your calls is worth it.
- **Setups (4) vs habits (1):** setups pull you toward chains; the repeat rule
  and Hard's knowledge of the chains push back. The best call is often a
  setup the rival will not expect.
- **Fatigue (6) vs the biggest number:** the strongest pair is also the one
  that tires; rotating families rests them and also mixes your calls.
- **Traits (5):** give every card in the hand a reason to be the call in some
  situation, so the hand is a real choice rather than a ranking.
- **Explanations (2):** make all of it readable in a second.

## 9. The AI, idea by idea

| Idea | AI on offense | AI on defense |
|---|---|---|
| 1. Habits | Easy: random calls (unchanged). Standard: unchanged. Hard: subtracts the chance that you are keying on a family × the stop cost (it mixes on purpose). | §2.2: Easy weight 0.25, Standard 0.60, Hard 0.90; re-sets (hand cards only): Easy never, Standard each first down, Hard each first down and after a stop. |
| 2. Explanations | — (text only) | — |
| 3. Swings | Hard sees them through its estimate; Standard unchanged. | Hard weighs which stop hurts most (§2.2). |
| 4. Setups | Standard adds 0.35 × the setup or repeat yards to its play score; Hard sees them in its estimate. | Hard adds 0.15 to the guess for the families your last snap sets up. |
| 5. Traits | Standard adds 0.35 × a firing trait's yards; Hard sees them in its estimate. | Its calls' traits just work; no new choice logic. |
| 6. Fatigue | Standard adds −8 × (75% − energy) yards for the play's most tired contributor, × 0.35; Hard sees it in its estimate. | none (§7.3) |
| Shopping (`football_ai_shop.py`) | The offer values already use the estimate, so traits are valued automatically; no other change. | — |

Every AI offensive choice stays blind (`calculate_blind_play_estimate`).
Fourth-down and early-kick rules are unchanged.

## 10. Interactions

### 10.1 Player perks

| Perk | Interaction | Change? |
|---|---|---|
| Downhill (R5), Mesh Read (Q1), Checkdown (R1) | Already reward a sequence; they stack with setups 4, 1 and 3. | No. Watch Downhill + Counter Run (up to +5). |
| Option Ledger (Q2: 4 families in a drive) | Rewards mixing; fits idea 1. | No. |
| Shot Setup (Q4: Deep after a Deep miss) and Outlet Repeat (R4: keep the Screen card) | Reward repeating, against the repeat rule. | No: the perk is the deliberate exception. |
| Pocket Presence (Q5: QB +5 from snap 5) | Offsets QB fatigue on long drives. | No. |
| Silent Count, Film Study | Their effect (ignore or force a stop) is bigger now that stops are bigger. | No; re-measure fire value in the build. |
| Keep Read (R2) | Toss Run on 3rd/4th: no loss, no fumble; now worth more against a stopped Toss. | No. |
| Read Keys (L4), Green Dog (L6), Hot Route (W1), Release Read (W6) | §2.4. | No (Green Dog unchanged, decision 4). |
| Contain, Deep Lock, Angle Tackle, Last Line | Caps still win; the prevent and Alley Fill traits overlap. | No. |
| Stunt Sack (D6) | A stopped pass's new sack and Stunt Sack's incompletion sack can't both happen on one snap (a sack is not an incompletion). | No. |

`scheme_keyed_defense` gains one class: the AI's defense-call traits (§3.3).

### 10.2 Coach perks and coach upgrades

- **Run Stop (−2 on stopped runs), Coverage (+5 pp incompletion on stopped
  passes), Pressure / Blitz (+5 pp interception on stopped passes)** stack
  with the bigger stop penalties. A stopped Deep Pass against Pressure / Blitz
  reaches the 12% interception cap. Recommended: keep their values and let the
  clamps hold (decision 8).
- **Ground and Pound, Air Raid, Pro Style, Option / Spread:** unchanged.
- **Family yardage upgrades (Vertical Threat, Option Fit Clinic):** the open
  bonus, setup and trait yards are additive, so the multiplier applies to them
  as it does to perk yards.
- **Stamina upgrades (Fourth-Quarter Conditioning, Iron Lungs) and player
  Stamina upgrades** now matter: they lower the energy cost per snap (§7.1).
  The shop text changes from "effective stamina" to "your players tire
  slower" with the same numbers.
- **Clock upgrades, power upgrades, Bye Week:** unchanged.

### 10.3 Transfers

Their extra stamina (+10% Rare, +20% Very Rare) makes them tire slower, which
is a real edge now. Very Rare perks: Film Study and Wrecking Ball get stronger
(bigger stops and losses), Short Memory more valuable (more stopped
turnovers), Angle Tackle unchanged, Second Gear and Spectacular Grab
unchanged. Re-measure the eight fire rates in the build (decision 9).

### 10.4 The blind estimate (YDS LIVE)

- Setups, repeats, your card's trait and your players' energy do not depend on
  the call, so YDS LIVE includes them exactly.
- The stop penalty, open bonus and **the rival's call traits** are averaged
  over its owned calls, as today. Because calls in one family now differ by
  trait, `defense_call_weights` must weight **each distinct owned call card**
  (not one representative per family). That is about 6-12 estimates instead
  of 6; cache them per decision to keep AI turns fast.
- **The rival's defenders count as fully rested in any blind estimate**
  (yours and the AI's): their real energy depends on their past calls and
  would leak them through YDS LIVE. Resolution uses real energy.
- **YDS LIVE includes the rival's keying** (decision 3). The blind average
  weights each owned call by its deck share × the rival's guess for the
  family it stops (§2.2, with the rival difficulty's public weight *w*), then
  rescales the weights to add to 1. It uses only your calls, the situation and
  the rival's whole owned deck, never its hand or active call, so it reveals
  nothing; Read Keys is not applied (it is the rival's private view). A keyed
  card therefore shows lower YDS LIVE, and the KEYED tag and warning say
  why. Every AI offense uses the same blind estimate, so the AI's keying risk
  is counted the same way. With this rule the biggest number already
  accounts for habits, so the "biggest number" stand-in of §13 behaves more
  like the mixer; re-measure in build step 6.

## 11. Secret defense checks

| Rule | Check (tests in `test_secret_defense.py`) |
|---|---|
| The call and its family stay hidden | Re-sets record a new hidden event kind; the strip lines in §2.5 are the same whatever the rival does. |
| Warnings come from your calls only | The same events give the same warning and KEYED tags with any rival hand. |
| WHY lines | Built only from public reasons plus "STOPPED"; never the AI's call trait or its defenders' energy. |
| YDS LIVE | Unchanged when the rival's hand, active call or defenders' energy change. |
| AI defense traits | Classified by `scheme_keyed_defense`; no callout or Play Log line when the call is the AI's. |
| Read Keys | Still shows its owner the rival's hand (the deliberate exception). |

## 12. Run length

**In short.** Strategy costs reading time on every call; the six ideas add
about 1.6 seconds a play call. Shorter halves pay that back, and bigger swings
make each snap matter more, so fewer snaps still feel like a full game. But
no version of these ideas reaches 15-30 minutes on its own: 13 weeks of shops
already take about 15 minutes. That needs a separate decision (decision 14).

### 12.1 What each idea adds or saves

Measured base: the playtest log (per match: offense calls 77 s, defense
calls 31 s, other decisions 20 s, replays 61 s, result boxes 15 s, result
screen 6 s; 3.5 minutes). Added seconds are estimates, to be checked with the
playtest log after each build step.

| Idea | Decision time | Snaps per game |
|---|---|---|
| 1. Habits | +0.3 s a call (glance at YOUR LAST 6 / the warning); +1 s a defense call (the LAST 6 scouting line); the AI's re-sets are silent | none |
| 2. Explanations | +0.6 s a call (one tag, one WHY line; the tooltip stays optional) | none |
| 3. Swings | none | none: 71-72 snaps a game with or without (measured) |
| 4. Setups | +0.4 s a call (planning two snaps) | none |
| 5. Traits | +0.2 s a call (one line, only when it fires does the tag light) | none |
| 6. Fatigue | +0.1 s a call (bars on the card) | none |
| **All six** | **1.9 → about 3.5 s a call: +66 s a match, about +13 minutes a run** | none: 72.1 vs 71.9 (measured) |

### 12.2 Cutting snaps: shorter halves

Measured (§13.5, biggest-number stand-in, all six ideas): 15-minute halves
give 72 snaps a game (both teams), **10-minute halves give 49 (−32%)**, with
win rates inside the noise. Bigger swings and setups make each snap matter
more, so fewer snaps still decide a game: points per game fall from about 19
to 13 for you, and the rival's in step.

| Halves | Your play calls a match (playtest scale) | Offense-call time at 3.5 s |
|---|---|---|
| 15 min | about 41 | 143 s |
| 10 min | about 28 | 98 s (today: 77 s) |

### 12.3 Run length estimates (playtest split, 12 matches, shops 15.4 min, draft 2.0 min)

| Version | Match | Run |
|---|---|---|
| Today | 3.5 min | 59 min (measured) |
| The six ideas, 15-minute halves | 4.7 min | about 74 min |
| The six ideas, **10-minute halves** (recommended) | 3.2 min | about 56 min |
| ...and 2x replay speed | 2.9 min | about 52 min |
| ...and a 7-week regular season (3 playoff rounds, 10 matches, 10 shops) | 2.9 min | about 43 min |

To reach 30 minutes the run itself must get shorter (fewer weeks, faster
shops, or both); that is outside this proposal (decision 14).

## 13. Difficulty and balance

**In short.** Together the six ideas make the "biggest number" player lose
about 9 more games in 100 against Standard and 5 more against Hard, and make
a player who mixes their calls beat that player by about 5 points. They do
**not** make Easy harder, and they do not by themselves separate Hard from
Standard much. Win rates stay roughly flat across the season. The rest of the
difficulty work stays with step 7's existing dials (decision 13).

### 13.1 Method

- `scripts/prototype_strategy.py --season` (seed 20261129): the human
  stand-in drafts and shops like the Standard AI and meets each week's rival
  (built by `build_rival`, with its simulated shopping) in weeks 1-13; every
  game is played even after three losses. 100 seasons per difficulty (1,300
  games) for the main rows, 30 for the one-idea rows, 40 for the halves rows.
  At 1,300 games a win rate is good to about ±2.6 points (95%); at 390 games
  ±4.8.
- **Measured against a clean copy of the last commit (70a65e4).** During this
  work the working tree started changing (bonus cards, discards, Challenge,
  the AI's bonus-card rules), so every number here was taken from an
  untouched `git archive 70a65e4` copy with the prototype copied into its
  `scripts/` folder, not from the working tree. Against a newer engine the
  numbers will move. The baseline rows
  reproduce the earlier `--season` reference (77% / 66% / 50%).
- Match stats use the playtest log's definitions (`football_match_stats.py`).
- "After" is all six ideas with the values in this proposal and the AI in
  §9. Differences from the approved design: the prototype's re-set also
  looked at the rival's top draw-pile call (dropped by decision 2; the
  variant without it measured the same within noise: biggest number vs
  Standard 66.7% vs 63.3%, 40 seasons each), and its YDS LIVE ignored keying
  (changed by decision 3). Not prototyped: the sack rolled before the throw,
  per-card blind weighting, and "trait before perk" (all small).

### 13.2 Win rates by week bucket

| Stand-in | Rival | Today: all | 1-3 | 4-6 | 7-10 | 11-13 | After: all | 1-3 | 4-6 | 7-10 | 11-13 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Biggest number | Easy | 0.814 | 0.723 | 0.770 | 0.848 | 0.903 | 0.838 | 0.763 | 0.773 | 0.880 | 0.920 |
| Biggest number | Standard | **0.746** | 0.727 | 0.733 | 0.777 | 0.737 | **0.654** | 0.617 | 0.710 | 0.682 | 0.597 |
| Biggest number | Hard | **0.625** | 0.630 | 0.707 | 0.637 | 0.520 | **0.573** | 0.497 | 0.677 | 0.623 | 0.480 |
| Mixer | Easy | 0.826 | 0.743 | 0.803 | 0.848 | 0.903 | 0.824 | 0.723 | 0.770 | 0.863 | 0.927 |
| Mixer | Standard | 0.745 | 0.720 | 0.760 | 0.745 | 0.753 | **0.710** | 0.677 | 0.750 | 0.715 | 0.697 |
| Mixer | Hard | 0.625 | 0.607 | 0.720 | 0.650 | 0.517 | **0.617** | 0.550 | 0.707 | 0.645 | 0.557 |
| Standard AI | Easy | 0.772 | 0.667 | 0.740 | 0.807 | 0.863 | 0.800 | 0.693 | 0.730 | 0.843 | 0.920 |
| Standard AI | Standard | 0.662 | 0.597 | 0.683 | 0.708 | 0.647 | 0.627 | 0.580 | 0.663 | 0.650 | 0.607 |
| Standard AI | Hard | 0.504 | 0.463 | 0.653 | 0.500 | 0.400 | 0.552 | 0.503 | 0.603 | 0.600 | 0.483 |

Reading it:

- **Skill now pays.** Today the mixer and the biggest-number player are equal
  (74.5% vs 74.6% against Standard): nothing rewards mixing. After, the mixer
  wins 5.6 points more against Standard and 4.4 more against Hard. The mixer
  is a simple rule, so a thoughtful human should gain more.
- **Standard gets harder, Hard a little, Easy not at all.** Easy picks at
  random and never re-sets, so it barely uses the new tools, while the open
  bonus and setups help you. Hard's offense mixes on purpose, which costs it
  some yards; against the plain Standard-AI stand-in Hard even gets slightly
  easier (50.4% → 55.2%).
- Late-season (11-13) results drop most against Standard and Hard: rivals
  with more shopping have more defense calls to key with.

### 13.3 Match stats (playtest-log definitions), all weeks

| Stand-in vs rival | Your scoring drives (today → after) | Rival scoring drives | Your yards/snap | Your snaps stopped | Your loss-of-yards snaps | Snaps/game (both) |
|---|---|---|---|---|---|---|
| Biggest number vs Easy | 56% → 58% | 25% → 26% | 7.31 → 7.46 | | 4.6% → 5.8% | 67.5 → 67.7 |
| Biggest number vs Standard | 54% → **52%** | 34% → **38%** | 7.23 → 7.06 | **8.0% → 20.2%** (all rivals) | 4.1% → 6.1% | 71.9 → 72.1 |
| Biggest number vs Hard | 50% → 48% | 39% → 41% | 6.89 → 6.81 | | 5.1% → 7.5% | 64.4 → 64.8 |
| Mixer vs Standard | 55% → 54% | 34% → 37% | 7.28 → 7.12 | 8.1% → 19.7% | 4.2% → 6.0% | 71.8 → 71.9 |
| Standard AI vs Standard | 47% → 48% | 35% → 38% | 6.49 → 6.64 | 16.8% → 20.2% | 4.9% → 6.7% | 72.2 → 71.8 |
| **Playtest (you)** | **62%** | **21%** | 7.39 | — | 3% | 79 (week 1) |

You are stopped two and a half times as often, and a stop now costs about 6
yards, but your scoring barely falls: the open-play bonus and the setups give
much of it back, and the stand-in still dodges a family it saw stopped (a
real player can only guess, decision 16). Most of the extra
difficulty comes from the **rival's** offense scoring more (34% → 38%
against Standard), because your one-call-per-drive defense now faces bigger
open-play gains, setups and traits too.

### 13.4 Each idea alone (biggest-number stand-in, 390 games each)

| Ideas on | Win vs Easy | vs Standard | vs Hard | Your snaps stopped |
|---|---|---|---|---|
| none (today) | 0.814 | 0.746 | 0.625 | 8.0% |
| 1 habits + re-sets | 0.846 | **0.700** | 0.646 | **20.1%** |
| 3 swings | 0.831 | **0.800** | 0.659 | 7.9% |
| 1 + 3 | 0.828 | 0.710 | 0.626 | 19.4% |
| 4 setups | 0.844 | 0.733 | 0.631 | 8.7% |
| 5 traits | 0.841 | 0.772 | 0.631 | 7.9% |
| 6 fatigue | 0.841 | 0.767 | 0.628 | 8.4% |
| all six | 0.838 | **0.654** | **0.573** | 20.2% |

Bigger swings alone make the game **easier**: you dodge the call you have
seen, so you are rarely stopped and enjoy the open-play bonus. They only bite
once the rival reads your habits and re-sets its call. This is why the ideas
must ship together (or habits first, §16), and why the open bonus was halved
after the first prototype round: with +1 yard (+1.5 Deep) the biggest-number
player still won 65.9% against Standard while the mixer won only 69.7%.

### 13.5 Shorter halves (§12)

| Halves | Ideas | Stand-in | Win vs Easy | vs Standard | vs Hard | Snaps/game (both) | Your points/game vs Standard |
|---|---|---|---|---|---|---|---|
| 15 min | none | biggest number | 0.814 | 0.746 | 0.625 | 71.9 | 20.6 |
| 10 min | none | biggest number | 0.806 | 0.762 | 0.615 | 49.1 | 14.0 |
| 15 min | all six | biggest number | 0.838 | 0.654 | 0.573 | 72.1 | 19.1 |
| 10 min | all six | biggest number | 0.758 | 0.696 | 0.575 | 48.8 | 12.7 |
| 10 min | all six | mixer | 0.796 | 0.681 | 0.610 | 48.8 | 12.9 |

Ten-minute halves cut snaps by **32%** and leave win rates within the noise
of the 390-game rows (shorter games are a little more random, which pulls
the favorite's win rate down slightly).

## 14. Saves

**In short.** Save format 10 with a dict-only `_migrate_9_to_10` that changes
nothing in old payloads. Almost everything new is rebuilt from the match
events, like perk history, so it needs no stored state.

| New thing | Stored? | How |
|---|---|---|
| Your last 6 calls, setups, repeats | no | rebuilt from match events |
| Player energy | no | rebuilt from match events (per snap: offense side, play card, the call in force), like `football_perk_context.py`; a new `football_fatigue.py` |
| Card and call traits | no | catalog data keyed by the stable card IDs |
| WHY lines | no | derived from events when drawn |
| **A rival re-set** | **yes** | a new event action kind (for example `FootballDefenseReset` holding the new call and its card copy). It must not be a `DefensiveSchemeAction` event, because those mark drive starts (`_drive_events_for_state`, `match_team_stats`). The AI deck states that change with it are already saved. This is why the version bumps. |

A match in progress from format 9 continues under the new rules from the
next snap: energy and habits are rebuilt from its events (so its players may
be partly tired at once), and its old events simply contain no re-sets.
Tests: a format-9 fixture mid-match loads, plays on and round-trips; a
re-set event round-trips; a restored match rebuilds the same energy and habits
as an uninterrupted one.

## 15. Screens that change

| Screen | Change |
|---|---|
| Match: hand cards | tag line (KEYED, TIRED, SET UP, TRAIT, REPEAT), energy bars on the art tile |
| Match: hand tooltip | the read line and modifier lines (§3.1) |
| Match: outcome strip | YOUR LAST 6 ticks, the keying warning, NEW SET OF DOWNS / STOPPED reset lines, the WHY sub-line after every snap, the scouting line's LAST 6 |
| Match: Play Log | the WHY text on each snap |
| Match: pause-menu Depth Chart | an energy bar and FRESH / WINDED / TIRED label per player |
| Match: rival drive chart and result box | no change |
| Shop, Playbook, card inspect panels | each play and call card shows its trait line (one more text line on the shared card face) |
| Shop: coach upgrades | Fourth-Quarter Conditioning and Iron Lungs text ("your players tire slower") |
| Depth Chart (shop) | stamina's description: "how fast this player tires" |
| How to Play | "Offense vs defense" gains the habits sentence (§2.5), one sentence on setups ("What you just called can set up your next play; repeating the same kind gets weaker"), one on fatigue ("Players tire when you call them and rest when you don't") |
| Tips (`football_tips.py`) | three one-time tips: first SET UP tag, first keying warning, first TIRED player |
| Result screen | optional "STOPPED N TIMES" line in the team stats (decision 12) |

No new screens.

## 16. Build order

Each step is small enough to playtest on its own, keeps the suite green, and
updates AGENTS.md, SYSTEM_MAP.md and FUTURE_WORK.md as it lands.

1. **Bigger swings + the WHY line (first version). Built 2026-12-04.** New
   `FAMILY_PROFILES` values and the open-play bonus (§4); the pass sack
   rolled before the throw (per attempt: 16% / 9% / 5%); the WHY reason after
   the detail on the strip and in the Play Log: the blind players' edge on
   your snaps (`blind_matchup_edge`), "RAN INTO YOUR CALL" or the real edge on
   the rival's (decision 16 keeps your own stops secret). No save change (a
   sack is not stored as one). Measured with
   `measure_football_balance.py --season` (Standard-AI proxy, 40 seasons per
   difficulty): wins 80.0 / 68.7 / 55.8% → 82.9 / 70.6 / 56.7% vs Easy /
   Standard / Hard (within noise), loss-of-yards snaps 5.3% → 7.2%; on its
   own this step does not make the game harder (§13.4). *Playtest:* does
   guessing wrong hurt, and can you tell why a play went well or badly?
2. **The rival learns your habits. Built 2026-12-04.** Memory and guess
   (§2.1-2.2, `football_habits.py`) for every rival's drive-start call; Hard's
   one silent change per drive after your first down, stored on that snap's
   event as `defense_reset` rather than as its own event, so the strip, Play
   Log and replays are untouched (save format 10). No hints (decision 21).
   Measured with `measure_football_balance.py --season` (Standard-AI proxy,
   40 seasons per difficulty), after steps 1-2: 81.0 / 70.8 / 53.1% wins vs
   Easy / Standard / Hard (step 1 alone: 82.9 / 70.6 / 56.7%). That proxy
   calls by down and distance, so a predictable human should feel it more. *Playtest:* do you change your calls because of the warning?
3. **Setups and repeats. Built 2026-12-04.** The six rules (§5) in
   `football_setups.py`, applied inside the play estimate, so YDS LIVE shows
   them exactly and nothing else does (decision 22); the repeat penalty is
   uncapped (decision 23) and basic cards are not exempt until step 5
   (decision 24); Standard and Hard AI use them as proposed (decision 25).
   Measured (Standard-AI proxy, 40 seasons per difficulty): wins 81.7 / 68.1 /
   54.8% vs Easy / Standard / Hard (after step 2: 81.0 / 70.8 / 53.1%), but
   scoring rose for both sides (proxy 6.44 → 6.98 yards a snap, scoring
   drives 48% → 53% vs Standard, rival 34% → 40%) because every offense
   chains; retune in step 6.
   *Playtest:* do you plan a two-snap sequence with your hand?
4. **Tired players. Built 2026-12-04.** Energy (§7) in
   `football_fatigue.py`, rebuilt from match events (no save change); the old
   team fatigue removed everywhere (simulator, AI shop, shop Depth Chart);
   card energy bars, the TIRED tag, the tooltip line, Depth Chart bars, the
   "THEIR RB TIRED" WHY reason, stamina upgrade text, and the blind estimate's
   rested defenders (decisions 26-33). Measured (Standard-AI proxy, 40
   seasons per difficulty): wins 82.5 / 65.4 / 61.0% vs Easy / Standard / Hard
   (step 3: 81.7 / 68.1 / 54.8%); proxy 6.88 yards a snap and 51.5% scoring
   drives vs Standard (6.98, 52.9%); a played card had a TIRED contributor on
   0.4-0.7% of the proxy's snaps and 0.3-2.5% of the rivals'. *Playtest:* do
   you rest your best player?
5. **Card traits. Dropped 2026-12-05** (decision 34): no card-specific
   traits; every card keeps the repeat penalty, and the blind estimate keeps
   one representative call per family.
6. **Match length and retune. Built 2026-12-06** (12-minute halves and
   retuned rival power offsets, decisions 35-39). Shorter halves if decision 11 is approved; port
   the prototype's stand-ins and stop rate into
   `scripts/measure_football_balance.py --season`; re-measure, retune the
   difficulty dials of Project plan step 7, then delete
   `scripts/prototype_strategy.py`.

## 17. Recorded decisions

Choices this proposal already makes, with the reason, so they can be
questioned:

1. **Nothing new is rolled.** Every idea changes the existing estimate
   inputs, so previews, resolution and the AI keep one model (§8).
2. **Habits are your last 6 calls this game** (about one drive, carried across
   drives), not this drive or the whole game (§2.1).
3. **The rival re-sets once per set of downs, not every snap,** so a stop you
   see is worth something until your next first down (§2.3).
4. **Your defense stays one call per drive** (defense stays light); only the
   rival re-sets.
5. **The habit warning uses fixed thresholds from your own calls,** the same
   at every difficulty, so it reveals nothing (§2.5).
6. **The open-play bonus is half of the first prototype's,** because the
   larger bonus let the biggest-number player lose almost nothing (§13.4).
7. **Setups look back one snap only** and count whatever happened on it
   (§5.1): easy to learn, visible before the snap.
8. **Basic cards are the fundamentals:** no repeat penalty on offense, half
   fatigue on defense (§6).
9. **Defenders tire at half the offense rate,** and the AI defense has no
   fatigue logic (§7.3).
10. **The rival's defenders count as rested in every blind estimate,** and
    their energy is never shown; their real energy would reveal past calls
    (§10.4).
11. **YDS LIVE includes the rival's keying** (decision 3), built from your
    calls and the rival's whole deck only (§10.4).
12. **The rival's defense traits are secret like the call** and join
    `scheme_keyed_defense` (§3.3).
13. **The re-set is a new saved event, not a `DefensiveSchemeAction`,** so
    drive boundaries stay as they are (§14).
14. **All numbers were measured against a clean copy of commit 70a65e4,**
    because the working tree changed during the work (§13.1).

## 18. Decisions (answered 2026-11-29)

1. **Habit memory:** your last 6 calls this game. *As recommended.*
2. **Re-set cadence:** Easy never; Standard at each first down; Hard at each
   first down and after each stop. **No draw-pile look:** a re-set chooses
   from the current call and the two hand cards only. *Differs from the
   recommendation* (which added a look at the top draw-pile card).
3. **YDS LIVE and keying:** **YDS LIVE is lowered for keyed cards** (§10.4),
   so the biggest number knows about habits; the KEYED tag and warning stay.
   *Differs from the recommendation.*
4. **Green Dog (L6): unchanged.** Rivals still do not change their call every
   down, so the swap keeps its value. *Differs from the recommendation.*
5. **Swing values (§4.1):** as measured.
6. **Setups (§5):** the five setups at +1.5 to +2 yards and the −1.5 repeat
   penalty.
7. **Traits (§6):** the 60 lines, with "Fundamental" traits on the twelve
   basic cards.
8. **Coach stop perks** (Run Stop, Coverage, Pressure / Blitz): kept as they
   are; the clamps hold.
9. **Transfers' Very Rare perks:** no change now; re-measure their fire
   rates in build step 6.
10. **Fatigue (§7.1):** as proposed, up to −30% power.
11. **Halves:** 15 → **10 minutes**.
12. **Result screen:** add the "STOPPED N TIMES" line.
13. **Difficulty:** build the six, playtest, then retune step 7's existing
    dials toward the biggest-number stand-in winning about 75% / 60% / 45%
    against Easy / Standard / Hard.
14. **Run length:** decided separately, outside this proposal (fewer weeks,
    faster replays, faster shops, or a revised goal).
15. **Your defense:** one call per drive (plus Green Dog).
16. **Stops on your own snaps stay secret** (asked during build step 1,
    2026-12-04). The game never said your play was stopped, and it still
    doesn't: no "STOPPED" WHY reason and no "SACKED" word on your snaps (a
    sack reads as a loss). The WHY line on your snaps names only the
    players' edge for now; setups, repeats, fatigue and traits join it in
    later steps. Your call stopping a rival play is still shown ("RAN INTO
    YOUR CALL"). *The draft had recommended showing the stop.* Step 2's reset
    lines still apply ("NEW SET OF DOWNS · THEY MAY RESET THEIR CALL" after a
    first down); Hard's "STOPPED · THEY MAY RESET" line is dropped, because it
    would reveal the stop.
17. **No matchup judgement in the WHY line** (2026-12-04): the
    "OUTMATCHED" reasons are removed, because the game should not tell you
    what is better. The only WHY reason is "RAN INTO YOUR CALL" on a rival
    snap your call stopped.
18. **No "STOPPED N TIMES" result line** (replaces decision 12).
19. **Only Hard changes its call mid-drive, once per drive** (replaces
    decision 2): right after one of your first downs; Easy and Standard keep
    one call per drive but still lean their drive-start call on your habits.
20. **YDS LIVE and the scouting line stay as they are** (replaces decision
    3): no keying in YDS LIVE and no LAST 6 on the scouting line.
21. **No on-screen habit hints** (replaces §2.5): no last-6 ticks, keying
    warning, KEYED tag, or reset lines. Teach it in a later first-run
    tutorial (FUTURE_WORK).
22. **Setups and repeats are shown only through YDS LIVE** (replaces the §5
    tags and §3 reasons): the numbers on your cards include them, but no tag,
    tooltip line, or WHY text names them.
23. **The repeat penalty has no cap** (−1.5 per straight repeat).
24. **Basic cards' repeat exemption waits for the step-5 traits.**
25. **Rivals use setups as proposed** (Standard's offense nudge, Hard's
    estimate, Hard's defense reading your chains).
26. **Basic defense calls tire their defenders at a quarter of the offense
    cost from step 4** (replaces waiting for the step-5 "Fundamental" trait;
    the same rate the trait promised: half of the defense's half).
27. **Your players' energy is shown** (bars on hand cards for offense and
    defense-call cards, a "QB TIRED" tag in orange, a tooltip line under 75%,
    and Depth Chart bars), unlike the habit hints of decision 21; the rival's
    energy never appears on cards or in the Depth Chart.
28. **The WHY line names a tired rival contributor** ("THEIR RB TIRED") on a
    rival snap your call did not stop; "RAN INTO YOUR CALL" comes first. A
    rival defender's energy is never shown anywhere.
29. **Stamina's description** ("how fast this player tires") goes on the back
    of each Depth Chart player card and in How to Play ("Stamina is how fast a
    player tires."), because the shop Depth Chart had no stamina description;
    its footer now says power excludes "partnership, energy, and scheme".
30. **The hand tooltip grows a third column** when the energy line makes a
    fifth line, so "Rival call: secret" stays last and visible.
31. **A Challenge-overturned snap costs no energy** (it never happened).
32. **The AI shop values stamina (Hard) from an average-drive model**
    (`average_drive_energy`: every other snap of a six-snap drive from fresh),
    replacing the old fatigue ramp; Easy and Standard keep the draft's
    overall-score weight.
33. **Defenders rest only on their side's defensive snaps** and offensive
    players only on offensive snaps; nobody rests while the other unit plays,
    except through each new drive's +20.

Decisions 34-38 (2026-12-05, after step 4 and the four-bar energy):

34. **Step 5 (card traits) is dropped:** no rule specific to each card. Every
    card keeps the repeat penalty, basic cards included (replaces decision 24's
    promise); basic defense calls already tire their defenders at ¼ bar.
35. **Halves are 12 minutes** (720 s; replaces decision 11's 10 minutes).
36. **The other clock rules scale with the half:** the AI spends held Draw
    cards with 240 s or less left (was 300), and overtime periods are 240 s
    (was 300). The end-of-half field goal (20 s) and "late game" (120 s) are
    unchanged.
37. **Difficulty target as decision 13** (the biggest-number stand-in winning
    about 75% / 60% / 45% against Easy / Standard / Hard), tuned only with the
    existing number dials (no new AI behavior).
38. **The stand-ins live in `measure_football_balance.py --season --proxy`**
    (`greedy` for the biggest number, `mixer`, `standard`). Your own stops are
    secret (decision 16), so the greedy stand-in no longer avoids a family it
    saw stopped; the prototype is deleted.
39. **Retuned rival power offsets** (held from week 3; week-1 values
    unchanged at −1.0 / −0.5 / −1.0): Easy 0 → **+3.75**, Standard −1.5 →
    **+0.5**, Hard −2.5 → **+0.25**. Only the held values move, so Easy's
    week-1 rival stays weaker than Standard's. Easy plays and shops loosely,
    so it now carries the most raw power; Hard wins with its smarter calls.
