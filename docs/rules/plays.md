# Plays: the four plays, stops, estimates

Code: `football_enums.py` (`PlayKey`, leads, `family_stop_result`), `football_decks.py`
(catalog, starting decks, football names), `football_rules.py` (`FAMILY_PROFILES`),
`football_snap_roll.py`, `football_play_resolution.py`, `football_estimates.py`. Why the
numbers are what they are: [four-play-fairness.md](../four-play-fairness.md).

## Four plays, one lead each (plan step 24A)

* `FootballCardFamily`: Inside Run (safe run), Outside Run (risky run), Short Pass (safe
  pass), Deep Pass (risky pass). `RUN_FAMILIES` / `PASS_FAMILIES` / `SAFE_FAMILIES`.
* Every play card has one lead: QB, RB, WR, or O-line. So there are 16 plain plays. Only the
  lead counts: their power, Big Play, stamina, upgrades, and energy, against the lead of
  the defense call ([defense.md](defense.md)). Every play works with every lead.
* A call does one of three things to a play (`FootballStopResult`):

  | The call stops | Result | Called |
  |---|---|---|
  | this exact play | big stop | STOPPED |
  | the other play of the same type (run or pass) | small stop | SLOWED |
  | the other type | open | |

* Plays do not set each other up and repeating a play costs nothing. Only energy carries over.
* Two-point tries use the same cards, leads, and three results.

## The numbers

`FAMILY_PROFILES` holds one `FootballFamilyProfile` per play. Triples are open / small stop /
big stop.

| | Inside Run | Outside Run | Short Pass | Deep Pass |
|---|---|---|---|---|
| Middle of a normal gain | 6.9 / 4.0 / 1.5 | 9.4 / 6.9 / 6.2 | 8.3 / 5.3 / 3.8 | 12.35 / 9.95 / 6.35 |
| Gain varies by | ±3.5 | ±8 | ±4 | ±4.5 |
| Breakaway chance (average leads) | 6 / 3.5 / 1% | 6 / 3.5 / 1% | 6 / 3.5 / 1% | 4 / 2 / 1% |
| Breakaway yards | 15-42 | 18-65 | 15-38 | 25-75 |
| Loss (a run) or sack (a pass), average leads | 8 / 10 / 14% | 10.5 / 21 / 35.5% | 1 / 3 / 6% | 3 / 5 / 9% |
| Loss or sack yards | 1-3 | 1-4 | 1-5 | 1-6 |
| Fumble or interception, average leads | 1.1 / 1.6 / 2.6% | 1.3 / 1.9 / 3.2% | 1.1 / 1.6 / 2.6% | 1.4 / 2 / 3.4% |
| Incomplete | | | 15 / 22 / 31% | 28 / 31 / 36% |
| Clock (incomplete: 5 s) | 22 s | 22 s | 24 s | 28 s |

* Risky plays gain about 1.5 yards more on average on purpose: with equal averages, steady
  plays win far more games. `scripts/check_four_play_fairness.py` plays the real engine and
  must stay FAIR when a number here changes.
* **Power:** each point of power between the two leads is 0.16 yards
  (`POWER_YARDAGE_MULTIPLIER`), and 0.16 points of incompletion per 100
  (`MATCHUP_INCOMPLETE_SENSITIVITY`).
* **Big Play (plan step 29):** a percent each player has, higher always better, counted only on the
  cards they lead. The average is 6% (`PLAYER_BASE_BIG_PLAY`), and two average leads give exactly the
  numbers above. It never drops when a player is tired, and a two-point try ignores it.
  * **Offense:** the chance their play breaks away when it is open. A small or big stop, and Deep Pass,
    cut it in the table's proportions (9% on a Deep Pass that is open: 4 × 9 / 6 = 6%). Home Run adds its
    8 points on top. The chance stays within 0-50% (`MAX_BREAKAWAY_PROBABILITY`).
  * **Defense:** each point the call's lead is above or below 6% adds or takes 0.45 points of loss
    or sack chance (`BIG_PLAY_LOSS_SHARE`) and 0.045 of turnover chance (`BIG_PLAY_TURNOVER_SHARE`), on every
    play and result alike. Losses stay within 0-50%, turnovers within 0-12%.
  * No player goes above 40% (`MAX_BIG_PLAY`). Why these numbers:
    [big-play-balance.md](../big-play-balance.md).

## Resolving a snap

* One roll picks the result, in this order: turnover, loss or sack, incomplete, gain
  (`roll_snap`). A gain is the middle ± the variation, never below 0, then takes one breakaway
  roll. A breakaway is the larger of the normal gain and a uniform roll in the play's
  range; it stops at the goal line.
