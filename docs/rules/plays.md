# Plays: families, stops, setups, estimates

Code: `football_enums.py` (families), `football_decks.py` (catalog),
`football_rules.py` (`FAMILY_PROFILES`), `football_play_resolution.py`,
`football_estimates.py`, `football_setups.py`. Specs:
[play-rebalance-proposal.md](../play-rebalance-proposal.md),
[strategy-proposal.md](../strategy-proposal.md) §4.1 (stops) and §5 (setups).

## Families

Six `FootballCardFamily` values; `RUN_FAMILIES` / `PASS_FAMILIES` decide run vs
pass. Each family's risks (incompletion, interception, fumble), spread,
tackle-for-loss chance, breakaway chance and gain range, and stop penalties are one
`FootballFamilyProfile` in `FAMILY_PROFILES`.

| Family | Players | Stopped by | Open bonus | When stopped: gain | Loss chance | Incompletion | Turnover | Sack |
|---|---|---|---|---|---|---|---|---|
| Toss Run | QB + RB | LB + CB | +0.5 | −2.0 | +17 pp | | +1.5 pp | |
| Option | QB + O-line | S + D-line | +0.5 | −3.0 | +24 pp | | +3.5 pp | |
| Inside Run | RB + O-line | D-line + LB | +0.25 | −1.5 | +12 pp | | +1 pp | |
| Screen Pass | RB + WR | D-line + CB | +0.5 | −2.0 | | +6 pp | +1.5 pp | 16%, 1-5 yd |
| Play-Action Pass | O-line + WR | S + LB | +0.5 | −1.5 | | +8 pp | +2 pp | 9%, 1-7 yd |
| Deep Pass | QB + WR | S + CB | +0.75 | −2.0 | | +8 pp | +3 pp | 5%, 1-8 yd |

* "Open bonus" is the family's `open_yards`, added to the normal gain when the call
  does not stop the family. A passing turnover is an interception.
* Stopped calls also lower breakaways. A stopped Option is harshest.

## Resolving a snap

* A clean run or catch takes one big-play roll: a tackle for loss (runs), else a
  breakaway, else the normal gain. A breakaway is the larger of the normal gain and
  a uniform roll in the family's range; it may pass the 25-yard cap and stops at
  the goal line.
* A stopped pass may be sacked before the throw: no catch roll, reroll, swaps, or
  big-play roll.
* Two-point tries take no big-play roll and are never sacked.
* Defensive caps (Contain, Deep Lock) cap breakaways too.
  `FootballPlayResult.breakaway` is set only when the long gain survives, so a
  hidden cap never shows as a breakaway.
* Card base yards are the center of the normal gain.
  `OFFENSIVE_BASELINE_YARDAGE_BONUS` (0.0) is the one global offense dial.
* Match actions are limited to the current hand, with an empty-hand basic-action
  fallback ([cards-and-hands.md](cards-and-hands.md)).

## Cards

* One plain play per family (plan step 22H), Common, on the starting card's id:

  | Plain play | Id | Yards | Clock |
  |---|---|---|---|
  | Toss Run | `toss_run` | 6.7 | 22 |
  | Read Option | `read_option` | 6.8 | 22 |
  | Inside Run | `rb_run` | 6.2 | 21 |
  | Screen Pass | `screen_pass` | 6.2 | 23 |
  | Play-Action Pass | `pa_pass` | 8.0 | 30 |
  | Deep Pass | `deep_pass` | 12.2 | 32 |

* A special play (below) is a version of its family's plain play: same name, players,
  yards, clock, and resolution rules, plus one effect shown as a variant symbol. Bonus and energy
  cards have their own rarities. Starting decks hold only plain cards.
* Keep card IDs stable. Preserve each owned copy's `card_id` and `copy_id` through
  hand, AI, simulation, and event history.

## Special plays (plan step 22D)

`FootballCardEffect` on the definition; the rules are in `football_card_effects.py`.
One play per family for each effect; the effect is the only difference from the plain
play. The ids keep the cards' old names (`hurry_up_sweep` is Toss Run · LAST 2:00).
Special calls: [defense.md](defense.md#special-calls-plan-step-22d).

| Effect | Rarity | Variant | Rule |
|---|---|---|---|
| Later downs | Uncommon | 3RD & 4TH DOWN | Both players −5 power on 1st and 2nd down, +5 on 3rd and 4th; no change on a try |
| Two-minute | Rare | LAST 2:00 | In the last 2:00 of either half (clock ≤ 120, periods 1-2, never overtime) the play uses half its clock, rounded up |
| Red zone | Uncommon | RED ZONE | Snap 20 yards or fewer from the goal line (tries included): its players' volatility ×0.5; anywhere else ×1.25 |
| Comeback | Rare | WHEN BEHIND | Both players +1 power per point the offense trails by at the snap, no cap; nothing when tied or ahead |

* Power is flat power on each of the card's two players, added with the perks' before
  energy (`calculate_matchup_power`'s `offense_card_power`). Volatility multiplies the
  offense players' share of the spread, before the 1-yard floor.
* Two-minute clock: the card's clock with coach clock upgrades, then halved; Hurry-Up
  Captain's cap and added seconds (Four-Minute Drill, Keep It Inbounds) come after.
  Incomplete passes keep their 5 seconds. `play_clock_seconds` is the one rule for
  resolution, the hand's CLOCK, clock notes (`card_clock_seconds`), and the AI.
* A play's effect reads only what both teams know, so `calculate_match_play_estimate`
  applies it everywhere: resolution, the hover box (the blind estimate),
  and every AI offensive choice. Its situation (`snap_situation`) is the down, period,
  clock, score, field position, and the offense's snap number in the drive (from
  `perk_history`, so Hard's change doesn't restart it). Nothing is
  saved.

## Grows each time you run it (plan step 22E)

Rare, variant GROWS (a "+N" count once N > 0), one per family (ids `staple_*`).

* +1 yard (`GROWS_YARDS_PER_RUN`) for each earlier time this exact copy was run this
  game, no cap (plan step 22H: two Grows copies count separately). The yards join the additive yards, before the
  coach family multiplier and the −5 / 25 clamp.
* A run of it that gains 0 yards or less resets its count to 0: an incompletion, a
  sack, a turnover, or a stopped play that lost ground. A stopped play that still
  gains keeps counting, so the count never tells the human whether the rival's
  secret call stopped them.
* Tries add no count, reset nothing, and get no bonus. Snaps a Challenge overturned
  don't count. The count is rebuilt from match events (`snap_situation`'s
  `grow_counts` by copy id, from `perk_history`); nothing is saved. The estimate, tooltip,
  tag, AI, and resolution all read the copy looked at or played (`hand_play_copy` when only
  an action is named).
* It reads only what both teams know, so it is in the blind estimate (YDS LIVE, every
  AI offensive choice) and resolution alike: estimate = resolution.

## Coach yards (plan steps 22F and 22K)

`coach_play_yards` in `football_coach_effects.py`, added to the play's additive yards
(before the coach family multiplier and the −5 / 25 clamp) in
`calculate_match_play_estimate`, so resolution, YDS LIVE, and every AI see it.

* Go-For-It Coach: +2 yards on a 4th-down play (never a try).
* Multiple Looks: +1 yard per different family the offense ran earlier this drive
  (`perk_history().drive_snaps`: no tries, no Challenge-overturned snaps; halftime ends
  a drive), up to +5. A try gets the drive's bonus.
* Identity Offense: +2 yards on runs with 6+ owned run plays, on passes with 6+ owned
  pass plays (tries too). Identity Defense: −2 yards on rival runs with 6+ owned calls
  that stop a run family, on rival passes with 6+ that stop a pass family.