* The middle of the gain stays within −5 to 25 yards. Loss yards are uniform.
* Two-point tries never break away.
* Match actions are limited to the current hand, with an empty-hand Inside Run (RB)
  fallback ([cards-and-hands.md](cards-and-hands.md)).

## Cards

* Ids are readable and stable: `inside_run_rb`, `deep_pass_ol`, and with an effect
  `inside_run_rb_red_zone`. Saves store them.
* The plain 16 are Common. The starting offense is one of each play twice, every lead twice:
  Inside Run (QB, RB), Outside Run (RB, WR), Short Pass (WR, O-line), Deep Pass (QB, O-line)
  (`STARTING_OFFENSE`).
* The card says the play and its lead. Each also has a football name, only in the hover box
  and the Collection:

  | | QB | RB | WR | O-line |
  |---|---|---|---|---|
  | Inside Run | QB Sneak | RB Dive | WR Reverse | Power Run |
  | Outside Run | Read Option | Toss Run | Jet Sweep | Pulling Guard |
  | Short Pass | Rollout | Screen Pass | Slant | Quick Pass |
  | Deep Pass | Deep Bomb | Wheel Route | Go Route | Play-Action |

* A special play (below) is a version of a plain one: same name, lead, yards, and clock, plus
  one effect shown as a variant symbol.
* Preserve each owned copy's `card_id` and `copy_id` through hand, AI, simulation, and event
  history.

## Special plays (plan step 22D)

`FootballCardEffect` on the definition; the rules are in `football_card_effects.py`.
Any play with any lead can have each effect; the effect is the only difference from the
plain play.
Special calls: [defense.md](defense.md#special-calls-plan-step-22d).

| Effect | Rarity | Variant | Rule |
|---|---|---|---|
| Later downs | Uncommon | 3RD & 4TH DOWN | The lead has −5 power on 1st and 2nd down, +5 on 3rd and 4th; no change on a try |
| Two-minute | Rare | LAST 2:00 | In the last 2:00 of either half (clock ≤ 120, periods 1-2, never overtime) the play uses half its clock, rounded up |
| Red zone | Uncommon | RED ZONE | Snap 20 yards or fewer from the goal line : its lead has 20 more points of Big Play. No change anywhere else or on a try |
| Comeback | Rare | WHEN BEHIND | The lead has +1 power per point the offense trails by at the snap, no cap; nothing when tied or ahead |

| Copies | Rare | COPIES | +1 yard for every four owned cards of this play type, any lead or version, itself included, up to +3 |
| New play | Uncommon | NEW PLAY | +3 yards when this play type has not been run this drive |
| Same lead | Uncommon | SAME LEADER | +3 yards when this position led the team's last play this drive |
| Draws | Uncommon | DRAWS | A first down draws 1 card, on top of Spark Plug's; a touchdown doesn't |

* The last four are plan step 29's. Their yards join the additive yards like Grows', on a gain only, and
  never on a try.
* Power is flat power on the card's lead, added before
  energy (`calculate_matchup_power`'s `offense_card_power`). RED ZONE's points join the lead's Big
  Play before the table's proportions.
* Two-minute clock: the card's clock with coach clock upgrades, then halved; Hurry-Up
  Captain's cap (paused) and added seconds (Clock Killer, Keep It Inbounds) come after.
  Incomplete passes keep their 5 seconds. `play_clock_seconds` is the one rule for
  resolution, the hand's CLOCK, clock notes (`card_clock_seconds`), and the AI.
* A play's effect reads only what both teams know, so `calculate_match_play_estimate`
  applies it everywhere: resolution, the hover box (the blind estimate),
  and every AI offensive choice. Its situation (`snap_situation`) is the down, period,
  clock, score, field position, and the offense's snap number in the drive (from
  `perk_history`, so Hard's change doesn't restart it). Nothing is
  saved.

## Grows each time you run it (plan step 22E)

Rare, variant GROWS (a "+N" count once N > 0), any play and lead.

* +1 yard (`GROWS_YARDS_PER_RUN`) for each earlier time this exact copy was run this
  game, no cap (plan step 22H: two Grows copies count separately). The yards join the additive yards, before the −5 / 25 clamp.
* Every run of it counts, whatever it gained (plan step 31B): nothing resets the count.
* Tries add no count and get no bonus. Snaps a Challenge overturned
  don't count. The count is rebuilt from match events (`snap_situation`'s
  `grow_counts` by copy id, from `perk_history`); nothing is saved. The estimate, tooltip,
  tag, AI, and resolution all read the copy looked at or played (`hand_play_copy` when only
  an action is named).
* It reads only what both teams know, so it is in the blind estimate (YDS LIVE, every
  AI offensive choice) and resolution alike: estimate = resolution.

## Coach yards (plan steps 22F and 22K)

`coach_play_yards` in `football_coach_effects.py`, added to the play's additive yards
(before the −5 / 25 clamp) in
`calculate_match_play_estimate`, so resolution, YDS LIVE, and every AI see it.

* Go-For-It Coach: +2 yards on a 4th-down play (never a try).
* Vertical Threat: +1 yard on a deep pass (never a try). No coach multiplies yards any more.
* Multiple Looks: +1 yard per different play the offense ran earlier this drive
  (`perk_history().drive_snaps`: no tries, no Challenge-overturned snaps; halftime ends
  a drive). With four plays the most is +4. The lead does not matter. A try gets the drive's
  bonus.
* Identity Offense: +2 yards on runs with 6+ owned run plays, on passes with 6+ owned
  pass plays (tries too). Identity Defense: −2 yards on rival runs with 6+ owned calls
  that stop a run, on rival passes with 6+ that stop a pass.
* Balanced Attack: +2 yards on a run right after a pass, or a pass right after a run, this
  drive. Keep the Chains: +1 yard per first down earned this drive, up to +3. Both read the
  same snaps as Multiple Looks, so tries and overturned snaps don't count toward them.
* Small Playbook (paused, [shop.md](shop.md#paused)): +2 yards with 8 or fewer owned
  offensive cards of any kind.
* War Chest, Win Streak, and Coach of the Year give flat power fixed at the match's start
  (`coach_flat_power`), added like Halftime Adjustments'.
* Halftime Adjustments' +5 power for a team that trailed at the half rides with the
  cards' flat power (before energy), for both its offense and its defense.

## Strategy coaches on plays (plan step 29)

* Yards (`strategy_yards`, inside `coach_play_yards`): the offense's added and the defense's taken off,
  never on a try. Rules: [shop.md](shop.md#strategy-coaches-plan-step-29).
* Chances (`snap_changes`): Open Field and Bombs Away join the play lead's Big Play, within the stat's 40%; Run Stuffers and Pass Rush (a sack) join the loss chance, Run Blitz the fumble chance, and Pass Blanket the
  incompletion chance, within their usual limits. Star Treatment is flat power (`main_lead_power`).
* A preview counts them all, except a rival's Film
  Loop and Disguise (`secret_strategy_yards`), which only the real play uses.

## Player perks on plays

* The lead's offense perks add their yards on a gain (never on an incompletion, sack, or loss),
  before the −5 / 25 clamp, or change the big-play chance
  (Home Run) or the clock (Clock Killer). The lead's defense perks take yards off the same way, at
  resolution only. Values and conditions: [perks.md](perks.md#the-20-perks).

## Head coaches on plays

* Added right after the player perks, by the same rules, whoever leads the card
  (`add_head_coaches`; [shop.md](shop.md#head-coaches)). Never on a two-point try.
* A defense coach's yards come off a gain only.
* Estimates count both teams' coaches except a rival's Same Defense or New Defense: YDS LIVE and every AI
  choice leave those out, and only the real play uses them.

## Estimates are blind for the offense

* `calculate_blind_play_estimate` averages `calculate_match_play_estimate` over the
  defending team's possible calls, weighted by its whole owned defensive deck
  (how many copies stop each play, with which lead). It never reads the opposing
  `current_drive_defensive_scheme`.
* **The human's live yards** ("YDS LIVE" in these rules: the expected yards in the hand's hover box, two-point
  tries included) use `calculate_preview_play_estimate`, which is also blind to what defense the rival built
  (plan step 32): it averages one call on each play evenly, whatever the rival's deck holds, and leaves out its
  Identity Defense, Run Stuffers, Run Blitz, Pass Blanket, and Pass Rush.
* Every AI offensive choice uses `calculate_blind_play_estimate`
  (Easy and Standard's card-effect yards, Hard's play score, the two-point card). Fourth-down choices
  never read it.
* It includes the lead's own offense perks and leaves out every defense perk, which works only for
  the player leading the secret call (`rested_defense`). It counts every defender's Big Play as
  average: a rival defender's real one is only in the real play.
* In the shop, Playbook, and Collection a card's yards average all four calls evenly
  against an average lead (`calculate_standardized_play_estimate`).
* Resolution uses the real call. AI defense (scheme choice) is unchanged by this.
* Card upgrades (plan step 22G): the played copy's Power Upgrade (the lead +3,
  flat, before energy) is in the offense's own estimate: YDS LIVE and the tooltip for
  the human's copy, Hard's play score for the AI's (it plays the best copy of
  an action, `best_copy`). The defense call's copy upgrades are in resolution only
  (`active_call_copy`); `rested_defense` leaves them out ([cards-and-hands.md](cards-and-hands.md)).
* The blind estimate includes the play's own effect but never a defense call's
  (`rested_defense` leaves it out); `card_effects=False` gives the estimate without
  either (the AI's measure of what an effect adds).