* Balanced Attack: +2 yards on a run right after a pass, or a pass right after a run, this
  drive. Keep the Chains: +1 yard per first down earned this drive, up to +3. Both read the
  same snaps as Multiple Looks, so tries and overturned snaps don't count toward them.
* Small Playbook: +2 yards with 8 or fewer owned offensive cards of any kind.
* War Chest, Win Streak, and Coach of the Year give flat power fixed at the match's start
  (`coach_flat_power`), added like Halftime Adjustments'.
* Halftime Adjustments' +5 power for a team that trailed at the half rides with the
  cards' flat power (before energy), for both its offense and its defense.

## Coach perks on plays

* Ground and Pound triggers on the first run (any run family) per offensive drive.
* Run Stop triggers on any run the defense call stops.
* Ball-Hawk adds 10 interception-return yards, and scores a defensive touchdown at
  once if the return reaches the opponent's goal line.
* Option / Spread adds 1 yard to a non-turnover run or completed pass when the
  offense goes for it on fourth down (provisional, for later balance work).

## Plays set each other up

Nothing is saved. The previous snap of the offense's current drive sets up the next
call, whatever happened on it (`SETUP_RULES` in `football_setups.py`). Two-point
tries, kicks, and bonus cards are not snaps.

| Previous snap | Next call | Effect |
|---|---|---|
| Any run | Play-Action | +2 yards, −8 pp incompletion |
| Play-Action | Deep | −8 pp incompletion, breakaway ×1.5 |
| Deep | Screen | +2 yards, breakaway ×2 |
| Toss Run or Screen | Inside Run | +1.5 yards |
| Inside Run | Toss Run or Option | +1.5 yards |
| The same family | it again | −1.5 yards per straight repeat, uncapped (−1.5, −3, −4.5...) |

* The repeat penalty covers every card, basic ones included; the planned card
  traits were dropped.
* `setup_effect` is applied inside `calculate_play_estimate` from its
  `drive_events`: yards with the additive yards, before the coach family
  multiplier; incompletion inside the clamps; breakaways through
  `FootballPlayEstimate.breakaway_scale`. Never on two-point tries. So resolution,
  YDS LIVE, and every AI see it.
* No card, hover box, or WHY text names a setup.
* AI: Standard's offense adds `STANDARD_SETUP_WEIGHT` (0.35) × the setup's
  yard-equivalent (yards − 8 × incompletion change + 2 × extra breakaway multiple)
  to its play score. Hard sees setups in its estimate, and its defense adds
  `HARD_CHAIN_GUESS` (0.15) to its guess for the families the offense's previous
  snap sets up (`set_up_families`).

## Estimates are blind for the offense

* `calculate_blind_play_estimate` averages `calculate_match_play_estimate` over the
  defending team's possible calls, weighted by its whole owned defensive deck
  (family counts). It never reads the opposing
  `current_drive_defensive_scheme`.
* These use it: the human's live yards ("YDS LIVE" in these rules: the expected yards in
  the hand's hover box, two-point tries included) and every AI offensive choice
  (Standard's perk bonus, Hard's play score, the two-point card). Fourth-down choices
  never read it.
* Preview notes keep only perks whose firing does not depend on the call.
* Resolution and engine perk effects use the real
  call. AI defense (scheme choice) is unchanged by this.
* Card upgrades (plan step 22G): the played copy's Power Upgrade (both players +3,
  flat, before energy) is in the offense's own estimate: YDS LIVE and the tooltip for
  the human's copy, Hard's play score for the AI's (it plays the best copy of
  an action, `best_copy`). The defense call's copy upgrades are in resolution only
  (`active_call_copy`); `rested_defense` leaves them out ([cards-and-hands.md](cards-and-hands.md)).
* The blind estimate includes the play's own effect but never a defense call's
  (`rested_defense` leaves it out); `card_effects=False` gives the estimate without
  either (the AI's measure of what an effect adds).
